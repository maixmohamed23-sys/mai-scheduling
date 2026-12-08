"""Charts: interactive (Plotly) for the app and static (Matplotlib) for the PDF report.
Colours: one fixed hue per method (never re-assigned); grey = frozen history; near-black = urgent order."""
import numpy as np, pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from engine import ALL_METHODS
from i18n import t

COLORS = dict(zip(ALL_METHODS, ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647']))
URGENT, HISTORY, INK, GRID, SEP = '#1f1f1f', '#c2c2c2', '#333333', '#e7e7e7', 'white'
FONT = dict(family='Inter, Segoe UI, Arial, sans-serif', size=13, color=INK)
KPI3 = ['Total tardiness (min)', 'Urgent order tardiness (min)', 'Makespan (min)']

def _theme(static=False):
    """Interactive charts follow the app's light/dark theme; the PDF (static) charts are always light."""
    global URGENT, INK, GRID, FONT, SEP
    d = False
    if not static:
        from ui import dark
        d = dark()
    URGENT, INK, GRID = ('#f2f2f2', '#e8e8e8', '#34373d') if d else ('#1f1f1f', '#333333', '#e7e7e7')
    FONT = dict(family='Inter, Segoe UI, Cairo, Arial, sans-serif', size=13, color=INK)
    SEP = '#171614' if d else 'white'
    return d

def _layout(fig, height, title=None):
    d = _theme()
    fig.update_layout(height=height, font=FONT, plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', margin=dict(l=10, r=20, t=96 if title else 30, b=40),
                      title=dict(text=title, x=0, xanchor='left', y=1, yanchor='top', yref='container', pad=dict(t=14), font=dict(size=15)) if title else None,
                      hoverlabel=dict(bgcolor='#24262b' if d else 'white', font_size=12, font_color=INK),
                      legend=dict(orientation='h', yanchor='bottom', y=1.0, yref='paper', x=0, font=dict(size=12)))
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=False, linecolor='#777' if d else '#c2c2c2')
    fig.update_yaxes(showgrid=False, linecolor='#777' if d else '#c2c2c2')
    return fig

def kpi_bars(kpi, unit='days'):
    _theme()
    from ui import conv, unit_label
    ok = kpi[kpi['Schedule check'] == 'PASS']
    titles = [f"{t('Total lateness')} ({t(unit_label(unit))})", f"{t('Urgent-order lateness')} ({t(unit_label(unit))})", f"{t('All orders finished')} ({t(unit_label(unit))})"]
    fig = make_subplots(rows=1, cols=3, horizontal_spacing=0.06, shared_yaxes=True)
    for i, col in enumerate(KPI3, 1):
        v = conv(ok[col], unit)
        fig.add_trace(go.Bar(y=ok.Method, x=v, orientation='h', marker_color=[COLORS[m] for m in ok.Method],
                             text=[f'{x:,.1f}' if unit == 'days' else f'{x:,.0f}' for x in v], textposition='outside', cliponaxis=False, showlegend=False,
                             hovertemplate='<b>%{y}</b><br>' + titles[i - 1] + ': %{x:,.2f}<extra></extra>'), row=1, col=i)
        fig.update_xaxes(range=[0, v.max() * 1.3 if v.max() > 0 else 1], row=1, col=i)
    fig.update_yaxes(autorange='reversed')
    fig = _layout(fig, 110 + 46 * len(ok))
    fig.update_layout(margin=dict(t=50))
    for i, tt in enumerate(titles, 1):
        dom = fig.layout[f'xaxis{"" if i == 1 else i}'].domain
        fig.add_annotation(x=dom[0], y=1.0, xref='paper', yref='paper', yshift=14, text=f'<b>{tt}</b>  <span style="color:#888">↓ {t("better")}</span>',
                           showarrow=False, xanchor='left', font=dict(size=12.5))
    return fig

def _gantt_traces(res, method, showlegend=True):
    _theme()
    P = res['schedules'][method]; arr = res['arrival']; urgent = res['info']['Urgent order']; out = []
    groups = [(t('Started before the urgent arrival (frozen)'), P.Start < arr, HISTORY),
              (t('Urgent order {u}', u=urgent), (P.Start >= arr) & (P.Job_ID == urgent), URGENT),
              (method, (P.Start >= arr) & (P.Job_ID != urgent), COLORS[method])]
    for name, mask, col in groups:
        Q = P[mask]
        if Q.empty: continue
        out.append(go.Bar(y=Q.Machine, x=(Q.Finish - Q.Start) / 1440, base=Q.Start / 1440, orientation='h', name=name, legendgroup=name, showlegend=showlegend,
                          marker=dict(color=col, line=dict(color=SEP, width=1)), width=0.72,
                          customdata=np.stack([Q.Job_ID, Q.Operation_Index, Q.Start / 1440, Q.Finish / 1440, (Q.Finish - Q.Start) / 60], axis=1),
                          hovertemplate='<b>%{customdata[0]}</b> · operation %{customdata[1]}<br>%{y}<br>'
                                        'day %{customdata[2]:.2f} → %{customdata[3]:.2f} (%{customdata[4]:.1f} h)<extra></extra>'))
    return out

def gantt(res, method):
    _theme()
    arr = res['arrival']; machines = res['machines']
    fig = go.Figure(_gantt_traces(res, method))
    fig.add_vline(x=arr / 1440, line=dict(color=URGENT, dash='dash', width=1.3))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode='lines', name=t('Urgent order arrives'), line=dict(color=URGENT, dash='dash', width=1.3)))
    fig.update_yaxes(categoryorder='array', categoryarray=machines[::-1])
    fig.update_xaxes(title=t('Days from the start of the order book'))
    return _layout(fig, 520, t('Machine activity: {m}', m=method))

