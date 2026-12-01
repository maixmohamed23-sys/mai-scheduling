"""Mai Scheduling: production planning and scheduling simulator (Streamlit app).
Run:  streamlit run app.py"""
from pathlib import Path
import pandas as pd
import streamlit as st
import engine as E
import data_io as D
import charts as C
import report as R

HERE = Path(__file__).resolve().parent
ICON, LOGO = E.find_file('icon.png', 'assets'), E.find_file('logo_wide.png', 'assets')
st.set_page_config(page_title='Mai Scheduling Simulator', page_icon=str(ICON) if ICON.is_file() else '🏭', layout='wide')
if not E.ORIGINAL_ZIP.is_file():
    st.error('The original dataset file "Data for Flexible Packaging Scheduling.zip" is missing from the app files. '
             'Upload it to the GitHub repository (top level or a folder named data), then reload this page.')
    st.stop()
st.markdown("""<style>
 .block-container {padding-top: 1.6rem;}
 div[data-testid="stMetric"] {background:#f3f6fb;border:1px solid #e3e9f3;border-radius:12px;padding:12px 16px;}
 div[data-testid="stMetricLabel"] p {font-size:0.85rem;color:#555;}
 .mai-note {color:#555;font-size:0.88rem;}
 .mai-cards {display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:8px 0 14px;}
 .mai-card {background:#f3f6fb;border:1px solid #e3e9f3;border-radius:12px;padding:12px 14px;}
 .mai-card-t {font-size:0.82rem;color:#555;margin-bottom:2px;}
 .mai-card-v {font-size:1.6rem;font-weight:700;color:#0f2a4a;margin-bottom:6px;}
 .mai-chip {display:inline-flex;align-items:center;gap:5px;font-size:0.75rem;border:1px solid;border-radius:999px;padding:1px 8px;margin:2px 4px 0 0;background:white;}
 .mai-chip i {display:inline-block;width:8px;height:8px;border-radius:2px;}
 .mai-badge {display:inline-block;padding:2px 10px;border-radius:999px;font-size:0.8rem;font-weight:600;}
</style>""", unsafe_allow_html=True)

# ---------------- dataset handling ----------------
@st.cache_resource(show_spinner='Loading the factory data…', max_entries=8)
def get_sim(key, zip_bytes):
    return E.load_simulator(zip_bytes)

if 'zip' not in st.session_state:
    st.session_state.zip = E.ORIGINAL_ZIP.read_bytes()
    st.session_state.zip_name = 'Original dataset (Tarigan, 2025)'
sim = get_sim(E.dataset_hash(st.session_state.zip), st.session_state.zip)

def set_dataset(zip_bytes, name):
    try:
        get_sim(E.dataset_hash(zip_bytes), zip_bytes)
    except Exception as e:
        st.error(f'This dataset could not be loaded: {e}'); return False
    st.session_state.zip, st.session_state.zip_name = zip_bytes, name
    st.session_state.pop('res', None)
    return True

# ---------------- navigation ----------------
with st.sidebar:
    if LOGO.is_file(): st.image(str(LOGO), width='stretch')
    else: st.markdown('### Mai Scheduling')
    page = st.radio('Page', ['Run a scenario', 'Data', 'About the method'], label_visibility='collapsed')
    color = '#e6f4ea;color:#0a6b2d' if sim.is_original else '#fff4e0;color:#8a5a00'
    st.markdown(f"<span class='mai-badge' style='background:{color}'>Dataset: {st.session_state.zip_name}</span>", unsafe_allow_html=True)
    st.caption(f'{len(sim.jobs)} orders · {len(sim.M.machine_map)} machines')

