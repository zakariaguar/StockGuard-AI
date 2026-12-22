"""Tests automatisés de la Phase 3 : pipeline UCI, modèles CSV, importateur F1, transactions et isolation."""

from datetime import date
from io import BytesIO
from pathlib import Path
import uuid

import pandas as pd
import pytest
from sqlalchemy import func, select

from src.database import (
    DEMO_STORE_CODE,
    ImportRecord,
    Inventory,
    Product,
    PurchaseOrder,
    Sale,
    Store,
    Supplier,
    create_session_factory,
    initialize_database,
    session_scope,
)
from src.preprocessing import (
    IMPORT_SCHEMAS,
    aggregate_daily_sales,
    build_product_daily_series,
    clean_uci_transactions,
    commit_import_to_mysql,
    generate_empty_template_csv_bytes,
    load_demo_uci_into_mysql,
    read_tabular_file,
    validate_and_clean_dataframe,
)
from src.utils.config import get_app_paths


def test_csv_templates_exist_and_are_empty_headers() -> None:
    """Vérifie les 5 modèles CSV téléchargeables et leur présence dans `data/templates/`."""
    templates_dir = get_app_paths().data_templates
    assert len(IMPORT_SCHEMAS) == 5
    for import_type, schema in IMPORT_SCHEMAS.items():
        raw = generate_empty_template_csv_bytes(import_type)
        lines = raw.decode("utf-8").splitlines()
        assert len(lines) == 1
        assert lines[0].split(",") == list(schema.all_columns)
        disk_file = templates_dir / schema.template_filename
        assert disk_file.is_file()


def test_read_csv_and_excel_files(tmp_path: Path) -> None:
    """Teste la lecture CSV (séparateur `;` et `,`) ainsi que Excel `.xlsx`."""
    csv_bytes = "sku;name;unit_price;purchase_cost\nSKU1;Produit Café;12.50;6.00\n".encode("utf-8")
    df_csv, fmt_csv = read_tabular_file(csv_bytes, filename="test.csv")
    assert fmt_csv == "csv"
    assert len(df_csv) == 1
    assert df_csv.iloc[0]["sku"] == "SKU1"

    xlsx_path = tmp_path / "test_products.xlsx"
    df_src = pd.DataFrame(
        [{"sku": "SKU2", "name": "Produit B", "unit_price": 20.0, "purchase_cost": 10.0}]
    )
    df_src.to_excel(xlsx_path, index=False, engine="openpyxl")
    df_xlsx, fmt_xlsx = read_tabular_file(xlsx_path)
    assert fmt_xlsx == "xlsx"
    assert len(df_xlsx) == 1
    assert df_xlsx.iloc[0]["sku"] == "SKU2"


def test_validation_missing_columns_invalid_values_and_duplicates() -> None:
    """Teste détection de colonnes manquantes, erreurs de types/contraintes et doublons."""
    df_missing = pd.DataFrame([{"sku": "A1", "name": "Sans prix"}])
    res_missing = validate_and_clean_dataframe(df_missing, "products")
    assert res_missing.missing_columns == ["unit_price", "purchase_cost"]
    assert res_missing.is_ready_to_commit is False

    df_mixed = pd.DataFrame(
        [
            {"sku": "A1", "name": "Valide 1", "unit_price": 15.0, "purchase_cost": 7.0, "priority_level": 5},
            {"sku": "A1", "name": "Doublon A1", "unit_price": 16.0, "purchase_cost": 8.0, "priority_level": 3},
            {"sku": "A2", "name": "Prix négatif", "unit_price": -5.0, "purchase_cost": 2.0, "priority_level": 2},
            {"sku": "A3", "name": "Priorité invalide", "unit_price": 10.0, "purchase_cost": 4.0, "priority_level": 9},
        ]
    )
    res_mixed = validate_and_clean_dataframe(df_mixed, "products")
    assert res_mixed.rows_total == 4
    assert res_mixed.rows_valid == 1
    assert res_mixed.duplicates_removed == 1
    assert len(res_mixed.errors) == 2
    assert res_mixed.cleaned_df.iloc[0]["sku"] == "A1"

    # Dates inversées sur commandes en cours
    df_po = pd.DataFrame(
        [
            {
                "order_reference": "PO-1",
                "sku": "A1",
                "quantity_ordered": 10,
                "unit_cost": 5.0,
                "order_date": "2026-05-10",
                "expected_delivery_date": "2026-05-05",
            }
        ]
    )
    res_po = validate_and_clean_dataframe(df_po, "purchase_orders")
    assert res_po.rows_valid == 0
    assert len(res_po.errors) == 1


