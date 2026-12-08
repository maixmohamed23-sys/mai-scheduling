"""RushPlan: smart rescheduling when urgent orders arrive (Streamlit app).
Run:  streamlit run app.py"""
import streamlit as st
import engine as E
import ui
from i18n import t

ICON = E.find_file('icon.png', 'assets')
st.set_page_config(page_title='RushPlan', page_icon=str(ICON) if ICON.is_file() else '⚡', layout='wide', initial_sidebar_state='collapsed')
st.session_state.setdefault('lang', 'ar' if st.query_params.get('lang') == 'ar' else 'en')
st.session_state.setdefault('rp_unit', 'days')
if not E.ORIGINAL_ZIP.is_file():
    st.error('The original dataset file "Data for Flexible Packaging Scheduling.zip" is missing from the app files. '
             'Upload it to the GitHub repository (top level or a folder named data), then reload this page.')
    st.stop()

# ---------------- dataset (shared by all pages) ----------------
@st.cache_resource(show_spinner=False, max_entries=12)
def get_sim(key, zip_bytes):
    return E.load_simulator(zip_bytes)

if 'zip' not in st.session_state:
    st.session_state.zip = E.ORIGINAL_ZIP.read_bytes()
    st.session_state.zip_name = 'Original dataset (Tarigan, 2025)'
with st.spinner(t('Loading the factory data…')):
    sim = get_sim(E.dataset_hash(st.session_state.zip), st.session_state.zip)
st.session_state.sim = sim
st.session_state.get_sim = get_sim

ui.css()

import page_run, page_accept, page_whatif, page_explore, page_thesis, page_data, page_about

def page(fn):
    def run():
        ui.brand()
        fn(st.session_state.sim)
        ui.bottom_nav(st.session_state.pages)
    run.__name__ = fn.__module__.replace('page_', '')
    return run

PAGES = [
    st.Page(page(page_run.render), title=t('Urgent order'), icon='⚡', url_path='scenario', default=True),
    st.Page(page(page_accept.render), title=t('Accept order?'), icon='✅', url_path='accept'),
    st.Page(page(page_whatif.render), title=t('What-if'), icon='🔧', url_path='what-if'),
    st.Page(page(page_explore.render), title=t('Explorer'), icon='🗺️', url_path='explorer'),
    st.Page(page(page_thesis.render), title=t('Research'), icon='🎓', url_path='research'),
    st.Page(page(page_data.render), title=t('Data'), icon='📂', url_path='data'),
    st.Page(page(page_about.render), title=t('About'), icon='ℹ️', url_path='about'),
]
st.session_state.pages = dict(zip(['scenario', 'accept', 'what-if', 'explorer', 'research', 'data', 'about'], PAGES))
st.navigation(PAGES, position='top').run()
