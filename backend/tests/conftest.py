"""Pytest fixtures for VerifiAI FastAPI backend test suite."""

import sys
from pathlib import Path
import mongomock
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from werkzeug.security import generate_password_hash

# Ensure backend root is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from config import TestConfig
from ml.train_model import train_all_models
from repositories.user_repository import create_user


@pytest.fixture()
def trained_model_dir(tmp_path):
    """Create a small synthetic dataset in tmp_path ONLY for automated ML tests."""
    ds_dir = tmp_path / "datasets"
    ds_dir.mkdir()
    model_dir = tmp_path / "models"
    model_dir.mkdir()

    fake_rows = [
        {
            "title": f"Shocking secret conspiracy revealed item {i}",
            "text": f"Unbelievable fabricated hoax secret agenda exposed by anonymous blog {i}!",
            "subject": "News",
            "date": "2017-01-01",
        }
        for i in range(25)
    ]
    true_rows = [
        {
            "title": f"Senate committee approves annual budget bill {i}",
            "text": f"Lawmakers voted in Washington on Tuesday to pass the bipartisan infrastructure measure {i}.",
            "subject": "politicsNews",
            "date": "2017-02-01",
        }
        for i in range(25)
    ]
    pd.DataFrame(fake_rows).to_csv(ds_dir / "Fake.csv", index=False)
    pd.DataFrame(true_rows).to_csv(ds_dir / "True.csv", index=False)

    train_all_models(dataset_dir=ds_dir, model_dir=model_dir, version="v1", sync_db=False)
    return model_dir


@pytest.fixture()
def app_and_db(trained_model_dir):
    """Create FastAPI test app backed by mongomock and temporary trained models."""
    class LocalTestConfig(TestConfig):
        MODEL_DIR = str(trained_model_dir)

    mock_client = mongomock.MongoClient()
    app = create_app(config_class=LocalTestConfig, db_client_override=mock_client)
    db = mock_client[LocalTestConfig.MONGO_DB_NAME]

    create_user(
        "Test Admin",
        "admin@test.local",
        generate_password_hash("AdminPass123", method="pbkdf2:sha256"),
        role="admin",
    )
    create_user(
        "Test User",
        "user@test.local",
        generate_password_hash("UserPass123", method="pbkdf2:sha256"),
        role="user",
    )

    return app, db


@pytest.fixture()
def client(app_and_db):
    app, _ = app_and_db
    return TestClient(app)


def auth_headers(client: TestClient, email: str, password: str) -> dict:
    """Helper to log in and return Authorization header."""
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    token = resp.json()["data"]["accessToken"]
    return {"Authorization": f"Bearer {token}"}
