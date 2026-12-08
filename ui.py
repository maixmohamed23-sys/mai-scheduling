"""Shared look for RushPlan: brand header, settings, light/dark palette, right-to-left layout for Arabic,
mobile-friendly cards."""
import streamlit as st
from i18n import t, is_ar

APP = 'RushPlan'
BLUE = '#1f6fd1'
UNITS = {'days': (1 / 1440, 'days', '{:,.1f}'), 'hours': (1 / 60, 'h', '{:,.0f}'), 'minutes': (1.0, 'min', '{:,.0f}')}
TIME_COLS = ['Total tardiness (min)', 'Urgent order tardiness (min)', 'Makespan (min)', 'Priority-weighted tardiness']
NICE = {'Total tardiness (min)': 'Total lateness', 'Urgent order tardiness (min)': 'Urgent-order lateness',
        'Makespan (min)': 'All orders finished', 'Priority-weighted tardiness': 'Priority-weighted lateness'}
SHORT = {'Rolling CP-SAT (makespan tie-break)': 'Rolling CP-SAT', 'ATC (priority-weighted)': 'ATC'}

def dark():
    try:
        return st.context.theme.type == 'dark'
    except Exception:
        return False

def pal():
    """Colours for custom HTML and charts, matching Streamlit's light or dark theme."""
    if dark():
        return dict(bg='#171614', card='#24262b', line='#3a3d44', ink='#edebe8', soft='#b8bcc6', head='#ffffff', accent='#5da0f2',
                    insight='#1b2a40', grid='#33363c', chip='#1e2025')
    return dict(bg='#ffffff', card='#f3f6fb', line='#e3e9f3', ink='#1f1f1f', soft='#5b6270', head='#0f2a4a', accent=BLUE,
                insight='#eef5ff', grid='#e7e7e7', chip='#ffffff')

def unit():
    return st.session_state.get('rp_unit') or 'days'

def ulab(u=None):
    u = u or unit()
    return t(UNITS[u][1])

def conv(minutes, u=None):
    return minutes * UNITS[u or unit()][0]

def tfmt(minutes, u=None):
    u = u or unit(); f, lab, fmt = UNITS[u]
    return f'{fmt.format(minutes * f)} {t(lab)}'

def short(n):
    return SHORT.get(n, n)

