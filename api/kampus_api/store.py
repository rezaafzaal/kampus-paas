"""Repo tenants sebagai database.

apps/<nama>/app.yaml   satu file per aplikasi, dibaca juga oleh Argo CD
users/<nama>.yaml      pengguna dan hash token-nya
"""

import base64
import os
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path

import yaml

from kampus_api.models import App, User


class StoreError(Exception):
    pass


class Store:
    def __init__(self, url: str, path: Path, branch: str = "main", auth: str = "", max_age: float = 10):
        self.url = url
        self.path = Path(path)
        self.branch = branch
        self.max_age = max_age
        self._lock = threading.RLock()
        self._synced_at = float("-inf")
        self._env = os.environ | {"GIT_TERMINAL_PROMPT": "0"}
        if auth:
            # Lewat env supaya token tidak kelihatan di daftar proses
            self._env |= {
                "GIT_CONFIG_COUNT": "1",
                "GIT_CONFIG_KEY_0": "http.extraHeader",
                "GIT_CONFIG_VALUE_0": "Authorization: Basic " + base64.b64encode(auth.encode()).decode(),
            }

    # --- git

    def _git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        out = subprocess.run(["git", *args], cwd=self.path, env=self._env, capture_output=True, text=True, timeout=60)
        if check and out.returncode:
            raise StoreError(f"git {args[0]} gagal: {out.stderr.strip()}")
        return out

    def _sync(self) -> None:
        if not (self.path / ".git").exists():
            self.path.mkdir(parents=True, exist_ok=True)
            self._git("init", "-q", "-b", self.branch)
            self._git("remote", "add", "origin", self.url)
        self._git("fetch", "-q", "origin", self.branch)
        self._git("reset", "-q", "--hard", "FETCH_HEAD")
        self._git("clean", "-fdq")
        self._synced_at = time.monotonic()

    def change(self, by: str, edit: Callable[[], str]) -> str:
        """Jalankan edit() di atas isi repo terbaru, lalu commit dan push.

        edit() mengembalikan pesan commit. Kalau ada yang push duluan,
        diulang dari awal. Hasilnya hash commit terakhir.
        """
        with self._lock:
            for _ in range(5):
                self._sync()
                message = edit()
                self._git("add", "-A")
                if self._git("diff", "--cached", "--quiet", check=False).returncode == 0:
                    return self.head()
                self._git(
                    *("-c", f"user.name={by}", "-c", f"user.email={by}@kampus-paas"),
                    *("-c", "commit.gpgsign=false"),
                    *("commit", "-q", "-m", message),
                )
                if self._git("push", "-q", "origin", f"HEAD:{self.branch}", check=False).returncode == 0:
                    return self.head()
            raise StoreError("repo tenants sedang sibuk, coba lagi")

    def head(self) -> str:
        return self._git("rev-parse", "HEAD").stdout.strip()

    def refresh(self) -> None:
        with self._lock:
            if time.monotonic() - self._synced_at > self.max_age:
                self._sync()

    # --- isi repo

    def _app_file(self, name: str) -> Path:
        return self.path / "apps" / name / "app.yaml"

    def _user_file(self, name: str) -> Path:
        return self.path / "users" / f"{name}.yaml"

    def apps(self) -> list[App]:
        with self._lock:
            return [App(**yaml.safe_load(f.read_text())) for f in sorted(self.path.glob("apps/*/app.yaml"))]

    def app(self, name: str) -> App | None:
        with self._lock:
            file = self._app_file(name)
            return App(**yaml.safe_load(file.read_text())) if file.exists() else None

    def users(self) -> list[User]:
        with self._lock:
            return [User(**yaml.safe_load(f.read_text())) for f in sorted(self.path.glob("users/*.yaml"))]

    def save_app(self, app: App) -> None:
        self._write(self._app_file(app.name), app)

    def delete_app(self, name: str) -> None:
        self._app_file(name).unlink()

    def save_user(self, user: User) -> None:
        self._write(self._user_file(user.name), user)

    def delete_user(self, name: str) -> None:
        self._user_file(name).unlink()

    @staticmethod
    def _write(file: Path, data: App | User) -> None:
        file.parent.mkdir(parents=True, exist_ok=True)
        isi = data.model_dump(mode="json", by_alias=True, exclude_none=True)
        file.write_text(yaml.safe_dump(isi, sort_keys=False, allow_unicode=True))
