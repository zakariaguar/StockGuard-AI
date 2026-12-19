import base64
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from .language import ICONS, PAGES, en, label, level, t
from .state import active, factory, pref

ASSETS = Path(__file__).resolve().parents[2]/"assets"
COLORS = [("#0f766e", "#dff7f1"), ("#245fc2", "#e8f0ff"), ("#be3545", "#ffe9ee"),
          ("#a95a08", "#fff1d9"), ("#6745bc", "#efeaff")]
PATHS = {
    "box": "M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5M12 12v10M7 5l9 5",
    "cash": "M3 6h18v14H3z M3 6l14-4v4 M21 11h-6v4h6",
    "risk": "M12 3L2 21h20zM12 9v5m0 3v.2",
    "bars": "M3 20h18M6 16v-4m6 4V5m6 11V9",
    "cart": "M2 3h3l3 13h10l3-9H6m3 13v.2m8-.2v.2",
    "trend": "M3 18l7-8 4 4 7-10m-6 0h6v6",
    "check": "M3 13l6 6L21 5",
}


def fmt(x, digits=0):
    if x is None or pd.isna(x):
        return "—"
    if isinstance(x, str):
        return x
    v = f"{x:,.{digits}f}"
    return v if en() else v.replace(",", " ").replace(".", ",")


def cards(*items):
    blocks = []
    for title, value, icon, color in items:
        fg, bg = COLORS[color]
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
               f'stroke="{fg}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round">'
               f'<path d="{PATHS[icon]}"/></svg>')
        encoded = base64.b64encode(svg.encode()).decode()
        blocks.append(f'<div class="sg-stat"><div class="sg-icon" style="background:{bg}">'
                      f'<img alt="" width="24" height="24" src="data:image/svg+xml;base64,{encoded}"/>'
                      f'</div><div><span>{escape(t(title))}</span><b>{escape(str(value))}</b></div></div>')
    st.html('<div class="sg sg-grid">'+"".join(blocks)+'</div>')


def badge(text, color):
    fg, bg = COLORS[color]
    return f'<span class="sg-badge" style="color:{fg};background:{bg}">{escape(text)}</span>'


def section(title):
    st.html(f'<h2 class="sg sg-section">{escape(t(title))}</h2>')


def note(text):
    st.html(f'<div class="sg sg-info">{escape(text)}</div>')


def header(shop, n):
    title = t(PAGES[n])
    tag = t("Démo UCI") if shop.is_demo else t("Magasin")
    with st.container(key="sgHead"):
        st.html(f'<div class="sg sg-top"><h1 class="sg-title">{escape(title)}</h1>'
                f'<div class="sg-meta">{escape("StockGuard Demo Store" if en() and shop.is_demo and shop.name=="Magasin de démonstration StockGuard" else shop.name)}<span class="sg-tag">{tag}</span></div></div>')
        if shop.is_demo:
            st.caption(t("Ventes UCI · paramètres simulés · WAPE global de démonstration à 30 j : 85,01 %"))


def link(n):
    if "routes" in st.session_state:
        st.page_link(st.session_state.routes[n], label=t(PAGES[n]), icon=f":material/{ICONS[n]}:")


def horizon(key=None):
    return st.selectbox(t("Horizon (jours)"), [7, 14, 30],
                        index=[7, 14, 30].index(pref("horizon", 30)), key=key)


def table(frame, **kwargs):
    frame = pd.DataFrame(frame).copy()
    for key in ("risk", "surplus_risk", "reliability", "status"):
        if key in frame:
            frame[key] = frame[key].map(level)
    st.dataframe(frame.rename(columns={k: label(k) for k in frame if k.islower()}),
                 hide_index=True, width="stretch", **kwargs)


def csv(frame, name):
    safe = frame.map(lambda x: "'"+x if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")) else x)
    st.download_button(t("Exporter CSV")+" · "+name, safe.to_csv(index=False, sep=";").encode("utf-8-sig"),
                       name+".csv", "text/csv", icon=":material/download:")


def page(n, render):
    try:
        sf = factory()
        with sf() as s:
            shop = active(s)
            if n in (0, 7):
                from .workspace import title
                title(shop, n)
            else:
                header(shop, n)
            render(s, shop, sf)
    except SQLAlchemyError:
        st.error(t("Accès au magasin impossible. Vérifiez la connexion."))
    except ValueError as exc:
        if str(exc) == "store":
            st.error(t("Magasin introuvable. Vérifiez le code local."))
        else:
            st.warning(str(exc) if not en() else t("Vérifier les données"))
            if n >= 3:
                link(2)
