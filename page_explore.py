"""'Explorer' page: all 944 thesis scenarios on one grid (urgent order × arrival point). Tap a square to open it."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import engine as E
import charts as C
from i18n import t
from ui import tfmt, conv, ulab, unit, cards

FR = [round(0.20 + 0.05 * k, 2) for k in range(16)]

@st.cache_data(show_spinner=False)
def _data():
    d = pd.read_csv(E.find_file('thesis_944_scenarios.csv', 'thesis_results'))
    n = d.Scenario.str[1:].astype(int) - 1
    d['Arrival point'] = [FR[i % 16] for i in n]; d['Row'] = n // 16
    return d

def render(sim):
    st.title(t('All 944 scenarios at a glance'))
    st.markdown(f"<p class='rp-note'>{t('Each square is one thesis scenario: a row is the order that becomes urgent, a column is when it arrives. Colour shows the result on the original data. Tap a square, then open it to see the full analysis.')}</p>", unsafe_allow_html=True)
    d = _data()
    views = {'ls_gain': 'Least Slack vs EDD (saving)', 'total': 'Total lateness', 'urgent': 'Urgent-order lateness'}
    c1, c2 = st.columns([2, 1])
    view = c1.segmented_control(t('Colour by'), list(views), default='ls_gain', format_func=lambda v: t(views[v]), key='ex_view') or 'ls_gain'
    rule = c2.selectbox(t('Rule'), ['Least Slack', 'EDD', 'Critical Ratio', 'SPT', 'FIFO'], disabled=view == 'ls_gain', key='ex_rule')
    if view == 'ls_gain':
        p = d.pivot_table(index='Scenario', columns='Method', values='Total tardiness (min)')
        val = (p['EDD'] - p['Least Slack']).rename('v').reset_index()
        cs, mid = [[0, '#d43c3c'], [0.5, '#f2f2f2'], [1, '#0a8f4e']], 0
        lab = t('Saving of Least Slack vs EDD')
    else:
        col = 'Total tardiness (min)' if view == 'total' else 'Urgent order tardiness (min)'
        val = d[d.Method == rule][['Scenario', col]].rename(columns={col: 'v'})
        cs, mid = [[0, '#f2f6fc'], [0.35, '#8cb8ec'], [1, '#0f2a4a']], None
        lab = f"{t(views[view])} ({rule})"
    g = d.drop_duplicates('Scenario')[['Scenario', 'Urgent job', 'Arrival point', 'Row', 'Slack (min)']].merge(val, on='Scenario')
    g['vu'] = conv(g.v)
    jobs = sorted(g['Urgent job'].unique(), key=lambda k: int(k[1:]))
    z = g.pivot(index='Urgent job', columns='Arrival point', values='vu').reindex(jobs)
    zmax = float(z.abs().max().max()) or 1.0
    heat = go.Heatmap(z=z.values, x=[f'{c:.2f}' for c in z.columns], y=jobs, colorscale=cs, xgap=2, ygap=2, hoverinfo='skip',
                      zmid=0 if mid is not None else None, zmin=-zmax if mid is not None else 0, zmax=zmax,
                      colorbar=dict(title=dict(text=ulab(), side='right'), thickness=12))
    tap = go.Scatter(x=[f'{v:.2f}' for v in g['Arrival point']], y=g['Urgent job'], mode='markers',
                     marker=dict(symbol='square', size=18, color='rgba(0,0,0,0.01)'),
                     customdata=g[['Scenario', 'vu']].values, showlegend=False,
                     hovertemplate='<b>%{customdata[0]}</b> · %{y} · ' + t('arrival point') + ' %{x}<br>' + lab + ': %{customdata[1]:,.2f} ' + ulab() + '<extra></extra>')
    fig = go.Figure([heat, tap])
    fig.update_yaxes(categoryorder='array', categoryarray=jobs[::-1], tickfont=dict(size=9), title=t('Urgent order'), showgrid=False)
    fig.update_xaxes(type='category', title=t('Arrival point (0.20 = early … 0.95 = just before its due date)'), showgrid=False, tickangle=0,
                     tickvals=[f'{c:.2f}' for c in FR[::2]])
    fig = C._layout(fig, 1050, lab)
    fig.update_layout(dragmode=False, margin=dict(l=10, r=10), clickmode='event+select')
    fig.update_xaxes(showgrid=False); fig.update_yaxes(showgrid=False)
    ev = st.plotly_chart(fig, width='stretch', on_select='rerun', selection_mode='points', key='ex_grid', config={'displayModeBar': False})
    pts = (ev.selection.points if ev and ev.selection else []) or []
    if view == 'ls_gain':
        better = int((g.v > 1e-6).sum()); worse = int((g.v < -1e-6).sum())
        cards([(t('Least Slack better than EDD'), t('{n} scenarios', n=better), '', ''), (t('Same result'), t('{n} scenarios', n=len(g) - better - worse), '', ''),
               (t('Least Slack worse than EDD'), t('{n} scenarios', n=worse), '', '')])
        st.caption(t('Green = Least Slack causes less lateness than EDD; red = more; light grey = the same.'))
    if pts:
        s = pts[0]['customdata'][0]; row = g[g.Scenario == s].iloc[0]
        st.success(t('Selected {s}: urgent order {u}, arrival point {f}.', s=s, u=row['Urgent job'], f=f"{row['Arrival point']:.2f}"))
        if st.button('⚡ ' + t('Open this scenario'), type='primary', width='stretch'):
            if sim.is_original:
                st.session_state.f_urgent = row['Urgent job']; st.session_state.f_fraction = float(row['Arrival point'])
                st.session_state.run_now = True; st.session_state.pop('example_note', None)
                st.switch_page(st.session_state.pages['scenario'])
            else:
                st.warning(t('Go back to the original data (Data page) to open thesis scenarios.'))
    else:
        st.info('👆 ' + t('Tap any square to select a scenario.'))
