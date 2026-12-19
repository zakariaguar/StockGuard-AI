"""Service de prévision F2 connecté à MySQL (`sales` -> Train/Val/Test -> `forecasts`)."""

from decimal import Decimal
from pathlib import Path
from typing import Sequence
import uuid

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.database.connection import session_scope
from src.database.models import Forecast, Product, Sale, Store
from src.forecasting.features import DEMO_UCI_CLOSED_WEEKDAYS
from src.forecasting.models import ProductForecastResult, train_evaluate_and_forecast_product
from src.utils.config import get_app_paths


def load_store_sales_dataframe(session: Session, store_id: int) -> tuple[pd.DataFrame, dict[str, int]]:
    """Charge l'historique des ventes d'un magasin et retourne `(sales_df, sku_to_product_id)`."""
    stmt = (
        select(Product.id, Product.sku, Product.name, Sale.sale_date, Sale.quantity_sold)
        .join(Sale, Sale.product_id == Product.id)
        .where(Product.store_id == store_id, Sale.store_id == store_id)
        .order_by(Product.sku, Sale.sale_date)
    )
    rows = session.execute(stmt).all()

    df = pd.DataFrame(rows, columns=["product_id", "sku", "name", "sale_date", "quantity_sold"])
    sku_to_id = dict(session.execute(
        select(Product.sku, Product.id).where(Product.store_id == store_id)
    ).all())
    return df, sku_to_id


def persist_product_forecast(
    session: Session,
    store_id: int,
    product_id: int,
    result: ProductForecastResult,
    run_id: str,
) -> int:
    """Enregistre les prévisions à 7, 14 et 30 jours et les métriques de TEST final dans MySQL."""
    test_bench = result.test_benchmarks.get(result.selected_model)
    if session.scalar(select(Product.id).where(Product.id == product_id, Product.store_id == store_id,
                                               Product.sku == result.sku)) is None:
        raise ValueError("Produit étranger au magasin ou référence incohérente.")
    inserted = 0
    for horizon_days, horizon_df in result.horizon_forecasts.items():
        metrics = test_bench.by_horizon.get(horizon_days, {}) if test_bench else {}
        decimals = {k: Decimal(str(v)) if v is not None else None for k, v in metrics.items()}
        for row in horizon_df.to_dict("records"):
            rec = Forecast(
                store_id=store_id,
                product_id=product_id,
                run_id=run_id,
                target_date=row["target_date"],
                horizon_days=int(horizon_days),
                predicted_qty=Decimal(str(round(float(row["predicted_qty"]), 4))),
                model_name=result.selected_model,
                mae=decimals.get("mae"),
                rmse=decimals.get("rmse"),
                wape=decimals.get("wape"),
            )
            session.add(rec)
            inserted += 1
    session.flush()
    return inserted


def run_forecast_for_store(
    session_factory: sessionmaker[Session],
    store_id: int,
    skus: list[str] | None = None,
    val_days: int = 30,
    test_days: int = 30,
    closed_weekdays: Sequence[int] | set[int] | None = None,
    models_dir: Path | None = None,
) -> tuple[str, list[ProductForecastResult], int]:
    """Exécute la prévision Train/Val/Test et persiste les résultats dans MySQL pour `store_id`."""
    run_id = f"F2H-{uuid.uuid4().hex[:10].upper()}"
    target_models_dir = models_dir or get_app_paths().models

    with session_scope(session_factory) as session:
        store = session.get(Store, store_id)
        if store is None:
            raise ValueError(f"Magasin {store_id} introuvable.")
        is_demo_store = bool(store.is_demo)
        sales_df, sku_to_id = load_store_sales_dataframe(session, store_id)

    store_dates = pd.DatetimeIndex(sales_df["sale_date"].unique())
    # Si non spécifié explicitement : applique l'hypothèse documentée (samedi fermé) uniquement en mode démo UCI.
    effective_closed = (
        DEMO_UCI_CLOSED_WEEKDAYS if (closed_weekdays is None and is_demo_store) else (closed_weekdays or ())
    )
    reference_end = store_dates.max() if len(store_dates) else None
    target_skus = skus if skus is not None else sorted(sku_to_id.keys())

    results: list[ProductForecastResult] = []
    for sku in dict.fromkeys(target_skus):
        if sku not in sku_to_id:
            raise ValueError(f"SKU {sku!r} introuvable dans les ventes du magasin {store_id}.")
        sku_df = sales_df[sales_df["sku"] == sku]
        res = train_evaluate_and_forecast_product(
            sku=sku,
            sku_sales_df=sku_df,
            closed_weekdays=effective_closed,
            val_days=val_days,
            test_days=test_days,
            models_dir=target_models_dir / str(store_id) / run_id,
            reference_end_date=reference_end,
            store_dates=store_dates,
        )
        results.append(res)

    total_rows = 0
    with session_scope(session_factory) as session:
        for res in results:
            total_rows += persist_product_forecast(
                session=session,
                store_id=store_id,
                product_id=sku_to_id[res.sku],
                result=res,
                run_id=run_id,
            )

    return run_id, results, total_rows
