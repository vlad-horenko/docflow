"""Одноразовий адміністративний процес (фактор XII): створення схеми БД.

Запуск: python -m app.migrate
Операція ідемпотентна (CREATE TABLE IF NOT EXISTS), тому безпечно виконується
під час кожного розгортання перед стартом API.
"""

import logging
import sys
import time

from sqlalchemy.exc import OperationalError

from . import models  # noqa: F401  (реєстрація таблиць у метаданих)
from .config import get_settings
from .db import Base, get_engine
from .logging_config import setup_logging

log = logging.getLogger("docflow.migrate")


def run(retries: int = 10, delay: float = 2.0) -> int:
    setup_logging(get_settings().log_level)
    engine = get_engine()
    for attempt in range(1, retries + 1):
        try:
            Base.metadata.create_all(engine)
            log.info("схему БД перевірено/створено: %s", ", ".join(sorted(Base.metadata.tables)))
            return 0
        except OperationalError as exc:
            log.warning("БД ще недоступна (спроба %d/%d): %s", attempt, retries, exc.orig)
            time.sleep(delay)
    log.error("не вдалося підключитися до БД")
    return 1


if __name__ == "__main__":
    sys.exit(run())
