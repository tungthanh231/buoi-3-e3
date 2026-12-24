
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from threading import Lock

HOST = "0.0.0.0"
PORT = 12000

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(os.path.dirname(BASE_DIR), "data.json")

activities = {}
registrations = {}
data_lock = Lock()


def load_data():
    global activities, registrations

    if not os.path.exists(DATA_FILE):
        return

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        activities = data.get("activities", {})
        registrations = data.get("registrations", {})
    except (json.JSONDecodeError, OSError):
        print("Không thể đọc data.json")


def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(
            {
                "activities": activities,
                "registrations": registrations
            },
            file,
            ensure_ascii=False,
            indent=4
        )


def next_id(records, prefix):
    numbers = []

    for record_id in records:
        match = re.fullmatch(prefix + r"(\d+)", record_id)
        if match:
            numbers.append(int(match.group(1)))

    number = max(numbers, default=0) + 1
    return f"{prefix}{number:03d}"


class VolunteerHubHandler(BaseHTTPRequestHandler):

    def send_json(self, status_code, data):
        response = json.dumps(data, ensure_ascii=False).encode("utf-8")

        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def send_error_json(self, status_code, code, message):
        self.send_json(status_code, {
            "code": code,
            "message": message
        })

    def read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}

        body = self.rfile.read(length)
        return json.loads(body.decode("utf-8"))

    def do_GET(self):
        path = urlparse(self.path).path
        parts = path.strip("/").split("/")

        if path == "/health":
            return self.send_json(200, {
                "status": "ok",
                "service": "volunteerhub-api",
                "version": "1.0.0"
            })

        if path == "/":
            return self.send_json(200, {
                "service": "VolunteerHub API",
                "version": "1.0.0"
            })

        # GET /v1/activities/{activityId}
        if len(parts) == 3 and parts[:2] == ["v1", "activities"]:
            activity_id = parts[2]

            with data_lock:
                activity = activities.get(activity_id)

            if activity is None:
                return self.send_error_json(
                    404, "ACTIVITY_NOT_FOUND", "Không tìm thấy hoạt động"
                )

            return self.send_json(200, activity)

        # GET /v1/activities/{activityId}/availability
        if (
            len(parts) == 4
            and parts[:2] == ["v1", "activities"]
            and parts[3] == "availability"
        ):
            activity_id = parts[2]

            with data_lock:
                activity = activities.get(activity_id)

                if activity is None:
                    return self.send_error_json(
                        404, "ACTIVITY_NOT_FOUND", "Không tìm thấy hoạt động"
                    )

                confirmed = sum(
                    1 for item in registrations.values()
                    if item["activityId"] == activity_id
                    and item["status"] == "confirmed"
                )

                capacity = activity["capacity"]

                result = {
                    "activityId": activity_id,
                    "capacity": capacity,
                    "registered": confirmed,
                    "remaining": max(0, capacity - confirmed),
                    "isFull": confirmed >= capacity
                }

            return self.send_json(200, result)

        # GET /v1/activities/{activityId}/registrations
        if (
            len(parts) == 4
            and parts[:2] == ["v1", "activities"]
            and parts[3] == "registrations"
        ):
            activity_id = parts[2]

            with data_lock:
                if activity_id not in activities:
                    return self.send_error_json(
                        404, "ACTIVITY_NOT_FOUND", "Không tìm thấy hoạt động"
                    )

                result = [
                    item.copy()
                    for item in registrations.values()
                    if item["activityId"] == activity_id
                ]

            return self.send_json(200, {
                "activityId": activity_id,
                "registrations": result
            })

        # GET /v1/registrations/{registrationId}
        if len(parts) == 3 and parts[:2] == ["v1", "registrations"]:
            registration_id = parts[2]

            with data_lock:
                registration = registrations.get(registration_id)

            if registration is None:
                return self.send_error_json(
                    404,
                    "REGISTRATION_NOT_FOUND",
                    "Không tìm thấy đăng ký"
                )

            return self.send_json(200, registration)

        return self.send_error_json(404, "NOT_FOUND", "Không tìm thấy đường dẫn")

    def do_POST(self):
        path = urlparse(self.path).path
        parts = path.strip("/").split("/")

        try:
            body = self.read_json()
        except (json.JSONDecodeError, UnicodeDecodeError):
            return self.send_error_json(
                400, "INVALID_JSON", "Dữ liệu JSON không hợp lệ"
            )

        # POST /v1/activities
        if path == "/v1/activities":
            title = body.get("title")
            location = body.get("location")
            start_date = body.get("startDate")
            capacity = body.get("capacity")

            if not title or not location or not start_date:
                return self.send_error_json(
                    400, "MISSING_FIELDS", "Thiếu thông tin hoạt động"
                )

            if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity <= 0:
                return self.send_error_json(
                    400, "INVALID_CAPACITY", "Sức chứa phải là số nguyên dương"
                )

            with data_lock:
                activity_id = next_id(activities, "A")

                activity = {
                    "id": activity_id,
                    "title": title,
                    "location": location,
                    "startDate": start_date,
                    "capacity": capacity,
                    "status": "open"
                }

                activities[activity_id] = activity
                save_data()

            return self.send_json(201, activity)

        # POST /v1/activities/{activityId}/registrations
        if (
            len(parts) == 4
            and parts[:2] == ["v1", "activities"]
            and parts[3] == "registrations"
        ):
            activity_id = parts[2]
            email = body.get("email", "").strip().lower()

            if not email or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                return self.send_error_json(
                    400, "INVALID_EMAIL", "Email không hợp lệ"
                )

            with data_lock:
                activity = activities.get(activity_id)

                if activity is None:
                    return self.send_error_json(
                        404, "ACTIVITY_NOT_FOUND", "Không tìm thấy hoạt động"
                    )

                for item in registrations.values():
                    if (
                        item["activityId"] == activity_id
                        and item["email"].lower() == email
                        and item["status"] == "confirmed"
                    ):
                        return self.send_error_json(
                            409,
                            "DUPLICATE_REGISTRATION",
                            "Email này đã đăng ký hoạt động"
                        )

                confirmed = sum(
                    1 for item in registrations.values()
                    if item["activityId"] == activity_id
                    and item["status"] == "confirmed"
                )

                if confirmed >= activity["capacity"]:
                    return self.send_error_json(
                        409, "ACTIVITY_FULL", "Hoạt động đã đủ số lượng"
                    )

                registration_id = next_id(registrations, "R")

                registration = {
                    "id": registration_id,
                    "activityId": activity_id,
                    "email": email,
                    "status": "confirmed"
                }

                registrations[registration_id] = registration
                save_data()

            return self.send_json(201, registration)

        return self.send_error_json(404, "NOT_FOUND", "Không tìm thấy đường dẫn")

    def do_DELETE(self):
        path = urlparse(self.path).path
        parts = path.strip("/").split("/")

        # DELETE /v1/registrations/{registrationId}
        if len(parts) == 3 and parts[:2] == ["v1", "registrations"]:
            registration_id = parts[2]

            with data_lock:
                if registration_id not in registrations:
                    return self.send_error_json(
                        404,
                        "REGISTRATION_NOT_FOUND",
                        "Không tìm thấy đăng ký"
                    )

                deleted_registration = registrations.pop(registration_id)
                save_data()

            return self.send_json(200, {
                "message": "Đã xóa đăng ký thành công",
                "registration": deleted_registration
            })

        return self.send_error_json(404, "NOT_FOUND", "Không tìm thấy đường dẫn")


if __name__ == "__main__":
    load_data()

    server = ThreadingHTTPServer((HOST, PORT), VolunteerHubHandler)

    print("VolunteerHub API đang chạy...")
    print(f"Local URL: http://127.0.0.1:{PORT}")
    print(f"Radmin URL: http://26.22.37.236:{PORT}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nĐang dừng server...")
    finally:
        server.server_close()
