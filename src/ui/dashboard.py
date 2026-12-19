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
import plotly.graph_objects as go
from .workspace import line, plot, tr
from .components import fmt, link, note, section
from .language import RISK, TYPES, level, t
from .state import memo, policy, pref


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


COLORS = ["#bd4040", "#d07928", "#7390ac", "#10846a", "#b7bfc5"]


def activity(data):
    section("Ventes et demande prévue")
    fig = go.Figure()
    keys = []
    for field, name, color in (("hist", tr("Ventes", "Sales"), "#345775"),
                               ("future", tr("Prévision", "Forecast"), "#07846b")):
        series = sorted(data[field].items())
        if not series:
            continue
        keys.append(f'<span><i class="dot" style="background:{color}"></i>{name}</span>')
        fig.add_scatter(x=[d for d,v in series], y=[v for d,v in series], name=name,
                        mode="lines" if len(series)>1 else "markers", fill="tozeroy",
                        fillcolor="rgba(40,110,115,.07)", line=dict(color=color,width=2),
                        hovertemplate="%{x|%d/%m/%Y} · %{y:,.1f} u.<extra>"+name+"</extra>")
    st.html('<div class="key">'+"　".join(keys)+"　·　"+tr("Unités par jour", "Units per day")+"</div>")
    if data["future"]:
        fig.add_vrect(x0=min(data["future"]), x1=max(data["future"]), fillcolor="#ebf7f2",
                      line_width=0, layer="below")
    fig.update_xaxes(tickformat="%d/%m",nticks=9)
    fig.update_yaxes(rangemode="tozero",nticks=5)
    plot(fig,184)


def distribution(rows):
    section("Risques de rupture")
    if not rows:
        st.caption(t("Aucune évaluation"))
        return
    counts = Counter(r["risk"] for r in rows)
    parts, labels = [], []
    for k, color in zip(RISK, COLORS):
        n = counts[k]
        if not n and k == "Indisponible":
            continue
        if n:
            parts.append(f'<i style="flex:{n};background:{color}"></i>')
        labels.append(f'<div class="pair"><span><i class="dot" style="background:{color}"></i>{level(k)}</span>'
                      f'<span>{fmt(100*n/len(rows),1)} %　　 <b>{n}</b></span></div>')
    st.html('<div class="track">'+"".join(parts)+'</div><div class="breakdown">'+"".join(labels)+'</div>')
    link(3)


def priorities(risks):
    a,b = st.columns([3,2],vertical_alignment="center")
    with a:
        section("Actions prioritaires")
    prompt = tr("Référence ou produit", "SKU or product")
    query = b.text_input(prompt,placeholder=prompt,label_visibility="collapsed").casefold().strip()
    columns = tr(["Réf.","Désignation","Dispo.","Risque","Rupture est.","Action"],
                 ["SKU","Product","Available","Risk","Est. stockout","Action"])
    lines = []
    for r in sorted(risks, key=lambda x: (list(RISK).index(x["risk"]), -x["lost"])):
        if query not in (r["sku"]+" "+r["name"]).casefold():
            continue
        color = COLORS[list(RISK).index(r["risk"])]
        name = escape(r["name"])
        action = (tr("Commander ", "Order ")+fmt(r["order_qty"]) if r["order_qty"] else tr("Vérifier","Review"))
        lines.append(f'<tr><td>{escape(r["sku"])}</td><td title="{name}">{name}</td><td>{fmt(r["available"])}</td>'
                     f'<td><i class="dot" style="background:{color}"></i>{level(r["risk"])}</td>'
                     f'<td>{r["empty"] or "—"}</td><td>{action}</td></tr>')
    if lines:
        st.html('<div class="scroll"><table class="sheet products"><thead><tr>' +
                ''.join(f'<th>{v}</th>' for v in columns)+'</tr></thead><tbody>' +
                ''.join(lines)+'</tbody></table></div>')
    else:
        st.caption(tr("Aucune priorité correspondante.", "No matching priorities."))
    link(5)


