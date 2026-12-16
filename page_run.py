"""'Run a scenario' page."""
import re
import pandas as pd
import streamlit as st
import engine as E
import data_io as D
from html import escape
import charts as C
import report as R
import insights as I
from ui import cards, chips, conv, tfmt, unit_label, TIME_COLS, NICE

EXAMPLES = {
    'The J7 problem': dict(urgent='J7', fraction=0.25, methods=['EDD', 'Least Slack', 'ATC (priority-weighted)', E.CPSAT], stress=False,
                             note='J7 is the largest order. When it becomes urgent late, it cannot be on time: how much can each method limit the delay?'),
    'Orders keep arriving': dict(urgent='J8', fraction=0.20, methods=['EDD', 'Least Slack', 'ATC (priority-weighted)', E.CPSAT], stress=False,
                                    note='The urgent order arrives on day 7 and 38 more orders arrive later. The methods must keep replanning.'),
    'Stress test': dict(urgent='J4', fraction=0.20, methods=['EDD', 'Least Slack', E.CPSAT], stress=True, slack=-1.0,
                          note="J4's deadline is cut so it is already 1 hour too late when it arrives: the hardest case."),
}

def _apply_example(name, sim):
    ex = EXAMPLES[name]
    if ex['urgent'] not in sim.jobs: return
    st.session_state.f_urgent = sim.job_label(ex['urgent']); st.session_state.f_fraction = ex['fraction']
    st.session_state.f_methods = ex['methods']; st.session_state.f_stress = ex['stress']
    st.session_state.f_slack = ex.get('slack', -1.0); st.session_state.run_now = True
    st.session_state.f_arrival_mode = 'Research fraction'
    st.session_state.example_note = ex['note']; st.session_state.welcomed = True

def render(sim, unit):
    labels = [sim.job_label(k) for k in sim.job_order]
    st.session_state.setdefault('f_urgent', sim.job_label('J8') if 'J8' in sim.jobs else labels[0])
    if st.session_state.f_urgent not in labels: st.session_state.f_urgent = labels[0]
    st.session_state.setdefault('f_fraction', 0.20)
    st.session_state.setdefault('f_methods', ['EDD', 'Least Slack', E.CPSAT])
    st.session_state.setdefault('f_stress', False); st.session_state.setdefault('f_slack', -1.0); st.session_state.setdefault('f_budget', 12)

    st.title('New scenario')
    st.write('Choose the urgent order and compare how the factory could schedule the remaining work.')
    with st.form('scenario', border=True):
        st.subheader('Scenario setup')
        st.selectbox('Urgent order', labels, key='f_urgent')
        st.selectbox('Arrival input', ['Simulation day and time', 'Research fraction'], key='f_arrival_mode')
        st.number_input('Simulation day', min_value=0, value=0, key='f_day')
        st.time_input('Time of day', key='f_clock')
        st.selectbox('What matters most?', ['Reduce overall delay', 'Protect the urgent order', 'Finish production earlier'], key='f_goal')
        st.number_input('Research arrival fraction', min_value=0.0, step=0.05, key='f_fraction',
                  help='Share of the time between the order arriving and its due date. 0.20–0.95 reproduces the 944 original thesis scenarios.')
        with st.expander('Advanced settings'):
            st.multiselect('Methods to compare', E.ALL_METHODS, key='f_methods')
            st.toggle("Change the urgent order's deadline", key='f_stress')
            st.number_input('Urgent slack at arrival (hours)', -240.0, 480.0, step=1.0, key='f_slack', help='Negative = cannot be on time even with no waiting.')
            st.slider('CP-SAT seconds per solve', 2, 30, key='f_budget', help='The thesis used 12 s.')
        go = st.form_submit_button('Run Comparison', type='primary', width='stretch')

    if sim.is_original:
        with st.expander('Try a research example'):
            for col, name in zip(st.columns(len(EXAMPLES)), EXAMPLES):
                col.button(name, width='stretch', on_click=_apply_example, args=(name, sim), help=EXAMPLES[name]['note'])

    if go or st.session_state.pop('run_now', False):
        if go: st.session_state.pop('example_note', None)
        if not st.session_state.f_methods:
            st.warning('Choose at least one method.')
        else:
            urgent = st.session_state.f_urgent.split('  ')[0]
            fraction = st.session_state.f_fraction
            if st.session_state.f_arrival_mode == 'Simulation day and time':
                job = sim.jobs[urgent]
                clock = st.session_state.f_clock
                arrival = st.session_state.f_day * 1440 + clock.hour * 60 + clock.minute
                release = float(job['Release_Time'])
                if arrival < release:
                    st.error(f'This order originally arrives on day {release / 1440:.2f}. Choose that time or later.')
                    return
                fraction = (arrival - release) / (float(job['Absolute_Due_Time']) - release)
            with st.spinner('Comparing schedules and checking factory constraints…'):
                result = sim.run_scenario(urgent, fraction, st.session_state.f_methods,
                                          slack_override=st.session_state.f_slack * 60 if st.session_state.f_stress else None,
                                          cp_budget_s=st.session_state.f_budget)
            result['info']['Data version'] = E.dataset_hash(st.session_state.zip)
            result['info']['Result criterion'] = st.session_state.f_goal
            st.session_state.res = result
            st.session_state.run_settings = {
                'f_urgent': st.session_state.f_urgent,
                'f_fraction': float(fraction),
                'f_methods': st.session_state.f_methods,
                'f_stress': st.session_state.f_stress,
                'f_slack': st.session_state.f_slack,
                'f_budget': st.session_state.f_budget,
                'f_goal': st.session_state.f_goal,
            }
            st.session_state.welcomed = True
            st.session_state.pop('pdf', None); st.session_state.pop('sweep', None)

    res = st.session_state.get('res')
    if not res:
        if not st.session_state.get('welcomed'):
            st.markdown("""<div class='mai-welcome'><h3>Welcome to RushPlan</h3><ol>
<li><b>Try an example</b> with the buttons above, or choose your own scenario in the left panel.</li>
<li><b>Compare methods</b>: simple dispatching rules, a priority rule, and an optimizer (CP-SAT).</li>
<li><b>Explore the results</b>: plain-English explanation, charts, factory map, animated replay and a PDF report.</li></ol>
<p style='margin:10px 0 0 0;opacity:.85'>The <b>Thesis results</b> page (left menu) summarises the research findings on all 944 scenarios.</p></div>""", unsafe_allow_html=True)
        return
    _results(res, sim, unit)

