"""Métriques d'évaluation des prévisions de demande (MAE, RMSE, WAPE)."""

from typing import Sequence

import numpy as np


def compute_mae(y_true: Sequence[float] | np.ndarray, y_pred: Sequence[float] | np.ndarray) -> float:
    """Calcule l'erreur absolue moyenne (MAE)."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    if yt.size == 0:
        raise ValueError("Impossible de calculer MAE sur une série vide.")
    return float(np.mean(np.abs(yt - yp)))


def compute_rmse(y_true: Sequence[float] | np.ndarray, y_pred: Sequence[float] | np.ndarray) -> float:
    """Calcule la racine de l'erreur quadratique moyenne (RMSE)."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    if yt.size == 0:
        raise ValueError("Impossible de calculer RMSE sur une série vide.")
    return float(np.sqrt(np.mean((yt - yp) ** 2)))


def compute_wape(y_true: Sequence[float] | np.ndarray, y_pred: Sequence[float] | np.ndarray) -> float | None:
    """Calcule le WAPE (`sum(|y - y_hat|) / sum(|y|)`), ou `None` s'il n'est pas défini."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    if yt.size == 0:
        raise ValueError("Impossible de calculer WAPE sur une série vide.")
    denom = float(np.sum(np.abs(yt)))
    if denom <= 0.0:
        return None
    return float(np.sum(np.abs(yt - yp)) / denom)


def evaluate_forecast_metrics(
    y_true: Sequence[float] | np.ndarray, y_pred: Sequence[float] | np.ndarray
) -> dict[str, float | None]:
    """Retourne le dictionnaire complet MAE, RMSE et WAPE (si défini)."""
    return {
        "mae": round(compute_mae(y_true, y_pred), 4),
        "rmse": round(compute_rmse(y_true, y_pred), 4),
        "wape": (round(w, 4) if (w := compute_wape(y_true, y_pred)) is not None else None),
    }
