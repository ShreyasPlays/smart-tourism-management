"""
Test fixtures. A separate database `smart_tourism_test` is (re)created from
the same SQL scripts before the test session, so tests never touch your
real data.  Run:   cd backend && python -m pytest -v
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config  # noqa: E402
from init_db import install  # noqa: E402

TEST_DB = "smart_tourism_test"


@pytest.fixture(scope="session")
def app():
    install(TEST_DB, sample=True, quiet=True)
    from app import create_app
    application = create_app(Config.database_url(TEST_DB))
    application.config["TESTING"] = True
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


def _login(client, email, password):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.get_json()
    return {"Authorization": f"Bearer {r.get_json()['token']}"}


@pytest.fixture()
def tourist(client):
    return _login(client, "tourist@smarttourism.com", "Tourist@123")


@pytest.fixture()
def admin(client):
    return _login(client, "admin@smarttourism.com", "Admin@123")
