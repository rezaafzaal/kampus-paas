from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from kampus_api.argocd import ArgoCD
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
        return self.http.request(method, path, headers=headers, json=json)


@pytest.fixture
def http(store, github):
    settings = Settings(admin_token_sha256=hash_token(ADMIN), app_url="https://{name}.contoh.id", max_apps=2)
    with TestClient(create_app(settings, store, github, ArgoCD(kube=None))) as client:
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


def image(huruf, repo="budi/hello"):
    return f"ghcr.io/{repo}@sha256:" + huruf * 64


@pytest.fixture
def hello(budi):
    budi("POST", "/v1/apps", name="hello", repo="budi/Hello")


@pytest.fixture
def actions(http, token_github):
    """Klien yang login sebagai workflow GitHub Actions."""
    return lambda **claims: Klien(http, token_github(**claims))


def test_deploy_dari_actions(hello, actions, budi, store):
    r = actions()("POST", "/v1/apps/hello/deploys", image=image("a"), commit="c0ffee1")
    assert r.status_code == 202
    assert r.json() == {"release": 1, "url": "https://hello.contoh.id"}
    app = store.app("hello")
    assert app.image == image("a")
    assert app.repo_id == 123
    assert budi("GET", "/v1/apps/hello").json()["release"] == 1


def test_actions_bisa_lihat_status_aplikasinya_sendiri(hello, actions):
    assert actions()("GET", "/v1/apps/hello").json()["status"]["state"] == "tidak-diketahui"
    assert actions(repository="jahat/hello")("GET", "/v1/apps/hello").status_code == 403


def test_deploy_ditolak(hello, actions, budi):
    kirim = {"image": image("a"), "commit": "c0ffee1"}
    assert actions(repository="jahat/hello")("POST", "/v1/apps/hello/deploys", **kirim).status_code == 403
    assert actions(ref="refs/heads/dev")("POST", "/v1/apps/hello/deploys", **kirim).status_code == 403
    assert budi("POST", "/v1/apps/hello/deploys", **kirim).status_code == 403
    assert actions()("POST", "/v1/apps/lain/deploys", **kirim).status_code == 404


@pytest.mark.parametrize(
    "gambar",
    [image("a", "jahat/hello"), image("a", "budi/hello-palsu"), "ghcr.io/budi/hello:latest", "docker.io/budi/hello"],
)
def test_image_harus_dari_repo_sendiri(hello, actions, gambar):
    r = actions()("POST", "/v1/apps/hello/deploys", image=gambar, commit="c0ffee1")
    assert r.status_code == 422


def test_rollback(hello, actions, budi, store):
    for huruf in "abc":
        actions()("POST", "/v1/apps/hello/deploys", image=image(huruf), commit="c0ffee1")
    assert budi("POST", "/v1/apps/hello/rollback").json()["release"] == 4
    assert store.app("hello").image == image("b")
    assert budi("POST", "/v1/apps/hello/rollback", to=1).json()["release"] == 5
    assert store.app("hello").image == image("a")
    riwayat = budi("GET", "/v1/apps/hello/releases").json()
    assert [r["number"] for r in riwayat] == [5, 4, 3, 2, 1]
    assert riwayat[0]["by"] == "budi"


def test_rollback_tanpa_rilis_lama(hello, actions, budi):
    assert budi("POST", "/v1/apps/hello/rollback").status_code == 409
    actions()("POST", "/v1/apps/hello/deploys", image=image("a"), commit="c0ffee1")
    assert budi("POST", "/v1/apps/hello/rollback").status_code == 409


def test_plan_sama_dengan_chart():
    chart = yaml.safe_load((Path(__file__).parents[2] / "charts/app/values.yaml").read_text())
    assert {n: p["maxReplicas"] for n, p in chart["plans"].items()} == PLANS
