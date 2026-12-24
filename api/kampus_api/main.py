from fastapi import FastAPI

from kampus_api.settings import Settings


def create_app(settings: Settings) -> FastAPI:
    app = FastAPI(title="KampusPaaS", docs_url="/docs", redoc_url=None)

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    return app
