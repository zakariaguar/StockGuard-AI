"""Modèles ORM SQLAlchemy 2.x correspondant aux 12 tables MySQL de StockGuard AI."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

PK_BIGINT = BigInteger().with_variant(Integer, "sqlite")


class Base(DeclarativeBase):
    """Classe de base déclarative pour tous les modèles StockGuard AI."""


class User(Base):
    """Compte utilisateur (authentification complète activée en Phase 10)."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        Index("idx_users_default_store", "default_store_id"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, default="owner", server_default="owner")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="1")
    default_store_id: Mapped[int | None] = mapped_column(PK_BIGINT, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    stores: Mapped[list["Store"]] = relationship(back_populates="owner")


class Store(Base):
    """Magasin ou point de vente assurant le cloisonnement des données."""

    __tablename__ = "stores"
    __table_args__ = (
        UniqueConstraint("code", name="uq_stores_code"),
        CheckConstraint("default_overstock_days > 0", name="chk_stores_overstock_days"),
        Index("idx_stores_owner", "owner_user_id"),
        Index("idx_stores_demo", "is_demo"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="EUR", server_default="EUR")
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, default="Europe/Paris", server_default="Europe/Paris"
    )
    default_overstock_days: Mapped[int] = mapped_column(Integer, nullable=False, default=60, server_default="60")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    owner_user_id: Mapped[int | None] = mapped_column(
        PK_BIGINT, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    owner: Mapped[User | None] = relationship(back_populates="stores")
    suppliers: Mapped[list["Supplier"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    products: Mapped[list["Product"]] = relationship(back_populates="store", cascade="all, delete-orphan")


class Supplier(Base):
    """Fournisseur rattaché à un magasin."""

    __tablename__ = "suppliers"
    __table_args__ = (
        UniqueConstraint("store_id", "code", name="uq_suppliers_store_code"),
        CheckConstraint("lead_time_days >= 0", name="chk_suppliers_lead_time"),
        CheckConstraint("min_order_amount >= 0", name="chk_suppliers_min_order"),
        Index("idx_suppliers_store", "store_id"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7, server_default="7")
    min_order_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    is_demo_generated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    store: Mapped[Store] = relationship(back_populates="suppliers")
    products: Mapped[list["Product"]] = relationship(back_populates="supplier")


class Product(Base):
    """Produit (SKU) d'un magasin avec prix, coût, délai et paramètres de stock."""

    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("store_id", "sku", name="uq_products_store_sku"),
        CheckConstraint("unit_price >= 0", name="chk_products_unit_price"),
        CheckConstraint("purchase_cost >= 0", name="chk_products_purchase_cost"),
        CheckConstraint("lead_time_days >= 0", name="chk_products_lead_time"),
        CheckConstraint("safety_stock >= 0", name="chk_products_safety_stock"),
        CheckConstraint("min_order_qty >= 0", name="chk_products_min_order"),
        CheckConstraint("max_order_qty IS NULL OR max_order_qty >= 0", name="chk_products_max_order"),
        CheckConstraint("priority_level BETWEEN 1 AND 5", name="chk_products_priority"),
        CheckConstraint(
            "overstock_threshold_days IS NULL OR overstock_threshold_days > 0",
            name="chk_products_overstock_days",
        ),
        Index("idx_products_store", "store_id"),
        Index("idx_products_supplier", "supplier_id"),
        Index("idx_products_store_priority", "store_id", "priority_level"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    supplier_id: Mapped[int | None] = mapped_column(
        PK_BIGINT, ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    purchase_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7, server_default="7")
    safety_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    min_order_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    max_order_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    priority_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=2, server_default="2")
    overstock_threshold_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="1")
    is_demo_generated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    store: Mapped[Store] = relationship(back_populates="products")
    supplier: Mapped[Supplier | None] = relationship(back_populates="products")
    inventory_item: Mapped["Inventory | None"] = relationship(
        back_populates="product", uselist=False, cascade="all, delete-orphan"
    )


class ImportRecord(Base):
    """Journal et rapport qualité d'un import CSV, Excel ou dataset."""

    __tablename__ = "imports"
    __table_args__ = (
        CheckConstraint("rows_total >= 0", name="chk_imports_rows_total"),
        CheckConstraint("rows_valid >= 0", name="chk_imports_rows_valid"),
        CheckConstraint("rows_rejected >= 0", name="chk_imports_rows_rejected"),
        Index("idx_imports_store_created", "store_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    uploaded_by: Mapped[int | None] = mapped_column(
        PK_BIGINT, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(20), nullable=False)
    import_type: Mapped[str] = mapped_column(String(40), nullable=False)
    rows_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    rows_valid: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    rows_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="completed", server_default="completed")
    report_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class Sale(Base):
    """Ventes agrégées par produit, magasin et date."""

    __tablename__ = "sales"
    __table_args__ = (
        UniqueConstraint("store_id", "product_id", "sale_date", name="uq_sales_store_product_date"),
        CheckConstraint("quantity_sold >= 0", name="chk_sales_quantity"),
        CheckConstraint("revenue >= 0", name="chk_sales_revenue"),
        CheckConstraint("avg_unit_price >= 0", name="chk_sales_avg_price"),
        Index("idx_sales_store_date", "store_id", "sale_date"),
        Index("idx_sales_product_date", "product_id", "sale_date"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    import_id: Mapped[int | None] = mapped_column(
        PK_BIGINT, ForeignKey("imports.id", ondelete="SET NULL"), nullable=True
    )
    sale_date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity_sold: Mapped[int] = mapped_column(Integer, nullable=False)
    revenue: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    avg_unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    is_censored_stockout: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class Inventory(Base):
    """Niveau de stock courant d'un produit dans un magasin."""

    __tablename__ = "inventory"
    __table_args__ = (
        UniqueConstraint("store_id", "product_id", name="uq_inventory_store_product"),
        CheckConstraint("quantity_on_hand >= 0", name="chk_inventory_on_hand"),
        CheckConstraint("quantity_reserved >= 0", name="chk_inventory_reserved"),
        CheckConstraint("storage_capacity IS NULL OR storage_capacity >= 0", name="chk_inventory_capacity"),
        Index("idx_inventory_store", "store_id"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    quantity_on_hand: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    quantity_reserved: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    storage_capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_demo_generated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    last_counted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    product: Mapped[Product] = relationship(back_populates="inventory_item")


class Forecast(Base):
    """Prévision journalière de demande à 7, 14 ou 30 jours."""

    __tablename__ = "forecasts"
    __table_args__ = (
        UniqueConstraint(
            "run_id", "product_id", "target_date", "horizon_days", name="uq_forecasts_run_prod_date_horizon"
        ),
        CheckConstraint("horizon_days IN (7, 14, 30)", name="chk_forecasts_horizon"),
        CheckConstraint("predicted_qty >= 0", name="chk_forecasts_qty"),
        CheckConstraint("mae IS NULL OR mae >= 0", name="chk_forecasts_mae"),
        CheckConstraint("rmse IS NULL OR rmse >= 0", name="chk_forecasts_rmse"),
        CheckConstraint("wape IS NULL OR wape >= 0", name="chk_forecasts_wape"),
        Index("idx_forecasts_store_prod_date", "store_id", "product_id", "target_date"),
        Index("idx_forecasts_store_run", "store_id", "run_id"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    forecast_created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_qty: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    mae: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    rmse: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    wape: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)


class PurchaseOrder(Base):
    """Commande fournisseur en cours ou recommandée."""

    __tablename__ = "purchase_orders"
    __table_args__ = (
        UniqueConstraint("store_id", "order_reference", "product_id", name="uq_po_store_ref_product"),
        CheckConstraint("quantity_ordered > 0", name="chk_po_qty"),
        CheckConstraint("unit_cost >= 0", name="chk_po_unit_cost"),
        CheckConstraint("total_cost >= 0", name="chk_po_total_cost"),
        Index("idx_po_store_status_delivery", "store_id", "status", "expected_delivery_date"),
        Index("idx_po_product", "product_id"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    supplier_id: Mapped[int | None] = mapped_column(
        PK_BIGINT, ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    order_reference: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity_ordered: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", server_default="pending")
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_delivery_date: Mapped[date] = mapped_column(Date, nullable=False)
    source: Mapped[str] = mapped_column(String(30), nullable=False, default="manual", server_default="manual")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Alert(Base):
    """Alerte automatique de rupture, surstock ou point de commande."""

    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint("shortage_qty IS NULL OR shortage_qty >= 0", name="chk_alerts_shortage"),
        CheckConstraint("excess_qty IS NULL OR excess_qty >= 0", name="chk_alerts_excess"),
        CheckConstraint("immobilized_capital IS NULL OR immobilized_capital >= 0", name="chk_alerts_capital"),
        Index("idx_alerts_store_status", "store_id", "is_resolved", "severity"),
        Index("idx_alerts_product", "product_id"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    alert_type: Mapped[str] = mapped_column(String(30), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    estimated_stockout_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    shortage_qty: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    excess_qty: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    immobilized_capital: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Simulation(Base):
    """Scénario simulé (variations demande, délai, budget, coûts) et comparaison."""

    __tablename__ = "simulations"
    __table_args__ = (
        CheckConstraint("supplier_delay_days >= 0", name="chk_sim_delay"),
        CheckConstraint("horizon_days > 0", name="chk_sim_horizon"),
        Index("idx_simulations_store_created", "store_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    scenario_name: Mapped[str] = mapped_column(String(150), nullable=False)
    demand_change_pct: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    supplier_delay_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    budget_change_pct: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    cost_change_pct: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30, server_default="30")
    baseline_metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    simulated_metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class OptimizationResult(Base):
    """Décision optimale par produit issue d'une résolution PuLP + HiGHS."""

    __tablename__ = "optimization_results"
    __table_args__ = (
        UniqueConstraint("run_id", "product_id", name="uq_opt_run_product"),
        CheckConstraint("budget_limit >= 0", name="chk_opt_budget"),
        CheckConstraint("recommended_qty >= 0", name="chk_opt_qty"),
        CheckConstraint("allocated_cost >= 0", name="chk_opt_cost"),
        CheckConstraint("unmet_demand_qty >= 0", name="chk_opt_unmet"),
        Index("idx_opt_store_run", "store_id", "run_id"),
        Index("idx_opt_store_strategy", "store_id", "strategy"),
    )

    id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(PK_BIGINT, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    strategy: Mapped[str] = mapped_column(String(40), nullable=False)
    solver_name: Mapped[str] = mapped_column(String(30), nullable=False, default="HiGHS", server_default="HiGHS")
    solver_status: Mapped[str] = mapped_column(String(30), nullable=False)
    budget_limit: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    recommended_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    allocated_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    expected_margin: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    unmet_demand_qty: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
