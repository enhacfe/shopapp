def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json()["service"] == "frontend"


def test_index_lists_products(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"Laptop" in res.data
    assert b"Keyboard" in res.data


def test_orders_page(client):
    res = client.get("/orders")
    assert res.status_code == 200
    assert b"1799.98" in res.data


def test_place_order_success_redirects_to_orders(client):
    res = client.post("/order", data={"product_id": "1", "quantity": "2"}, follow_redirects=True)
    assert res.status_code == 200
    assert b"Order placed" in res.data


def test_place_order_failure_shows_error(client):
    res = client.post("/order", data={"product_id": "2", "quantity": "999"}, follow_redirects=True)
    assert b"Order failed" in res.data


def test_stress_endpoint(client):
    assert client.get("/stress?n=10").status_code == 200


def test_index_when_product_service_down(client, monkeypatch):
    import app as app_module

    def boom(*args, **kwargs):
        raise app_module.requests.ConnectionError("down")

    monkeypatch.setattr(app_module.requests, "get", boom)
    res = client.get("/")
    assert res.status_code == 200
    assert b"Service unavailable" in res.data
