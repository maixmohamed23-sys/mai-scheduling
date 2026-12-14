"""Mai scheduling simulator: validated code extracted from Mai_CP_SAT_v6_Colab.ipynb.
DO NOT EDIT BY HAND: regenerate with make_mai_sim.py. Each block below is copied verbatim from the
notebook cell named in its banner, so the app runs exactly the code that produced the thesis results.
Source notebook SHA-256: 3eed8937f3b7497cab0e73afcd801d4184b35d8292ccb56a7ab7128889cdef25
"""
import os as _os
from pathlib import Path as _Path
_HERE = _Path(__file__).resolve().parent
ZIP_NAME = _os.environ.get('MAI_DATA_ZIP', str(_HERE / 'Data for Flexible Packaging Scheduling.zip'))
_WORK = _Path(_os.environ.get("MAI_WORKDIR", str(_HERE)))

# ====================================================================================================
# Verbatim from notebook cell 3: data loading
# ====================================================================================================
import zipfile
from pathlib import Path
from collections import defaultdict
import copy
import json

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

extract_dir = _WORK / "mai_final_scheduling_data"
extract_dir.mkdir(exist_ok=True)

with zipfile.ZipFile(ZIP_NAME, "r") as z:
    if sum(entry.file_size for entry in z.infolist()) > 100_000_000:
        raise ValueError("Dataset expands beyond the supported size.")
    names = set()
    for entry in z.infolist():
        file = Path(entry.filename).name
        if file.lower().endswith(".xlsx"):
            if file in names:
                raise ValueError(f"Duplicate workbook: {file}")
            names.add(file)
            (extract_dir / file).write_bytes(z.read(entry))

xlsx_files = list(extract_dir.rglob("*.xlsx"))

def find_file(prefix):
    matches = [p for p in xlsx_files if p.name.startswith(prefix)]
    if not matches:
        raise FileNotFoundError(f"Could not find source file starting with {prefix}")
    return matches[0]

machine_raw = pd.read_excel(find_file("1-Machine"), header=1)
routing_raw = pd.read_excel(find_file("3-Routing"), header=1)
product_raw = pd.read_excel(find_file("5-Product Type"), header=1)
order_raw = pd.read_excel(find_file("6-Data Order"), header=1)

machines = machine_raw.rename(columns={
    "No": "Machine_No",
    "Machine Name": "Machine_Name",
    "Code": "Machine_Code",
    "Color": "Max_Colors",
    "MinSpeed": "Min_Speed",
    "Ratio Speed": "Ratio_Speed",
    "SetupTime": "Setup_Time"
}).copy()

routings = routing_raw.rename(columns={
    "No": "Routing_ID",
    "Routing": "Routing_String"
}).copy()

products = product_raw.rename(columns={
    "No": "Product_Type",
    "Lebar Bahan": "Width_Code",
    "Jumlah Warna": "Colors",
    "Routing": "Routing_ID"
}).copy()

orders = order_raw.rename(columns={
    "No": "Job_No",
    "Prioritas": "Priority",
    "Tipe Produk": "Product_Type",
    "Running Meter": "Running_Meter",
    "InDate": "InDate",
    "Deadline": "Deadline",
    "Day": "Days_Available",
    "Due Dates": "Due_Dates_Relative_Minutes"
}).copy()

orders["Job_ID"] = "J" + orders["Job_No"].astype(int).astype(str)

def to_datetime_from_excel_or_date(series):
    if pd.api.types.is_datetime64_any_dtype(series):
        return pd.to_datetime(series)

    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().all():
        return pd.to_datetime(numeric, unit="D", origin="1899-12-30")

    return pd.to_datetime(series)

orders["InDate_DT"] = to_datetime_from_excel_or_date(orders["InDate"])
orders["Deadline_DT"] = to_datetime_from_excel_or_date(orders["Deadline"])

SIM_START = orders["InDate_DT"].min()

orders["Release_Time"] = (
    (orders["InDate_DT"] - SIM_START).dt.total_seconds() / 60
)

orders["Absolute_Due_Time"] = (
    (orders["Deadline_DT"] - SIM_START).dt.total_seconds() / 60
)

relative_due_check = (
    (orders["Deadline_DT"] - orders["InDate_DT"]).dt.total_seconds() / 60
)

max_due_difference = (
    relative_due_check - orders["Due_Dates_Relative_Minutes"]
).abs().max()

assert max_due_difference < 0.01

