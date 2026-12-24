from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from kampus_api.auth import buat_token, cari_user
from kampus_api.models import PLANS, App, EditApp, NewApp, NewUser, User
from kampus_api.settings import Settings
from kampus_api.store import Store, StoreError


def create_app(settings: Settings, store: Store) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        store.refresh()
        yield

    api = FastAPI(title="KampusPaaS", redoc_url=None, lifespan=lifespan)

    @api.exception_handler(StoreError)
    def repo_bermasalah(_: Request, e: StoreError):
        return JSONResponse({"detail": str(e)}, status_code=503)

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

    def tampil(app: App) -> dict:
        data = app.model_dump(mode="json", by_alias=True, exclude={"releases", "repo_id"})
        return data | {
            "url": settings.app_url.format(name=app.name),
            "release": app.releases[0].number if app.releases else None,
        }

    # --- umum

    @api.get("/healthz")
    def healthz():
        return {"ok": True}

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
        return [tampil(a) for a in store.apps() if all or a.owner == user.name]

    @api.post("/v1/apps", status_code=201)
    def buat(baru: NewApp, user: Login):
        app = App(owner=user.name, **baru.model_dump())

        def edit():
            if store.app(baru.name):
                raise HTTPException(409, f"nama {baru.name} sudah dipakai")
            punya = sum(a.owner == user.name for a in store.apps())
            if punya >= settings.max_apps and not user.admin:
                raise HTTPException(403, f"maksimal {settings.max_apps} aplikasi per orang")
            store.save_app(app)
            return f"{app.name}: daftar"

        store.change(user.name, edit)
        return tampil(app)

    @api.get("/v1/apps/{name}")
    def lihat(name: str, user: Login):
        return tampil(milik(name, user))

    @api.patch("/v1/apps/{name}")
    def ubah(name: str, baru: EditApp, user: Login):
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
                raise HTTPException(422, "; ".join(x["msg"] for x in e.errors())) from e
            store.save_app(hasil)
            return f"{name}: ubah setelan"

        store.change(user.name, edit)
        return tampil(hasil)

    @api.delete("/v1/apps/{name}", status_code=204)
    def hapus(name: str, user: Login):
        def edit():
            milik(name, user)
            store.delete_app(name)
            return f"{name}: hapus"

        store.change(user.name, edit)

    return api
