"""Reading, checking and writing order data in the original dataset format (Tarigan, 2025)."""
import io, zipfile
import pandas as pd
import openpyxl
from openpyxl.styles import Font

ORDER_FILE = 'Data for Flexible Packaging Scheduling/6-Data Order.xlsx'
COLS = ['No', 'Prioritas', 'Tipe Produk', 'Running Meter', 'InDate', 'Deadline']
EXPLAIN = {'No': 'Order number (whole number, unique)', 'Prioritas': 'Priority 1-5 (1 = most urgent)',
           'Tipe Produk': 'Product type number (must exist in 5-Product Type)', 'Running Meter': 'Quantity in running metres (> 0)',
           'InDate': 'Date the order arrives', 'Deadline': 'Due date (after InDate)'}

def read_orders_excel(data):
    """Accepts the original layout (title row, then headers) or headers in the first row."""
    last = None
    for header in (1, 0):
        try:
            df = pd.read_excel(io.BytesIO(data), header=header)
        except Exception as e:
            raise ValueError(f'Could not read the Excel file: {e}')
        df.columns = [str(c).strip() for c in df.columns]
        if all(c in df.columns for c in COLS):
            return df[COLS].dropna(how='all').reset_index(drop=True)
        last = list(df.columns)
    raise ValueError(f'Missing columns. Needed: {", ".join(COLS)}. Found: {", ".join(map(str, last))}')

def check_orders(df, product_types):
    """Returns (clean_df, errors). Errors are plain sentences a user can act on."""
    errs = []
    d = df.copy()
    for c in COLS:
        if d[c].isna().any():
            rows = ', '.join(str(i + 1) for i in d.index[d[c].isna()][:5])
            errs.append(f'Column "{c}" has empty cells (rows {rows}).')
    if errs: return d, errs
    for c in ['No', 'Prioritas', 'Tipe Produk']:
        num = pd.to_numeric(d[c], errors='coerce')
        if num.isna().any() or (num % 1 != 0).any():
            errs.append(f'Column "{c}" must contain whole numbers.')
        d[c] = num
    d['Running Meter'] = pd.to_numeric(d['Running Meter'], errors='coerce')
    if d['Running Meter'].isna().any() or (d['Running Meter'] <= 0).any():
        errs.append('Column "Running Meter" must be numbers greater than 0.')
    for c in ['InDate', 'Deadline']:
        dt = pd.to_datetime(d[c], errors='coerce')
        if dt.isna().any():
            errs.append(f'Column "{c}" must contain dates.')
        d[c] = dt
    if errs: return d, errs
    d[['No', 'Prioritas', 'Tipe Produk']] = d[['No', 'Prioritas', 'Tipe Produk']].astype(int)
    if d['No'].duplicated().any():
        errs.append(f'Order numbers must be unique (repeated: {sorted(set(d.loc[d["No"].duplicated(), "No"]))}).')
    if (d['No'] < 1).any():
        errs.append('Order numbers must be 1 or more.')
    if (~d['Prioritas'].between(1, 5)).any():
        errs.append('Prioritas must be between 1 and 5.')
    bad = sorted(set(d['Tipe Produk']) - set(product_types))
    if bad:
        errs.append(f'Unknown product types {bad}. Allowed: {sorted(product_types)}.')
    if (d['Deadline'] <= d['InDate']).any():
        rows = ', '.join(str(n) for n in d.loc[d['Deadline'] <= d['InDate'], 'No'][:5])
        errs.append(f'Deadline must be after InDate (orders {rows}).')
    if len(d) < 2:
        errs.append('At least 2 orders are needed.')
    return d.sort_values('No').reset_index(drop=True), errs

def orders_to_excel(d):
    """Write orders in the original layout: title row 'Data Order', header row, data. Day and Due Dates are
    recomputed from the dates so the simulator's consistency check passes."""
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Sheet1'
    ws['A1'] = 'Data Order'; ws['A1'].font = Font(bold=True)
    head = COLS + ['Day', 'Due Dates']; ws.append(head)
    for no, prio, prod, metres, indate, deadline in d[COLS].itertuples(index=False, name=None):
        indate, deadline = pd.Timestamp(indate), pd.Timestamp(deadline)
        mins = (deadline - indate).total_seconds() / 60
        ws.append([int(no), int(prio), int(prod), float(metres), indate.to_pydatetime(), deadline.to_pydatetime(), round(mins / 1440, 4), mins])
    for row in ws.iter_rows(min_row=3, min_col=5, max_col=6):
        for c in row: c.number_format = 'yyyy-mm-dd hh:mm'
    for col, w in zip('ABCDEFGH', [6, 10, 12, 15, 18, 18, 8, 12]): ws.column_dimensions[col].width = w
    bio = io.BytesIO(); wb.save(bio); return bio.getvalue()

