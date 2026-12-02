#!/usr/bin/env python3
"""Генератор дашборда Grafana «DocFlow — огляд» (dashboard as code).

Запуск:  python3 scripts/gen-dashboard.py > monitoring/grafana/dashboards/docflow-overview.json

Дашборд складається з трьох рядів відповідно до завдання ЛР5:
  1) застосунок — RED / Golden Signals та SLI;
  2) сервер — USE (CPU, RAM, диск, мережа);
  3) контейнери — споживання ресурсів кожним сервісом (cAdvisor).
"""

import json
import sys

DS = {"type": "prometheus", "uid": "prometheus"}
API = 'job="docflow-api", path=~"/api/.*"'
CONTAINERS = 'container_label_com_docker_compose_project="docflow"'
_next_id = 0


def _id() -> int:
    global _next_id
    _next_id += 1
    return _next_id


def target(expr: str, legend: str = "", ref: str = "A") -> dict:
    return {"datasource": DS, "expr": expr, "legendFormat": legend, "refId": ref, "range": True, "instant": False}


def row(title: str, y: int) -> dict:
    return {"type": "row", "title": title, "id": _id(), "collapsed": False, "gridPos": {"h": 1, "w": 24, "x": 0, "y": y}}


def stat(title, expr, unit, x, y, w=4, thresholds=None, decimals=None, description=""):
    steps = thresholds or [{"color": "green", "value": None}]
    defaults = {"unit": unit, "thresholds": {"mode": "absolute", "steps": steps}, "color": {"mode": "thresholds"}}
    if decimals is not None:
        defaults["decimals"] = decimals
    return {
        "type": "stat",
        "title": title,
        "description": description,
        "id": _id(),
        "datasource": DS,
        "gridPos": {"h": 4, "w": w, "x": x, "y": y},
        "targets": [target(expr)],
        "fieldConfig": {"defaults": defaults, "overrides": []},
        "options": {
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "colorMode": "value",
            "graphMode": "area",
            "textMode": "auto",
        },
    }


def timeseries(title, targets, unit, x, y, w=8, h=8, description="", stack=False, max_=None, threshold=None):
    custom = {"lineWidth": 2, "fillOpacity": 12, "showPoints": "never", "spanNulls": False}
    if stack:
        custom["stacking"] = {"mode": "normal", "group": "A"}
    defaults = {"unit": unit, "custom": custom, "min": 0}
    if max_ is not None:
        defaults["max"] = max_
    if threshold is not None:
        defaults["thresholds"] = {
            "mode": "absolute",
            "steps": [{"color": "green", "value": None}, {"color": "red", "value": threshold}],
        }
        custom["thresholdsStyle"] = {"mode": "dashed"}
    return {
        "type": "timeseries",
        "title": title,
        "description": description,
        "id": _id(),
        "datasource": DS,
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "targets": targets,
        "fieldConfig": {"defaults": defaults, "overrides": []},
        "options": {
            "legend": {"displayMode": "list", "placement": "bottom", "showLegend": True},
            "tooltip": {"mode": "multi", "sort": "desc"},
        },
    }


