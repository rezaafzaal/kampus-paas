import hashlib
import hmac
import secrets

import jwt

from kampus_api.models import App, User

ISSUER = "https://token.actions.githubusercontent.com"


class Ditolak(Exception):
    pass


def buat_token() -> tuple[str, str]:
    """Token baru dan hash-nya. Yang disimpan cuma hash."""
    token = "kps_" + secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def cari_user(token: str, users: list[User], admin_sha256: str) -> User | None:
    digest = hash_token(token)
    if admin_sha256 and hmac.compare_digest(digest, admin_sha256):
        return User(name="admin", admin=True, token_sha256=admin_sha256)
    for user in users:
        if hmac.compare_digest(digest, user.token_sha256):
            return user
    return None


class GitHubActions:
    """Verifikasi token OIDC yang dikirim workflow deploy."""

    def __init__(self, audience: str, workflow: str, jwks=None):
        self.audience = audience
        self.workflow = workflow
        self.jwks = jwks or jwt.PyJWKClient(f"{ISSUER}/.well-known/jwks", cache_keys=True)

    def verify(self, token: str) -> dict:
        try:
            key = self.jwks.get_signing_key_from_jwt(token)
            return jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=ISSUER,
                options={"require": ["exp", "iat", "aud", "iss"]},
            )
        except jwt.PyJWTError as e:
            raise Ditolak(f"token GitHub tidak valid: {e}") from e

    def cek_repo(self, claims: dict, app: App) -> None:
        if claims.get("repository", "").lower() != app.repo.lower():
            raise Ditolak(f"{app.name} terdaftar untuk repo {app.repo}")
        # Nama repo bisa dipakai ulang orang lain setelah dihapus, ID-nya tidak.
        if app.repo_id and str(claims.get("repository_id")) != str(app.repo_id):
            raise Ditolak("ID repo beda dari waktu deploy pertama")

    def cek_deploy(self, claims: dict, app: App) -> None:
        self.cek_repo(claims, app)
        if claims.get("ref") != f"refs/heads/{app.branch}":
            raise Ditolak(f"deploy cuma dari branch {app.branch}")
        if claims.get("event_name") not in ("push", "workflow_dispatch"):
            raise Ditolak("deploy cuma dari push atau dijalankan manual")
        # Dicek lengkap sampai @refs/heads/main. Commit dari fork juga bisa
        # dipanggil lewat nama repo ini, jadi path saja tidak cukup.
        if claims.get("job_workflow_ref") != self.workflow:
            raise Ditolak(f"deploy harus lewat {self.workflow}")
