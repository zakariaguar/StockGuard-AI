"""Modèles de prévision (Random Forest, moyenne mobile, naïve saisonnière) et sélection chronologique."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from src.evaluation.metrics import evaluate_forecast_metrics
from src.forecasting.features import (
    FEATURE_COLUMNS,
    build_single_step_feature_row,
    build_supervised_dataset,
    detect_closed_weekdays,
)


@dataclass(frozen=True)
class ModelBenchmark:
    """Résultat d'évaluation d'un modèle candidat sur la période de test chronologique."""

    model_name: str
    mae: float
    rmse: float
    wape: float | None
    predictions: list[float]


@dataclass
class ProductForecastResult:
    """Résultat complet d'évaluation et de prévision multi-horizons (7, 14, 30 j) pour un SKU."""

    sku: str
    selected_model: str
    benchmarks: dict[str, ModelBenchmark]
    train_start_date: pd.Timestamp
    train_end_date: pd.Timestamp
    test_start_date: pd.Timestamp
    test_end_date: pd.Timestamp
    test_dates: list[pd.Timestamp]
    test_actuals: list[float]
    future_calendar_df: pd.DataFrame
    horizon_forecasts: dict[int, pd.DataFrame]
    closed_weekdays: set[int]
    model_artifact_path: Path | None = None


def prepare_open_day_series(
    sku_sales_df: pd.DataFrame, open_store_dates: pd.DatetimeIndex
) -> pd.DataFrame:
    """Construit la série des jours d'ouverture du magasin pour un SKU (sans jours fermés)."""
    work = sku_sales_df.copy()
    work["sale_date"] = pd.to_datetime(work["sale_date"])
    if work.empty:
        raise ValueError("Aucune vente disponible pour ce produit.")

    first_sale = work["sale_date"].min()
    active_open = open_store_dates[open_store_dates >= first_sale]
    if len(active_open) == 0:
        active_open = pd.DatetimeIndex(sorted(work["sale_date"].unique()))

    daily = (
        work.groupby("sale_date", as_index=False)["quantity_sold"]
        .sum()
        .sort_values("sale_date")
    )
    frame = pd.DataFrame({"sale_date": active_open})
    frame = frame.merge(daily, on="sale_date", how="left")
    frame["quantity_sold"] = frame["quantity_sold"].fillna(0.0).astype(float)
    return frame.sort_values("sale_date").reset_index(drop=True)


