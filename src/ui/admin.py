from sqlalchemy import func, select, update
import streamlit as st

from src.database import Alert, Product
from .components import cards, link, note, section, table
from .language import PAGES, en, level, t
from .state import invalidate, pref


def alerts(s, shop, sf):
    mapping = {"stockout": 3, "overstock": 4, "replenishment": 5, "data_gap": 1}
    rows = s.execute(select(Alert, Product.sku, Product.name).join(Product, Product.id == Alert.product_id)
                     .where(Alert.store_id == shop.id, Product.store_id == shop.id)
                     .order_by(Alert.created_at.desc(), Alert.id.desc())).all()
    cards(("Ouvertes", sum(not a.is_resolved for a, *_ in rows), "risk", 2),
          ("Traitées", sum(a.is_resolved for a, *_ in rows), "check", 0),
          ("Produits concernés", len({a.product_id for a, *_ in rows}), "box", 1))
    if not rows:
        note(t("Enregistrez les alertes depuis les analyses de stocks."))
        link(3)
        return
    a, b, c, d = st.columns(4)
    status = a.selectbox(t("Statut"), [t("Ouvertes"), t("Traitées"), t("Tous")])
    type_labels = {k:t(PAGES[v]) for k,v in mapping.items()}
    types = b.multiselect("Type", list(mapping), format_func=type_labels.__getitem__, placeholder=t("Tous"))
    levels = c.multiselect(t("Criticité"), sorted({x.severity for x, *_ in rows}), format_func={x.severity:level(x.severity) for x,*_ in rows}.__getitem__, placeholder=t("Tous"))
    q = d.text_input(t("Rechercher")).casefold()
    shown = [dict(id=x.id, date=x.created_at, sku=sku, name=name, risk=level(x.severity),
                  type=t(PAGES[mapping.get(x.alert_type, 1)]), status=t("Traitée") if x.is_resolved else t("Ouverte"),
                  empty=x.estimated_stockout_date, lost=x.shortage_qty, excess=x.excess_qty)
             for x, sku, name in rows if (not types or x.alert_type in types)
             and (not levels or x.severity in levels) and q in (sku+" "+name).casefold()
             and (status == t("Tous") or x.is_resolved == (status == t("Traitées")))]
    if not shown:
        st.info(t("Aucune alerte avec ces filtres."))
        return
    table(shown)
    selected = st.selectbox(t("Alerte"), [r["id"] for r in shown],
                            format_func=lambda i: next(f"#{i} · {r['sku']} · {r['type']}" for r in shown if r["id"] == i))
    alert = next(x for x, *_ in rows if x.id == selected)
    if not alert.is_resolved and st.button(t("Marquer comme traitée"), type="primary"):
        s.execute(update(Alert).where(Alert.store_id == shop.id, Alert.id == selected,
                  Alert.is_resolved.is_(False)).values(is_resolved=True, resolved_at=func.now()))
        s.commit()
        st.rerun()
    link(mapping.get(alert.alert_type, 1))


def settings(s, shop, sf):
    section("Données permanentes · lecture seule")
    st.write("StockGuard Demo Store" if shop.is_demo and en() and shop.name=="Magasin de démonstration StockGuard" else shop.name, " · ", shop.currency, " · ", shop.timezone)
    st.caption(t("Couverture par défaut (jours)")+f" · {shop.default_overstock_days}")
    st.write(t("Samedi présumé fermé, sauf vente observée.")
             if shop.is_demo else t("Aucune fermeture hebdomadaire présumée."))
    note(t("Préférences de session uniquement. Les seuils concernent le tableau de bord et les analyses de stock."))
    with st.form("preferences"):
        a, b, c = st.columns(3)
        h = a.selectbox(t("Horizon (jours)"), [7,14,30], index=[7,14,30].index(pref("horizon",30)))
        critical = b.number_input(t("Critique sous (j)"), 0, 30, pref("critical",2))
        warning = c.number_input(t("Élevé sous (j)"), 0, 90, pref("warning",7))
        cover = a.number_input(t("Couverture (0 = catalogue)"), 0, 3650, pref("cover",0))
        wape = b.number_input(t("Alerte WAPE (%)"), 1, 1000, pref("wape",50))
        section("Stratégie D · optimisation & simulation")
        weights = tuple(col.number_input(t(k), 0, 100, v) for col, k, v in zip(st.columns(3),
            ["Marge (%)", "Service (%)", "Priorités (%)"], pref("weights",(40,35,25))))
        if st.form_submit_button(t("Appliquer à cette session"), type="primary"):
            if critical > warning or sum(weights) != 100:
                st.error(t("Critique ≤ élevé et somme des poids = 100 %."))
            else:
                for k, v in dict(horizon=h, critical=critical, warning=warning, cover=cover,
                                 wape=wape, weights=weights).items():
                    st.session_state["pref_"+k] = v
                invalidate()
                st.success(t("Préférences appliquées."))
    st.caption(t("Usage local uniquement. Aucun contrôle d’accès utilisateur actif."))
