from src.forecasting.service import load_store_sales_dataframe, DEMO_UCI_CLOSED_WEEKDAYS
from src.database import Store
from src.inventory.service import analyze
from src.optimization.objectives import Options
from src.optimization.solver import optimize
from src.simulation.snapshot import capture
from .forecast import explain_forecast
from .stock import explain_stock
from .recommendation import explain_order
from .optimization import explain_plan
from .counterfactual import experiment


def explain(session, sid, sku, h=30, budget=350000, options=Options(), action=None):
    rows, paths = analyze(session, sid, h)
    row = next((x for x in rows if x["sku"] == sku), None)
    if row is None:
        raise ValueError("Référence absente du magasin.")
    result = dict(advice=dict(row), store=sid, sku=sku, origin=row["origin"], run=row["run"], horizon=h)
    if not row["run"]:
        return result | dict(error=row["reason"]+" Besoin inconnu. Sans ventes, aucune prévision ne peut être estimée.")
    df, _ = load_store_sales_dataframe(session, sid)
    closed = DEMO_UCI_CLOSED_WEEKDAYS if session.get(Store, sid).is_demo else ()
    forecast = explain_forecast(df, row, closed)
    test = forecast["test"] or {}
    mismatch = any((row[k] is None) != (test.get(k) is None) or
                   (row[k] is not None and abs(float(row[k])-test[k]) > 0.000051)
                   for k in ("mae", "rmse", "wape"))
    if mismatch or forecast["model"] != row["model"] or forecast["predicted"] != [float(d.demand) for d in paths[sku]]:
        forecast = dict(simple="Recalcul différent. Classement historique non vérifiable.",
                        model=row["model"], test_wape=row["wape"])
    result.update(Prévision=forecast, Stocks=explain_stock(row, paths[sku]))
    state = capture(session, sid, h)
    if sku in dict(state.excluded):
        return result | dict(error=dict(state.excluded)[sku])
    product = next(r for r in state.products if r.item.sku == sku)
    items = tuple(r.item for r in state.products)
    sol = optimize(items, budget, options)
    result["Stocks"]["threshold_days"] = product.threshold
    result["Commande"] = explain_order(row, product.item, product.receipts)
    result["Optimisation"] = explain_plan(product.item, sol, options, budget, items)
    result["excluded"] = dict(state.excluded)
    if action:
        result["Expérience"] = experiment(state, product.item.pid, action, budget, options, sol)
    return result
