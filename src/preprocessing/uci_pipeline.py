"""Pipeline EDA, nettoyage, agrégation journalière et préparation démo pour UCI Online Retail II."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

NON_PRODUCT_STOCK_CODES: frozenset[str] = frozenset(
    {
        "POST",
        "DOT",
        "M",
        "BANK CHARGES",
        "AMAZONFEE",
        "B",
        "D",
        "S",
        "ADJUST",
        "ADJUST2",
        "CRUK",
        "C2",
        "TEST001",
        "TEST002",
        "PADS",
        "GIFT_0001_10",
        "GIFT_0001_20",
        "GIFT_0001_30",
        "GIFT_0001_40",
        "GIFT_0001_50",
    }
)

RAW_TRANSACTION_COLUMNS: tuple[str, ...] = (
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country",
)


@dataclass(frozen=True)
class CleaningReport:
    """Rapport quantitatif détaillé des opérations de nettoyage UCI."""

    raw_rows: int
    sheet_overlap_duplicates_removed: int
    within_sheet_exact_duplicates_removed: int
    cancellations_rows: int
    non_cancel_negative_or_zero_qty_rows: int
    invalid_price_rows: int
    non_product_code_rows: int
    missing_description_imputed: int
    missing_description_dropped: int
    valid_sales_rows: int
    returns_cancellations_rows: int
    distinct_valid_products: int
    date_min: str
    date_max: str
    daily_aggregated_rows: int
    store_open_days: int
    calendar_total_days: int
    store_closed_days: int

    def to_dict(self) -> dict[str, Any]:
        """Convertit le rapport en dictionnaire sérialisable JSON."""
        return asdict(self)


def load_uci_excel(excel_path: Path) -> pd.DataFrame:
    """Charge toutes les feuilles du classeur Excel UCI Online Retail II."""
    sheets_dict = pd.read_excel(excel_path, sheet_name=None, engine="openpyxl")
    frames: list[pd.DataFrame] = []
    for sheet_name, frame in sheets_dict.items():
        part = frame.copy()
        part["__sheet__"] = str(sheet_name)
        frames.append(part)
    return pd.concat(frames, ignore_index=True)


def compute_eda_summary(df_raw: pd.DataFrame) -> dict[str, Any]:
    """Calcule les statistiques exploratoires réelles sur le dataset brut."""
    df = df_raw.copy()
    inv_str = df["Invoice"].astype(str).str.strip()
    stock_str = df["StockCode"].astype(str).str.strip().str.upper()
    dates = pd.to_datetime(df["InvoiceDate"], errors="coerce")
    qty = pd.to_numeric(df["Quantity"], errors="coerce")
    price = pd.to_numeric(df["Price"], errors="coerce")

    is_cancel = inv_str.str.upper().str.startswith("C")
    cols_no_sheet = [c for c in RAW_TRANSACTION_COLUMNS if c in df.columns]

    exact_dup_all = int(df.duplicated(subset=cols_no_sheet).sum()) if cols_no_sheet else 0
    within_sheet_dup = (
        int(df.groupby("__sheet__", dropna=False).apply(lambda g: g.duplicated(subset=cols_no_sheet).sum()).sum())
        if "__sheet__" in df.columns and cols_no_sheet
        else exact_dup_all
    )

    valid_mask = (~is_cancel) & (qty > 0) & (price > 0)
    valid_qty = qty[valid_mask]
    valid_price = price[valid_mask]
    valid_rev = valid_qty * valid_price

    return {
        "total_rows": int(len(df)),
        "distinct_stock_codes": int(stock_str.nunique()),
        "distinct_descriptions": int(df["Description"].dropna().astype(str).str.strip().nunique()),
        "distinct_invoices": int(inv_str.nunique()),
        "date_min": str(dates.min()),
        "date_max": str(dates.max()),
        "dtypes": {str(col): str(dtype) for col, dtype in df.dtypes.items() if col != "__sheet__"},
        "missing_values": {
            str(col): int(df[col].isna().sum()) for col in df.columns if col != "__sheet__"
        },
        "exact_duplicates_combined": exact_dup_all,
        "exact_duplicates_within_sheet": within_sheet_dup,
        "overlap_duplicates_between_sheets": max(0, exact_dup_all - within_sheet_dup),
        "cancellations_count": int(is_cancel.sum()),
        "negative_or_zero_qty_count": int((qty <= 0).sum()),
        "negative_qty_non_cancel_count": int(((qty <= 0) & (~is_cancel)).sum()),
        "invalid_price_count": int((price <= 0).sum()),
        "non_product_code_count": int(stock_str.isin(NON_PRODUCT_STOCK_CODES).sum()),
        "sales_distribution": {
            "quantity": {str(k): float(v) for k, v in valid_qty.quantile([0, 0.25, 0.5, 0.75, 0.95, 0.99, 1.0]).items()},
            "price": {str(k): float(v) for k, v in valid_price.quantile([0, 0.25, 0.5, 0.75, 0.95, 0.99, 1.0]).items()},
            "revenue": {str(k): float(v) for k, v in valid_rev.quantile([0, 0.25, 0.5, 0.75, 0.95, 0.99, 1.0]).items()},
        },
    }


def clean_uci_transactions(df_raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, CleaningReport]:
    """Nettoie les transactions UCI et sépare ventes valides et retours/annulations."""
    df = df_raw.copy()
    raw_rows = len(df)

    df["Invoice"] = df["Invoice"].astype(str).str.strip()
    df["StockCode"] = df["StockCode"].astype(str).str.strip().str.upper()
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"], errors="coerce")
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
    df["Price"] = pd.to_numeric(df["Price"], errors="coerce")
    df["Description"] = df["Description"].where(df["Description"].isna(), df["Description"].astype(str).str.strip())

    # 1. Suppression d'abord du chevauchement entre les deux feuilles Excel (1-9 déc. 2010),
    #    puis des doublons exacts intra-feuille.
    dedup_cols = [c for c in RAW_TRANSACTION_COLUMNS if c in df.columns]
    overlap_removed = 0
    if "__sheet__" in df.columns:
        before_overlap = len(df)
        within_dup_mask = df.duplicated(subset=["__sheet__", *dedup_cols], keep="first")
        # Conserve la première occurrence entre feuilles différentes sur la période commune
        cross_sheet_dup = df.duplicated(subset=dedup_cols, keep="first") & (~within_dup_mask)
        df = df.loc[~cross_sheet_dup].copy()
        overlap_removed = before_overlap - len(df)

    before_within = len(df)
    df = df.drop_duplicates(subset=dedup_cols, keep="first").copy()
    within_removed = before_within - len(df)

    # 2. Imputation des descriptions manquantes à partir du libellé le plus fréquent par StockCode
    missing_desc_before = int(df["Description"].isna().sum())
    desc_map = (
        df.dropna(subset=["Description"])
        .groupby("StockCode")["Description"]
        .agg(lambda s: s.mode().iloc[0] if not s.mode().empty else s.iloc[0])
    )
    df["Description"] = df["Description"].fillna(df["StockCode"].map(desc_map))
    missing_desc_after = int(df["Description"].isna().sum())
    missing_desc_imputed = missing_desc_before - missing_desc_after

    # 3. Identification des annulations (Invoice 'C...'), quantités <= 0, prix <= 0 et codes non-produits
    is_cancel = df["Invoice"].str.upper().str.startswith("C")
    is_bad_qty = df["Quantity"].isna() | (df["Quantity"] <= 0)
    is_bad_price = df["Price"].isna() | (df["Price"] <= 0)
    is_non_product = df["StockCode"].isin(NON_PRODUCT_STOCK_CODES) | (df["StockCode"] == "") | df["InvoiceDate"].isna()

    returns_mask = is_cancel | ((~is_cancel) & is_bad_qty)
    df_returns = df.loc[returns_mask].copy()

    valid_mask = (~returns_mask) & (~is_bad_price) & (~is_non_product) & df["Description"].notna()
    df_valid = df.loc[valid_mask].copy()
    df_valid["Quantity"] = df_valid["Quantity"].astype(int)
    df_valid["Price"] = df_valid["Price"].astype(float)
    df_valid["Revenue"] = (df_valid["Quantity"] * df_valid["Price"]).round(2)
    df_valid["SaleDate"] = df_valid["InvoiceDate"].dt.date

    # Calcul des compteurs de rejet sur données dédupliquées
    cancellations_rows = int(is_cancel.sum())
    non_cancel_bad_qty = int(((~is_cancel) & is_bad_qty).sum())
    invalid_price_rows = int(((~returns_mask) & is_bad_price).sum())
    non_product_rows = int(((~returns_mask) & (~is_bad_price) & is_non_product).sum())
    missing_desc_dropped = int(((~returns_mask) & (~is_bad_price) & (~is_non_product) & df["Description"].isna()).sum())

    daily_df, calendar_stats = aggregate_daily_sales(df_valid)

    report = CleaningReport(
        raw_rows=raw_rows,
        sheet_overlap_duplicates_removed=overlap_removed,
        within_sheet_exact_duplicates_removed=within_removed,
        cancellations_rows=cancellations_rows,
        non_cancel_negative_or_zero_qty_rows=non_cancel_bad_qty,
        invalid_price_rows=invalid_price_rows,
        non_product_code_rows=non_product_rows,
        missing_description_imputed=missing_desc_imputed,
        missing_description_dropped=missing_desc_dropped,
        valid_sales_rows=len(df_valid),
        returns_cancellations_rows=len(df_returns),
        distinct_valid_products=int(df_valid["StockCode"].nunique()),
        date_min=str(df_valid["SaleDate"].min()) if not df_valid.empty else "",
        date_max=str(df_valid["SaleDate"].max()) if not df_valid.empty else "",
        daily_aggregated_rows=len(daily_df),
        store_open_days=calendar_stats["store_open_days"],
        calendar_total_days=calendar_stats["calendar_total_days"],
        store_closed_days=calendar_stats["store_closed_days"],
    )
    return df_valid, df_returns, report


def aggregate_daily_sales(
    df_valid: pd.DataFrame, selected_skus: list[str] | None = None
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Agrège les ventes par produit et jour, et distingue jours sans vente vs jours fermés."""
    if df_valid.empty:
        empty = pd.DataFrame(columns=["sku", "name", "sale_date", "quantity_sold", "revenue", "avg_unit_price"])
        return empty, {"store_open_days": 0, "calendar_total_days": 0, "store_closed_days": 0}

    open_dates = pd.DatetimeIndex(sorted(pd.to_datetime(df_valid["SaleDate"]).unique()))
    full_span = pd.date_range(open_dates.min(), open_dates.max(), freq="D")

    work = df_valid if selected_skus is None else df_valid[df_valid["StockCode"].isin(selected_skus)]
    if work.empty:
        empty = pd.DataFrame(columns=["sku", "name", "sale_date", "quantity_sold", "revenue", "avg_unit_price"])
        return empty, {
            "store_open_days": len(open_dates),
            "calendar_total_days": len(full_span),
            "store_closed_days": len(full_span) - len(open_dates),
        }

    # Nom canonique par StockCode (le plus fréquent)
    sku_names = work.groupby("StockCode")["Description"].agg(
        lambda s: s.mode().iloc[0] if not s.mode().empty else s.iloc[0]
    )

    agg = (
        work.groupby(["StockCode", "SaleDate"], as_index=False)
        .agg(quantity_sold=("Quantity", "sum"), revenue=("Revenue", "sum"))
        .rename(columns={"StockCode": "sku", "SaleDate": "sale_date"})
    )
    agg["revenue"] = agg["revenue"].round(2)
    agg["avg_unit_price"] = (agg["revenue"] / agg["quantity_sold"]).round(2)
    agg["name"] = agg["sku"].map(sku_names)
    agg = agg[["sku", "name", "sale_date", "quantity_sold", "revenue", "avg_unit_price"]].sort_values(
        ["sku", "sale_date"]
    )
    return agg.reset_index(drop=True), {
        "store_open_days": len(open_dates),
        "calendar_total_days": len(full_span),
        "store_closed_days": len(full_span) - len(open_dates),
    }