def _results(res, sim, unit):
    i, k = res['info'], res['kpi']; ok = k[k['Schedule check'] == 'PASS']
    scen = (f"original scenario {i['Original scenario']}" if i['Original scenario'] else
            'stress test (deadline changed)' if i['Deadline changed'] else 'custom scenario')
    if st.session_state.get('example_note'): st.caption('Example: ' + st.session_state.example_note)
    st.subheader(f"Urgent order {i['Urgent order']} arrives on day {i['Arrival (min)'] / 1440:.1f} · {scen}")
    st.caption(f"{i['Released_Jobs']} orders in the system · {i['Completed_Jobs']} finished · {i['Busy_Machines']} machines busy · "
               f"{i['Later arrivals']} more orders arrive later · schedule checks {len(ok)} of {len(k)} passed"
               + (' · custom data: not the validated thesis results' if i['Custom dataset'] else ''))
    best = E.best_per_kpi(k)
    if best:
        criterion = i.get('Result criterion', 'Reduce overall delay')
        metric = {'Reduce overall delay': 'Total tardiness (min)',
                  'Protect the urgent order': 'Urgent order tardiness (min)',
                  'Finish production earlier': 'Makespan (min)'}[criterion]
        names, value = best[metric]
        tie = ' · tied' if len(names) > 1 else ''
        st.success(f"{' and '.join(names)} leads for this goal{tie}. {NICE[metric]}: {tfmt(value, unit)}.")
        if len(names) == 1 and names[0] != 'EDD' and 'EDD' in set(ok.Method):
            scores = ok.set_index('Method')
            winner, baseline = scores.loc[names[0]], scores.loc['EDD']
            changes = []
            for column, label in [(TIME_COLS[0], 'total delay'), (TIME_COLS[1], 'urgent-order delay'),
                                  (TIME_COLS[2], 'time to finish all orders')]:
                delta = float(winner[column] - baseline[column])
                if abs(delta) > .01:
                    changes.append(f'{tfmt(abs(delta), unit)} {"less" if delta < 0 else "more"} {label}')
            if changes:
                st.caption('Compared with EDD: ' + ', '.join(changes) + '.')

        st.dataframe(ok.sort_values(metric)[['Method', *TIME_COLS[:3], 'On-time orders']], hide_index=True)
        items = []
        for lab, title in [('Total tardiness (min)', 'Lowest total lateness'), ('Urgent order tardiness (min)', 'Lowest urgent-order lateness'),
                           ('Makespan (min)', 'All orders finished soonest'), ('On-time orders', 'Most orders on time')]:
            names, v = best[lab]
            val = f'{v:.0f} of {len(sim.jobs)}' if lab == 'On-time orders' else tfmt(v, unit)
            sub = ''
            if lab == 'Total tardiness (min)' and 'EDD' in set(ok.Method) and names and 'EDD' not in names:
                e = ok.set_index('Method').loc['EDD', lab]
                sub = f'{(v - e) / e * 100:+.0f}% vs EDD' if e > 0 else ''
            items.append((title, val, chips(names, C.COLORS), sub))
        cards(items)
    head, pts = I.explain(res, sim, unit)
    b = lambda t: re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    st.markdown("<div class='mai-insight'><h4>What this means</h4><p style='margin:0 0 6px 0'>" + b(head) + '</p><ul>'
                + ''.join(f'<li>{b(p)}</li>' for p in pts) + '</ul></div>', unsafe_allow_html=True)

    options = list(res['schedules'])
    tabs = st.tabs(['Comparison', 'Arrival curve', 'Schedules', 'Orders', 'Factory map', 'Table', 'Downloads'])
    with tabs[0]:
        if len(ok): st.plotly_chart(C.kpi_bars(k, unit), width='stretch')
        st.caption('Lower is better for all three. Hover over a bar for the exact value.')
    with tabs[1]:
        st.markdown(f"How would the results change if **{i['Urgent order']}** became urgent earlier or later? "
                    'This runs the same order at all 16 original arrival points (0.20 to 0.95).')
        c1, c2 = st.columns([3, 1])
        meths = c1.multiselect('Methods', E.ALL_METHODS, default=[m for m in options if m != E.CPSAT] or ['EDD', 'Least Slack'], key='sw_methods')
        with_cp = c2.toggle('Include CP-SAT (slower)', value=False, help='CP-SAT at 16 arrival points can take several minutes; it uses 5 s per solve here.')
        if st.button('Draw the curve', type='primary'):
            ms = list(meths) + ([E.CPSAT] if with_cp and E.CPSAT not in meths else [])
            if not with_cp: ms = [m for m in ms if m != E.CPSAT]
            bar = st.progress(0.0, text='Running 16 arrival points…')
            sw = sim.sweep(i['Urgent order'], ms, cp_budget_s=5, progress=lambda p: bar.progress(p, text=f'Running 16 arrival points… {p:.0%}'))
            bar.empty(); st.session_state.sweep = (i['Urgent order'], sw)
        s = st.session_state.get('sweep')
        if s and s[0] == i['Urgent order']:
            st.plotly_chart(C.arrival_curve(s[1], unit, current=i['Arrival fraction']), width='stretch')
            st.caption('The dotted line marks the arrival point of the current run. Each point is a full simulation with schedule checks.')
    with tabs[2]:
        if options:
            view = st.radio('View', ['Machine activity', 'Side by side', 'Animated replay'], horizontal=True, label_visibility='collapsed')
            if view == 'Machine activity':
                m = st.selectbox('Method', options, key='m_gantt')
                schedule = res['schedules'][m]
                order_col, machine_col = st.columns(2)
                orders = order_col.multiselect('Filter orders', sorted(schedule.Job_ID.unique()))
                machines = machine_col.multiselect('Filter machines', res['machines'])
                visible = schedule
                if orders:
                    visible = visible[visible.Job_ID.isin(orders)]
                if machines:
                    visible = visible[visible.Machine.isin(machines)]
                if visible.empty:
                    st.info('No scheduled operations match these filters.')
                else:
                    shown = dict(res, schedules={m: visible},
                                 machines=[name for name in res['machines'] if name in set(visible.Machine)])
                    st.plotly_chart(C.gantt(shown, m), width='stretch')
                st.caption('Grey = work that had started before the urgent order arrived (kept unchanged). Black = the urgent order. Hover for details.')
            elif view == 'Side by side':
                if len(options) < 2:
                    st.info('Run at least two methods to compare them side by side.')
                else:
                    c1, c2 = st.columns(2)
                    m1 = c1.selectbox('Top', options, index=0, key='cmp1')
                    m2 = c2.selectbox('Bottom', options, index=len(options) - 1, key='cmp2')
                    st.plotly_chart(C.compare_gantt(res, m1, m2), width='stretch')
                    f1 = res['schedules'][m1].groupby('Job_ID').Finish.max(); f2 = res['schedules'][m2].groupby('Job_ID').Finish.max()
                    d = pd.DataFrame({'Order': f1.index, f'Finished ({m1})': f1.values / 1440, f'Finished ({m2})': f2[f1.index].values / 1440,
                                      'Due': [res['due'][j] / 1440 for j in f1.index]})
                    d['Difference (days)'] = d[f'Finished ({m2})'] - d[f'Finished ({m1})']
                    d = d.reindex(d['Difference (days)'].abs().sort_values(ascending=False).index).head(8)
                    st.markdown('**Orders whose finish day changes most** (negative = finished earlier with the bottom method)')
                    st.dataframe(d.round(2), hide_index=True, width='stretch')
            else:
                m = st.selectbox('Method', options, key='m_replay')
                st.plotly_chart(C.replay(res, m), width='stretch')
                st.caption('Press Play. The blue line is "now"; the dashed line is when the urgent order arrives. You can also drag the day slider.')
    with tabs[3]:
        if options:
            m = st.selectbox('Method', options, key='m_timeline')
            st.plotly_chart(C.timeline(res, m), width='stretch')
            st.caption('Each line runs from when the order arrives to when it is finished. = finished late; | = due date.')
    with tabs[4]:
        if options:
            m = st.selectbox('Method', options, key='m_factory')
            _factory(sim, res, m)
    with tabs[5]:
        _table(k, unit)
    with tabs[6]:
        d1, d2, d3 = st.columns(3)
        if options:
            pm = d1.selectbox('Method for the PDF charts', options, key='m_pdf')
            if d1.button('Prepare PDF report', width='stretch'):
                with st.spinner('Building the PDF…'):
                    st.session_state.pdf = (id(res), pm, R.build_pdf(res, pm))
            p = st.session_state.get('pdf')
            if p and p[0] == id(res):
                d1.download_button(f'Download PDF ({p[1]})', p[2], file_name=f"RushPlan_report_{i['Urgent order']}_{i['Arrival fraction']:.2f}.pdf",
                                   mime='application/pdf', width='stretch', type='primary')
            d2.download_button('Schedules (CSV)', pd.concat(res['schedules'].values()).to_csv(index=False), file_name='schedules.csv', width='stretch')
        if options:
            st.download_button('Export Schedule (Excel)', D.schedules_to_excel(res), file_name='rushplan_schedule.xlsx')
        d3.download_button('KPIs (CSV)', k.to_csv(index=False), file_name='kpis.csv', width='stretch')

