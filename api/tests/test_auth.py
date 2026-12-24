import time

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from kampus_api.auth import Ditolak, buat_token, cari_user
from kampus_api.models import App, User

HELLO = App(name="hello", repo="budi/hello", owner="budi")


def test_token_user():
    token, digest = buat_token()
    budi = User(name="budi", token_sha256=digest)
    assert cari_user(token, [budi], admin_sha256="") == budi
    assert cari_user(token + "x", [budi], admin_sha256="") is None
    assert cari_user(token, [], admin_sha256=digest).admin


def test_deploy_dari_repo_yang_benar(github, token_github):
    github.cek_deploy(github.verify(token_github()), HELLO)


@pytest.mark.parametrize(
    "claims",
    [
        {"repository": "jahat/hello"},
        {"ref": "refs/heads/dev"},
        {"ref": "refs/pull/1/merge", "event_name": "pull_request"},
        {"event_name": "pull_request_target"},
        {"job_workflow_ref": "budi/hello/.github/workflows/deploy.yml@refs/heads/main"},
        # commit dari fork, dipanggil lewat nama repo asli
        {"job_workflow_ref": "rezaafzaal/kampus-paas/.github/workflows/deploy.yml@" + "d" * 40},
    ],
)
def test_deploy_dari_tempat_lain_ditolak(github, token_github, claims):
    with pytest.raises(Ditolak):
        github.cek_deploy(github.verify(token_github(**claims)), HELLO)


def test_repo_dihapus_lalu_namanya_dipakai_orang_lain(github, token_github):
    app = HELLO.model_copy(update={"repo_id": 123})
    github.cek_deploy(github.verify(token_github()), app)
    with pytest.raises(Ditolak):
        github.cek_deploy(github.verify(token_github(repository_id="999")), app)


@pytest.mark.parametrize(
    "claims",
    [{"aud": "sts.amazonaws.com"}, {"iss": "https://jahat.id"}, {"exp": int(time.time()) - 10}],
)
def test_token_tidak_valid(github, token_github, claims):
    with pytest.raises(Ditolak):
        github.verify(token_github(**claims))


def test_tanda_tangan_palsu(github, token_github):
    lain = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with pytest.raises(Ditolak):
        github.verify(token_github(key=lain))
