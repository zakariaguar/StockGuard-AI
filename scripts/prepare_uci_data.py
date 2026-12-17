"""Script reproductible de préparation du dataset UCI Online Retail II dans `data/processed/`."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.download_uci_dataset import download_uci_online_retail_ii
from src.preprocessing.uci_pipeline import (
    aggregate_daily_sales,
    clean_uci_transactions,
    compute_eda_summary,
    generate_demo_parameters,
    load_uci_excel,
    save_processed_dataset,
    select_demo_products,
)
from src.utils.config import get_app_paths


def main() -> int:
    """Exécute le pipeline complet EDA -> nettoyage -> agrégation -> sélection démo 35 produits."""
    paths = get_app_paths()
    excel_path = paths.data_raw / "online_retail_II.xlsx"
    if not excel_path.exists():
        excel_path = download_uci_online_retail_ii(raw_dir=paths.data_raw)

    print(f"Chargement de {excel_path} ...")
    df_raw = load_uci_excel(excel_path)
    eda = compute_eda_summary(df_raw)
    df_valid, _df_returns, cleaning_report = clean_uci_transactions(df_raw)

    daily_all, _ = aggregate_daily_sales(df_valid)
    selected = select_demo_products(df_valid, target_count=35, min_active_days=120)
    selected_skus = selected["sku"].tolist()
    daily_demo, _ = aggregate_daily_sales(df_valid, selected_skus=selected_skus)
    demo_params = generate_demo_parameters(selected, daily_demo, seed=42)

    save_processed_dataset(
        processed_dir=paths.data_processed,
        eda_summary=eda,
        cleaning_report=cleaning_report,
        daily_sales_all=daily_all,
        daily_sales_demo=daily_demo,
        demo_params=demo_params,
    )

    print("=== RAPPORT NETTOYAGE ===")
    print(json.dumps(cleaning_report.to_dict(), indent=2, ensure_ascii=False))
    print(f"Produits sélectionnés pour le mode démo : {len(selected)}")
    print(f"Lignes ventes journalières démo : {len(daily_demo)}")
    print(f"Commandes en cours démo générées : {len(demo_params['purchase_orders'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
