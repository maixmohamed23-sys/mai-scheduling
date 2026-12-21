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
import json
from workspace import Workspace, member_for

HERE = Path(__file__).resolve().parent
ICON, LOGO = E.find_file('icon.png', 'assets'), E.find_file('logo_wide.png', 'assets')
st.set_page_config(page_title='RushPlan | Production Scheduling', page_icon=str(ICON) if ICON.is_file() else None, layout='wide')
if not E.ORIGINAL_ZIP.is_file():
    st.error('The original dataset file "Data for Flexible Packaging Scheduling.zip" is missing from the app files. '
             'Upload it to the GitHub repository (top level or a folder named data), then reload this page.')
    st.stop()
ui.css()

@st.cache_resource(show_spinner=False)
def demo_sim():
    return E.load_simulator(E.ORIGINAL_ZIP.read_bytes())

def get_sim(key, zip_bytes):
    if zip_bytes == E.ORIGINAL_ZIP.read_bytes():
        return demo_sim()
    cached = st.session_state.get('factory_sim')
    if cached is None or cached[0] != key:
        cached = key, E.load_simulator(zip_bytes)
        st.session_state.factory_sim = cached
    return cached[1]

try:
    settings = st.secrets.get('mai_workspace', {})
    auth = st.secrets.get('auth', {})
except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
    settings = {}
    auth = {}
login_ready = all(auth.get(key) for key in ('client_id', 'client_secret', 'server_metadata_url', 'redirect_uri', 'cookie_secret'))
signed_in = login_ready and bool(getattr(st.user, 'is_logged_in', False))
configured = bool(settings.get('db_path') and settings.get('members'))
member = member_for(st.user.get('sub'), settings.get('members', {})) if configured and signed_in else None
identity = (member.subject, member.factory, member.role) if member else None
if st.session_state.get('workspace_identity') != identity:
    st.session_state.clear()
st.session_state.workspace_identity = identity
store = Workspace(settings['db_path'], member) if member else None
if 'zip' not in st.session_state:
    st.session_state.zip = E.ORIGINAL_ZIP.read_bytes()
    st.session_state.zip_name = 'Demo data · Tarigan, 2025'
sim = get_sim(E.dataset_hash(st.session_state.zip), st.session_state.zip)

def set_dataset(zip_bytes, name):
    try:
        get_sim(E.dataset_hash(zip_bytes), zip_bytes)
    except Exception as e:
        st.error(f'This dataset could not be loaded: {e}'); return False
    st.session_state.zip, st.session_state.zip_name = zip_bytes, name
    for key in ('res', 'pdf', 'sweep', 'run_settings', 'example_note'):
        st.session_state.pop(key, None)
    return True

PAGES = ('Home', 'Factory Data', 'New Scenario', 'Saved Scenarios', 'Thesis results', 'Help')
st.session_state.setdefault('page', 'Home')

def go_to(page_name):
    st.session_state.page = page_name

with st.sidebar:
    st.markdown('### RushPlan')
    st.caption('Production scheduling')
    for destination in PAGES:
        st.button(destination, key=f'nav_{destination}',
                  type='primary' if st.session_state.page == destination else 'tertiary',
                  use_container_width=True, on_click=go_to, args=(destination,))
    st.divider()
    st.caption(st.session_state.zip_name)
    st.caption(f'{len(sim.jobs)} orders · {len(sim.M.machine_map)} machines')
    if member:
        st.caption(f'{member.factory} · {member.role}')
    if signed_in:
        st.button('Sign out', on_click=st.logout)
    elif login_ready:
        st.button('Sign in', on_click=st.login, use_container_width=True)
    else:
        st.button('Factory sign-in', disabled=True, use_container_width=True)
        st.caption('Demo mode · sign-in setup pending')

page = st.session_state.page
unit = st.session_state.get('unit_preference', 'days')
if page in ('New Scenario', 'Thesis results'):
    def update_unit():
        st.session_state.unit_preference = st.session_state.unit_picker

    with st.sidebar:
        unit = st.segmented_control('Time units', ['days', 'hours', 'minutes'],
                                    default=unit, key='unit_picker', on_change=update_unit) or unit

if page == 'Home':
    ui.welcome(HERE, play_motion=not st.session_state.get('pause_hero', False))
    st.toggle('Pause background motion', key='pause_hero')
    demo, private = st.columns(2, gap='medium')

    def start_demo():
        set_dataset(E.ORIGINAL_ZIP.read_bytes(), 'Demo data · Tarigan, 2025')
        page_run._apply_example('The J7 problem', demo_sim())
        go_to('New Scenario')

    with demo, st.container(border=True):
        st.markdown('### Run the research demo')
        st.write('Compare what happens to the production plan when an urgent order arrives.')
        st.button('Try Demo', type='primary', use_container_width=True, on_click=start_demo)
    with private, st.container(border=True):
        st.markdown('### Plan with your factory data')
        st.write('Set up your machines, routes, and orders in your factory workspace.')
        st.button('Use My Factory Data', use_container_width=True, on_click=go_to, args=('Factory Data',))