def _table(k, unit):
    show = k.reindex(columns=['Method'] + TIME_COLS[:3] + ['On-time orders', 'Orders late > 24 h', 'Orders late > 48 h', 'Orders late > 72 h',
                                                         'Priority-weighted tardiness', 'Schedule check', 'Run time (s)', 'Notes']).copy()
    ul = unit_label(unit)
    if 'EDD' in set(show.Method):
        e = show.set_index('Method').loc['EDD', 'Total tardiness (min)']
        show.insert(2, 'vs EDD', [('' if m == 'EDD' else ('same' if abs(v - e) < 0.01 else (f'{(v - e) / e:+.0%}' if e > 0 else 'worse')))
                                  if v == v else '' for m, v in zip(show.Method, show['Total tardiness (min)'])])
    for c in TIME_COLS:
        show[c] = conv(show[c], unit)
    show = show.rename(columns={c: f'{NICE[c]} ({ul})' for c in TIME_COLS})
    best_cols = [f'{NICE[c]} ({ul})' for c in TIME_COLS[:3]]
    styler = show.style.format({c: ('{:,.2f}' if unit == 'days' else '{:,.0f}') for c in [f'{NICE[c]} ({ul})' for c in TIME_COLS]}, na_rep='')
    styler = styler.highlight_min(subset=best_cols, color='#dff3e4').highlight_max(subset=['On-time orders'], color='#dff3e4')
    st.dataframe(styler, hide_index=True, width='stretch')
    st.caption('Green = best in that column. Orders late > 24/48/72 h are cancellation **what-if** counts with assumed thresholds, not observed customer data. '
               'Priority-weighted lateness uses weight 6 − priority (priority 1 counts 5×).')

