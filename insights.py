"""Plain-language explanation of one scenario run ("What this means")."""
import pandas as pd
from engine import RULES, CPSAT, POLICY_NAMES
from ui import tfmt

SIMPLE = RULES + POLICY_NAMES

def _late_by_order(res, method):
    P = res['schedules'][method]; comp = P.groupby('Job_ID').Finish.max()
    return pd.Series({k: max(0.0, comp[k] - res['due'][k]) for k in comp.index})

def explain(res, sim, unit):
    i, k = res['info'], res['kpi']
    ok = k[k['Schedule check'] == 'PASS'].set_index('Method')
    if ok.empty:
        return 'No method produced a valid schedule.', []
    tt = ok['Total tardiness (min)']; ut = ok['Urgent order tardiness (min)']; ms = ok['Makespan (min)']
    pts = []
    u = i['Urgent order']; uj = sim.jobs[u]
    if i['Urgent_Slack'] < 0:
        pts.append(f"**{u} cannot be on time.** Even with no waiting, its remaining work is "
                   f"{tfmt(-i['Urgent_Slack'], unit)} longer than the time left before its due date.")
    else:
        pts.append(f"**{u} can be on time.** It has {tfmt(i['Urgent_Slack'], unit)} to spare if it is scheduled well.")
    if i['Later arrivals']:
        pts.append(f"{i['Later arrivals']} more orders arrive after the urgent order, so the dispatching rules and CP-SAT must react to them as they come.")
    if tt.max() <= 1e-6:
        pts.append('**Every method finishes all orders on time.** In this scenario the choice of method makes no difference to lateness.')
        return '**All methods deliver everything on time.**', pts
    best = tt[tt <= tt.min() + 0.01].index.tolist(); best_v = tt.min()
    head = f"**{' and '.join(best)}** {'give' if len(best) > 1 else 'gives'} the lowest total lateness: **{tfmt(best_v, unit)}**."
    simple = tt[[m for m in tt.index if m in SIMPLE]]
    if CPSAT in tt.index and len(simple):
        sb = simple.idxmin(); sv = simple.min()
        if tt[CPSAT] < sv - 0.01:
            red = (sv - tt[CPSAT]) / sv * 100 if sv > 0 else 0
            pts.append(f"The optimizer (CP-SAT) cuts total lateness to {tfmt(tt[CPSAT], unit)}, compared with {tfmt(sv, unit)} for the best simple rule "
                       f"({sb}): **{red:.0f}% less**.")
        elif abs(tt[CPSAT] - sv) <= 0.01:
            pts.append(f"The best simple rule ({sb}) matches the optimizer here, so a simple rule is enough in this scenario.")
        else:
            pts.append(f"Here the simple rule {sb} beats Rolling CP-SAT. CP-SAT only optimises the orders it can see at each moment, "
                       f"so orders arriving later can make its earlier decisions look worse.")
    if 'EDD' in tt.index and tt['EDD'] > 0:
        others = [m for m in best if m != 'EDD']
        if others:
            pts.append(f"Compared with EDD (the usual 'earliest deadline first' rule), {others[0]} reduces total lateness by **{(tt['EDD'] - best_v) / tt['EDD'] * 100:.0f}%**.")
    uv = ut[ut <= ut.min() + 0.01].index.tolist()
    if ut.max() <= 1e-6:
        pts.append(f"The urgent order {u} finishes on time with every method.")
    elif ut.min() <= 1e-6:
        pts.append(f"The urgent order {u} finishes on time with {', '.join(uv)}, but is late with {', '.join(m for m in ut.index if ut[m] > 1e-6)}.")
    else:
        pts.append(f"The urgent order {u} is late with every method; the smallest delay is {tfmt(ut.min(), unit)} ({', '.join(uv)}).")
    ref = simple.idxmin() if len(simple) else tt.idxmin()
    lo = _late_by_order(res, ref); tot = lo.sum()
    if tot > 0:
        top = lo.idxmax(); share = lo[top] / tot * 100; j = sim.jobs[top]
        avg = sum(x['Running_Meter'] for x in sim.jobs.values()) / len(sim.jobs)
        size = f", {j['Running_Meter'] / avg:.1f}× the average order size" if j['Running_Meter'] > 1.5 * avg else ''
        pts.append(f"With {ref}, **{share:.0f}% of all lateness comes from order {top}** (priority {int(j['Priority'])}, "
                   f"{j['Running_Meter']:,.0f} m{size}). Late orders in total: {int((lo > 1e-6).sum())} of {len(lo)}.")
    fastest = ms.idxmin()
    pts.append(f"All orders are finished earliest with {fastest} ({tfmt(ms.min(), unit)} after the start of the order book).")
    if CPSAT in ok.index and 'UNKNOWN' in str(ok.loc[CPSAT, 'Notes']):
        pts.append('Note: one CP-SAT tie-break step hit its time limit, so its finish time may vary between runs. Its lateness does not.')
    return head, pts
