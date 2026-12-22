"""Local-only API. No public authentication or authorization system."""
import hashlib
import os
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from src import database as db
from src.application import services as svc
from src.application.vocabulary import ENGLISH, FIELDS, RISK
from src.explainability.service import explain
from src.forecasting import run_forecast_for_store
from src.optimization import service as plans
from src.preprocessing import (IMPORT_SCHEMAS, commit_import_to_mysql, generate_empty_template_csv_bytes,
                               read_tabular_file, validate_and_clean_dataframe, load_demo_uci_into_mysql)
from src.simulation import service as simulations
from src.simulation.scenario import EXPERIMENTS
from src.utils import config
from . import schemas as dto, workspaces
from .output import output

app = FastAPI(title="StockGuard AI • Local only", version="1.0")
api = APIRouter(prefix="/api/v1")
origins = ["http://127.0.0.1:5173", "http://localhost:5173"]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type", "X-StockGuard-Workspace"], allow_credentials=False)


def error(status, code, fields=None):
    return JSONResponse({"error": {"code": code, "fields": fields or []}}, status_code=status)


@app.middleware("http")
async def local_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin not in origins + ["http://"+request.headers.get("host", "")]:
        return error(403, "invalid_origin")
    if "store_id" in request.query_params or "x-store-id" in request.headers:
        return error(403, "server_scope_only")
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return error(422, "validation", [e["loc"] for e in exc.errors()])


@app.exception_handler(HTTPException)
async def rejected(request, exc):
    return error(exc.status_code, exc.detail)


@app.exception_handler(ValueError)
async def domain_error(request, exc):
    return error(422, "invalid_inputs_or_missing_data")


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return error(409, "data_conflict")


@app.exception_handler(SQLAlchemyError)
async def db_error(request, exc):
    return error(503, "database_error")


@app.exception_handler(Exception)
async def unexpected(request, exc):
    return error(500, "internal_error")


@lru_cache(maxsize=1)
def factory():
    return db.create_session_factory(db.create_mysql_engine())


def store_code():
    # Future authentication boundary. Never resolve a tenant from request data.
    return os.getenv("STOCKGUARD_LOCAL_STORE") or db.DEMO_STORE_CODE


def context(request: Request, sf=Depends(factory), code=Depends(store_code)):
    with sf() as s:
        shop = s.scalar(select(db.Store).where(db.Store.code == code))
        if shop is None:
            raise HTTPException(404, "store_not_found")
        scope = request.headers.get("x-stockguard-workspace")
        if scope is not None:
            if scope != "local" or code != db.DEMO_STORE_CODE or not shop.is_demo:
                raise HTTPException(403, "invalid_workspace")
            shop = workspaces.local_store(s)
            if shop is None:
                raise HTTPException(409, "workspace_unavailable")
        yield s, shop, sf


Ctx = Annotated[tuple, Depends(context)]
Export = Literal["json", "csv"]
Kind = Literal["products", "suppliers", "sales", "inventory", "purchase_orders"]


@api.get("/health")
def health(ctx: Ctx):
    return {"status": "ok", "database": "connected", "local_only": True}


@api.get("/settings")
def settings(ctx: Ctx, code=Depends(store_code)):
    shop = ctx[1]
    # Namespace browser preferences without accepting a client-supplied store.
    database = ctx[0].get_bind().engine.url.database
    profile = hashlib.sha256(f"{database}:{shop.id}:{shop.code}".encode()).hexdigest()
    switchable = code == db.DEMO_STORE_CODE and workspaces.allow_switch(ctx[0], shop)
    return dict(profile=profile, import_workspace=switchable, presets={k: vars(v) for k, v in EXPERIMENTS.items()}, name=shop.name, currency=shop.currency, timezone=shop.timezone,
                demo=shop.is_demo, default_overstock_days=shop.default_overstock_days,
                defaults=dto.Settings(), languages=["fr", "en"])


@api.post("/settings/validate")
def preferences(data: dto.Settings):
    # Preferences are persisted by the local browser, never in the store.
    return data


@api.get("/translations")
def vocabulary():
    return dict(en=ENGLISH, fields=FIELDS, levels=RISK)


