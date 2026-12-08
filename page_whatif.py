"""'What-if' page: what changes with one more machine at a stage, or with a big order split into two lots?"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import engine as E
import data_io as D
import charts as C
from i18n import t
from ui import cards, tfmt, conv, ulab, unit, insight, dataset_badge, short

STAGES = {'P1': 'Printing', 'P2': 'Dry lamination', 'P3': 'Extrusion', 'P4': 'Slitting', 'P5': 'Bag making'}

def _order_kpis(res, mapping, due):
    """KPIs per original order: a split order is finished when its last lot is finished."""
    out = {}
    for m, P in res['schedules'].items():
        comp = P.groupby('Job_ID').Finish.max().rename(lambda k: mapping.get(k, k)).groupby(level=0).max()
        late = {k: max(0.0, comp[k] - due[k]) for k in comp.index}
        out[m] = {'Total': sum(late.values()), 'Makespan': float(comp.max()), 'On time': int(sum(v <= 1e-6 for v in late.values())),
                  'Late': late}
    return out

def render(sim):
    st.title(t('What if we changed the factory?'))
    st.markdown(f"<p class='rp-note'>{t('Test a change before investing in it: add one machine to a stage, or split a very large order into two lots that can run in parallel. RushPlan runs the same urgent-order scenario before and after the change.')}</p>", unsafe_allow_html=True)
    if not sim.is_original: st.markdown(dataset_badge(sim, st.session_state.zip_name), unsafe_allow_html=True)
    jobs = sim.job_order
    with st.form('whatif_form', border=True):
        st.markdown('**1. ' + t('Scenario') + '**')
        c1, c2 = st.columns([3, 2])
        urgent = c1.selectbox(t('Urgent order'), jobs, index=jobs.index('J8') if 'J8' in jobs else 0,
                              format_func=lambda k: f"{k} · {sim.jobs[k]['Running_Meter']:,.0f} m")
        frac = c2.slider(t('When does it arrive?'), 0.05, 0.95, 0.20, 0.05)
        st.markdown('**2. ' + t('Change') + '**')
        d1, d2 = st.columns(2)
        stage = d1.selectbox(t('Add one machine to'), ['—'] + list(STAGES), index=3,
                             format_func=lambda p: t('No extra machine') if p == '—' else f'{p} · {t(STAGES[p])}',
                             help=t('A copy of the fastest machine of that stage.'))
        big = max(jobs, key=lambda k: sim.jobs[k]['Running_Meter'])
        split = d2.selectbox(t('Split an order into 2 lots'), ['—'] + jobs, index=(jobs.index(big) + 1) if big in jobs else 0,
                             format_func=lambda k: t('No split') if k == '—' else f"{k} · {sim.jobs[k]['Running_Meter']:,.0f} m",
                             help=t('Both lots keep the same dates and can run on different machines at the same time.'))
        st.markdown('**3. ' + t('Methods') + '**')
        meths = st.multiselect(t('Methods'), ['EDD', 'Least Slack', E.CPSAT], default=['EDD', 'Least Slack'], label_visibility='collapsed')
        go_ = st.form_submit_button('🔧 ' + t('Compare before and after'), type='primary', width='stretch')
    if go_:
        if stage == '—' and split == '—':
            st.warning(t('Choose at least one change.')); return
        if split == urgent:
            st.warning(t('Choose an order to split that is not the urgent order.')); return
        if not meths:
            st.warning(t('Choose at least one method.')); return
        z = st.session_state.zip; mapping, note = {}, []
        if stage != '—':
            z, code, src = D.add_machine(z, stage); note.append(t('extra machine {c} (copy of {s}) in {p}', c=code, s=src, p=t(STAGES[stage])))
        if split != '—':
            o = D.current_orders(sim)
            z, mapping = D.split_order(z, o, int(split[1:]))
            note.append(t('{o} split into 2 lots of {m} m', o=split, m=f"{sim.jobs[split]['Running_Meter'] / 2:,.0f}"))
        with st.spinner(t('Running the scenario before and after the change…')):
            sim2 = st.session_state.get_sim(E.dataset_hash(z), z)
            before = sim.run_scenario(urgent, frac, meths, cp_budget_s=10)
            after = sim2.run_scenario(urgent, frac, meths, cp_budget_s=10)
        st.session_state.whatif = dict(before=before, after=after, mapping=mapping, note=note, split=split, stage=stage)
    w = st.session_state.get('whatif')
    if w: _show(sim, w)

def _show(sim, w):
    due = {k: float(j['Absolute_Due_Time']) for k, j in sim.jobs.items()}
    b = _order_kpis(w['before'], {}, due); a = _order_kpis(w['after'], w['mapping'], due)
    ms = [m for m in b if m in a]
    st.subheader(t('Change: {x}', x='; '.join(w['note'])))
    best_b = min(ms, key=lambda m: b[m]['Total']); best_a = min(ms, key=lambda m: a[m]['Total'])
    d = a[best_a]['Total'] - b[best_b]['Total']
    pct = f'{d / b[best_b]["Total"] * 100:+.0f}%' if b[best_b]['Total'] > 0 else ''
    cards([(t('Total lateness before'), tfmt(b[best_b]['Total']), '', t('best method: {m}', m=short(best_b))),
           (t('Total lateness after'), tfmt(a[best_a]['Total']), '', t('best method: {m}', m=short(best_a))),
           (t('Change'), (tfmt(abs(d)) + (' ↓' if d < 0 else ' ↑' if d > 0 else '')) if abs(d) > 1e-6 else t('no change'), '', pct),
           (t('Orders on time'), t('{a} → {b}', a=b[best_b]['On time'], b=a[best_a]['On time']), '', t('of {n}', n=len(due)))])
    rows = []
    for m in ms:
        rows += [dict(Method=short(m), When=t('Before'), Value=conv(b[m]['Total'])), dict(Method=short(m), When=t('After'), Value=conv(a[m]['Total']))]
    df = pd.DataFrame(rows)
    fig = go.Figure()
    for when, col in [(t('Before'), '#9aa8bd'), (t('After'), '#1f6fd1')]:
        q = df[df.When == when]
        fig.add_trace(go.Bar(x=q.Method, y=q.Value, name=when, marker_color=col, text=[f'{v:,.1f}' for v in q.Value], textposition='outside'))
    fig.update_layout(barmode='group'); fig.update_yaxes(title=f"{t('Total lateness')} ({ulab()})", rangemode='tozero')
    st.plotly_chart(C._layout(fig, 380, t('Total lateness before and after the change')), width='stretch')
    pts = []
    lb, la = b[best_b]['Late'], a[best_a]['Late']
    moved = sorted(((k, lb.get(k, 0) - la.get(k, 0)) for k in lb), key=lambda x: -abs(x[1]))
    for k, v in moved[:3]:
        if abs(v) > 1:
            pts.append(t('{o}: {x} {w}', o=k, x=tfmt(abs(v)), w=t('less late') if v > 0 else t('more late')))
    if w['split'] != '—':
        pts.append(t('A split order counts as finished when its last lot is finished, so lateness is compared per original order.'))
    if d < -1e-6:
        head = t('**The change helps:** total lateness falls by {x} with the best method.', x=tfmt(-d))
    elif d > 1e-6:
        head = t('**The change does not help here:** total lateness rises by {x}.', x=tfmt(d))
    else:
        head = t('**No difference** in total lateness for this scenario.')
    insight('💡 ' + t('What this means'), head, pts)
    st.caption(t('Both runs use the same urgent order, arrival point and methods; every schedule passes the same automatic checks. This is a what-if on the thesis data, not part of the validated thesis results.'))
