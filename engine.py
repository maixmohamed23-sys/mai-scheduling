"""Scenario engine for the Mai scheduling app.
All scheduling is done by the validated notebook code in mai_sim.py. Each dataset gets its own copy of that
module (load_simulator), so different users and datasets never share state."""
import shutil, contextlib, hashlib, importlib.util, io, os, sys, tempfile, threading, time
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
def find_file(name, folder=''):
    """Find an app file whether it was uploaded inside its folder or at the top level (GitHub web uploads may flatten folders)."""
    for p in ([HERE / folder / name] if folder else []) + [HERE / name]:
        if p.is_file(): return p
    hits = [p for p in HERE.rglob(name) if '.venv' not in p.parts]
    return hits[0] if hits else HERE / folder / name

ORIGINAL_ZIP = find_file('Data for Flexible Packaging Scheduling.zip', 'data')
ORIGINAL_FRACTIONS = [round(0.20 + 0.05 * k, 2) for k in range(16)]   # the 944 original scenarios
RULES = ['EDD', 'FIFO', 'SPT', 'Least Slack', 'Critical Ratio']
CPSAT = 'Rolling CP-SAT (makespan tie-break)'
POLICY_NAMES = ['ATC (priority-weighted)', 'Priority-first Least Slack']
ALL_METHODS = RULES + POLICY_NAMES + [CPSAT]
THRESH = {'24 h': 1440, '48 h': 2880, '72 h': 4320}
_LOAD_LOCK = threading.Lock()

def dataset_hash(zip_bytes):
    return hashlib.sha256(zip_bytes).hexdigest()

def load_simulator(zip_bytes):
    """Load mai_sim.py as a separate module for this dataset. Raises with a readable message if the data
    cannot be loaded (for example missing columns or a product type with no eligible machine)."""
    h = dataset_hash(zip_bytes)[:16]
    with _LOAD_LOCK:
        work = Path(tempfile.mkdtemp(prefix=f'mai_{h}_'))
        zpath = work / 'dataset.zip'; zpath.write_bytes(zip_bytes)
        old_env = {k: os.environ.get(k) for k in ('MAI_DATA_ZIP', 'MAI_WORKDIR')}
        os.environ['MAI_DATA_ZIP'], os.environ['MAI_WORKDIR'] = str(zpath), str(work)
        name = f'mai_sim_{h}'
        try:
            spec = importlib.util.spec_from_file_location(name, HERE / 'mai_sim.py')
            mod = importlib.util.module_from_spec(spec); sys.modules[name] = mod
            with contextlib.redirect_stdout(io.StringIO()):
                spec.loader.exec_module(mod)
        except Exception:
            sys.modules.pop(name, None); raise
        finally:
            shutil.rmtree(work, ignore_errors=True)
            sys.modules.pop(name, None)
            for k, v in old_env.items():
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v
    for job in mod.order_records:
        for stage in mod.route_for(job):
            if not mod.eligible_machines(job, stage):
                raise ValueError(f"No eligible machine for {job['Job_ID']} at {stage}.")
    return Simulator(mod, is_original=(zip_bytes == ORIGINAL_ZIP.read_bytes()))

