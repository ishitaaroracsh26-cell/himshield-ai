# =============================================================================
# HIMSHIELD AI — Automated Test Suite
# =============================================================================
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def test_client(tmp_path_factory):
    """Spin up an isolated FastAPI TestClient using a temporary SQLite DB."""
    tmp_dir = tmp_path_factory.mktemp("himshield_test")
    db_file = tmp_dir / "test_himshield.db"
    upload_dir = tmp_dir / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    os.environ["DATABASE_URL"] = ""
    os.environ["DEMO_MODE"] = "true"
    os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-32bytes"
    os.environ["GEMINI_API_KEY"] = ""
    os.environ["IMD_API_KEY"] = ""
    os.environ["IMD_JWT_TOKEN"] = ""

    from backend.core.config import get_settings
    get_settings.cache_clear()
    settings = get_settings()
    settings.sqlite_path = str(db_file)
    settings.upload_dir = str(upload_dir)

    from fastapi.testclient import TestClient
    from backend.main import create_app

    app = create_app()
    with TestClient(app) as client:
        yield client
