import os
import sys
import tempfile

import pytest

# Use a throwaway SQLite file for unit tests instead of PostgreSQL
_db_file = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file}"
os.environ["SKIP_DB_INIT"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app, db, seed  # noqa: E402


@pytest.fixture
def client():
    with app.app_context():
        db.drop_all()
        db.create_all()
        seed()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c
