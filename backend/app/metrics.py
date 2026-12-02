"""Метрики Prometheus: RED-показники HTTP та прикладні лічильники."""

import time

from prometheus_client import Counter, Gauge, Histogram
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Кількість оброблених HTTP-запитів",
    ["method", "path", "status"],
)
HTTP_DURATION = Histogram(
    "http_request_duration_seconds",
    "Тривалість обробки HTTP-запиту, с",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.5, 5.0),
)
HTTP_IN_PROGRESS = Gauge("http_requests_in_progress", "Запити, що обробляються просто зараз")
APP_INFO = Gauge("docflow_app_info", "Версія та середовище застосунку", ["version", "env"])
DOCUMENTS_CREATED = Counter("docflow_documents_created_total", "Створені документи", ["doc_type"])
DOCUMENT_TRANSITIONS = Counter("docflow_document_transitions_total", "Зміни статусу документів", ["action"])
CACHE_REQUESTS = Counter("docflow_cache_requests_total", "Звернення до кешу Redis", ["cache", "result"])
DEPENDENCY_UP = Gauge("docflow_dependency_up", "Доступність залежності (1 — доступна)", ["dependency"])

_SKIP_PATHS = {"/metrics"}


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path in _SKIP_PATHS:
            return await call_next(request)
        HTTP_IN_PROGRESS.inc()
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            elapsed = time.perf_counter() - started
            route = request.scope.get("route")
            # Шаблон маршруту замість фактичного шляху — щоб не роздувати кардинальність.
            path = getattr(route, "path", "unmatched")
            HTTP_REQUESTS.labels(request.method, path, str(status)).inc()
            HTTP_DURATION.labels(request.method, path).observe(elapsed)
            HTTP_IN_PROGRESS.dec()
