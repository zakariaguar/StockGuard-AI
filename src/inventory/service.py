"""Lecture cloisonnée, validation des séries F2H et journal des décisions."""
from collections import defaultdict
from dataclasses import asdict
import json

from sqlalchemy import func, select

from src.database import Alert, Forecast, Inventory, Product, PurchaseOrder, Sale, Store, Supplier
from .projection import DAY, Policy, project
from .stockout import stockout
from .overstock import overstock
from .replenishment import recommend


def analyze(session, store_id, horizon=30, policy=Policy()):
    store = session.get(Store, store_id)
    if not store or horizon not in (7, 14, 30):
        raise ValueError("Magasin ou horizon invalide.")
    origin = session.scalar(select(func.max(Sale.sale_date)).where(Sale.store_id == store_id))
    if not origin:
        raise ValueError("Aucune vente pour dater la projection.")

    def scoped(model):
        return select(model).where(model.store_id == store_id)

    stocks = {x.product_id: x for x in session.scalars(scoped(Inventory))}
    suppliers = {x.id: x for x in session.scalars(scoped(Supplier))}
    orders = defaultdict(list)
    for po in session.scalars(scoped(PurchaseOrder).where(
            PurchaseOrder.status.in_(["pending", "in_transit"]), PurchaseOrder.order_date <= origin)):
        orders[po.product_id].append((po.order_reference, po.expected_delivery_date, po.quantity_ordered))

    # Une seule exécution par produit, jamais de mélange d’horizons ou de versions.
    series = defaultdict(list)
    for f in session.scalars(scoped(Forecast).where(
            Forecast.horizon_days == horizon, Forecast.run_id.like("F2H-%"),
            Forecast.target_date.between(origin + DAY, origin + horizon * DAY)
    ).order_by(Forecast.forecast_created_at.desc(), Forecast.id.desc())):
        bucket = series[f.product_id]
        if not bucket or bucket[0].run_id == f.run_id:
            bucket.append(f)

    rows, paths = [], {}
    for p in session.scalars(scoped(Product).where(Product.is_active.is_(True)).order_by(Product.sku)):
        inv = stocks.get(p.id)
        fs = sorted(series[p.id], key=lambda f: f.target_date)
        row = dict(store_id=store_id, product_id=p.id, sku=p.sku, name=p.name,
                   origin=origin, horizon=horizon, safety=p.safety_stock, lead=p.lead_time_days,
                   risk="Indisponible", surplus_risk="Indisponible", reliability="Non évaluée",
                   run=None, policy=asdict(policy))
        rows.append(row)
        if not inv or inv.quantity_reserved > inv.quantity_on_hand:
            row["reason"] = "Stock absent ou réservations incohérentes."
            continue
        if not (store.is_demo and inv.is_demo_generated) and inv.last_counted_at.date() != origin:
            row["reason"] = "Date de comptage différente de la dernière vente. Vérifier le stock."
            continue
        if len(fs) != horizon or any(f.target_date != origin + i * DAY for i, f in enumerate(fs, 1)):
            row["reason"] = "Prévision F2H absente ou incomplète. Relancer F2."
            continue
        f = fs[0]
        available = inv.quantity_on_hand - inv.quantity_reserved
        incoming = orders[p.id]
        days = project(origin, available, [x.predicted_qty for x in fs], incoming)
        paths[p.sku] = days
        row.update(run=f.run_id, model=f.model_name, mae=f.mae, rmse=f.rmse, wape=f.wape,
                   available=available, incoming=sum(d.incoming for d in days),
                   reliability=("Non évaluée" if f.wape is None else
                                "Fragile" if float(f.wape) >= policy.wape_limit else "Sous le seuil"))
        row.update(stockout(origin, available, days, p.safety_stock, p.lead_time_days, policy))
        row.update(overstock(inv.quantity_on_hand, inv.quantity_reserved, p.purchase_cost, days,
                             p.safety_stock, p.overstock_threshold_days or store.default_overstock_days, policy))
        row.update(recommend(origin, available, days, p.safety_stock, p.lead_time_days,
                             p.min_order_qty, p.max_order_qty, inv.storage_capacity,
                             inv.quantity_reserved, policy))
        if any(eta <= origin for _, eta, _ in incoming):
            row["reason"] += " Commande échue exclue, vérifier sa réception."
        supplier = suppliers.get(p.supplier_id)
        if row["order_qty"] and supplier and row["order_qty"] * p.purchase_cost < supplier.min_order_amount:
            row["reason"] += " Minimum financier fournisseur à vérifier sur le panier."
        if row["reliability"] != "Sous le seuil":
            row["reason"] += " Prévision fragile ou non évaluée, validation humaine nécessaire."
    return rows, paths


def record(session, store_id, rows):
    """Journal immuable. Le verrou magasin sérialise deux enregistrements simultanés."""
    session.execute(select(Store.id).where(Store.id == store_id).with_for_update()).scalar_one()
    products = dict(session.execute(select(Product.id, Product.sku).where(Product.store_id == store_id)).all())
    existing = set(session.execute(select(Alert.product_id, Alert.alert_type, Alert.explanation)
                                   .where(Alert.store_id == store_id, Alert.is_resolved.is_(False))).all())
    count = 0
    for r in rows:
        pid = r["product_id"]
        if r["store_id"] != store_id or products.get(pid) != r["sku"]:
            raise ValueError("Produit hors magasin.")
        details = json.dumps(r, default=str, ensure_ascii=False, sort_keys=True)
        events = []
        if not r["run"]:
            events.append(("data_gap", "Indisponible"))
        else:
            if r["risk"] != "Normal":
                events.append(("stockout", r["risk"]))
            if r["excess"]:
                events.append(("overstock", r["surplus_risk"]))
            if r["order_qty"] or r["order_qty"] is None or r["order_target"] is not None:
                events.append(("replenishment", r["risk"]))
        for kind, level in events:
            key = (pid, kind, details)
            if key in existing:
                continue
            session.add(Alert(store_id=store_id, product_id=pid, alert_type=kind, severity=level,
                              estimated_stockout_date=r.get("empty"), shortage_qty=r.get("lost"),
                              excess_qty=r.get("excess"), immobilized_capital=r.get("capital"),
                              explanation=details))
            existing.add(key)
            count += 1
    session.flush()
    return count