def test_uci_cleaning_cancellations_duplicates_and_calendar_distinction() -> None:
    """Teste séparation annulations/retours, doublons inter-feuilles et distinction jours ouverts/fermés."""
    df_raw = pd.DataFrame(
        [
            # Vente valide jour 1
            {"Invoice": "500001", "StockCode": "10001", "Description": "MUG BLEU", "Quantity": 3, "InvoiceDate": "2010-12-01 09:00:00", "Price": 2.50, "Customer ID": None, "Country": "UK", "__sheet__": "Year 2009-2010"},
            # Chevauchement exact sur la 2e feuille -> doit être dédupliqué
            {"Invoice": "500001", "StockCode": "10001", "Description": "MUG BLEU", "Quantity": 3, "InvoiceDate": "2010-12-01 09:00:00", "Price": 2.50, "Customer ID": None, "Country": "UK", "__sheet__": "Year 2010-2011"},
            # Doublon exact intra-feuille -> retiré
            {"Invoice": "500001", "StockCode": "10001", "Description": "MUG BLEU", "Quantity": 3, "InvoiceDate": "2010-12-01 09:00:00", "Price": 2.50, "Customer ID": None, "Country": "UK", "__sheet__": "Year 2009-2010"},
            # Autre produit vendu le jour 2 (magasin ouvert ce jour-là, mais 10001 a 0 vente)
            {"Invoice": "500002", "StockCode": "10002", "Description": "BOL BLANC", "Quantity": 4, "InvoiceDate": "2010-12-02 10:00:00", "Price": 3.00, "Customer ID": 12345.0, "Country": "UK", "__sheet__": "Year 2010-2011"},
            # Vente 10001 le jour 4 (jour 3 = aucune vente dans tout le magasin -> jour fermé / sans données)
            {"Invoice": "500003", "StockCode": "10001", "Description": None, "Quantity": 2, "InvoiceDate": "2010-12-04 11:00:00", "Price": 2.50, "Customer ID": 12345.0, "Country": "UK", "__sheet__": "Year 2010-2011"},
            # Annulation C...
            {"Invoice": "C500001", "StockCode": "10001", "Description": "MUG BLEU", "Quantity": -1, "InvoiceDate": "2010-12-04 12:00:00", "Price": 2.50, "Customer ID": 12345.0, "Country": "UK", "__sheet__": "Year 2010-2011"},
            # Quantité négative sans préfixe C
            {"Invoice": "500004", "StockCode": "10001", "Description": "MUG BLEU", "Quantity": -2, "InvoiceDate": "2010-12-04 13:00:00", "Price": 2.50, "Customer ID": None, "Country": "UK", "__sheet__": "Year 2010-2011"},
            # Code non produit POST
            {"Invoice": "500005", "StockCode": "POST", "Description": "POSTAGE", "Quantity": 1, "InvoiceDate": "2010-12-04 14:00:00", "Price": 15.00, "Customer ID": 12345.0, "Country": "UK", "__sheet__": "Year 2010-2011"},
            # Prix nul invalide
            {"Invoice": "500006", "StockCode": "10001", "Description": "MUG BLEU", "Quantity": 5, "InvoiceDate": "2010-12-04 15:00:00", "Price": 0.0, "Customer ID": None, "Country": "UK", "__sheet__": "Year 2010-2011"},
        ]
    )

    df_valid, df_returns, report = clean_uci_transactions(df_raw)
    assert report.sheet_overlap_duplicates_removed == 1
    assert report.within_sheet_exact_duplicates_removed == 1
    assert report.cancellations_rows == 1
    assert report.non_cancel_negative_or_zero_qty_rows == 1
    assert report.non_product_code_rows == 1
    assert report.invalid_price_rows == 1
    assert report.missing_description_imputed == 1
    assert len(df_valid) == 3
    assert len(df_returns) == 2

    daily, cal = aggregate_daily_sales(df_valid)
    assert cal["store_open_days"] == 3  # déc 1, 2, 4
    assert cal["calendar_total_days"] == 4  # déc 1..4
    assert cal["store_closed_days"] == 1  # déc 3

    open_dates = pd.DatetimeIndex(sorted(pd.to_datetime(daily["sale_date"]).unique()))
    series_10001 = build_product_daily_series(daily, open_dates, "10001")
    statuses = dict(zip(series_10001["sale_date"].dt.strftime("%Y-%m-%d"), series_10001["day_status"]))
    qtys = dict(zip(series_10001["sale_date"].dt.strftime("%Y-%m-%d"), series_10001["quantity_sold"]))
    assert statuses["2010-12-01"] == "observed_sale" and qtys["2010-12-01"] == 3.0
    assert statuses["2010-12-02"] == "zero_sale_open_day" and qtys["2010-12-02"] == 0.0
    assert statuses["2010-12-03"] == "store_closed_no_data" and pd.isna(qtys["2010-12-03"])
    assert statuses["2010-12-04"] == "observed_sale" and qtys["2010-12-04"] == 2.0