def compare_gantt(res, m1, m2):
    _theme()
    machines = res['machines']; arr = res['arrival']
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.09, subplot_titles=[m1, m2])
    seen = set()
    for row, m in ((1, m1), (2, m2)):
        for tr in _gantt_traces(res, m, showlegend=True):
            if tr.name in seen: tr.showlegend = False
            seen.add(tr.name)
            fig.add_trace(tr, row=row, col=1)
        fig.add_vline(x=arr / 1440, line=dict(color=URGENT, dash='dash', width=1.2), row=row, col=1)
        fig.update_yaxes(categoryorder='array', categoryarray=machines[::-1], row=row, col=1)
    fig.update_xaxes(title=t('Days from the start of the order book'), row=2, col=1)
    fig = _layout(fig, 860, t('Side by side: {a} vs {b}', a=m1, b=m2))
    for a in fig.layout.annotations: a.update(x=0, xanchor='left', font=dict(size=13, color=INK))
    fig.update_layout(legend=dict(y=1.05), margin=dict(t=fig.layout.margin.t + 30 if fig.layout.margin.t else 110))
    return fig

def replay(res, method, step_days=1.0):
    _theme()
    """Animated schedule: bars grow day by day; dashed line = urgent arrival, solid line = 'now'."""
    P = res['schedules'][method].copy(); arr = res['arrival'] / 1440; urgent = res['info']['Urgent order']; machines = res['machines']
    P['s'], P['f'] = P.Start / 1440, P.Finish / 1440
    end = float(np.ceil(P.f.max())); times = list(np.arange(np.floor(arr), end + step_days, step_days))
    cols = {'h': HISTORY, 'u': URGENT, 'm': COLORS[method]}
    def kind(r): return 'h' if r.Start < res['arrival'] else ('u' if r.Job_ID == urgent else 'm')
    P['k'] = [kind(r) for r in P.itertuples()]
    names = {'h': t('Started before the urgent arrival (frozen)'), 'u': t('Urgent order {u}', u=urgent), 'm': method}
    def traces(tm):
        out = []
        for k in ['h', 'u', 'm']:
            Q = P[(P.k == k) & (P.s < tm)]
            w = (np.minimum(Q.f, tm) - Q.s).clip(lower=0)
            out.append(go.Bar(y=Q.Machine, x=w, base=Q.s, orientation='h', name=names[k], marker=dict(color=cols[k], line=dict(color=SEP, width=1)),
                              width=0.72, customdata=Q.Job_ID, hovertemplate='<b>%{customdata}</b> · %{y}<extra></extra>'))
        return out
    def now_line(tm):
        return [dict(type='line', x0=arr, x1=arr, y0=0, y1=1, yref='paper', line=dict(color=URGENT, dash='dash', width=1.2)),
                dict(type='line', x0=tm, x1=tm, y0=0, y1=1, yref='paper', line=dict(color='#1f6fd1', width=2))]
    frames = [go.Frame(data=traces(tm), name=f'{tm:.0f}', layout=dict(shapes=now_line(tm))) for tm in times]
    fig = go.Figure(data=traces(times[0]), frames=frames)
    fig.update_layout(shapes=now_line(times[0]),
                      updatemenus=[dict(type='buttons', showactive=False, x=0, y=-0.16, xanchor='left', yanchor='top', direction='left',
                                        buttons=[dict(label='▶ ' + t('Play'), method='animate', args=[None, dict(frame=dict(duration=350, redraw=True), fromcurrent=True, transition=dict(duration=0))]),
                                                 dict(label='❚❚ ' + t('Pause'), method='animate', args=[[None], dict(frame=dict(duration=0, redraw=False), mode='immediate')])])],
                      sliders=[dict(active=0, x=0.16, y=-0.12, len=0.84, currentvalue=dict(prefix=t('Day') + ' ', font=dict(size=13)),
                                    steps=[dict(label=f'{tm:.0f}', method='animate', args=[[f'{tm:.0f}'], dict(mode='immediate', frame=dict(duration=0, redraw=True))]) for tm in times])])
    fig.update_xaxes(range=[0, end + 0.5], title=t('Days from the start of the order book'))
    fig.update_yaxes(categoryorder='array', categoryarray=machines[::-1])
    fig = _layout(fig, 600, t('Replay: {m}. Press ▶ Play to watch the factory day by day', m=method))
    fig.update_layout(margin=dict(b=120))
    return fig

