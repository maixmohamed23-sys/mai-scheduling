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


FACTORY_SHEETS = {
    'Machines': ('1-Machine', ['No', 'Machine Name', 'Code', 'Color', 'MinSpeed', 'Ratio Speed', 'SetupTime']),
    'Routes': ('3-Routing', ['No', 'Routing']),
    'Products': ('5-Product Type', ['No', 'Lebar Bahan', 'Jumlah Warna', 'Routing']),
    'Orders': ('6-Data Order', COLS),
}


def factory_template(base):
    buffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(base)) as archive, pd.ExcelWriter(buffer, engine='openpyxl') as writer:
        for sheet, (prefix, cols) in FACTORY_SHEETS.items():
            name = next(n for n in archive.namelist() if n.rsplit('/', 1)[-1].startswith(prefix))
            frame = pd.read_excel(io.BytesIO(archive.read(name)), header=1)[cols]
            if sheet == 'Machines':
                from factory_schema import legacy_stage
                frame['Stage'] = frame['Machine Name'].map(legacy_stage)
            frame.to_excel(writer, sheet_name=sheet, index=False)
    return buffer.getvalue()


def import_factory(content):
    path = io.BytesIO(content)
    with zipfile.ZipFile(path) as workbook:
        if sum(item.file_size for item in workbook.infolist()) > 100_000_000:
            raise ValueError('Workbook expands beyond the supported size.')
    path.seek(0)
    frames = pd.read_excel(path, sheet_name=None)
    for name, (_, cols) in FACTORY_SHEETS.items():
        frame = frames.get(name)
        required = cols + (['Stage'] if name == 'Machines' else [])
        if frame is None or frame.empty or not set(required) <= set(frame.columns):
            raise ValueError(f'{name}: provide rows and columns {", ".join(required)}.')
        if frame['No'].duplicated().any():
            raise ValueError(f'{name}: duplicate values in No.')
        if name != 'Orders':
            for col in required:
                invalid = frame[col].isna()
                if col == 'Color':
                    continue
                if invalid.any():
                    raise ValueError(f'{name}, row {invalid.idxmax()+2}: {col} is required.')
    m = frames['Machines']
    if m['Code'].astype(str).duplicated().any():
        raise ValueError('Machines: machine codes must be unique.')
    for col in ('MinSpeed', 'Ratio Speed', 'SetupTime'):
        values = pd.to_numeric(m[col], errors='coerce')
        invalid = values.isna() | (values < 0 if col == 'SetupTime' else values <= 0)
        if invalid.any():
            raise ValueError(f'Machines, row {invalid.idxmax()+2}: invalid {col}.')
    routes = frames['Routes']
    products = frames['Products']
    for name, frame, cols in [('Routes', routes, ['No']), ('Products', products, ['No', 'Routing', 'Lebar Bahan', 'Jumlah Warna'])]:
        for col in cols:
            numeric = pd.to_numeric(frame[col], errors='coerce')
            invalid = numeric.isna() | (numeric % 1 != 0)
            if invalid.any():
                raise ValueError(f'{name}, row {invalid.idxmax()+2}: {col} must be an integer.')
            frame[col] = numeric.astype(int)
    used_stages = set(m['Stage'].astype(str).str.strip())
    m['Stage'] = m['Stage'].astype(str).str.strip()
    if 'P2' in used_stages:
        used_stages.add('P2b')
    for idx, route in routes['Routing'].items():
        unknown = set(str(route).split('-')) - used_stages
        if unknown:
            raise ValueError(f'Routes, row {idx+2}: no machines for {", ".join(sorted(unknown))}.')
    missing = ~products['Routing'].isin(routes['No'])
    if missing.any():
        raise ValueError(f'Products, row {missing.idxmax()+2}: unknown routing.')
    orders, errors = check_orders(frames['Orders'][COLS], products['No'])
    if errors:
        raise ValueError('Orders: ' + ' '.join(errors))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, (prefix, _) in FACTORY_SHEETS.items():
            if name == 'Orders':
                content = orders_to_excel(orders)
            else:
                book = io.BytesIO()
                frames[name].to_excel(book, index=False, startrow=1)
                content = book.getvalue()
            archive.writestr(prefix + '.xlsx', content)
    return buffer.getvalue()


def schedules_to_excel(result):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
        pd.concat(result['schedules'].values(), ignore_index=True).to_excel(writer, sheet_name='Schedule', index=False)
        result['kpi'].to_excel(writer, sheet_name='KPIs', index=False)
        pd.DataFrame(result['info'].items(), columns=['Field', 'Value']).to_excel(writer, sheet_name='Scenario', index=False)
    # Spreadsheet strings from factory uploads must remain literal text.
    buffer.seek(0)
    workbook = openpyxl.load_workbook(buffer)
    for sheet in workbook:
        for row in sheet:
            for cell in row:
                if cell.data_type == 'f':
                    cell.data_type = 's'
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()
