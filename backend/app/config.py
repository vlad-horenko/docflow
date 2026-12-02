"""Конфігурація застосунку.

Фактор III методології 12-Factor App: усі параметри, що відрізняються між
середовищами, зчитуються виключно зі змінних оточення. У коді немає жодного
пароля чи адреси сервера — лише безпечні значення за замовчуванням для
локального запуску тестів.
"""

from functools import lru_cache
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    app_env: str = "development"
    app_version: str = "0.0.0-dev"
    log_level: str = "INFO"

    # Повний рядок підключення має пріоритет над окремими POSTGRES_* змінними.
    database_url: str | None = None
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "docflow"
    postgres_user: str = "docflow"
    postgres_password: str = ""
    db_pool_size: int = 5
    db_max_overflow: int = 5

    redis_url: str = "redis://localhost:6379/0"
    cache_ttl_seconds: int = 30
    org_cache_ttl_seconds: int = 300

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        user = quote_plus(self.postgres_user)
        password = quote_plus(self.postgres_password)
        return f"postgresql+psycopg://{user}:{password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
