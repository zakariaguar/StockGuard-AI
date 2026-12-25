"""StockGuard merchant API."""
import logging
from urllib.parse import urlsplit
import hashlib
import os
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select, func, text
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from src import database as db
from src.application import merchant, services as svc
from . import auth
from src.application.indicators import allocation_view, explanation_view
from src.application.catalogue import collection
from src.application.vocabulary import ENGLISH, FIELDS, RISK
from src.explainability.service import explain
from src.forecasting import run_forecast_for_store
from src.optimization import service as plans
from src.preprocessing import (IMPORT_SCHEMAS, commit_import_to_mysql, generate_empty_template_csv_bytes,
                               read_tabular_file, validate_and_clean_dataframe)
from src.simulation import service as simulations
from src.simulation.scenario import EXPERIMENTS
from src.utils import config
from . import schemas as dto, workspaces
from .output import output

app = FastAPI(title="StockGuard AI", docs_url=None, redoc_url=None, openapi_url=None)
api = APIRouter(prefix="/api/v1")
origin_url = os.getenv("PUBLIC_ORIGIN", "").rstrip("/")
if auth.production:
    parsed = urlsplit(origin_url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.path or parsed.username is not None or parsed.query or parsed.fragment or "*" in parsed.netloc:
        raise RuntimeError("Set PUBLIC_ORIGIN to the HTTPS origin")
    if (any(not os.getenv(k, "").strip() for k in ("DB_HOST", "DB_USER", "DB_PASSWORD", "DB_NAME"))
            or os.environ["DB_NAME"].strip().casefold() in ("stockguard_ai", "stockguard_ai_test")):
        raise RuntimeError("Production requires dedicated MySQL credentials")
    origins, hosts = [origin_url], [parsed.hostname]
else:
    origins = ["http://127.0.0.1:5173", "http://localhost:5173"]
    hosts = ["localhost", "127.0.0.1", "testserver"]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type", "X-StockGuard-Request", "X-StockGuard-Profile"],
                   allow_credentials=True)


def error(status, code, fields=None):
    return JSONResponse({"error": {"code": code, "fields": fields or []}}, status_code=status)


@app.middleware("http")
async def secure_requests(request: Request, call_next):
    origin = request.headers.get("origin")
    allowed = origins if auth.production else origins + ["http://"+request.headers.get("host", "")]
    if request.method == "POST":
        limit = 21_000_000 if request.url.path.startswith("/api/v1/imports/") else 100_000
        length = request.headers.get("content-length", "")
        if not length.isdigit() or len(length) > 10 or int(length) > limit or "transfer-encoding" in request.headers:
            return error(413, "upload_too_large")
    if origin and origin not in allowed:
        return error(403, "invalid_origin")
    if "store_id" in request.query_params or "x-store-id" in request.headers:
        return error(403, "server_scope_only")
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'self'; "
        "img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'")
    if auth.production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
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
    logging.error("Database operation failed (%s)", type(exc).__name__)
    return error(503, "database_error")


@app.exception_handler(LookupError)
async def missing(request, exc):
    return error(404, "not_found")


@app.exception_handler(Exception)
async def unexpected(request, exc):
    logging.error("Request failed (%s)", type(exc).__name__)
    return error(500, "internal_error")


@lru_cache(maxsize=1)
def factory():
    engine = db.create_mysql_engine()
    if not auth.production and engine.url.database != "stockguard_ai_test":
        raise HTTPException(503, "database_error")
    return db.create_session_factory(engine)


api.include_router(auth.routes(factory))


def store_code(request: Request, sf=Depends(factory)):
    return auth.current_store(request, sf)


