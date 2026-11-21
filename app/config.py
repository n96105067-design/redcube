from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    app_secret_key: str = "dev-insecure"
    app_admin_user: str = "admin"
    app_admin_hash: str = ""
    database_url: str = "sqlite+aiosqlite:///./redcube.db"
    session_enc_key: str = ""
    tg_api_id: int = 0
    tg_api_hash: str = ""
    tg_device_model: str = "RedCube"
    tg_system_version: str = "Linux"
    tg_app_version: str = "1.0"
    scenario_min_delay: int = 4
    scenario_max_delay: int = 9
    check_amount_usd: float = 0.10
    check_activations: int = 1
    referral_link: str = "https://t.me/redcubebot?start=U1328914700"
    worker_concurrency: int = 1
    worker_autostart: bool = True

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()