import subprocess

import pytest
from fastapi.testclient import TestClient
from kampus_api.argocd import ArgoCD
from kampus_api.auth import hash_token
from kampus_api.main import create_app
from kampus_api.settings import Settings
from kampus_api.store import Store
from typer.testing import CliRunner

from kampus import api as kampus_api_client
from kampus import cli

IMAGE = "ghcr.io/budi/hello@sha256:"


@pytest.fixture
def server(tmp_path, monkeypatch):
    """API sungguhan, cuma tanpa jaringan dan tanpa cluster."""
    bare, awal = tmp_path / "tenants.git", tmp_path / "awal"
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    for perintah in (
        ["init", "-q", "--bare", "-b", "main", bare],
        ["clone", "-q", bare, awal],
        ["-C", awal, "commit", "-q", "--allow-empty", "-m", "awal"],
        ["-C", awal, "push", "-q", "origin", "HEAD:main"],
    ):
        subprocess.run([*git, *perintah], check=True, capture_output=True)

    store = Store(str(bare), tmp_path / "kerja", max_age=0)
    settings = Settings(admin_token_sha256=hash_token("kps_admin"), app_url="https://{name}.contoh.id")
    app = create_app(settings, store, github=None, argocd=ArgoCD(kube=None))
    for modul in (kampus_api_client, cli):
        monkeypatch.setattr(modul, "client", lambda url: TestClient(app, base_url=url))
    monkeypatch.setenv("KAMPUS_CONFIG", str(tmp_path / "login.json"))
    return store


@pytest.fixture
def kampus(server):
    def jalankan(*args, **lain):
        return CliRunner().invoke(cli.app, [str(a) for a in args], **lain)

    return jalankan


@pytest.fixture
def admin(kampus):
    assert kampus("login", "https://api.contoh.id", "--token", "kps_admin").exit_code == 0
    return kampus


@pytest.fixture
def repo_mahasiswa(tmp_path, monkeypatch):
    folder = tmp_path / "Hello_Web"
    folder.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=folder, check=True)
    subprocess.run(
        ["git", "config", "remote.origin.url", "https://github.com/budi/Hello_Web.git"], cwd=folder, check=True
    )
    (folder / "Dockerfile").write_text("FROM node:22-alpine\nEXPOSE 3000\n")
    monkeypatch.chdir(folder)
    return folder
