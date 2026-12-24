"""Run a local functional demonstration and save observed responses and logs."""
import contextlib
import io
import json
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from http.server import ThreadingHTTPServer

from src.api import Handler, activities


def main():
    output = Path("evidence")
    output.mkdir(exist_ok=True)
    logs = io.StringIO()
    results = []
    activities.clear()
    with contextlib.redirect_stdout(logs):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = Thread(target=server.serve_forever)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"

            def call(method, path, request_id, body=None):
                headers = {"X-Request-Id": request_id}
                data = None
                if body is not None:
                    headers["Content-Type"] = "application/json"
                    data = json.dumps(body).encode("utf-8")
                request = Request(base + path, data=data, headers=headers, method=method)
                try:
                    response = urlopen(request, timeout=5)
                except HTTPError as exc:
                    response = exc
                with response:
                    result = {"method": method, "url": base + path,
                              "requestId": response.headers["X-Request-Id"],
                              "status": response.status, "body": json.load(response)}
                results.append(result)
                return result

            try:
                call("GET", "/health", "e3-local-health")
                created = call("POST", "/v1/activities", "e3-local-create", {
                    "title": "Dọn rác bờ hồ", "location": "Hồ Tây, Hà Nội",
                    "startDate": "2026-12-27", "capacity": 30})
                call("GET", "/v1/activities/" + created["body"]["id"], "e3-local-get")
                call("POST", "/v1/activities", "e3-local-invalid", {"capacity": 0})
                call("GET", "/v1/activities/A999", "e3-local-missing")
            finally:
                server.shutdown()
                thread.join()
    (output / "local-responses.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "local-provider.log").write_text(logs.getvalue(), encoding="utf-8")
    print("Saved local responses and provider log to evidence/")


if __name__ == "__main__":
    main()
