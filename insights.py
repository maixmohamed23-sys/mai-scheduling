"""Plain-language explanation of one scenario run ("What this means"), in English or Arabic."""
import pandas as pd
from engine import RULES, CPSAT, POLICY_NAMES
from ui import tfmt, short
from i18n import t

SIMPLE = RULES + POLICY_NAMES

def _late_by_order(res, method):
    P = res['schedules'][method]; comp = P.groupby('Job_ID').Finish.max()
    return pd.Series({k: max(0.0, comp[k] - res['due'][k]) for k in comp.index})

def _and(names):
    names = [short(n) for n in names]
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' ' + t('and') + ' ' + names[-1]

def explain(res, sim):
    i, k = res['info'], res['kpi']
    ok = k[k['Schedule check'] == 'PASS'].set_index('Method')
    if ok.empty:
        return t('No method produced a valid schedule.'), []
    tt = ok['Total tardiness (min)']; ut = ok['Urgent order tardiness (min)']; ms = ok['Makespan (min)']
    pts = []
    u = i['Urgent order']
    if i['Urgent_Slack'] < 0:
        pts.append(t('**{u} cannot be on time.** Even with no waiting, its remaining work is {x} longer than the time left before its due date.', u=u, x=tfmt(-i['Urgent_Slack'])))
    else:
        pts.append(t('**{u} can be on time.** It has {x} to spare if it is scheduled well.', u=u, x=tfmt(i['Urgent_Slack'])))
    if i['Later arrivals']:
        pts.append(t('{n} more orders arrive after the urgent order, so the rules and the optimizer must react to them as they come.', n=i['Later arrivals']))
    if tt.max() <= 1e-6:
        pts.append(t('**Every method finishes all orders on time.** In this scenario the choice of method makes no difference to lateness.'))
        return t('**All methods deliver everything on time.**'), pts
    best = tt[tt <= tt.min() + 0.01].index.tolist(); best_v = tt.min()
    head = t('**{m}** gives the lowest total lateness: **{x}**.', m=_and(best), x=tfmt(best_v))
    simple = tt[[m for m in tt.index if m in SIMPLE]]
    if CPSAT in tt.index and len(simple):
        sb = simple.idxmin(); sv = simple.min()
        if tt[CPSAT] < sv - 0.01:
            red = (sv - tt[CPSAT]) / sv * 100 if sv > 0 else 0
            pts.append(t('The optimizer (CP-SAT) cuts total lateness to {a}, compared with {b} for the best simple rule ({r}): **{p}% less**.',
                         a=tfmt(tt[CPSAT]), b=tfmt(sv), r=short(sb), p=f'{red:.0f}'))
        elif abs(tt[CPSAT] - sv) <= 0.01:
            pts.append(t('The best simple rule ({r}) matches the optimizer here, so a simple rule is enough in this scenario.', r=short(sb)))
        else:
            pts.append(t('Here the simple rule {r} beats the optimizer. CP-SAT only optimises the orders it can see at each moment, so orders arriving later can make its earlier decisions look worse.', r=short(sb)))
    if 'EDD' in tt.index and tt['EDD'] > 0:
        others = [m for m in best if m != 'EDD']
        if others:
            pts.append(t("Compared with EDD (the usual 'earliest deadline first' rule), {m} reduces total lateness by **{p}%**.",
                         m=short(others[0]), p=f"{(tt['EDD'] - best_v) / tt['EDD'] * 100:.0f}"))
    uv = ut[ut <= ut.min() + 0.01].index.tolist()
    if ut.max() <= 1e-6:
        pts.append(t('The urgent order {u} finishes on time with every method.', u=u))
    elif ut.min() <= 1e-6:
        pts.append(t('The urgent order {u} finishes on time with {a}, but is late with {b}.', u=u, a=_and(uv), b=_and([m for m in ut.index if ut[m] > 1e-6])))
    else:
        pts.append(t('The urgent order {u} is late with every method; the smallest delay is {x} ({m}).', u=u, x=tfmt(ut.min()), m=_and(uv)))
    ref = simple.idxmin() if len(simple) else tt.idxmin()
    lo = _late_by_order(res, ref); tot = lo.sum()
    if tot > 0:
        top = lo.idxmax(); share = lo[top] / tot * 100; j = sim.jobs[top]
        avg = sum(x['Running_Meter'] for x in sim.jobs.values()) / len(sim.jobs)
        size = t(', {x}× the average order size', x=f"{j['Running_Meter'] / avg:.1f}") if j['Running_Meter'] > 1.5 * avg else ''
        pts.append(t('With {r}, **{s}% of all lateness comes from order {o}** (priority {p}, {m} m{z}). Late orders in total: {n} of {N}.',
                     r=short(ref), s=f'{share:.0f}', o=top, p=int(j['Priority']), m=f"{j['Running_Meter']:,.0f}", z=size, n=int((lo > 1e-6).sum()), N=len(lo)))
    fastest = ms.idxmin()
    pts.append(t('All orders are finished earliest with {m} ({x} after the start of the order book).', m=short(fastest), x=tfmt(ms.min())))
    if CPSAT in ok.index and 'UNKNOWN' in str(ok.loc[CPSAT, 'Notes']):
        pts.append(t('Note: one CP-SAT tie-break step hit its time limit, so its finish time may vary between runs. Its lateness does not.'))
    return head, pts
