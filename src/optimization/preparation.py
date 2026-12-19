"""Constituer un instantané F5 par magasin. Monnaie en centimes dans le MILP."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import select

from src.database import Inventory, Product, Supplier
from src.inventory.projection import DAY, Day, project
from src.inventory.service import analyze


def cents(value):
    try:
        n = Decimal(str(value)) * 100
    except InvalidOperation as exc:
        raise ValueError("Montant absent ou illisible.") from exc
    if not n.is_finite() or not 0 <= n < 10**14 or n != n.to_integral_value():
        raise ValueError("Montant positif ou nul à deux décimales requis.")
    return int(n)


@dataclass(frozen=True)
class Item:
    store: int
    pid: int
    sku: str
    origin: date
    days: tuple[Day, ...]
    available: int
    cost: int
    price: int
    priority: int
    need: int
    order: date | None
    lead: int
    supplier: int | None
    minimum_spend: int
    minimum: int = 1
    maximum: int | None = None
    capacity: int | None = None
    reserved: int = 0
    safety: int = 0
    pack: int = 1
    run: str = ""
    reliability: str = "Non évaluée"
    wape: Decimal | None = None
    simulated: bool = False

    @property
    def arrival(self):
        return self.order + (self.lead + 1)*DAY if self.order else None

    @property
    def group(self):
        return self.supplier, self.order

    @property
    def recoverable(self):
        return sum((d.lost for d in self.days if self.arrival and d.date >= self.arrival), Decimal(0))

    def replay(self, qty):
        receipts = [(d.date, d.date, d.incoming) for d in self.days if d.incoming]
        if qty:
            receipts.append(("F6", self.arrival, qty))
        return project(self.origin, self.available, [d.demand for d in self.days], receipts)

    def fits(self, qty):
        if self.capacity is None:
            return True
        previous = self.available
        for d in self.replay(qty):
            if previous + d.incoming + self.reserved > self.capacity:
                return False
            previous = d.remaining
        return True

    def upper(self):
        # La trajectoire est monotone en quantité. Capacité contrôlée avant consommation.
        lo = 0
        hi = min(self.need, self.maximum if self.maximum is not None else self.need) // self.pack
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.fits(mid * self.pack):
                lo = mid
            else:
                hi = mid - 1
        return lo * self.pack if lo * self.pack >= self.minimum else 0

    def validate(self):
        integers = (self.available, self.cost, self.price, self.priority, self.need, self.lead,
                    self.minimum_spend, self.minimum, self.reserved, self.safety, self.pack)
        if any(type(v) is not int or v < 0 for v in integers) or not self.cost or not self.pack:
            raise ValueError("Coût, lot ou quantités invalides.")
        if not 1 <= self.priority <= 5 or self.minimum < 1 or not self.days:
            raise ValueError("Priorité, minimum ou prévisions invalides.")
        if self.maximum is not None and (type(self.maximum) is not int or self.maximum < self.minimum):
            raise ValueError("Plafond inférieur au lot minimum.")
        if self.need and (not self.order or self.order < self.origin or self.arrival > self.days[-1].date):
            raise ValueError("Date de commande ou de réception non exploitable.")
        if self.minimum_spend and self.supplier is None:
            raise ValueError("Fournisseur requis pour le minimum financier.")
        if self.capacity is not None and (type(self.capacity) is not int or self.capacity < 0):
            raise ValueError("Capacité incorrecte.")
        if any(d.date != self.origin + n*DAY or type(d.incoming) is not int or d.incoming < 0
               for n, d in enumerate(self.days, 1)):
            raise ValueError("Réception ou date incohérente.")
        if tuple(self.replay(0)) != self.days or not self.fits(0):
            raise ValueError("Projection incohérente ou capacité déjà dépassée sans achat.")


def prepare(session, store_id, horizon, *, keep_unorderable=False):
    rows, paths = analyze(session, store_id, horizon)

    def index(cls, key):
        return {getattr(x, key): x for x in session.scalars(select(cls).where(cls.store_id == store_id))}

    products = index(Product, "id")
    inventory = index(Inventory, "product_id")
    suppliers = index(Supplier, "id")
    items, excluded = [], {}
    for r in rows:
        p = products[r["product_id"]]
        # F7 conserve les trajectoires sans fenêtre de commande pour mesurer les pertes.
        if r.get("order_qty") is None and not (keep_unorderable and r["run"]):
            excluded[p.sku] = r["reason"]
            continue
        inv = inventory[p.id]
        sup = suppliers.get(p.supplier_id)
        if p.supplier_id is not None and sup is None:
            excluded[p.sku] = "Fournisseur absent du magasin."
            continue
        try:
            item = Item(store_id, p.id, p.sku, r["origin"], tuple(paths[p.sku]), r["available"],
                        cents(p.purchase_cost), cents(p.unit_price), p.priority_level, r["order_qty"] if r["order_qty"] is not None else 0,
                        r["order_date"], r["lead"], p.supplier_id,
                        cents(sup.min_order_amount) if sup else 0, p.min_order_qty, p.max_order_qty,
                        inv.storage_capacity, inv.quantity_reserved, p.safety_stock,
                        run=r["run"], reliability=r["reliability"], wape=r["wape"],
                        simulated=p.is_demo_generated or inv.is_demo_generated)
            item.validate()
            items.append(item)
        except ValueError as exc:
            excluded[p.sku] = str(exc)
    return items, excluded
