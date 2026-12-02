from app.config import Settings


def test_database_url_built_from_parts(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    settings = Settings(
        postgres_host="db",
        postgres_port=5432,
        postgres_db="docflow",
        postgres_user="app",
        postgres_password="p@ss/word",
    )
    assert settings.sqlalchemy_url == "postgresql+psycopg://app:p%40ss%2Fword@db:5432/docflow"


def test_database_url_has_priority(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@host/db")
    assert Settings().sqlalchemy_url == "postgresql+psycopg://u:p@host/db"


def test_settings_read_from_environment(monkeypatch):
    monkeypatch.setenv("CACHE_TTL_SECONDS", "120")
    monkeypatch.setenv("REDIS_URL", "redis://cache:6379/1")
    settings = Settings()
    assert settings.cache_ttl_seconds == 120
    assert settings.redis_url == "redis://cache:6379/1"
