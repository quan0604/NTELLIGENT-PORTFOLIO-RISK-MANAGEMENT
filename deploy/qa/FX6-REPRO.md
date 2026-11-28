# Tái lập FX-6 (V2B4-IMP-2 / B4-Q07)

Mục tiêu: QA chạy lại đúng worker `match-paper-orders` và tự đối chiếu với đáp án. Không gọi nhà cung cấp thật;
dữ liệu là fixture mô phỏng.

## 1. Harness trong tiến trình (dùng đồng hồ thử có sẵn)

`backend/tests/test_paper_fx6_pg.py` đọc đáp án từ `docs/tv3/v2/fixtures/answers_v2.json` (khóa `cases.FX-6`) và
chạy khớp bằng `paper_trading.match_pending_orders(..., now=world["clock"].now)`. Đồng hồ là `FakeClock` của bộ
kiểm, không dùng `app.core.clock.get_now`, nên không đổi hành vi production.

```powershell
cd backend
uv run --locked pytest tests/test_paper_fx6_pg.py -q
```

Các khẳng định trong file:
- từng lệnh khớp đúng đáp án: trạng thái, phiên khớp, giá khớp, phí, thuế;
- mỗi lệnh khớp tạo đúng một giao dịch `paper`;
- chạy lại cùng `as_of` không tạo giao dịch mới;
- bảng xếp hạng và trường hợp biên khớp đáp án.

## 2. Stack (đúng worker của stack, HTTPS)

Yêu cầu: stack đã dựng với project và file override riêng (không dùng tag dùng chung).

```powershell
powershell -ExecutionPolicy Bypass -File deploy\qa\fx6-stack-repro.ps1 `
  -Override <đường dẫn override.yaml> -Project <tên project> -BaseUrl https://localhost:<cổng HTTPS>
```

Script làm lần lượt:
1. nạp giá mô phỏng `deploy/qa/fx6-prices.sql` (idempotent, `ON CONFLICT DO NOTHING`);
2. chạy smoke `match-paper-orders` với một phiên hợp lệ khi chưa có lệnh chờ (ghi riêng);
3. đăng ký chủ nhóm và người tham gia, tạo nhóm, người kia tham gia;
4. đặt lệnh mua chờ qua API, ghi ID lệnh **trước** khi khớp và số giao dịch ban đầu;
5. chạy worker lần 1 với `as_of`, ghi ID lệnh **sau** khớp, phiên khớp, giá khớp, giá đóng cửa của phiên khớp trong
   DB và cờ `price_matches_fixture`;
6. ghi số giao dịch sau lần 1;
7. chạy worker lần 2 cùng `as_of`, ghi số giao dịch, cờ `rerun_adds_zero_transactions`;
8. ghi các dòng `job_runs` của `match-paper-orders`.

Kết quả là một JSON (`fx6-stack-result.json` trong thư mục hiện tại). Không có mật khẩu trong kết quả.

## 3. Tiêu chí đạt

- Mọi lệnh `filled` có `price_matches_fixture = true`.
- `rerun_adds_zero_transactions = true`.
- Hai lần chạy đều có `rc = 0`; `job_runs` có một dòng cho mỗi lần chạy.
- Smoke không có lệnh chờ có `pending_seen = 0` trên phiên hợp lệ.

## 4. Giới hạn đã biết

- `GET /assets` không trả `id`, nên script lấy `asset_id` từ DB (khoảng trống hợp đồng đã báo DO).
- Giá khớp đối chiếu với giá đóng cửa đã lưu, không đối chiếu lại với tệp đáp án trên stack.
