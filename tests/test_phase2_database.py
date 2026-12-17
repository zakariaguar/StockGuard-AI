"""Tests automatisés de la Phase 2 : schéma SQL, ORM, connexion MySQL, CRUD, isolation et idempotence."""

from decimal import Decimal
import uuid

import pytest
from sqlalchemy import inspect, text

from src.database import (
    DEMO_STORE_CODE,
    Base,
    Inventory,
    Product,
    Store,
    StoreScopedRepository,
    check_connection,
    create_mysql_engine,
    create_session_factory,
    initialize_database,
    session_scope,
)
from src.utils.config import PROJECT_ROOT

EXPECTED_TABLES = {
    "users",
    "stores",
    "suppliers",
    "products",
    "imports",
    "sales",
    "inventory",
    "forecasts",
    "purchase_orders",
    "alerts",
    "simulations",
    "optimization_results",
}

STORE_SCOPED_TABLES = EXPECTED_TABLES - {"users", "stores"}


def _require_live_mysql():
    """Retourne un moteur MySQL actif ou échoue explicitement si `.env`/MySQL n'est pas configuré."""
    env_file = PROJECT_ROOT / ".env"
    if not env_file.exists():
        pytest.fail("Fichier .env absent : configurez d'abord .env localement pour tester MySQL.")
    engine = create_mysql_engine()
    ok, msg = check_connection(engine)
    if not ok:
        pytest.fail(msg)
    return engine


def test_orm_metadata_defines_all_12_tables_and_store_isolation() -> None:
    """Vérifie la cohérence des 12 modèles ORM et de la colonne `store_id`."""
    defined_tables = set(Base.metadata.tables.keys())
    assert defined_tables == EXPECTED_TABLES

    for table_name in STORE_SCOPED_TABLES:
        table = Base.metadata.tables[table_name]
        assert "store_id" in table.columns, f"`store_id` manquant sur {table_name}"
        fk_targets = {fk.target_fullname for fk in table.foreign_keys}
        assert "stores.id" in fk_targets, f"Clé étrangère vers `stores.id` manquante sur {table_name}"


def test_sql_scripts_exist_and_are_idempotent() -> None:
    """Vérifie la présence et le caractère idempotent des scripts SQL."""
    sql_dir = PROJECT_ROOT / "sql"
    db_sql = (sql_dir / "01_create_database.sql").read_text(encoding="utf-8")
    tables_sql = (sql_dir / "02_create_tables.sql").read_text(encoding="utf-8")
    seed_sql = (sql_dir / "03_seed_demo_store.sql").read_text(encoding="utf-8")

    assert "CREATE DATABASE IF NOT EXISTS stockguard_ai" in db_sql
    assert "DROP " not in tables_sql.upper()
    assert tables_sql.count("CREATE TABLE IF NOT EXISTS ") == 12
    assert "INSERT IGNORE INTO stores" in seed_sql


def test_mysql_live_connection_and_schema() -> None:
    """Vérifie la connexion MySQL réelle, les 12 tables, contraintes, index et magasin démo."""
    engine = _require_live_mysql()
    demo_store = initialize_database(engine)
    assert demo_store.code == DEMO_STORE_CODE
    assert demo_store.is_demo is True

    inspector = inspect(engine)
    db_tables = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(db_tables)

    for table_name in STORE_SCOPED_TABLES:
        fks = inspector.get_foreign_keys(table_name)
        assert any(fk["referred_table"] == "stores" for fk in fks), f"FK stores absente sur {table_name}"
        indexes = inspector.get_indexes(table_name)
        assert len(indexes) >= 1, f"Aucun index trouvé sur {table_name}"


def test_mysql_crud_operations() -> None:
    """Teste insertion, lecture, modification et suppression sur MySQL."""
    engine = _require_live_mysql()
    demo_store = initialize_database(engine)
    session_factory = create_session_factory(engine)
    sku_test = f"TEST-CRUD-{uuid.uuid4().hex[:8].upper()}"

    with session_scope(session_factory) as session:
        repo = StoreScopedRepository(session, demo_store.id)
        supplier = repo.create_supplier(
            code=f"SUP-{uuid.uuid4().hex[:6].upper()}",
            name="Fournisseur Test CRUD",
            lead_time_days=5,
        )
        created = repo.create_product(
            sku=sku_test,
            name="Produit Test CRUD",
            unit_price=Decimal("19.90"),
            purchase_cost=Decimal("9.50"),
            supplier_id=supplier.id,
            initial_stock=40,
        )
        created_id = created.id
        supplier_id = supplier.id

    try:
        with session_scope(session_factory) as session:
            repo = StoreScopedRepository(session, demo_store.id)
            fetched = repo.get_product_by_sku(sku_test)
            assert fetched is not None
            assert fetched.unit_price == Decimal("19.90")
            assert fetched.inventory_item is not None
            assert fetched.inventory_item.quantity_on_hand == 40

            updated = repo.update_product_price_and_stock(
                created_id, new_unit_price=Decimal("24.50"), new_stock=65
            )
            assert updated.unit_price == Decimal("24.50")

        with session_scope(session_factory) as session:
            repo = StoreScopedRepository(session, demo_store.id)
            recheck = repo.get_product_by_sku(sku_test)
            assert recheck is not None
            assert recheck.unit_price == Decimal("24.50")
            assert recheck.inventory_item is not None
            assert recheck.inventory_item.quantity_on_hand == 65

            deleted = repo.delete_product(created_id)
            assert deleted is True
            assert repo.get_product_by_sku(sku_test) is None
    finally:
        with session_scope(session_factory) as session:
            leftover = session.query(Product).filter(Product.sku == sku_test).one_or_none()
            if leftover is not None:
                session.delete(leftover)
            sup = session.get(type(supplier), supplier_id)
            if sup is not None:
                session.delete(sup)


