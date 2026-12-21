"""Main FastAPI application factory and Uvicorn entry point for VerifiAI."""

import logging
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import PyMongoError
from slowapi.errors import RateLimitExceeded
import uvicorn

from config import Config
from database import ensure_indexes, init_db
from extensions import limiter
from middleware.auth import apply_security_headers
from ml.model_registry import ModelRegistryManager
from routes.admin_routes import admin_router
from routes.auth_routes import auth_router
from routes.prediction_routes import predictions_router
from routes.public_routes import public_router
from routes.user_feature_routes import user_features_router
from routes.verification_routes import verification_router
from utils.responses import error_response


def create_app(config_class=Config, db_client_override=None) -> FastAPI:
    """Create and configure the VerifiAI FastAPI application."""
    config_class.validate()

    logging.basicConfig(
        level=getattr(logging, config_class.LOG_LEVEL.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger = logging.getLogger("verifiai")

    app = FastAPI(
        title=config_class.FULL_PRODUCT_NAME,
        version=config_class.APP_VERSION,
        description=config_class.ACADEMIC_TITLE,
        docs_url="/api/v1/docs",
        redoc_url="/api/v1/redoc",
        openapi_url="/api/v1/openapi.json",
    )

    app.state.limiter = limiter
    app.state.csrf_protect = getattr(config_class, "JWT_COOKIE_CSRF_PROTECT", True)
    limiter.enabled = getattr(config_class, "RATELIMIT_ENABLED", True)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[config_class.FRONTEND_URL],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Initialize MongoDB & indexes
    db = init_db(
        config_class.MONGO_URI,
        config_class.MONGO_DB_NAME,
        client_override=db_client_override,
    )
    try:
        ensure_indexes(db)
    except PyMongoError as exc:
        logger.warning("Could not ensure MongoDB indexes at startup: %s", exc.__class__.__name__)

    # Load trained Joblib models into memory once
    app.state.model_registry = ModelRegistryManager(config_class.MODEL_DIR)

    # Register routers
    app.include_router(public_router)
    app.include_router(auth_router)
    app.include_router(predictions_router)
    app.include_router(verification_router)
    app.include_router(user_features_router)
    app.include_router(admin_router)

    @app.middleware("http")
    async def add_security_headers_and_size_limit(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > config_class.MAX_CONTENT_LENGTH:
            return error_response(
                "Request payload exceeds maximum allowed size (2 MB).", 413
            )
        response = await call_next(request)
        return apply_security_headers(response)

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(_request: Request, _exc: RateLimitExceeded):
        return error_response("Too many requests. Please slow down and try again shortly.", 429)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException):
        return error_response(str(exc.detail or "Request error."), exc.status_code)

    @app.exception_handler(PyMongoError)
    async def db_error_handler(_request: Request, exc: PyMongoError):
        logger.error("Database error: %s", exc.__class__.__name__)
        return error_response("Database service is temporarily unavailable.", 503)

    @app.exception_handler(Exception)
    async def unexpected_error_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled server error: %s", exc.__class__.__name__)
        return error_response("An unexpected internal error occurred.", 500)

    return app


app = create_app()

if __name__ == "__main__":
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=Config.PORT,
        reload=Config.DEBUG,
    )
