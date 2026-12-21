"""Centralized application configuration for VerifiAI backend."""

import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base configuration loaded from environment variables."""

    APP_NAME = "VerifiAI"
    FULL_PRODUCT_NAME = "VerifiAI – AI News Detection and Verification Platform"
    TAGLINE = "Know the facts before you share."
    ACADEMIC_TITLE = (
        "AI-Powered Fake News Detection and Real-Time News Verification System "
        "Using NLP and Machine Learning"
    )
    APP_VERSION = "1.0.0"

    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = FLASK_ENV == "development"
    TESTING = False
    PORT = int(os.getenv("PORT", "5000"))

    # Database
    MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
    MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "verifiai_db")

    # Security & JWT
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-insecure-jwt-secret-change-in-prod-32chars")
    JWT_TOKEN_LOCATION = ["cookies", "headers"]
    JWT_ACCESS_COOKIE_NAME = "verifiai_access_token"
    JWT_REFRESH_COOKIE_NAME = "verifiai_refresh_token"
    JWT_COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
    JWT_COOKIE_SAMESITE = "Lax"
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_CSRF_IN_COOKIES = True
    JWT_ACCESS_CSRF_COOKIE_NAME = "csrf_access_token"
    JWT_REFRESH_CSRF_COOKIE_NAME = "csrf_refresh_token"
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=30)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=7)

    # CORS
    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")

    # Request limits
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB max request body

    # External Verification
    GOOGLE_FACT_CHECK_API_KEY = os.getenv("GOOGLE_FACT_CHECK_API_KEY", "").strip()
    REQUEST_TIMEOUT_SECONDS = 8
    MAX_EVIDENCE_RESULTS = 8

    # Paths
    MODEL_DIR = str((BASE_DIR / os.getenv("MODEL_DIR", "models")).resolve())
    DATASET_DIR = str((BASE_DIR / "datasets").resolve())

    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    # Admin seeding
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

    @classmethod
    def validate(cls):
        """Validate critical environment settings at startup."""
        errors = []
        if cls.FLASK_ENV == "production":
            if (
                not cls.JWT_SECRET_KEY
                or "change-this" in cls.JWT_SECRET_KEY
                or "dev-insecure" in cls.JWT_SECRET_KEY
                or len(cls.JWT_SECRET_KEY) < 32
            ):
                errors.append("JWT_SECRET_KEY must be a strong secret (>=32 chars) in production.")
        if not cls.MONGO_URI:
            errors.append("MONGO_URI is required.")
        if not cls.MONGO_DB_NAME:
            errors.append("MONGO_DB_NAME is required.")
        if errors:
            raise RuntimeError("Configuration validation failed: " + " ".join(errors))


class TestConfig(Config):
    """Test configuration."""

    FLASK_ENV = "testing"
    DEBUG = False
    TESTING = True
    JWT_SECRET_KEY = "test-secret-key-for-verifiai-testing-32chars"
    JWT_COOKIE_CSRF_PROTECT = False
    RATELIMIT_ENABLED = False
