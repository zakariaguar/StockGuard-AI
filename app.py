"""Point d'entrée principal Streamlit de StockGuard AI (socle Phase 1)."""

import streamlit as st

from src.utils.i18n import translate


def main() -> None:
    """Affiche l'écran d'accueil architectural de la Phase 1."""
    st.set_page_config(
        page_title=translate("app.title"),
        page_icon="📦",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.sidebar.title(translate("app.title"))
    st.sidebar.caption(translate("app.sidebar_nav"))
    st.sidebar.info(translate("app.demo_badge"))

    st.title(translate("app.title"))
    st.subheader(translate("app.subtitle"))
    st.info(translate("app.phase1_notice"))


if __name__ == "__main__":
    main()
