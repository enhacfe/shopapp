import os
import sys
import tempfile

import pytest

_db_file = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file}"
os.environ["SKIP_DB_INIT"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app, db  # noqa: E402


@pytest.fixture
def client():
    with app.app_context():
        db.drop_all()
        db.create_all()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


@pytest.fixture
def fake_product_service(monkeypatch):
    """Replace HTTP calls to product-service with fakes, so unit tests run in isolation."""
    import app as app_module

    stock = {"value": 10}

    def fake_get(url, timeout=5):
        if url.endswith("/api/products/1"):
            return FakeResponse(200, {"id": 1, "name": "Laptop", "price": 100.0, "stock": stock["value"]})
        return FakeResponse(404, {"error": "Product not found"})

    def fake_post(url, json=None, timeout=5):
        qty = json["quantity"]
        if qty > stock["value"]:
            return FakeResponse(409, {"error": "Not enough stock"})
        stock["value"] -= qty
        return FakeResponse(200, {"id": 1, "stock": stock["value"]})

    monkeypatch.setattr(app_module.requests, "get", fake_get)
    monkeypatch.setattr(app_module.requests, "post", fake_post)
    return stock