def css():
    p = pal(); rtl = is_ar()
    st.markdown(f"""<style>
 @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700&display=swap');
 :root {{--rp-card:{p['card']};--rp-line:{p['line']};--rp-ink:{p['ink']};--rp-soft:{p['soft']};--rp-head:{p['head']};--rp-accent:{p['accent']};
        --rp-insight:{p['insight']};--rp-chip:{p['chip']};}}
 .block-container {{padding-top: 3.6rem; padding-bottom: 4rem; max-width: 1240px;}}
 {'.stMainBlockContainer, .stMainBlockContainer p, .stMainBlockContainer li, .stMainBlockContainer label {direction: rtl; text-align: right; font-family: Cairo, sans-serif;}'
  ' .stMainBlockContainer h1, .stMainBlockContainer h2, .stMainBlockContainer h3, .stMainBlockContainer h4 {font-family: Cairo, sans-serif; text-align: right;}'
  ' .stPlotlyChart, [data-testid="stDataFrame"], [data-testid="stDataEditor"], .stSlider {direction: ltr; text-align: left;}'
  ' .rp-cards, .rp-flow {direction: rtl;} .rp-insight {border-left: none !important; border-right: 4px solid var(--rp-accent);}' if rtl else ''}
 /* our blue on the main controls (Streamlit's default accent is red) */
 [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{background:{BLUE} !important; border-color:{BLUE} !important; color:white !important;}}
 [data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {{filter:brightness(1.08);}}
 /* sliders and selected tags: shift Streamlit's red accent to our blue (their inline colours cannot be targeted directly) */
 [data-testid="stSlider"], [data-testid="stCheckbox"] label > div:first-child, [data-testid="stButtonGroup"] {{filter: hue-rotate(219deg) saturate(1.15);}}
 [data-testid="stMultiSelectTagsContainer"] > span[role="group"] > span {{filter: hue-rotate(219deg) saturate(1.15);}}
 [data-testid="stMultiSelectTagsContainer"] [role="group"] {{filter: hue-rotate(219deg) saturate(1.15);}}
 [data-baseweb="tab-highlight"] {{background-color:{BLUE} !important;}}
 [role="tab"][aria-selected="true"], [role="tab"][aria-selected="true"] * {{color:{p['accent']} !important;}}
 [data-testid="stBaseButton-secondary"] {{border-radius:12px;}}
 .stButton button, .stDownloadButton button, .stFormSubmitButton button {{border-radius:12px; min-height:2.8rem; font-weight:600;}}
 .rp-brand {{display:flex;align-items:center;gap:12px;margin:0 0 6px 0;}}
 .rp-logo {{width:42px;height:42px;border-radius:12px;background:linear-gradient(135deg,#0f2a4a,{BLUE});display:flex;align-items:center;justify-content:center;
           color:white;font-weight:800;font-size:1.25rem;box-shadow:0 4px 14px rgba(31,111,209,.35);flex:none;}}
 .rp-name {{font-weight:800;font-size:1.3rem;color:var(--rp-head);line-height:1.1;}}
 .rp-tag {{font-size:.82rem;color:var(--rp-soft);}}
 .rp-note {{color:var(--rp-soft);font-size:.93rem;}}
 .rp-cards {{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:8px 0 14px;}}
 .rp-card {{background:var(--rp-card);border:1px solid var(--rp-line);border-radius:16px;padding:13px 15px;}}
 .rp-card-t {{font-size:.82rem;color:var(--rp-soft);margin-bottom:2px;}}
 .rp-card-v {{font-size:1.55rem;font-weight:800;color:var(--rp-head);margin-bottom:6px;line-height:1.2;}}
 .rp-card-s {{font-size:.8rem;color:var(--rp-soft);margin-top:4px;}}
 .rp-chip {{display:inline-flex;align-items:center;gap:5px;font-size:.74rem;border:1px solid;border-radius:999px;padding:1px 8px;margin:2px 4px 0 0;background:var(--rp-chip);color:var(--rp-ink);}}
 .rp-chip i {{display:inline-block;width:8px;height:8px;border-radius:2px;}}
 .rp-badge {{display:inline-block;padding:2px 10px;border-radius:999px;font-size:.8rem;font-weight:600;}}
 .rp-insight {{background:var(--rp-insight);border-left:4px solid var(--rp-accent);border-radius:12px;padding:14px 18px;margin:6px 0 14px;color:var(--rp-ink);}}
 .rp-insight h4 {{margin:0 0 6px 0;font-size:1.02rem;color:var(--rp-head);}}
 .rp-insight ul {{margin:0;padding-inline-start:1.1rem;}} .rp-insight li {{margin:3px 0;}}
 .rp-hero {{background:linear-gradient(135deg,#0f2a4a,{BLUE});color:white;border-radius:18px;padding:20px 24px;margin:4px 0 14px;}}
 .rp-hero h3 {{color:white;margin:0 0 8px 0;}} .rp-hero ol {{margin:0;padding-inline-start:1.2rem;}} .rp-hero li {{margin:4px 0;}} .rp-hero p {{color:white;}}
 .rp-verdict {{border-radius:16px;padding:16px 20px;margin:6px 0 14px;font-size:1.02rem;}}
 .rp-verdict h3 {{margin:0 0 6px 0;}}
 .rp-ok {{background:#e6f4ea;color:#0a4d22;}} .rp-warn {{background:#fff4e0;color:#6b4500;}} .rp-no {{background:#fde8e8;color:#7a1414;}}
 .rp-ok h3 {{color:#0a4d22;}} .rp-warn h3 {{color:#6b4500;}} .rp-no h3 {{color:#7a1414;}}
 .rp-stage {{background:var(--rp-card);border:1px solid var(--rp-line);border-radius:14px;padding:10px;text-align:center;min-height:100%;}}
 .rp-stage-h {{font-weight:700;color:var(--rp-head);font-size:.9rem;}} .rp-stage-s {{font-size:.75rem;color:var(--rp-soft);margin-bottom:8px;}}
 .rp-mach {{border-radius:10px;padding:7px 4px;margin:6px 4px;font-size:.82rem;font-weight:600;}}
 .rp-flow {{display:grid;grid-template-columns:1fr 24px 1fr 24px 1fr 24px 1fr 24px 1fr;align-items:stretch;}}
 .rp-arrow {{display:flex;align-items:center;justify-content:center;color:#9aa8bd;font-size:1.3rem;}}
 .rp-kfind {{background:var(--rp-card);border:1px solid var(--rp-line);border-radius:14px;padding:14px 16px;height:100%;color:var(--rp-ink);}}
 .rp-kfind b.big {{display:block;font-size:1.6rem;color:var(--rp-head);margin:2px 0 4px 0;}}
 .rp-kfind span {{font-size:.86rem;}}
 .st-key-rp_bottomnav {{display:none;}}
 @media (max-width: 760px) {{
   .st-key-rp_brandrow [data-testid="stHorizontalBlock"] {{flex-wrap:nowrap !important;}}
   .st-key-rp_brandrow [data-testid="stColumn"] {{min-width:0 !important;}}
   .st-key-rp_brandrow [data-testid="stColumn"]:last-child {{flex:0 0 64px !important;}}
   .rp-tag {{font-size:.72rem;}}
   [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] {{display:none;}}
   .st-key-rp_bottomnav {{display:block; position:fixed; left:0; right:0; bottom:0; z-index:1000; padding:4px 4px calc(4px + env(safe-area-inset-bottom));
                          background:{p['bg']}; border-top:1px solid {p['line']}; box-shadow:0 -4px 16px rgba(0,0,0,.08);}}
   .st-key-rp_bottomnav [data-testid="stHorizontalBlock"] {{flex-wrap:nowrap !important; gap:0 !important;}}
   .st-key-rp_bottomnav [data-testid="stColumn"] {{min-width:0 !important; flex:1 1 0 !important; width:auto !important;}}
   .st-key-rp_bottomnav [data-testid="stPageLink"] a {{flex-direction:column; gap:0; padding:4px 0; justify-content:center; align-items:center;}}
   .st-key-rp_bottomnav [data-testid="stPageLink"] p {{font-size:.62rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:52px; text-align:center;}}
   .block-container {{padding-bottom:6rem;}}
   .block-container {{padding-left:.8rem;padding-right:.8rem;padding-top:3.4rem;}}
   .rp-card-v {{font-size:1.3rem;}}
   .rp-flow {{grid-template-columns:1fr;}} .rp-arrow {{transform:rotate({'-' if rtl else ''}90deg);height:22px;}}
   h1 {{font-size:1.6rem !important;}}
 }}
</style>""", unsafe_allow_html=True)