print("Machines:", len(machines))
print("Routings:", len(routings))
print("Product types:", len(products))
print("Orders:", len(orders))
print("Due-date consistency: PASS")


# ====================================================================================================
# Verbatim from notebook cell 4: routes, machines, eligibility
# ====================================================================================================
routing_map = {
    int(row.Routing_ID): str(row.Routing_String).split("-")
    for row in routings.itertuples()
}

product_map = {
    int(row.Product_Type): {
        "Width_Code": int(row.Width_Code),
        "Colors": int(row.Colors),
        "Routing_ID": int(row.Routing_ID)
    }
    for row in products.itertuples()
}

machine_map = {
    str(row.Machine_Code): {
        "Machine_Name": str(row.Machine_Name),
        "Max_Colors": None if pd.isna(row.Max_Colors) else int(row.Max_Colors),
        "Min_Speed": float(row.Min_Speed),
        "Ratio_Speed": float(row.Ratio_Speed),
        "Setup_Time": float(row.Setup_Time)
    }
    for row in machines.itertuples()
}

def infer_process(machine_name):
    name = machine_name.lower()

    if "printing" in name:
        return "P1"
    if "drylaminasi" in name:
        return "P2"
    if "extrusion" in name:
        return "P3"
    if "sliting" in name:
        return "P4"
    if "bag making" in name:
        return "P5"

    raise ValueError(f"Unknown machine group: {machine_name}")

process_to_machines = defaultdict(list)

for row in machines.itertuples():
    stage = str(row.Stage).strip() if hasattr(row, "Stage") else infer_process(row.Machine_Name)
    process_to_machines[stage].append(str(row.Machine_Code))

process_to_machines.setdefault("P2b", list(process_to_machines.get("P2", [])))

order_records = orders.to_dict("records")

def route_for(job):
    product = product_map[int(job["Product_Type"])]
    return routing_map[product["Routing_ID"]]

def eligible_machines(job, process_code):
    product = product_map[int(job["Product_Type"])]
    candidates = list(process_to_machines[process_code])

    if process_code == "P1":
        required_colors = product["Colors"]
        candidates = [
            machine
            for machine in candidates
            if machine_map[machine]["Max_Colors"] >= required_colors
        ]

    if not candidates:
        raise ValueError(
            f"No eligible machine for {job['Job_ID']} process {process_code}"
        )

    return candidates

def processing_minutes(job, machine_code):
    machine = machine_map[machine_code]
    return (
        float(job["Running_Meter"])
        / machine["Min_Speed"]
        * machine["Ratio_Speed"]
    )

for process_code in ["P1", "P2", "P2b", "P3", "P4", "P5"]:
    print(process_code, "->", process_to_machines[process_code])


