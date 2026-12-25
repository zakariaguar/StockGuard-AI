"""Application services independent of the transport and the presentation."""
from collections import defaultdict
from datetime import timedelta

from sqlalchemy import func, select, update

from src.database import Alert, Forecast, ImportRecord, Inventory, Product, Sale, Supplier
from src.evaluation.backtesting import history_state, observations, windows
from src.evaluation.comparison import compare, prepare_policies, summary
from src.forecasting.service import DEMO_UCI_CLOSED_WEEKDAYS, load_store_sales_dataframe
from src.inventory.service import analyze, record
from src.optimization import preparation
from src.optimization.metrics import report
from src.optimization.service import history, load_plan, save_plan
from src.optimization.solver import optimize
from src.simulation import snapshot, service
from src.simulation.engine import run
from src.simulation.comparison import differences
from src.simulation.scenario import Scenario
from src.simulation.sensitivity import sweep

from . import indicators, merchant


def overview(s, shop, h, rules):
    sid = shop.id
    catalog = s.execute(select(Product.sku, Product.purchase_cost, Inventory.quantity_on_hand)
                        .outerjoin(Inventory, (Inventory.product_id == Product.id) & (Inventory.store_id == sid))
                        .where(Product.store_id == sid, Product.is_active.is_(True))).all()
    value = sum(c*q for _, c, q in catalog) if catalog and all(q is not None and c is not None
                                                              for _, c, q in catalog) else None
    origin = s.scalar(select(func.max(Sale.sale_date)).where(Sale.store_id == sid))
    updates = [s.scalar(select(func.max(col)).where(cls.store_id == sid)) for cls, col in (
        (ImportRecord, ImportRecord.created_at), (Forecast, Forecast.forecast_created_at),
        (Inventory, Inventory.updated_at))]
    rows, paths = analyze(s, sid, h, rules) if origin else ([], {})
    for row in rows:
        row.update(confidence=merchant.reliability(row.get("wape")), decision=merchant.describe(row))
    valid = [r for r in rows if r["run"]]
    for row in valid:
        row["demand"] = sum(day.demand for day in paths[row["sku"]])
        row["below_safety"] = row["available"] < row["safety"]
    hist, future = {}, defaultdict(float)
    if origin:
        series = s.execute(select(Sale.sale_date, func.sum(Sale.quantity_sold)).join(Product, Product.id == Sale.product_id)
            .where(Sale.store_id == sid, Product.store_id == sid, Product.is_active.is_(True),
                   Sale.sale_date > origin-timedelta(days=60)).group_by(Sale.sale_date)).all()
        hist = {dt: float(q) for dt, q in sorted(series)}
    for path in paths.values():
        for d in path:
            future[d.date] += float(d.demand)
    plan = None
    runs = {r["sku"]: r["run"] for r in valid}
    for rid, _, _ in history(s, sid):
        data = load_plan(s, sid, rid)
        if (data["origin"] == str(origin) and data["horizon"] == h and
                {r["sku"]: r["forecast"] for r in data["rows"]} == runs):
            plan = dict(data, rid=rid)
            break
    demand = sum(future.values()) if valid else None
    lost = float(sum(r["lost"] for r in valid))
    needs = [r["order_qty"] for r in valid if r["order_qty"] is not None]
    groups = indicators.overview_groups(valid)
    summary = dict(demand=demand, service=100*(1-lost/demand) if demand else None,
                   order_count=sum(bool(q) for q in needs) if needs else None,
                   capital=sum(r["capital"] for r in valid) if valid else None,
                   order_units=sum(needs) if needs else None)
    summary.update({name: len(group) if valid else None for name, group in groups.items()})
    priority = sorted((r for r in valid if r["risk"] != "Normal" or r["order_qty"]),
                      key=indicators.priority_key)
    return dict(overview_groups=groups, chart=indicators.demand_series(hist, future),
                queue=[r["sku"] for r in priority], metrics=summary, count=len(catalog), value=value, origin=origin, updated=max(filter(None, updates), default=None),
                rows=rows, valid=valid, hist=hist, future=dict(future), plan=plan)

def portfolio(s, shop, request, kind):
    rows, paths = analyze(s, shop.id, request.horizon, request.policy())
    products = {p.sku: (p, name) for p, name in s.execute(
        select(Product, Supplier.name).outerjoin(Supplier, (Supplier.id == Product.supplier_id)
                                                 & (Supplier.store_id == shop.id))
        .where(Product.store_id == shop.id))}
    key = "surplus_risk" if kind == "overstock" else "risk"
    filtered = []
    for r in rows:
        p, supplier = products[r["sku"]]
        if ((request.levels and r[key] not in request.levels)
                or (request.skus and p.sku not in request.skus)
                or (request.suppliers and supplier not in request.suppliers)
                or request.search.casefold() not in (p.sku+" "+p.name).casefold()):
            continue
        filtered.append(r)
    count = 0
    if request.record_alerts:
        count = record(s, shop.id, filtered)
        s.commit()
    result = []
    for r in filtered:
        p, supplier = products[r["sku"]]
        q = r.get("order_qty")
        result.append(dict(r, decision=merchant.describe(r), confidence=merchant.reliability(r.get("wape")),
                           supplier=supplier, priority=p.priority_level, minimum=p.min_order_qty,
                           maximum=p.max_order_qty, cost=q*p.purchase_cost if q is not None else None,
                           arrival=r["order_date"]+timedelta(days=r["lead"]+1) if r.get("order_date") else None,
                           projected=max(0, paths[p.sku][-1].remaining-r["target"]) if r["run"] else None))
    valid = [r for r in result if r["run"]]
    for r in valid:
        trajectory = paths[r["sku"]]
        r["demand"] = sum(d.demand for d in trajectory)
        r["daily_mean"] = r["demand"] / len(trajectory)
        r["urgent"] = bool(r["order_qty"] and r["order_date"] == r["origin"])
    needs = [r for r in valid if r["order_qty"] is not None]
    summary = dict(evaluated=len(valid),
                   risk=sum(r["risk"] != "Normal" for r in valid) if valid else None,
                   below=sum(r["available"] < r["safety"] for r in valid) if valid else None,
                   lost=sum(r["lost"] for r in valid) if valid else None,
                   excess_count=sum(bool(r["excess"]) for r in valid) if valid else None,
                   units=sum(r["excess"] for r in valid) if valid else None,
                   capital=sum(r["capital"] for r in valid) if valid else None,
                   total=sum(r["total_value"] for r in valid) if valid and len(valid) == len(result) else None,
                   orders=sum(bool(r["order_qty"]) for r in needs) if needs else None,
                   urgent=sum(r["urgent"] for r in needs) if needs else None,
                   quantity=sum(r["order_qty"] for r in needs) if needs else None,
                   cost=sum(r["cost"] for r in needs) if needs else None)
    daily = {r["sku"]: [dict(vars(day), daily_state=indicators.daily_state(day, r["safety"]))
                        for day in paths.get(r["sku"], ())] for r in result}
    return dict(summary=summary, rows=result, views=indicators.stock_views(result), paths=daily,
                alerts_recorded=count)