def dataset_with_orders(base_zip, d):
    """Copy of the dataset ZIP with only the order file replaced."""
    src = zipfile.ZipFile(io.BytesIO(base_zip)); out = io.BytesIO()
    names = src.namelist()
    target = next((n for n in names if n.endswith('6-Data Order.xlsx')), ORDER_FILE)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for n in names:
            if n != target: z.writestr(n, src.read(n))
        z.writestr(target, orders_to_excel(d))
    return out.getvalue()

def current_orders(sim):
    """Orders of a loaded simulator in the editable input format."""
    o = sim.M.orders
    return pd.DataFrame({'No': o['Job_No'].astype(int), 'Prioritas': o['Priority'].astype(int), 'Tipe Produk': o['Product_Type'].astype(int),
                         'Running Meter': o['Running_Meter'].astype(float), 'InDate': pd.to_datetime(o['InDate_DT']),
                         'Deadline': pd.to_datetime(o['Deadline_DT'])})

def product_types(sim):
    return sorted(int(p) for p in sim.M.product_map)


# =====================================================================================================
# Editing other dataset files (machines, products) and what-if changes
# =====================================================================================================
MACHINE_FILE, PRODUCT_FILE = '1-Machine.xlsx', '5-Product Type.xlsx'
STAGE_WORD = {'P1': 'Printing', 'P2': 'Drylaminasi', 'P3': 'Extrusion', 'P4': 'Sliting', 'P5': 'Bag Making'}
STAGE_KEY = {'P1': 'printing', 'P2': 'drylaminasi', 'P3': 'extrusion', 'P4': 'sliting', 'P5': 'bag making'}

def _sheet_bytes(title, head, rows, widths=None):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Sheet1'
    ws['A1'] = title; ws['A1'].font = Font(bold=True); ws.append(head)
    for r in rows: ws.append(list(r))
    bio = io.BytesIO(); wb.save(bio); return bio.getvalue()

def _replace(base_zip, files):
    """Copy of the dataset ZIP with the given files (matched by file name ending) replaced."""
    src = zipfile.ZipFile(io.BytesIO(base_zip)); out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for n in src.namelist():
            new = next((b for end, b in files.items() if n.endswith(end)), None)
            z.writestr(n, new if new is not None else src.read(n))
    return out.getvalue()

def read_sheet(base_zip, end):
    src = zipfile.ZipFile(io.BytesIO(base_zip))
    name = next(n for n in src.namelist() if n.endswith(end))
    return pd.read_excel(io.BytesIO(src.read(name)), header=1)

def machines_table(base_zip):
    m = read_sheet(base_zip, MACHINE_FILE)
    m.columns = ['No', 'Machine Name', 'Code', 'Color', 'MinSpeed', 'Ratio Speed', 'SetupTime']
    m['Stage'] = [next((p for p, k in STAGE_KEY.items() if k in str(n).lower()), '') for n in m['Machine Name']]
    return m[['Code', 'Machine Name', 'Stage', 'Color', 'MinSpeed', 'Ratio Speed', 'SetupTime']]

def check_machines(m):
    errs = []
    m = m.dropna(how='all').copy()
    if m['Code'].isna().any() or m['Code'].astype(str).str.strip().eq('').any(): errs.append('Every machine needs a code (for example M16).')
    if m['Code'].astype(str).duplicated().any(): errs.append('Machine codes must be unique.')
    if (~m['Stage'].isin(list(STAGE_KEY))).any(): errs.append('Every machine needs a stage (P1 to P5).')
    for c in ['MinSpeed', 'Ratio Speed', 'SetupTime']:
        v = pd.to_numeric(m[c], errors='coerce')
        if v.isna().any() or (v < 0).any() or (c != 'SetupTime' and (v <= 0).any()): errs.append(f'"{c}" must be a number above 0.')
    p1 = m[m['Stage'] == 'P1']
    if len(p1) and pd.to_numeric(p1['Color'], errors='coerce').isna().any(): errs.append('Printing machines (P1) need the maximum number of colours.')
    for p in STAGE_KEY:
        if not (m['Stage'] == p).any(): errs.append(f'Stage {p} ({STAGE_WORD[p]}) needs at least one machine.')
    return m, errs

def machines_to_zip(base_zip, m):
    rows = []
    for i, r in enumerate(m.itertuples(index=False), 1):
        name = str(r[1]) if STAGE_KEY[r[2]] in str(r[1]).lower() else f'{STAGE_WORD[r[2]]} {r[1]}'
        col = None if r[2] != 'P1' or pd.isna(r[3]) else int(r[3])
        rows.append([i, name, str(r[0]), col, float(r[4]), float(r[5]), float(r[6])])
    b = _sheet_bytes('List of Machine', ['No', 'Machine Name', 'Code', 'Color', 'MinSpeed', 'Ratio Speed', 'SetupTime'], rows)
    return _replace(base_zip, {MACHINE_FILE: b, '4-Width.xlsx': b})

