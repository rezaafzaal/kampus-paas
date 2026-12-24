from kampus.api import file_login, panggil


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