@pytest.mark.mysql
def test_mysql_import_reimport_rollback_and_store_isolation(mysql_engine) -> None:
    """Teste enregistrement MySQL F1, réimportation idempotente, rollback sur erreur et isolation store_id."""
    engine = mysql_engine
    initialize_database(engine)
    session_factory = create_session_factory(engine)
    tag = uuid.uuid4().hex[:6].upper()

    with session_scope(session_factory) as session:
        store_a = Store(code=f"IMP-A-{tag}", name="Magasin Import A", is_demo=False)
        store_b = Store(code=f"IMP-B-{tag}", name="Magasin Import B", is_demo=False)
        session.add_all([store_a, store_b])
        session.flush()
        id_a, id_b = store_a.id, store_b.id

    try:
        # 1. Import fournisseurs + produits dans Magasin A
        sup_df = pd.DataFrame([{"code": f"SUP-{tag}", "name": "Fournisseur Test", "lead_time_days": 4}])
        val_sup = validate_and_clean_dataframe(sup_df, "suppliers")
        res_sup = commit_import_to_mysql(session_factory, id_a, val_sup, "suppliers.csv", "csv")
        assert res_sup.inserted_count == 1

        prod_df = pd.DataFrame(
            [
                {
                    "sku": f"SKU-{tag}",
                    "name": "Article Test Import",
                    "unit_price": 25.0,
                    "purchase_cost": 12.0,
                    "supplier_code": f"SUP-{tag}",
                    "priority_level": 4,
                }
            ]
        )
        val_prod = validate_and_clean_dataframe(prod_df, "products")
        res_prod1 = commit_import_to_mysql(session_factory, id_a, val_prod, "products.csv", "csv")
        assert res_prod1.inserted_count == 1 and res_prod1.updated_count == 0

        # 2. Réimportation du même fichier -> mise à jour sans duplication
        res_prod2 = commit_import_to_mysql(session_factory, id_a, val_prod, "products.csv", "csv")
        assert res_prod2.inserted_count == 0 and res_prod2.updated_count == 1

        with session_scope(session_factory) as session:
            count_a = session.execute(select(func.count(Product.id)).where(Product.store_id == id_a)).scalar_one()
            count_b = session.execute(select(func.count(Product.id)).where(Product.store_id == id_b)).scalar_one()
            assert count_a == 1
            assert count_b == 0  # Isolation stricte vérifiée

        # 3. Transaction rollback complet en cas d'erreur sur une ligne ultérieure
        bad_batch = pd.DataFrame(
            [
                {"sku": f"ROLLBACK-OK-{tag}", "name": "Ne doit pas persister", "unit_price": 10.0, "purchase_cost": 5.0},
                {
                    "sku": f"ROLLBACK-BAD-{tag}",
                    "name": "Fournisseur inconnu",
                    "unit_price": 10.0,
                    "purchase_cost": 5.0,
                    "supplier_code": "FOURNISSEUR_INEXISTANT",
                },
            ]
        )
        val_bad = validate_and_clean_dataframe(bad_batch, "products")
        with pytest.raises(ValueError):
            commit_import_to_mysql(session_factory, id_a, val_bad, "bad_batch.csv", "csv")

        with session_scope(session_factory) as session:
            leaked = session.execute(
                select(Product).where(Product.store_id == id_a, Product.sku == f"ROLLBACK-OK-{tag}")
            ).scalar_one_or_none()
            assert leaked is None
            failed_import_rec = session.execute(
                select(ImportRecord).where(ImportRecord.store_id == id_a, ImportRecord.filename == "bad_batch.csv")
            ).scalar_one_or_none()
            assert failed_import_rec is None

        # 4. Import stocks, ventes et commandes en cours + isolation sur Store B
        inv_val = validate_and_clean_dataframe(
            pd.DataFrame([{"sku": f"SKU-{tag}", "quantity_on_hand": 30}]), "inventory"
        )
        commit_import_to_mysql(session_factory, id_a, inv_val, "inv.csv", "csv")

        sales_val = validate_and_clean_dataframe(
            pd.DataFrame([{"sku": f"SKU-{tag}", "sale_date": "2026-06-01", "quantity_sold": 5, "revenue": 125.0}]),
            "sales",
        )
        commit_import_to_mysql(session_factory, id_a, sales_val, "sales.csv", "csv")

        # Tenter d'importer des ventes sur Store B avec un SKU qui n'existe que dans Store A -> doit échouer
        with pytest.raises(ValueError):
            commit_import_to_mysql(session_factory, id_b, sales_val, "sales_b.csv", "csv")
    finally:
        with session_scope(session_factory) as session:
            for sid in (id_a, id_b):
                st = session.get(Store, sid)
                if st is not None:
                    session.delete(st)


