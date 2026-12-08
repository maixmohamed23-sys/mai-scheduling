"""'Accept order?' page: can we take a new order, and which delivery date can we safely promise?"""
import datetime as dt
import pandas as pd
import streamlit as st
import engine as E
import data_io as D
import charts as C
from i18n import t, is_ar
from ui import cards, verdict, tfmt, dataset_badge

C.COLORS.update({'Safe plan': '#0a8f4e', 'Your date': '#e08a00', 'Rush plan': '#d43c3c'})

def _when(sim, minutes):
    ts = sim.M.SIM_START + pd.Timedelta(minutes=float(minutes))
    return ts.strftime('%d/%m/%Y %H:%M') if is_ar() else ts.strftime('%a %d %b %Y, %H:%M')

def _short(sim, minutes):
    ts = sim.M.SIM_START + pd.Timedelta(minutes=float(minutes))
    return ts.strftime('%d/%m · %H:%M') if is_ar() else ts.strftime('%a %d %b · %H:%M')

def _product_label(sim, p):
    pm = sim.M.product_map[int(p)]; route = ' → '.join(sim.M.routing_map[pm['Routing_ID']])
    return t('Type {p} · {c} colours · {r}', p=p, c=pm['Colors'], r=route)

@st.cache_data(show_spinner=False, max_entries=30)
def _promise(key, nid, req, _sim2):
    return E.promise(_sim2, nid, requested_due=req)

def render(sim):
    st.title(t('Can we accept this order?'))
    st.markdown(f"<p class='rp-note'>{t('A customer asks for a new order. Enter it below: RushPlan checks the factory as it is on that day and tells you whether the requested date is possible, the earliest date you can safely promise, and who would pay for rushing it.')}</p>", unsafe_allow_html=True)
    if not sim.is_original: st.markdown(dataset_badge(sim, st.session_state.zip_name), unsafe_allow_html=True)
    o = D.current_orders(sim)
    first, last = o['InDate'].min().date(), o['InDate'].max().date()
    with st.form('accept_form', border=True):
        c1, c2, c3 = st.columns([3, 2, 1])
        prod = c1.selectbox(t('Product'), D.product_types(sim), index=D.product_types(sim).index(12) if 12 in D.product_types(sim) else 0,
                            format_func=lambda p: _product_label(sim, p))
        metres = c2.number_input(t('Quantity (running metres)'), 1000, 3_000_000, 250_000, step=10_000)
        prio = c3.selectbox(t('Priority'), [1, 2, 3, 4, 5], index=1, help=t('1 = most urgent'))
        d1, d2 = st.columns(2)
        today = d1.date_input(t('Order date (today)'), value=min(max(dt.date(2022, 9, 25), first), last), min_value=first, max_value=last,
                              help=t('The factory is simulated as it is on this day. The dataset order book runs from {a} to {b}.', a=first, b=last))
        want = d2.date_input(t('Requested delivery date'), value=dt.date(2022, 10, 10), min_value=first + dt.timedelta(days=1))
        go = st.form_submit_button('✅ ' + t('Check this order'), type='primary', width='stretch')
    if go:
        if want <= today:
            st.error(t('The requested date must be after the order date.')); return
        zip2, nid = D.add_order(st.session_state.zip, o, prod, metres, prio, pd.Timestamp(today), pd.Timestamp(want))
        with st.spinner(t('Checking the factory… (about 5–30 seconds)')):
            try:
                sim2 = st.session_state.get_sim(E.dataset_hash(zip2), zip2)
                req = (pd.Timestamp(want) - sim2.M.SIM_START).total_seconds() / 60
                r = _promise(E.dataset_hash(zip2), nid, req, sim2)
            except Exception as e:
                st.error(t('Could not check this order: {e}', e=e)); return
        st.session_state.accept = dict(r=r, nid=nid, req=req, sim2=sim2, inp=(prod, metres, prio, today, want))
    a = st.session_state.get('accept')
    if not a:
        st.info(t('💡 Try: product type 12, 700,000 m, priority 1, order date 1 Oct 2022, requested 8 Oct 2022. Then try a later date.'))
        return
    _show(a)

