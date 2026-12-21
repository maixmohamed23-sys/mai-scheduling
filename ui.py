"""Shared look and small helpers for the Mai app."""
import base64
import streamlit as st

UNITS = {'days': (1 / 1440, 'days', '{:,.1f}'), 'hours': (1 / 60, 'h', '{:,.0f}'), 'minutes': (1.0, 'min', '{:,.0f}')}
TIME_COLS = ['Total tardiness (min)', 'Urgent order tardiness (min)', 'Makespan (min)', 'Priority-weighted tardiness']
NICE = {'Total tardiness (min)': 'Total lateness', 'Urgent order tardiness (min)': 'Urgent-order lateness',
        'Makespan (min)': 'All orders finished', 'Priority-weighted tardiness': 'Priority-weighted lateness'}

def conv(minutes, unit):
    return minutes * UNITS[unit][0]

def tfmt(minutes, unit):
    f, lab, fmt = UNITS[unit]
    return f'{fmt.format(minutes * f)} {lab}'

def unit_label(unit):
    return UNITS[unit][1]

def css():
    st.markdown("""<style>
 .stApp, [data-testid="stHeader"] {background:#f2f7fa;}
 [data-testid="stSidebar"] {background:linear-gradient(162deg,#132d43,#0a2132 73%);}
 [data-testid="stSidebar"] h3 {color:#f8fcff;}
 [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p,
 [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {color:#b9d4df;}
 [data-testid="stSidebar"] [data-testid="stButton"] button {color:#eef7fc;}
 [data-testid="stSidebar"] [data-testid="stButton"] button[kind="tertiary"]:hover {background:#25475e;color:#fff;}
 [data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"] {background:#19374e;border-color:#527589;}
 [data-testid="stSidebar"] [data-testid="stButton"] button:disabled {color:#b9d4df;}
 .mai-access {padding:clamp(1.4rem,3vw,2.8rem);margin:0 0 1.2rem;border-radius:20px;background:linear-gradient(120deg,#123149,#087f75);color:#eaf8fb;}
 .mai-access h2 {color:#fff;margin:0;padding:0;}
 .mai-access p {margin:.65rem 0 0;}

 .block-container {padding: 4.5rem clamp(1rem, 4vw, 4rem) 4rem; max-width: 1270px;}
 [data-testid="stSidebar"] [data-testid="stButton"] button {justify-content:flex-start; padding-left:.9rem;}
 [data-testid="stButton"] button[kind="primary"], [data-testid="stFormSubmitButton"] button[kind="primary"] {
   background:#0f766e; color:white; border-color:#0f766e;
 }
 [data-testid="stButton"] button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] button[kind="primary"]:hover {
   background:#115e59; border-color:#115e59; color:white;
 }
 [data-testid="stVerticalBlockBorderWrapper"] > div {border-radius:16px;}
 .mai-hero {position:relative; isolation:isolate; overflow:hidden; display:flex; align-items:end;
   min-height:clamp(270px, 38vw, 420px); padding:clamp(1.5rem, 4vw, 3.6rem); border-radius:20px;
   background:#0d2435; color:#fff; margin-bottom:1rem;}
 .mai-hero img,.mai-hero video {position:absolute; inset:0; width:100%; height:100%; object-fit:cover; z-index:-3;}
 .mai-hero video {z-index:-2;}
 .mai-hero::before {content:""; position:absolute; inset:0; z-index:-1;
   background:linear-gradient(90deg,rgba(8,24,39,.98),rgba(8,24,39,.88) 41%,rgba(8,24,39,.24));}
 .mai-hero h1 {color:white; font-size:clamp(2rem, 4.5vw, 3.6rem); letter-spacing:-.045em;
   line-height:1.03; margin:0; padding:0; max-width:640px; text-wrap:balance;}
 .mai-hero p {margin:1.1rem 0 0; color:#e7f5f4; max-width:490px; font-size:clamp(.95rem, 1.5vw, 1.12rem);}
 @media(prefers-reduced-motion:reduce){.mai-hero video{display:none}}
 @media(max-width:560px){.mai-hero::before{background:rgba(8,24,39,.78)} .mai-hero{align-items:center;}}
 [data-testid="stSidebar"] {border-right:1px solid #c6d6df;}
 .mai-flow {overflow-x:auto;}
 @media(max-width:560px) {.mai-cards {grid-template-columns:1fr;} .mai-flow {display:block;}}
 .mai-note {color:#555;font-size:0.92rem;}
 .mai-cards {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:8px 0 14px;}
 @media (max-width: 900px) {.mai-cards {grid-template-columns:repeat(2,minmax(0,1fr));}}
 .mai-card {background:#f3f6fb;border:1px solid #e3e9f3;border-radius:14px;padding:12px 14px;}
 .mai-card-t {font-size:0.82rem;color:#555;margin-bottom:2px;}
 .mai-card-v {font-size:1.55rem;font-weight:700;color:#0f2a4a;margin-bottom:6px;line-height:1.2;}
 .mai-card-s {font-size:0.78rem;color:#555;margin-top:4px;}
 .mai-chip {display:inline-flex;align-items:center;gap:5px;font-size:0.74rem;border:1px solid;border-radius:999px;padding:1px 8px;margin:2px 4px 0 0;background:white;}
 .mai-chip i {display:inline-block;width:8px;height:8px;border-radius:2px;}
 .mai-badge {display:inline-block;padding:2px 10px;border-radius:999px;font-size:0.8rem;font-weight:600;}
 .mai-insight {background:#eef5ff;border-left:4px solid #087f75;border-radius:10px;padding:14px 18px;margin:6px 0 14px;}
 .mai-insight h4 {margin:0 0 6px 0;font-size:1.02rem;color:#0f2a4a;}
 .mai-insight ul {margin:0;padding-left:1.1rem;} .mai-insight li {margin:3px 0;}
 .mai-welcome {background:linear-gradient(135deg,#0f2a4a,#087f75);color:white;border-radius:16px;padding:20px 24px;margin-bottom:14px;}
 .mai-welcome h3 {color:white;margin:0 0 8px 0;} .mai-welcome ol {margin:0;padding-left:1.2rem;} .mai-welcome li {margin:4px 0;}
 .mai-stage {background:#f8fafd;border:1px solid #e3e9f3;border-radius:14px;padding:10px;text-align:center;min-height:100%;}
 .mai-stage-h {font-weight:700;color:#0f2a4a;font-size:0.9rem;} .mai-stage-s {font-size:0.75rem;color:#666;margin-bottom:8px;}
 .mai-mach {border-radius:10px;padding:7px 4px;margin:6px 4px;font-size:0.82rem;font-weight:600;}
 .mai-flow {display:grid;grid-template-columns:1fr 28px 1fr 28px 1fr 28px 1fr 28px 1fr;align-items:stretch;gap:0;}
 .mai-arrow {display:flex;align-items:center;justify-content:center;color:#9aa8bd;font-size:1.4rem;}
 .mai-kfind {background:#f3f6fb;border:1px solid #e3e9f3;border-radius:14px;padding:14px 16px;height:100%;}
 .mai-kfind b.big {display:block;font-size:1.6rem;color:#0f2a4a;margin:2px 0 4px 0;}
 .mai-kfind span {font-size:0.86rem;color:#444;}
</style>""", unsafe_allow_html=True)

