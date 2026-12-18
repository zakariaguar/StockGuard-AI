"""Ingénierie de variables temporelles sans fuite de données pour la prévision de demande."""

import math
from typing import Sequence

import numpy as np
import pandas as pd

FEATURE_COLUMNS: tuple[str, ...] = (
    "day_of_week",
    "month",
    "day_of_month",
    "week_of_year",
    "is_weekend",
    "sin_dow",
    "cos_dow",
    "sin_month",
    "cos_month",
    "days_since_start",
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_7",
    "lag_14",
    "lag_28",
    "rolling_mean_7",
    "rolling_mean_14",
    "rolling_mean_28",
    "rolling_std_7",
    "trend_7_28",
)


def extract_calendar_features(target_date: pd.Timestamp, days_since_start: int) -> dict[str, float]:
    """Calcule les variables calendaires et saisonnières connues à l'avance pour `target_date`."""
    dow = int(target_date.day_of_week)
    month = int(target_date.month)
    day_of_month = int(target_date.day)
    week_of_year = int(target_date.isocalendar().week)
    return {
        "day_of_week": float(dow),
        "month": float(month),
        "day_of_month": float(day_of_month),
        "week_of_year": float(week_of_year),
        "is_weekend": float(1 if dow >= 5 else 0),
        "sin_dow": math.sin(2.0 * math.pi * dow / 7.0),
        "cos_dow": math.cos(2.0 * math.pi * dow / 7.0),
        "sin_month": math.sin(2.0 * math.pi * (month - 1) / 12.0),
        "cos_month": math.cos(2.0 * math.pi * (month - 1) / 12.0),
        "days_since_start": float(days_since_start),
    }


def extract_causal_history_features(history_values: Sequence[float]) -> dict[str, float]:
    """Calcule lags, moyennes mobiles et tendance uniquement à partir de l'historique passé `< t`."""
    n = len(history_values)
    if n == 0:
        raise ValueError("L'historique passé doit contenir au moins une observation.")

    arr = np.asarray(history_values, dtype=float)
    fallback_mean = float(np.mean(arr))

    def _lag(k: int) -> float:
        return float(arr[-k]) if n >= k else fallback_mean

    def _roll_mean(w: int) -> float:
        window = arr[-w:] if n >= w else arr
        return float(np.mean(window))

    window_7 = arr[-7:] if n >= 7 else arr
    roll_std_7 = float(np.std(window_7, ddof=0)) if len(window_7) > 1 else 0.0
    rm7 = _roll_mean(7)
    rm14 = _roll_mean(14)
    rm28 = _roll_mean(28)

    return {
        "lag_1": _lag(1),
        "lag_2": _lag(2),
        "lag_3": _lag(3),
        "lag_7": _lag(7),
        "lag_14": _lag(14),
        "lag_28": _lag(28),
        "rolling_mean_7": rm7,
        "rolling_mean_14": rm14,
        "rolling_mean_28": rm28,
        "rolling_std_7": roll_std_7,
        "trend_7_28": rm7 - rm28,
    }


def build_single_step_feature_row(
    target_date: pd.Timestamp,
    history_values: Sequence[float],
    days_since_start: int,
) -> dict[str, float]:
    """Construit le vecteur complet de variables explicatives pour une date cible future ou de test."""
    row = extract_calendar_features(target_date, days_since_start=days_since_start)
    row.update(extract_causal_history_features(history_values))
    return row


def build_supervised_dataset(
    open_day_series: pd.DataFrame, min_history_lags: int = 14
) -> pd.DataFrame:
    """Construit le jeu supervisé strictement causal à partir d'une série de jours ouverts.

    Chaque ligne `t >= min_history_lags` n'utilise que `quantity_sold[:t]` (jamais `t` ni `> t`).
    """
    df = open_day_series.sort_values("sale_date").reset_index(drop=True).copy()
    df["sale_date"] = pd.to_datetime(df["sale_date"])
    if len(df) <= min_history_lags:
        raise ValueError(
            f"Historique insuffisant ({len(df)} jours ouverts) : au moins {min_history_lags + 1} jours requis."
        )

    start_date = df["sale_date"].iloc[0]
    y_vals = df["quantity_sold"].astype(float).tolist()
    rows: list[dict[str, float | pd.Timestamp]] = []

    for idx in range(min_history_lags, len(df)):
        target_dt = df["sale_date"].iloc[idx]
        days_since = int((target_dt - start_date).days)
        feats = build_single_step_feature_row(
            target_date=target_dt,
            history_values=y_vals[:idx],
            days_since_start=days_since,
        )
        feats["sale_date"] = target_dt
        feats["y"] = float(y_vals[idx])
        rows.append(feats)

    return pd.DataFrame(rows)


def detect_closed_weekdays(open_store_dates: pd.DatetimeIndex, min_weeks: int = 4) -> set[int]:
    """Identifie les jours de la semaine où le magasin est habituellement fermé (ex. samedi UCI)."""
    if len(open_store_dates) == 0:
        return set()
    span_days = int((open_store_dates.max() - open_store_dates.min()).days) + 1
    approx_weeks = span_days / 7.0
    if approx_weeks < min_weeks:
        return set()

    counts = pd.Series(open_store_dates.day_of_week).value_counts().to_dict()
    closed: set[int] = set()
    for dow in range(7):
        ratio = counts.get(dow, 0) / approx_weeks
        if ratio < 0.10:
            closed.add(dow)
    return closed
