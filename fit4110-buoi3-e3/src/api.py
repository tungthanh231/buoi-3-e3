
import json
import os
import re
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from threading import Lock

HOST = "0.0.0.0"
PORT = 8003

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
        print("Đã tải dữ liệu từ data.json")

    except (json.JSONDecodeError, OSError) as error:
        print(f"Không thể đọc data.json: {error}")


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

    def parse_request(self):
        result = super().parse_request()

        if result:
            self.request_id = self.headers.get("X-Request-Id")

            if not self.request_id:
                self.request_id = str(uuid.uuid4())

        return result

    def log_message(self, format, *args):
        request_id = getattr(self, "request_id", "UNKNOWN")
        print(
            f"[API LOG] RequestId={request_id} "
            f"Client={self.client_address[0]} "
            f"{format % args}"
        )

    def send_json(self, status_code, data):
        response = json.dumps(
            data,
            ensure_ascii=False
        ).encode("utf-8")

        self.send_response(status_code)
        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(response)))
        self.send_header(
            "X-Request-Id",
            getattr(self, "request_id", "UNKNOWN")
        )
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

                if activity is not None:
                    activity = activity.copy()

            if activity is None:
                return self.send_error_json(
                    404,
                    "ACTIVITY_NOT_FOUND",
                    "Không tìm thấy hoạt động"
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
                        404,
                        "ACTIVITY_NOT_FOUND",
                        "Không tìm thấy hoạt động"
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
                        404,
                        "ACTIVITY_NOT_FOUND",
                        "Không tìm thấy hoạt động"
                    )

                result = [
                    item.copy()
                    for item in registrations.values()
                    if item["activityId"] == activity_id
                ]

            return self.send_json(200, {
                "activityId": activity_id,
                "total": len(result),
                "registrations": result
            })

        # GET /v1/registrations/{registrationId}
        if len(parts) == 3 and parts[:2] == ["v1", "registrations"]:
            registration_id = parts[2]

            with data_lock:
                registration = registrations.get(registration_id)

                if registration is not None:
                    registration = registration.copy()

            if registration is None:
                return self.send_error_json(
                    404,
                    "REGISTRATION_NOT_FOUND",
                    "Không tìm thấy đăng ký"
                )

            return self.send_json(200, registration)

        return self.send_error_json(
            404,
            "NOT_FOUND",
            "Không tìm thấy đường dẫn"
        )

    def do_POST(self):
        path = urlparse(self.path).path
        parts = path.strip("/").split("/")

        try:
            body = self.read_json()
        except (json.JSONDecodeError, UnicodeDecodeError):
            return self.send_error_json(
                400,
                "INVALID_JSON",
                "Dữ liệu JSON không hợp lệ"
            )

        if not isinstance(body, dict):
            return self.send_error_json(
                400,
                "VALIDATION_ERROR",
                "Dữ liệu gửi lên phải là JSON object"
            )

        # POST /v1/activities
        if path == "/v1/activities":
            title = body.get("title")
            location = body.get("location")
            start_date = body.get("startDate")
            capacity = body.get("capacity")

            if not isinstance(title, str) or not title.strip():
                return self.send_error_json(
                    400,
                    "VALIDATION_ERROR",
                    "title là bắt buộc"
                )

            if len(title) > 200:
                return self.send_error_json(
                    400,
                    "VALIDATION_ERROR",
                    "title không được vượt quá 200 ký tự"
                )

            if not isinstance(start_date, str) or not start_date.strip():
                return self.send_error_json(
                    400,
                    "VALIDATION_ERROR",
                    "startDate là bắt buộc"
                )

            if (
                not isinstance(capacity, int)
                or isinstance(capacity, bool)
                or capacity < 1
            ):
                return self.send_error_json(
                    400,
                    "VALIDATION_ERROR",
                    "capacity phải là số nguyên dương"
                )

            if location is not None and not isinstance(location, str):
                return self.send_error_json(
                    400,
                    "VALIDATION_ERROR",
                    "location phải là chuỗi"
                )

            with data_lock:
                activity_id = next_id(activities, "A")

                activity = {
                    "id": activity_id,
                    "title": title.strip(),
                    "startDate": start_date,
                    "capacity": capacity,
                    "status": "open"
                }

                if location is not None:
                    activity["location"] = location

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
            email = body.get("email", "")

            if not isinstance(email, str):
                return self.send_error_json(
                    400,
                    "INVALID_EMAIL",
                    "Email không hợp lệ"
                )

            email = email.strip().lower()

            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                return self.send_error_json(
                    400,
                    "INVALID_EMAIL",
                    "Email không hợp lệ"
                )

            with data_lock:
                activity = activities.get(activity_id)

                if activity is None:
                    return self.send_error_json(
                        404,
                        "ACTIVITY_NOT_FOUND",
                        "Không tìm thấy hoạt động"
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
                        409,
                        "ACTIVITY_FULL",
                        "Hoạt động đã hết chỗ"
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

        return self.send_error_json(
            404,
            "NOT_FOUND",
            "Không tìm thấy đường dẫn"
        )

    def do_DELETE(self):
        path = urlparse(self.path).path
        parts = path.strip("/").split("/")

        # DELETE /v1/registrations/{registrationId}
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

                if registration["status"] == "cancelled":
                    return self.send_error_json(
                        409,
                        "REGISTRATION_ALREADY_CANCELLED",
                        "Đăng ký đã được hủy trước đó"
                    )

                registration["status"] = "cancelled"
                save_data()

                result = registration.copy()

            return self.send_json(200, result)

        return self.send_error_json(
            404,
            "NOT_FOUND",
            "Không tìm thấy đường dẫn"
        )


if __name__ == "__main__":
    load_data()

    server = ThreadingHTTPServer((HOST, PORT), VolunteerHubHandler)

    print("=" * 55)
    print("VOLUNTEERHUB API - NHOM E3")
    print("=" * 55)
    print(f"Local URL: http://127.0.0.1:{PORT}")
    print(f"Radmin URL: http://26.111.78.112:{PORT}")
    print("Bind address: 0.0.0.0")
    print("Request ID logging: ENABLED")
    print("Nhan Ctrl + C de dung API")
    print("=" * 55)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDang dung server...")
    finally:
        server.server_close()
        print("Server da dung.")