# ====================================================================================================
# Verbatim from notebook cell 5: event-driven simulator run_simulation
# ====================================================================================================
def run_simulation(
    post_rule,
    pre_rule=None,
    urgent_job_id=None,
    urgent_arrival_time=None
):
    jobs = copy.deepcopy(order_records)

    if pre_rule is None:
        pre_rule = post_rule

    if urgent_job_id is not None:
        urgent_job = next(
            job for job in jobs
            if job["Job_ID"] == urgent_job_id
        )
        urgent_job["Original_Release_Time"] = float(urgent_job["Release_Time"])
        urgent_job["Release_Time"] = float(urgent_arrival_time)
        urgent_job["Is_Urgent"] = True

    for job in jobs:
        job.setdefault("Is_Urgent", False)
        job["Next_Op"] = 0
        job["Status"] = "unreleased"
        job["Ready_Since"] = None
        job["Completion_Time"] = None

    machine_state = {
        machine_code: {
            "Busy": False,
            "Busy_Until": 0.0,
            "Current_Job": None,
            "Current_Process": None,
            "Last_Product": None,
            "Busy_Time": 0.0
        }
        for machine_code in machine_map
    }

    schedule = []
    captured_state = None
    captured_signature = None
    EPS = 1e-8

    def active_rule(now):
        if (
            urgent_job_id is not None
            and now >= urgent_arrival_time - EPS
        ):
            return post_rule
        return pre_rule

    def release_jobs(now):
        for job in jobs:
            if (
                job["Status"] == "unreleased"
                and float(job["Release_Time"]) <= now + EPS
            ):
                job["Status"] = "ready"
                job["Ready_Since"] = float(job["Release_Time"])

    def complete_operations(now):
        for machine_code, state in machine_state.items():
            if state["Busy"] and state["Busy_Until"] <= now + EPS:
                job = next(
                    j for j in jobs
                    if j["Job_ID"] == state["Current_Job"]
                )

                job["Next_Op"] += 1

                if job["Next_Op"] >= len(route_for(job)):
                    job["Status"] = "completed"
                    job["Completion_Time"] = state["Busy_Until"]
                    job["Ready_Since"] = None
                else:
                    job["Status"] = "ready"
                    job["Ready_Since"] = state["Busy_Until"]

                state["Busy"] = False
                state["Current_Job"] = None
                state["Current_Process"] = None
                state["Busy_Until"] = now

    def estimate_job_minimum_remaining_time(job):
        total = 0.0

        for op_index in range(int(job["Next_Op"]), len(route_for(job))):
            process_code = route_for(job)[op_index]
            candidate_times = [
                machine_map[machine]["Setup_Time"]
                + processing_minutes(job, machine)
                for machine in eligible_machines(job, process_code)
            ]
            total += min(candidate_times)

        return total

    def capture_shop_state(now):
        urgent_job = next(
            job for job in jobs
            if job["Job_ID"] == urgent_job_id
        )

        busy_machine_details = sorted([
            (
                machine,
                state["Current_Job"],
                state["Current_Process"],
                round(state["Busy_Until"], 6)
            )
            for machine, state in machine_state.items()
            if state["Busy"]
        ])

        job_status_details = sorted([
            (
                job["Job_ID"],
                job["Status"],
                int(job["Next_Op"]),
                None if job["Ready_Since"] is None
                else round(float(job["Ready_Since"]), 6)
            )
            for job in jobs
        ])

        released_jobs = [
            job for job in jobs
            if job["Status"] != "unreleased"
        ]

        completed_jobs = [
            job for job in jobs
            if job["Status"] == "completed"
        ]

        ready_jobs = [
            job for job in jobs
            if job["Status"] == "ready"
        ]

        remaining_operations = sum(
            len(route_for(job)) - int(job["Next_Op"])
            for job in jobs
            if job["Status"] != "completed"
        )

        remaining_workload = sum(
            estimate_job_minimum_remaining_time(job)
            for job in released_jobs
            if job["Status"] != "completed"
        )

        urgent_estimated_time = estimate_job_minimum_remaining_time(urgent_job)
        urgent_time_to_due = float(urgent_job["Absolute_Due_Time"]) - now
        urgent_slack = urgent_time_to_due - urgent_estimated_time

        state_features = {
            "State_Time": now,
            "Released_Jobs": len(released_jobs),
            "Completed_Jobs": len(completed_jobs),
            "Ready_Jobs": len(ready_jobs),
            "Busy_Machines": len(busy_machine_details),
            "Remaining_Operations": remaining_operations,
            "Remaining_Workload_Est_Min": remaining_workload,
            "Urgent_Job_ID": urgent_job_id,
            "Urgent_Priority": int(urgent_job["Priority"]),
            "Urgent_Running_Meter": float(urgent_job["Running_Meter"]),
            "Urgent_Time_To_Due": urgent_time_to_due,
            "Urgent_Est_Min_Proc_Setup": urgent_estimated_time,
            "Urgent_Slack": urgent_slack
        }

        signature = json.dumps({
            "time": round(now, 6),
            "busy_machines": busy_machine_details,
            "job_status": job_status_details,
            "last_product": sorted([
                (machine, machine_state[machine]["Last_Product"])
                for machine in machine_state
            ])
        }, sort_keys=True)

        return state_features, signature

    current_time = min(float(job["Release_Time"]) for job in jobs)
    state_already_captured = False

    while True:
        complete_operations(current_time)
        release_jobs(current_time)

        if (
            urgent_job_id is not None
            and not state_already_captured
            and abs(current_time - urgent_arrival_time) < 1e-6
        ):
            captured_state, captured_signature = capture_shop_state(current_time)
            state_already_captured = True

        while True:
            feasible = []

            for job in jobs:
                if job["Status"] != "ready":
                    continue

                process_code = route_for(job)[int(job["Next_Op"])]

                free_machines = [
                    machine
                    for machine in eligible_machines(job, process_code)
                    if not machine_state[machine]["Busy"]
                ]

                if not free_machines:
                    continue

                machine_options = []

                for machine in free_machines:
                    setup_time = float(machine_map[machine]["Setup_Time"])
                    proc_time = processing_minutes(job, machine)
                    finish_time = current_time + setup_time + proc_time

                    machine_options.append(
                        (finish_time, machine, setup_time, proc_time)
                    )

                finish_time, machine, setup_time, proc_time = min(machine_options)

                feasible.append({
                    "job": job,
                    "process": process_code,
                    "machine": machine,
                    "setup_time": setup_time,
                    "processing_time": proc_time,
                    "finish_time": finish_time
                })

            if not feasible:
                break

            rule = active_rule(current_time)

            if rule == "FIFO":
                selected = min(
                    feasible,
                    key=lambda x: (
                        float(x["job"]["Ready_Since"]),
                        int(x["job"]["Job_No"])
                    )
                )

            elif rule == "EDD":
                selected = min(
                    feasible,
                    key=lambda x: (
                        float(x["job"]["Absolute_Due_Time"]),
                        int(x["job"]["Priority"]),
                        int(x["job"]["Job_No"])
                    )
                )

            elif rule == "SPT":
                selected = min(
                    feasible,
                    key=lambda x: (
                        x["processing_time"],
                        int(x["job"]["Job_No"])
                    )
                )

            elif rule in ("Least Slack", "Critical Ratio"):
                def urgency_key(candidate):
                    job = candidate["job"]
                    remaining = estimate_job_minimum_remaining_time(job)
                    time_to_due = float(job["Absolute_Due_Time"]) - current_time
                    score = (time_to_due - remaining if rule == "Least Slack"
                             else time_to_due / remaining)
                    return score, float(job["Absolute_Due_Time"]), int(job["Job_No"])

                selected = min(feasible, key=urgency_key)

            else:
                raise ValueError(f"Unknown dispatching rule: {rule}")

            job = selected["job"]
            machine = selected["machine"]

            job["Status"] = "running"

            machine_state[machine]["Busy"] = True
            machine_state[machine]["Busy_Until"] = selected["finish_time"]
            machine_state[machine]["Current_Job"] = job["Job_ID"]
            machine_state[machine]["Current_Process"] = selected["process"]
            machine_state[machine]["Last_Product"] = int(job["Product_Type"])
            machine_state[machine]["Busy_Time"] += (
                selected["setup_time"] + selected["processing_time"]
            )

            schedule.append({
                "Job_ID": job["Job_ID"],
                "Product_Type": int(job["Product_Type"]),
                "Priority": int(job["Priority"]),
                "Is_Urgent": bool(job["Is_Urgent"]),
                "Process": selected["process"],
                "Operation_Index": int(job["Next_Op"]) + 1,
                "Machine": machine,
                "Start_Time": current_time,
                "Setup_Time": selected["setup_time"],
                "Processing_Time": selected["processing_time"],
                "Finish_Time": selected["finish_time"],
                "Dispatch_Rule": rule
            })

        if all(job["Status"] == "completed" for job in jobs):
            break

        next_events = []

        for state in machine_state.values():
            if state["Busy"] and state["Busy_Until"] > current_time + EPS:
                next_events.append(state["Busy_Until"])

        for job in jobs:
            if (
                job["Status"] == "unreleased"
                and float(job["Release_Time"]) > current_time + EPS
            ):
                next_events.append(float(job["Release_Time"]))

        if not next_events:
            raise RuntimeError("Simulation deadlock detected.")

        current_time = min(next_events)

    schedule_df = pd.DataFrame(schedule)

    completion_times = {
        job["Job_ID"]: float(job["Completion_Time"])
        for job in jobs
    }

    tardiness = {
        job["Job_ID"]: max(
            0.0,
            completion_times[job["Job_ID"]]
            - float(job["Absolute_Due_Time"])
        )
        for job in jobs
    }

    makespan = max(completion_times.values())
    total_tardiness = sum(tardiness.values())
    total_busy_time = sum(
        state["Busy_Time"] for state in machine_state.values()
    )

    urgent_tardiness = (
        np.nan
        if urgent_job_id is None
        else tardiness[urgent_job_id]
    )

    return {
        "schedule": schedule_df,
        "state": captured_state,
        "state_signature": captured_signature,
        "kpis": {
            "Makespan_Minutes": makespan,
            "Total_Tardiness_Minutes": total_tardiness,
            "Mean_Tardiness_Minutes": total_tardiness / len(jobs),
            "On_Time_Jobs": sum(value <= EPS for value in tardiness.values()),
            "On_Time_Rate": (
                sum(value <= EPS for value in tardiness.values())
                / len(jobs)
            ),
            "Urgent_Job_Tardiness": urgent_tardiness,
            "Average_Busy_Utilization": (
                total_busy_time
                / (makespan * len(machine_state))
            )
        }
    }