SHORT = {'Rolling CP-SAT (makespan tie-break)': 'Rolling CP-SAT', 'ATC (priority-weighted)': 'ATC'}

def chips(names, colors):
    return ''.join(f"<span class='mai-chip' title='{n}' style='border-color:{colors.get(n, '#999')}'><i style='background:{colors.get(n, '#999')}'></i>{SHORT.get(n, n)}</span>" for n in names)

def cards(items):
    """items: list of (title, value, chips_html, sub)"""
    html = ''.join(f"<div class='mai-card'><div class='mai-card-t'>{t}</div><div class='mai-card-v'>{v}</div><div>{c}</div>"
                   + (f"<div class='mai-card-s'>{s}</div>" if s else '') + '</div>' for t, v, c, s in items)
    st.markdown("<div class='mai-cards'>" + html + '</div>', unsafe_allow_html=True)


def welcome(root, *, play_motion=True):
    photo = root / 'static' / 'factory.webp'
    video = root / 'static' / 'factory.mp4'
    media = ''
    if photo.is_file():
        encoded = base64.b64encode(photo.read_bytes()).decode('ascii')
        media = f'<img src="data:image/webp;base64,{encoded}" alt="">'
    if play_motion and video.is_file():
        encoded = base64.b64encode(video.read_bytes()).decode('ascii')
        media += ('<video autoplay muted loop playsinline aria-hidden="true" '
                  f'src="data:video/mp4;base64,{encoded}"></video>')
    st.markdown(
        f'<section class="mai-hero">{media}<div>'
        '<h1>Reschedule production when priorities change.</h1>'
        '<p>See how an urgent order affects your factory, compare scheduling methods, '
        'and export a plan your team can review.</p>'
        '</div></section>', unsafe_allow_html=True,
    )
