"""'Urgent order' page: run one scenario and compare the methods."""
import pandas as pd
import streamlit as st
import engine as E
import charts as C
import report as R
import insights as I
from i18n import t
from ui import cards, chips, conv, tfmt, ulab, unit, TIME_COLS, NICE, insight, dataset_badge, pal

EXAMPLES = {
    'J7': dict(icon='🧱', name='The J7 problem', urgent='J7', fraction=0.25, methods=['EDD', 'Least Slack', 'ATC (priority-weighted)', E.CPSAT], stress=False,
               note='J7 is the largest order. When it becomes urgent late, it cannot be on time: how much can each method limit the delay?'),
    'J8': dict(icon='📦', name='Orders keep arriving', urgent='J8', fraction=0.20, methods=['EDD', 'Least Slack', 'ATC (priority-weighted)', E.CPSAT], stress=False,
               note='The urgent order arrives on day 7 and 38 more orders arrive later. The methods must keep replanning.'),
    'J4': dict(icon='⚡', name='Stress test', urgent='J4', fraction=0.20, methods=['EDD', 'Least Slack', E.CPSAT], stress=True, slack=-1.0,
               note="J4's deadline is cut so it is already 1 hour too late when it arrives: the hardest case."),
}

def job_label(sim, k):
    j = sim.jobs[k]
    return t('{k} · priority {p} · {m} m · arrives day {a} · due day {d}', k=k, p=int(j['Priority']), m=f"{j['Running_Meter']:,.0f}",
             a=f"{j['Release_Time'] / 1440:.1f}", d=f"{j['Absolute_Due_Time'] / 1440:.1f}")

def _apply_example(key, sim):
    ex = EXAMPLES[key]
    if ex['urgent'] not in sim.jobs: return
    st.session_state.f_urgent = ex['urgent']; st.session_state.f_fraction = ex['fraction']
    st.session_state.f_methods = ex['methods']; st.session_state.f_stress = ex['stress']
    st.session_state.f_slack = ex.get('slack', -1.0); st.session_state.run_now = True
    st.session_state.example_note = ex['note']

def _defaults(sim):
    ss = st.session_state
    ss.setdefault('f_urgent', 'J8' if 'J8' in sim.jobs else sim.job_order[0])
    if ss.f_urgent not in sim.jobs: ss.f_urgent = sim.job_order[0]
    ss.setdefault('f_fraction', 0.20); ss.setdefault('f_methods', ['EDD', 'Least Slack', 'ATC (priority-weighted)', E.CPSAT])
    ss.setdefault('f_stress', False); ss.setdefault('f_slack', -1.0); ss.setdefault('f_budget', 12)

def render(sim):
    _defaults(sim)
    st.title(t('What happens when an urgent order arrives?'))
    st.markdown(f"<p class='rp-note'>{t('Pick an order to become urgent and when it arrives, or tap an example. Every method reschedules the factory from the same moment, keeps work that has already started, and every schedule is checked automatically.')}</p>", unsafe_allow_html=True)
    if not sim.is_original:
        st.markdown(dataset_badge(sim, st.session_state.zip_name), unsafe_allow_html=True)

    cols = st.columns(len(EXAMPLES))
    for col, (key, ex) in zip(cols, EXAMPLES.items()):
        col.button(f"{ex['icon']} {t(ex['name'])}", width='stretch', on_click=_apply_example, args=(key, sim), help=t(ex['note']), key=f'ex_{key}')

    res = st.session_state.get('res')
    with st.expander(t('⚙️ Choose your own scenario'), expanded=res is None):
        with st.form('scenario', border=False):
            c1, c2 = st.columns([3, 2])
            c1.selectbox(t('Urgent order'), sim.job_order, key='f_urgent', format_func=lambda k: job_label(sim, k))
            c2.slider(t('When does it arrive?'), 0.05, 0.95, step=0.05, key='f_fraction',
                      help=t('Share of the time between the order arriving and its due date. 0.20–0.95 reproduces the 944 original thesis scenarios.'))
            st.multiselect(t('Methods to compare'), E.ALL_METHODS, key='f_methods')
            with st.expander(t('Advanced: stress test & optimizer time')):
                a1, a2, a3 = st.columns(3)
                a1.toggle(t("Change the urgent order's deadline"), key='f_stress')
                a2.number_input(t('Urgent slack at arrival (hours)'), -240.0, 480.0, step=1.0, key='f_slack', help=t('Negative = cannot be on time even with no waiting.'))
                a3.slider(t('CP-SAT seconds per solve'), 2, 30, key='f_budget', help=t('The thesis used 12 s.'))
            go = st.form_submit_button('▶ ' + t('Run scenario'), type='primary', width='stretch')

    if go or st.session_state.pop('run_now', False):
        if go: st.session_state.pop('example_note', None)
        if not st.session_state.f_methods:
            st.warning(t('Choose at least one method.'))
        else:
            with st.spinner(t('Scheduling… (the optimizer can take up to a minute when many orders arrive later)')):
                st.session_state.res = sim.run_scenario(st.session_state.f_urgent, round(st.session_state.f_fraction, 2), st.session_state.f_methods,
                                                        slack_override=st.session_state.f_slack * 60 if st.session_state.f_stress else None,
                                                        cp_budget_s=st.session_state.f_budget)
            st.session_state.pop('pdf', None); st.session_state.pop('sweep', None)
            st.rerun()

    res = st.session_state.get('res')
    if not res or res['info']['Urgent order'] not in sim.jobs:
        st.markdown(f"""<div class='rp-hero'><h3>👋 {t('Welcome to RushPlan')}</h3><ol>
<li>{t('<b>Tap an example</b> above, or choose your own urgent order.')}</li>
<li>{t('<b>Compare methods</b>: simple dispatching rules, a priority rule, and an optimizer (CP-SAT).')}</li>
<li>{t('<b>Explore</b>: plain-language explanation, charts, factory map and an animated replay.')}</li></ol>
<p style='margin:10px 0 0 0;opacity:.9'>{t('New: <b>✅ Accept order?</b> tells you whether you can take a new order and which date to promise.')}</p></div>""", unsafe_allow_html=True)
        return
    _results(res, sim)

