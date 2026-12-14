import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_module  # noqa: E402


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise app_module.requests.HTTPError(str(self.status_code))


PRODUCTS = [
    {"id": 1, "name": "Laptop", "price": 899.99, "stock": 50},
    {"id": 2, "name": "Keyboard", "price": 39.99, "stock": 150},
]
ORDERS = [{"id": 7, "product_id": 1, "product_name": "Laptop", "quantity": 2, "total": 1799.98}]


@pytest.fixture
def client(monkeypatch):
    def fake_get(url, timeout=5):
        if url.endswith("/api/products"):
            return FakeResponse(200, PRODUCTS)
        if url.endswith("/api/orders"):
            return FakeResponse(200, ORDERS)
        if "/api/cpu" in url:
            return FakeResponse(200, {"rounds": 10})
        return FakeResponse(404, {})

    def fake_post(url, json=None, timeout=10):
        if json["product_id"] == "1":
            return FakeResponse(201, {"id": 8, "product_name": "Laptop", "quantity": int(json["quantity"])})
        return FakeResponse(409, {"error": "Not enough stock"})

    monkeypatch.setattr(app_module.requests, "get", fake_get)
    monkeypatch.setattr(app_module.requests, "post", fake_post)
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as c:
        yield c