def chronological_train_test_split(
    open_series: pd.DataFrame, eval_days: int = 30, min_train_days: int = 28
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Découpe strictement chronologique garantissant `max(train) < min(test)`."""
    df = open_series.sort_values("sale_date").reset_index(drop=True)
    n = len(df)
    if n < min_train_days + 5:
        raise ValueError(
            f"Série trop courte ({n} jours ouverts) pour un split chronologique fiable "
            f"(minimum {min_train_days + 5} jours requis)."
        )

    actual_eval = min(eval_days, max(7, n // 5))
    if n - actual_eval < min_train_days:
        actual_eval = n - min_train_days

    train_df = df.iloc[: n - actual_eval].copy().reset_index(drop=True)
    test_df = df.iloc[n - actual_eval :].copy().reset_index(drop=True)
    assert train_df["sale_date"].max() < test_df["sale_date"].min()
    return train_df, test_df


def recursive_moving_average(
    history_values: list[float], future_steps: int, window: int = 7
) -> list[float]:
    """Prévision récursive par moyenne mobile sur les `window` derniers jours ouverts."""
    buf = list(map(float, history_values))
    preds: list[float] = []
    for _ in range(future_steps):
        recent = buf[-window:] if len(buf) >= window else buf
        pred = max(0.0, float(np.mean(recent)))
        preds.append(pred)
        buf.append(pred)
    return preds


def recursive_seasonal_naive(
    history_values: list[float], future_steps: int, season_length: int = 6
) -> list[float]:
    """Prévision récursive naïve saisonnière (répétition du cycle hebdomadaire précédent)."""
    buf = list(map(float, history_values))
    preds: list[float] = []
    for _ in range(future_steps):
        idx = -season_length if len(buf) >= season_length else -1
        pred = max(0.0, float(buf[idx]))
        preds.append(pred)
        buf.append(pred)
    return preds


def train_random_forest_model(
    train_open_series: pd.DataFrame, min_history_lags: int = 14, random_state: int = 42
) -> RandomForestRegressor:
    """Entraîne un RandomForestRegressor uniquement sur les variables causales du jeu d'entraînement."""
    sup_df = build_supervised_dataset(train_open_series, min_history_lags=min_history_lags)
    x_train = sup_df[list(FEATURE_COLUMNS)].to_numpy(dtype=float)
    y_train = sup_df["y"].to_numpy(dtype=float)
    model = RandomForestRegressor(
        n_estimators=150,
        max_depth=10,
        min_samples_leaf=3,
        random_state=random_state,
        n_jobs=1,
    )
    model.fit(x_train, y_train)
    return model


def recursive_random_forest_forecast(
    model: RandomForestRegressor,
    history_values: list[float],
    target_dates: list[pd.Timestamp],
    series_start_date: pd.Timestamp,
) -> list[float]:
    """Prédit récursivement plusieurs jours sans jamais accéder aux ventes futures réelles."""
    buf = list(map(float, history_values))
    preds: list[float] = []
    for target_dt in target_dates:
        days_since = int((pd.Timestamp(target_dt) - series_start_date).days)
        feat_row = build_single_step_feature_row(
            target_date=pd.Timestamp(target_dt),
            history_values=buf,
            days_since_start=days_since,
        )
        x_step = np.array([[feat_row[col] for col in FEATURE_COLUMNS]], dtype=float)
        pred = max(0.0, float(model.predict(x_step)[0]))
        preds.append(pred)
        buf.append(pred)
    return preds


def _infer_season_length(closed_weekdays: set[int]) -> int:
    """Détermine la longueur d'un cycle hebdomadaire en jours ouverts (ex. 6 si fermé le samedi)."""
    open_per_week = max(1, 7 - len(closed_weekdays))
    return open_per_week


def train_evaluate_and_forecast_product(
    sku: str,
    sku_sales_df: pd.DataFrame,
    open_store_dates: pd.DatetimeIndex,
    eval_days: int = 30,
    horizons: tuple[int, ...] = (7, 14, 30),
    models_dir: Path | None = None,
    respect_closed_weekdays: bool = True,
) -> ProductForecastResult:
    """Évalue Random Forest vs baselines sans fuite et génère les prévisions à 7, 14 et 30 jours."""
    open_series = prepare_open_day_series(sku_sales_df, open_store_dates)
    closed_weekdays = detect_closed_weekdays(open_store_dates) if respect_closed_weekdays else set()
    season_len = _infer_season_length(closed_weekdays)

    train_df, test_df = chronological_train_test_split(open_series, eval_days=eval_days)
    train_history = train_df["quantity_sold"].astype(float).tolist()
    test_dates = [pd.Timestamp(d) for d in test_df["sale_date"].tolist()]
    test_actuals = test_df["quantity_sold"].astype(float).tolist()
    series_start = pd.Timestamp(open_series["sale_date"].iloc[0])

    # 1. Évaluation récursive des 3 méthodes candidates sur le jeu de test chronologique
    ma_preds = recursive_moving_average(train_history, future_steps=len(test_dates), window=7)
    sn_preds = recursive_seasonal_naive(train_history, future_steps=len(test_dates), season_length=season_len)
    rf_eval_model = train_random_forest_model(train_df, min_history_lags=14)
    rf_preds = recursive_random_forest_forecast(
        rf_eval_model, history_values=train_history, target_dates=test_dates, series_start_date=series_start
    )

    candidates = {
        "moving_average": ma_preds,
        "seasonal_naive": sn_preds,
        "random_forest": rf_preds,
    }
    benchmarks: dict[str, ModelBenchmark] = {}
    for name, preds in candidates.items():
        m = evaluate_forecast_metrics(test_actuals, preds)
        benchmarks[name] = ModelBenchmark(
            model_name=name,
            mae=float(m["mae"]),
            rmse=float(m["rmse"]),
            wape=m["wape"],
            predictions=[round(float(v), 4) for v in preds],
        )

    # Sélection honnête : plus faible RMSE, puis MAE, avec préférence aux baselines en cas d'égalité
    complexity_rank = {"moving_average": 0, "seasonal_naive": 1, "random_forest": 2}
    selected_model = min(
        benchmarks.keys(),
        key=lambda k: (benchmarks[k].rmse, benchmarks[k].mae, complexity_rank[k]),
    )

    # 2. Ré-entraînement sur tout l'historique connu et prévision récursive sur max(horizons) jours calendaires
    max_horizon = max(horizons)
    full_history = open_series["quantity_sold"].astype(float).tolist()
    last_known_date = pd.Timestamp(open_series["sale_date"].max())
    future_calendar_dates = [last_known_date + pd.Timedelta(days=i) for i in range(1, max_horizon + 1)]
    open_future_dates = [d for d in future_calendar_dates if int(d.day_of_week) not in closed_weekdays]

    model_artifact_path: Path | None = None
    if selected_model == "random_forest":
        full_rf = train_random_forest_model(open_series, min_history_lags=14)
        open_future_preds = recursive_random_forest_forecast(
            full_rf,
            history_values=full_history,
            target_dates=open_future_dates,
            series_start_date=series_start,
        )
        if models_dir is not None:
            models_dir.mkdir(parents=True, exist_ok=True)
            safe_sku = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in sku)
            model_artifact_path = models_dir / f"rf_{safe_sku}.joblib"
            joblib.dump(full_rf, model_artifact_path)
    elif selected_model == "moving_average":
        open_future_preds = recursive_moving_average(full_history, future_steps=len(open_future_dates), window=7)
    else:
        open_future_preds = recursive_seasonal_naive(
            full_history, future_steps=len(open_future_dates), season_length=season_len
        )

    open_pred_map = {dt: round(float(val), 4) for dt, val in zip(open_future_dates, open_future_preds)}
    future_rows: list[dict[str, Any]] = []
    for dt in future_calendar_dates:
        is_closed = int(dt.day_of_week) in closed_weekdays
        future_rows.append(
            {
                "target_date": dt.date(),
                "predicted_qty": 0.0 if is_closed else open_pred_map[dt],
                "is_store_open": not is_closed,
            }
        )
    future_calendar_df = pd.DataFrame(future_rows)

    horizon_forecasts = {
        h: future_calendar_df.iloc[:h].copy().reset_index(drop=True)
        for h in sorted(horizons)
    }

    return ProductForecastResult(
        sku=sku,
        selected_model=selected_model,
        benchmarks=benchmarks,
        train_start_date=pd.Timestamp(train_df["sale_date"].min()),
        train_end_date=pd.Timestamp(train_df["sale_date"].max()),
        test_start_date=pd.Timestamp(test_df["sale_date"].min()),
        test_end_date=pd.Timestamp(test_df["sale_date"].max()),
        test_dates=test_dates,
        test_actuals=test_actuals,
        future_calendar_df=future_calendar_df,
        horizon_forecasts=horizon_forecasts,
        closed_weekdays=closed_weekdays,
        model_artifact_path=model_artifact_path,
    )
