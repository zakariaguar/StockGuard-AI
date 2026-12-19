"""Métriques d'évaluation des prévisions de demande (MAE, RMSE, WAPE)."""

from typing import Sequence

import numpy as np


def _validated(y_true, y_pred):
    yt, yp = np.asarray(y_true, dtype=float), np.asarray(y_pred, dtype=float)
    if yt.ndim != 1 or yt.shape != yp.shape or not yt.size:
        raise ValueError("Deux séries non vides de même longueur sont nécessaires.")
    if not (np.isfinite(yt).all() and np.isfinite(yp).all()):
        raise ValueError("Les observations et prévisions doivent être finies.")
    return yt, yp


def compute_mae(y_true: Sequence[float] | np.ndarray, y_pred: Sequence[float] | np.ndarray) -> float:
    """Calcule l'erreur absolue moyenne (MAE)."""
    yt, yp = _validated(y_true, y_pred)
    return float(np.mean(np.abs(yt - yp)))


def compute_rmse(y_true: Sequence[float] | np.ndarray, y_pred: Sequence[float] | np.ndarray) -> float:
    """Calcule la racine de l'erreur quadratique moyenne (RMSE)."""
    yt, yp = _validated(y_true, y_pred)
    return float(np.sqrt(np.mean((yt - yp) ** 2)))


def compute_wape(y_true: Sequence[float] | np.ndarray, y_pred: Sequence[float] | np.ndarray) -> float | None:
    """Calcule le WAPE (`sum(|y - y_hat|) / sum(|y|)`), ou `None` s'il n'est pas défini."""
    yt, yp = _validated(y_true, y_pred)
    denom = float(np.sum(np.abs(yt)))
    if denom <= 0.0:
        return None
    return float(np.sum(np.abs(yt - yp)) / denom)


def evaluate_forecast_metrics(
    y_true: Sequence[float] | np.ndarray, y_pred: Sequence[float] | np.ndarray
) -> dict[str, float | None]:
    """Retourne le dictionnaire complet MAE, RMSE et WAPE (si défini)."""
    return {
        "mae": compute_mae(y_true, y_pred),
        "rmse": compute_rmse(y_true, y_pred),
        "wape": compute_wape(y_true, y_pred),
    }