def profile_for(session, shop):
    database = session.get_bind().engine.url.database
    return auth.digest(f"{database}:{shop.id}:{shop.code}")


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
        profile = request.headers.get("x-stockguard-profile")
        if profile and profile != profile_for(s, shop):
            raise HTTPException(401, "sign_in")
        # Hold an independent MySQL advisory lock across the service's own transactions.
        exclusive = (shop.owner_user_id and request.method == "POST" and
                     request.url.path.rsplit("/", 1)[-1] not in ("dashboard", "validate"))
        if not exclusive:
            yield s, shop, sf
            return
        key = {"key": "stockguard:store:"+str(shop.id)}
        with s.get_bind().engine.connect() as guard:
            if not guard.scalar(text("SELECT GET_LOCK(:key,0)"), key):
                raise HTTPException(409, "store_busy")
            try:
                yield s, shop, sf
            finally:
                guard.execute(text("SELECT RELEASE_LOCK(:key)"), key)


Ctx = Annotated[tuple, Depends(context)]
Export = Literal["json", "csv"]
Kind = Literal["products", "suppliers", "sales", "inventory", "purchase_orders"]


@api.get("/health")
def health(sf=Depends(factory)):
    with sf() as s:
        s.execute(select(1))
    return {"status": "ok", "database": "connected", "local_only": not auth.production}


@api.get("/auth/session")
def session_status(request: Request, sf=Depends(factory)):
    if auth.cookie not in request.cookies:
        return {"signed_in": False}
    try:
        auth.current_store(request, sf)
    except HTTPException as exc:
        if exc.status_code != 401:
            raise
        return {"signed_in": False}
    return {"signed_in": True}


@api.get("/onboarding")
def onboarding(ctx: Ctx):
    return output(merchant.readiness(*ctx[:2]))


@api.get("/settings")
def settings(ctx: Ctx, code=Depends(store_code)):
    shop = ctx[1]
    profile = profile_for(ctx[0], shop)
    switchable = code == db.DEMO_STORE_CODE and workspaces.allow_switch(ctx[0], shop)
    return dict(authenticated=bool(shop.owner_user_id), profile=profile, import_workspace=switchable, presets={k: vars(v) for k, v in EXPERIMENTS.items()}, name=shop.name, currency=shop.currency, timezone=shop.timezone,
                demo=shop.is_demo, default_overstock_days=shop.default_overstock_days,
                defaults=dto.Settings(), languages=["fr", "en"])


@api.post("/settings/validate")
def preferences(ctx: Ctx, data: dto.Settings):
    # Preferences are persisted by the local browser, never in the store.
    return data