# ====================================================================================================
if page == 'Run a scenario':
    st.title('What happens when an urgent order arrives?')
    st.markdown("<p class='mai-note'>Pick an order to become urgent and when it arrives. Each method reschedules the factory from the "
                "<b>same state</b>, keeps work that has already started, and every schedule is checked automatically.</p>", unsafe_allow_html=True)
    with st.sidebar.form('scenario'):
        st.markdown('**Scenario**')
        urgent_label = st.selectbox('Urgent order', [sim.job_label(k) for k in sim.job_order],
                                    index=sim.job_order.index('J8') if 'J8' in sim.jobs else 0)
        fraction = st.slider('Arrival point', 0.05, 0.95, 0.20, 0.05,
                             help='Share of the time between the order arriving and its due date. 0.20–0.95 reproduces the 944 original thesis scenarios.')
        methods = st.multiselect('Methods to compare', E.ALL_METHODS, default=['EDD', 'Least Slack', 'ATC (priority-weighted)', E.CPSAT])
        with st.expander('Stress test & optimizer'):
            stress = st.toggle("Change the urgent order's deadline")
            slack_h = st.number_input('Urgent slack at arrival (hours)', -240.0, 480.0, -1.0, 1.0, help='Negative = cannot be on time even with no waiting.')
            budget = st.slider('CP-SAT seconds per solve', 2, 30, 12, help='The thesis used 12 s.')
        go = st.form_submit_button('▶ Run scenario', type='primary', width='stretch')
    urgent = urgent_label.split('  ')[0]
    sid = sim.scenario_id(urgent, round(fraction, 2))
    st.sidebar.caption(f"Arrival: day {sim.arrival_time(urgent, round(fraction, 2)) / 1440:.1f} · "
                       + (f'original thesis scenario {sid}' if sid else 'custom scenario'))
    if go:
        if not methods:
            st.warning('Choose at least one method.')
        else:
            with st.spinner('Scheduling… (CP-SAT can take up to a minute when many orders arrive later)'):
                st.session_state.res = sim.run_scenario(urgent, round(fraction, 2), methods,
                                                        slack_override=slack_h * 60 if stress else None, cp_budget_s=budget)
    res = st.session_state.get('res')
    if not res:
        st.info('Choose a scenario in the left panel and press **▶ Run scenario**. Tip: try order J7 (the large order that drives most lateness) or the stress test.')
    if res:
        i, k = res['info'], res['kpi']
        ok = k[k['Schedule check'] == 'PASS']
        scen = (f"original scenario **{i['Original scenario']}**" if i['Original scenario'] else
                '**stress test** (deadline changed)' if i['Deadline changed'] else '**custom scenario**')
        st.subheader(f"Urgent order {i['Urgent order']} arrives on day {i['Arrival (min)'] / 1440:.1f} · {scen}")
        st.markdown(f"At that moment {i['Released_Jobs']} orders are in the system, {i['Completed_Jobs']} are finished, "
                    f"{i['Busy_Machines']} machines are busy, and {i['Later arrivals']} more orders arrive later. "
                    f"The urgent order's slack is **{i['Urgent_Slack'] / 60:,.0f} hours** "
                    f"({'it cannot be on time even with no waiting' if i['Urgent_Slack'] < 0 else 'it can be on time if scheduled well'}). "
                    f"Schedule checks: **{len(ok)} of {len(k)} passed**.")
        best = E.best_per_kpi(k)
        if best:
            cards = []
            for lab, title, fmt in [('Total tardiness (min)', 'Lowest total lateness', '{:,.0f} min'), ('Urgent order tardiness (min)', 'Lowest urgent-order lateness', '{:,.0f} min'),
                                    ('Makespan (min)', 'Earliest finish of all orders', '{:,.1f} days'), ('On-time orders', 'Most orders on time', '{:.0f} of ' + str(len(sim.jobs)))]:
                names, v = best[lab]
                val = fmt.format(v / 1440 if 'days' in fmt else v)
                chips = ''.join(f"<span class='mai-chip' style='border-color:{C.COLORS[n]}'><i style='background:{C.COLORS[n]}'></i>{n}</span>" for n in names)
                cards.append(f"<div class='mai-card'><div class='mai-card-t'>{title}</div><div class='mai-card-v'>{val}</div><div>{chips}</div></div>")
            st.markdown("<div class='mai-cards'>" + ''.join(cards) + "</div>", unsafe_allow_html=True)
        t1, t2, t3, t4, t5 = st.tabs(['📊 Comparison', '🏭 Machine activity', '🗓️ Order timeline', '📋 Results table', '⬇️ Downloads'])
        with t1:
            if len(ok): st.plotly_chart(C.kpi_bars(k), width='stretch')
            st.caption('Lower is better for all three. Hover over a bar for the exact value.')
        options = list(res['schedules'])
        with t2:
            if options:
                m2 = st.selectbox('Method', options, key='m_gantt')
                st.plotly_chart(C.gantt(res, m2), width='stretch')
                st.caption('Grey = work that had started before the urgent order arrived (kept unchanged). Black = the urgent order. Hover over a bar for details.')
        with t3:
            if options:
                m3 = st.selectbox('Method', options, key='m_timeline')
                st.plotly_chart(C.timeline(res, m3), width='stretch')
                st.caption('Each line runs from when the order arrives to when it is finished. ✕ = finished late; | = due date.')
        with t4:
            show = k.reindex(columns=['Method', 'Total tardiness (min)', 'Urgent order tardiness (min)', 'Makespan (min)', 'On-time orders',
                                      'Orders late > 24 h', 'Orders late > 48 h', 'Orders late > 72 h', 'Priority-weighted tardiness',
                                      'Schedule check', 'Run time (s)', 'Notes'])
            st.dataframe(show, hide_index=True, width='stretch',
                         column_config={c: st.column_config.NumberColumn(format='%.1f') for c in ['Total tardiness (min)', 'Urgent order tardiness (min)', 'Makespan (min)', 'Priority-weighted tardiness']})
            st.caption('Orders late > 24/48/72 h are cancellation **what-if** counts with assumed thresholds, not observed customer data. '
                       'Priority-weighted tardiness uses weight 6 − priority (priority 1 counts 5×).')
        with t5:
            d1, d2, d3 = st.columns(3)
            pdf_method = options[0] if options else None
            if options:
                pdf_method = d1.selectbox('Method for the PDF charts', options, key='m_pdf')
                if d1.button('📄 Prepare PDF report', width='stretch'):
                    with st.spinner('Building the PDF…'):
                        st.session_state.pdf = (id(res), pdf_method, R.build_pdf(res, pdf_method))
                p = st.session_state.get('pdf')
                if p and p[0] == id(res):
                    d1.download_button(f'⬇️ Download PDF ({p[1]})', p[2], file_name=f"Mai_report_{i['Urgent order']}_{i['Arrival fraction']:.2f}.pdf",
                                       mime='application/pdf', width='stretch', type='primary')
                d2.download_button('Schedules (CSV)', pd.concat(res['schedules'].values()).to_csv(index=False), file_name='schedules.csv', width='stretch')
            d3.download_button('KPIs (CSV)', k.to_csv(index=False), file_name='kpis.csv', width='stretch')

