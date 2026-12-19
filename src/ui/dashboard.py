"""Store overview. Stock and demand indicators have distinct completeness rules."""
from collections import Counter, defaultdict
from datetime import timedelta
from html import escape

from sqlalchemy import func, select
import streamlit as st

from src.database import Forecast, ImportRecord, Inventory, Product, Sale
from src.inventory.service import analyze
from src.optimization.service import history, load_plan
from src.preprocessing import IMPORT_SCHEMAS, generate_empty_template_csv_bytes
from .charts import ranking, ring, timeline
from .components import badge, cards, fmt, horizon, link, note, section
from .language import RISK, TYPES, level, t
from .state import memo, policy


def overview(s, shop, h, rules):
    sid = shop.id
    catalog = s.execute(select(Product.sku, Product.purchase_cost, Inventory.quantity_on_hand)
                        .outerjoin(Inventory, (Inventory.product_id == Product.id) & (Inventory.store_id == sid))
                        .where(Product.store_id == sid, Product.is_active.is_(True))).all()
    value = sum(c*q for _, c, q in catalog) if catalog and all(q is not None and c is not None
                                                              for _, c, q in catalog) else None
    origin = s.scalar(select(func.max(Sale.sale_date)).where(Sale.store_id == sid))
    updates = [s.scalar(select(func.max(col)).where(cls.store_id == sid)) for cls, col in (
        (ImportRecord, ImportRecord.created_at), (Forecast, Forecast.forecast_created_at),
        (Inventory, Inventory.updated_at))]
    rows, paths = analyze(s, sid, h, rules) if origin else ([], {})
    valid = [r for r in rows if r["run"]]
    hist, future = {}, defaultdict(float)
    if origin:
        series = s.execute(select(Sale.sale_date, func.sum(Sale.quantity_sold)).join(Product, Product.id == Sale.product_id)
            .where(Sale.store_id == sid, Product.store_id == sid, Product.is_active.is_(True),
                   Sale.sale_date > origin-timedelta(days=60)).group_by(Sale.sale_date)).all()
        hist = {dt: float(q) for dt, q in sorted(series)}
    for path in paths.values():
        for d in path:
            future[d.date] += float(d.demand)
    plan = None
    runs = {r["sku"]: r["run"] for r in valid}
    for rid, _, _ in history(s, sid):
        data = load_plan(s, sid, rid)
        if (data["origin"] == str(origin) and data["horizon"] == h and
                {r["sku"]: r["forecast"] for r in data["rows"]} == runs):
            plan = dict(data, rid=rid)
            break
    return dict(count=len(catalog), value=value, origin=origin, updated=max(filter(None, updates), default=None),
                rows=rows, valid=valid, hist=hist, future=dict(future), plan=plan)


def onboarding():
    section("Premiers pas")
    note(t("Ajoutez vos produits puis ventes et stocks. Les fournisseurs précèdent les produits qui les référencent."))
    for col, key in zip(st.columns(5), TYPES):
        col.download_button(t(TYPES[key]), generate_empty_template_csv_bytes(key),
                            IMPORT_SCHEMAS[key].template_filename, "text/csv")
    st.write(t("Importation → Prévision → Risques → Achats → Simulation → Explication et comparaison"))
    link(1)


def render(s, shop, sf):
    left, right = st.columns([4, 1], vertical_alignment="bottom")
    with right:
        h = horizon()
    rules = policy()
    data = memo("snapshot", (shop.id, h, rules), lambda: overview(s, shop, h, rules))
    if not data["count"]:
        onboarding()
        return
    rows, valid, plan = data["rows"], data["valid"], data["plan"]
    with left:
        stamp = data["updated"]
        st.caption(t("Situation au ")+str(data["origin"] or "—")+"   ·   "+
                   t("Dernière mise à jour ")+(str(stamp) if stamp else "—")+"   ·   "+
                   f"{len(valid)}/{data['count']} "+t("prévisions complètes"))
    risks = [r for r in valid if r["risk"] != "Normal"]
    surplus = [r for r in valid if r["excess"]]
    needs = [r for r in valid if r["order_qty"] is not None]
    demand = sum(data["future"].values()) if valid else None
    service = 100*(1-float(sum(r["lost"] for r in valid))/demand) if demand else None
    money = "UM" if shop.is_demo else shop.currency
    cards(("Produits actifs", fmt(data["count"]), "box", 1),
          ("Valeur du stock", fmt(data["value"])+(" "+money if data["value"] is not None else ""), "cash", 0),
          ("À risque de rupture", fmt(len(risks) if valid else None), "risk", 2),
          ("En surstock", fmt(len(surplus) if valid else None), "bars", 3))
    if not valid:
        note(t("Prévisions incomplètes ou stocks absents. Vérifiez les imports et générez les prévisions."))
        link(2)
    left, right = st.columns([1.95, 1])
    with left.container(border=True,key="sgSales"):
        section("Ventes et demande prévue")
        st.caption(t("Volumes journaliers · historique sur 60 jours"))
        if data["hist"]:
            timeline(data["hist"], data["future"])
        else:
            link(1)
    with right.container(border=True,key="sgRisk"):
        section("Risques de rupture")
        counts = Counter(r["risk"] for r in rows)
        if rows:
            ring({level(k): counts[k] for k in list(RISK)[:5]}, len(rows))
            for k, color in zip(list(RISK)[:5], [2, 3, 1, 0, 4]):
                if counts[k] or k != "Indisponible":
                    st.html(f'<div class="sg-top">{badge(level(k),color)}<b>{counts[k]}</b></div>')
        else:
            st.caption(t("Aucune évaluation"))
    cards(("À réapprovisionner", fmt(sum(bool(r["order_qty"]) for r in needs) if needs else None), "cart", 4),
          ("Demande prévue", fmt(demand), "trend", 1),
          ("Budget du plan utilisé", fmt(plan["spent"], 2) if plan else "—", "cash", 0),
          ("Service sans achat", fmt(service, 2)+" %" if service is not None else "—", "check", 0))
    st.caption(t("— Indisponible · projections limitées aux produits évaluables · ventes observées utilisées comme estimation de la demande."))
    left, right = st.columns(2)
    with left.container(border=True,key="sgTop"):
        section("Actions prioritaires")
        for r in sorted(risks, key=lambda x: (list(RISK).index(x["risk"]), -x["lost"]))[:5]:
            st.html(f'<div class="sg-item"><div>{escape(r["sku"])} · {escape(r["name"][:35])}<br>'
                    f'<small>{t("Non satisfaite")} · {fmt(r["lost"],1)} u.</small></div>'
                    f'{badge(level(r["risk"]), {"Critique":2,"Élevé":3,"Faible":1}[r["risk"]])}</div>')
        if not risks:
            st.caption(t("Aucun risque identifié sur les produits évalués."))
        link(5)
    with right.container(border=True,key="sgValue"):
        section("Capital excédentaire par produit")
        if surplus:
            ranking([(r["sku"], r["capital"]) for r in surplus], 2)
        else:
            st.caption(t("Aucun excédent calculé."))
        link(4)
    if plan:
        section("Dernier plan compatible · archive")
        st.caption(plan["rid"]+" · "+str(plan["selected"])+" "+t("produits financés"))
        ranking([(r["sku"], r["cost"]) for r in plan["rows"] if r["qty"]])
    else:
        st.caption(t("Aucun plan archivé pour cet horizon, cette date et ces prévisions."))
    link(6)
