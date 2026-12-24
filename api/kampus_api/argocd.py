import logging
import os
import ssl
from pathlib import Path
from typing import Literal

import httpx2
from pydantic import BaseModel

from kampus_api.models import App

log = logging.getLogger(__name__)

SA = Path("/var/run/secrets/kubernetes.io/serviceaccount")
APPLICATIONS = "/apis/argoproj.io/v1alpha1/namespaces/argocd/applications"


class Status(BaseModel):
    state: Literal["belum-deploy", "proses", "online", "gagal", "tidak-diketahui"]
    message: str = ""


def baca(app: App, application: dict | None) -> Status:
    """Terjemahkan status Application Argo CD ke bahasa yang gampang dimengerti."""
    if not app.image:
        return Status(state="belum-deploy")
    if not application:
        return Status(state="proses", message="menunggu Argo CD")

    status = application.get("status", {})
    synced = status.get("sync", {}).get("status") == "Synced"
    health = status.get("health", {}).get("status")
    operasi = status.get("operationState", {})

    if not synced and operasi.get("phase") in ("Failed", "Error"):
        return Status(state="gagal", message=operasi.get("message", ""))
    if not synced or app.image not in status.get("summary", {}).get("images", []):
        return Status(state="proses", message="versi baru sedang diterapkan")
    if health == "Degraded":
        pesan = [r["health"].get("message", "") for r in status.get("resources", []) if "health" in r]
        return Status(state="gagal", message="; ".join(p for p in pesan if p) or "aplikasi tidak pernah siap")
    if health == "Healthy":
        return Status(state="online")
    return Status(state="proses", message="menunggu aplikasi siap")


class TokenPod(httpx2.Auth):
    """Token service account diganti kubelet tiap jam, jadi dibaca ulang terus."""

    def auth_flow(self, request):
        request.headers["Authorization"] = "Bearer " + (SA / "token").read_text().strip()
        yield request


def klien_dalam_cluster() -> httpx2.Client | None:
    if not SA.exists():
        return None
    host, port = os.environ["KUBERNETES_SERVICE_HOST"], os.environ["KUBERNETES_SERVICE_PORT"]
    tls = ssl.create_default_context(cafile=str(SA / "ca.crt"))
    return httpx2.Client(base_url=f"https://{host}:{port}", verify=tls, auth=TokenPod(), timeout=5)


class ArgoCD:
    def __init__(self, kube: httpx2.Client | None):
        self.kube = kube

    def status(self, apps: list[App]) -> dict[str, Status]:
        tidak_tahu = Status(state="tidak-diketahui", message="cluster tidak bisa dihubungi")
        if not self.kube:
            return {a.name: tidak_tahu for a in apps}
        try:
            r = self.kube.get(APPLICATIONS).raise_for_status()
        except httpx2.HTTPError as e:
            log.warning("gagal baca status Argo CD: %s", e)
            return {a.name: tidak_tahu for a in apps}
        ada = {x["metadata"]["name"]: x for x in r.json()["items"]}
        return {a.name: baca(a, ada.get(f"app-{a.name}")) for a in apps}
