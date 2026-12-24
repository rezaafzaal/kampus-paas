from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from kampus_api.argocd import ArgoCD, Status
from kampus_api.auth import Ditolak, GitHubActions, buat_token, cari_user
from kampus_api.models import PLANS, App, Deploy, EditApp, NewApp, NewUser, Rollback, User
from kampus_api.settings import Settings
from kampus_api.store import Store, StoreError


def create_app(settings: Settings, store: Store, github: GitHubActions, argocd: ArgoCD) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        store.refresh()
        yield

    api = FastAPI(title="KampusPaaS", redoc_url=None, lifespan=lifespan)

    @api.exception_handler(StoreError)
    def repo_bermasalah(_: Request, e: StoreError):
        return JSONResponse({"detail": str(e)}, status_code=503)

    @api.exception_handler(Ditolak)
    def ditolak(_: Request, e: Ditolak):
        return JSONResponse({"detail": str(e)}, status_code=403)

    def token(cred: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]) -> str:
        if not cred:
            raise HTTPException(401, "belum login")
        return cred.credentials

    Token = Annotated[str, Depends(token)]

    def login(token: Token) -> User:
        store.refresh()
        user = cari_user(token, store.users(), settings.admin_token_sha256)
        if not user:
            raise HTTPException(401, "token salah atau sudah dicabut")
        return user

    Login = Annotated[User, Depends(login)]

    def admin(user: Login) -> User:
        if not user.admin:
            raise HTTPException(403, "khusus admin")
        return user

    Admin = Annotated[User, Depends(admin)]

    def ambil(name: str) -> App:
        app = store.app(name)
        if not app:
            raise HTTPException(404, f"aplikasi {name} tidak ada")
        return app

    def milik(name: str, user: User) -> App:
        app = ambil(name)
        if app.owner != user.name and not user.admin:
            raise HTTPException(403, f"{name} bukan aplikasimu")
        return app

    def tampil(app: App, status: Status | None = None) -> dict:
        data = app.model_dump(mode="json", by_alias=True, exclude={"releases", "repo_id"})
        return data | {
            "url": settings.app_url.format(name=app.name),
            "release": app.releases[0].number if app.releases else None,
            "status": status and status.model_dump(),
        }

    def simpan(name: str, by: str, edit, tugas: BackgroundTasks) -> None:
        commit = store.change(by, edit)
        url = settings.tenants_web_url or settings.tenants_url
        tugas.add_task(argocd.kabari, url, settings.tenants_branch, commit, [f"apps/{name}/app.yaml"])

    # --- umum

    @api.get("/healthz")
    def healthz():
        return {"ok": True}

    @api.get("/v1/info")
    def info():
        """Dipakai `kampus init` buat bikin file workflow."""
        return {"workflow": settings.deploy_workflow, "audience": settings.oidc_audience}

    @api.get("/v1/me")
    def me(user: Login):
        return {"name": user.name, "admin": user.admin}

    # --- pengguna

    @api.post("/v1/users", status_code=201)
    def tambah_user(baru: NewUser, user: Admin):
        token, digest = buat_token()

        def edit():
            if baru.name == "admin" or any(u.name == baru.name for u in store.users()):
                raise HTTPException(409, f"{baru.name} sudah ada")
            store.save_user(User(name=baru.name, token_sha256=digest))
            return f"user {baru.name}: tambah"

        store.change(user.name, edit)
        return {"name": baru.name, "token": token}

    @api.delete("/v1/users/{name}", status_code=204)
    def hapus_user(name: str, user: Admin):
        def edit():
            if not any(u.name == name for u in store.users()):
                raise HTTPException(404, f"{name} tidak ada")
            store.delete_user(name)
            return f"user {name}: hapus"

        store.change(user.name, edit)

    # --- aplikasi

    @api.get("/v1/apps")
    def daftar(user: Login, all: bool = False):
        if all and not user.admin:
            raise HTTPException(403, "khusus admin")
        apps = [a for a in store.apps() if all or a.owner == user.name]
        status = argocd.status(apps)
        return [tampil(a, status[a.name]) for a in apps]

    @api.post("/v1/apps", status_code=201)
    def buat(baru: NewApp, user: Login, tugas: BackgroundTasks):
        app = App(owner=user.name, **baru.model_dump())

        def edit():
            if store.app(baru.name):
                raise HTTPException(409, f"nama {baru.name} sudah dipakai")
            punya = sum(a.owner == user.name for a in store.apps())
            if punya >= settings.max_apps and not user.admin:
                raise HTTPException(403, f"maksimal {settings.max_apps} aplikasi per orang")
            store.save_app(app)
            return f"{app.name}: daftar"

        simpan(app.name, user.name, edit, tugas)
        return tampil(app)

    @api.get("/v1/apps/{name}")
    def lihat(name: str, token: Token):
        """Workflow deploy juga pakai ini buat nunggu aplikasinya online."""
        store.refresh()
        user = cari_user(token, store.users(), settings.admin_token_sha256)
        if user:
            app = milik(name, user)
        elif token.startswith("kps_"):
            raise HTTPException(401, "token salah atau sudah dicabut")
        else:
            claims = github.verify(token)
            app = ambil(name)
            github.cek_repo(claims, app)
        return tampil(app, argocd.status([app])[name])

    @api.patch("/v1/apps/{name}")
    def ubah(name: str, baru: EditApp, user: Login, tugas: BackgroundTasks):
        if baru.plan and not user.admin:
            raise HTTPException(403, "ganti plan cuma bisa lewat admin")
        hasil = None

        def edit():
            nonlocal hasil
            lama = milik(name, user)
            data = lama.model_dump() | baru.model_dump(exclude={"env"}, exclude_none=True)
            data["env"] = {k: v for k, v in (lama.env | baru.env).items() if v is not None}
            if data["replicas"] > PLANS[data["plan"]]:
                raise HTTPException(422, f"plan {data['plan']} maksimal {PLANS[data['plan']]} replika")
            try:
                hasil = App(**data)
            except ValueError as e:
                raise HTTPException(422, "; ".join(x["msg"].removeprefix("Value error, ") for x in e.errors())) from e
            store.save_app(hasil)
            return f"{name}: ubah setelan"

        simpan(name, user.name, edit, tugas)
        return tampil(hasil)

    @api.delete("/v1/apps/{name}", status_code=204)
    def hapus(name: str, user: Login, tugas: BackgroundTasks):
        def edit():
            milik(name, user)
            store.delete_app(name)
            return f"{name}: hapus"

        simpan(name, user.name, edit, tugas)

    # --- rilis

    @api.post("/v1/apps/{name}/deploys", status_code=202)
    def deploy(name: str, baru: Deploy, token: Token, tugas: BackgroundTasks):
        """Dipanggil workflow deploy.yml pakai token OIDC. Admin juga boleh."""
        store.refresh()
        user = cari_user(token, store.users(), settings.admin_token_sha256)
        if user and not user.admin:
            raise HTTPException(403, "deploy lewat GitHub Actions, bukan pakai token user")
        claims = None if user else github.verify(token)
        rilis = None

        def edit():
            nonlocal rilis
            app = ambil(name)
            if claims:
                github.cek_deploy(claims, app)
                app.repo_id = int(claims["repository_id"])
            nama_image = baru.image.split("@")[0]
            boleh = f"{settings.registry}/{app.repo.lower()}"
            if nama_image != boleh and not nama_image.startswith(boleh + "/"):
                raise HTTPException(422, f"image harus dari {boleh}")
            oleh = user.name if user else "github-actions"
            rilis = app.rilis(baru.image, baru.commit, oleh, datetime.now(UTC))
            store.save_app(app)
            return f"{name}: rilis v{rilis.number} ({baru.commit[:7]})"

        simpan(name, user.name if user else "github-actions", edit, tugas)
        return {"release": rilis.number, "url": settings.app_url.format(name=name)}

    @api.get("/v1/apps/{name}/releases")
    def riwayat(name: str, user: Login):
        return [r.model_dump(mode="json", by_alias=True) for r in milik(name, user).releases]

    @api.post("/v1/apps/{name}/rollback", status_code=202)
    def rollback(name: str, tujuan: Rollback, user: Login, tugas: BackgroundTasks):
        rilis = None

        def edit():
            nonlocal rilis
            app = milik(name, user)
            pilihan = [r for r in app.releases if r.image != app.image]
            if tujuan.to:
                pilihan = [r for r in pilihan if r.number == tujuan.to]
            if not pilihan:
                raise HTTPException(409, "tidak ada rilis lain yang bisa dipakai")
            lama = pilihan[0]
            rilis = app.rilis(lama.image, lama.commit, user.name, datetime.now(UTC))
            store.save_app(app)
            return f"{name}: rollback ke v{lama.number}, jadi v{rilis.number}"

        simpan(name, user.name, edit, tugas)
        return {"release": rilis.number, "url": settings.app_url.format(name=name)}

    return api
