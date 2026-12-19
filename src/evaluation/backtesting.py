"""Décision en fin de journée, observations réservées au rejeu."""
from math import ceil

import pandas as pd

from src.forecasting.models import prepare_daily_series, train_evaluate_and_forecast_product
from src.inventory.projection import DAY, project
from src.optimization.preparation import Item
from src.simulation.snapshot import ProductState, Snapshot
from src.simulation.transform import transform
from src.simulation.scenario import Scenario


def calendar(df, sku, closed, end):
    return prepare_daily_series(df[df.sku == sku], closed, end, df.sale_date.unique())


def fit(df, sku, closed, end):
    return train_evaluate_and_forecast_product(
        sku, df[df.sku == sku], closed, reference_end_date=end, store_dates=df.sale_date.unique())


def history_state(df, store, origin, horizon, closed):
    """Paramètres fictifs fixés sans consulter le catalogue actuel ni les ventes ultérieures."""
    past = df[pd.to_datetime(df.sale_date) <= pd.Timestamp(origin)]
    products = []
    for sku, group in past.groupby("sku", sort=True):
        hist = calendar(past, sku, closed, origin).quantity_sold.dropna()
        daily = max(1, ceil(hist.tail(28).mean()))
        result = fit(past, sku, closed, origin)
        forecast = result.horizon_forecasts[horizon].predicted_qty
        pid = int(group.product_id.iloc[0])
        stock = 6*daily
        days = project(origin, stock, [round(float(x), 4) for x in forecast])
        item = Item(store, pid, sku, origin, tuple(days), stock, 100, 160, 3, 0, None,
                    3, 1, 0, capacity=40*daily, safety=2*daily, simulated=True,
                    run=f"replay-{origin}-{result.selected_model}", reliability=result.evaluation_status)
        products.append(ProductState(item, None, 21))
    if not products:
        raise ValueError("Aucun historique avant cette fenêtre.")
    state = Snapshot(store, horizon, tuple(products))
    items = transform(state, Scenario())
    return Snapshot(store, horizon, tuple(ProductState(i, None, 21) for i in items)), past


def observations(df, state, closed):
    origin = state.products[0].item.origin
    end = origin + state.horizon*DAY
    active = set(pd.to_datetime(df.sale_date).dt.date)
    dates = [origin + k*DAY for k in range(1, state.horizon+1)]
    gaps = [d for d in dates if d not in active and d.weekday() not in closed]
    if gaps:
        raise ValueError(f"Fenêtre incomplète, activité magasin inconnue le {gaps[0]}.")
    window = df[pd.to_datetime(df.sale_date).between(pd.Timestamp(origin+DAY), pd.Timestamp(end))]
    values = window.groupby(["sku", "sale_date"]).quantity_sold.sum()
    lookup = {(sku, pd.Timestamp(dt).date()): int(v) for (sku, dt), v in values.items()}
    return {r.item.pid: [lookup.get((r.item.sku, d), 0) for d in dates] for r in state.products}


def windows(df, horizon, end, count, closed):
    """Dernières fenêtres complètes disjointes, sur le calendrier seul."""
    active = set(pd.to_datetime(df.sale_date).dt.date)
    if not active or end > max(active) or count < 1 or horizon not in (7, 14, 30):
        raise ValueError("Période historique invalide.")
    origins = []
    earliest = min(active)
    while end-horizon*DAY >= earliest and len(origins) < count:
        origin = end-horizon*DAY
        if all(end-k*DAY in active or (end-k*DAY).weekday() in closed for k in range(horizon)):
            origins.append(origin)
            end = origin
        else:
            end -= DAY
    if len(origins) < count:
        raise ValueError("Historique insuffisant ou jours inconnus. Réduire la période ou le nombre de fenêtres.")
    return list(reversed(origins))