# ====================================================================================================
# Verbatim from notebook cell 21: logged rolling CP-SAT planner and schedule verifier
# ====================================================================================================
# Study v3, part 2: logged rolling planner and an independent schedule verifier.
# The CP-SAT model below is the v2 tie-break model (cell 13) unchanged: same variables,
# same tick rounding, same objective, same 12 s / 4-worker budget per solve, and the
# makespan tie-break runs only when the tardiness solve is proven OPTIMAL.
# Changes: every solve is logged (status, wall time, objective, bound), and a solve
# that returns no schedule raises PlanFailure, which is recorded instead of stopping the study.
import math, csv, io, time, hashlib, json

SCALE = 1000
TIME_LIMIT_S = 12
NUM_WORKERS = 4

def tick(minutes):
    return math.ceil(float(minutes)*SCALE - 1e-7)

class PlanFailure(Exception):
    pass

def plan_visible_logged(prefix, visible, arrival, urgent_job_id, use_tie_break):
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    horizon = tick(arrival) + sum(max(tick(processing_minutes(job,k)+machine_map[k]['Setup_Time']) for k in eligible_machines(job,proc)) for job in visible for proc in route_for(job)) + max([0]+[tick(r.Finish_Time)-tick(arrival) for r in prefix.itertuples()]) + 1
    machine_intervals = {machine: [] for machine in machine_map}
    fixed, decisions, final, delays = {}, [], {}, {}
    for row in prefix.itertuples():
        completion = tick(row.Finish_Time)
        fixed[row.Job_ID, row.Operation_Index] = completion
        if completion > tick(arrival):
            machine_intervals[row.Machine].append(model.new_fixed_size_interval_var(
                tick(arrival), completion-tick(arrival), f'busy_{row.Machine}'))
    for job in visible:
        key = job['Job_ID']
        release = arrival if key == urgent_job_id else job['Release_Time']
        earliest = tick(max(arrival, release))
        previous = earliest
        for index, process in enumerate(route_for(job), 1):
            if (key,index) in fixed:
                previous = fixed[key,index]
                continue
            start = model.new_int_var(earliest, horizon, f'start_{key}_{index}')
            end = model.new_int_var(0, horizon, f'end_{key}_{index}')
            model.add(start >= previous)
            alternatives = []
            for machine in eligible_machines(job, process):
                duration = tick(processing_minutes(job,machine) + machine_map[machine]['Setup_Time'])
                selected = model.new_bool_var(f'use_{key}_{index}_{machine}')
                alternatives.append(selected)
                machine_intervals[machine].append(model.new_optional_interval_var(
                    start,duration,end,selected,f'operation_{key}_{index}_{machine}'))
                decisions.append((selected,key,index,machine,start,end,duration))
            model.add_exactly_one(alternatives)
            previous = end
        final[key] = previous
        delays[key] = model.new_int_var(0,horizon,f'tardiness_{key}')
        model.add_max_equality(delays[key],[0,previous-tick(job['Absolute_Due_Time'])])
    for intervals in machine_intervals.values():
        model.add_no_overlap(intervals)
    last = model.new_int_var(0,horizon,'last_finish')
    model.add_max_equality(last,list(final.values()))
    model.minimize(sum(delays.values()))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = TIME_LIMIT_S
    solver.parameters.num_workers = NUM_WORKERS
    status = solver.solve(model)
    info = {'Decision_Time': arrival, 'Visible_Jobs': len(visible),
            'Primary_Status': solver.status_name(status), 'Primary_Wall_s': solver.wall_time,
            'Primary_Objective_min': None, 'Primary_Bound_min': None,
            'Secondary_Status': 'SKIPPED', 'Secondary_Wall_s': 0.0,
            'Secondary_Makespan_min': None, 'Secondary_Bound_min': None}
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        info['Validate'] = model.validate()
        raise PlanFailure(info)
    info['Primary_Objective_min'] = solver.objective_value / SCALE
    info['Primary_Bound_min'] = solver.best_objective_bound / SCALE
    if use_tie_break and status == cp_model.OPTIMAL:
        total = sum(delays.values())
        model.add(total == sum(solver.value(v) for v in delays.values()))
        model.minimize(last)
        second = cp_model.CpSolver()
        second.parameters.max_time_in_seconds = TIME_LIMIT_S
        second.parameters.num_workers = NUM_WORKERS
        secondary = second.solve(model)
        info['Secondary_Status'] = second.status_name(secondary)
        info['Secondary_Wall_s'] = second.wall_time
        if secondary in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            info['Secondary_Makespan_min'] = second.objective_value / SCALE
            info['Secondary_Bound_min'] = second.best_objective_bound / SCALE
            solver = second
    rows = [[r.Job_ID,r.Operation_Index,r.Machine,tick(r.Start_Time),tick(r.Finish_Time)]
            for r in prefix.itertuples()]
    for selected,key,index,machine,start,end,duration in decisions:
        if solver.value(selected):
            left,right = solver.value(start),solver.value(end)
            assert right-left == duration
            rows.append([key,index,machine,left,right])
    return pd.DataFrame(rows,columns=['Job_ID','Operation_Index','Machine','Start','Finish']), info

