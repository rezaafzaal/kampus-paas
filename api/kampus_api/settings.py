from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KAMPUS_")

    # Alamat aplikasi, {name} diganti nama aplikasinya
    app_url: str = "https://{name}.apps.localhost"

    tenants_url: str = ""
    tenants_branch: str = "main"
    tenants_auth: str = ""  # user:token, kosong kalau pakai SSH
    tenants_web_url: str = ""  # alamat http repo-nya, buat dicocokkan Argo CD. Wajib kalau pakai SSH
    data_dir: Path = Path("/tmp/kampus-tenants")  # noqa: S108

    admin_token_sha256: str = ""
    max_apps: int = 3

    oidc_audience: str = "kampus-paas"
    deploy_workflow: str = "rezaafzaal/kampus-paas/.github/workflows/deploy.yml@refs/heads/main"
    registry: str = "ghcr.io"

    # Dikabari tiap ada commit baru di repo tenants
    argocd_webhooks: list[str] = []
