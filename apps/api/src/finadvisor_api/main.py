from pathlib import Path
from uuid import uuid4

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from alembic.util import CommandError
from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import (
    http_exception_handler as default_http_exception_handler,
)
from fastapi.exception_handlers import (
    request_validation_exception_handler as default_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

<<<<<<< HEAD
from finadvisor_api.accounting import router as accounting_api_router
from finadvisor_api.admin_api import router as admin_api_router
from finadvisor_api.agent import router as agent_router
from finadvisor_api.analysis import router as analysis_router
from finadvisor_api.auth import router as auth_router
from finadvisor_api.billing import router as billing_router
from finadvisor_api.calculations import router as calculations_router
from finadvisor_api.chat import router as chat_router
from finadvisor_api.commission import router as commission_router
=======
from finadvisor_api.accounting import reports_router
from finadvisor_api.accounting import router as accounting_api_router
from finadvisor_api.admin_api import router as admin_api_router
from finadvisor_api.advisor import router as advisor_router
from finadvisor_api.agent import router as agent_router
from finadvisor_api.analysis import router as analysis_router
from finadvisor_api.analytics import router as analytics_router
from finadvisor_api.auth import router as auth_router
from finadvisor_api.billing import router as billing_router
from finadvisor_api.businesses import router as businesses_router
from finadvisor_api.calculations import router as calculations_router
from finadvisor_api.chat import router as chat_router
from finadvisor_api.commission import router as commission_router
from finadvisor_api.competitor_advice import router as competitor_advice_router
from finadvisor_api.competitors import router as competitors_router
from finadvisor_api.config import settings
from finadvisor_api.database import engine
>>>>>>> loop/work
from finadvisor_api.documents import router as documents_router
from finadvisor_api.feedback_advice import router as feedback_advice_router
from finadvisor_api.feedback_analysis import router as feedback_analysis_router
from finadvisor_api.feedback_import import router as feedback_import_router
from finadvisor_api.growth_plan import router as growth_plan_router
from finadvisor_api.investor_brief import router as investor_brief_router
from finadvisor_api.investor_verification import router as investor_verification_router
from finadvisor_api.lead_magnet import router as lead_magnet_router
from finadvisor_api.legacy.audit import audit_middleware
from finadvisor_api.legacy.errors import http_exception_handler, validation_exception_handler
from finadvisor_api.legacy.rate_limit import rate_limit_middleware
from finadvisor_api.legacy.routers.accounting import router as accounting_router
from finadvisor_api.legacy.routers.admin import router as admin_router
from finadvisor_api.legacy.routers.agent import router as legacy_agent_router
from finadvisor_api.legacy.routers.analysis import router as legacy_analysis_router
from finadvisor_api.legacy.routers.auth import router as legacy_auth_router
from finadvisor_api.legacy.routers.calculations import router as legacy_calculations_router
from finadvisor_api.legacy.routers.dashboard import router as dashboard_router
from finadvisor_api.legacy.routers.exports import router as exports_router
from finadvisor_api.legacy.routers.investors import router as investors_router
from finadvisor_api.legacy.routers.me import router as me_router
from finadvisor_api.legacy.routers.plans import router as legacy_plans_router
from finadvisor_api.legacy.routers.protected import router as protected_router
from finadvisor_api.legacy.routers.wizard import router as wizard_router
from finadvisor_api.market_brief import router as market_brief_router
from finadvisor_api.marketing_advisor import router as marketing_advisor_router
from finadvisor_api.marketplace import router as marketplace_router
from finadvisor_api.plans import router as plans_router
from finadvisor_api.pricing import router as pricing_router
from finadvisor_api.referrals import router as referrals_router
from finadvisor_api.research import router as research_router
from finadvisor_api.sectors import router as sectors_router
from finadvisor_api.support import router as support_router
from finadvisor_api.surveys import advisor_router as survey_advisor_router
from finadvisor_api.surveys import router as surveys_router
from finadvisor_api.team import router as team_router
from finadvisor_api.telegram import router as telegram_router
from finadvisor_api.weekly_digest import router as weekly_digest_router

if settings.sentry_dsn:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        integrations=[FastApiIntegration()],
        send_default_pii=False,
        traces_sample_rate=0.0,
    )