def rolling_run(scenario_id, job_id, arrival, use_tie_break, edd_schedule):
    """Rolling replanning from the shared EDD state. Returns executed plan (minutes) and step log."""
    known_prefix = edd_schedule.query('Start_Time < @arrival').copy()
    release_times = {j['Job_ID']: float(j['Release_Time']) for j in order_records}
    release_times[job_id] = arrival
    events = sorted({arrival, *(t for t in release_times.values() if t > arrival)})
    log, commitments = [], []
    for k, now in enumerate(events):
        visible = [j for j in order_records if release_times[j['Job_ID']] <= now]
        plan, info = plan_visible_logged(known_prefix, visible, now, job_id, use_tie_break)
        assert set(plan.Job_ID) <= {j['Job_ID'] for j in visible}
        info['Step'] = k
        log.append(info)
        if k + 1 < len(events):
            # Commit only operations that begin before the next reveal (v2 semantics).
            known_prefix = plan[plan.Start < tick(events[k+1])].rename(
                columns={'Start':'Start_Time','Finish':'Finish_Time'}).copy()
            known_prefix[['Start_Time','Finish_Time']] /= SCALE
            commitments.append(plan[plan.Start < tick(events[k+1])].copy())
    plan = plan.copy()
    plan[['Start','Finish']] = plan[['Start','Finish']] / SCALE
    return plan, log, commitments, release_times

