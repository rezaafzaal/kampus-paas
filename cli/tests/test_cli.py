import subprocess

import pytest
import yaml

from kampus.api import file_login, panggil
from kampus.repo import nama_repo, usul_nama


def test_harus_login(kampus):
    r = kampus("apps")
    assert r.exit_code == 1
    assert "Belum login" in r.output


def test_login(kampus):
    r = kampus("login", "https://api.contoh.id/", input="kps_admin\n")
    assert "Masuk sebagai admin" in r.output
    assert file_login().stat().st_mode & 0o077 == 0


def test_login_token_salah(kampus):
    r = kampus("login", "https://api.contoh.id", "--token", "ngasal")
    assert r.exit_code == 1
    assert not file_login().exists()


def test_apps_dan_status(admin):
    assert "Belum ada aplikasi" in admin("apps").output
    panggil("POST", "/v1/apps", json={"name": "hello", "repo": "budi/hello"})
    assert "https://hello.contoh.id" in admin("apps").output
    assert "budi/hello (main)" in admin("status", "hello").output


def test_status_aplikasi_yang_tidak_ada(admin):
    r = admin("status", "hantu")
    assert r.exit_code == 1
    assert "tidak ada" in r.output


def test_init(admin, repo_mahasiswa, server):
    r = admin("init", input="\n")
    assert r.exit_code == 0, r.output
    app = server.app("hello-web")
    assert (app.repo, app.port, app.branch) == ("budi/Hello_Web", 3000, "main")

    workflow = yaml.safe_load((repo_mahasiswa / ".github/workflows/kampus.yml").read_text())
    job = workflow["jobs"]["deploy"]
    assert job["uses"] == "rezaafzaal/kampus-paas/.github/workflows/deploy.yml@main"
    assert job["with"] == {"app": "hello-web", "api": "https://api.contoh.id"}
    # habis init, nama aplikasi tidak perlu ditulis lagi
    assert "budi/Hello_Web" in admin("status").output


def test_init_dua_kali_tidak_apa_apa(admin, repo_mahasiswa):
    admin("init", "--name", "hello")
    assert admin("init", "--name", "hello").exit_code == 0


def test_init_nama_dipakai_repo_lain(admin, repo_mahasiswa):
    panggil("POST", "/v1/apps", json={"name": "hello", "repo": "ani/hello"})
    r = admin("init", "--name", "hello")
    assert r.exit_code == 1
    assert "sudah dipakai" in r.output


def test_init_tanpa_dockerfile(admin, repo_mahasiswa):
    (repo_mahasiswa / "Dockerfile").unlink()
    assert "Dockerfile tidak ada" in admin("init").output


@pytest.mark.parametrize(
    "url", ["https://github.com/budi/web.js", "https://github.com/budi/web.js.git", "git@github.com:budi/web.js.git"]
)
def test_nama_repo_dari_remote(repo_mahasiswa, url):
    subprocess.run(["git", "config", "remote.origin.url", url], check=True)
    assert nama_repo() == "budi/web.js"


def test_usul_nama():
    assert usul_nama("budi/FP_Kelompok.3") == "fp-kelompok-3"