@api.get("/dashboard")
def dashboard(ctx: Ctx, horizon: int = 30):
    return output(svc.overview(*ctx[:2], dto.Settings(horizon=horizon).horizon, dto.Settings().policy()))


@api.post("/dashboard")
def configured_dashboard(ctx: Ctx, data: dto.Settings):
    return output(svc.overview(*ctx[:2], data.horizon, data.policy()))


def register_collection(path, model):
    def get_rows(ctx: Ctx, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=25000),
                 sku: str | None = None, run_id: str | None = None, horizon: int | None = None,
                 format: Export = "json"):
        s, shop, _ = ctx
        stmt = select(model).where(model.store_id == shop.id)
        if hasattr(model, "product_id"):
            stmt = stmt.join(db.Product, (db.Product.id == model.product_id)
                             & (db.Product.store_id == shop.id))
        if sku is not None:
            if not hasattr(model, "product_id") and model != db.Product:
                raise HTTPException(422, "unsupported_filter")
            stmt = stmt.where(db.Product.sku == sku)
        if run_id is not None or horizon is not None:
            if model != db.Forecast:
                raise HTTPException(422, "unsupported_filter")
            if run_id is not None:
                stmt = stmt.where(model.run_id == run_id)
            if horizon is not None:
                stmt = stmt.where(model.horizon_days == dto.Settings(horizon=horizon).horizon)
        records = s.scalars(stmt.order_by(model.id.desc()).offset(offset).limit(limit+1)).all()
        rows = [{c.key: getattr(row, c.key) for c in model.__table__.columns
                 if c.key not in ("store_id", "user_id")} for row in records[:limit]]
        if model is db.Inventory:
            for row in rows:
                stock, reserved = row["quantity_on_hand"], row["quantity_reserved"]
                row["available"] = stock - reserved if stock >= reserved else None
        return output(dict(rows=rows, has_more=len(records)>limit, offset=offset), format)
    api.add_api_route("/"+path, get_rows, methods=["GET"], name="list_"+path)


for route, entity in (("products", db.Product), ("suppliers", db.Supplier), ("sales", db.Sale),
                      ("inventory", db.Inventory), ("purchase-orders", db.PurchaseOrder),
                      ("imports", db.ImportRecord), ("forecasts", db.Forecast), ("alerts", db.Alert)):
    register_collection(route, entity)


@api.post("/alerts/{alert_id}/resolve")
def resolve(ctx: Ctx, alert_id: int):
    try:
        svc.resolve(ctx[0], ctx[1].id, alert_id)
    except LookupError:
        raise HTTPException(404, "unresolved_alert_not_found")
    return {"resolved": True}


