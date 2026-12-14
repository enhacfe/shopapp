def test_health(client):
    assert client.get("/health").status_code == 200


def test_list_orders_initially_empty(client):
    res = client.get("/api/orders")
    assert res.status_code == 200
    assert res.get_json() == []


def test_create_order_success(client, fake_product_service):
    res = client.post("/api/orders", json={"product_id": 1, "quantity": 3})
    assert res.status_code == 201
    body = res.get_json()
    assert body["product_name"] == "Laptop"
    assert body["total"] == 300.0
    assert fake_product_service["value"] == 7
    assert len(client.get("/api/orders").get_json()) == 1


def test_create_order_unknown_product(client, fake_product_service):
    assert client.post("/api/orders", json={"product_id": 42, "quantity": 1}).status_code == 404


def test_create_order_not_enough_stock(client, fake_product_service):
    assert client.post("/api/orders", json={"product_id": 1, "quantity": 50}).status_code == 409


def test_create_order_validation(client):
    assert client.post("/api/orders", json={}).status_code == 400
    assert client.post("/api/orders", json={"product_id": 1, "quantity": 0}).status_code == 400


def test_product_service_down(client, monkeypatch):
    import app as app_module

    def boom(*args, **kwargs):
        raise app_module.requests.ConnectionError("down")

    monkeypatch.setattr(app_module.requests, "get", boom)
    assert client.post("/api/orders", json={"product_id": 1, "quantity": 1}).status_code == 503
