# DocFlow Web — багатоетапна збірка: Node.js (збірка SPA) -> Nginx (роздача статики).
# Базові образи параметризовано так само, як у backend/Dockerfile.
ARG NODE_VERSION=22
ARG NGINX_VERSION=1.31
ARG BUILDER_IMAGE=node:${NODE_VERSION}-alpine
ARG RUNTIME_IMAGE=nginxinc/nginx-unprivileged:${NGINX_VERSION}-alpine

# ---------- Етап 1: збірка статичних файлів ----------
FROM ${BUILDER_IMAGE} AS builder

WORKDIR /build
# Файли залежностей копіюються окремо від коду заради кешування шару npm ci.
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY index.html vite.config.js ./
COPY src ./src
RUN npm run build

# ---------- Етап 2: веб-сервер без Node.js, node_modules та вихідного коду ----------
FROM ${RUNTIME_IMAGE} AS runtime

ARG APP_VERSION=0.0.0-dev
ARG GIT_SHA=unknown

LABEL org.opencontainers.image.title="docflow-web" \
      org.opencontainers.image.description="DocFlow SPA + reverse proxy (Nginx)" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.licenses="MIT"

# Значення за замовчуванням; перевизначаються змінними оточення контейнера.
ENV API_UPSTREAM=api:8000 \
    NGINX_RESOLVER=127.0.0.11

# Оновлення безпеки пакетів ОС на момент збірки (потребує прав root).
USER 0
# hadolint ignore=DL3017
RUN apk upgrade --no-cache

# Шаблон обробляється envsubst під час старту контейнера (штатний entrypoint образу).
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=builder /build/dist /usr/share/nginx/html

# Повернення до непривілейованого користувача nginx (UID 101).
USER 101:101
EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/nginx-health"]

STOPSIGNAL SIGQUIT