def resolve(s, sid, alert_id):
    result = s.execute(update(Alert).where(Alert.store_id == sid, Alert.id == alert_id,
                       Alert.is_resolved.is_(False)).values(is_resolved=True, resolved_at=func.now()))
    if not result.rowcount:
        raise LookupError
    s.commit()


def plan(s, sid, req):
    items, gaps = preparation.prepare(s, sid, req.horizon)
    budget, options = req.params()
    solution = optimize(items, budget, options, req.timeout)
    data = report(items, budget, options, solution, gaps)
    if req.persist:
        data["run_id"] = save_plan(s, sid, items, gaps, budget, options, solution, req.timeout)
        s.commit()
    return data


def simulate(s, sid, req):
    state = snapshot.capture(s, sid, req.horizon)
    scenario = Scenario(**req.scenario.model_dump())
    budget, options = req.params()
    result = run(state, scenario, budget, options, req.timeout)
    result["sensitivity"] = {f: sweep(state, f, budget, options, req.timeout, scope=scenario)
                             for f in req.factors}
    if req.save_as is not None:
        result["id"] = service.save(s, sid, req.save_as, state, result)
        s.commit()
    return result


def benchmark(s, shop, req):
    df, _ = load_store_sales_dataframe(s, shop.id)
    if df.empty or not req.policies or (req.backtest and req.shock):
        raise ValueError("Invalid comparison")
    closed = tuple(DEMO_UCI_CLOSED_WEEKDAYS) if shop.is_demo else ()
    h = req.horizon
    dates = windows(df, h, req.end or max(df.sale_date), req.count, closed) if req.backtest else [None]
    results, totals, detail, gaps = {}, [], [], {}
    for origin in dates:
        state, past = (history_state(df, shop.id, origin, h, closed) if origin
                       else (snapshot.capture(s, shop.id, h), df))
        prepared = prepare_policies(state, past, closed, req.policies)
        actual = observations(df, state, closed) if origin else None
        d = str(state.products[0].item.origin)
        reports = compare(state, prepared, *req.params(), actual, req.shock)
        results[d] = reports
        reference = next(iter(reports.values()))["metrics"]
        gaps[d] = {p: differences(reference, report["metrics"]) for p, report in reports.items()}
        totals.extend(dict(origin=d, **row) for row in summary(reports))
        detail.extend(dict(origin=d, policy=p, **row) for p, r in reports.items() for row in r["rows"])
    return dict(results=results, totals=totals, rows=detail, gaps=gaps, reference=req.policies[0])


def forecast_details(s, shop, sku, horizon, run_id, wape_limit=.5):
    from src.forecasting import prepare_daily_series

    sales, ids = load_store_sales_dataframe(s, shop.id)
    if sku not in ids:
        raise LookupError
    observed = []
    if not sales.empty:
        observed = prepare_daily_series(
            sales[sales.sku == sku], tuple(DEMO_UCI_CLOSED_WEEKDAYS) if shop.is_demo else (),
            sales.sale_date.max(), sales.sale_date.unique()).tail(90)
    base = (Forecast.store_id == shop.id, Forecast.product_id == ids[sku])
    runs = list(s.scalars(select(Forecast.run_id).where(*base, Forecast.horizon_days == horizon)
                          .group_by(Forecast.run_id).order_by(func.max(Forecast.id).desc())))
    if run_id and run_id not in runs:
        raise LookupError
    chosen = run_id or next(iter(runs), None)
    rows = s.execute(select(Forecast.target_date, Forecast.predicted_qty, Forecast.model_name,
                            Forecast.mae, Forecast.rmse, Forecast.wape)
                     .where(*base, Forecast.run_id == chosen, Forecast.horizon_days == horizon)
                     .order_by(Forecast.target_date)).mappings().all()
    totals = dict(s.execute(select(Forecast.horizon_days, func.sum(Forecast.predicted_qty))
                   .where(*base, Forecast.run_id == chosen)
                   .group_by(Forecast.horizon_days)
                   .having(func.count(Forecast.id) == Forecast.horizon_days)).all())
    return dict(sku=sku, observed=observed, runs=runs, run_id=chosen, totals=totals,
                rows=[dict(r) for r in rows], **indicators.forecast_view(observed, rows, wape_limit))