def build_product_daily_series(
    daily_sales: pd.DataFrame, open_store_dates: pd.DatetimeIndex, sku: str
) -> pd.DataFrame:
    """Construit la série temporelle d'un produit en distinguant jours à 0 vente et jours fermés.

    Seuls les jours d'ouverture du magasin (`open_store_dates`) postérieurs à la première vente
    du produit reçoivent `quantity_sold = 0` (`day_status = 'zero_sale_open_day'`). Les jours où le
    magasin n'a aucune transaction (`day_status = 'store_closed_no_data'`) sont conservés comme
    périodes sans données disponibles (`quantity_sold = NaN`).
    """
    sku_df = daily_sales[daily_sales["sku"] == sku].copy()
    if sku_df.empty:
        return pd.DataFrame(columns=["sale_date", "quantity_sold", "revenue", "day_status"])

    sku_df["sale_date"] = pd.to_datetime(sku_df["sale_date"])
    first_sale = sku_df["sale_date"].min()
    last_open = open_store_dates.max()

    full_dates = pd.date_range(first_sale, last_open, freq="D")
    series = pd.DataFrame({"sale_date": full_dates})
    series = series.merge(sku_df[["sale_date", "quantity_sold", "revenue"]], on="sale_date", how="left")

    open_set = set(open_store_dates)
    is_open = series["sale_date"].isin(open_set)
    has_sale = series["quantity_sold"].notna()

    series["day_status"] = np.where(
        has_sale,
        "observed_sale",
        np.where(is_open, "zero_sale_open_day", "store_closed_no_data"),
    )
    series.loc[is_open & (~has_sale), ["quantity_sold", "revenue"]] = 0.0
    return series


