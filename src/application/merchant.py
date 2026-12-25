"""Store-scoped readiness, stock decisions and forecast reliability for merchants."""
from sqlalchemy import func, select
from src import database as db


def reliability(wape):
    if wape is None:
        return "unknown"
    score = float(wape)
    return "high" if score < .20 else "medium" if score < .50 else "low"


def readiness(session, shop):
    sid = shop.id
    counts = {}
    for name, model in (("suppliers", db.Supplier), ("products", db.Product), ("sales", db.Sale),
                        ("inventory", db.Inventory), ("purchase_orders", db.PurchaseOrder)):
        counts[name] = session.scalar(select(func.count()).select_from(model).where(model.store_id == sid))
    latest = session.scalar(select(func.max(db.ImportRecord.created_at)).where(db.ImportRecord.store_id == sid))
    end = session.scalar(select(func.max(db.Sale.sale_date)).where(db.Sale.store_id == sid))
    eligible = eligible_products(session, sid, end) if end else []
    return dict(counts=counts, last_import=latest, sales_end=end, ready=len(eligible))


def eligible_products(session, sid, end):
    # A current stock count and seven observed sale dates are the minimum for a merchant analysis.
    return list(session.scalars(select(db.Product.sku)
        .join(db.Sale, db.Sale.product_id == db.Product.id)
        .join(db.Inventory, db.Inventory.product_id == db.Product.id)
        .where(db.Product.store_id == sid, db.Inventory.store_id == sid, db.Sale.store_id == sid,
               db.Product.is_active.is_(True), func.date(db.Inventory.last_counted_at) == end,
               db.Inventory.quantity_on_hand >= db.Inventory.quantity_reserved)
        .group_by(db.Product.id, db.Product.sku)
        .having(func.count(func.distinct(db.Sale.sale_date)) >= 7).order_by(db.Product.sku)))


def describe(row):
    """A reason is only offered when the corresponding facts are available."""
    if not row.get("run"):
        return "incomplete"
    if row.get("order_qty"):
        return "shortage" if row.get("empty") else "safety"
    if row.get("excess"):
        return "overstock"
    if row.get("order_qty") is None or row.get("risk") != "Normal":
        return "review"
    return "covered"


def shopping_list(session, shop, plan):
    products = {sku: (name, vendor) for sku, name, vendor in session.execute(
        select(db.Product.sku, db.Product.name, db.Supplier.name)
        .outerjoin(db.Supplier, (db.Product.supplier_id == db.Supplier.id) & (db.Supplier.store_id == shop.id))
        .where(db.Product.store_id == shop.id))}
    for item in plan["rows"]:
        item["name"], item["vendor"] = products.get(item["sku"], (item["sku"], None))
    return plan


# Keep historical imports compatible while offering templates in the store owner's language.
FRENCH_COLUMNS = {
    "sku": "reference_produit", "name": "nom", "unit_price": "prix_vente", "purchase_cost": "cout_achat",
    "category": "categorie", "supplier_code": "code_fournisseur", "lead_time_days": "delai_jours",
    "safety_stock": "stock_securite", "min_order_qty": "minimum_commande", "max_order_qty": "maximum_commande",
    "priority_level": "priorite", "overstock_threshold_days": "couverture_jours",
    "sale_date": "date_vente", "quantity_sold": "quantite_vendue", "revenue": "chiffre_affaires",
    "avg_unit_price": "prix_moyen", "is_censored_stockout": "vente_limitee_par_stock",
    "quantity_on_hand": "quantite_en_stock", "quantity_reserved": "quantite_reservee",
    "storage_capacity": "capacite", "last_counted_at": "date_comptage", "code": "code",
    "min_order_amount": "montant_minimum", "contact_email": "email_contact",
    "order_reference": "reference_commande", "quantity_ordered": "quantite_commandee",
    "unit_cost": "cout_unitaire", "order_date": "date_commande", "expected_delivery_date": "livraison_prevue",
    "status": "statut",
}
ENGLISH_COLUMNS = {"sku": "product_reference", "is_censored_stockout": "stock_limited_sale"}
ORDER_STATUS = {"en_attente": "pending", "en_transit": "in_transit", "recue": "received", "annulee": "cancelled"}


def import_columns(frame):
    aliases = {v: k for group in (FRENCH_COLUMNS, ENGLISH_COLUMNS) for k, v in group.items()}
    frame = frame.rename(columns=lambda key: aliases.get(str(key).strip().lower(), str(key).strip().lower()))
    if frame.columns.duplicated().any():
        raise ValueError("Repeated column")
    if "status" in frame:
        frame["status"] = frame["status"].replace(ORDER_STATUS)
    return frame