def verify_schedule(plan, job_id, arrival, edd_prefix, release_times, tol=0.0015):
    """Independent feasibility check on an executed schedule in minutes.
    Checks: every operation once, route order, eligible machine, duration, precedence,
    release (urgent order released at arrival), no machine overlap, and the frozen
    pre-arrival EDD history preserved. tol absorbs the 0.001-minute upward rounding."""
    p = plan.copy()
    assert not p.duplicated(['Job_ID','Operation_Index']).any(), 'duplicate operation'
    hist = {(r.Job_ID, r.Operation_Index): r for r in edd_prefix.itertuples()}
    for j in order_records:
        key = j['Job_ID']; route = route_for(j)
        ops = p[p.Job_ID == key].sort_values('Operation_Index')
        assert ops.Operation_Index.tolist() == list(range(1, len(route)+1)), f'{key} route incomplete'
        prev_finish = None
        for r in ops.itertuples():
            assert r.Machine in eligible_machines(j, route[r.Operation_Index-1]), f'{key} ineligible machine'
            if (key, r.Operation_Index) in hist:
                h = hist[key, r.Operation_Index]
                assert h.Machine == r.Machine and abs(h.Start_Time-r.Start) <= tol and abs(h.Finish_Time-r.Finish) <= tol, f'{key} frozen history changed'
            else:
                assert r.Start >= arrival - 1e-6, f'{key} new decision before arrival'
                dur = processing_minutes(j, r.Machine) + machine_map[r.Machine]['Setup_Time']
                assert abs((r.Finish - r.Start) - dur) <= tol, f'{key} duration mismatch'
            if prev_finish is not None:
                assert r.Start >= prev_finish - 1e-6, f'{key} precedence violated'
            prev_finish = r.Finish
        assert ops.Start.iloc[0] >= release_times[key] - 1e-6, f'{key} started before release'
    for m, ops in p.groupby('Machine'):
        ops = ops.sort_values('Start')
        assert (ops.Start.to_numpy()[1:] >= ops.Finish.to_numpy()[:-1] - 1e-6).all(), f'{m} overlap'
    for key, ops in hist.items():
        assert ((p.Job_ID == key[0]) & (p.Operation_Index == key[1])).any(), 'history missing'
    due = {j['Job_ID']: float(j['Absolute_Due_Time']) for j in order_records}
    comp = p.groupby('Job_ID').Finish.max()
    tard = {k: max(0.0, comp[k]-due[k]) for k in comp.index}
    return {'Total tardiness (min)': sum(tard.values()),
            'Urgent order tardiness (min)': tard[job_id],
            'Makespan (min)': float(comp.max()),
            'Late orders': sum(v > 1e-5 for v in tard.values())}

