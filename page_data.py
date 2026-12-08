"""'Data' page: see the factory data, import orders from any spreadsheet or an ERP (SAP) export,
edit orders, machines and products, or load a complete dataset."""
import re
import pandas as pd
import streamlit as st
import engine as E
import data_io as D
from i18n import t
from ui import dataset_badge

FIELDS = {'No': 'Order number', 'Tipe Produk': 'Product type', 'Running Meter': 'Quantity (running metres)',
          'InDate': 'Order date', 'Deadline': 'Due date', 'Prioritas': 'Priority (optional)'}

def set_dataset(zip_bytes, name):
    try:
        st.session_state.get_sim(E.dataset_hash(zip_bytes), zip_bytes)
    except Exception as e:
        st.error(t('This data could not be loaded: {e}', e=e)); return False
    st.session_state.zip, st.session_state.zip_name = zip_bytes, name
    for k in ('res', 'accept', 'whatif', 'sweep', 'pdf'): st.session_state.pop(k, None)
    return True

def render(sim):
    st.title(t('Factory data'))
    st.markdown(dataset_badge(sim, st.session_state.zip_name) + f" <span class='rp-note'>{t('{o} orders · {m} machines', o=len(sim.jobs), m=len(sim.M.machine_map))}</span>",
                unsafe_allow_html=True)
    st.markdown(f"<p class='rp-note'>{t('RushPlan starts with the thesis dataset. Bring your own orders from any Excel or CSV file, including an export from SAP or another ERP system. Data you load stays in your browser session only and is not stored on the server. Results with changed data are not the validated thesis results.')}</p>", unsafe_allow_html=True)
    tabs = st.tabs(['📋 ' + t('Current data'), '📥 ' + t('Import orders'), '✏️ ' + t('Edit orders'), '🏭 ' + t('Machines'), '🧩 ' + t('Products'), '🗜️ ' + t('Full dataset (ZIP)')])
    with tabs[0]: _current(sim)
    with tabs[1]: _import(sim)
    with tabs[2]: _edit_orders(sim)
    with tabs[3]: _machines(sim)
    with tabs[4]: _products(sim)
    with tabs[5]: _zip()

def _current(sim):
    tab = sim.orders_table()
    st.dataframe(tab, hide_index=True, width='stretch', height=420)
    c1, c2 = st.columns(2)
    c1.download_button('⬇️ ' + t('Orders as Excel (template)'), D.orders_to_excel(D.current_orders(sim)), file_name='6-Data Order.xlsx', width='stretch')
    if not sim.is_original and c2.button('↩️ ' + t('Back to the original thesis data'), width='stretch', type='primary'):
        set_dataset(E.ORIGINAL_ZIP.read_bytes(), 'Original dataset (Tarigan, 2025)'); st.rerun()

