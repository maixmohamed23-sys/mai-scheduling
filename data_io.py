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
