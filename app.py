"""Mai Scheduling: production planning and scheduling simulator (Streamlit app).
Run:  streamlit run app.py"""
from pathlib import Path
import pandas as pd
import streamlit as st
import engine as E
import data_io as D
import charts as C
import report as R
import ui
import page_run
import page_thesis

HERE = Path(__file__).resolve().parent
ICON, LOGO = E.find_file('icon.png', 'assets'), E.find_file('logo_wide.png', 'assets')
st.set_page_config(page_title='Mai Scheduling Simulator', page_icon=str(ICON) if ICON.is_file() else '🏭', layout='wide')
if not E.ORIGINAL_ZIP.is_file():
    st.error('The original dataset file "Data for Flexible Packaging Scheduling.zip" is missing from the app files. '
             'Upload it to the GitHub repository (top level or a folder named data), then reload this page.')
    st.stop()
ui.css()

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
    page = st.radio('Page', ['Run a scenario', 'Thesis results', 'Data', 'About the method'], label_visibility='collapsed')
    unit = st.segmented_control('Show times in', ['days', 'hours', 'minutes'], default='days', key='unit') or 'days'
    color = '#e6f4ea;color:#0a6b2d' if sim.is_original else '#fff4e0;color:#8a5a00'
    st.markdown(f"<span class='mai-badge' style='background:{color}'>Dataset: {st.session_state.zip_name}</span>", unsafe_allow_html=True)
    st.caption(f'{len(sim.jobs)} orders · {len(sim.M.machine_map)} machines')

# ====================================================================================================
if page == 'Run a scenario':
    page_run.render(sim, unit)

elif page == 'Thesis results':
    page_thesis.render(unit)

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
