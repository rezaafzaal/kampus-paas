import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

# Jadi subdomain, jangan sampai bentrok sama punya platform
DIPAKAI_PLATFORM = {"admin", "api", "argocd", "docs", "grafana", "kampus", "status", "www"}

# Jumlah replika maksimal per plan. Harus sama dengan charts/app/values.yaml
PLANS = {"nano": 1, "small": 2}

RAHASIA = re.compile(r"PASSW|SECRET|TOKEN|CREDENTIAL|PRIVATE|API_?KEY")
URL_BERISI_PASSWORD = re.compile(r"://[^/\s:@]*:[^/\s@]+@")


def cek_nama(nama: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,28}[a-z0-9]", nama):
        raise ValueError("nama harus 3-30 karakter: huruf kecil, angka, atau strip, dan diawali huruf")
    if nama in DIPAKAI_PLATFORM:
        raise ValueError(f"nama '{nama}' dipakai platform, pilih yang lain")
    return nama


def cek_env(env: dict[str, str]) -> dict[str, str]:
    for key, value in env.items():
        if key in ("PORT", "HOME"):
            raise ValueError(f"{key} sudah diatur platform")
        if RAHASIA.search(key) or URL_BERISI_PASSWORD.search(value):
            raise ValueError(f"{key} kelihatannya rahasia. Env disimpan di Git, jadi jangan taruh password di sini")
    return env


AppName = Annotated[str, AfterValidator(cek_nama)]
UserName = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,38}$")]
Repo = Annotated[str, Field(pattern=r"^[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$")]
Branch = Annotated[str, Field(pattern=r"^[A-Za-z0-9._/-]{1,100}$")]
Port = Annotated[int, Field(ge=1, le=65535)]
HealthPath = Annotated[str, Field(pattern=r"^/[A-Za-z0-9._~/-]*$", max_length=200)]
Image = Annotated[str, Field(pattern=r"^[a-z0-9.-]+(:\d+)?/[a-z0-9._/-]+@sha256:[a-f0-9]{64}$", max_length=300)]
EnvName = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]{0,63}$")]
EnvValue = Annotated[str, Field(max_length=4096)]
Env = Annotated[dict[EnvName, EnvValue], Field(max_length=50), AfterValidator(cek_env)]


class Model(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class User(Model):
    name: UserName
    admin: bool = False
    token_sha256: str


class Release(Model):
    number: int
    image: Image
    commit: str = ""
    by: str
    at: datetime


class NewApp(Model):
    name: AppName
    repo: Repo
    branch: Branch = "main"
    port: Port = 8080
    health_path: HealthPath = "/"


class EditApp(Model):
    port: Port | None = None
    health_path: HealthPath | None = None
    replicas: Annotated[int, Field(ge=1, le=max(PLANS.values()))] | None = None
    plan: Literal[tuple(PLANS)] | None = None
    env: dict[EnvName, EnvValue | None] = {}  # null = hapus


class Deploy(Model):
    image: Image
    commit: Annotated[str, Field(pattern=r"^[a-f0-9]{7,40}$")]


class Rollback(Model):
    to: int | None = None


class NewUser(Model):
    name: UserName


class App(NewApp):
    """Isi apps/<nama>/app.yaml. Dibaca juga oleh chart, jadi nama kolomnya harus sama."""

    owner: UserName
    repo_id: int | None = None  # dikunci waktu deploy pertama
    replicas: int = 1
    plan: str = "nano"
    env: Env = {}
    image: Image | None = None
    releases: list[Release] = []

    def rilis(self, image: str, commit: str, by: str, at: datetime) -> Release:
        nomor = self.releases[0].number + 1 if self.releases else 1
        baru = Release(number=nomor, image=image, commit=commit, by=by, at=at)
        self.releases = [baru, *self.releases][:20]
        self.image = image
        return baru