def brand():
    """Logo, name and tagline at the top of every page, with the settings button."""
    c1, c2 = st.container(key='rp_brandrow').columns([5, 1], vertical_alignment='center')
    c1.markdown(f"<div class='rp-brand'><div class='rp-logo'>R⚡</div><div><div class='rp-name'>{APP}</div>"
                f"<div class='rp-tag'>{t('Smart rescheduling when urgent orders arrive')}</div></div></div>", unsafe_allow_html=True)
    with c2.popover('⚙️', width='stretch', help=t('Settings')):
        st.segmented_control(t('Language'), ['English', 'العربية'], key='w_lang', on_change=_set_lang,
                             default='العربية' if is_ar() else 'English')
        st.segmented_control(t('Show times in'), list(UNITS), key='w_unit', format_func=t, on_change=_set_unit, default=unit())
        st.caption(t('🌙 Dark mode follows your device. To change it: ⋮ menu (top right) → Settings → Theme.'))

def _set_unit():
    if st.session_state.get('w_unit'): st.session_state.rp_unit = st.session_state.w_unit

def _set_lang():
    if not st.session_state.get('w_lang'): return
    st.session_state.lang = 'ar' if st.session_state.w_lang == 'العربية' else 'en'
    if st.session_state.lang == 'ar': st.query_params['lang'] = 'ar'
    else: st.query_params.pop('lang', None)

def chips(names, colors):
    return ''.join(f"<span class='rp-chip' title='{n}' style='border-color:{colors.get(n, '#999')}'><i style='background:{colors.get(n, '#999')}'></i>{short(n)}</span>" for n in names)

def cards(items):
    """items: list of (title, value, chips_html, sub)"""
    html = ''.join(f"<div class='rp-card'><div class='rp-card-t'>{a}</div><div class='rp-card-v'>{v}</div><div>{c}</div>"
                   + (f"<div class='rp-card-s'>{s}</div>" if s else '') + '</div>' for a, v, c, s in items)
    st.markdown("<div class='rp-cards'>" + html + '</div>', unsafe_allow_html=True)

def insight(title, head, points):
    import re
    b = lambda x: re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', x)
    st.markdown(f"<div class='rp-insight'><h4>{title}</h4>" + (f"<p style='margin:0 0 6px 0'>{b(head)}</p>" if head else '') + '<ul>'
                + ''.join(f'<li>{b(p)}</li>' for p in points) + '</ul></div>', unsafe_allow_html=True)

def verdict(kind, title, body):
    st.markdown(f"<div class='rp-verdict rp-{kind}'><h3>{title}</h3><div>{body}</div></div>", unsafe_allow_html=True)

def dataset_badge(sim, name):
    color = '#e6f4ea;color:#0a6b2d' if sim.is_original else '#fff4e0;color:#8a5a00'
    return f"<span class='rp-badge' style='background:{color}'>{t('Data')}: {name}</span>"

def unit_label(u):
    """Untranslated unit label (charts translate it themselves)."""
    return UNITS[u][1]


def bottom_nav(pages):
    """App-style tab bar fixed at the bottom of the screen; shown on phones only (see css)."""
    short = {'scenario': 'Urgent', 'accept': 'Accept', 'what-if': 'What-if', 'explorer': 'Explore', 'research': 'Research', 'data': 'Data', 'about': 'About'}
    with st.container(key='rp_bottomnav'):
        cols = st.columns(len(pages))
        for c, (k, p) in zip(cols, pages.items()):
            c.page_link(p, label=t(short[k]), icon=p.icon)
