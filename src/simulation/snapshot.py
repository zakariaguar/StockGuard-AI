"""Lecture seule. Les données retournées ne contiennent aucun objet SQLAlchemy."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select

from src.database import Product, PurchaseOrder, Store
from src.optimization.preparation import Item, prepare


@dataclass(frozen=True)
class ProductState:
    item: Item
    category: str | None
    threshold: int
    receipts: tuple[tuple[str, date, int, int | None], ...] = ()


@dataclass(frozen=True)
class Snapshot:
    store: int
    horizon: int
    products: tuple[ProductState, ...]
    excluded: tuple[tuple[str, str], ...] = ()

    @property
    def suppliers(self):
        ids = {r.item.supplier for r in self.products}
        ids.update(po[3] for r in self.products for po in r.receipts)
        return sorted(ids - {None})


def capture(session, store_id, horizon):
    items, gaps = prepare(session, store_id, horizon, keep_unorderable=True)
    if not items:
        raise ValueError("Aucune série F2H exploitable. Relancer F2 pour ce magasin.")
    store = session.get(Store, store_id)
    catalog = {p.id: p for p in session.scalars(select(Product).where(Product.store_id == store_id))}
    origin = items[0].origin
    receipts = defaultdict(list)
    for po in session.scalars(select(PurchaseOrder).where(
            PurchaseOrder.store_id == store_id, PurchaseOrder.order_date <= origin,
            PurchaseOrder.status.in_(("pending", "in_transit")),
            PurchaseOrder.expected_delivery_date > origin).order_by(PurchaseOrder.id)):
        receipts[po.product_id].append((po.order_reference, po.expected_delivery_date,
                                        po.quantity_ordered, po.supplier_id))
    return Snapshot(store_id, horizon, tuple(
        ProductState(i, catalog[i.pid].category, catalog[i.pid].overstock_threshold_days or store.default_overstock_days,
                     tuple(receipts[i.pid])) for i in items), tuple(gaps.items()))