def _results(res, sim):
    i, k = res['info'], res['kpi']; ok = k[k['Schedule check'] == 'PASS']
    scen = (t('original scenario {s}', s=i['Original scenario']) if i['Original scenario'] else
            t('stress test (deadline changed)') if i['Deadline changed'] else t('custom scenario'))
    if st.session_state.get('example_note'): st.caption('💬 ' + t(st.session_state.example_note))
    st.subheader(t('Urgent order {u} arrives on day {d} · {s}', u=i['Urgent order'], d=f"{i['Arrival (min)'] / 1440:.1f}", s=scen))
    st.caption(t('{a} orders in the system · {b} finished · {c} machines busy · {d} more orders arrive later · schedule checks {e} of {f} passed',
                 a=i['Released_Jobs'], b=i['Completed_Jobs'], c=i['Busy_Machines'], d=i['Later arrivals'], e=len(ok), f=len(k))
               + (' · ⚠️ ' + t('custom data: not the validated thesis results') if i['Custom dataset'] else ''))
    best = E.best_per_kpi(k)
    if best:
        items = []
        for lab, title in [('Total tardiness (min)', 'Lowest total lateness'), ('Urgent order tardiness (min)', 'Lowest urgent-order lateness'),
                           ('Makespan (min)', 'All orders finished soonest'), ('On-time orders', 'Most orders on time')]:
            names, v = best[lab]
            val = t('{a} of {b}', a=f'{v:.0f}', b=len(sim.jobs)) if lab == 'On-time orders' else tfmt(v)
            sub = ''
            if lab == 'Total tardiness (min)' and 'EDD' in set(ok.Method) and names and 'EDD' not in names:
                e = ok.set_index('Method').loc['EDD', lab]
                sub = t('{p} vs EDD', p=f'{(v - e) / e * 100:+.0f}%') if e > 0 else ''
            items.append((t(title), val, chips(names, C.COLORS), sub))
        cards(items)
    head, pts = I.explain(res, sim)
    insight('💡 ' + t('What this means'), head, pts)

    options = list(res['schedules'])
    tabs = st.tabs(['📊 ' + t('Comparison'), '🏭 ' + t('Schedules'), '🗺️ ' + t('Factory map'), '📈 ' + t('Arrival curve'),
                    '🗓️ ' + t('Orders'), '📋 ' + t('Table'), '⬇️ ' + t('Downloads')])
    with tabs[0]:
        if len(ok): st.plotly_chart(C.kpi_bars(k, unit()), width='stretch')
        st.caption(t('Lower is better for all three. Tap or hover over a bar for the exact value.'))
    with tabs[1]:
        if options:
            view = st.segmented_control(t('View'), ['Machine activity', 'Side by side', 'Animated replay'], default='Machine activity',
                                        format_func=lambda x: {'Machine activity': '🏭 ', 'Side by side': '↕️ ', 'Animated replay': '▶ '}[x] + t(x),
                                        label_visibility='collapsed', key='sched_view') or 'Machine activity'
            if view == 'Machine activity':
                m = st.selectbox(t('Method'), options, key='m_gantt')
                st.plotly_chart(C.gantt(res, m), width='stretch')
                st.caption(t('Grey = work that had started before the urgent order arrived (kept unchanged). Black (white in dark mode) = the urgent order.'))
            elif view == 'Side by side':
                if len(options) < 2:
                    st.info(t('Run at least two methods to compare them side by side.'))
                else:
                    c1, c2 = st.columns(2)
                    m1 = c1.selectbox(t('Top'), options, index=0, key='cmp1')
                    m2 = c2.selectbox(t('Bottom'), options, index=len(options) - 1, key='cmp2')
                    st.plotly_chart(C.compare_gantt(res, m1, m2), width='stretch')
                    f1 = res['schedules'][m1].groupby('Job_ID').Finish.max(); f2 = res['schedules'][m2].groupby('Job_ID').Finish.max()
                    d = pd.DataFrame({t('Order'): f1.index, f'{t("Finished")} ({m1})': f1.values / 1440, f'{t("Finished")} ({m2})': f2[f1.index].values / 1440,
                                      t('Due'): [res['due'][j] / 1440 for j in f1.index]})
                    dcol = t('Difference (days)')
                    d[dcol] = d.iloc[:, 2] - d.iloc[:, 1]
                    d = d.reindex(d[dcol].abs().sort_values(ascending=False).index).head(8)
                    st.markdown('**' + t('Orders whose finish day changes most') + '** ' + t('(negative = finished earlier with the bottom method)'))
                    st.dataframe(d.round(2), hide_index=True, width='stretch')
            else:
                m = st.selectbox(t('Method'), options, key='m_replay')
                st.plotly_chart(C.replay(res, m), width='stretch')
                st.caption(t('Press ▶ Play. The blue line is "now"; the dashed line is when the urgent order arrives. You can also drag the day slider.'))
    with tabs[2]:
        if options:
            m = st.selectbox(t('Method'), options, key='m_factory')
            _factory(sim, res, m)
    with tabs[3]:
        st.markdown(t('How would the results change if **{u}** became urgent earlier or later? This runs the same order at all 16 original arrival points (0.20 to 0.95).', u=i['Urgent order']))
        c1, c2 = st.columns([3, 1])
        meths = c1.multiselect(t('Methods'), E.ALL_METHODS, default=[m for m in options if m != E.CPSAT] or ['EDD', 'Least Slack'], key='sw_methods')
        with_cp = c2.toggle(t('Include CP-SAT (slower)'), value=False, help=t('CP-SAT at 16 arrival points can take several minutes; it uses 5 s per solve here.'))
        if st.button(t('Draw the curve'), type='primary'):
            ms = [m for m in meths if m != E.CPSAT] + ([E.CPSAT] if with_cp else [])
            bar = st.progress(0.0, text=t('Running 16 arrival points…'))
            sw = sim.sweep(i['Urgent order'], ms, cp_budget_s=5, progress=lambda p: bar.progress(p, text=t('Running 16 arrival points…') + f' {p:.0%}'))
            bar.empty(); st.session_state.sweep = (i['Urgent order'], sw)
        s = st.session_state.get('sweep')
        if s and s[0] == i['Urgent order']:
            st.plotly_chart(C.arrival_curve(s[1], unit(), current=i['Arrival fraction']), width='stretch')
            st.caption(t('The dotted line marks the current run. Each point is a full simulation with schedule checks.'))
    with tabs[4]:
        if options:
            m = st.selectbox(t('Method'), options, key='m_timeline')
            st.plotly_chart(C.timeline(res, m), width='stretch')
            st.caption(t('Each line runs from when the order arrives to when it is finished. ✕ = finished late; | = due date.'))
    with tabs[5]:
        _table(k)
    with tabs[6]:
        d1, d2, d3 = st.columns(3)
        if options:
            pm = d1.selectbox(t('Method for the PDF charts'), options, key='m_pdf')
            if d1.button('📄 ' + t('Prepare PDF report'), width='stretch'):
                with st.spinner(t('Building the PDF…')):
                    st.session_state.pdf = (id(res), pm, R.build_pdf(res, pm))
            p = st.session_state.get('pdf')
            if p and p[0] == id(res):
                d1.download_button('⬇️ ' + t('Download PDF') + f' ({p[1]})', p[2], file_name=f"RushPlan_report_{i['Urgent order']}_{i['Arrival fraction']:.2f}.pdf",
                                   mime='application/pdf', width='stretch', type='primary')
            d2.download_button(t('Schedules (CSV)'), pd.concat(res['schedules'].values()).to_csv(index=False), file_name='schedules.csv', width='stretch')
        d3.download_button(t('KPIs (CSV)'), k.to_csv(index=False), file_name='kpis.csv', width='stretch')
        st.caption(t('The PDF report is in English.'))

