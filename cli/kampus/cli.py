import webbrowser

import typer

from kampus.api import berhenti, client, panggil, pesan_error, simpan_login

app = typer.Typer(help="Deploy aplikasi ke KampusPaaS.", no_args_is_help=True, add_completion=False)

WARNA = {"online": "green", "proses": "yellow", "gagal": "red"}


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
def status(nama: str):
    """Kondisi satu aplikasi."""
    a = panggil("GET", f"/v1/apps/{nama}").json()
    s = a["status"]
    print(a["name"], typer.style(s["state"], fg=WARNA.get(s["state"])), s["message"])
    print(f"  url    {a['url']}")
    print(f"  rilis  v{a['release'] or '-'}")
    print(f"  repo   {a['repo']} ({a['branch']})")
    print(f"  plan   {a['plan']}, {a['replicas']} replika, port {a['port']}")


@app.command(name="open")
def buka(nama: str):
    """Buka aplikasinya di browser."""
    webbrowser.open(panggil("GET", f"/v1/apps/{nama}").json()["url"])