def arrival_curve(sw, unit, current=None):
    _theme()
    from ui import conv, unit_label
    ok = sw[sw['Schedule check'] == 'PASS']
    fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.08)
    for m in [x for x in ALL_METHODS if x in set(ok.Method)]:
        q = ok[ok.Method == m].sort_values('Arrival point')
        for c, col in ((1, 'Total tardiness (min)'), (2, 'Urgent order tardiness (min)')):
            fig.add_trace(go.Scatter(x=q['Arrival point'], y=conv(q[col], unit), mode='lines+markers', name=m, legendgroup=m, showlegend=(c == 1),
                                     line=dict(color=COLORS[m], width=2.5), marker=dict(size=7, line=dict(color=SEP, width=1)),
                                     customdata=q['Arrival day'], hovertemplate=f'<b>{m}</b><br>arrival point %{{x:.2f}} (day %{{customdata:.1f}})<br>%{{y:,.2f}} {unit_label(unit)}<extra></extra>'),
                          row=1, col=c)
    if current is not None:
        for c in (1, 2): fig.add_vline(x=current, line=dict(color='#999', dash='dot', width=1), row=1, col=c)
    fig.update_xaxes(title=t('Arrival point (0.20 = early … 0.95 = just before its due date)'))
    fig.update_yaxes(title=t(unit_label(unit)), rangemode='tozero')
    fig = _layout(fig, 470, None)
    fig.update_layout(margin=dict(t=70))
    for i, tt in enumerate([f"{t('Total lateness')} ({t(unit_label(unit))})", f"{t('Urgent-order lateness')} ({t(unit_label(unit))})"], 1):
        dom = fig.layout[f'xaxis{"" if i == 1 else i}'].domain
        fig.add_annotation(x=dom[0], y=1.0, xref='paper', yref='paper', yshift=40, text=f'<b>{tt}</b>  <span style="color:#888">↓ {t("better")}</span>', showarrow=False, xanchor='left')
    return fig

def timeline(res, method):
    _theme()
    P = res['schedules'][method]; urgent = res['info']['Urgent order']; rel, due = res['release'], res['due']
    comp = P.groupby('Job_ID').Finish.max()
    jobs = sorted(comp.index, key=lambda k: (rel[k], int(''.join(ch for ch in k if ch.isdigit()) or 0)))
    labels = [k + (' (' + t('urgent') + ')' if k == urgent else '') for k in jobs]
    fig = go.Figure()
    for k, lab in zip(jobs, labels):
        col = URGENT if k == urgent else COLORS[method]
        fig.add_trace(go.Scatter(x=[rel[k] / 1440, comp[k] / 1440], y=[lab, lab], mode='lines', line=dict(color=col, width=3),
                                 hoverinfo='skip', showlegend=False))
    late = np.array([comp[k] > due[k] + 1e-6 for k in jobs])
    for flag, sym, name in [(False, 'circle', t('Finished on time')), (True, 'x', t('Finished late'))]:
        idx = [i for i in range(len(jobs)) if late[i] == flag]
        if not idx: continue
        fig.add_trace(go.Scatter(x=[comp[jobs[i]] / 1440 for i in idx], y=[labels[i] for i in idx], mode='markers', name=name,
                                 marker=dict(symbol=sym, size=11 if flag else 8, color=[URGENT if jobs[i] == urgent else COLORS[method] for i in idx], line=dict(color=SEP, width=1)),
                                 customdata=[[rel[jobs[i]] / 1440, comp[jobs[i]] / 1440, due[jobs[i]] / 1440, max(0, comp[jobs[i]] - due[jobs[i]]) / 60, res['priority'][jobs[i]]] for i in idx],
                                 hovertemplate='<b>%{y}</b> (priority %{customdata[4]})<br>arrives day %{customdata[0]:.2f}<br>'
                                               'finishes day %{customdata[1]:.2f}<br>due day %{customdata[2]:.2f}<br>late by %{customdata[3]:.1f} h<extra></extra>'))
    fig.add_trace(go.Scatter(x=[due[k] / 1440 for k in jobs], y=labels, mode='markers', name=t('Due date'),
                             marker=dict(symbol='line-ns-open', size=12, color='#555555', line=dict(width=2)), hoverinfo='skip'))
    fig.add_vline(x=res['arrival'] / 1440, line=dict(color=URGENT, dash='dash', width=1.3))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode='lines', name=t('Urgent order arrives'), line=dict(color=URGENT, dash='dash', width=1.3)))
    fig.update_yaxes(categoryorder='array', categoryarray=labels[::-1], tickfont=dict(size=10))
    fig.update_xaxes(title=t('Days from the start of the order book'))
    return _layout(fig, max(420, 15 * len(jobs) + 120), t('Order timeline: {m}. Arrival → completion, with due dates', m=method))

