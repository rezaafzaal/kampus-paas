"""Baca info dari repo mahasiswa: nama repo, branch, port."""

import re
import subprocess
from pathlib import Path

from kampus.api import berhenti

WORKFLOW = Path(".github/workflows/kampus.yml")

ISI_WORKFLOW = """\
# Dibuat oleh `kampus init`
name: kampus

on:
  push:
    branches: [{branch}]
  workflow_dispatch:

concurrency: kampus

jobs:
  deploy:
    uses: {workflow}
    permissions:
      contents: read
      packages: write
      id-token: write
    with:
      app: {app}
      api: {api}
"""


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else ""


def folder() -> Path:
    root = git("rev-parse", "--show-toplevel")
    if not root:
        raise berhenti("Jalankan di dalam folder repo git")
    return Path(root)


def nama_repo() -> str:
    """https://github.com/budi/hello.git atau git@github.com:budi/hello.git -> budi/hello"""
    url = git("remote", "get-url", "origin")
    cocok = re.search(r"github\.com[:/]([\w-]+/[\w.-]+?)(?:\.git)?/?$", url)
    if not cocok:
        raise berhenti("Remote origin harus repo GitHub. Push dulu repo-nya ke GitHub")
    return cocok[1]


def port_dockerfile(root: Path) -> int | None:
    file = root / "Dockerfile"
    if not file.exists():
        raise berhenti("Dockerfile tidak ada. KampusPaaS butuh Dockerfile di folder paling atas repo")
    port = re.findall(r"^\s*EXPOSE\s+(\d+)", file.read_text(), re.M | re.I)
    return int(port[-1]) if port else None


def usul_nama(repo: str) -> str:
    nama = re.sub(r"[^a-z0-9]+", "-", repo.split("/")[1].lower()).strip("-")
    return nama[:30].strip("-")


def app_dari_workflow(root: Path) -> str | None:
    file = root / WORKFLOW
    cocok = file.exists() and re.search(r"^\s+app:\s*(\S+)", file.read_text(), re.M)
    return cocok[1] if cocok else None


def tulis_workflow(root: Path, *, app: str, api: str, branch: str, workflow: str) -> Path:
    # a/b/.github/workflows/deploy.yml@refs/heads/main -> ...@main
    workflow = re.sub(r"@refs/(heads|tags)/", "@", workflow)
    file = root / WORKFLOW
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(ISI_WORKFLOW.format(app=app, api=api, branch=branch, workflow=workflow), newline="\n")
    return file
