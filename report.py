"""PDF report of one scenario run (A4 landscape pages built with Matplotlib)."""
import io, datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import charts as C
from engine import best_per_kpi

def _text_page(pdf, lines, table=None):
    fig = plt.figure(figsize=(11.69, 8.27)); fig.patch.set_facecolor('white')
    y = 0.94
    for size, weight, text in lines:
        fig.text(0.05, y, text, fontsize=size, weight=weight, color='#1f1f1f', wrap=True); y -= 0.022 + size / 500
    if table is not None:
        ax = fig.add_axes([0.05, 0.05, 0.9, y - 0.08]); ax.axis('off')
        n = len(table.columns); t = ax.table(cellText=table.values, colLabels=list(table.columns), loc='upper left', cellLoc='left', colLoc='left', colWidths=[0.30] + [0.70 / (n - 1)] * (n - 1))
        t.auto_set_font_size(False); t.set_fontsize(7.5); t.scale(1, 1.5)
        for (r, c), cell in t.get_celld().items():
            cell.set_edgecolor('#c2c2c2')
            if r == 0: cell.set_facecolor('#e8eef9'); cell.set_text_props(weight='bold')
    pdf.savefig(fig); plt.close(fig)

def build_pdf(res, detail_method):
    i, k = res['info'], res['kpi']
    scen = (f"original scenario {i['Original scenario']}" if i['Original scenario'] else
            'custom scenario (urgent deadline changed: stress test)' if i['Deadline changed'] else 'custom scenario')
    lines = [(18, 'bold', 'Mai Scheduling Simulator: scenario report'),
             (9, 'normal', f"Generated {datetime.datetime.now():%Y-%m-%d %H:%M} · dataset: {'custom (uploaded/edited)' if i['Custom dataset'] else 'original (Tarigan, 2025, Mendeley Data)'}"),
             (12, 'bold', f"Urgent order {i['Urgent order']} arrives on day {i['Arrival (min)'] / 1440:.2f} ({scen})"),
             (10, 'normal', f"At arrival: {i['Released_Jobs']} orders released, {i['Completed_Jobs']} completed, {i['Busy_Machines']} machines busy, {i['Later arrivals']} more orders arrive later."),
             (10, 'normal', f"Urgent order slack at arrival: {i['Urgent_Slack'] / 1440:.2f} days ({i['Urgent_Slack'] / 60:,.0f} hours)."),
             (10, 'normal', 'All methods start from the same factory state (EDD before the arrival) and keep operations already started.'),
             (10, 'normal', f"Every schedule was checked automatically: {(k['Schedule check'] == 'PASS').sum()} of {len(k)} passed.")]
    for col, (ms, v) in best_per_kpi(k).items():
        lines.append((10, 'normal', f'Best {col.lower()}: {", ".join(ms)} ({v:,.1f})'))
    lines.append((8, 'normal', 'Orders late > 24/48/72 h are cancellation what-if counts with assumed thresholds, not observed customer data.'))
    cols = ['Method', 'Total tardiness (min)', 'Urgent order tardiness (min)', 'Makespan (min)', 'On-time orders', 'Orders late > 24 h',
            'Orders late > 48 h', 'Orders late > 72 h', 'Schedule check']
    tab = k.reindex(columns=cols).copy()
    for c in cols[1:4]:
        tab[c] = tab[c].map(lambda v: '' if v != v else f'{v:,.1f}')
    tab = tab.fillna('')
    tab.columns = ['Method', 'Total tardiness', 'Urgent tardiness', 'Makespan', 'On-time', '> 24 h', '> 48 h', '> 72 h', 'Check']
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        _text_page(pdf, lines, tab)
        for fig in [C.kpi_bars_static(k)] + ([C.gantt_static(res, detail_method), C.timeline_static(res, detail_method)] if detail_method else []):
            fig.set_size_inches(11.69, max(fig.get_size_inches()[1], 4)); pdf.savefig(fig); plt.close(fig)
        d = pdf.infodict(); d['Title'] = 'Mai Scheduling Simulator report'; d['Author'] = 'Mai Scheduling Simulator'
    return buf.getvalue()
