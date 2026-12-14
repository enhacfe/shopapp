"""Product service: stores the product catalogue in PostgreSQL."""
import hashlib
import os
import time

from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///products.db")
db = SQLAlchemy(app)
metrics = PrometheusMetrics(app)  # exposes /metrics for Prometheus
metrics.info("product_service_info", "Product service info", version=os.getenv("APP_VERSION", "1.0"))

SEED_PRODUCTS = [
    {"name": "Laptop", "price": 899.99, "stock": 10000},
    {"name": "Headphones", "price": 59.99, "stock": 20000},
    {"name": "Keyboard", "price": 39.99, "stock": 15000},
    {"name": "Monitor", "price": 189.99, "stock": 8000},
]


class Product(db.Model):
    __tablename__ = "products"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "price": self.price, "stock": self.stock}


def seed():
    if Product.query.count() == 0:
        for p in SEED_PRODUCTS:
            db.session.add(Product(**p))
        db.session.commit()


def init_db(retries=30, delay=2):
    """Create tables and seed data, waiting for the database to come up."""
    for attempt in range(1, retries + 1):
        try:
            with app.app_context():
                db.create_all()
                seed()
            return
        except Exception as exc:  # database not ready yet, or another pod seeded first
            print(f"[product-service] DB init attempt {attempt} failed: {exc}", flush=True)
            with app.app_context():
                db.session.rollback()
            time.sleep(delay)
    raise RuntimeError("Could not initialise the database")


@app.route("/health")
def health():
    try:
        db.session.execute(db.text("SELECT 1"))
        return jsonify(status="ok", service="product-service")
    except Exception as exc:
        return jsonify(status="error", detail=str(exc)), 500


@app.route("/api/products", methods=["GET"])
def list_products():
    return jsonify([p.to_dict() for p in Product.query.order_by(Product.id).all()])


@app.route("/api/products/<int:product_id>", methods=["GET"])
def get_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        return jsonify(error="Product not found"), 404
    return jsonify(product.to_dict())


@app.route("/api/products", methods=["POST"])
def create_product():
    data = request.get_json(silent=True) or {}
    if not data.get("name") or data.get("price") is None:
        return jsonify(error="name and price are required"), 400
    product = Product(name=data["name"], price=float(data["price"]), stock=int(data.get("stock", 0)))
    db.session.add(product)
    db.session.commit()
    return jsonify(product.to_dict()), 201


@app.route("/api/products/<int:product_id>/reserve", methods=["POST"])
def reserve_stock(product_id):
    """Called by order-service to take stock for an order."""
    data = request.get_json(silent=True) or {}
    qty = int(data.get("quantity", 1))
    product = db.session.get(Product, product_id)
    if product is None:
        return jsonify(error="Product not found"), 404
    if qty <= 0:
        return jsonify(error="Quantity must be positive"), 400
    if product.stock < qty:
        return jsonify(error="Not enough stock"), 409
    product.stock -= qty
    db.session.commit()
    return jsonify(product.to_dict())


@app.route("/api/cpu")
def cpu_work():
    """CPU-heavy endpoint used to trigger the Horizontal Pod Autoscaler."""
    rounds = min(int(request.args.get("n", 20000)), 200000)
    value = b"shopapp"
    for _ in range(rounds):
        value = hashlib.sha256(value).digest()
    return jsonify(rounds=rounds, hash=value.hex()[:16])


if os.getenv("SKIP_DB_INIT") != "1":
    init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001)