def render(s, shop, sf):
    a,b = st.columns([5,2], vertical_alignment="center")
    with b:
        periods = {v: str(v)+tr(" jours"," days") for v in (7,14,30)}
        h = st.segmented_control(t("Horizon (jours)"), [7,14,30], default=pref("horizon",30),
                                 format_func=periods.__getitem__,
                                 label_visibility="collapsed",key="desk_h") or pref("horizon",30)
    rules = policy()
    data = memo("snapshot", (shop.id, h, rules), lambda: overview(s, shop, h, rules))
    if not data["count"]:
        onboarding()
        return
    valid, plan = data["valid"], data["plan"]
    a.caption(t("Situation au ")+str(data["origin"] or "—")+"　·　"+
              f'{len(valid)}/{data["count"]} '+t("prévisions complètes")+"　·　"+
              t("Dernière mise à jour ")+str(data["updated"] or "—"))
    risks = [r for r in valid if r["risk"] != "Normal"]
    surplus = [r for r in valid if r["excess"]]
    needs = [r for r in valid if r["order_qty"] is not None]
    demand = sum(data["future"].values()) if valid else None
    service = 100*(1-float(sum(r["lost"] for r in valid))/demand) if demand else None
    money = tr("UM","MU") if shop.is_demo else escape(shop.currency)
    stats = [("Valeur du stock",fmt(data["value"]),money),("Produits actifs",data["count"],""),
             ("À risque de rupture",len(risks) if valid else "—",""),
             ("En surstock",len(surplus) if valid else "—",""),
             ("Demande prévue",fmt(demand),"u."),("Service sans achat",fmt(service,2),"%")]
    st.html('<div class="band">'+''.join(f'<div>{t(k)}<b>{v} <small>{u}</small></b></div>' for k,v,u in stats)+'</div>')
    if not valid:
        note(t("Prévisions incomplètes ou stocks absents. Vérifiez les imports et générez les prévisions."))
        link(2)
    left,right = st.columns([2.15,1])
    with left.container(border=True,key="panelSales"):
        if data["hist"]:
            activity(data)
        else:
            link(1)
    with right.container(border=True,key="panelRisk"):
        distribution(data["rows"])
    left,right = st.columns([2.15,1])
    with left.container(border=True,key="panelOrders"):
        priorities(risks)
    with right.container(border=True,key="panelPlan"):
        section(tr("Décisions d’achat","Purchase decisions"))
        line(t("À réapprovisionner"),fmt(sum(bool(r["order_qty"]) for r in needs) if needs else None))
        line(tr("Besoin calculé","Calculated need"),fmt(sum(r["order_qty"] for r in needs) if needs else None)+" u.")
        if plan:
            st.caption(t("Dernier plan compatible · archive"))
            line(tr("Budget","Budget"),fmt(plan["initial"],2)+" "+money)
            line(tr("Dépenses","Spend"),fmt(plan["spent"],2)+" "+money)
            st.html(f'<div class="track"><i style="width:{plan["use"] or 0}%;background:#08765e"></i></div>')
            line(t("produits financés").capitalize(),plan["selected"])
            line(tr("Volume financé","Funded quantity"),fmt(plan["units"])+" u.")
        else:
            st.caption(t("Aucun plan archivé pour cet horizon, cette date et ces prévisions."))
        link(6)
    st.caption(t("— Indisponible · projections limitées aux produits évaluables · ventes observées utilisées comme estimation de la demande."))
    with st.expander(t("Capital excédentaire par produit")):
        for r in sorted(surplus,key=lambda r:-r["capital"]):
            line(r["sku"],fmt(r["capital"],2)+" "+money)
        link(4)
        if plan:
            section("Dernier plan compatible · archive")
            st.caption(plan["rid"])
            for r in plan["rows"]:
                if r["qty"]:
                    line(r["sku"],fmt(r["cost"],2)+" "+money)
