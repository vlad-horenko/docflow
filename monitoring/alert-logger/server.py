"""Журнал сповіщень: мінімальний приймач webhook від Alertmanager.

Кожне отримане сповіщення друкується одним рядком JSON у stdout (далі його
підхоплює драйвер логування Docker). Потрібен, щоб мати незалежне від
месенджера підтвердження доставки сповіщень і час їх надходження.
Використовується лише стандартна бібліотека Python.
"""

import json
import sys
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802 (ім'я методу задає http.server)
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self.send_response(400)
            self.end_headers()
            return
        received = datetime.now(UTC).isoformat(timespec="seconds")
        for alert in payload.get("alerts", []):
            record = {
                "received_at": received,
                "receiver": payload.get("receiver"),
                "status": alert.get("status"),
                "alertname": alert.get("labels", {}).get("alertname"),
                "severity": alert.get("labels", {}).get("severity"),
                "service": alert.get("labels", {}).get("service"),
                "summary": alert.get("annotations", {}).get("summary"),
                "description": alert.get("annotations", {}).get("description"),
                "starts_at": alert.get("startsAt"),
                "ends_at": alert.get("endsAt"),
            }
            print(json.dumps(record, ensure_ascii=False), flush=True)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok\n")

    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"alert-logger ok\n")

    def log_message(self, *args):  # штатний access-лог не потрібен
        return


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()  # noqa: S104
