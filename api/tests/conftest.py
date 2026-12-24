import subprocess

import pytest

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
