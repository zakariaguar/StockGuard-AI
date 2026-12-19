"""Point d'entrée principal Streamlit de StockGuard AI (Phase 7)."""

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
    st.sidebar.info("Mode démonstration — Magasin DEMO-STORE-01 (Phase 7 · F1 à F7)")

    st.title(translate("app.title"))
    st.subheader(translate("app.subtitle"))
    st.success(
        "Importez les données (F1), puis lancez une prévision pour tous les produits (F2). "
        "Consultez ensuite les **ruptures estimées (F3)**, le **surstock (F4)** et "
        "les **propositions de réapprovisionnement (F5)**, puis optimisez votre **budget (F6)** et testez vos **scénarios (F7)**."
    )
    st.info(
        "Transparence des données : les ventes historiques du jeu de démonstration proviennent du dataset public "
        "**UCI Online Retail II** (CC BY 4.0). Les paramètres absents du dataset (stocks initiaux, coûts d'achat, "
        "délais fournisseurs, commandes en cours) sont générés de façon reproductible pour la démonstration."
    )


if __name__ == "__main__":
    main()
