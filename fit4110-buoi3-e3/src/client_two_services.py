"""Display independent GET results from two configured business endpoints."""
import argparse
import json
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def fetch(url):
    for attempt in range(2):
        try:
            with urlopen(url, timeout=5) as response:
                return {"status": response.status, "data": json.load(response)}
        except HTTPError as exc:
            if exc.code == 503 and attempt == 0:
                continue
            return {"status": exc.code, "error": "Dịch vụ trả lỗi"}
        except (URLError, TimeoutError) as exc:
            if attempt == 0:
                continue
            return {"error": f"Không nhận được phản hồi: {exc}"}
        except (ValueError, OSError) as exc:
            return {"error": f"Không đọc được dữ liệu: {exc}"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("service1", help="URL GET nghiệp vụ của BE1")
    parser.add_argument("service2", help="URL GET nghiệp vụ của BE2")
    args = parser.parse_args()
    for label, url in (("BE1", args.service1), ("BE2", args.service2)):
        print(label, url, json.dumps(fetch(url), ensure_ascii=False))


if __name__ == "__main__":
    main()
