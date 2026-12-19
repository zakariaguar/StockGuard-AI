"""Modèles de prévision, split Train/Validation/Test chronologique et gestion des historiques courts."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from src.evaluation.metrics import evaluate_forecast_metrics
from src.forecasting.features import (
    FEATURE_COLUMNS,
    build_single_step_feature_row,
    build_supervised_dataset,
)


@dataclass(frozen=True)
class ModelBenchmark:
    """Résultat d'évaluation d'un modèle sur validation ou sur test final."""

    model_name: str
    mae: float
    rmse: float
    wape: float | None
    cumulative_actual: float
    cumulative_predicted: float
    predictions: list[float]
    by_horizon: dict[int, dict[str, float | None]]


@dataclass
class ProductForecastResult:
    """Résultat complet d'évaluation Train/Val/Test et de prévision 7, 14, 30 j pour un SKU."""

    sku: str
    selected_model: str
    evaluation_status: str
    status_note: str
    validation_benchmarks: dict[str, ModelBenchmark] = field(default_factory=dict)
    test_benchmarks: dict[str, ModelBenchmark] = field(default_factory=dict)
    train_start_date: pd.Timestamp | None = None
    train_end_date: pd.Timestamp | None = None
    val_start_date: pd.Timestamp | None = None
    val_end_date: pd.Timestamp | None = None
    test_start_date: pd.Timestamp | None = None
    test_end_date: pd.Timestamp | None = None
    val_dates: list[pd.Timestamp] = field(default_factory=list)
    val_actuals: list[float] = field(default_factory=list)
    test_dates: list[pd.Timestamp] = field(default_factory=list)
    test_actuals: list[float] = field(default_factory=list)
    future_calendar_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    horizon_forecasts: dict[int, pd.DataFrame] = field(default_factory=dict)
    closed_weekdays: tuple[int, ...] = ()
    model_artifact_path: Path | None = None
    global_importance: dict[str, float] = field(default_factory=dict)


def normalize_closed_weekdays(closed_weekdays: Sequence[int] | set[int] | None) -> tuple[int, ...]:
    """Normalise les indices de jours fermés configurés (`0=Lundi` .. `6=Dimanche`)."""
    if not closed_weekdays:
        return ()
    cleaned = sorted({int(d) for d in closed_weekdays})
    if any(d < 0 or d > 6 for d in cleaned):
        raise ValueError(f"Indices de jours invalides dans closed_weekdays : {cleaned}")
    if len(cleaned) >= 7:
        raise ValueError("Au moins un jour d'ouverture par semaine est nécessaire.")
    return tuple(cleaned)


def prepare_daily_series(
    sku_sales_df: pd.DataFrame,
    closed_weekdays: Sequence[int] | set[int] | None = None,
    reference_end_date: pd.Timestamp | None = None,
    store_dates: Sequence | None = None,
) -> pd.DataFrame:
    """Calendrier historique. Sans calendrier magasin, les trous restent inconnus."""
    work = sku_sales_df.copy()
    if work.empty:
        return pd.DataFrame(columns=["sale_date", "quantity_sold", "day_status"])
    work["sale_date"] = pd.to_datetime(work["sale_date"]).dt.normalize()
    if work["sale_date"].isna().any() or not np.isfinite(work["quantity_sold"]).all():
        raise ValueError("Ventes ou dates invalides.")
    daily = work.groupby("sale_date")["quantity_sold"].sum()
    end = daily.index.max() if reference_end_date is None else pd.Timestamp(reference_end_date).normalize()
    dates = pd.date_range(daily.index.min(), end)
    observed = daily.index
    if store_dates is not None:
        observed = observed.union(pd.DatetimeIndex(store_dates).normalize())
    active = dates.isin(observed)
    closed = dates.day_of_week.isin(normalize_closed_weekdays(closed_weekdays))
    qty = daily.reindex(dates).fillna(0).where(active)
    status = np.select(
        [active & closed, qty.to_numpy() > 0, active, closed],
        ["exceptional_open", "sale", "zero_sale", "closed"], default="missing",
    )
    return pd.DataFrame({"sale_date": dates, "quantity_sold": qty.to_numpy(), "day_status": status})


