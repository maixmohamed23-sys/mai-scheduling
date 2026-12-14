"""Shared look and small helpers for the Mai app."""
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
 .block-container {padding-top: 1.4rem; max-width: 1320px;}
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


def welcome(root):
    media = root / 'static' / 'factory.mp4'
    video = (
        '<video class="mai-hero-video" autoplay muted loop playsinline aria-hidden="true" '
        'src="app/static/factory.mp4"></video>'
        if media.is_file() else ''
    )
    st.markdown(
        '<style>.mai-hero{position:relative;overflow:hidden;padding:3rem 1.5rem}'
        '.mai-hero-video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.22}'
        '.mai-hero-copy{position:relative;z-index:1}'
        '@media(prefers-reduced-motion:reduce){.mai-hero-video{display:none}}</style>'
        f'<div class="mai-welcome mai-hero">{video}<div class="mai-hero-copy">'
        '<h3>Reschedule production when an urgent order arrives.</h3>'
        '<p>Compare schedules, review delivery trade-offs, and export a plan for your team.</p>'
        '</div></div>', unsafe_allow_html=True,
    )