def _show(a):
    r, nid, req, sim2 = a['r'], a['nid'], a['req'], a['sim2']
    safe, rush = r['safe_finish'], r['rush_finish']
    base_late = r['safe_late']
    def harm(plan):
        lat = r[plan + '_late']
        rows = [(k, lat[k] - base_late.get(k, 0.0)) for k in lat if lat[k] - base_late.get(k, 0.0) > 1e-3]
        return sorted(rows, key=lambda x: -x[1])
    if req >= safe - 1e-6:
        plan = 'safe'
        verdict('ok', '✅ ' + t('Yes, accept it.'),
                t('It can be ready by <b>{s}</b>, before the requested date ({q}), <b>without delaying any other order</b>.', s=_when(sim2, safe), q=_when(sim2, req)))
    elif req >= rush - 1e-6 and 'asked' in r:
        plan = 'asked'; h = harm('asked')
        verdict('warn', '⚠️ ' + t('Possible, but other customers pay for it.'),
                t('To deliver by <b>{q}</b>, {n} other order(s) will finish later (in total {x}). Without delaying anyone, you can promise <b>{s}</b>.',
                  q=_when(sim2, req), n=len(h), x=tfmt(sum(v for _, v in h)), s=_when(sim2, safe)))
    else:
        plan = 'rush'
        verdict('no', '❌ ' + t('Not possible by the requested date.'),
                t('The earliest possible finish is <b>{r}</b> (rushing it). Without delaying anyone, promise <b>{s}</b>.', r=_when(sim2, rush), s=_when(sim2, safe)))
    hr = harm('rush')
    cards([(t('Requested date'), _short(sim2, req), '', t('order {o} · {m} m', o=nid, m=f"{sim2.jobs[nid]['Running_Meter']:,.0f}")),
           (t('Safe promise date'), _short(sim2, safe), '', t('nobody else is delayed')),
           (t('Fastest possible (rush)'), _short(sim2, rush), '',
            t('{n} other order(s) delayed by {x} in total', n=len(hr), x=tfmt(sum(v for _, v in hr))) if hr else t('no one else is delayed'))])
    shown = st.segmented_control(t('Show the plan'), ['safe'] + (['asked'] if 'asked' in r else []) + ['rush'], default=plan, key='acc_plan',
                                 format_func=lambda x: {'safe': '🟢 ' + t('Safe plan'), 'asked': '🟠 ' + t('Your date'), 'rush': '🔴 ' + t('Rush plan')}[x]) or plan
    h = harm(shown) if shown != 'safe' else []
    if h:
        st.markdown('**' + t('Orders that would finish later than in the safe plan') + '**')
        st.dataframe(pd.DataFrame([{t('Order'): k, t('Priority'): int(sim2.jobs[k]['Priority']), t('Extra delay'): tfmt(v),
                                    t('Due'): _when(sim2, sim2.jobs[k]['Absolute_Due_Time'])} for k, v in h]), hide_index=True, width='stretch')
    name = {'safe': 'Safe plan', 'asked': 'Your date', 'rush': 'Rush plan'}[shown]
    res = {'schedules': {name: r[shown]}, 'arrival': r['today'], 'info': {'Urgent order': nid},
           'machines': sorted(sim2.M.machine_map, key=lambda m: int(m[1:]))}
    st.plotly_chart(C.gantt(res, name), width='stretch')
    st.caption(('✓ ' + t('All plans are proven optimal.') if r.get('proven') else '⚠️ ' + t('Best plans found within the time limit (not all proven optimal).')) + ' '
               + t('Black (white in dark mode) = the new order {o}. Grey = work already started on the order date. Uses the {v} orders known on that day; {l} orders that arrive later are not known yet. Each plan is optimised with CP-SAT and checked by the same verifier as the thesis.',
                 o=nid, v=len(r['visible']), l=r['later']))
