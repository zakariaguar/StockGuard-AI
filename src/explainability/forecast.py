"""Reconstitution F2, sans désérialiser de modèle externe."""
from src.evaluation.backtesting import calendar, fit


def explain_forecast(df, row, closed):
    sku, origin, h = row["sku"], row["origin"], row["horizon"]
    past = df[df.sale_date <= origin]
    part = past[past.sku == sku]
    if part.empty or set(part.product_id) != {row["product_id"]}:
        raise ValueError("Historique du produit indisponible.")
    result = fit(past, sku, closed, origin)
    active = calendar(past, sku, closed, origin).dropna(subset=["quantity_sold"])
    sales = active.quantity_sold
    model = result.selected_model
    rules = dict(moving_average="Moyenne mobile récursive des sept derniers jours actifs.",
                 seasonal_naive=f"Répétition du cycle de {7-len(closed)} jours actifs.",
                 random_forest="Moyenne de 150 arbres sur les retards et le calendrier, puis prévision récursive.")
    rule = rules[model] if len(active) >= 7 else result.status_note
    scores = {k: dict(rmse=v.rmse, mae=v.mae, wape=v.wape) for k, v in result.validation_benchmarks.items()}
    if scores:
        rule += f" RMSE de validation retenue {scores[model]['rmse']:.2f}. Départage par MAE puis simplicité."
    if len(active) >= 14:
        rule += f" Moyenne des sept derniers jours actifs {sales.tail(7).mean():.2f} contre {sales.iloc[-14:-7].mean():.2f} auparavant."
    bench = result.test_benchmarks.get(model)
    return dict(simple=f"{model}. {rule} {result.status_note}",
                technique="Sélection sur validation uniquement. WAPE en fraction. Moyennes par jour de semaine descriptives "
                          "(0 lundi), sans preuve de saisonnalité. Importance globale par réduction d’impureté, "
                          "ni causale ni explication locale. Ventes observées potentiellement censurées.",
                model=model, validation=scores, test=bench.by_horizon.get(h) if bench else None,
                history=[str(active.sale_date.min().date()), str(origin)],
                periods=[str(x.date()) if x is not None else None for x in (
                    result.train_start_date, result.train_end_date, result.val_start_date,
                    result.val_end_date, result.test_start_date, result.test_end_date)],
                weekdays=sales.groupby(active.sale_date.dt.day_of_week).agg(["mean", "count"]).to_dict(),
                importance=result.global_importance,
                predicted=[round(float(x), 4) for x in result.horizon_forecasts[h].predicted_qty])
