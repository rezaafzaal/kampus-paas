"""Titik masuk uvicorn: uvicorn kampus_api.server:app"""

from kampus_api.argocd import ArgoCD, klien_dalam_cluster
from kampus_api.auth import GitHubActions
from kampus_api.main import create_app
from kampus_api.settings import Settings
from kampus_api.store import Store

settings = Settings()

app = create_app(
    settings,
    Store(settings.tenants_url, settings.data_dir, settings.tenants_branch, settings.tenants_auth),
    GitHubActions(settings.oidc_audience, settings.deploy_workflow),
    ArgoCD(klien_dalam_cluster(), settings.argocd_webhooks),
)
