from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from kampus_api.auth import hash_token
from kampus_api.main import create_app
from kampus_api.models import PLANS
from kampus_api.settings import Settings

ADMIN = "kps_admin"


class Klien:
    def __init__(self, http, token):
        self.http = http
        self.token = token

    def __call__(self, method, path, **json):
        headers = {"Authorization": f"Bearer {self.token}"}
        return self.http.request(method, path, headers=headers, json=json or None)


@pytest.fixture
def http(store):
    settings = Settings(admin_token_sha256=hash_token(ADMIN), app_url="https://{name}.contoh.id", max_apps=2)
    with TestClient(create_app(settings, store)) as client:
        yield client


@pytest.fixture
def admin(http):
    return Klien(http, ADMIN)


@pytest.fixture
def budi(http, admin):
    return Klien(http, admin("POST", "/v1/users", name="budi").json()["token"])


@pytest.fixture
def ani(http, admin):
    return Klien(http, admin("POST", "/v1/users", name="ani").json()["token"])


def test_healthz(http):
    assert http.get("/healthz").json() == {"ok": True}


def test_harus_login(http):
    assert http.get("/v1/apps").status_code == 401
    assert Klien(http, "kps_ngasal")("GET", "/v1/me").status_code == 401


def test_user_biasa_tidak_bisa_nambah_user(budi):
    assert budi("POST", "/v1/users", name="cici").status_code == 403


def test_token_dicabut(admin, budi):
    assert budi("GET", "/v1/me").json() == {"name": "budi", "admin": False}
    assert admin("DELETE", "/v1/users/budi").status_code == 204
    assert budi("GET", "/v1/me").status_code == 401


def test_token_asli_tidak_disimpan(store, budi):
    isi = (store.path / "users/budi.yaml").read_text()
    assert budi.token not in isi


def test_daftar_aplikasi(budi):
    r = budi("POST", "/v1/apps", name="hello", repo="budi/hello", port=3000)
    assert r.status_code == 201
    assert r.json()["url"] == "https://hello.contoh.id"
    assert r.json()["release"] is None
    assert [a["name"] for a in budi("GET", "/v1/apps").json()] == ["hello"]


def test_nama_sudah_dipakai(budi, ani):
    budi("POST", "/v1/apps", name="hello", repo="budi/hello")
    assert ani("POST", "/v1/apps", name="hello", repo="ani/hello").status_code == 409


def test_batas_jumlah_aplikasi(budi):
    for n in ("satu", "dua"):
        assert budi("POST", "/v1/apps", name=n, repo="budi/x").status_code == 201
    assert budi("POST", "/v1/apps", name="tiga", repo="budi/x").status_code == 403


def test_tidak_bisa_utak_atik_punya_orang(budi, ani, admin):
    budi("POST", "/v1/apps", name="hello", repo="budi/hello")
    assert ani("GET", "/v1/apps/hello").status_code == 403
    assert ani("PATCH", "/v1/apps/hello", port=1234).status_code == 403
    assert ani("DELETE", "/v1/apps/hello").status_code == 403
    assert ani("GET", "/v1/apps?all=true").status_code == 403
    assert [a["owner"] for a in admin("GET", "/v1/apps?all=true").json()] == ["budi"]


def test_ubah_env(budi):
    budi("POST", "/v1/apps", name="hello", repo="budi/hello")
    budi("PATCH", "/v1/apps/hello", env={"A": "1", "B": "2"})
    r = budi("PATCH", "/v1/apps/hello", env={"A": None, "C": "3"})
    assert r.json()["env"] == {"B": "2", "C": "3"}


def test_env_rahasia_ditolak(budi):
    budi("POST", "/v1/apps", name="hello", repo="budi/hello")
    r = budi("PATCH", "/v1/apps/hello", env={"DB_PASSWORD": "x"})
    assert r.status_code == 422
    assert "rahasia" in r.json()["detail"]


def test_replika_ikut_plan(budi, admin):
    budi("POST", "/v1/apps", name="hello", repo="budi/hello")
    assert budi("PATCH", "/v1/apps/hello", replicas=2).status_code == 422
    assert budi("PATCH", "/v1/apps/hello", plan="small").status_code == 403
    assert admin("PATCH", "/v1/apps/hello", plan="small").status_code == 200
    assert budi("PATCH", "/v1/apps/hello", replicas=2).json()["replicas"] == 2


def test_hapus(budi):
    budi("POST", "/v1/apps", name="hello", repo="budi/hello")
    assert budi("DELETE", "/v1/apps/hello").status_code == 204
    assert budi("GET", "/v1/apps/hello").status_code == 404


def test_plan_sama_dengan_chart():
    chart = yaml.safe_load((Path(__file__).parents[2] / "charts/app/values.yaml").read_text())
    assert {n: p["maxReplicas"] for n, p in chart["plans"].items()} == PLANS
