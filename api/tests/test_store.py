import subprocess

import yaml

from kampus_api.models import App
from kampus_api.store import Store


def app(name="hello"):
    return App(name=name, repo="budi/hello", owner="budi", port=3000)


def test_simpan_dan_baca_lagi(store, remote, tmp_path):
    def edit():
        store.save_app(app())
        return "hello: daftar"

    store.change("budi", edit)

    lain = Store(str(remote), tmp_path / "lain")
    lain.refresh()
    assert lain.app("hello") == app()
    log = subprocess.run(["git", "log", "-1", "--format=%an|%s", "main"], cwd=remote, capture_output=True, text=True)
    assert log.stdout.strip() == "budi|hello: daftar"


def test_nama_kolom_cocok_sama_chart(store):
    store.save_app(app())
    isi = yaml.safe_load((store.path / "apps/hello/app.yaml").read_text())
    assert isi["healthPath"] == "/"
    assert isi["port"] == 3000
    assert "image" not in isi  # belum pernah deploy


def test_ada_yang_push_duluan(store, remote, tmp_path):
    lain = Store(str(remote), tmp_path / "lain")
    percobaan = 0

    def edit():
        nonlocal percobaan
        percobaan += 1
        if percobaan == 1:

            def edit_lain():
                lain.save_app(app("duluan"))
                return "duluan: daftar"

            lain.change("ani", edit_lain)
        store.save_app(app())
        return "hello: daftar"

    store.change("budi", edit)
    assert percobaan == 2
    assert {a.name for a in store.apps()} == {"duluan", "hello"}


def test_tidak_ada_perubahan_tidak_bikin_commit(store):
    sebelum = store.head()
    assert store.change("budi", lambda: "kosong") == sebelum


def test_edit_gagal_tidak_ninggalin_sisa(store):
    def edit():
        store.save_app(app())
        raise RuntimeError

    try:
        store.change("budi", edit)
    except RuntimeError:
        pass
    store.refresh()
    assert store.apps() == []
