#!/usr/bin/env python3
"""Генератор навантаження для DocFlow (лише стандартна бібліотека Python).

Відкрита модель навантаження: запити надсилаються із заданою інтенсивністю
(RPS) незалежно від швидкості відповідей, тому сповільнення сервера не
«приховується». Профіль запитів наближений до реального використання:
70 % — перегляд реєстру, 15 % — статистика, 10 % — створення документа,
5 % — подання документа на погодження.

Приклад:
    python3 scripts/loadgen.py --url http://localhost:8080 --rps 50 --duration 300
"""

import argparse
import json
import queue
import random
import threading
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime


def call(method: str, url: str, api_key: str | None = None, body: dict | None = None, timeout: float = 5.0):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method)  # noqa: S310 (адреса задається оператором)
    if api_key:
        request.add_header("X-API-Key", api_key)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            payload = response.read()
            return response.status, time.perf_counter() - started, payload
    except urllib.error.HTTPError as exc:
        return exc.code, time.perf_counter() - started, b""
    except Exception:  # noqa: BLE001 — мережеві помилки й тайм-аути рахуються як код 0
        return 0, time.perf_counter() - started, b""


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(p * (len(ordered) - 1))))]


class Stats:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset_window()
        self.total = {"sent": 0, "ok": 0, "client_err": 0, "server_err": 0, "net_err": 0}
        self.all_latencies: list[float] = []

    def reset_window(self) -> None:
        self.window = {"sent": 0, "ok": 0, "client_err": 0, "server_err": 0, "net_err": 0}
        self.window_latencies: list[float] = []

    def add(self, status: int, latency: float) -> None:
        if status == 0:
            kind = "net_err"
        elif status >= 500:
            kind = "server_err"
        elif status >= 400:
            kind = "client_err"
        else:
            kind = "ok"
        with self.lock:
            for bucket in (self.window, self.total):
                bucket["sent"] += 1
                bucket[kind] += 1
            if kind == "ok":
                self.window_latencies.append(latency)
                self.all_latencies.append(latency)


def main() -> None:
    parser = argparse.ArgumentParser(description="Генератор навантаження DocFlow")
    parser.add_argument("--url", required=True, help="базова адреса, наприклад http://localhost:8080")
    parser.add_argument("--rps", type=float, default=50, help="цільова інтенсивність, запитів за секунду")
    parser.add_argument("--duration", type=int, default=60, help="тривалість, с")
    parser.add_argument("--workers", type=int, default=32, help="кількість потоків-виконавців")
    parser.add_argument("--report-interval", type=int, default=10, help="період проміжного звіту, с")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = random.Random(args.seed)  # noqa: S311 (не для криптографії)
    api = args.url.rstrip("/") + "/api/v1"

    # Підготовка: тестова організація та кілька документів.
    api_key = None
    for _ in range(30):
        status, _, payload = call("POST", f"{api}/organizations", body={"name": f"loadtest-{int(time.time())}-{rng.randint(0, 9999)}"})
        if status == 201:
            api_key = json.loads(payload)["api_key"]
            break
        time.sleep(2)
    if api_key is None:
        raise SystemExit("не вдалося створити тестову організацію")
    drafts: queue.SimpleQueue[int] = queue.SimpleQueue()

    stats = Stats()
    jobs: queue.Queue = queue.Queue()

    def one_request(kind: str) -> None:
        if kind == "list":
            status, latency, _ = call("GET", f"{api}/documents?limit=20", api_key)
        elif kind == "stats":
            status, latency, _ = call("GET", f"{api}/stats", api_key)
        elif kind == "create":
            body = {"title": f"Документ навантаження {rng.randint(1, 10**6)}", "doc_type": "invoice", "author": "Load Test"}
            status, latency, payload = call("POST", f"{api}/documents", api_key, body)
            if status == 201:
                drafts.put(json.loads(payload)["id"])
        else:  # submit
            try:
                doc_id = drafts.get_nowait()
            except queue.Empty:
                status, latency, _ = call("GET", f"{api}/stats", api_key)
            else:
                status, latency, _ = call("POST", f"{api}/documents/{doc_id}/submit", api_key, {"actor": "Load Test"})
        stats.add(status, latency)

    def worker() -> None:
        while True:
            kind = jobs.get()
            if kind is None:
                return
            one_request(kind)

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(args.workers)]
    for thread in threads:
        thread.start()

    kinds = ["list"] * 70 + ["stats"] * 15 + ["create"] * 10 + ["submit"] * 5
    interval = 1.0 / args.rps
    started = time.perf_counter()
    next_report = started + args.report_interval
    scheduled = 0
    print(f"# {datetime.now(UTC).isoformat(timespec='seconds')} старт: {args.url}, {args.rps} RPS, {args.duration} с", flush=True)
    print("# час_UTC  надіслано  2xx  4xx  5xx  мережеві_помилки  p50_мс  p95_мс  p99_мс  (за інтервал)", flush=True)
    while True:
        now = time.perf_counter()
        if now - started >= args.duration:
            break
        target_time = started + scheduled * interval
        if now < target_time:
            time.sleep(min(target_time - now, 0.05))
            continue
        jobs.put(rng.choice(kinds))
        scheduled += 1
        if now >= next_report:
            with stats.lock:
                w, lat = stats.window, stats.window_latencies
                print(
                    f"{datetime.now(UTC).strftime('%H:%M:%S')}  {w['sent']:5d}  {w['ok']:5d}  {w['client_err']:4d}  {w['server_err']:4d}  "
                    f"{w['net_err']:4d}  {percentile(lat, 0.50) * 1000:7.1f}  {percentile(lat, 0.95) * 1000:7.1f}  {percentile(lat, 0.99) * 1000:7.1f}",
                    flush=True,
                )
                stats.reset_window()
            next_report += args.report_interval

    for _ in threads:
        jobs.put(None)
    for thread in threads:
        thread.join(timeout=10)

    elapsed = time.perf_counter() - started
    t, lat = stats.total, stats.all_latencies
    failed = t["server_err"] + t["net_err"]
    print("# ---------------- підсумок ----------------")
    print(f"тривалість: {elapsed:.1f} с; надіслано запитів: {t['sent']}; фактична інтенсивність: {t['sent'] / elapsed:.1f} RPS")
    print(f"успішних (2xx): {t['ok']}; 4xx: {t['client_err']}; 5xx: {t['server_err']}; мережевих помилок/тайм-аутів: {t['net_err']}")
    print(f"частка невдалих запитів (5xx + мережеві): {100 * failed / max(t['sent'], 1):.3f} %")
    print(
        f"час відповіді успішних запитів: p50 = {percentile(lat, 0.50) * 1000:.1f} мс; "
        f"p95 = {percentile(lat, 0.95) * 1000:.1f} мс; p99 = {percentile(lat, 0.99) * 1000:.1f} мс; "
        f"max = {max(lat, default=0) * 1000:.1f} мс"
    )


if __name__ == "__main__":
    main()