def select_demo_products(
    df_valid: pd.DataFrame, target_count: int = 35, min_active_days: int = 120
) -> pd.DataFrame:
    """Sélectionne entre 20 et 50 produits ayant un historique riche et régulier."""
    if not (20 <= target_count <= 50):
        raise ValueError("target_count doit être compris entre 20 et 50.")

    stats = (
        df_valid.groupby("StockCode", as_index=False)
        .agg(
            name=("Description", lambda s: s.mode().iloc[0] if not s.mode().empty else s.iloc[0]),
            active_days=("SaleDate", "nunique"),
            total_qty=("Quantity", "sum"),
            total_revenue=("Revenue", "sum"),
            median_price=("Price", "median"),
            first_date=("SaleDate", "min"),
            last_date=("SaleDate", "max"),
        )
        .rename(columns={"StockCode": "sku"})
    )
    # Exclut les produits à prix extrêmes ou à historique trop court
    candidates = stats[
        (stats["active_days"] >= min_active_days)
        & (stats["median_price"] >= 0.5)
        & (stats["median_price"] <= 100.0)
        & (stats["total_qty"] >= 200)
    ].copy()
    if len(candidates) < 20:
        candidates = stats.sort_values(["active_days", "total_qty"], ascending=False)

    candidates = candidates.sort_values(["active_days", "total_revenue"], ascending=[False, False]).head(target_count)
    return candidates.reset_index(drop=True)


