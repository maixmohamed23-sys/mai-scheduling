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

COLORS = dict(zip(ALL_METHODS, ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647']))
URGENT, HISTORY, INK, GRID = '#1f1f1f', '#c2c2c2', '#333333', '#e7e7e7'
FONT = dict(family='Inter, Segoe UI, Arial, sans-serif', size=13, color=INK)
KPI3 = ['Total tardiness (min)', 'Urgent order tardiness (min)', 'Makespan (min)']

def _layout(fig, height, title=None):
    fig.update_layout(height=height, font=FONT, plot_bgcolor='white', paper_bgcolor='white', margin=dict(l=10, r=20, t=96 if title else 30, b=40),
                      title=dict(text=title, x=0, xanchor='left', y=1, yanchor='top', yref='container', pad=dict(t=14), font=dict(size=15)) if title else None,
                      hoverlabel=dict(bgcolor='white', font_size=12),
                      legend=dict(orientation='h', yanchor='bottom', y=1.0, yref='paper', x=0, font=dict(size=12)))
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=False, linecolor='#c2c2c2')
    fig.update_yaxes(showgrid=False, linecolor='#c2c2c2')
    return fig

def kpi_bars(kpi):
    ok = kpi[kpi['Schedule check'] == 'PASS']
    fig = make_subplots(rows=1, cols=3, subplot_titles=[c + '  ↓ better' for c in KPI3], horizontal_spacing=0.08, shared_yaxes=True)
    for i, col in enumerate(KPI3, 1):
        fig.add_trace(go.Bar(y=ok.Method, x=ok[col], orientation='h', marker_color=[COLORS[m] for m in ok.Method],
                             text=[f'{v:,.0f}' for v in ok[col]], textposition='outside', cliponaxis=False, showlegend=False,
                             hovertemplate='<b>%{y}</b><br>' + col + ': %{x:,.1f}<extra></extra>'), row=1, col=i)
        fig.update_xaxes(range=[0, max(ok[col].max() * 1.25, 1)], row=1, col=i)
    fig.update_yaxes(autorange='reversed')
    for a in fig.layout.annotations: a.update(x=a.x - 0.13, xanchor='left', font=dict(size=13))
    return _layout(fig, 90 + 46 * len(ok))

def gantt(res, method):
    P = res['schedules'][method]; arr = res['arrival']; urgent = res['info']['Urgent order']
    machines = res['machines']; ypos = {m: i for i, m in enumerate(machines)}
    fig = go.Figure()
    groups = [('Started before the urgent arrival (frozen)', P.Start < arr, HISTORY),
              (f'Urgent order {urgent}', (P.Start >= arr) & (P.Job_ID == urgent), URGENT),
              (method, (P.Start >= arr) & (P.Job_ID != urgent), COLORS[method])]
    for name, mask, col in groups:
        Q = P[mask]
        if Q.empty: continue
        fig.add_trace(go.Bar(y=Q.Machine, x=(Q.Finish - Q.Start) / 1440, base=Q.Start / 1440, orientation='h', name=name,
                             marker=dict(color=col, line=dict(color='white', width=1)), width=0.72,
                             customdata=np.stack([Q.Job_ID, Q.Operation_Index, Q.Start / 1440, Q.Finish / 1440, (Q.Finish - Q.Start) / 60], axis=1),
                             hovertemplate='<b>%{customdata[0]}</b> · operation %{customdata[1]}<br>%{y}<br>'
                                           'day %{customdata[2]:.2f} → %{customdata[3]:.2f} (%{customdata[4]:.1f} h)<extra></extra>'))
    fig.add_vline(x=arr / 1440, line=dict(color=URGENT, dash='dash', width=1.3))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode='lines', name='Urgent order arrives', line=dict(color=URGENT, dash='dash', width=1.3)))
    fig.update_yaxes(categoryorder='array', categoryarray=machines[::-1])
    fig.update_xaxes(title='Days from simulation start')
    return _layout(fig, 520, f'Machine activity — {method}')

def timeline(res, method):
    P = res['schedules'][method]; urgent = res['info']['Urgent order']; rel, due = res['release'], res['due']
    comp = P.groupby('Job_ID').Finish.max()
    jobs = sorted(comp.index, key=lambda k: (rel[k], int(''.join(ch for ch in k if ch.isdigit()) or 0)))
    labels = [k + (' (urgent)' if k == urgent else '') for k in jobs]
    fig = go.Figure()
    for k, lab in zip(jobs, labels):
        col = URGENT if k == urgent else COLORS[method]
        fig.add_trace(go.Scatter(x=[rel[k] / 1440, comp[k] / 1440], y=[lab, lab], mode='lines', line=dict(color=col, width=3),
                                 hoverinfo='skip', showlegend=False))
    late = np.array([comp[k] > due[k] + 1e-6 for k in jobs])
    for flag, sym, name in [(False, 'circle', 'Finished on time'), (True, 'x', 'Finished late')]:
        idx = [i for i in range(len(jobs)) if late[i] == flag]
        if not idx: continue
        fig.add_trace(go.Scatter(x=[comp[jobs[i]] / 1440 for i in idx], y=[labels[i] for i in idx], mode='markers', name=name,
                                 marker=dict(symbol=sym, size=11 if flag else 8, color=[URGENT if jobs[i] == urgent else COLORS[method] for i in idx], line=dict(color='white', width=1)),
                                 customdata=[[rel[jobs[i]] / 1440, comp[jobs[i]] / 1440, due[jobs[i]] / 1440, max(0, comp[jobs[i]] - due[jobs[i]]) / 60, res['priority'][jobs[i]]] for i in idx],
                                 hovertemplate='<b>%{y}</b> (priority %{customdata[4]})<br>arrives day %{customdata[0]:.2f}<br>'
                                               'finishes day %{customdata[1]:.2f}<br>due day %{customdata[2]:.2f}<br>late by %{customdata[3]:.1f} h<extra></extra>'))
    fig.add_trace(go.Scatter(x=[due[k] / 1440 for k in jobs], y=labels, mode='markers', name='Due date',
                             marker=dict(symbol='line-ns-open', size=12, color='#555555', line=dict(width=2)), hoverinfo='skip'))
    fig.add_vline(x=res['arrival'] / 1440, line=dict(color=URGENT, dash='dash', width=1.3))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode='lines', name='Urgent order arrives', line=dict(color=URGENT, dash='dash', width=1.3)))
    fig.update_yaxes(categoryorder='array', categoryarray=labels[::-1], tickfont=dict(size=10))
    fig.update_xaxes(title='Days from simulation start')
    return _layout(fig, max(420, 15 * len(jobs) + 120), f'Order timeline — {method}: arrival → completion, with due dates')

# ---------------- static versions for the PDF report ----------------
def _style(ax):
    ax.spines[['top', 'right']].set_visible(False); ax.grid(axis='x', color=GRID); ax.set_axisbelow(True)

def kpi_bars_static(kpi):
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