def _factory(sim, res, method):
    u = sim.utilization(res, method).set_index('Machine')
    def tile(m):
        x = float(u.loc[m, 'Utilization']); a = 0.12 + 0.88 * min(x, 1)
        txt = 'white' if x > 0.55 else '#0f2a4a'
        return (f"<div class='mai-mach' style='background:rgba(31,111,209,{a:.2f});color:{txt}' "
                f"title='{escape(str(u.loc[m, 'Name']), quote=True)}: busy {x:.0%} of the time after the urgent arrival; {u.loc[m, 'Operations after arrival']} operations'>"
                f"{escape(m)} · {x:.0%}</div>")
    cols = []
    for p, name, machs in sim.stages():
        busy = u.loc[machs, 'Utilization'].mean()
        cols.append(f"<div class='mai-stage'><div class='mai-stage-h'>{escape(name)}</div><div class='mai-stage-s'>{escape(p)} · {len(machs)} machines · avg {busy:.0%} busy</div>"
                    + ''.join(tile(m) for m in machs) + '</div>')
    html = "<div class='mai-flow'>" + "<div class='mai-arrow'>→</div>".join(cols) + '</div>'
    st.markdown(f'**How busy each machine is with {method}**, from the urgent arrival until all orders are finished. Hover over a machine for details.')
    st.markdown(html, unsafe_allow_html=True)
    hot = u['Utilization'].idxmax()
    st.caption(f"Darker = busier. The busiest machine is {hot} ({u.loc[hot, 'Name']}, {u.loc[hot, 'Utilization']:.0%}). "
               'The panels group machines by stage. Each product follows its own route.')