def _table(k):
    u = unit(); ul = ulab(u)
    show = k.reindex(columns=['Method'] + TIME_COLS[:3] + ['On-time orders', 'Orders late > 24 h', 'Orders late > 48 h', 'Orders late > 72 h',
                                                         'Priority-weighted tardiness', 'Schedule check', 'Run time (s)', 'Notes']).copy()
    if 'EDD' in set(show.Method):
        e = show.set_index('Method').loc['EDD', 'Total tardiness (min)']
        show.insert(2, 'vs EDD', [('' if m == 'EDD' else ('=' if abs(v - e) < 0.01 else (f'{(v - e) / e:+.0%}' if e > 0 else '+')))
                                  if v == v else '' for m, v in zip(show.Method, show['Total tardiness (min)'])])
    for c in TIME_COLS:
        show[c] = conv(show[c], u)
    names = {c: f'{t(NICE[c])} ({ul})' for c in TIME_COLS}
    names.update({'Method': t('Method'), 'On-time orders': t('On-time orders'), 'Orders late > 24 h': t('Late > 24 h'), 'Orders late > 48 h': t('Late > 48 h'),
                  'Orders late > 72 h': t('Late > 72 h'), 'Schedule check': t('Schedule check'), 'Run time (s)': t('Run time (s)'), 'Notes': t('Notes')})
    show = show.rename(columns=names)
    best_cols = [names[c] for c in TIME_COLS[:3]]
    styler = show.style.format({names[c]: ('{:,.2f}' if u == 'days' else '{:,.0f}') for c in TIME_COLS}, na_rep='')
    green = '#1d4d2c' if pal()['bg'] != '#ffffff' else '#dff3e4'
    styler = styler.highlight_min(subset=best_cols, color=green).highlight_max(subset=[t('On-time orders')], color=green)
    st.dataframe(styler, hide_index=True, width='stretch')
    st.caption(t('Green = best in that column. Late > 24/48/72 h are cancellation what-if counts with assumed thresholds. Priority-weighted lateness uses weight 6 − priority (priority 1 counts 5×).'))

