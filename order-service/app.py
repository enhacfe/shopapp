"""Order service: creates orders and talks to product-service to check and reserve stock."""
import os
import time
from datetime import datetime, timezone

import requests
from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from prometheus_flask_exporter import PrometheusMetrics

PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://localhost:5001")

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///orders.db")
db = SQLAlchemy(app)
metrics = PrometheusMetrics(app)
metrics.info("order_service_info", "Order service info", version=os.getenv("APP_VERSION", "1.0"))


class Order(db.Model):
    __tablename__ = "orders"
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, nullable=False)
    product_name = db.Column(db.String(100), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    total = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "total": round(self.total, 2),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


def init_db(retries=30, delay=2):
    for attempt in range(1, retries + 1):
        try:
            with app.app_context():
                db.create_all()
            return
        except Exception as exc:
            print(f"[order-service] DB init attempt {attempt} failed: {exc}", flush=True)
            time.sleep(delay)
    raise RuntimeError("Could not initialise the database")


@app.route("/health")
def health():
    try:
        db.session.execute(db.text("SELECT 1"))
        return jsonify(status="ok", service="order-service")
    except Exception as exc:
        return jsonify(status="error", detail=str(exc)), 500


@app.route("/api/orders", methods=["GET"])
def list_orders():
    orders = Order.query.order_by(Order.id.desc()).limit(50).all()
    return jsonify([o.to_dict() for o in orders])


@app.route("/api/orders", methods=["POST"])
def create_order():
    data = request.get_json(silent=True) or {}
    try:
        product_id = int(data["product_id"])
        quantity = int(data.get("quantity", 1))
    except (KeyError, TypeError, ValueError):
        return jsonify(error="product_id and quantity are required"), 400
    if quantity <= 0:
        return jsonify(error="Quantity must be positive"), 400

    # 1. Look up the product in product-service
    try:
        res = requests.get(f"{PRODUCT_SERVICE_URL}/api/products/{product_id}", timeout=5)
    except requests.RequestException:
        return jsonify(error="Product service unavailable"), 503
    if res.status_code == 404:
        return jsonify(error="Product not found"), 404
    product = res.json()

    # 2. Reserve the stock in product-service
    try:
        reserve = requests.post(
            f"{PRODUCT_SERVICE_URL}/api/products/{product_id}/reserve",
            json={"quantity": quantity},
            timeout=5,
        )
    except requests.RequestException:
        return jsonify(error="Product service unavailable"), 503
    if reserve.status_code != 200:
        return jsonify(error=reserve.json().get("error", "Could not reserve stock")), reserve.status_code

    # 3. Save the order
    order = Order(
        product_id=product_id,
        product_name=product["name"],
        quantity=quantity,
        total=product["price"] * quantity,
    )
    db.session.add(order)
    db.session.commit()
    return jsonify(order.to_dict()), 201


if os.getenv("SKIP_DB_INIT") != "1":
    init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002)