app = FastAPI(title="FinAdvisor API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_allowed_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    if settings.environment in {"prod", "production"}:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


async def handle_http_exception(request: Request, exc: HTTPException) -> Response:
    if request.url.path.startswith("/api/v1/"):
        return await http_exception_handler(request, exc)
    return await default_http_exception_handler(request, exc)


async def handle_validation_exception(request: Request, exc: RequestValidationError) -> Response:
    if request.url.path.startswith("/api/v1/"):
        return await validation_exception_handler(request, exc)
    return await default_validation_exception_handler(request, exc)


app.add_exception_handler(HTTPException, handle_http_exception)
app.add_exception_handler(RequestValidationError, handle_validation_exception)
app.middleware("http")(rate_limit_middleware)
app.middleware("http")(audit_middleware)
app.include_router(auth_router)
<<<<<<< HEAD
app.include_router(billing_router)
app.include_router(admin_api_router)
app.include_router(accounting_api_router)
=======
app.include_router(advisor_router)
app.include_router(advisor_router, prefix="/advisors")
app.include_router(billing_router)
app.include_router(businesses_router)
app.include_router(admin_api_router)
app.include_router(analytics_router)
app.include_router(accounting_api_router)
app.include_router(team_router)
app.include_router(weekly_digest_router)
app.include_router(telegram_router)
app.include_router(reports_router)
>>>>>>> loop/work
app.include_router(agent_router)
app.include_router(analysis_router)
app.include_router(chat_router)
app.include_router(commission_router)
<<<<<<< HEAD
=======
app.include_router(competitors_router)
app.include_router(competitor_advice_router)
>>>>>>> loop/work
app.include_router(documents_router)
app.include_router(feedback_import_router)
app.include_router(feedback_analysis_router)
app.include_router(feedback_advice_router)
app.include_router(growth_plan_router)
app.include_router(marketplace_router)
app.include_router(investor_verification_router)
app.include_router(investor_brief_router)
app.include_router(lead_magnet_router)
app.include_router(market_brief_router)
app.include_router(marketing_advisor_router)
app.include_router(support_router)
app.include_router(survey_advisor_router)
app.include_router(surveys_router)
app.include_router(calculations_router)
app.include_router(plans_router)
app.include_router(pricing_router)
app.include_router(research_router)
app.include_router(referrals_router)
app.include_router(sectors_router)
for router in (
    accounting_router,
    admin_router,
    dashboard_router,
    exports_router,
    investors_router,
    wizard_router,
    legacy_auth_router,
    legacy_calculations_router,
    legacy_agent_router,
    legacy_analysis_router,
    legacy_plans_router,
    me_router,
    protected_router,
):
    app.include_router(router, prefix="/api/v1")


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid4()))
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, exc: Exception):
    if settings.sentry_dsn:
        import sentry_sdk

        sentry_sdk.capture_exception(exc)
    if not request.url.path.startswith("/api/v1/"):
        raise exc
    request_id = getattr(request.state, "request_id", "unknown")
    return JSONResponse(
        status_code=500,
        content={
            "code": "internal_error",
            "message": "Internal server error",
            "details": {},
            "request_id": request_id,
        },
    )


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def readiness_check() -> JSONResponse:
    checks = {"database": "ok", "redis": "ok", "migrations": "ok"}
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        checks["database"] = "error"

    try:
        Redis.from_url(settings.redis_url, socket_connect_timeout=1).ping()
    except RedisError:
        checks["redis"] = (
            "fallback"
            if settings.environment not in {"prod", "production"}
            else "error"
        )

    try:
        migration_config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
        script = ScriptDirectory.from_config(migration_config)
        with engine.connect() as connection:
            current = MigrationContext.configure(connection).get_current_revision()
        if current != script.get_current_head():
            checks["migrations"] = "pending"
    except (CommandError, SQLAlchemyError, OSError, ValueError):
        checks["migrations"] = "error"

    redis_ready = checks["redis"] in {"ok", "fallback"}
    ready = checks["database"] == "ok" and redis_ready and checks["migrations"] == "ok"
    return JSONResponse(
        status_code=200 if ready else 503,
        content={"status": "ok" if ready else "not_ready", "checks": checks},
    )


@app.get("/api/v1/health")
async def health(request: Request):
    return {"status": "ok", "request_id": request.state.request_id}
