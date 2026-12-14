"""Frontend: web UI that calls product-service and order-service."""
import os

import requests
from flask import Flask, flash, redirect, render_template, request, url_for
from prometheus_flask_exporter import PrometheusMetrics

# Change this (e.g. to "2.0") and push to GitHub to demonstrate a rolling update.
VERSION = os.getenv("APP_VERSION", "1.0")

PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://localhost:5001")
ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://localhost:5002")

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-key")
metrics = PrometheusMetrics(app)
metrics.info("frontend_info", "Frontend info", version=VERSION)


@app.context_processor
def inject_version():
    return {"version": VERSION}


def fetch(url):
    try:
        res = requests.get(url, timeout=5)
        res.raise_for_status()
        return res.json(), None
    except requests.RequestException as exc:
        return [], f"Service unavailable: {exc.__class__.__name__}"


@app.route("/")
def index():
    products, error = fetch(f"{PRODUCT_SERVICE_URL}/api/products")
    if error:
        flash(error, "error")
    return render_template("index.html", products=products)


@app.route("/order", methods=["POST"])
def place_order():
    payload = {
        "product_id": request.form.get("product_id"),
        "quantity": request.form.get("quantity", 1),
    }
    try:
        res = requests.post(f"{ORDER_SERVICE_URL}/api/orders", json=payload, timeout=10)
    except requests.RequestException:
        flash("Order service unavailable", "error")
        return redirect(url_for("index"))
    if res.status_code == 201:
        order = res.json()
        flash(f"Order placed: {order['quantity']} x {order['product_name']} (#{order['id']})", "success")
        return redirect(url_for("orders"))
    flash(f"Order failed: {res.json().get('error', 'unknown error')}", "error")
    return redirect(url_for("index"))


@app.route("/orders")
def orders():
    order_list, error = fetch(f"{ORDER_SERVICE_URL}/api/orders")
    if error:
        flash(error, "error")
    return render_template("orders.html", orders=order_list)


@app.route("/stress")
def stress():
    """Passes load through to product-service's CPU endpoint (used for load tests)."""
    data, error = fetch(f"{PRODUCT_SERVICE_URL}/api/cpu?n={request.args.get('n', 20000)}")
    return (data, 200) if not error else ({"error": error}, 503)


@app.route("/health")
def health():
    return {"status": "ok", "service": "frontend", "version": VERSION}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
