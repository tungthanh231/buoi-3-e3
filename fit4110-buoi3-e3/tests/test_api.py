import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src.api import Handler, activities


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def call(self, path, data=None):
        headers = {"X-Request-Id": "e3-local-" + self._testMethodName}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = Request(self.base + path, data=None if data is None else
                          json.dumps(data).encode("utf-8"), headers=headers)
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            return response.status, json.load(response), response.headers["X-Request-Id"]

    def test_health(self):
        status, body, request_id = self.call("/health")
        self.assertEqual((status, body["status"]), (200, "ok"))
        self.assertEqual(request_id, "e3-local-test_health")

    def test_web_page(self):
        with urlopen(self.base + "/", timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertIn("VolunteerHub", response.read().decode("utf-8"))
            self.assertIn("text/html", response.headers["Content-Type"])

    def test_create_and_get(self):
        status, body, _ = self.call("/v1/activities", {
            "title": "Dọn rác bờ hồ", "location": "Hồ Tây, Hà Nội",
            "startDate": "2026-12-27", "capacity": 30})
        self.assertEqual(status, 201)
        self.assertEqual(body["status"], "open")
        status, fetched, _ = self.call("/v1/activities/" + body["id"])
        self.assertEqual((status, fetched), (200, body))

    def test_invalid_body(self):
        status, body, _ = self.call("/v1/activities", {"capacity": 0})
        self.assertEqual((status, body["code"]), (400, "VALIDATION_ERROR"))

    def test_invalid_date(self):
        status, body, _ = self.call("/v1/activities", {
            "title": "Hoạt động mẫu", "startDate": "2026-02-30", "capacity": 1})
        self.assertEqual((status, body["code"]), (400, "VALIDATION_ERROR"))

    def test_missing_activity(self):
        status, body, _ = self.call("/v1/activities/A999")
        self.assertEqual((status, body["code"]), (404, "ACTIVITY_NOT_FOUND"))


if __name__ == "__main__":
    unittest.main()