def verify_commitments(plan, commitments):
    """Operations committed at each replan stay unchanged in the executed plan."""
    final = plan.set_index(['Job_ID','Operation_Index'])
    for c in commitments:
        for r in c.itertuples():
            f = final.loc[(r.Job_ID, r.Operation_Index)]
            assert f.Machine == r.Machine and abs(f.Start*SCALE - r.Start) < 1e-3 and abs(f.Finish*SCALE - r.Finish) < 1e-3, 'commitment changed'
print('Solver budget per solve:', TIME_LIMIT_S, 's,', NUM_WORKERS, 'workers')


# ====================================================================================================
# Verbatim from notebook cell 28 (definitions only): policy hook run_simulation_policy
# ====================================================================================================
# Study v4, part 3: policy hook in the existing simulator, decision-time features, expert labels.
# run_simulation_policy is generated from the source of run_simulation (cell 5) with two textual changes:
# a dispatching "rule" may be a callable that picks one candidate from the simulator's own feasible set,
# and the schedule records that callable's name. Everything else (event loop, release, machine choice
# by earliest finish among free eligible machines, EDD before the urgent arrival) is the original code.
import inspect, textwrap
try:
    _src = inspect.getsource(run_simulation)
except (OSError, TypeError):
    _src = RUN_SIMULATION_SOURCE  # set by non-notebook harnesses
assert _src.lstrip().startswith('def run_simulation(')
_src = _src.replace('def run_simulation(', 'def run_simulation_policy(', 1)
_hook = '''            elif callable(rule):
                selected = rule(feasible, current_time, jobs)

            else:
                raise ValueError(f"Unknown dispatching rule: {rule}")'''
assert _src.count('''            else:
                raise ValueError(f"Unknown dispatching rule: {rule}")''') == 1
_src = _src.replace('''            else:
                raise ValueError(f"Unknown dispatching rule: {rule}")''', _hook)
assert _src.count('"Dispatch_Rule": rule') == 1
_src = _src.replace('"Dispatch_Rule": rule', '"Dispatch_Rule": getattr(rule, "rule_name", rule)')
exec(_src, globals())

def remaining_estimate(job):
    """Same minimum remaining setup+processing estimate the simulator uses for Least Slack."""
    return sum(min(machine_map[m]['Setup_Time'] + processing_minutes(job, m) for m in eligible_machines(job, p))
               for p in route_for(job)[int(job['Next_Op']):])

KPI = ['Total tardiness (min)', 'Urgent order tardiness (min)', 'Makespan (min)']
PROCESSES = ['P1', 'P2', 'P2b', 'P3', 'P4', 'P5']
FEATURES = ['days_to_due', 'slack_days', 'critical_ratio', 'op_time_days', 'remaining_days', 'remaining_ops',
            'route_progress', 'wait_days', 'is_urgent', 'priority_raw', 'already_late',
            'rank_due', 'rank_slack', 'rank_op_time', 'rank_wait', 'n_candidates'] + [f'proc_{p}' for p in PROCESSES]

def candidate_features(feasible, now, jobs):
    """Features of each feasible ready operation, using only what the shop knows at `now`:
    released orders' due dates, routes, quantities and progress, the urgent flag, the raw Prioritas value,
    and machine availability. Future releases and future processing outcomes are never used."""
    rows = []
    for c in feasible:
        j = c['job']; rem = remaining_estimate(j); due = float(j['Absolute_Due_Time']) - now
        rows.append({'days_to_due': due / 1440, 'slack_days': (due - rem) / 1440,
                     'critical_ratio': float(np.clip(due / rem, -5, 5)) if rem > 0 else 5.0,
                     'op_time_days': (c['setup_time'] + c['processing_time']) / 1440, 'remaining_days': rem / 1440,
                     'remaining_ops': len(route_for(j)) - int(j['Next_Op']),
                     'route_progress': int(j['Next_Op']) / len(route_for(j)),
                     'wait_days': (now - float(j['Ready_Since'])) / 1440, 'is_urgent': float(bool(j['Is_Urgent'])),
                     'priority_raw': float(j['Priority']), 'already_late': float(due < 0),
                     **{f'proc_{p}': float(c['process'] == p) for p in PROCESSES}})
    X = pd.DataFrame(rows)
    n = len(X)
    for col, src in [('rank_due', 'days_to_due'), ('rank_slack', 'slack_days'), ('rank_op_time', 'op_time_days'), ('rank_wait', 'wait_days')]:
        X[col] = (X[src].rank(method='average') - 1) / max(n - 1, 1)
    X['n_candidates'] = float(n)
    return X[FEATURES]

