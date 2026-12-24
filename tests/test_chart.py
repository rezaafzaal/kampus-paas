import subprocess

import pytest
import yaml

IMAGE = "ghcr.io/budi/hello@sha256:" + "a" * 64


def render(**values):
    values = {"name": "hello", "owner": "budi", "image": IMAGE} | values
    out = subprocess.run(
        ["helm", "template", "x", "charts/app", "-f", "-"],
        input=yaml.safe_dump(values),
        capture_output=True,
        text=True,
    )
    if out.returncode:
        raise ValueError(out.stderr)
    docs = [d for d in yaml.safe_load_all(out.stdout) if d]
    return {d["kind"]: d for d in docs}


def test_belum_pernah_deploy():
    hasil = render(image="")
    assert set(hasil) == {"Namespace", "ResourceQuota", "LimitRange", "NetworkPolicy"}


def test_url():
    ingress = render(domain="apps.contoh.id")["Ingress"]["spec"]
    assert ingress["rules"][0]["host"] == "hello.apps.contoh.id"
    assert ingress["tls"][0]["hosts"] == ["hello.apps.contoh.id"]


def test_env():
    pod = render(port=3000, env={"NODE_ENV": "production"})["Deployment"]["spec"]["template"]["spec"]
    env = {e["name"]: e["value"] for e in pod["containers"][0]["env"]}
    assert env["PORT"] == "3000"
    assert env["NODE_ENV"] == "production"


def test_tidak_jalan_sebagai_root():
    pod = render()["Deployment"]["spec"]["template"]["spec"]
    assert pod["securityContext"]["runAsNonRoot"] is True
    assert pod["securityContext"]["runAsUser"] > 0
    assert pod["containers"][0]["securityContext"]["capabilities"]["drop"] == ["ALL"]
    assert pod["automountServiceAccountToken"] is False


def test_metadata_azure_diblokir():
    aturan = render()["NetworkPolicy"]["spec"]["egress"]
    internet = next(e for e in aturan if "ipBlock" in e["to"][0])
    assert {"169.254.0.0/16", "168.63.129.16/32", "10.0.0.0/8"} <= set(internet["to"][0]["ipBlock"]["except"])


def test_kuota_cukup_buat_rolling_update():
    hasil = render(plan="small", replicas=2)
    # 2 pod lama + 2 pod baru paling banyak
    assert int(hasil["ResourceQuota"]["spec"]["hard"]["pods"]) >= 4
    assert hasil["PodDisruptionBudget"]["spec"]["minAvailable"] == 1


@pytest.mark.parametrize(
    "salah",
    [
        {"image": "ghcr.io/budi/hello:latest"},
        {"name": "Hello_World"},
        {"replicas": 2},
        {"plan": "jumbo"},
        {"env": {"A": 1}},
    ],
)
def test_nilai_ngawur_ditolak(salah):
    with pytest.raises(ValueError):
        render(**salah)
