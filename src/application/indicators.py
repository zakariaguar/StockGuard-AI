"""Derived views shared by the dashboard, forecasting and purchasing screens."""
from datetime import date
from operator import itemgetter


def demand_series(observed, future):
    """Align both curves, preserving unknown values and the forecast cutoff."""
    first = min(future, default=None)
    history = {day: value for day, value in observed.items() if first is None or day < first}
    dates = sorted(history.keys() | future.keys())
    return dict(dates=dates, first=first, observed=[history.get(day) for day in dates],
                predicted=[future.get(day) for day in dates])


def forecast_view(observed, forecasts, threshold):
    history = {row.sale_date.date(): row.quantity_sold for row in observed.itertuples()} if len(observed) else {}
    predicted = {row["target_date"]: row["predicted_qty"] for row in forecasts}
    score = forecasts[0]["wape"] if forecasts else None
    return dict(chart=demand_series(history, predicted),
                wape_percent=None if score is None else score * 100,
                warning_wape=score is None or float(score) >= threshold)


def overview_groups(valid):
    groups = dict(normal=[], at_risk=[], excess_count=[], below_safety=[])
    for row in valid:
        sku = row["sku"]
        groups["normal" if row["risk"] == "Normal" else "at_risk"].append(sku)
        if row["excess"]:
            groups["excess_count"].append(sku)
        if row["below_safety"]:
            groups["below_safety"].append(sku)
    return groups


URGENCY = {"Critique": 0, "Élevé": 1, "Faible": 2, "Normal": 3, "Indisponible": 4}


def priority_key(row):
    return URGENCY.get(row["risk"], len(URGENCY)), -(row.get("lost") or 0), row["sku"]


def stock_views(rows):
    """Ordered SKU indexes avoid transmitting multiple copies of the same rows."""
    by_capital = sorted(rows, key=lambda r: -(r.get("capital") or 0))
    by_date = sorted(rows, key=lambda r: r.get("order_date") or date.max)
    return dict(stockouts=[r["sku"] for r in sorted(rows, key=priority_key)],
                overstock=[r["sku"] for r in by_capital],
                replenishment=[r["sku"] for r in by_date])


def daily_state(day, safety):
    if day.remaining == 0:
        return "empty"
    return "low" if day.remaining < safety else "covered"


def allocation_view(report):
    ranked = sorted(report["rows"], key=itemgetter("cost"), reverse=True)
    report["ranking"] = [row["sku"] for row in ranked]
    return report


def explanation_view(result):
    forecast = result.get("Prévision") or {}
    importance = forecast.get("importance") or {}
    result["importance_rank"] = [
        dict(label=name, value=value)
        for name, value in sorted(importance.items(), key=itemgetter(1), reverse=True)
    ]
    return result