@pytest.mark.mysql
def test_load_demo_uci_into_mysql_idempotent(mysql_engine) -> None:
    """Vérifie le chargement du jeu démo UCI (35 produits) dans `DEMO-STORE-01` sans duplication."""
    pdir = get_app_paths().data_processed
    if not (pdir / "uci_demo_products.parquet").exists():
        pytest.fail("Données préparées UCI absentes dans data/processed/.")

    engine = mysql_engine
    demo_store = initialize_database(engine)
    # Run both reloads in savepoints so an existing UCI demo stays byte-for-byte intact.
    from sqlalchemy.orm import sessionmaker
    with engine.connect() as conn:
        transaction = conn.begin()
        session_factory = sessionmaker(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint")
        try:
            res1 = load_demo_uci_into_mysql(session_factory, demo_store.id, processed_dir=pdir)
            res2 = load_demo_uci_into_mysql(session_factory, demo_store.id, processed_dir=pdir)

            assert res1["products_total"] == 35
            assert res2["products_total"] == 35

            with session_scope(session_factory) as session:
                n_prod = session.execute(
                    select(func.count(Product.id)).where(Product.store_id == demo_store.id)
                ).scalar_one()
                n_sup = session.execute(
                    select(func.count(Supplier.id)).where(Supplier.store_id == demo_store.id)
                ).scalar_one()
                n_inv = session.execute(
                    select(func.count(Inventory.id)).where(Inventory.store_id == demo_store.id)
                ).scalar_one()
                n_sales = session.execute(
                    select(func.count(Sale.id)).where(Sale.store_id == demo_store.id)
                ).scalar_one()
                n_po = session.execute(
                    select(func.count(PurchaseOrder.id)).where(PurchaseOrder.store_id == demo_store.id)
                ).scalar_one()
                assert n_prod == 35
                assert n_sup == 3
                assert n_inv == 35
                assert n_sales == 19630
                assert n_po == 7

        finally:
            transaction.rollback()
