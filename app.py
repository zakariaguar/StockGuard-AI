"""Point d'entrée principal Streamlit de StockGuard AI (Phase 3 : socle + F1)."""

import streamlit as st

from src.utils.i18n import translate


def main() -> None:
    """Affiche l'écran d'accueil de StockGuard AI et l'état d'avancement des modules."""
    st.set_page_config(
        page_title=translate("app.title"),
        page_icon="📦",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.sidebar.title(translate("app.title"))
    st.sidebar.caption(translate("app.sidebar_nav"))
    st.sidebar.info("Mode démonstration — Magasin DEMO-STORE-01 (Phase 4 : F1 & F2 actives)")

    st.title(translate("app.title"))
    st.subheader(translate("app.subtitle"))
    st.success(
        "La base MySQL `stockguard_ai` et les fonctionnalités **F1 — Importation des données** et "
        "**F2 — Prévision de la demande (ML & baselines)** sont actives. Utilisez le menu latéral pour naviguer."
    )
    st.info(
        "Transparence des données : les ventes historiques du jeu de démonstration proviennent du dataset public "
        "**UCI Online Retail II** (CC BY 4.0). Les paramètres absents du dataset (stocks initiaux, coûts d'achat, "
        "délais fournisseurs, commandes en cours) sont générés de façon reproductible pour la démonstration."
    )


if __name__ == "__main__":
    main()
