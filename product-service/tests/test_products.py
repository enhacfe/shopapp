def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"


def test_list_products_returns_seed_data(client):
    res = client.get("/api/products")
    assert res.status_code == 200
    names = [p["name"] for p in res.get_json()]
    assert "Laptop" in names
    assert len(names) == 4


def test_get_single_product(client):
    res = client.get("/api/products/1")
    assert res.status_code == 200
    assert res.get_json()["id"] == 1


def test_get_missing_product_returns_404(client):
    assert client.get("/api/products/999").status_code == 404


def test_create_product(client):
    res = client.post("/api/products", json={"name": "Mouse", "price": 19.99, "stock": 10})
    assert res.status_code == 201
    assert res.get_json()["name"] == "Mouse"


def test_create_product_validation(client):
    assert client.post("/api/products", json={"name": "NoPrice"}).status_code == 400


def test_reserve_stock_decrements(client):
    before = client.get("/api/products/1").get_json()["stock"]
    res = client.post("/api/products/1/reserve", json={"quantity": 2})
    assert res.status_code == 200
    assert res.get_json()["stock"] == before - 2


def test_reserve_too_much_stock_fails(client):
    assert client.post("/api/products/1/reserve", json={"quantity": 1000000}).status_code == 409


def test_cpu_endpoint(client):
    res = client.get("/api/cpu?n=100")
    assert res.status_code == 200
    assert res.get_json()["rounds"] == 100


def test_metrics_endpoint(client):
    client.get("/api/products")
    res = client.get("/metrics")
    assert res.status_code == 200
    assert b"flask_http_request_total" in res.data
