# DocFlow

Сервіс електронного документообігу для малих підприємств: реєстр документів організації, маршрут
погодження, журнал дій і статистика. Наскрізний навчальний проєкт дисципліни «Життєвий цикл ПЗ та
DevOps-технології»: від вимог і архітектури до автоматичного розгортання та моніторингу.

| Етап | Що зроблено | Де шукати |
|---|---|---|
| Вимоги, архітектура | User Stories, НФВ, C4 (Structurizr DSL, Mermaid), ADR | [docs/requirements.md](docs/requirements.md), [docs/architecture](docs/architecture), [docs/adr](docs/adr) |
| Контейнеризація | багатоетапні Dockerfile, Docker Compose, ізольовані мережі | [backend/Dockerfile](backend/Dockerfile), [frontend/Dockerfile](frontend/Dockerfile), [docker-compose.yml](docker-compose.yml) |
| CI | лінтери, тести, Trivy, збірка й публікація образів | [.github/workflows/ci.yml](.github/workflows/ci.yml), [Makefile](Makefile) |
| IaC | Terraform (локально та AWS), Ansible | [infra/terraform](infra/terraform), [infra/ansible](infra/ansible) |
| CD і моніторинг | розгортання Ansible, Prometheus, Grafana, Alertmanager | [.github/workflows/cd.yml](.github/workflows/cd.yml), [docker-compose.monitoring.yml](docker-compose.monitoring.yml), [monitoring](monitoring) |

## Архітектура

```mermaid
flowchart LR
    user(["Користувач"]) -- HTTPS --> web["web<br/>Nginx + SPA (React)"]
    web -- "HTTP :8000" --> api["api<br/>FastAPI"]
    api -- ":5432" --> db[("db<br/>PostgreSQL")]
    api -- ":6379" --> cache[("cache<br/>Redis")]
    prom["Prometheus"] -. "/metrics" .-> api
    prom --> am["Alertmanager"] -- HTTPS --> tg["Telegram"]
    grafana["Grafana"] --> prom
```

Повна модель C4 (контекст, контейнери, розгортання): [docs/architecture/workspace.dsl](docs/architecture/workspace.dsl),
зображення — у [docs/architecture/img](docs/architecture/img).

## Швидкий старт (локально)

Потрібно: Docker Engine 24+ із плагіном Compose.

```bash
cp .env.example .env              # задайте власні паролі POSTGRES_PASSWORD, REDIS_PASSWORD
docker compose up -d --build      # збірка образів і запуск: db, cache, migrate, api, web
docker compose ps                 # усі сервіси мають стан healthy
./scripts/smoke-test.sh http://localhost:8080 --full
```

Веб-інтерфейс: http://localhost:8080, документація API (OpenAPI): http://localhost:8080/api/docs.

Зупинка: `docker compose down` (дані лишаються в томі `db-data`); повне видалення разом із даними:
`docker compose down -v`.

Із моніторингом (Prometheus :9090, Grafana :3000, Alertmanager :9093 — лише на 127.0.0.1):

```bash
docker compose -f docker-compose.yml -f docker-compose.override.yml -f docker-compose.monitoring.yml up -d --build
```

## Розробка

```bash
make install     # залежності backend (pip) і frontend (npm)
make lint        # Ruff, ESLint, hadolint, перевірка Compose-файлів
make test        # pytest (покриття >= 80 %), vitest, збірка фронтенда
make scan-fs scan-config   # Trivy: залежності, секрети, конфігурація
make build scan-image      # збірка образів із тегом VERSION-SHA та їх сканування
make ci          # усе разом — ті самі кроки, що й у GitHub Actions
```

Правила роботи з гілками: [docs/branching-strategy.md](docs/branching-strategy.md).

## Конфігурація

Усі параметри передаються змінними оточення (файл `.env`, зразок — [.env.example](.env.example)).

