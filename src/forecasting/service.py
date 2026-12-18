"""Service de prévision F2 connecté à MySQL (`sales` -> entraînement -> `forecasts`)."""

from decimal import Decimal
from pathlib import Path
import uuid

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.database.connection import session_scope
from src.database.models import Forecast, Product, Sale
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
    if not rows:
        return pd.DataFrame(columns=["product_id", "sku", "name", "sale_date", "quantity_sold"]), {}

    df = pd.DataFrame(rows, columns=["product_id", "sku", "name", "sale_date", "quantity_sold"])
    sku_to_id = {str(r.sku): int(r.product_id) for r in df[["sku", "product_id"]].drop_duplicates().itertuples()}
    return df, sku_to_id


def persist_product_forecast(
    session: Session,
    store_id: int,
    product_id: int,
    result: ProductForecastResult,
    run_id: str,
) -> int:
    """Enregistre les prévisions à 7, 14 et 30 jours dans la table `forecasts` pour `store_id`."""
    winner = result.benchmarks[result.selected_model]
    inserted = 0
    for horizon_days, horizon_df in result.horizon_forecasts.items():
        for row in horizon_df.to_dict("records"):
            rec = Forecast(
                store_id=store_id,
                product_id=product_id,
                run_id=run_id,
                target_date=row["target_date"],
                horizon_days=int(horizon_days),
                predicted_qty=Decimal(str(round(float(row["predicted_qty"]), 4))),
                model_name=result.selected_model,
                mae=Decimal(str(winner.mae)),
                rmse=Decimal(str(winner.rmse)),
                wape=Decimal(str(winner.wape)) if winner.wape is not None else None,
            )
            session.add(rec)
            inserted += 1
    session.flush()
    return inserted


def run_forecast_for_store(
    session_factory: sessionmaker[Session],
    store_id: int,
    skus: list[str] | None = None,
    eval_days: int = 30,
    models_dir: Path | None = None,
) -> tuple[str, list[ProductForecastResult], int]:
    """Exécute la prévision ML/baselines et persiste les résultats dans MySQL pour `store_id`."""
    run_id = f"FC-{uuid.uuid4().hex[:10].upper()}"
    target_models_dir = models_dir or get_app_paths().models

    with session_scope(session_factory) as session:
        sales_df, sku_to_id = load_store_sales_dataframe(session, store_id)

    if sales_df.empty:
        raise ValueError("Aucune vente disponible dans MySQL pour ce magasin.")

    open_store_dates = pd.DatetimeIndex(sorted(pd.to_datetime(sales_df["sale_date"]).unique()))
    target_skus = skus if skus is not None else sorted(sku_to_id.keys())

    results: list[ProductForecastResult] = []
    for sku in target_skus:
        if sku not in sku_to_id:
            raise ValueError(f"SKU {sku!r} introuvable dans les ventes du magasin {store_id}.")
        sku_df = sales_df[sales_df["sku"] == sku]
        res = train_evaluate_and_forecast_product(
            sku=sku,
            sku_sales_df=sku_df,
            open_store_dates=open_store_dates,
            eval_days=eval_days,
            models_dir=target_models_dir,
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
