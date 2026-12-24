from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KAMPUS_")

    # Alamat aplikasi, {name} diganti nama aplikasinya
    app_url: str = "https://{name}.apps.localhost"
