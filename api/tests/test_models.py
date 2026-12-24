from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from kampus_api.models import App, NewApp

IMAGE = "ghcr.io/budi/hello@sha256:" + "a" * 64


@pytest.mark.parametrize("nama", ["Hello", "a", "api", "halo_dunia", "-halo", "../etc", "halo-"])
def test_nama_aplikasi_ngawur(nama):
    with pytest.raises(ValidationError):
        NewApp(name=nama, repo="budi/hello")


@pytest.mark.parametrize(
    "env",
    [
        {"DB_PASSWORD": "x"},
        {"STRIPE_API_KEY": "x"},
        {"JWT_SECRET": "x"},
        {"DATABASE_URL": "postgres://budi:rahasia@db/app"},
        {"PORT": "80"},
        {"huruf_kecil": "x"},
    ],
)
def test_env_yang_ditolak(env):
    with pytest.raises(ValidationError):
        App(name="hello", repo="budi/hello", owner="budi", env=env)


def test_env_biasa_boleh():
    app = App(name="hello", repo="budi/hello", owner="budi", env={"API_URL": "https://contoh.id/v1"})
    assert app.env["API_URL"] == "https://contoh.id/v1"


def test_nomor_rilis_naik_terus():
    app = App(name="hello", repo="budi/hello", owner="budi")
    for _ in range(25):
        app.rilis(IMAGE, "abc", "budi", datetime.now(UTC))
    assert app.releases[0].number == 25
    assert len(app.releases) == 20