# ---------------- static versions for the PDF report ----------------
def _style(ax):
    ax.spines[['top', 'right']].set_visible(False); ax.grid(axis='x', color=GRID); ax.set_axisbelow(True)

def kpi_bars_static(kpi):
    _theme(static=True)
    ok = kpi[kpi['Schedule check'] == 'PASS']
    fig, axes = plt.subplots(1, 3, figsize=(11, 0.5 * len(ok) + 1.6))
    for ax, col in zip(axes, KPI3):
        y = np.arange(len(ok))[::-1]
        b = ax.barh(y, ok[col], color=[COLORS[m] for m in ok.Method], height=0.62)
        ax.bar_label(b, labels=[f'{v:,.0f}' for v in ok[col]], fontsize=7, padding=2)
        ax.set_yticks(y); ax.set_yticklabels(ok.Method if ax is axes[0] else [''] * len(ok), fontsize=8)
        ax.set_title(col + ' (lower is better)', loc='left', fontsize=9); _style(ax); ax.set_xlim(0, max(ok[col].max() * 1.25, 1))
    fig.tight_layout(); return fig

def gantt_static(res, method):
    _theme(static=True)
    P = res['schedules'][method]; arr = res['arrival']; urgent = res['info']['Urgent order']; machines = res['machines']
    fig, ax = plt.subplots(figsize=(11, 5))
    for i, m in enumerate(machines):
        for o in P[P.Machine == m].itertuples():
            c = HISTORY if o.Start < arr else (URGENT if o.Job_ID == urgent else COLORS[method])
            ax.barh(i, (o.Finish - o.Start) / 1440, left=o.Start / 1440, height=0.7, color=c, edgecolor='white', linewidth=0.5)
    ax.axvline(arr / 1440, color=URGENT, ls='--', lw=1)
    ax.set_yticks(range(len(machines))); ax.set_yticklabels(machines, fontsize=7); ax.invert_yaxis(); ax.set_xlabel('Days from simulation start', fontsize=8); _style(ax)
    ax.legend(handles=[Patch(color=HISTORY, label='Frozen (started before arrival)'), Patch(color=URGENT, label=f'Urgent order {urgent}'), Patch(color=COLORS[method], label=method)],
              ncol=3, frameon=False, fontsize=7, loc='lower left', bbox_to_anchor=(0, 1.0))
    ax.set_title(f'Machine activity: {method}', loc='left', fontsize=10, pad=20); fig.tight_layout(); return fig

def timeline_static(res, method):
    _theme(static=True)
    P = res['schedules'][method]; urgent = res['info']['Urgent order']; rel, due = res['release'], res['due']
    comp = P.groupby('Job_ID').Finish.max(); jobs = sorted(comp.index, key=lambda k: (rel[k], k))
    fig, ax = plt.subplots(figsize=(11, 0.16 * len(jobs) + 1.6))
    for i, k in enumerate(jobs):
        late = comp[k] > due[k] + 1e-6; col = URGENT if k == urgent else COLORS[method]
        ax.plot([rel[k] / 1440, comp[k] / 1440], [i, i], color=col, lw=2, solid_capstyle='round')
        ax.plot(comp[k] / 1440, i, 'X' if late else 'o', ms=8 if late else 3.5, color=col, mec='white', mew=0.5)
        ax.plot(due[k] / 1440, i, '|', ms=7, mew=1.6, color='#555555')
    ax.axvline(res['arrival'] / 1440, color=URGENT, ls='--', lw=1)
    ax.set_yticks(range(len(jobs))); ax.set_yticklabels([k + (' (urgent)' if k == urgent else '') for k in jobs], fontsize=5.5)
    ax.invert_yaxis(); ax.set_xlabel('Days from simulation start', fontsize=8); _style(ax)
    ax.set_title(f'Order timeline: {method} (X = finished late, | = due date)', loc='left', fontsize=10); fig.tight_layout(); return fig
