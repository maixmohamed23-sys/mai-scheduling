"""English / Arabic text. Every visible string goes through t(); the English text is the key.
Missing Arabic falls back to English, so nothing ever breaks."""
import streamlit as st
from i18n_ar import AR

def lang():
    return st.session_state.get('lang', 'en')

def is_ar():
    return lang() == 'ar'

def t(text, /, **kw):
    out = AR.get(text, text) if is_ar() else text
    if is_ar() and text not in AR:
        MISSING.add(text)
    return out.format(**kw) if kw else out

MISSING = set()     # filled during tests: English strings that still need an Arabic translation
