"""Locust load test for ShopApp.

Interactive (web UI on port 8089):
    locust -f load/locustfile.py --host http://$(minikube ip):30080
Headless, three workload levels:
    ./scripts/run-locust.sh before-hpa
"""
import random

from locust import HttpUser, between, task


class ShopUser(HttpUser):
    wait_time = between(0.5, 2)

    @task(5)
    def browse_products(self):
        self.client.get("/", name="GET / (products)")

    @task(2)
    def view_orders(self):
        self.client.get("/orders", name="GET /orders")

    @task(1)
    def place_order(self):
        self.client.post(
            "/order",
            data={"product_id": random.randint(1, 4), "quantity": 1},
            name="POST /order",
        )

    @task(3)
    def heavy_request(self):
        # CPU-heavy call through frontend -> product-service (makes the HPA react)
        self.client.get("/stress?n=20000", name="GET /stress")