@api.get("/translations")
def vocabulary(ctx: Ctx):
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
                 format: Export = "json", details: bool = False):
        if sku is not None and not hasattr(model, "product_id") and model is not db.Product:
            raise HTTPException(422, "unsupported_filter")
        if (run_id is not None or horizon is not None) and model is not db.Forecast:
            raise HTTPException(422, "unsupported_filter")
        if horizon is not None:
            horizon = dto.Settings(horizon=horizon).horizon
        data = collection(ctx[0], ctx[1].id, model, offset, limit, sku, run_id, horizon, details)
        return output(data, format)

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
def template(ctx: Ctx, kind: Kind, language: Literal["en", "fr"] | None = None):
    name = IMPORT_SCHEMAS[kind].template_filename
    payload = generate_empty_template_csv_bytes(kind)
    if language:
        labels = merchant.FRENCH_COLUMNS if language == "fr" else merchant.ENGLISH_COLUMNS
        fields = IMPORT_SCHEMAS[kind].all_columns
        payload = (",".join(labels.get(k, k) for k in fields)+"\n").encode()
        if language == "en":
            name = kind+"_template.csv"
    return Response(payload, media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@api.post("/imports/demo")
def reload_demo(ctx: Ctx):
    raise HTTPException(403, "forbidden")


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
        if name.lower().endswith(".xlsx"):
            import io
            import zipfile
            with zipfile.ZipFile(io.BytesIO(raw)) as workbook:
                entries = workbook.infolist()
                if len(entries) > 1000 or sum(x.file_size for x in entries) > 60_000_000:
                    raise ValueError("File size")
        frame, ext = read_tabular_file(raw, filename=name)
        if len(frame) > 100_000 or len(frame.columns) > 100:
            raise ValueError("File size")
        frame = merchant.import_columns(frame)
        result = validate_and_clean_dataframe(frame, kind)
    except Exception:
        raise HTTPException(422, "invalid_file") from None
    if shop.owner_user_id and kind == "inventory" and not result.cleaned_df.empty:
        if result.cleaned_df["last_counted_at"].isna().any():
            raise HTTPException(422, "count_date_required")
    if shop.owner_user_id and not result.cleaned_df.empty and "is_demo_generated" in result.cleaned_df:
        result.cleaned_df["is_demo_generated"] = False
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
    owner = shop.owner_user_id
    s.rollback()
    saved = commit_import_to_mysql(sf, sid, result, name, ext, uploaded_by=owner)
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
    targets = data.skus
    owner = shop.owner_user_id
    if owner:
        end = s.scalar(select(func.max(db.Sale.sale_date)).where(db.Sale.store_id == sid))
        eligible = merchant.eligible_products(s, sid, end) if end else []
        targets = [sku for sku in eligible if not data.skus or sku in data.skus]
        if not targets:
            raise HTTPException(422, "insufficient_history")
    s.rollback()
    rid, result, count = run_forecast_for_store(sf, sid, skus=targets, val_days=data.validation_days,
                                               test_days=data.test_days, models_dir=config.get_app_paths().models)
    if owner:
        return {"count": count, "products": len(targets)}
    return output(dict(run_id=rid, results=result, count=count))


def stock_route(kind):
    def analyze(ctx: Ctx, data: dto.Stock, format: Export = "json"):
        return output(svc.portfolio(*ctx[:2], data, kind), format)
    api.add_api_route("/"+kind, analyze, methods=["POST"], name="calculate_"+kind)


for kind in ("stockouts", "overstock", "replenishment"):
    stock_route(kind)


@api.post("/optimization")
def optimize(ctx: Ctx, data: dto.Plan, format: Export = "json"):
    return output(merchant.shopping_list(*ctx[:2], allocation_view(svc.plan(ctx[0], ctx[1].id, data))), format)


@api.post("/simulation")
def simulate(ctx: Ctx, data: dto.Simulation, format: Export = "json"):
    return output(svc.simulate(ctx[0], ctx[1].id, data), format)


@api.get("/optimization")
@api.get("/simulation")
def history(ctx: Ctx, request: Request):
    service = plans if request.url.path.endswith("/optimization") else simulations
    rows = service.history(ctx[0], ctx[1].id)
    return output([dict(dict(row._mapping), created_at=row[2]) for row in rows])


@api.get("/optimization/{run_id}")
def archive(ctx: Ctx, run_id: str, format: Export = "json"):
    return output(merchant.shopping_list(*ctx[:2], allocation_view(plans.load_plan(ctx[0], ctx[1].id, run_id))), format)


@api.get("/simulation/{key}")
def experiment(ctx: Ctx, key: int, format: Export = "json"):
    return output(simulations.load(ctx[0], ctx[1].id, key)[1], format)


@api.post("/explainability")
def explanation(ctx: Ctx, data: dto.Explanation):
    result = explain(ctx[0], ctx[1].id, data.sku, data.horizon, *data.params(), data.action)
    result["advice"]["confidence"] = merchant.reliability(result["advice"].get("wape"))
    return output(explanation_view(result))


@api.post("/comparison")
def comparison(ctx: Ctx, data: dto.Comparison, format: Export = "json", section: Literal["totals","rows"]="totals"):
    return output(svc.benchmark(*ctx[:2], data), format, section)


@api.get("/forecasts/series")
def series(ctx: Ctx, sku: str, horizon: int = 30, run_id: str | None = None,
           format: Export = "json", wape: int = Query(50, ge=1, le=1000)):
    try:
        settings = dto.Settings(horizon=horizon, wape=wape)
        data = svc.forecast_details(*ctx[:2], sku, settings.horizon, run_id, settings.policy().wape_limit)
    except LookupError:
        raise HTTPException(404, "series_not_found")
    data["confidence"] = merchant.reliability(data["rows"][0]["wape"] if data["rows"] else None)
    return output(data, format)


app.include_router(api)