# ====================================================================================================
elif page == 'Data':
    st.title('Factory data')
    st.markdown("<p class='mai-note'>The app starts with the original thesis dataset. You can upload new orders, edit them here, or load a "
                "complete dataset in the same format. Results with changed data are <b>not</b> the validated thesis results.</p>", unsafe_allow_html=True)
    tab1, tab2, tab3, tab4 = st.tabs(['Current data', 'Upload orders (Excel)', 'Edit orders', 'Upload full dataset (ZIP)'])
    with tab1:
        st.dataframe(sim.orders_table(), hide_index=True, width='stretch', height=420)
        c1, c2 = st.columns(2)
        c1.download_button('⬇️ Orders as Excel (also a template for uploads)', D.orders_to_excel(D.current_orders(sim)),
                           file_name='6-Data Order.xlsx', width='stretch')
        if not sim.is_original and c2.button('↩️ Back to the original dataset', width='stretch'):
            set_dataset(E.ORIGINAL_ZIP.read_bytes(), 'Original dataset (Tarigan, 2025)'); st.rerun()
        with st.expander('Machines and products'):
            st.dataframe(sim.M.machines, hide_index=True, width='stretch')
            st.dataframe(sim.M.products, hide_index=True, width='stretch')
    with tab2:
        st.markdown('Upload an Excel file with these columns (download the current orders as a template):')
        st.table(pd.DataFrame({'Column': list(D.EXPLAIN), 'Meaning': list(D.EXPLAIN.values())}))
        f = st.file_uploader('Orders Excel (.xlsx)', type=['xlsx'])
        if f is not None:
            try:
                df = D.read_orders_excel(f.getvalue()); clean, errs = D.check_orders(df, D.product_types(sim))
            except ValueError as e:
                clean, errs = None, [str(e)]
            if errs:
                st.error('Please fix these problems and upload again:\n\n' + '\n'.join(f'- {e}' for e in errs))
            else:
                st.success(f'{len(clean)} orders read with no problems.')
                st.dataframe(clean, hide_index=True, width='stretch', height=250)
                if st.button('Use these orders', type='primary'):
                    if set_dataset(D.dataset_with_orders(st.session_state.zip, clean), f'Custom orders ({f.name})'):
                        st.success('Done. Go to **Run a scenario**.'); st.rerun()
    with tab3:
        st.markdown('Change values, add rows at the bottom, or delete rows (select a row, then the bin icon). Then press **Apply**.')
        edited = st.data_editor(D.current_orders(sim), num_rows='dynamic', width='stretch', height=420, key='editor',
                                column_config={'Prioritas': st.column_config.NumberColumn(min_value=1, max_value=5, step=1, help='1 = most urgent'),
                                               'Tipe Produk': st.column_config.SelectboxColumn(options=D.product_types(sim)),
                                               'Running Meter': st.column_config.NumberColumn(min_value=1, format='%d'),
                                               'InDate': st.column_config.DatetimeColumn(format='YYYY-MM-DD HH:mm'),
                                               'Deadline': st.column_config.DatetimeColumn(format='YYYY-MM-DD HH:mm')})
        if st.button('Apply changes', type='primary'):
            clean, errs = D.check_orders(edited, D.product_types(sim))
            if errs:
                st.error('Please fix:\n\n' + '\n'.join(f'- {e}' for e in errs))
            elif set_dataset(D.dataset_with_orders(st.session_state.zip, clean), 'Edited orders'):
                st.success('Changes applied. Go to **Run a scenario**.'); st.rerun()
    with tab4:
        st.markdown('A ZIP with the same six Excel files as the original dataset (machines, processes, routings, widths, product types, orders).')
        z = st.file_uploader('Dataset ZIP', type=['zip'])
        if z is not None and st.button('Load this dataset', type='primary'):
            if set_dataset(z.getvalue(), f'Custom dataset ({z.name})'):
                st.success('Dataset loaded.'); st.rerun()

