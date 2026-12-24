import subprocess
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from kampus_api.auth import ISSUER, GitHubActions
from kampus_api.store import Store


def git(*args, cwd):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def remote(tmp_path):
    """Repo tenants kosong, cuma ada README."""
    bare = tmp_path / "tenants.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", bare], check=True)
    kerja = tmp_path / "awal"
    git("clone", "-q", bare, kerja, cwd=tmp_path)
    (kerja / "README.md").write_text("tenants\n")
    git("add", "-A", cwd=kerja)
    git("commit", "-q", "-m", "awal", cwd=kerja)
    git("push", "-q", "origin", "HEAD:main", cwd=kerja)
    return bare


@pytest.fixture
def store(remote, tmp_path):
    s = Store(str(remote), tmp_path / "kerja", max_age=0)
    s.refresh()
    return s


WORKFLOW = "rezaafzaal/kampus-paas/.github/workflows/deploy.yml@refs/heads/main"
PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class JWKSPalsu:
    def get_signing_key_from_jwt(self, token):
        return PRIVATE_KEY.public_key()


@pytest.fixture
def github():
    return GitHubActions(audience="kampus-paas", workflow=WORKFLOW, jwks=JWKSPalsu())


@pytest.fixture
def token_github():
    """Bikin token OIDC seperti yang dikasih GitHub Actions."""

    def buat(key=PRIVATE_KEY, **claims):
        sekarang = int(time.time())
        isi = {
            "iss": ISSUER,
            "aud": "kampus-paas",
            "iat": sekarang,
            "exp": sekarang + 300,
            "repository": "budi/hello",
            "repository_id": "123",
            "ref": "refs/heads/main",
            "event_name": "push",
            "job_workflow_ref": WORKFLOW,
            "sha": "c0ffee",
        } | claims
        return jwt.encode(isi, key, algorithm="RS256")

    return buat
