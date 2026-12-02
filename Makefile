# DocFlow — єдині команди для розробника та для CI (ті самі кроки, що у .github/workflows/ci.yml).

VERSION   := $(shell cat VERSION)
GIT_SHA   := $(shell git rev-parse --short=7 HEAD 2>/dev/null || echo nogit)
IMAGE_TAG ?= $(VERSION)-$(GIT_SHA)
IMAGE_PREFIX ?= docflow
PYTHON    ?= python3
TRIVY_FLAGS := --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1

.PHONY: help install lint lint-backend lint-frontend lint-docker lint-compose test test-backend test-frontend \
        scan-fs scan-config build scan-image up down logs smoke ci

help: ## Показати перелік команд
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

install: ## Встановити залежності розробки (backend + frontend)
	$(PYTHON) -m pip install -r backend/requirements-dev.txt
	cd frontend && npm ci

lint: lint-backend lint-frontend lint-docker lint-compose ## Усі лінтери

lint-backend: ## Ruff: правила та форматування Python-коду
	cd backend && ruff check . && ruff format --check .

lint-frontend: ## ESLint для фронтенда
	cd frontend && npx eslint . --max-warnings=0

lint-docker: ## hadolint для Dockerfile
	hadolint backend/Dockerfile frontend/Dockerfile

lint-compose: ## Перевірка синтаксису Compose-файлів
	docker compose --env-file .env.example -f docker-compose.yml -f docker-compose.override.yml config -q
	docker compose --env-file .env.example -f docker-compose.yml -f docker-compose.monitoring.yml config -q

test: test-backend test-frontend ## Усі модульні тести

test-backend: ## pytest + покриття (поріг 80 % задано у pyproject.toml)
	cd backend && $(PYTHON) -m pytest

test-frontend: ## vitest + перевірка, що фронтенд збирається
	cd frontend && npx vitest run && npm run build

scan-fs: ## Trivy: залежності (SCA) і секрети у репозиторії
	trivy fs --scanners vuln,secret $(TRIVY_FLAGS) --skip-dirs frontend/node_modules --skip-dirs frontend/dist .

scan-config: ## Trivy: помилки конфігурації Dockerfile / Terraform
	trivy config --severity HIGH,CRITICAL --exit-code 1 --ignorefile .trivyignore.yaml --skip-dirs frontend/node_modules .

build: ## Зібрати образи з тегом VERSION-GIT_SHA
	docker build --build-arg APP_VERSION=$(IMAGE_TAG) --build-arg GIT_SHA=$(GIT_SHA) $(BUILD_ARGS_API) -t $(IMAGE_PREFIX)/api:$(IMAGE_TAG) backend
	docker build --build-arg APP_VERSION=$(IMAGE_TAG) --build-arg GIT_SHA=$(GIT_SHA) $(BUILD_ARGS_WEB) -t $(IMAGE_PREFIX)/web:$(IMAGE_TAG) frontend

scan-image: ## Trivy: сканування зібраних образів (шлюз якості)
	trivy image --scanners vuln $(TRIVY_FLAGS) $(IMAGE_PREFIX)/api:$(IMAGE_TAG)
	trivy image --scanners vuln $(TRIVY_FLAGS) $(IMAGE_PREFIX)/web:$(IMAGE_TAG)

up: ## Запустити застосунок локально (потрібен файл .env)
	docker compose up -d --build --wait

down: ## Зупинити застосунок (том із даними зберігається)
	docker compose down

logs: ## Логи всіх сервісів
	docker compose logs -f --tail=100

smoke: ## Smoke-тест запущеного стеку
	./scripts/smoke-test.sh http://localhost:$${WEB_PORT:-8080} --full

ci: lint test scan-fs scan-config build scan-image ## Повний локальний прогін шлюзів якості
