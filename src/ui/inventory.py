"""Inventory views share the F3–F5 trajectory and store filters."""
from dataclasses import asdict
from datetime import timedelta

import pandas as pd
import plotly.graph_objects as go
from sqlalchemy import select
import streamlit as st

from src.database import Product, Supplier
from src.inventory.projection import Policy
from src.inventory.service import analyze, record
from .charts import chart, ranking, ring
from .components import badge, cards, csv, fmt, horizon, link, note, page, section, table
from .language import RISK, en, label, level, t
from .state import memo, policy

COLUMNS = {3: "risk empty delay low lost safety incoming lead",
           4: "surplus_risk excess capital projected coverage zero_demand target total_value",
           5: "risk order_date arrival order_qty cost supplier priority minimum maximum rop position order_target lead safety"}


def rationale(r):
    if not en():
        return r["reason"]
    if not r["run"]:
        return "Stock count missing or inconsistent." if "Stock" in r["reason"] or "comptage" in r["reason"] else "Incomplete forecast. Run forecasting."
    if r["order_qty"] is None:
        return "Horizon too short for delivery."
    if r["order_qty"]:
        text = f"Target {r['order_target']} including safety stock of {r['safety']}. Check pack and capacity."
    elif r["order_target"] is not None:
        text = "Minimum lot exceeds storage or order limit."
    else:
        text = "No actionable shortage after lead time."
    if "avant" in r["reason"]:
        text += " Review supply before delivery."
    if "Minimum financier" in r["reason"]:
        text += " Check supplier minimum spend."
    if "échue" in r["reason"]:
        text += " Overdue order excluded."
    return text


def render(n):
    page(n, lambda s, shop, sf: inventory(n, s, shop))


