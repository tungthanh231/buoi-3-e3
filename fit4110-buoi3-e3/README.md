
# FIT4110 Buổi 3 - Nhóm E3 - VolunteerHub API

## 1. Giới thiệu

VolunteerHub API là hệ thống quản lý hoạt động tình nguyện và đăng ký tham gia do nhóm E3 thực hiện trong học phần FIT4110.

API hỗ trợ:
- Kiểm tra trạng thái dịch vụ.
- Tạo và xem thông tin hoạt động tình nguyện.
- Kiểm tra số chỗ còn trống.
- Đăng ký tham gia hoạt động.
- Xem danh sách và chi tiết đăng ký.
- Hủy đăng ký tham gia.

## 2. Công nghệ sử dụng

- Python 3
- HTTP Server
- JSON
- OpenAPI 3.0.3
- Radmin VPN
- PowerShell

## 3. Thông tin kết nối API

| Nội dung | Giá trị |
|---|---|
| Nhóm | E3 |
| Tên dịch vụ | VolunteerHub API |
| Port | 8003 |
| Bind address | 0.0.0.0 |
| Local URL | http://127.0.0.1:8003 |
| Radmin URL | http://26.111.78.112:8003 |
| Request ID | X-Request-Id |

## 4. Cấu trúc API

| Method | Endpoint | Chức năng |
|---|---|---|
| GET | /health | Kiểm tra dịch vụ |
| POST | /v1/activities | Tạo hoạt động |
| GET | /v1/activities/{activityId} | Xem chi tiết hoạt động |
| GET | /v1/activities/{activityId}/availability | Kiểm tra chỗ trống |
| POST | /v1/activities/{activityId}/registrations | Đăng ký tham gia |
| GET | /v1/activities/{activityId}/registrations | Danh sách đăng ký |
| GET | /v1/registrations/{registrationId} | Chi tiết đăng ký |
| DELETE | /v1/registrations/{registrationId} | Hủy đăng ký |

Hợp đồng API được mô tả trong file `openapi.yaml`.

## 5. Cách chạy API

Mở PowerShell tại thư mục gốc dự án và chạy:

```powershell
python .\src\api.py
```

API sử dụng:
- Host: 0.0.0.0
- Port: 8003
- Dữ liệu: data.json

Không đóng cửa sổ PowerShell đang chạy API trong khi kiểm thử.

## 6. Kiểm thử API

### 6.1. Kiểm tra Health

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8003/health" -Method GET
```

Kết quả đã quan sát: HTTP 200, dịch vụ hoạt động.

### 6.2. Kiểm tra chi tiết hoạt động

```powershell
$headers = @{
    "X-Request-Id" = "E3-LAB3-LOCAL-001"
}

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8003/v1/activities/A001" `
    -Method GET `
    -Headers $headers
```

Kết quả đã quan sát: HTTP 200, trả về thông tin hoạt động A001.

### 6.3. Kiểm tra qua địa chỉ Radmin

Địa chỉ API:

http://26.111.78.112:8003

Đã kiểm tra Health và endpoint A001 từ chính máy chủ E3 qua địa chỉ Radmin.

Lưu ý: Đây chưa phải bằng chứng kiểm thử từ máy tính khác.

### 6.4. Kiểm thử lỗi 404

```powershell
$headers = @{
    "X-Request-Id" = "E3-LAB3-ERROR-001"
}

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8003/v1/activities/A999" `
    -Method GET `
    -Headers $headers
```

Kết quả đã quan sát: HTTP 404 Not Found.

Log trên máy chủ:

```text
[API LOG] RequestId=E3-LAB3-ERROR-001 Client=127.0.0.1 "GET /v1/activities/A999 HTTP/1.1" 404 -
```

### 6.5. Request ID Logging

API hỗ trợ nhận Request ID thông qua header:

`X-Request-Id`

Nếu không gửi Request ID, API tự tạo mã yêu cầu.

Log ghi nhận:
- Request ID.
- Địa chỉ IP client.
- HTTP method.
- Đường dẫn API.
- HTTP status code.

## 7. Kiểm thử liên máy

Trạng thái: Chưa hoàn thành.

Cần sử dụng một máy tính khác đã kết nối cùng mạng Radmin VPN để gọi API E3 thông qua:

`http://26.111.78.112:8003`

Sau khi kiểm thử cần lưu:
- Kết quả gọi API từ máy consumer.
- Log Request ID trên máy provider.
- Ảnh chụp minh chứng.

## 8. Minh chứng

Các ảnh minh chứng được lưu trong thư mục `evidence/`.

Dự kiến gồm:

- `01-health-provider.png`
- `02-endpoint-consumer.png`
- `03-log-provider.png`
- `04-ca-loi.png`

Chỉ bổ sung ảnh sau khi thực hiện kiểm thử thực tế.

## 9. Tài liệu liên quan

- `openapi.yaml`: Hợp đồng API.
- `src/api.py`: Mã nguồn API.
- `data.json`: Dữ liệu hoạt động và đăng ký.
- `postman/`: Bộ kiểm thử Postman.
- `evidence/`: Minh chứng kiểm thử.
- `registry.md`: Thông tin kết nối giữa các nhóm.
- `tickets.md`: Các vấn đề cần xử lý.

## 10. Kết luận

API nhóm E3 đã chạy thành công trên cổng 8003. Các kiểm thử Health, truy vấn hoạt động, truy cập qua địa chỉ Radmin trên máy chủ và trường hợp lỗi 404 đã có kết quả thực tế.

Kiểm thử liên máy, hoàn thiện ảnh minh chứng và cập nhật thông tin kho GitHub là các công việc cần tiếp tục thực hiện.
