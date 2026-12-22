from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    app_name: str = "MailPilot AI"
    app_env: str = "development"
    app_secret: str = "change-this-before-running-32-characters-minimum"
    frontend_origin: str = "http://localhost:5173"
    ollama_host: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    session_cookie_name: str = "mailpilot_session"
    session_max_age_seconds: int = 28800
    admin_username: str = "admin"
    admin_password: str = "ChangeMe123!"
    credential_encryption_key: str = ""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()

