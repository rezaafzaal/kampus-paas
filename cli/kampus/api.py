"""Ngobrol sama API KampusPaaS dan nyimpan login."""

import json
import os
from pathlib import Path

import httpx2
import typer


def berhenti(pesan: str) -> typer.Exit:
    typer.secho(pesan, fg="red", err=True)
    return typer.Exit(1)


def file_login() -> Path:
    return Path(os.environ.get("KAMPUS_CONFIG") or Path(typer.get_app_dir("kampus")) / "login.json")


def simpan_login(url: str, token: str) -> None:
    file = file_login()
    file.parent.mkdir(parents=True, exist_ok=True)
    file.touch(mode=0o600)
    file.write_text(json.dumps({"url": url, "token": token}))


def baca_login() -> dict:
    # Di CI lebih gampang pakai env
    if os.environ.get("KAMPUS_URL") and os.environ.get("KAMPUS_TOKEN"):
        return {"url": os.environ["KAMPUS_URL"], "token": os.environ["KAMPUS_TOKEN"]}
    try:
        return json.loads(file_login().read_text())
    except FileNotFoundError:
        raise berhenti("Belum login. Jalankan: kampus login https://api.<domain>") from None


def client(url: str) -> httpx2.Client:
    # KAMPUS_INSECURE=1 buat cluster lokal yang sertifikatnya self-signed
    return httpx2.Client(base_url=url, timeout=60, verify=os.environ.get("KAMPUS_INSECURE") != "1")


def pesan_error(r: httpx2.Response) -> str:
    try:
        detail = r.json()["detail"]
    except (ValueError, KeyError, TypeError):
        return f"API error {r.status_code}"
    if isinstance(detail, list):  # error validasi dari FastAPI
        return "\n".join(f"{x['loc'][-1]}: {x['msg'].removeprefix('Value error, ')}" for x in detail)
    return detail


def panggil(method: str, path: str, *, boleh: tuple[int, ...] = (), **isi) -> httpx2.Response:
    login = baca_login()
    try:
        with client(login["url"]) as http:
            r = http.request(method, path, headers={"Authorization": f"Bearer {login['token']}"}, **isi)
    except httpx2.TransportError as e:
        raise berhenti(f"Tidak bisa menghubungi {login['url']}: {e}") from None
    if r.is_error and r.status_code not in boleh:
        raise berhenti(pesan_error(r))
    return r