@api.get("/templates/{kind}")
def template(kind: Kind):
    name = IMPORT_SCHEMAS[kind].template_filename
    return Response(generate_empty_template_csv_bytes(kind), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@api.post("/imports/demo")
def reload_demo(ctx: Ctx, confirm: bool = False):
    s, shop, sf = ctx
    if not confirm or not shop.is_demo or shop.code != db.DEMO_STORE_CODE:
        raise HTTPException(403, "demo_confirmation_required")
    sid = shop.id
    s.rollback()
    return output(load_demo_uci_into_mysql(sf, store_id=sid))


def missing_dependencies(session, store_id, validation):
    """Check foreign references in the destination, never across stores."""
    frame = validation.cleaned_df
    if frame.empty:
        return {}
    missing = {}
    for column, model, key, resource in (
        ("supplier_code", db.Supplier, db.Supplier.code, "suppliers"),
        ("sku", db.Product, db.Product.sku, "products"),
    ):
        if column not in frame or resource == validation.import_type:
            continue
        required = set(frame[column].dropna())
        if not required:
            continue
        existing = set(session.scalars(select(key).where(model.store_id == store_id)))
        absent = sorted(required - existing)
        if absent:
            missing[resource] = absent
    return missing


@api.post("/imports/{kind}")
def upload(ctx: Ctx, kind: Kind, file: UploadFile, confirm_digest: str | None = None):
    s, shop, sf = ctx
    sid = shop.id
    name = (file.filename or "").replace(chr(92), "/").split("/")[-1]
    raw = file.file.read(20_000_001)
    if len(raw) > 20_000_000:
        raise HTTPException(413, "upload_too_large")
    database = s.get_bind().engine.url.database
    digest = hashlib.sha256(f"{database}/{sid}/{kind}/{name}/".encode()+raw).hexdigest()
    try:
        frame, ext = read_tabular_file(raw, filename=name)
        result = validate_and_clean_dataframe(frame, kind)
    except Exception:
        raise HTTPException(422, "invalid_file") from None
    missing = missing_dependencies(s, sid, result)
    if confirm_digest is None:
        return output(dict(missing=missing, report=result.to_report_dict(), preview=result.cleaned_df.head(10),
                           ready=result.is_ready_to_commit and not shop.is_demo and not missing, digest=digest))
    if shop.is_demo:
        raise HTTPException(403, "demo_preview_only")
    if digest != confirm_digest or not result.is_ready_to_commit:
        raise HTTPException(409, "preview_mismatch_or_invalid")
    if missing:
        raise HTTPException(409, "missing_dependencies")
    s.rollback()
    saved = commit_import_to_mysql(sf, sid, result, name, ext)
    # The importer counts duplicate file rows among rejected rows.
    return output(dict(**vars(saved), ignored_count=result.rows_rejected))


@api.post("/forecasts")
def forecast(ctx: Ctx, data: dto.ForecastRun):
    s, shop, sf = ctx
    sid = shop.id
    if data.skus:
        allowed = set(s.scalars(select(db.Product.sku).where(db.Product.store_id == sid)))
        if not set(data.skus) <= allowed:
            raise HTTPException(404, "unknown_sku")
    s.rollback()
    rid, result, count = run_forecast_for_store(sf, sid, skus=data.skus, val_days=data.validation_days,
                                               test_days=data.test_days, models_dir=config.get_app_paths().models)
    return output(dict(run_id=rid, results=result, count=count))


def stock_route(kind):
    def analyze(ctx: Ctx, data: dto.Stock, format: Export = "json"):
        return output(svc.portfolio(*ctx[:2], data, kind), format)
    api.add_api_route("/"+kind, analyze, methods=["POST"], name="calculate_"+kind)


for kind in ("stockouts", "overstock", "replenishment"):
    stock_route(kind)


@api.post("/optimization")
def optimize(ctx: Ctx, data: dto.Plan, format: Export = "json"):
    return output(svc.plan(ctx[0], ctx[1].id, data), format)


@api.post("/simulation")
def simulate(ctx: Ctx, data: dto.Simulation, format: Export = "json"):
    return output(svc.simulate(ctx[0], ctx[1].id, data), format)


@api.get("/optimization")
@api.get("/simulation")
def history(ctx: Ctx, request: Request):
    service = plans if request.url.path.endswith("/optimization") else simulations
    return output([dict(row._mapping) for row in service.history(ctx[0], ctx[1].id)])


@api.get("/optimization/{run_id}")
def archive(ctx: Ctx, run_id: str, format: Export = "json"):
    return output(plans.load_plan(ctx[0], ctx[1].id, run_id), format)


@api.get("/simulation/{key}")
def experiment(ctx: Ctx, key: int, format: Export = "json"):
    return output(simulations.load(ctx[0], ctx[1].id, key)[1], format)


@api.post("/explainability")
def explanation(ctx: Ctx, data: dto.Explanation):
    return output(explain(ctx[0], ctx[1].id, data.sku, data.horizon, *data.params(), data.action))


@api.post("/comparison")
def comparison(ctx: Ctx, data: dto.Comparison, format: Export = "json", section: Literal["totals","rows"]="totals"):
    return output(svc.benchmark(*ctx[:2], data), format, section)


@api.get("/forecasts/series")
def series(ctx: Ctx, sku: str, horizon: int = 30, run_id: str | None = None, format: Export = "json"):
    try:
        data = svc.forecast_details(*ctx[:2], sku, dto.Settings(horizon=horizon).horizon, run_id)
    except LookupError:
        raise HTTPException(404, "series_not_found")
    return output(data, format)


app.include_router(api)