def add_machine(base_zip, stage):
    """What-if: one extra machine at a stage, a copy of the fastest machine of that stage."""
    m = machines_table(base_zip)
    st_m = m[m['Stage'] == stage].copy(); st_m['_t'] = st_m['Ratio Speed'] / st_m['MinSpeed']
    best = st_m.sort_values('_t').iloc[0]
    code = f"M{max(int(str(c)[1:]) for c in m['Code'] if str(c)[1:].isdigit()) + 1}"
    new = best.drop('_t').copy(); new['Code'] = code; new['Machine Name'] = f"{best['Machine Name']} (extra)"
    return machines_to_zip(base_zip, pd.concat([m, new.to_frame().T], ignore_index=True)), code, best['Code']

def products_table(base_zip):
    p = read_sheet(base_zip, PRODUCT_FILE); p.columns = ['No', 'Lebar Bahan', 'Jumlah Warna', 'Routing']; return p

def products_to_zip(base_zip, p):
    rows = [[int(r[0]), int(r[1]), int(r[2]), int(r[3])] for r in p.dropna(how='all').itertuples(index=False)]
    return _replace(base_zip, {PRODUCT_FILE: _sheet_bytes('Product Type', ['No', 'Lebar Bahan', 'Jumlah Warna', 'Routing'], rows)})

def split_order(base_zip, orders, job_no, parts=2):
    """What-if: split one order into equal lots with the same dates. Returns (zip, {new_job_id: original_job_id})."""
    d = orders.copy(); row = d[d['No'] == job_no].iloc[0]; nxt = int(d['No'].max()) + 1
    d.loc[d['No'] == job_no, 'Running Meter'] = row['Running Meter'] / parts
    extra, mapping = [], {}
    for k in range(parts - 1):
        r = row.copy(); r['No'] = nxt + k; r['Running Meter'] = row['Running Meter'] / parts; extra.append(r)
        mapping[f'J{nxt + k}'] = f'J{job_no}'
    d = pd.concat([d, pd.DataFrame(extra)], ignore_index=True)
    return dataset_with_orders(base_zip, d), mapping

def add_order(base_zip, orders, product, metres, priority, indate, deadline):
    d = orders.copy(); no = int(d['No'].max()) + 1
    d = pd.concat([d, pd.DataFrame([{'No': no, 'Prioritas': int(priority), 'Tipe Produk': int(product), 'Running Meter': float(metres),
                                      'InDate': pd.Timestamp(indate), 'Deadline': pd.Timestamp(deadline)}])], ignore_index=True)
    return dataset_with_orders(base_zip, d), f'J{no}'

# =====================================================================================================
# Smart import: any column names (incl. SAP exports), CSV or Excel, flexible dates and priorities
# =====================================================================================================
SYNONYMS = {
    'No': ['no', 'order', 'order no', 'order number', 'order id', 'production order', 'sales order', 'id', 'nomor', 'po', 'job'],
    'Prioritas': ['prioritas', 'priority', 'prio', 'urgency', 'order priority'],
    'Tipe Produk': ['tipe produk', 'product type', 'product', 'material', 'material number', 'type', 'produk', 'item', 'sku'],
    'Running Meter': ['running meter', 'running metres', 'quantity', 'qty', 'order quantity', 'order quantity (gmein)', 'total order quantity',
                      'target quantity', 'meters', 'metres', 'amount', 'jumlah', 'volume'],
    'InDate': ['indate', 'order date', 'created on', 'start date', 'basic start date', 'release date', 'received', 'arrival', 'tanggal masuk', 'date in'],
    'Deadline': ['deadline', 'due date', 'due', 'basic finish date', 'finish date', 'delivery date', 'requested date', 'requested delivery date',
                 'scheduled finish', 'end date'],
}
SAP_HEADERS = {'No': 'Order', 'Tipe Produk': 'Material', 'Running Meter': 'Order quantity (GMEIN)', 'InDate': 'Basic start date',
               'Deadline': 'Basic finish date', 'Prioritas': 'Priority'}

def _norm(s):
    return ' '.join(str(s).lower().replace('_', ' ').replace('-', ' ').split())