| Змінна | Призначення | За замовчуванням |
|---|---|---|
| `APP_ENV`, `LOG_LEVEL` | середовище, рівень журналювання | `development`, `INFO` |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | доступ до PostgreSQL | обов'язкові |
| `REDIS_PASSWORD` | пароль Redis | обов'язковий |
| `CACHE_TTL_SECONDS` | час життя кешу статистики | `30` |
| `IMAGE_PREFIX`, `IMAGE_TAG` | реєстр і тег образів api/web | `docflow`, `local` |
| `WEB_BIND`, `WEB_PORT` | адреса й порт публікації веб-інтерфейсу | `0.0.0.0`, `8080` |
| `GRAFANA_ADMIN_PASSWORD` | пароль адміністратора Grafana | обов'язковий для моніторингу |
| `MONITORING_BIND` | адреса інтерфейсів моніторингу | `127.0.0.1` |
| `ALERT_RECEIVER` | канал сповіщень: `webhook-log` або `telegram` | `webhook-log` |

## API (стисло)

| Метод і шлях | Призначення |
|---|---|
| `POST /api/v1/organizations` | реєстрація організації, повертає ключ API (один раз) |
| `GET /api/v1/organizations/me` | відомості про організацію за ключем |
| `POST /api/v1/documents`, `GET /api/v1/documents?status=&q=` | реєстрація документа, реєстр |
| `GET /api/v1/documents/{id}` | картка документа з історією |
| `POST /api/v1/documents/{id}/submit` / `approve` / `reject` | маршрут погодження |
| `GET /api/v1/stats` | кількість документів за статусами |
| `GET /healthz`, `GET /readyz` | перевірки життєздатності й готовності |
| `GET /metrics` | метрики Prometheus (доступні лише у внутрішній мережі) |

Усі запити `/api/v1/*`, крім реєстрації організації, потребують заголовка `X-API-Key`.

## Інфраструктура та розгортання

```bash
# 1. Сервер (локальний стенд на Docker; для AWS — infra/terraform/aws)
cd infra/terraform/local && cp terraform.tfvars.example terraform.tfvars
terraform init && terraform apply

# 2. Підготовка сервера: firewall, fail2ban, Docker Engine
cd ../../ansible && pip install -r requirements.txt
ansible-playbook site.yml

# 3. Розгортання релізу (у CI це робить workflow CD)
export POSTGRES_PASSWORD=... REDIS_PASSWORD=... GRAFANA_ADMIN_PASSWORD=...
ansible-playbook deploy.yml -e image_tag=0.1.0-abc1234 -e image_prefix=ghcr.io/<owner>/docflow
```

Секрети для GitHub Actions (Settings -> Secrets and variables -> Actions, середовище `production`):
`SSH_PRIVATE_KEY`, `DEPLOY_HOST`, `GHCR_READ_TOKEN`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`,
`GRAFANA_ADMIN_PASSWORD`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`; змінні: `PUBLIC_URL`, `DEPLOY_SSH_PORT`.

Доступ до моніторингу на сервері — через SSH-тунель:

```bash
ssh -L 3000:127.0.0.1:3000 -L 9090:127.0.0.1:9090 -L 9093:127.0.0.1:9093 deploy@<server>
```

## Журнал архітектурних рішень

| № | Рішення |
|---|---|
| [ADR-0001](docs/adr/0001-technology-stack.md) | Технологічний стек і архітектурний стиль |
| [ADR-0002](docs/adr/0002-data-storage.md) | PostgreSQL, Redis, ізоляція орендарів |
| [ADR-0003](docs/adr/0003-containerization.md) | Базові образи, багатоетапна збірка, мережі |
| [ADR-0004](docs/adr/0004-ci-platform-versioning-quality-gates.md) | CI/CD-платформа, версіонування, шлюзи якості |
| [ADR-0005](docs/adr/0005-infrastructure-as-code.md) | Terraform і Ansible, зберігання стану |
| [ADR-0006](docs/adr/0006-deployment-and-observability.md) | Стратегія розгортання і стек телеметрії |