def inventory(n, s, shop):
    defaults = policy()
    with st.container(key="sgFilters"):
        columns = st.columns(4 if n == 5 else 3)
        with columns[0]:
            h = horizon()
        query = columns[1].text_input(t("Produit ou SKU"), placeholder=t("Rechercher…")).casefold()
        levels = columns[2].multiselect(t("Urgence") if n == 5 else t("Criticité"),
                                        list(RISK)[:5], format_func={k:level(k) for k in list(RISK)[:5]}.__getitem__,
                                        placeholder=t("Tous"))
        with st.expander(t("Seuils et hypothèses")):
            a,b,c = st.columns(3)
            critical = a.number_input(t("Critique sous (j)"),0,30,defaults.critical_days)
            warning = b.number_input(t("Élevé sous (j)"),0,90,defaults.warning_days)
            review = c.number_input(t("Revue (j)"),1,30,7)
            cover = a.number_input(t("Couverture (0 = produit)"),0,3650,defaults.cover_days or 0)
            high = b.number_input(t("Surstock élevé (× cible)"),1.,20.,1.25)
            severe = c.number_input(t("Surstock critique (× cible)"),1.,20.,2.)
            limit = a.number_input(t("Alerte WAPE (%)"),1,1000,round(defaults.wape_limit*100))
            skus = st.multiselect(t("Références"), list(s.scalars(select(Product.sku).where(Product.store_id == shop.id))))
            st.caption(t("Réceptions avant ventes. Les seuils locaux ne modifient pas les règles F6."))
    rules = Policy(critical, warning, review, cover or None, high, severe, limit/100)
    raw, paths = memo("portfolio", (shop.id,h,rules), lambda: analyze(s,shop.id,h,rules))
    products = {p.sku:(p, supplier) for p,supplier in s.execute(select(Product,Supplier.name)
        .outerjoin(Supplier,(Supplier.id == Product.supplier_id) & (Supplier.store_id == shop.id))
        .where(Product.store_id == shop.id))}
    suppliers = columns[3].multiselect(t("Fournisseur"),sorted({x for _,x in products.values() if x}), placeholder=t("Tous")) if n == 5 else []
    key = "surplus_risk" if n == 4 else "risk"
    filtered = []
    for r in raw:
        p,supplier = products[r["sku"]]
        if ((levels and r[key] not in levels) or (skus and p.sku not in skus)
                or (suppliers and supplier not in suppliers) or query not in (p.sku+" "+p.name).casefold()):
            continue
        filtered.append(r)
    if not filtered:
        st.info(t("Aucun résultat. Vérifiez les filtres ou le catalogue."))
        return
    valid = [r for r in filtered if r["run"]]
    def total(field):
        values = [r[field] for r in valid if r[field] is not None]
        return sum(values) if values else None

    levels = list(RISK)[:5]
    if n == 3:
        cards(*[(level(k),sum(r[key] == k for r in filtered),"risk" if i < 3 else "box",color)
                for i,(k,color) in enumerate(zip(levels,[2,3,1,0,4]))])
        st.caption(t("Criticité temporelle, sans probabilité de rupture."))
    elif n == 4:
        cards(("En surstock",fmt(sum(bool(r["excess"]) for r in valid) if valid else None),"box",3),
              ("Unités en excès",fmt(total("excess")),"bars",1),
              ("Capital excédentaire",fmt(total("capital"),2),"cash",0))
    else:
        cards(("Produits à commander",fmt(sum(bool(r["order_qty"]) for r in valid) if total("order_qty") is not None else None),"cart",0),
              ("Unités proposées",fmt(total("order_qty")),"box",1),
              ("Coût estimé",fmt(sum(products[r["sku"]][0].purchase_cost*(r["order_qty"] or 0)
                     for r in valid) if total("order_qty") is not None else None,2),"cash",4))
        note(t("Propositions uniquement. Aucune commande transmise."))
    st.caption(f"{filtered[0]['origin']} · {len(valid)}/{len(filtered)} "+t("produits évalués"))
    rows = []
    for r in filtered:
        p,supplier = products[r["sku"]]
        q = r.get("order_qty")
        rows.append(dict(r, supplier=supplier, priority=p.priority_level, minimum=p.min_order_qty,
                         maximum=p.max_order_qty, cost=q*p.purchase_cost if q is not None else None,
                         arrival=r["order_date"]+timedelta(days=r["lead"]+1) if r.get("order_date") else None,
                         projected=max(0,paths[p.sku][-1].remaining-r["target"]) if r["run"] else None))
    if n == 4 and valid:
        a,b = st.columns([2,1])
        with a.container(border=True):
            section("Capital immobilisé · actuel")
            ranking([(r["sku"],r["capital"]) for r in valid],2)
        with b.container(border=True):
            section("Répartition actuelle")
            ring({level(k):sum(r[key]==k for r in valid) for k in levels},len(valid))
            st.caption(" · ".join(f"{level(k)} {sum(r[key]==k for r in valid)}" for k in levels[:4]))
        st.caption(t("Excédent final projeté à cible constante, sans nouvel achat."))
    if n == 5 and any(r.get("order_qty") for r in rows):
        section("Calendrier des commandes proposées")
        grouped = pd.DataFrame(rows).groupby("order_date").order_qty.sum()
        chart(go.Figure(go.Bar(x=[str(d) for d in grouped.index],y=grouped.values,marker_color="#0d9488"))
              .update_xaxes(type="category"),200,False)
    rows.sort(key=lambda r:(levels.index(r[key]),-float(r.get("capital" if n==4 else "lost",0))))
    if valid and n != 4:
        projection(rows,paths,n)
    if any(r["reliability"] != "Sous le seuil" for r in filtered):
        st.warning(t("Prévisions fragiles ou indisponibles. Vérifiez les données."))
    cols = ["sku","name","available"]+COLUMNS[n].split()+["reliability","mae","rmse","wape","reason","model","origin","horizon","run"]
    frame = pd.DataFrame(rows).reindex(columns=cols)
    frame["wape"] = (pd.to_numeric(frame.wape)*100).round(2)
    frame["reason"] = [rationale(r) for r in rows]
    frame = frame.rename(columns={"low":t("Sous sécurité le")})
    table(frame)
    csv(frame.rename(columns={k:label(k) for k in cols}),f"F{n}")
    if valid and n == 4:
        projection(rows,paths,n)
    if st.button(t("Enregistrer les alertes du filtre")):
        count = record(s,shop.id,filtered)
        s.commit()
        st.success(f"{count} "+t("nouvelles alertes"))
    link(5 if n==3 else 6 if n==5 else 10)


def projection(rows, paths, n):
    valid = {r["sku"]:r for r in rows if r["run"]}
    with st.container(border=True):
        sku = st.selectbox(t("Projection détaillée"),list(valid),
                           format_func=lambda k: k+" · "+valid[k]["name"])
        r = valid[sku]
        risk = r["surplus_risk" if n==4 else "risk"]
        st.html(badge(level(risk), {"Critique":2,"Élevé":3,"Faible":1}.get(risk,0)))
        if n == 5:
            st.write(rationale(r))
        daily = pd.DataFrame([asdict(d) for d in paths[sku]])
        fig = go.Figure()
        fig.add_scatter(x=[r["origin"],*daily.date],y=[r["available"],*daily.remaining],
                        name=t("Stock projeté"),line_color="#08796f")
        for k,color in [("incoming","#4378dc"),("lost","#d55262")]:
            fig.add_bar(x=daily.date,y=daily[k],name=label(k),marker_color=color)
        fig.add_hline(y=r["safety"],line_dash="dot",annotation_text=label("safety"))
        if n==4:
            fig.add_hline(y=r["target"],annotation_text=label("target"),line_color="#b46915")
        chart(fig.update_layout(hovermode="x unified"),265)
        with st.expander(t("Flux sans nouvel achat")):
            table(daily.rename(columns={"remaining":"available"}))
