from fastapi.testclient import TestClient

from kampus_api.main import create_app
from kampus_api.settings import Settings


def test_healthz():
    client = TestClient(create_app(Settings()))
    assert client.get("/healthz").json() == {"ok": True}
