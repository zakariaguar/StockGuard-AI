from pathlib import Path
import base64

import streamlit as st

from .components import ASSETS, link
from .language import GROUPS, ICONS, PAGES, t
from .state import invalidate


def change_language():
    st.session_state.language = st.session_state.lang_choice or "fr"


def start():
    icon = base64.b64encode((ASSETS/"icons/favicon.svg").read_bytes()).decode()
    st.set_page_config(page_title="StockGuard AI", page_icon="data:image/svg+xml;base64,"+icon,
                       layout="wide", initial_sidebar_state="expanded")
    routes = []
    for n, key in enumerate(PAGES):
        path = next((Path(__file__).resolve().parents[2]/"pages").glob(f"{n:02}_*.py"))
        routes.append(st.Page(path, title=t(key), icon=f":material/{ICONS[n]}:",
                              url_path=f"p{n}", default=n == 0))
    st.session_state.routes = routes
    selected = st.navigation(routes, position="hidden")
    n = next(i for i, route in enumerate(routes) if route.url_path == selected.url_path)
    if n in (0, 7):
        from .workspace import sidebar
        st.session_state.workspace_page = n
        sidebar(routes, change_language)
        selected.run()
        return
    st.html(ASSETS/"styles/app.css")
    with st.sidebar:
        logo = (ASSETS/"branding/logo-dark.svg").read_text(encoding="utf8")
        encoded = base64.b64encode(logo.encode()).decode()
        st.html(f'<div class="sg-brand"><img alt="StockGuard AI" width="210" src="data:image/svg+xml;base64,{encoded}"></div>')
        st.segmented_control(
            "Langue / Language", ["fr", "en"], default=st.session_state.get("language", "fr"),
            format_func=lambda k: "Français" if k == "fr" else "English", selection_mode="single",
            label_visibility="collapsed", width="stretch", key="lang_choice", on_change=change_language)
    with st.sidebar:
        for n in range(len(routes)):
            if n in GROUPS:
                st.html(f'<div class="sg sg-group">{t(GROUPS[n]).upper()}</div>')
            link(n)
        st.divider()
        st.caption(t("Prévoir. Optimiser. Protéger."))
        st.button(t("Actualiser les données"), icon=":material/refresh:", on_click=invalidate)
    selected.run()