elif page == 'New Scenario':
    page_run.render(sim, unit)
    result = st.session_state.get('res')
    if store and result and result['schedules']:
        name = st.text_input('Draft name', value=f"Urgent order {result['info']['Urgent order']}")
        if st.button('Save Draft', disabled=not name.strip()):
            payload = dict(st.session_state.run_settings,
                           dataset_name=st.session_state.zip_name,
                           dataset_sha256=E.dataset_hash(st.session_state.zip),
                           kpis=json.loads(result['kpi'].to_json(orient='records')),
                           schedules={k: frame.to_dict('records') for k, frame in result['schedules'].items()})
            store.save(name.strip(), payload, st.session_state.zip)
            st.success('Draft saved.')

elif page == 'Saved Scenarios':
    st.title('Saved scenarios')
    if not store:
        st.info('Sign in from Factory Data to view private scenarios.')
    else:
        records = store.list()
        if not records:
            st.info('Run a comparison and save a draft to start your scenario history.')
        for key, name, created, creator, reviewed in records:
            with st.expander(f'{name} | {created} UTC'):
                payload, dataset = store.load(key)
                st.caption(f'Created by {creator} | ' + (f'Approved {reviewed} UTC' if reviewed else 'Draft'))
                st.dataframe(payload['kpis'])
                schedules = {label: pd.DataFrame(rows) for label, rows in payload['schedules'].items()}
                st.download_button('Download saved schedule', D.schedules_to_excel(
                    {'schedules': schedules, 'kpi': pd.DataFrame(payload['kpis']),
                     'info': {k: v for k, v in payload.items() if k not in ('schedules', 'kpis')}}),
                    file_name='saved_schedule.xlsx', key=f'exp_{key}')
                def reopen(data, config):
                    if E.dataset_hash(data) != config['dataset_sha256']:
                        raise ValueError('The saved dataset does not match its fingerprint.')
                    if set_dataset(data, config['dataset_name']):
                        for k, v in config.items():
                            if k.startswith('f_'):
                                st.session_state[k] = v
                        st.session_state.f_arrival_mode = 'Research fraction'
                        go_to('New Scenario')
                st.button('Open as new draft', key=f'open_{key}', on_click=reopen, args=(dataset, payload))
                if member.role == 'reviewer' and not reviewed:
                    if st.button('Approve this saved schedule', key=f'approve_{key}'):
                        store.approve(key)
                        st.rerun()

elif page == 'Thesis results':
    page_thesis.render(unit)

# ====================================================================================================
elif page == 'Factory Data':
    st.title('Factory data')
    if not member:
        st.markdown("""
        <section class="mai-access">
          <h2>Your factory workspace</h2>
          <p>Manage your machines, routes, and orders to run production scenarios.</p>
        </section>
        """, unsafe_allow_html=True)
        if signed_in:
            st.info('Ask your workspace administrator to assign this account to a factory.')
            st.code(st.user.get('sub', ''), language=None)
        elif login_ready:
            st.button('Sign in to your factory', type='primary', on_click=st.login)
        else:
            st.button('Sign in to your factory', disabled=True)
            st.caption('This preview uses demo data. Factory sign-in needs an identity provider configured in Streamlit Secrets.')
        st.button('Back to Home', on_click=go_to, args=('Home',))
        st.stop()
    st.subheader('1. Download the factory workbook')
    st.download_button('Download factory template', D.factory_template(E.ORIGINAL_ZIP.read_bytes()),
                       file_name='Mai_Factory_Template.xlsx')
    st.subheader('2. Upload and validate')
    upload = st.file_uploader('Factory workbook', type=['xlsx'], key='factory')
    if upload:
        try:
            candidate = D.import_factory(upload.getvalue())
            preview = get_sim(E.dataset_hash(candidate), candidate)
        except Exception as exc:
            st.error(f'Workbook validation failed: {exc}')
        else:
            st.success(f'{len(preview.jobs)} orders and {len(preview.M.machine_map)} machines passed validation.')
            st.dataframe(preview.orders_table().head(12), hide_index=True)
            st.subheader('3. Confirm factory setup')
            if st.button('Use this factory data', type='primary') and set_dataset(candidate, upload.name):
                st.rerun()
    st.divider()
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

**Validity.** The scheduling code in this app is based on the thesis notebook, and an automatic test confirms that the app reproduces the saved thesis results.
""")
    st.caption('RushPlan · thesis: AI-Driven Production Planning and Scheduling Simulator')
