"""'Thesis results' page: the verified research findings, read from the saved result files."""
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import engine as E
import charts as C
from ui import conv, unit_label

def _load(name):
    return pd.read_csv(E.find_file(name, 'thesis_results'))

def _bar(df, x, y, colors, title, unit, fmt=None, height=None):
    v = conv(df[x], unit) if unit else df[x]
    fig = go.Figure(go.Bar(y=df[y], x=v, orientation='h', marker_color=colors, text=[fmt(a) if fmt else f'{a:,.1f}' for a in v],
                           textposition='outside', cliponaxis=False, hovertemplate='<b>%{y}</b>: %{x:,.2f}<extra></extra>'))
    fig.update_yaxes(autorange='reversed'); fig.update_xaxes(range=[0, v.max() * 1.25 if v.max() > 0 else 1])
    return C._layout(fig, height or 90 + 46 * len(df), title)

def render(unit):
    ul = unit_label(unit)
    st.title('Thesis results')
    st.markdown("<p class='mai-note'>The verified findings of the study, read directly from the saved result files of the thesis notebook "
                '(original dataset, Tarigan 2025). These numbers do not change when you upload your own data.</p>', unsafe_allow_html=True)
    r944 = _load('thesis_944_rules_summary.csv').set_index('Method')
    v3 = _load('thesis_v3_cpsat_summary.csv'); w3 = _load('thesis_v3_weighted_estimate.csv').set_index('Method')
    drv = _load('thesis_v6_tardiness_drivers.csv'); v4 = _load('thesis_v4_learned_comparison.csv')
    pr = _load('thesis_v6_priority_summary.csv').set_index('Method'); kp = _load('thesis_v5_kpis_944.csv')
    sota = _load('thesis_sota_papers.csv'); la = _load('thesis_v4_later_arrival_32.csv')
    allv3 = v3[v3.Stratum == 'All sampled (unweighted)'].set_index('Method'); prim_all = sota[sota['Study type'] == 'Primary experiment']
    ls, edd = r944.loc['Least Slack', 'Mean_total_tardiness_min'], r944.loc['EDD', 'Mean_total_tardiness_min']
    cp, ls128 = allv3.loc['Rolling CP-SAT', 'Mean_total_tardiness_min'], allv3.loc['Least Slack', 'Mean_total_tardiness_min']
    j7 = drv.iloc[0]

    tabs = st.tabs(['⭐ Key findings', '📏 Rules on 944 scenarios', '🧠 Optimizer (CP-SAT)', '🤖 Learned scheduler', '⏱️ On time & what-if', '🎖️ Priority', '📚 Literature'])
    with tabs[0]:
        f = [('Best simple rule', 'Least Slack', f'Lowest mean total lateness on all 944 scenarios: {conv(ls, unit):,.1f} {ul} vs {conv(edd, unit):,.1f} for EDD ({(ls - edd) / edd:+.0%}).'),
             ('Optimizer vs best rule', f'{(cp - ls128) / ls128:+.0%}', f'Rolling CP-SAT vs Least Slack on 128 matched scenarios: {conv(cp, unit):,.1f} vs {conv(ls128, unit):,.1f} {ul} mean total lateness.'),
             ('One order drives lateness', f"{j7['Job_ID']}: {j7['Share of all tardiness']:.0%}", f"{j7['Job_ID']} is late in {int(j7['Scenarios late (of 944)'])} of 944 scenarios and causes {j7['Share of all tardiness']:.0%} of all lateness (Least Slack)."),
             ('Learned scheduler (pilot)', 'Not better', 'Imitating the optimizer operation by operation did not beat Least Slack on unseen orders. The action space (job choice only) is the limit.')]
        cols = st.columns(4)
        for c, (t, big, txt) in zip(cols, f):
            c.markdown(f"<div class='mai-kfind'><span>{t}</span><b class='big'>{big}</b><span>{txt}</span></div>", unsafe_allow_html=True)
        st.markdown('')
        f2 = [('Optimizer reaches the best possible', f"{int((la['CP gap to hindsight'] <= 0.01).sum())} of {len(la)}", 'later-arrival cases where Rolling CP-SAT reached the hindsight optimum (0 lateness); Least Slack: '
               f"{int((la['LS gap to hindsight'] <= 0.01).sum())} of {len(la)}."),
              ('Priority-aware rules', 'No gain', 'ATC (priority-weighted) equals Least Slack within noise; "priority first" is worse on every measure.'),
              ('On time', f"{kp[(kp.Group == 'All 944') & (kp.Method == 'Least Slack')].Mean_on_time_rate.iloc[0]:.1%}", 'of orders finish on time with Least Slack (all 944 scenarios); FIFO is the weakest rule.'),
              ('Literature reviewed', f'{len(sota)} papers', f"{(sota['Study type'] == 'Primary experiment').sum()} experiments + {(sota['Study type'] == 'Review').sum()} reviews, {int(sota.Year.min())}–{int(sota.Year.max())}; {(prim_all['Technique family'] != 'Evolutionary (GP)').sum()} of {len(prim_all)} experiments use reinforcement learning.")]
        cols = st.columns(4)
        for c, (t, big, txt) in zip(cols, f2):
            c.markdown(f"<div class='mai-kfind'><span>{t}</span><b class='big'>{big}</b><span>{txt}</span></div>", unsafe_allow_html=True)
    with tabs[1]:
        d = r944.reset_index().sort_values('Mean_total_tardiness_min')
        st.plotly_chart(_bar(d, 'Mean_total_tardiness_min', 'Method', [C.COLORS[m] for m in d.Method], f'Mean total lateness, 944 scenarios ({ul})', unit), width='stretch')
        t = d[['Method', 'Outright_best', 'Best_or_tied_best', 'Better_than_EDD', 'Same_as_EDD', 'Worse_than_EDD']].rename(columns={
            'Outright_best': 'Sole winner', 'Best_or_tied_best': 'Best or tied', 'Better_than_EDD': 'Better than EDD', 'Same_as_EDD': 'Same as EDD', 'Worse_than_EDD': 'Worse than EDD'})
        st.dataframe(t, hide_index=True, width='stretch')
        st.caption('Each rule starts from the same factory state (EDD before the urgent arrival). Counts are numbers of scenarios out of 944.')
    with tabs[2]:
        order = ['EDD', 'Least Slack', 'Rolling CP-SAT', 'Rolling CP-SAT with makespan tie-break']
        strata = [('All sampled (unweighted)', 'All 128 scenarios'), ('A_Later_Arrivals', 'Orders arrive later<br>(32)'), ('B_All_Released_Slack_NonNeg', 'All orders in,<br>urgent can be on time (48)'), ('C_All_Released_Slack_Neg', 'All orders in,<br>urgent cannot be on time (48)')]
        fig = go.Figure()
        for m, col in zip(order, ['#257de0', '#f2a600', '#ec4647', '#c2410c']):
            vals = [conv(v3[(v3.Stratum == s) & (v3.Method == m)].Mean_total_tardiness_min.iloc[0], unit) for s, _ in strata]
            fig.add_trace(go.Bar(name=m, x=[l for _, l in strata], y=vals, marker_color=col, text=[f'{v:,.1f}' for v in vals], textposition='outside', cliponaxis=False))
        fig.update_layout(barmode='group'); fig.update_yaxes(title=ul); fig.update_xaxes(tickangle=0)
        st.plotly_chart(C._layout(fig, 460, f'Mean total lateness by scenario group ({ul})'), width='stretch')
        st.markdown(f"Design-weighted estimate for all 944 scenarios: Rolling CP-SAT is **{conv(-w3.loc['Rolling CP-SAT', 'Weighted_mean_diff_vs_Least_Slack_min'], unit):,.2f} {ul} lower** than Least Slack "
                    f"(95% CI {conv(-w3.loc['Rolling CP-SAT', 'Diff_CI95_high'], unit):,.2f} to {conv(-w3.loc['Rolling CP-SAT', 'Diff_CI95_low'], unit):,.2f}). "
                    'Every replan was proven optimal for the orders visible at that moment; with later arrivals the final result is not always the hindsight optimum.')
    with tabs[3]:
        g = v4[v4.Group.isin(['All test scenarios', 'Later-arrival', 'Single-decision'])]
        fig = go.Figure()
        for m in ['EDD', 'Least Slack', 'Learned dispatcher', 'Rolling CP-SAT with makespan tie-break']:
            q = g[g.Method == m]
            fig.add_trace(go.Bar(name=m, x=q.Group, y=conv(q.Mean_total_tardiness, unit), marker_color={'EDD': '#257de0', 'Least Slack': '#f2a600', 'Learned dispatcher': '#6a4ce2'}.get(m, '#ec4647'),
                                 text=[f'{v:,.1f}' for v in conv(q.Mean_total_tardiness, unit)], textposition='outside', cliponaxis=False))
        fig.update_layout(barmode='group'); fig.update_yaxes(title=ul); fig.update_xaxes(tickangle=0)
        st.plotly_chart(C._layout(fig, 440, f'Held-out test: 208 scenarios from 13 unseen urgent-order templates ({ul})'), width='stretch')
        st.markdown('Method: imitation learning of a dispatching rule from CP-SAT schedules (Ingimundardottir & Runarsson, 2011, 2018). '
                    'Result: worse than Least Slack on unseen templates. Even perfect imitation of the labels would trail Least Slack when orders arrive later, '
                    'because the learner may only choose *which job* runs next, while CP-SAT also chooses machines and when to wait.')
    with tabs[4]:
        a = kp[kp.Group == 'All 944'].set_index('Method')
        fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.12)
        for c, (col, lab) in enumerate([('Mean_on_time_rate', 'Orders finished on time'), ('Urgent_on_time_pct', 'Urgent order on time (% of scenarios)')], 1):
            vals = a[col] * (100 if col == 'Mean_on_time_rate' else 1)
            fig.add_trace(go.Bar(y=a.index, x=vals, orientation='h', marker_color=[C.COLORS[m] for m in a.index], text=[f'{v:.1f}%' for v in vals],
                                 textposition='outside', cliponaxis=False, showlegend=False), row=1, col=c)
            fig.update_xaxes(range=[0, 115], title=lab + ' (%)', row=1, col=c)
        fig.update_yaxes(autorange='reversed')
        st.plotly_chart(C._layout(fig, 330, 'On-time production, all 944 scenarios'), width='stretch')
        t = a[['Urgent_delay_gt_24h', 'Urgent_delay_gt_48h', 'Urgent_delay_gt_72h']].rename(columns=lambda c: 'Urgent order late > ' + c.split('_gt_')[1]).reset_index()
        st.markdown('**Cancellation what-if** (assumed thresholds): number of scenarios, out of 944, where the urgent order is late by more than 24/48/72 hours.')
        st.dataframe(t, hide_index=True, width='stretch')
    with tabs[5]:
        d = pr.reset_index()
        fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.14)
        for c, col in enumerate(['Mean_total_tardiness', 'Mean_weighted_tardiness_w6p'], 1):
            v = conv(d[col], unit)
            fig.add_trace(go.Bar(y=d.Method, x=v, orientation='h', marker_color=[C.COLORS.get(m, '#999') for m in d.Method], text=[f'{x:,.1f}' for x in v],
                                 textposition='outside', cliponaxis=False, showlegend=False), row=1, col=c)
            fig.update_xaxes(range=[0, v.max() * 1.25], title=('Total lateness' if c == 1 else 'Priority-weighted lateness (weight 6 − priority)') + f' ({ul})', row=1, col=c)
        fig.update_yaxes(autorange='reversed')
        st.plotly_chart(C._layout(fig, 300, 'Priority-aware rules on all 944 scenarios'), width='stretch')
        st.markdown(f"Priority 1 = most urgent (approved by the supervisor; consistent with the dataset authors' tie-break). Priority rules gain little because "
                    f"lateness is concentrated in one priority-3 order ({j7['Job_ID']}, {j7['Share of all tardiness']:.0%} of all lateness).")
        st.dataframe(drv.head(6).assign(**{'Share of all tardiness': drv.head(6)['Share of all tardiness'].map('{:.1%}'.format)}), hide_index=True, width='stretch')
    with tabs[6]:
        prim = sota[sota['Study type'] == 'Primary experiment']
        c1, c2 = st.columns(2)
        fam = prim['Technique family'].value_counts()
        c1.plotly_chart(C._layout(go.Figure(go.Bar(y=fam.index, x=fam.values, orientation='h', marker_color='#1f6fd1', text=[f'{v} of {len(prim)}' for v in fam.values],
                                                   textposition='outside', cliponaxis=False)).update_yaxes(autorange='reversed'), 300, 'Technique (primary experiments)'), width='stretch')
        dec = prim['Decision category'].value_counts()
        c2.plotly_chart(C._layout(go.Figure(go.Bar(y=dec.index, x=dec.values, orientation='h', marker_color='#00b894', text=[f'{v} of {len(prim)}' for v in dec.values],
                                                   textposition='outside', cliponaxis=False)).update_yaxes(autorange='reversed'), 300, 'Decision the method makes'), width='stretch')
        st.dataframe(sota[['Paper', 'Year', 'Study type', 'ML / learning model (verified)', 'Decision the method makes (verified)', 'Verification status']],
                     hide_index=True, width='stretch', height=380)
        st.caption(f"{len(sota)} papers, {int(sota.Year.min())}–{int(sota.Year.max())}. Sources checked one by one; 3 entries are partly verified (exact algorithm not confirmed).")