def expert_label_policy(expert_plan, log_rows, scenario_id):
    """Follow the CP-SAT expert inside the simulator. At each decision the label is the ready operation the
    expert plan starts earliest (ties: the expert's machine is the one the simulator offers, then job number)."""
    start_of = {(r.Job_ID, int(r.Operation_Index)): (r.Start, r.Machine) for r in expert_plan.itertuples()}
    def policy(feasible, now, jobs):
        keys = []
        for c in feasible:
            st, mach = start_of[(c['job']['Job_ID'], int(c['job']['Next_Op']) + 1)]
            keys.append((st, mach != c['machine'], int(c['job']['Job_No'])))
        best = min(range(len(keys)), key=lambda i: keys[i])
        X = candidate_features(feasible, now, jobs)
        X['label'] = 0; X.iloc[best, X.columns.get_loc('label')] = 1
        X['decision'] = len(log_rows); X['scenario'] = scenario_id; X['time'] = now
        log_rows.append(X)
        return feasible[best]
    policy.rule_name = 'Expert-following'
    return policy

def model_policy(scorer, name):
    def policy(feasible, now, jobs):
        if len(feasible) == 1:
            return feasible[0]
        s = scorer(candidate_features(feasible, now, jobs))
        return feasible[int(np.argmax(s))]
    policy.rule_name = name
    return policy



# ====================================================================================================
# Verbatim from notebook cell 36 (definitions only): priority-aware policies ATC and Priority-first LS
# ====================================================================================================
# Study v6: priority-aware dispatching, tested against the existing baseline on all 944 scenarios.
# Basis: supervisor approval (2026-12-01) that Prioritas 1 = most urgent, consistent with the dataset authors'
# tie-break (Tarigan et al., 2025). Original values 1-5 are kept; the weights below are a documented mapping.
# Fixed before any run (no tuning):
#   Weight w = 6 - Prioritas (1 -> 5, ..., 5 -> 1). Sensitivity mapping: w = 1 / Prioritas.
#   ATC  (Apparent Tardiness Cost; Vepsalainen & Morton 1987), job-shop form with K = 2:
#        index = (w / op_time) * exp(-max(slack, 0) / (K * mean op_time of the candidates)); pick the highest.
#        slack = due - now - estimated remaining work (the same estimate Least Slack uses).
#   Priority-first Least Slack: pick the lowest Prioritas; ties -> least slack -> due date -> job number.
# Baselines: EDD (current tie-break: due, Prioritas, job) and Least Slack, unchanged.
# Matched: every rule starts from the same EDD history at the urgent arrival (state signature asserted).
# Every executed schedule is validated with verify_schedule.
import math, csv, io, zipfile
from pathlib import Path
import matplotlib.pyplot as plt
ATC_K = 2.0
WEIGHT = {p: 6 - p for p in range(1, 6)}
WEIGHT_ALT = {p: 1 / p for p in range(1, 6)}

def atc_policy(feasible, now, jobs):
    ops = [c['setup_time'] + c['processing_time'] for c in feasible]
    pbar = max(np.mean(ops), 1e-9)
    def index(c, op):
        j = c['job']; slack = float(j['Absolute_Due_Time']) - now - remaining_estimate(j)
        return (WEIGHT[int(j['Priority'])] / op) * math.exp(-max(slack, 0.0) / (ATC_K * pbar))
    scores = [index(c, op) for c, op in zip(feasible, ops)]
    best = max(range(len(feasible)), key=lambda i: (scores[i], -float(feasible[i]['job']['Absolute_Due_Time']), -int(feasible[i]['job']['Job_No'])))
    return feasible[best]
atc_policy.rule_name = 'ATC (priority-weighted)'

def priority_first_ls(feasible, now, jobs):
    def key(c):
        j = c['job']; slack = float(j['Absolute_Due_Time']) - now - remaining_estimate(j)
        return (int(j['Priority']), slack, float(j['Absolute_Due_Time']), int(j['Job_No']))
    return min(feasible, key=key)
priority_first_ls.rule_name = 'Priority-first Least Slack'


