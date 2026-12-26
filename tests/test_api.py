
import sys
from pathlib import Path

# Add the project root to Python's import path.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_or_root_endpoint():
    response = client.get("/")
    assert response.status_code in (200, 404)


def test_openapi_documentation():
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert "paths" in response.json()


def test_api_routes_are_registered():
    paths = app.openapi()["paths"]
    assert any("/api/orders" in path for path in paths)
    assert any("/api/support" in path for path in paths)