# ====================================================================================================
else:
    st.title('About the method')
    st.markdown("""
**The factory.** A flexible-packaging plant with 15 machines in 5 process stages (printing, dry lamination, extrusion, slitting and bag making), 26 product types and 59 orders. Data: Tarigan, M. (2025), *Data for Flexible Packaging Scheduling*, Mendeley Data, DOI 10.17632/h66hb89k6z.1.

**The question.** When an order suddenly becomes urgent, how should the remaining work be rescheduled?

**Fair comparison.**
- Every method starts from the same factory state, the result of EDD scheduling up to the moment the urgent order arrives.
- Operations already started are kept.
- No method sees an order before it arrives.
- Every schedule is checked: route order, eligible machines, durations, no machine overlaps, release times, and the unchanged history.

| Method | How it decides |
|---|---|
| EDD | Earliest due date first |
| FIFO | First come, first served |
| SPT | Shortest processing time first |
| Least Slack | Smallest (time to due date − remaining work) first |
| Critical Ratio | Smallest (time to due date ÷ remaining work) first |
| ATC (priority-weighted) | Apparent Tardiness Cost: priority weight, slack and operation time (Vepsäläinen & Morton, 1987) |
| Priority-first Least Slack | Most urgent priority class first, then least slack |
| Rolling CP-SAT | Optimizer (Google OR-Tools CP-SAT). It replans every time a new order arrives, first minimising total tardiness, then the finish time of the last order |

**Priority.** The original values 1–5 are used unchanged, with 1 = most urgent (approved by the supervisor; consistent with the dataset authors' tie-break).

**Main thesis findings** (original data):
- Least Slack is the best simple rule across the 944 scenarios.
- Rolling CP-SAT gives the lowest tardiness.
- Most lateness comes from one large order, J7.
- Priority-aware rules did not improve on Least Slack.

**Validity.** The scheduling code in this app is copied verbatim from the thesis notebook, and an automatic test confirms that the app reproduces the saved thesis results.
""")
    st.caption('Mai Scheduling Simulator · thesis: AI-Driven Production Planning and Scheduling Simulator')
