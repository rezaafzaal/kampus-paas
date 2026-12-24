import httpx2
import pytest

from kampus_api.argocd import APPLICATIONS, ArgoCD, baca
from kampus_api.models import App

LAMA = "ghcr.io/budi/hello@sha256:" + "a" * 64
BARU = "ghcr.io/budi/hello@sha256:" + "b" * 64
HELLO = App(name="hello", repo="budi/hello", owner="budi", image=BARU)


def application(sync="Synced", health="Healthy", images=(BARU,), **lain):
    return {
        "metadata": {"name": "app-hello"},
        "status": {"sync": {"status": sync}, "health": {"status": health}, "summary": {"images": list(images)}} | lain,
    }


@pytest.mark.parametrize(
    ("argo", "state"),
    [
        (None, "proses"),
        (application(), "online"),
        (application(health="Progressing"), "proses"),
        # Argo CD belum lihat commit terbaru, jadi yang sehat itu versi lama
        (application(images=[LAMA]), "proses"),
        (application(sync="OutOfSync"), "proses"),
        (application(sync="OutOfSync", operationState={"phase": "Failed", "message": "kuota habis"}), "gagal"),
        (application(health="Degraded"), "gagal"),
    ],
)
def test_baca(argo, state):
    assert baca(HELLO, argo).state == state


def test_belum_deploy():
    assert baca(HELLO.model_copy(update={"image": None}), None).state == "belum-deploy"


def test_ambil_dari_kubernetes():
    def balas(request):
        assert request.url.path == APPLICATIONS
        return httpx2.Response(200, json={"items": [application()]})

    kube = httpx2.Client(base_url="https://k8s", transport=httpx2.MockTransport(balas))
    assert ArgoCD(kube).status([HELLO])["hello"].state == "online"


def test_cluster_mati():
    kube = httpx2.Client(base_url="https://k8s", transport=httpx2.MockTransport(lambda _: httpx2.Response(500)))
    assert ArgoCD(kube).status([HELLO])["hello"].state == "tidak-diketahui"


def test_kabari_argocd(monkeypatch):
    terkirim = []

    def post(url, json, headers, timeout):
        terkirim.append((url, json["ref"], json["repository"]["html_url"], headers["X-GitHub-Event"]))
        return httpx2.Response(200, request=httpx2.Request("POST", url))

    monkeypatch.setattr(httpx2, "post", post)
    argo = ArgoCD(None, webhooks=["http://argocd/api/webhook"])
    argo.kabari("https://github.com/x/tenants.git", "main", "abc", ["apps/hello/app.yaml"])
    assert terkirim == [("http://argocd/api/webhook", "refs/heads/main", "https://github.com/x/tenants", "push")]


def test_webhook_mati_tidak_bikin_deploy_gagal():
    ArgoCD(None, webhooks=["http://127.0.0.1:1/"]).kabari("https://x", "main", "abc", [])
