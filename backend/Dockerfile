# DocFlow API — багатоетапна збірка (builder -> runtime), див. docs/adr/0003.
#
# Базові образи параметризовано: у закритих корпоративних мережах через
# --build-arg підставляють внутрішнє дзеркало або образ із довіреним
# сертифікатом проксі; за замовчуванням — офіційні образи Docker Hub.
ARG PYTHON_VERSION=3.13
ARG BUILDER_IMAGE=python:${PYTHON_VERSION}-alpine
ARG RUNTIME_IMAGE=python:${PYTHON_VERSION}-alpine

# ---------- Етап 1: встановлення залежностей у віртуальне оточення ----------
FROM ${BUILDER_IMAGE} AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}"

WORKDIR /build
# Спочатку лише перелік залежностей: шар перевикористовується з кешу доти,
# доки не зміниться requirements.txt (вихідний код змінюється значно частіше).
COPY requirements.txt .
# pip потрібен лише під час збірки, тому з оточення, що піде у фінальний образ, він видаляється.
RUN pip install -r requirements.txt \
 && pip uninstall --yes pip

# ---------- Етап 2: мінімальний образ виконання ----------
FROM ${RUNTIME_IMAGE} AS runtime

ARG APP_VERSION=0.0.0-dev
ARG GIT_SHA=unknown

LABEL org.opencontainers.image.title="docflow-api" \
      org.opencontainers.image.description="DocFlow REST API (FastAPI)" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:${PATH}" \
    APP_VERSION=${APP_VERSION}

# 1) оновлення безпеки пакетів ОС на момент збірки;
# 2) системний pip базового образу у runtime не потрібен (менша поверхня атаки,
#    Trivy не звітує про вразливості його вбудованих бібліотек);
# 3) непривілейований користувач із фіксованим UID/GID.
# hadolint ignore=DL3017
RUN apk upgrade --no-cache \
 && python -m pip uninstall --yes pip \
 && addgroup -S -g 10001 app \
 && adduser -S -u 10001 -G app -H -s /sbin/nologin app

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY app ./app

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
  CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).status == 200 else 1)"]

# exec-форма: uvicorn отримує PID 1 і сигнал SIGTERM напряму (graceful shutdown).
STOPSIGNAL SIGTERM
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "20", "--no-server-header"]
