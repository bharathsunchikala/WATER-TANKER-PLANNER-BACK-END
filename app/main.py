"""JalMitra v1. The older browser demo remains available at its original paths."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.api import create_app as legacy_app
from app.api_v1.endpoints import demo, orders
from app.core.config import Settings
from app.db.engine import initialize
from app.ml.train_model import load_models
from app.schemas.v1 import Error
from app.services.errors import DemoError
from app.settings import Settings as LegacySettings


def create_app(settings=None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(api):
        api.state.settings = settings
        api.state.models = load_models()
        api.state.engine = initialize(settings.url)
        try:
            yield
        finally:
            api.state.engine.dispose()

    api = FastAPI(
        title="JalMitra AI",
        version="1.0.0",
        lifespan=lifespan,
        openapi_url="/api/v1/openapi.json",
        description="Simulated water management. Create a demo session and authorize with its session_token.",
    )
    api.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.origins),
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Supplier-Token"],
    )

    @api.middleware("http")
    async def prevent_caching(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "no-store"
        elif response.status_code == 304 or response.headers.get("content-type", "").startswith("text/html"):
            # Radix injects a style element to lock scrolling while a dialog is open.
            policy = response.headers.get("Content-Security-Policy")
            if policy:
                response.headers["Content-Security-Policy"] = (
                    policy + "; style-src-elem 'self' 'unsafe-inline'"
                )
        return response

    @api.exception_handler(DemoError)
    async def failed(request: Request, error: DemoError):
        return JSONResponse({"detail": error.message}, status_code=error.status)

    @api.exception_handler(IntegrityError)
    async def conflict(request, error):
        return JSONResponse({"detail": "Conflicting update. Refresh and retry."}, status_code=409)

    @api.exception_handler(RequestValidationError)
    async def invalid(request, error):
        return JSONResponse(
            {"detail": [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in error.errors()]},
            status_code=422,
        )

    errors = {code: {"model": Error} for code in (401, 403, 404, 409)}
    api.include_router(demo.router, prefix="/api/v1", tags=["Water management"], responses=errors)
    api.include_router(orders.router, prefix="/api/v1", tags=["Tankers"], responses=errors)
    api.mount("/", legacy_app(LegacySettings()))
    return api


app = create_app()