def read_any(data, filename):
    """Read CSV or Excel; find the header row automatically (first of the first 5 rows with mostly text)."""
    name = filename.lower()
    if name.endswith('.csv'):
        txt = data.decode('utf-8-sig', errors='replace')
        sep = max([',', ';', '\t'], key=txt[:2000].count)
        raw = pd.read_csv(io.StringIO(txt), sep=sep, header=None, dtype=str)
    else:
        raw = pd.read_excel(io.BytesIO(data), header=None)
    best, score = 0, -1
    for i in range(min(5, len(raw))):
        vals = [v for v in raw.iloc[i].tolist() if pd.notna(v) and str(v).strip()]
        s = sum(1 for v in vals if not str(v).replace('.', '').replace('-', '').isdigit()) + sum(_guess_field(v) is not None for v in vals) * 2
        if s > score: best, score = i, s
    df = raw.iloc[best + 1:].copy(); df.columns = [str(c).strip() for c in raw.iloc[best]]
    df = df.loc[:, [c for c in df.columns if c and c != 'nan']]
    return df.dropna(how='all').reset_index(drop=True)

def _guess_field(col):
    n = _norm(col)
    for f, syn in SYNONYMS.items():
        if n in syn: return f
    for f, syn in SYNONYMS.items():
        if any(len(s) > 3 and s in n for s in syn): return f
    return None

def guess_mapping(columns):
    out = {}
    for c in columns:
        f = _guess_field(c)
        if f and f not in out: out[f] = c
    return out

def _dates(s):
    if pd.api.types.is_datetime64_any_dtype(s): return s
    txt = s.astype(str)
    euro = txt.str.contains(r'^\d{1,2}[./]\d{1,2}[./]\d{2,4}', regex=True).mean() > 0.5
    a = pd.to_datetime(s, errors='coerce', dayfirst=euro, format='mixed')
    b = pd.to_datetime(s, errors='coerce', dayfirst=not euro, format='mixed')
    return a if a.notna().sum() >= b.notna().sum() else b

def _priority(s):
    words = {'very high': 1, 'urgent': 1, 'high': 2, 'medium': 3, 'normal': 3, 'low': 4, 'very low': 5}
    num = pd.to_numeric(s, errors='coerce')
    txt = s.astype(str).str.lower().str.strip().map(words)
    out = num.fillna(txt)
    if num.notna().any() and num.max() > 5:          # e.g. SAP priorities 1-9: rescale to 1-5
        out = (1 + (num - num.min()) / max(num.max() - num.min(), 1) * 4).round()
    return out.fillna(3).clip(1, 5).astype(int)

def apply_mapping(df, mapping, product_map=None, default_priority=3):
    """Build the six standard columns. Returns (orders, notes). Non-numeric order numbers are renumbered 1..n;
    product values are translated with product_map {value: product type number} when given."""
    notes = []
    o = pd.DataFrame(index=df.index)
    raw_no = df[mapping['No']] if mapping.get('No') else pd.Series(range(1, len(df) + 1), index=df.index)
    num = pd.to_numeric(raw_no, errors='coerce')
    if num.isna().any() or num.duplicated().any() or (num < 1).any():
        o['No'] = range(1, len(df) + 1); notes.append('Order numbers were not simple unique numbers, so they were renumbered 1, 2, 3, ... (original IDs kept in the preview).')
    else:
        o['No'] = num.astype(int)
    o['Prioritas'] = _priority(df[mapping['Prioritas']]) if mapping.get('Prioritas') else default_priority
    if not mapping.get('Prioritas'): notes.append('No priority column: every order gets priority 3 (normal).')
    prod = df[mapping['Tipe Produk']]
    o['Tipe Produk'] = prod.map(lambda v: product_map.get(str(v).strip())) if product_map else pd.to_numeric(prod, errors='coerce')
    q = df[mapping['Running Meter']]
    o['Running Meter'] = pd.to_numeric(q.astype(str).str.replace(',', '').str.replace(' ', ''), errors='coerce') if q.dtype == object else pd.to_numeric(q, errors='coerce')
    o['InDate'] = _dates(df[mapping['InDate']]); o['Deadline'] = _dates(df[mapping['Deadline']])
    o['Original ID'] = raw_no.astype(str).values
    return o, notes

def sap_sample(sim):
    """The current orders written like an SAP production-order export (COOIS-style headers), for demonstrations."""
    o = current_orders(sim)
    d = pd.DataFrame({'Order': [f'1000{n:03d}' for n in o['No']], 'Material': [f'FILM-{p:02d}' for p in o['Tipe Produk']],
                      'Order quantity (GMEIN)': o['Running Meter'], 'Unit': 'M', 'Basic start date': o['InDate'].dt.strftime('%d.%m.%Y'),
                      'Basic finish date': o['Deadline'].dt.strftime('%d.%m.%Y'), 'Priority': o['Prioritas']})
    bio = io.BytesIO(); d.to_excel(bio, index=False); return bio.getvalue()
