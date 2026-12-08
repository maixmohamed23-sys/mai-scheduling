"""'About' page: what RushPlan does and how it decides."""
import pandas as pd
import streamlit as st
from i18n import t

def render(sim):
    st.title(t('About RushPlan'))
    st.markdown(t('**RushPlan** is a scheduling decision-support app built for the thesis *AI-Driven Production Planning and Scheduling Simulator*. It answers one practical question: **when an urgent order arrives, how should the factory reschedule, and what will it cost?**'))
    st.markdown('### ' + t('What you can do'))
    for icon, a, b in [('⚡', 'Urgent order', 'Make any order urgent at any moment and compare scheduling methods from the same factory situation.'),
                       ('✅', 'Accept order?', 'Enter a new customer order and get the earliest delivery date you can safely promise, and who would pay for rushing it.'),
                       ('🔧', 'What-if', 'Test one more machine at a stage, or splitting a big order into two lots, before investing in it.'),
                       ('🗺️', 'Explorer', 'See all 944 thesis scenarios on one grid and open any of them.'),
                       ('🎓', 'Research', 'The verified results of the thesis study.'),
                       ('📂', 'Data', 'Import your own orders from Excel, CSV or an SAP export, and edit machines and products.')]:
        st.markdown(f'{icon} **{t(a)}**: {t(b)}')
    st.markdown('### ' + t('The factory'))
    st.markdown(t('A flexible-packaging plant with 15 machines in 5 stages (printing, dry lamination, extrusion, slitting and bag making), 26 product types and 59 orders. Data: Tarigan, M. (2025), *Data for Flexible Packaging Scheduling*, Mendeley Data, DOI 10.17632/h66hb89k6z.1.'))
    st.markdown('### ' + t('A fair comparison'))
    for b in ['Every method starts from the same factory state: EDD scheduling up to the moment the urgent order arrives.',
              'Work that has already started is kept.', 'No method sees an order before it arrives.',
              'Every schedule is checked automatically: route order, eligible machines, durations, no machine overlaps, release times, and the unchanged history.']:
        st.markdown('- ' + t(b))
    st.markdown('### ' + t('The methods'))
    rows = [('EDD', 'Earliest due date first'), ('FIFO', 'First come, first served'), ('SPT', 'Shortest processing time first'),
            ('Least Slack', 'Smallest (time to due date − remaining work) first'), ('Critical Ratio', 'Smallest (time to due date ÷ remaining work) first'),
            ('ATC (priority-weighted)', 'Apparent Tardiness Cost: priority weight, slack and operation time (Vepsäläinen & Morton, 1987)'),
            ('Priority-first Least Slack', 'Most urgent priority first, then least slack'),
            ('Rolling CP-SAT', 'Optimizer (Google OR-Tools CP-SAT). It replans every time a new order arrives: first the lowest total lateness, then the earliest finish of the last order.')]
    st.dataframe(pd.DataFrame({t('Method'): [r[0] for r in rows], t('How it decides'): [t(r[1]) for r in rows]}), hide_index=True, width='stretch')
    st.markdown('### ' + t('How “Accept order?” works'))
    st.markdown(t('RushPlan adds the new order on its order date and freezes the factory as it is that day. The optimizer then solves three questions in order of importance: (1) **safe plan**: keep the other orders as on time as possible, then finish the new order as early as possible; (2) **rush plan**: finish the new order as early as possible, then limit the damage to the others; (3) **your date**: meet the requested date with the least damage. Only orders known on that day are used.'))
    st.markdown('### ' + t('Validity'))
    st.markdown(t('The scheduling code is copied unchanged from the thesis notebook, and an automatic test confirms that the app reproduces the saved thesis results. Priority 1 = most urgent (approved by the supervisor).'))
    st.caption('RushPlan · ' + t('Thesis: AI-Driven Production Planning and Scheduling Simulator') + ' · Mai, 2026')