def _import(sim):
    st.markdown('**' + t('Upload orders from any spreadsheet') + '**')
    st.markdown(t('Excel or CSV, any column names, any common date format. RushPlan recognises the columns automatically (also SAP names such as *Order*, *Material*, *Order quantity*, *Basic finish date*); you only confirm or correct the matching.'))
    with st.expander('🏢 ' + t('Coming from SAP or another ERP?')):
        st.markdown(t('In SAP, open the production-order list (for example transaction COOIS), show the columns Order, Material, Order quantity, Basic start date, Basic finish date and Priority, and export it to Excel. Upload that file here. Other ERP systems work the same way: export the open orders to Excel or CSV.'))
        st.download_button('⬇️ ' + t('Download a sample SAP-style export (to try it)'), D.sap_sample(sim), file_name='SAP_COOIS_export_sample.xlsx', width='stretch')
    f = st.file_uploader(t('Orders file (.xlsx or .csv)'), type=['xlsx', 'csv'], key='imp_file')
    if f is None: return
    try:
        raw = D.read_any(f.getvalue(), f.name)
    except Exception as e:
        st.error(t('Could not read the file: {e}', e=e)); return
    st.caption(t('{r} rows and {c} columns found. First rows:', r=len(raw), c=len(raw.columns)))
    st.dataframe(raw.head(5), hide_index=True, width='stretch')
    guess = D.guess_mapping(raw.columns)
    st.markdown('**' + t('1. Match the columns') + '**')
    cols = st.columns(3); mapping = {}
    opts = ['—'] + list(raw.columns)
    for n, (field, label) in enumerate(FIELDS.items()):
        g = guess.get(field)
        sel = cols[n % 3].selectbox(t(label), opts, index=opts.index(g) if g in opts else 0, key=f'map_{field}')
        mapping[field] = None if sel == '—' else sel
    need = [f for f in ['Tipe Produk', 'Running Meter', 'InDate', 'Deadline'] if not mapping.get(f)]
    if need:
        st.warning(t('Please choose a column for: {x}', x=', '.join(t(FIELDS[f]) for f in need))); return
    prods = D.product_types(sim)
    values = raw[mapping['Tipe Produk']].astype(str).str.strip()
    known = pd.to_numeric(values, errors='coerce').isin(prods).all()
    pmap = None
    if not known:
        st.markdown('**' + t('2. Match your products to the factory product types') + '**')
        st.caption(t('Your file uses its own product names. Choose the factory product type for each one (Products tab: add new types first if needed).'))
        uniq = sorted(values.unique())
        def auto(u):
            m = re.search(r'(\d+)\s*$', u)
            return int(m.group(1)) if m and int(m.group(1)) in prods else prods[0]
        tbl = pd.DataFrame({t('Your product'): uniq, t('Factory product type'): [auto(u) for u in uniq]})
        tbl = st.data_editor(tbl, hide_index=True, width='stretch', disabled=[t('Your product')], key='pmap',
                             column_config={t('Factory product type'): st.column_config.SelectboxColumn(options=prods, required=True)})
        pmap = dict(zip(tbl.iloc[:, 0].astype(str), tbl.iloc[:, 1]))
        st.caption(t('Product names ending in a factory type number (for example FILM-12) are matched automatically; check the others.'))
    orders, notes = D.apply_mapping(raw, mapping, product_map=pmap)
    for n in notes: st.info(t(n))
    clean, errs = D.check_orders(orders[D.COLS], prods)
    st.markdown('**' + t('3. Check and use') + '**')
    if errs:
        st.error(t('Please fix these problems:') + '\n\n' + '\n'.join(f'- {e}' for e in errs))
        st.dataframe(orders.head(10), hide_index=True, width='stretch'); return
    st.success(t('{n} orders are ready, with no problems.', n=len(clean)))
    st.dataframe(orders.head(10), hide_index=True, width='stretch')
    if st.button('✅ ' + t('Use these orders'), type='primary', width='stretch'):
        if set_dataset(D.dataset_with_orders(st.session_state.zip, clean), f'{t("Imported")}: {f.name}'):
            st.success(t('Done. Open ⚡ Urgent order or ✅ Accept order? to work with your data.')); st.rerun()

def _edit_orders(sim):
    st.markdown(t('Change values, add rows at the bottom, or delete rows (select a row, then the bin icon). Then press **Apply**.'))
    edited = st.data_editor(D.current_orders(sim), num_rows='dynamic', width='stretch', height=420, key='editor',
                            column_config={'Prioritas': st.column_config.NumberColumn(t('Priority'), min_value=1, max_value=5, step=1, help=t('1 = most urgent')),
                                           'Tipe Produk': st.column_config.SelectboxColumn(t('Product type'), options=D.product_types(sim)),
                                           'Running Meter': st.column_config.NumberColumn(t('Quantity (running metres)'), min_value=1, format='%d'),
                                           'InDate': st.column_config.DatetimeColumn(t('Order date'), format='YYYY-MM-DD HH:mm'),
                                           'Deadline': st.column_config.DatetimeColumn(t('Due date'), format='YYYY-MM-DD HH:mm')})
    if st.button(t('Apply changes'), type='primary', key='apply_orders'):
        clean, errs = D.check_orders(edited, D.product_types(sim))
        if errs: st.error(t('Please fix these problems:') + '\n\n' + '\n'.join(f'- {e}' for e in errs))
        elif set_dataset(D.dataset_with_orders(st.session_state.zip, clean), t('Edited orders')):
            st.success(t('Changes applied.')); st.rerun()

