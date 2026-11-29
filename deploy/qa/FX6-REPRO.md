# Tái lập FX-6 (V2B4-IMP-2 / B4-Q07)

Mục tiêu: QA (TV1) chạy lại đúng worker `match-paper-orders` của stack và tự đối chiếu với đáp án. Không gọi nhà cung
cấp thật; dữ liệu là fixture mô phỏng. Có hai cách, và TV1 có thể chạy cả hai.

## 1. Harness trong tiến trình (đồng hồ thử, không đổi production)

`backend/tests/test_paper_fx6_pg.py` đọc đáp án từ `docs/tv3/v2/fixtures/answers_v2.json` (khóa `cases.FX-6`) và
chạy khớp bằng `paper_trading.match_pending_orders(..., now=world["clock"].now)`. Đồng hồ là `FakeClock` của bộ kiểm,
không dùng `app.core.clock.get_now`, nên hành vi production không đổi.

```powershell
cd backend
uv run --locked pytest tests/test_paper_fx6_pg.py -q
```

Khẳng định trong file: từng lệnh khớp đúng đáp án (trạng thái, phiên khớp, giá khớp, phí, thuế); mỗi lệnh khớp tạo đúng
một giao dịch `paper`; chạy lại cùng `as_of` không tạo giao dịch mới.

## 2. Stack thật, worker thật (HTTPS, tách hai nửa)

Điều kiện: stack dựng bằng project và tệp override riêng (không dùng tag dùng chung), cổng HTTPS đã biết. Nếu muốn
DB sạch, chạy trước `docker compose -p <project> -f compose.yaml -f <override> down -v` (chỉ project đó).

Trên Windows, từ thư mục gốc repo, mở PowerShell 5.1 và chạy:

```powershell
powershell -ExecutionPolicy Bypass -File deploy\qa\fx6-stack-repro.ps1 `
  -Override <đường dẫn override.yaml> -Project <tên project> -Port <cổng HTTPS>
```

Hai nửa của script:
- **Compose (Windows, `docker.exe`):** chép chứng chỉ edge (`/etc/nginx/tls/cert.pem`), nạp giá mô phỏng
  `deploy/qa/fx6-prices.sql`, lấy `asset_id` MSA từ DB, chạy worker `match-paper-orders`, đọc giá đóng cửa của phiên
  khớp và `job_runs`.
- **HTTP (WSL, `deploy/qa/qa_http.py`):** đăng ký chủ nhóm và người tham gia, tạo nhóm, đặt lệnh chờ, đọc lệnh và số
  giao dịch. TLS được kiểm đầy đủ với `SSL_CERT_FILE` trỏ tới chứng chỉ edge; không tắt xác thực. Mật khẩu được sinh
  ngẫu nhiên trong tiến trình và không ghi ra đĩa.

Trước khi dựng stack, đặt các biến để không đụng stack khác (ví dụ B2/B3/QA đang chạy):
`EDGE_HTTPS_PORT` (mặc định 8443), `EDGE_HTTP_PORT` (mặc định 8080), `IPRM_API_SUBNET` (mặc định 10.88.0.0/24, trùng
stack B2). Cổng HTTPS phải khớp `-Port`; dải API phải khác mọi mạng `*_iprm_api` đang có (`docker network ls`).

Thứ tự: smoke khi chưa có lệnh chờ (ghi riêng) → đặt lệnh chờ (ghi ID **trước** khi khớp) → worker lần 1 → đọc sau lần
1 và đối chiếu từng lệnh → worker lần 2 cùng `as_of` → đọc số giao dịch sau lần 2 → ghi `job_runs`.

Kết quả là `fx6-stack-result.json` (thư mục hiện tại) và `fx6-work\state.json` (không chứa mật khẩu).

## 3. Tiêu chí đạt

- Mọi lệnh `filled` có `fill_session` = phiên đáp án và `fill_price` = giá đóng cửa fixture của phiên đó (`match_fixture = true`).
- `rerun_adds_zero_transactions = true`.
- Hai lần chạy worker đều có `rc = 0`; `job_runs` có một dòng cho mỗi lần chạy.
- Smoke khi không có lệnh chờ trên một phiên hợp lệ có `pending_seen = 0`.
- `verdict = PASS`.

## 4. Lưu ý

- `GET /assets` không trả `id`, nên `asset_id` lấy từ DB (khoảng trống hợp đồng đã báo DO).
- Đối chiếu là với giá đóng cửa đã lưu trong DB, được nạp từ fixture; không đối chiếu lại với tệp đáp án trên stack.
- Phiên smoke phải là một phiên có trong lịch; `2026-11-20` không hợp lệ và làm worker trả lỗi.
- Trong `QA V2B4-QAC-1`, mục FX-6 chỉ là `PASS` khi TV1 chạy lại được bằng hướng dẫn này. Đến lúc đó kết quả của lượt
  này vẫn được ghi `BLOCKED` cho QAC-1.
