import webbrowser

import typer

from kampus import repo
from kampus.api import baca_login, berhenti, client, panggil, pesan_error, simpan_login

app = typer.Typer(help="Deploy aplikasi ke KampusPaaS.", no_args_is_help=True, add_completion=False)

WARNA = {"online": "green", "proses": "yellow", "gagal": "red"}


def aplikasi_ini(nama: str | None) -> str:
    """Kalau nama tidak ditulis, ambil dari workflow di folder ini."""
    nama = nama or repo.app_dari_workflow(repo.folder())
    if not nama:
        raise berhenti("Aplikasi yang mana? Tulis namanya, atau jalankan di folder yang sudah kampus init")
    return nama


@app.command()
def login(url: str, token: str = typer.Option(..., prompt=True, hide_input=True)):
    """Login pakai token dari admin."""
    url = url.rstrip("/")
    with client(url) as http:
        r = http.get("/v1/me", headers={"Authorization": f"Bearer {token}"})
    if r.is_error:
        raise berhenti(pesan_error(r))
    simpan_login(url, token)
    print(f"Masuk sebagai {r.json()['name']}")


@app.command()
def init(
    nama: str = typer.Option(None, "--name", help="Jadi alamatnya: <nama>.<domain>"),
    port: int = typer.Option(None, help="Port yang didengarkan aplikasi. Default dari EXPOSE di Dockerfile"),
    health: str = typer.Option("/", help="Alamat yang dicek buat tahu aplikasinya hidup"),
):
    """Daftarkan repo ini dan buat file workflow-nya."""
    root = repo.folder()
    asal = repo.nama_repo()
    branch = repo.git("branch", "--show-current") or "main"
    port = port or repo.port_dockerfile(root) or typer.prompt("Port aplikasi", default=8080, type=int)
    nama = nama or typer.prompt("Nama aplikasi", default=repo.usul_nama(asal))

    data = {"name": nama, "repo": asal, "branch": branch, "port": port, "healthPath": health}
    r = panggil("POST", "/v1/apps", json=data, boleh=(409,))
    if r.status_code == 409:
        # Mungkin pernah init. Boleh lanjut asal memang punya repo ini
        lama = panggil("GET", f"/v1/apps/{nama}", boleh=(403,))
        if lama.is_error or lama.json()["repo"].lower() != asal.lower():
            raise berhenti(f"Nama {nama} sudah dipakai, coba --name yang lain")
        r = lama

    info = panggil("GET", "/v1/info").json()
    file = repo.tulis_workflow(root, app=nama, api=baca_login()["url"], branch=branch, workflow=info["workflow"])
    print(f"{nama} terdaftar, nanti online di {r.json()['url']}")
    print(f"Tinggal push {file.relative_to(root).as_posix()}:")
    print("  git add .github && git commit -m 'deploy ke kampus' && git push")


@app.command()
def apps(all: bool = typer.Option(False, "--all", help="Punya semua orang (khusus admin)")):
    """Daftar aplikasi."""
    data = panggil("GET", "/v1/apps", params={"all": all}).json()
    if not data:
        print("Belum ada aplikasi. Mulai dengan: kampus init")
    for a in data:
        state = a["status"]["state"]
        kolom = [f"{a['name']:<20}", typer.style(f"{state:<14}", fg=WARNA.get(state)), f"v{a['release'] or '-':<4}"]
        if all:
            kolom.append(f"{a['owner']:<16}")
        print(*kolom, a["url"])


@app.command()
def status(nama: str = typer.Argument(None)):
    """Kondisi satu aplikasi."""
    a = panggil("GET", f"/v1/apps/{aplikasi_ini(nama)}").json()
    s = a["status"]
    print(a["name"], typer.style(s["state"], fg=WARNA.get(s["state"])), s["message"])
    print(f"  url    {a['url']}")
    print(f"  rilis  v{a['release'] or '-'}")
    print(f"  repo   {a['repo']} ({a['branch']})")
    print(f"  plan   {a['plan']}, {a['replicas']} replika, port {a['port']}")


@app.command(name="open")
def buka(nama: str = typer.Argument(None)):
    """Buka aplikasinya di browser."""
    webbrowser.open(panggil("GET", f"/v1/apps/{aplikasi_ini(nama)}").json()["url"])