STAGE = {'Printing': 'Printing', 'Dry lamination': 'Dry lamination', 'Extrusion': 'Extrusion', 'Slitting': 'Slitting', 'Bag making': 'Bag making'}

def _factory(sim, res, method):
    u = sim.utilization(res, method).set_index('Machine')
    p = pal(); darkmode = p['bg'] != '#ffffff'
    def tile(m):
        x = float(u.loc[m, 'Utilization']); a = 0.12 + 0.88 * min(x, 1)
        txt = 'white' if (x > 0.55 or darkmode) else '#0f2a4a'
        tip = t('{n}: busy {x} of the time after the urgent arrival; {o} operations', n=u.loc[m, 'Name'], x=f'{x:.0%}', o=u.loc[m, 'Operations after arrival'])
        return f"<div class='rp-mach' style='background:rgba(31,111,209,{a:.2f});color:{txt}' title='{tip}'>{m} · {x:.0%}</div>"
    cols = []
    for pc, name, machs in sim.stages():
        busy = u.loc[machs, 'Utilization'].mean()
        cols.append(f"<div class='rp-stage'><div class='rp-stage-h'>{t(name)}</div><div class='rp-stage-s'>"
                    + t('{p} · {n} machines · avg {b} busy', p=pc, n=len(machs), b=f'{busy:.0%}') + '</div>' + ''.join(tile(m) for m in machs) + '</div>')
    from i18n import is_ar
    html = "<div class='rp-flow'>" + f"<div class='rp-arrow'>{'←' if is_ar() else '→'}</div>".join(cols) + '</div>'
    st.markdown('**' + t('How busy each machine is with {m}', m=method) + '** ' + t('(from the urgent arrival until all orders are finished; tap a machine for details)'))
    st.markdown(html, unsafe_allow_html=True)
    hot = u['Utilization'].idxmax()
    st.caption(t('Darker = busier. The busiest machine is {m} ({n}, {x}). Orders flow from printing to bag making; not every product needs every stage.',
                 m=hot, n=u.loc[hot, 'Name'], x=f"{u.loc[hot, 'Utilization']:.0%}"))
