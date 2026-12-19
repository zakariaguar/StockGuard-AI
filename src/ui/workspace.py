"""Presentation shared only by the two pilot views."""
from base64 import b64encode
from html import escape

import streamlit as st

from .components import ASSETS
from .language import ICONS, PAGES, en, t
from .state import invalidate

GROUPS = (
    ("Vue d’ensemble", "Overview", (0,)),
    ("Opérations", "Operations", (1, 3, 4, 5)),
    ("Planification", "Planning", (2, 6, 7)),
    ("Analyse", "Analysis", (8, 9)),
    ("Administration", "Administration", (10, 11)),
)
LABELS = (
    ("Tableau de bord", "Dashboard"), ("Données et catalogue", "Data & catalogue"),
    ("Prévisions", "Forecasts"), ("Suivi des ruptures", "Stockout monitor"),
    ("Suivi du surstock", "Excess stock"), ("Réapprovisionnement", "Replenishment"),
    ("Optimisation des achats", "Purchase planning"), ("Simulateur", "Simulator"),
    ("Explicabilité", "Decision insights"), ("Stratégies", "Strategy comparison"),
    ("Alertes", "Alerts"), ("Paramètres", "Settings"),
)


def tr(fr, english):
    return english if en() else fr


def sidebar(routes, change_language):
    st.html(ASSETS/"styles/workspace.css")
    logo = b64encode((ASSETS/"branding/stockmark.svg").read_bytes()).decode()
    with st.sidebar:
        st.html(f'<div class="brand"><img width="32" alt="" src="data:image/svg+xml;base64,{logo}">StockGuard <em>AI</em></div>')
        for fr, english, pages in GROUPS:
            st.html(f'<div class="group">{tr(fr, english)}</div>')
            for i in pages:
                st.page_link(routes[i], label=tr(*LABELS[i]), icon=f":material/{ICONS[i]}:")
        st.button(tr("Actualiser", "Refresh"), icon=":material/refresh:", on_click=invalidate)
    with st.container(horizontal=True, vertical_alignment="center", key="toolbar"):
        n = st.session_state.workspace_page
        area = next(tr(fr, eng) for fr, eng, pages in GROUPS if n in pages)
        st.html(f'<div class="crumb">{area}　/　<strong>{tr(*LABELS[n])}</strong></div>', width="stretch")
        st.page_link(routes[10], label=tr(*LABELS[10]), icon=":material/notifications:", width="content")
        st.segmented_control("Langue / Language", ["fr", "en"], default=st.session_state.get("language", "fr"),
                             format_func=str.upper, label_visibility="collapsed",
                             key="lang_choice", on_change=change_language)
        with st.popover(tr("Magasin", "Store"), icon=":material/storefront:"):
            st.page_link(routes[11], label=t(PAGES[11]), icon=":material/settings:")


def title(shop, n):
    name = "StockGuard Demo Store" if en() and shop.is_demo and shop.name == "Magasin de démonstration StockGuard" else shop.name
    demo = tr("Démo UCI · paramètres simulés · WAPE 30 j 85,01 %", "UCI demo · simulated settings · 30-day WAPE 85.01%") if shop.is_demo else ""
    st.html(f'<div class="heading"><h1 class="sg-title">{tr(*LABELS[n])}</h1><span>{escape(name)}</span>'
            f'<small>{demo}</small></div>')


def line(left, right=""):
    st.html(f'<div class="pair"><span>{escape(str(left))}</span><b>{escape(str(right))}</b></div>')


def plot(fig, height=208):
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=4,r=8,t=8,b=4),
                      font=dict(family="Segoe UI, Arial", size=11, color="#516573"),
                      hoverlabel=dict(bgcolor="#162f38",font_color="white"),
                      showlegend=False, separators=".," if en() else ", ")
    fig.update_yaxes(gridcolor="#e7edeb", zeroline=False, automargin=True)
    fig.update_xaxes(showgrid=False, automargin=True)
    st.plotly_chart(fig, config={"displayModeBar":False, "scrollZoom":False})