def build() -> dict:
    panels = []
    y = 0
    # ------------------------------------------------------------------ Ряд 1
    panels.append(row("Застосунок: RED / Golden Signals та SLI", y))
    y += 1
    red_green = [{"color": "red", "value": None}, {"color": "green", "value": 1}]
    panels += [
        stat("Доступність (/readyz)", 'probe_success{job="blackbox-http"}', "none", 0, y,
             thresholds=red_green, description="1 — синтетична перевірка через Nginx отримує HTTP 200"),
        stat("SLI доступності за 1 год", "docflow:availability:ratio1h", "percentunit", 4, y, decimals=2,
             thresholds=[{"color": "red", "value": None}, {"color": "orange", "value": 0.99}, {"color": "green", "value": 0.995}],
             description="SLO: не менше 99,5 %"),
        stat("Rate: запитів за секунду", "docflow:http_requests:rate1m", "reqps", 8, y, decimals=1),
        stat("Errors: частка 5xx", "sum(docflow:http_errors:ratio1m) or vector(0)", "percentunit", 12, y, decimals=2,
             thresholds=[{"color": "green", "value": None}, {"color": "orange", "value": 0.01}, {"color": "red", "value": 0.05}],
             description="SLO: менше 1 %"),
        stat("Duration: p95", "docflow:http_latency:p95_1m", "s", 16, y, decimals=3,
             thresholds=[{"color": "green", "value": None}, {"color": "orange", "value": 0.2}, {"color": "red", "value": 0.3}],
             description="SLO: p95 менше 300 мс"),
        stat("Активні сповіщення", 'count(ALERTS{alertstate="firing"}) or vector(0)', "none", 20, y,
             thresholds=[{"color": "green", "value": None}, {"color": "red", "value": 1}]),
    ]
    y += 4
    panels += [
        timeseries("Rate — запити за секунду за класом відповіді", [
            target(f'sum by (code) (label_replace(rate(http_requests_total{{{API}}}[1m]), "code", "${{1}}xx", "status", "(.).."))',
                   "{{code}}"),
        ], "reqps", 0, y, stack=True),
        timeseries("Errors — частка відповідей 5xx", [
            target("sum(docflow:http_errors:ratio1m) or vector(0)", "частка 5xx"),
        ], "percentunit", 8, y, max_=1, threshold=0.05, description="Червона лінія — поріг сповіщення DocflowHighErrorRate (5 %)"),
        timeseries("Duration — час відповіді (перцентилі)", [
            target(f'histogram_quantile(0.50, sum by (le) (rate(http_request_duration_seconds_bucket{{{API}}}[1m])))', "p50", "A"),
            target("docflow:http_latency:p95_1m", "p95", "B"),
            target("docflow:http_latency:p99_1m", "p99", "C"),
        ], "s", 16, y, threshold=0.3, description="Червона лінія — SLO p95 = 300 мс"),
    ]
    y += 8
    panels += [
        timeseries("Доступність: синтетична перевірка та репліки API", [
            target('probe_success{job="blackbox-http"}', "перевірка /readyz (1 = OK)", "A"),
            target('count(up{job="docflow-api"} == 1) or vector(0)', "робочих реплік API", "B"),
            target("min by (dependency) (docflow_dependency_up)", "залежність {{dependency}}", "C"),
        ], "none", 0, y),
        timeseries("Saturation — одночасні запити та запити за маршрутами", [
            target('sum(http_requests_in_progress{job="docflow-api"})', "в обробці зараз", "A"),
            target(f'topk(5, sum by (method, path) (rate(http_requests_total{{{API}}}[1m])))', "{{method}} {{path}}", "B"),
        ], "short", 8, y),
        timeseries("Прикладні метрики: документи та кеш", [
            target("sum(rate(docflow_documents_created_total[1m])) * 60", "створено документів за хв", "A"),
            target("sum(rate(docflow_document_transitions_total[1m])) * 60", "змін статусу за хв", "B"),
            target('100 * sum(rate(docflow_cache_requests_total{result="hit"}[1m])) / sum(rate(docflow_cache_requests_total[1m]))',
                   "влучань у кеш, %", "C"),
        ], "short", 16, y),
    ]
    y += 8
    # ------------------------------------------------------------------ Ряд 2
    panels.append(row("Сервер: USE (CPU, RAM, диск, мережа)", y))
    y += 1
    panels += [
        timeseries("CPU — утилізація, %", [
            target('100 * (1 - avg(rate(node_cpu_seconds_total{mode="idle"}[1m])))', "зайнято CPU", "A"),
            target('100 * avg(rate(node_cpu_seconds_total{mode="iowait"}[1m]))', "iowait", "B"),
        ], "percent", 0, y, w=6, max_=100, threshold=85, description="Червона лінія — поріг сповіщення HostHighCpu (85 %)"),
        timeseries("CPU — насичення (load average)", [
            target("node_load1", "load1", "A"),
            target("node_load5", "load5", "B"),
            target('count(node_cpu_seconds_total{mode="idle"})', "кількість ядер", "C"),
        ], "short", 6, y, w=6),
        timeseries("RAM — використання", [
            target("node_memory_MemTotal_bytes - node_memory_MemAvailable_bytes", "використано", "A"),
            target("node_memory_MemTotal_bytes", "усього", "B"),
        ], "bytes", 12, y, w=6),
        timeseries("Диск — зайнято, %", [
            target('100 * (1 - node_filesystem_avail_bytes{mountpoint=~"/|/var/lib/docker"}'
                   ' / node_filesystem_size_bytes{mountpoint=~"/|/var/lib/docker"})', "{{mountpoint}}", "A"),
        ], "percent", 18, y, w=6, max_=100, threshold=85),
    ]
    y += 8
    panels += [
        timeseries("Disk I/O — читання / запис", [
            target("sum(rate(node_disk_read_bytes_total[1m]))", "читання", "A"),
            target("sum(rate(node_disk_written_bytes_total[1m]))", "запис", "B"),
        ], "Bps", 0, y, w=12),
        timeseries("Мережа — прийом / передача", [
            target('sum(rate(node_network_receive_bytes_total{device!~"lo|veth.*|br-.*|docker.*"}[1m]))', "прийом", "A"),
            target('sum(rate(node_network_transmit_bytes_total{device!~"lo|veth.*|br-.*|docker.*"}[1m]))', "передача", "B"),
        ], "Bps", 12, y, w=12),
    ]
    y += 8
    # ------------------------------------------------------------------ Ряд 3
    panels.append(row("Контейнери: ресурси кожного сервісу (cAdvisor)", y))
    y += 1
    by = "container_label_com_docker_compose_service"
    panels += [
        timeseries("CPU за сервісами, % одного ядра", [
            target(f"100 * sum by ({by}) (rate(container_cpu_usage_seconds_total{{{CONTAINERS}}}[1m]))", "{{" + by + "}}"),
        ], "percent", 0, y),
        timeseries("Пам'ять за сервісами (working set)", [
            target(f"sum by ({by}) (container_memory_working_set_bytes{{{CONTAINERS}}})", "{{" + by + "}}"),
        ], "bytes", 8, y),
        timeseries("Мережа за сервісами — прийом + передача", [
            target(f"sum by ({by}) (rate(container_network_receive_bytes_total{{{CONTAINERS}}}[1m])"
                   f" + rate(container_network_transmit_bytes_total{{{CONTAINERS}}}[1m]))", "{{" + by + "}}"),
        ], "Bps", 16, y),
    ]
    y += 8
    panels += [
        timeseries("Кількість запущених контейнерів проєкту", [
            target(f"count(container_last_seen{{{CONTAINERS}}})", "контейнерів", "A"),
        ], "short", 0, y, w=12, h=6),
        timeseries("Час роботи контейнерів без перезапуску", [
            target(f"min by ({by}) (time() - container_start_time_seconds{{{CONTAINERS}}})", "{{" + by + "}}"),
        ], "s", 12, y, w=12, h=6, description="Падіння до нуля — контейнер перестворено або перезапущено (реліз, збій)"),
    ]
    return {
        "uid": "docflow-overview",
        "title": "DocFlow — огляд (RED + USE + контейнери)",
        "tags": ["docflow", "red", "use"],
        "timezone": "browser",
        "schemaVersion": 39,
        "version": 1,
        "editable": False,
        "graphTooltip": 1,
        "refresh": "10s",
        "time": {"from": "now-30m", "to": "now"},
        "annotations": {
            "list": [
                {
                    "name": "Сповіщення",
                    "datasource": DS,
                    "enable": True,
                    "iconColor": "red",
                    "expr": 'ALERTS{alertstate="firing"}',
                    "step": "15s",
                    "titleFormat": "{{alertname}}",
                    "tagKeys": "severity,service",
                }
            ]
        },
        "panels": panels,
    }


if __name__ == "__main__":
    json.dump(build(), sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
