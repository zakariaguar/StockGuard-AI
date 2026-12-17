"""Couche d'accès aux données cloisonnée par magasin (`store_id`)."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.models import Inventory, Product, Store, Supplier


class StoreScopedRepository:
    """Opérations CRUD strictement isolées sur un magasin donné (`store_id`)."""

    def __init__(self, session: Session, store_id: int) -> None:
        self.session = session
        self.store_id = store_id

    def get_store(self) -> Store | None:
        """Retourne le magasin courant."""
        return self.session.execute(select(Store).where(Store.id == self.store_id)).scalar_one_or_none()

    def create_supplier(
        self,
        code: str,
        name: str,
        lead_time_days: int = 7,
        min_order_amount: Decimal = Decimal("0.00"),
        contact_email: str | None = None,
        is_demo_generated: bool = False,
    ) -> Supplier:
        """Crée un fournisseur rattaché uniquement au magasin courant."""
        supplier = Supplier(
            store_id=self.store_id,
            code=code,
            name=name,
            contact_email=contact_email,
            lead_time_days=lead_time_days,
            min_order_amount=min_order_amount,
            is_demo_generated=is_demo_generated,
        )
        self.session.add(supplier)
        self.session.flush()
        return supplier

    def create_product(
        self,
        sku: str,
        name: str,
        unit_price: Decimal,
        purchase_cost: Decimal,
        supplier_id: int | None = None,
        category: str | None = None,
        lead_time_days: int = 7,
        safety_stock: int = 0,
        priority_level: int = 2,
        initial_stock: int = 0,
        is_demo_generated: bool = False,
    ) -> Product:
        """Crée un produit et son niveau de stock initial pour le magasin courant."""
        if supplier_id is not None:
            supplier = self.session.execute(
                select(Supplier).where(Supplier.id == supplier_id, Supplier.store_id == self.store_id)
            ).scalar_one_or_none()
            if supplier is None:
                raise ValueError("Fournisseur introuvable pour ce magasin (isolation multi-magasins).")

        product = Product(
            store_id=self.store_id,
            supplier_id=supplier_id,
            sku=sku,
            name=name,
            category=category,
            unit_price=unit_price,
            purchase_cost=purchase_cost,
            lead_time_days=lead_time_days,
            safety_stock=safety_stock,
            priority_level=priority_level,
            is_demo_generated=is_demo_generated,
        )
        self.session.add(product)
        self.session.flush()

        inv = Inventory(
            store_id=self.store_id,
            product_id=product.id,
            quantity_on_hand=initial_stock,
            is_demo_generated=is_demo_generated,
        )
        self.session.add(inv)
        self.session.flush()
        return product

    def list_products(self) -> list[Product]:
        """Liste uniquement les produits appartenant au magasin courant."""
        stmt = select(Product).where(Product.store_id == self.store_id).order_by(Product.id)
        return list(self.session.execute(stmt).scalars().all())

    def get_product_by_sku(self, sku: str) -> Product | None:
        """Récupère un produit par SKU uniquement dans le périmètre du magasin courant."""
        stmt = select(Product).where(Product.store_id == self.store_id, Product.sku == sku)
        return self.session.execute(stmt).scalar_one_or_none()

    def update_product_price_and_stock(
        self, product_id: int, new_unit_price: Decimal | None = None, new_stock: int | None = None
    ) -> Product:
        """Met à jour prix/stock d'un produit uniquement s'il appartient au magasin courant."""
        product = self.session.execute(
            select(Product).where(Product.id == product_id, Product.store_id == self.store_id)
        ).scalar_one_or_none()
        if product is None:
            raise ValueError("Produit introuvable dans le magasin courant.")

        if new_unit_price is not None:
            product.unit_price = new_unit_price
        if new_stock is not None:
            inv = self.session.execute(
                select(Inventory).where(Inventory.product_id == product.id, Inventory.store_id == self.store_id)
            ).scalar_one_or_none()
            if inv is None:
                inv = Inventory(store_id=self.store_id, product_id=product.id, quantity_on_hand=new_stock)
                self.session.add(inv)
            else:
                inv.quantity_on_hand = new_stock
        self.session.flush()
        return product

    def delete_product(self, product_id: int) -> bool:
        """Supprime un produit uniquement s'il appartient au magasin courant."""
        product = self.session.execute(
            select(Product).where(Product.id == product_id, Product.store_id == self.store_id)
        ).scalar_one_or_none()
        if product is None:
            return False
        self.session.delete(product)
        self.session.flush()
        return True
