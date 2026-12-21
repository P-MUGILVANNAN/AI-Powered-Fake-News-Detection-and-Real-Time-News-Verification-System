"""Public health and model performance routes for FastAPI."""

from fastapi import APIRouter, Request

from config import Config
from database import check_db_health
from utils.responses import success_response

public_router = APIRouter(prefix="/api/v1", tags=["Public"])


@public_router.get("/health", summary="Public health check")
def health(request: Request):
    """Minimal public health endpoint (no secrets or filesystem paths)."""
    db_health = check_db_health()
    registry = getattr(request.app.state, "model_registry", None)
    models_ready = registry.is_available() if registry else False
    return success_response(
        {
            "app": Config.APP_NAME,
            "version": Config.APP_VERSION,
            "status": "ok" if db_health["connected"] else "degraded",
            "database": db_health["status"],
            "modelsAvailable": models_ready,
        },
        "Service health retrieved.",
    )


@public_router.get("/public/model-performance", summary="Public ML evaluation metrics")
def public_model_performance(request: Request):
    """Return genuine trained model evaluation metrics, or an unavailable state."""
    registry = getattr(request.app.state, "model_registry", None)
    summary = registry.get_metrics_summary() if registry else None
    if not summary:
        return success_response(
            {
                "available": False,
                "message": (
                    "Trained ML models are not yet available. Place Fake.csv and True.csv in "
                    "backend/datasets/ and run 'python -m ml.train_model'."
                ),
            },
            "Model metrics unavailable.",
        )
    return success_response(
        {"available": True, **summary},
        "Public model performance retrieved.",
    )