def test_mysql_store_isolation() -> None:
    """Garantit l'isolation stricte des données entre deux magasins distincts."""
    engine = _require_live_mysql()
    initialize_database(engine)
    session_factory = create_session_factory(engine)
    tag = uuid.uuid4().hex[:6].upper()

    with session_scope(session_factory) as session:
        store_a = Store(code=f"TEST-A-{tag}", name="Magasin Test A", is_demo=False)
        store_b = Store(code=f"TEST-B-{tag}", name="Magasin Test B", is_demo=False)
        session.add_all([store_a, store_b])
        session.flush()
        id_a, id_b = store_a.id, store_b.id

    try:
        with session_scope(session_factory) as session:
            repo_a = StoreScopedRepository(session, id_a)
            repo_b = StoreScopedRepository(session, id_b)
            sup_b = repo_b.create_supplier(code=f"SUPB-{tag}", name="Fournisseur B")
            prod_a = repo_a.create_product(
                sku=f"SKU-SHARED-{tag}",
                name="Produit Magasin A",
                unit_price=Decimal("10.00"),
                purchase_cost=Decimal("5.00"),
                initial_stock=10,
            )
            prod_b = repo_b.create_product(
                sku=f"SKU-SHARED-{tag}",
                name="Produit Magasin B",
                unit_price=Decimal("20.00"),
                purchase_cost=Decimal("10.00"),
                supplier_id=sup_b.id,
                initial_stock=20,
            )
            prod_a_id, prod_b_id, sup_b_id = prod_a.id, prod_b.id, sup_b.id

        with session_scope(session_factory) as session:
            repo_a = StoreScopedRepository(session, id_a)
            items_a = repo_a.list_products()
            assert [p.id for p in items_a] == [prod_a_id]
            assert repo_a.delete_product(prod_b_id) is False
            with pytest.raises(ValueError):
                repo_a.update_product_price_and_stock(prod_b_id, new_stock=99)
            with pytest.raises(ValueError):
                repo_a.create_product(
                    sku=f"SKU-CROSS-{tag}",
                    name="Cross Store Invalid",
                    unit_price=Decimal("12.00"),
                    purchase_cost=Decimal("6.00"),
                    supplier_id=sup_b_id,
                )
    finally:
        with session_scope(session_factory) as session:
            for sid in (id_a, id_b):
                st = session.get(Store, sid)
                if st is not None:
                    session.delete(st)


def test_mysql_reinit_scripts_preserve_existing_data() -> None:
    """Vérifie que la réexécution des scripts SQL et de `initialize_database` ne supprime aucune donnée."""
    engine = _require_live_mysql()
    demo_store = initialize_database(engine)
    session_factory = create_session_factory(engine)
    sku_keep = f"TEST-KEEP-{uuid.uuid4().hex[:8].upper()}"

    with session_scope(session_factory) as session:
        repo = StoreScopedRepository(session, demo_store.id)
        kept = repo.create_product(
            sku=sku_keep,
            name="Produit Persistant Réinit",
            unit_price=Decimal("15.00"),
            purchase_cost=Decimal("7.50"),
            initial_stock=12,
        )
        kept_id = kept.id

    try:
        # Réexécution d'initialize_database() et du script SQL de création + seed
        initialize_database(engine)
        tables_sql = (PROJECT_ROOT / "sql" / "02_create_tables.sql").read_text(encoding="utf-8")
        seed_sql = (PROJECT_ROOT / "sql" / "03_seed_demo_store.sql").read_text(encoding="utf-8")
        raw_conn = engine.raw_connection()
        try:
            with raw_conn.cursor() as cur:
                for raw_stmt in (tables_sql + "\n" + seed_sql).split(";"):
                    stmt = "\n".join(
                        line for line in raw_stmt.splitlines() if not line.strip().startswith("--")
                    ).strip()
                    if stmt and not stmt.upper().startswith("USE "):
                        cur.execute(stmt)
            raw_conn.commit()
        finally:
            raw_conn.close()

        with session_scope(session_factory) as session:
            repo = StoreScopedRepository(session, demo_store.id)
            still_here = repo.get_product_by_sku(sku_keep)
            assert still_here is not None
            assert still_here.id == kept_id
            inv = session.query(Inventory).filter(Inventory.product_id == kept_id).one()
            assert inv.quantity_on_hand == 12
    finally:
        with session_scope(session_factory) as session:
            repo = StoreScopedRepository(session, demo_store.id)
            repo.delete_product(kept_id)