def generate_demo_parameters(
    selected_products: pd.DataFrame, daily_sales: pd.DataFrame, seed: int = 42
) -> dict[str, pd.DataFrame]:
    """Génère de façon reproductible les paramètres absents d'UCI pour le mode démonstration.

    Toutes les lignes générées portent `is_demo_generated = True` afin de ne jamais être
    confondues avec des données réelles d'UCI Online Retail II.
    """
    rng = np.random.default_rng(seed)

    suppliers = pd.DataFrame(
        [
            {"code": "DEMO-SUP-01", "name": "Grossiste Nord Europe (Démo)", "lead_time_days": 4, "min_order_amount": 150.0, "is_demo_generated": True},
            {"code": "DEMO-SUP-02", "name": "Maison Logistique Lyon (Démo)", "lead_time_days": 7, "min_order_amount": 250.0, "is_demo_generated": True},
            {"code": "DEMO-SUP-03", "name": "Atelier Distribution Sud (Démo)", "lead_time_days": 10, "min_order_amount": 300.0, "is_demo_generated": True},
        ]
    )

    avg_daily = (
        daily_sales.groupby("sku", as_index=False)["quantity_sold"]
        .mean()
        .rename(columns={"quantity_sold": "mean_daily_qty"})
    )
    merged = selected_products.merge(avg_daily, on="sku", how="left")
    merged["mean_daily_qty"] = merged["mean_daily_qty"].fillna(5.0)

    product_rows: list[dict[str, Any]] = []
    inventory_rows: list[dict[str, Any]] = []
    po_rows: list[dict[str, Any]] = []

    ref_date = pd.to_datetime(daily_sales["sale_date"]).max().date()

    for idx, row in merged.iterrows():
        unit_price = round(float(row["median_price"]), 2)
        margin_ratio = float(rng.uniform(0.42, 0.65))
        purchase_cost = round(max(0.10, unit_price * margin_ratio), 2)
        sup_idx = int(idx % len(suppliers))
        sup_code = str(suppliers.iloc[sup_idx]["code"])
        lead_time = int(suppliers.iloc[sup_idx]["lead_time_days"])
        daily_rate = max(1.0, float(row["mean_daily_qty"]))

        safety_stock = int(max(5, round(daily_rate * max(2, lead_time * 0.5))))
        # Varie les situations (risque rupture, normal, surstock) pour démonstration réaliste
        regime = idx % 4
        if regime == 0:
            stock_days = float(rng.uniform(1.5, 4.0))  # Risque de rupture
        elif regime == 3:
            stock_days = float(rng.uniform(65.0, 95.0))  # Surstock
        else:
            stock_days = float(rng.uniform(10.0, 25.0))  # Situation normale

        initial_stock = int(max(0, round(daily_rate * stock_days)))
        priority = int(5 - (idx % 5))  # De 5 (essentiel) à 1

        product_rows.append(
            {
                "sku": str(row["sku"]),
                "name": str(row["name"])[:255],
                "category": "Démo UCI Retail",
                "supplier_code": sup_code,
                "unit_price": unit_price,
                "purchase_cost": purchase_cost,
                "lead_time_days": lead_time,
                "safety_stock": safety_stock,
                "min_order_qty": 1,
                "max_order_qty": int(max(100, round(daily_rate * 90))),
                "priority_level": priority,
                "overstock_threshold_days": 60,
                "is_demo_generated": True,
            }
        )
        inventory_rows.append(
            {
                "sku": str(row["sku"]),
                "quantity_on_hand": initial_stock,
                "quantity_reserved": 0,
                "storage_capacity": int(max(200, round(daily_rate * 120))),
                "is_demo_generated": True,
            }
        )

        if idx % 5 == 0:
            qty_po = int(max(10, round(daily_rate * 10)))
            po_rows.append(
                {
                    "order_reference": f"DEMO-PO-{idx + 1:03d}",
                    "sku": str(row["sku"]),
                    "supplier_code": sup_code,
                    "quantity_ordered": qty_po,
                    "unit_cost": purchase_cost,
                    "order_date": ref_date,
                    "expected_delivery_date": (pd.Timestamp(ref_date) + pd.Timedelta(days=max(1, lead_time // 2))).date(),
                    "status": "in_transit",
                    "source": "demo_generated",
                }
            )

    return {
        "suppliers": suppliers,
        "products": pd.DataFrame(product_rows),
        "inventory": pd.DataFrame(inventory_rows),
        "purchase_orders": pd.DataFrame(po_rows),
    }


def save_processed_dataset(
    processed_dir: Path,
    eda_summary: dict[str, Any],
    cleaning_report: CleaningReport,
    daily_sales_all: pd.DataFrame,
    daily_sales_demo: pd.DataFrame,
    demo_params: dict[str, pd.DataFrame],
) -> None:
    """Enregistre les sorties préparées et rapports dans `data/processed/` (exclu de Git)."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    daily_sales_all.to_parquet(processed_dir / "uci_daily_sales_all.parquet", index=False)
    daily_sales_demo.to_parquet(processed_dir / "uci_demo_daily_sales.parquet", index=False)
    demo_params["suppliers"].to_parquet(processed_dir / "uci_demo_suppliers.parquet", index=False)
    demo_params["products"].to_parquet(processed_dir / "uci_demo_products.parquet", index=False)
    demo_params["inventory"].to_parquet(processed_dir / "uci_demo_inventory.parquet", index=False)
    demo_params["purchase_orders"].to_parquet(processed_dir / "uci_demo_purchase_orders.parquet", index=False)

    report_payload = {
        "eda": eda_summary,
        "cleaning": cleaning_report.to_dict(),
        "demo_products_count": int(len(demo_params["products"])),
        "demo_daily_sales_rows": int(len(daily_sales_demo)),
        "note": (
            "Les ventes journalières proviennent du dataset réel UCI Online Retail II (CC BY 4.0). "
            "Les coûts d'achat, stocks initiaux, délais fournisseurs, stocks de sécurité, priorités et "
            "commandes en cours sont générés pour le mode démonstration (is_demo_generated=True)."
        ),
    }
    (processed_dir / "uci_preparation_report.json").write_text(
        json.dumps(report_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