def _machines(sim):
    st.markdown(t('Add, remove or change machines. Each machine belongs to one stage (P1 Printing, P2 Dry lamination, P3 Extrusion, P4 Slitting, P5 Bag making). Processing time = metres ÷ minimum speed × ratio speed, plus the setup time.'))
    m = D.machines_table(st.session_state.zip)
    stages = list(D.STAGE_KEY)
    ed = st.data_editor(m, num_rows='dynamic', width='stretch', key='mach_ed', hide_index=True,
                        column_config={'Code': st.column_config.TextColumn(t('Code'), required=True),
                                       'Machine Name': st.column_config.TextColumn(t('Name')),
                                       'Stage': st.column_config.SelectboxColumn(t('Stage'), options=stages, required=True),
                                       'Color': st.column_config.NumberColumn(t('Max colours (printing)'), min_value=1, step=1),
                                       'MinSpeed': st.column_config.NumberColumn(t('Minimum speed'), min_value=1),
                                       'Ratio Speed': st.column_config.NumberColumn(t('Ratio speed'), min_value=0.01, format='%.3f'),
                                       'SetupTime': st.column_config.NumberColumn(t('Setup (min)'), min_value=0)})
    if st.button(t('Apply machine changes'), type='primary', key='apply_mach'):
        mm, errs = D.check_machines(ed)
        if errs: st.error(t('Please fix these problems:') + '\n\n' + '\n'.join(f'- {e}' for e in errs))
        elif set_dataset(D.machines_to_zip(st.session_state.zip, mm), t('Edited machines')):
            st.success(t('Changes applied.')); st.rerun()

def _products(sim):
    st.markdown(t('Each product type has a number of printing colours and a routing (the stages it passes through). Add a row for a new product type.'))
    rt = {int(k): ' → '.join(v) for k, v in sim.M.routing_map.items()}
    st.caption(' · '.join(f'{k}: {v}' for k, v in rt.items()))
    p = D.products_table(st.session_state.zip)
    ed = st.data_editor(p, num_rows='dynamic', width='stretch', key='prod_ed', hide_index=True,
                        column_config={'No': st.column_config.NumberColumn(t('Product type'), min_value=1, step=1, required=True),
                                       'Lebar Bahan': st.column_config.NumberColumn(t('Width code'), min_value=1, step=1, required=True),
                                       'Jumlah Warna': st.column_config.NumberColumn(t('Colours'), min_value=0, max_value=12, step=1, required=True),
                                       'Routing': st.column_config.SelectboxColumn(t('Routing'), options=list(rt), required=True)})
    if st.button(t('Apply product changes'), type='primary', key='apply_prod'):
        q = ed.dropna(how='all')
        if q.isna().any().any() or q['No'].duplicated().any():
            st.error(t('Every row needs all four values, and product type numbers must be unique.'))
        elif set_dataset(D.products_to_zip(st.session_state.zip, q), t('Edited products')):
            st.success(t('Changes applied.')); st.rerun()

def _zip():
    st.markdown(t('A ZIP with the same six Excel files as the original dataset (machines, processes, routings, widths, product types, orders).'))
    z = st.file_uploader(t('Dataset ZIP'), type=['zip'], key='zip_up')
    if z is not None and st.button(t('Load this dataset'), type='primary'):
        if set_dataset(z.getvalue(), f'{t("Dataset")}: {z.name}'):
            st.success(t('Dataset loaded.')); st.rerun()