def chronological_train_val_test_split(
    active_series: pd.DataFrame,
    val_days: int = 30,
    test_days: int = 30,
    min_train_days: int = 28,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Découpe le calendrier journalier complet avant exclusion des cibles inconnues."""
    df = active_series.sort_values("sale_date").reset_index(drop=True)
    n = len(df)
    if min(val_days, test_days) < 7 or min_train_days < 15:
        raise ValueError("Minimum 15 observations et deux fenêtres de 7 jours.")
    train_end_idx = n - val_days - test_days
    val_end_idx = n - test_days
    if train_end_idx < min_train_days or df.iloc[:train_end_idx]["quantity_sold"].count() < min_train_days:
        raise ValueError("Historique trop court pour les fenêtres demandées.")

    train_df = df.iloc[:train_end_idx].copy().reset_index(drop=True)
    val_df = df.iloc[train_end_idx:val_end_idx].copy().reset_index(drop=True)
    test_df = df.iloc[val_end_idx:].copy().reset_index(drop=True)

    if df["sale_date"].isna().any() or df["sale_date"].duplicated().any():
        raise ValueError("Dates absentes ou dupliquées dans le calendrier.")
    return train_df, val_df, test_df


def recursive_moving_average(
    history_values: list[float], future_steps: int, window: int = 7
) -> list[float]:
    """Prévision récursive par moyenne mobile sur les `window` derniers jours actifs."""
    buf = list(map(float, history_values))
    preds: list[float] = []
    for _ in range(future_steps):
        recent = buf[-window:] if len(buf) >= window else buf
        pred = max(0.0, float(np.mean(recent)))
        preds.append(pred)
        buf.append(pred)
    return preds


def recursive_seasonal_naive(
    history_values: list[float], future_steps: int, season_length: int = 7
) -> list[float]:
    """Prévision récursive naïve saisonnière (cycle hebdomadaire sur jours actifs)."""
    buf = list(map(float, history_values))
    preds: list[float] = []
    for _ in range(future_steps):
        idx = -season_length if len(buf) >= season_length else -1
        pred = max(0.0, float(buf[idx]))
        preds.append(pred)
        buf.append(pred)
    return preds


def train_random_forest_model(
    train_series: pd.DataFrame, min_history_lags: int = 14, random_state: int = 42
) -> RandomForestRegressor:
    """Entraîne un RandomForestRegressor régularisé uniquement sur les variables causales."""
    sup_df = build_supervised_dataset(train_series, min_history_lags=min_history_lags)
    x_train = sup_df[list(FEATURE_COLUMNS)].to_numpy(dtype=float)
    y_train = sup_df["y"].to_numpy(dtype=float)
    model = RandomForestRegressor(
        n_estimators=150,
        max_depth=8,
        min_samples_leaf=5,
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
    """Prédit récursivement plusieurs pas sans jamais accéder aux ventes futures réelles."""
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


def _evaluate_candidates_on_window(
    fit_series: pd.DataFrame,
    eval_series: pd.DataFrame,
    series_start_date: pd.Timestamp,
    season_length: int,
    closed_set: set[int],
) -> dict[str, ModelBenchmark]:
    """Entraîne chaque candidat sur `fit_series` et évalue récursivement sur `eval_series`."""
    fit_history = fit_series["quantity_sold"].astype(float).tolist()
    # La grille de prédiction dépend uniquement du calendrier connu à l’origine.
    dates = pd.DatetimeIndex(eval_series["sale_date"])
    eval_dates = list(dates[~dates.day_of_week.isin(closed_set)])
    actual = eval_series["quantity_sold"].to_numpy(dtype=float)
    valid = np.isfinite(actual)
    if not valid.any():
        return {}
    eval_actuals = actual[valid]

    ma_preds = recursive_moving_average(fit_history, future_steps=len(eval_dates), window=7)
    sn_preds = recursive_seasonal_naive(fit_history, future_steps=len(eval_dates), season_length=season_length)
    rf_model = train_random_forest_model(fit_series, min_history_lags=14)
    rf_preds = recursive_random_forest_forecast(
        rf_model,
        history_values=fit_history,
        target_dates=eval_dates,
        series_start_date=series_start_date,
    )

    candidates = {
        "moving_average": ma_preds,
        "seasonal_naive": sn_preds,
        "random_forest": rf_preds,
    }
    results: dict[str, ModelBenchmark] = {}
    cum_actual = round(float(sum(eval_actuals)), 2)
    for name, values in candidates.items():
        predicted = pd.Series(values, index=eval_dates, dtype=float).reindex(dates, fill_value=0).to_numpy()
        preds = predicted[valid]
        by_horizon = {}
        for h in (7, 14, 30):
            mask = valid[:h]
            if len(dates) >= h and mask.any():
                by_horizon[h] = evaluate_forecast_metrics(actual[:h][mask], predicted[:h][mask])
        m = evaluate_forecast_metrics(eval_actuals, preds)
        results[name] = ModelBenchmark(
            model_name=name,
            mae=float(m["mae"]),
            rmse=float(m["rmse"]),
            wape=m["wape"],
            cumulative_actual=cum_actual,
            cumulative_predicted=round(float(sum(preds)), 2),
            predictions=preds.tolist(),
            by_horizon=by_horizon,
        )
    return results


def _build_future_horizons(
    last_known_date: pd.Timestamp,
    closed_set: set[int],
    horizons: tuple[int, ...],
    predict_open_dates_fn: Any,
) -> tuple[pd.DataFrame, dict[int, pd.DataFrame]]:
    """Construit le calendrier futur à 7, 14 et 30 jours en mettant les jours fermés à 0."""
    max_horizon = max(horizons)
    future_calendar_dates = [last_known_date + pd.Timedelta(days=i) for i in range(1, max_horizon + 1)]
    open_future_dates = [d for d in future_calendar_dates if int(d.day_of_week) not in closed_set]
    open_future_preds = predict_open_dates_fn(open_future_dates)
    open_pred_map = {dt: round(float(val), 4) for dt, val in zip(open_future_dates, open_future_preds)}

    future_rows: list[dict[str, Any]] = []
    for dt in future_calendar_dates:
        is_closed = int(dt.day_of_week) in closed_set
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
    return future_calendar_df, horizon_forecasts


def train_evaluate_and_forecast_product(
    sku: str,
    sku_sales_df: pd.DataFrame,
    closed_weekdays: Sequence[int] | set[int] | None = None,
    val_days: int = 30,
    test_days: int = 30,
    min_train_days: int = 28,
    horizons: tuple[int, ...] = (7, 14, 30),
    models_dir: Path | None = None,
    reference_end_date: pd.Timestamp | None = None,
    store_dates: Sequence | None = None,
) -> ProductForecastResult:
    """Évalue sur Train->Val (sélection), teste sur Test final sans biais, puis prédit 7/14/30 j.

    Les produits ayant un historique insuffisant pour le split 3-voies basculent proprement
    sur une méthode simple sans inventer de métriques de validation/test.
    """
    closed_tuple = normalize_closed_weekdays(closed_weekdays)
    closed_set = set(closed_tuple)
    season_length = max(1, 7 - len(closed_set))

    if min(val_days, test_days) < 7 or min_train_days < 15:
        raise ValueError("Fenêtres de validation/test ou apprentissage trop courts.")
    calendar = prepare_daily_series(sku_sales_df, closed_tuple, reference_end_date, store_dates)
    active_series = calendar.dropna(subset=["quantity_sold"])
    n_days = len(active_series)
    if not n_days:
        return ProductForecastResult(sku, "none", "no_history", "Aucune vente connue, prévision indisponible.")
    last_known_date = calendar["sale_date"].max()
    full_history = active_series["quantity_sold"].astype(float).tolist()

    # Cas 1 : historique très court (< 7 jours actifs) -> moyenne historique simple, pas de split
    if n_days < 7:
        mean_val = max(0.0, float(np.mean(full_history)))
        fut_df, horizon_dfs = _build_future_horizons(
            last_known_date=last_known_date,
            closed_set=closed_set,
            horizons=horizons,
            predict_open_dates_fn=lambda dates: [mean_val] * len(dates),
        )
        return ProductForecastResult(
            sku=sku,
            selected_model="moving_average",
            evaluation_status="insufficient_history",
            status_note=(
                f"Historique insuffisant ({n_days} jour(s) actif(s) < 7) : repli sur la moyenne historique "
                f"({mean_val:.2f}/jour) sans métriques ML."
            ),
            future_calendar_df=fut_df,
            horizon_forecasts=horizon_dfs,
            closed_weekdays=closed_tuple,
        )

    # Cas 2 : historique court (< min_train_days + 14) -> moyenne mobile 7 j sans split ML 3-voies
    history = calendar.iloc[:-(val_days + test_days)]
    validation = calendar.iloc[-(val_days + test_days):-test_days]
    if history["quantity_sold"].count() < min_train_days or not validation["quantity_sold"].count():
        fut_df, horizon_dfs = _build_future_horizons(
            last_known_date=last_known_date,
            closed_set=closed_set,
            horizons=horizons,
            predict_open_dates_fn=lambda dates: recursive_moving_average(full_history, len(dates), window=7),
        )
        return ProductForecastResult(
            sku=sku,
            selected_model="moving_average",
            evaluation_status="short_history_baseline_only",
            status_note="Apprentissage ou validation insuffisants. Moyenne mobile sans métriques.",
            future_calendar_df=fut_df,
            horizon_forecasts=horizon_dfs,
            closed_weekdays=closed_tuple,
        )

    # Cas 3 : historique suffisant -> split chronologique strict 3-voies (Train < Validation < Test)
    train_df, val_df, test_df = chronological_train_val_test_split(
        calendar, val_days=val_days, test_days=test_days, min_train_days=min_train_days
    )
    train_df = train_df.dropna(subset=["quantity_sold"])
    series_start = pd.Timestamp(active_series["sale_date"].iloc[0])

    # Étape A : Sélection du modèle UNIQUEMENT sur Validation (après apprentissage sur Train)
    val_benchmarks = _evaluate_candidates_on_window(
        fit_series=train_df,
        eval_series=val_df,
        series_start_date=series_start,
        season_length=season_length,
        closed_set=closed_set,
    )
    complexity_rank = {"moving_average": 0, "seasonal_naive": 1, "random_forest": 2}
    selected_model = min(
        val_benchmarks.keys(),
        key=lambda k: (val_benchmarks[k].rmse, val_benchmarks[k].mae, complexity_rank[k]),
    )

    # Étape B : Évaluation finale sans biais sur Test (après ré-apprentissage sur Train + Validation)
    train_val_df = pd.concat([train_df, val_df], ignore_index=True).dropna(subset=["quantity_sold"])
    test_benchmarks = _evaluate_candidates_on_window(
        fit_series=train_val_df,
        eval_series=test_df,
        series_start_date=series_start,
        season_length=season_length,
        closed_set=closed_set,
    )

    # Étape C : Ré-entraînement final sur tout l'historique et projection 7, 14, 30 j
    model_artifact_path: Path | None = None
    if selected_model == "random_forest":
        full_rf = train_random_forest_model(active_series, min_history_lags=14)
        fut_df, horizon_dfs = _build_future_horizons(
            last_known_date=last_known_date,
            closed_set=closed_set,
            horizons=horizons,
            predict_open_dates_fn=lambda dates: recursive_random_forest_forecast(
                full_rf,
                history_values=full_history,
                target_dates=dates,
                series_start_date=series_start,
            ),
        )
        if models_dir is not None:
            models_dir.mkdir(parents=True, exist_ok=True)
            safe_sku = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in sku)
            model_artifact_path = models_dir / f"rf_{safe_sku}.joblib"
            joblib.dump(full_rf, model_artifact_path)
    elif selected_model == "moving_average":
        fut_df, horizon_dfs = _build_future_horizons(
            last_known_date=last_known_date,
            closed_set=closed_set,
            horizons=horizons,
            predict_open_dates_fn=lambda dates: recursive_moving_average(full_history, len(dates), window=7),
        )
    else:
        fut_df, horizon_dfs = _build_future_horizons(
            last_known_date=last_known_date,
            closed_set=closed_set,
            horizons=horizons,
            predict_open_dates_fn=lambda dates: recursive_seasonal_naive(
                full_history, len(dates), season_length=season_length
            ),
        )

    return ProductForecastResult(
        sku=sku,
        selected_model=selected_model,
        evaluation_status="full_3way_eval" if test_benchmarks else "missing_test",
        status_note="Évaluation chronologique Train/Validation/Test complète (sélection sur Validation uniquement)." if test_benchmarks else "Test sans observations, métriques indisponibles.",
        validation_benchmarks=val_benchmarks,
        test_benchmarks=test_benchmarks,
        train_start_date=pd.Timestamp(train_df["sale_date"].min()),
        train_end_date=pd.Timestamp(train_df["sale_date"].max()),
        val_start_date=pd.Timestamp(val_df["sale_date"].min()),
        val_end_date=pd.Timestamp(val_df["sale_date"].max()),
        test_start_date=pd.Timestamp(test_df["sale_date"].min()),
        test_end_date=pd.Timestamp(test_df["sale_date"].max()),
        val_dates=[pd.Timestamp(d) for d in val_df.dropna(subset=["quantity_sold"])["sale_date"].tolist()],
        val_actuals=val_df["quantity_sold"].dropna().astype(float).tolist(),
        test_dates=[pd.Timestamp(d) for d in test_df.dropna(subset=["quantity_sold"])["sale_date"].tolist()],
        test_actuals=test_df["quantity_sold"].dropna().astype(float).tolist(),
        future_calendar_df=fut_df,
        horizon_forecasts=horizon_dfs,
        closed_weekdays=closed_tuple,
        model_artifact_path=model_artifact_path,
        global_importance=(dict(zip(FEATURE_COLUMNS, map(float, full_rf.feature_importances_)))
                           if selected_model == "random_forest" else {}),
    )