class Simulator:
    def __init__(self, M, is_original):
        self.M, self.is_original = M, is_original
        self.policies = {'ATC (priority-weighted)': M.atc_policy, 'Priority-first Least Slack': M.priority_first_ls}
        self.jobs = {j['Job_ID']: j for j in M.order_records}
        self.job_order = sorted(self.jobs, key=lambda k: int(k[1:]))
        self.lock = threading.Lock()

    # ---- descriptive helpers -------------------------------------------------------------------
    def job_label(self, k):
        j = self.jobs[k]
        return (f"{k}  ·  priority {int(j['Priority'])}  ·  {j['Running_Meter']:,.0f} m  ·  "
                f"arrives day {j['Release_Time'] / 1440:.1f}  ·  due day {j['Absolute_Due_Time'] / 1440:.1f}")

    def arrival_time(self, urgent, fraction):
        j = self.jobs[urgent]
        return float(j['Release_Time']) + fraction * (float(j['Absolute_Due_Time']) - float(j['Release_Time']))

    def scenario_id(self, urgent, fraction):
        if not self.is_original:
            return None
        for k, f in enumerate(ORIGINAL_FRACTIONS):
            if abs(f - fraction) < 1e-9:
                return f'S{self.job_order.index(urgent) * 16 + k + 1:04d}'
        return None

    def min_work(self, job):
        M = self.M
        return sum(min(M.machine_map[m]['Setup_Time'] + M.processing_minutes(job, m) for m in M.eligible_machines(job, p))
                   for p in M.route_for(job))

    def orders_table(self):
        return pd.DataFrame([{'Order': k, 'Priority (1 = most urgent)': int(j['Priority']), 'Product type': int(j['Product_Type']),
                              'Running metres': float(j['Running_Meter']), 'Arrives (day)': round(j['Release_Time'] / 1440, 2),
                              'Due (day)': round(j['Absolute_Due_Time'] / 1440, 2), 'Route': ' → '.join(self.M.route_for(j)),
                              'Minimum work (days)': round(self.min_work(j) / 1440, 2)} for k, j in ((k, self.jobs[k]) for k in self.job_order)])

    # ---- running a scenario --------------------------------------------------------------------
    def _kpis(self, plan, urgent, due):
        comp = plan.groupby('Job_ID').Finish.max()
        late = {k: max(0.0, comp[k] - due[k]) for k in comp.index}
        row = {'Total tardiness (min)': sum(late.values()), 'Urgent order tardiness (min)': late[urgent],
               'Makespan (min)': float(comp.max()), 'On-time orders': int(sum(v <= 1e-6 for v in late.values())),
               'Priority-weighted tardiness': sum((6 - int(self.jobs[k]['Priority'])) * v for k, v in late.items())}
        for lab, t in THRESH.items():
            row[f'Orders late > {lab}'] = int(sum(v > t for v in late.values()))
        return row

    def run_scenario(self, urgent, fraction, methods, slack_override=None, cp_budget_s=12):
        """Run the chosen methods from the same EDD shop state. slack_override (minutes) moves only the urgent
        order's deadline so its estimated slack at arrival equals that value (stress test); it is restored after."""
        M = self.M
        methods = [m for m in ALL_METHODS if m in methods]
        with self.lock:
            arrival = self.arrival_time(urgent, fraction)
            uj = self.jobs[urgent]; original_due = uj['Absolute_Due_Time']
            results, schedules, log = [], {}, []
            try:
                if slack_override is not None:
                    uj['Absolute_Due_Time'] = arrival + self.min_work(uj) + float(slack_override)
                due = {k: float(j['Absolute_Due_Time']) for k, j in self.jobs.items()}
                edd = M.run_simulation('EDD', 'EDD', urgent, arrival)
                prefix = edd['schedule'].query('Start_Time < @arrival').copy()
                rel = {k: float(j['Release_Time']) for k, j in self.jobs.items()}; rel[urgent] = arrival
                state = dict(edd['state'])
                state['Later arrivals'] = sum(1 for k, t in rel.items() if k != urgent and t > arrival)
                for meth in methods:
                    t0 = time.time(); note = ''
                    try:
                        if meth in RULES or meth in self.policies:
                            pol = meth if meth in RULES else self.policies[meth]
                            run = M.run_simulation_policy(pol, 'EDD', urgent, arrival)
                            assert run['state_signature'] == edd['state_signature'], 'pre-arrival state differs'
                            plan = run['schedule'].rename(columns={'Start_Time': 'Start', 'Finish_Time': 'Finish'})[['Job_ID', 'Operation_Index', 'Machine', 'Start', 'Finish']]
                            M.verify_schedule(plan, urgent, arrival, prefix, rel, tol=1e-6)
                            note = 'Dispatching rule: decides online using only orders that have arrived'
                        else:
                            old = M.TIME_LIMIT_S; M.TIME_LIMIT_S = float(cp_budget_s)
                            try:
                                plan, steps, commitments, rel2 = M.rolling_run('app', urgent, arrival, True, edd['schedule'])
                            finally:
                                M.TIME_LIMIT_S = old
                            M.verify_schedule(plan, urgent, arrival, prefix, rel2); M.verify_commitments(plan, commitments)
                            note = (f"{len(steps)} replan(s); tardiness solves {', '.join(sorted({s['Primary_Status'] for s in steps}))}; "
                                    f"tie-break {', '.join(sorted({s['Secondary_Status'] for s in steps}))}; {cp_budget_s:g} s per solve")
                            log += [dict(s, Method=meth) for s in steps]
                        schedules[meth] = plan.assign(Method=meth)
                        results.append({'Method': meth, **self._kpis(plan, urgent, due), 'Schedule check': 'PASS',
                                        'Run time (s)': round(time.time() - t0, 2), 'Notes': note})
                    except M.PlanFailure as e:
                        results.append({'Method': meth, 'Schedule check': 'NOT RUN', 'Notes': f'Solver found no schedule: {e.args[0].get("Primary_Status")}'})
                    except ModuleNotFoundError as e:
                        if e.name != 'ortools':
                            raise
                        results.append({'Method': meth, 'Schedule check': 'NOT RUN', 'Notes': 'OR-Tools is required.'})
                    except AssertionError as e:
                        results.append({'Method': meth, 'Schedule check': 'FAIL', 'Notes': str(e)})
            finally:
                uj['Absolute_Due_Time'] = original_due
        info = {'Urgent order': urgent, 'Arrival fraction': fraction, 'Arrival (min)': arrival,
                'Original scenario': self.scenario_id(urgent, fraction) if slack_override is None else None,
                'Deadline changed': slack_override is not None, 'Urgent due (min)': due[urgent],
                'Custom dataset': not self.is_original, **state}
        return {'info': info, 'kpi': pd.DataFrame(results), 'schedules': schedules, 'arrival': arrival,
                'release': rel, 'due': due, 'priority': {k: int(j['Priority']) for k, j in self.jobs.items()},
                'machines': sorted(M.machine_map, key=lambda m: (int(''.join(ch for ch in m if ch.isdigit()) or 0), m)),
                'solver_log': pd.DataFrame(log)}

    # ---- extra analyses for the app ------------------------------------------------------------
    def sweep(self, urgent, methods, fractions=None, cp_budget_s=5, progress=None):
        """Run the same urgent order at several arrival points (default: the 16 original ones)."""
        fractions = fractions or ORIGINAL_FRACTIONS
        rows = []
        for n, f in enumerate(fractions):
            r = self.run_scenario(urgent, f, methods, cp_budget_s=cp_budget_s)
            for row in r['kpi'].to_dict('records'):
                rows.append({'Arrival point': f, 'Arrival day': r['arrival'] / 1440, **row})
            if progress: progress((n + 1) / len(fractions))
        return pd.DataFrame(rows)

    def utilization(self, res, method):
        """Share of time each machine is busy between the urgent arrival and the end of the schedule."""
        P = res['schedules'][method]; a = res['arrival']; end = P.Finish.max()
        span = max(end - a, 1e-9); out = []
        for m in res['machines']:
            q = P[P.Machine == m]
            busy = float((q.Finish.clip(lower=a) - q.Start.clip(lower=a)).clip(lower=0).sum())
            out.append({'Machine': m, 'Name': self.M.machine_map[m]['Machine_Name'], 'Utilization': busy / span,
                        'Operations after arrival': int((q.Start >= a).sum())})
        return pd.DataFrame(out)

    def stages(self):
        """Process stages and their machines, in route order."""
        names = {'P1': 'Printing', 'P2': 'Dry lamination', 'P3': 'Extrusion', 'P4': 'Slitting', 'P5': 'Bag making'}
        return [(p, names.get(p, p), list(machines)) for p, machines in self.M.process_to_machines.items()
                if machines and (p != 'P2b' or machines != self.M.process_to_machines.get('P2'))]

def best_per_kpi(kpi):
    ok = kpi[kpi['Schedule check'] == 'PASS'] if 'Schedule check' in kpi else kpi.iloc[0:0]
    out = {}
    for col, how in [('Total tardiness (min)', 'min'), ('Urgent order tardiness (min)', 'min'), ('Makespan (min)', 'min'), ('On-time orders', 'max')]:
        if ok.empty: break
        tgt = ok[col].min() if how == 'min' else ok[col].max()
        out[col] = (list(ok.loc[(ok[col] - tgt).abs() <= 0.01, 'Method']), tgt)
    return out
