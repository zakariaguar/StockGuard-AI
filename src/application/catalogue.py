"""Read models for paginated collections. Scope joins as well as base rows to the store."""
import json

from sqlalchemy import case, func, select

from src.database import Alert, Forecast, Inventory, Product, PurchaseOrder, Supplier


def _available():
    on_hand, reserved = Inventory.quantity_on_hand, Inventory.quantity_reserved
    return case((on_hand >= reserved, on_hand - reserved)).label("available")


def _collection_query(model, store_id, details):
    fields = [col for col in model.__table__.columns if col.key not in ("store_id", "user_id")]
    stmt = select(*fields).where(model.store_id == store_id)
    if model is Inventory:
        stmt = stmt.add_columns(_available())
    if hasattr(model, "product_id"):
        stmt = stmt.join(Product, (Product.id == model.product_id) & (Product.store_id == store_id))
        if details and model is not Forecast:
            label = "name" if model is Alert else "product"
            stmt = stmt.add_columns(Product.sku, Product.name.label(label))
    if details and model in (Product, PurchaseOrder):
        stmt = stmt.outerjoin(Supplier, (Supplier.id == model.supplier_id) & (Supplier.store_id == store_id))
        stmt = stmt.add_columns(Supplier.name.label("supplier"))
    if details and model is Product:
        stmt = stmt.outerjoin(Inventory, (Inventory.product_id == Product.id) & (Inventory.store_id == store_id))
        stmt = stmt.add_columns(_available())
    return stmt


def _alert_counts(session, stmt):
    # Count over the full filtered log, even when the caller requests just one page.
    query = stmt.with_only_columns(Alert.is_resolved, Alert.severity, func.count()).group_by(
        Alert.is_resolved, Alert.severity)
    levels = {}
    resolved = 0
    for closed, severity, count in session.execute(query):
        if closed:
            resolved += count
        else:
            levels[severity] = count
    return dict(open=sum(levels.values()), resolved=resolved, levels=levels)


def collection(session, store_id, model, offset, limit, sku, run_id, horizon, details):
    stmt = _collection_query(model, store_id, details)
    if sku is not None:
        stmt = stmt.where(Product.sku == sku)
    if run_id is not None:
        stmt = stmt.where(Forecast.run_id == run_id)
    if horizon is not None:
        stmt = stmt.where(Forecast.horizon_days == horizon)
    page = stmt.order_by(model.id.desc()).offset(offset).limit(limit + 1)
    records = session.execute(page).mappings().all()
    rows = [dict(record) for record in records[:limit]]
    result = dict(rows=rows, has_more=len(records) > limit, offset=offset)
    if model is Alert and details:
        if not offset:
            result["summary"] = _alert_counts(session, stmt)
        for row in rows:
            try:
                snapshot = json.loads(row.pop("explanation"))
            except (TypeError, ValueError):
                snapshot = None
            row["reason"] = snapshot.get("reason") if isinstance(snapshot, dict) else None
    return result
