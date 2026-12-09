# T37 · Che bí mật trong trace Playwright (sanitize-traces.ps1)

Tệp: `frontend/e2e/sanitize-traces.ps1`, test: `frontend/e2e/sanitize-traces.test.ps1`.
Môi trường chạy: **Windows PowerShell 5.1** (máy không có `pwsh`); CI có job Windows PowerShell nên đây là môi trường cần đạt.

## 1. Lỗ hổng đã đóng

| Dạng dữ liệu | Trước T37 | Sau T37 |
|---|---|---|
| `{"cookies":["theme=...; lang=vi"]}` (mảng chuỗi) | Sót toàn bộ giá trị | Che mọi chuỗi trong mảng |
| `{"cookies":[{"value":"...","name":"ipr_session"}]}` (value đứng trước name) | Sót (mẫu cũ đòi `name` đứng trước) | Che `value` của cookie nhạy cảm bất kể thứ tự khóa |
| Cookie đối chứng `{"name":"display","value":"visible"}` | Giữ | Giữ (không che quá mức) |
| Giá trị khóa API tiền tố `sk-ant-...` ở JSON/header/URL | Sót | Che mọi vị trí |
| Mảng cookies khi giá trị đã là `[REDACTED]` | Mẫu dừng ở `]` của `[REDACTED]` nên cắt giữa mảng | Mẫu chỉ dừng ở `]` **ngoài chuỗi**, xử lý đủ mảng |

Giữ nguyên các kiểu đã che trước đây: trường JSON `cookie/set-cookie/authorization/x-csrf-token/idempotency-key`, `csrf_token/password/...`, mảng header `{"name":...,"value":...}`, dòng header, `ipr_session=...`, mật khẩu `Aa7!...`, biến môi trường `IPRM_E2E_ADMIN_PASSWORD/SECRET_KEY`.

## 2. Lệnh đã chạy

```powershell
# 1) Hồi quy thường (bản sửa)
powershell -NoProfile -ExecutionPolicy Bypass -File "frontend\e2e\sanitize-traces.test.ps1"

# 2) Chứng minh bản cũ còn sót: trích script tại nền eb8b4bd rồi truyền vào
git show eb8b4bd:frontend/e2e/sanitize-traces.ps1 > "$env:TEMP\iprm-t37-legacy-sanitize-traces.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -File "frontend\e2e\sanitize-traces.test.ps1" `
  -LegacySanitizer "$env:TEMP\iprm-t37-legacy-sanitize-traces.ps1"
```

## 3. Kết quả (bí mật giả, không có dữ liệu thật)

- `KẾT LUẬN: PASS` · **147 PASS / 0 FAIL** (gồm 2 tổ hợp LF/CRLF × log rời/ZIP × 2 lần chạy + khối legacy).
- Bản cũ **sót** đúng 4 giá trị giả:
  - `SECRET-ARR-0011` (mảng cookies dạng chuỗi)
  - `SECRET-ORDER-0012` (`value` trước `name`)
  - `SECRET-0013` (`sk-ant-...` trong JSON)
  - `SECRET-0014` (`sk-ant-...` trong dòng `X-Api-Key:`)
- Bản sửa **loại** cả 4 giá trị trên, đồng thời:
  - `.network` sau xử lý parse được và `cookies=[{ipr_session=[REDACTED]}, {x-csrf-token=[REDACTED] (value trước name)}, {display=visible}]`.
  - Giữ bước chẩn đoán `Frame.goto` (before/after) và tên header `X-Api-Key:` (giá trị đã che).
  - ZIP giữ nguyên danh sách mục, CRC đọc lại hợp lệ.
  - Chạy lần hai không đổi nội dung (idempotent), giữ kiểu xuống dòng LF/CRLF.

## 4. Quy tắc lưu/upload

- Chỉ lưu hoặc upload trace/báo cáo **sau** khi chạy `sanitize-traces.ps1` trên thư mục kết quả.
- Bước rà lại: mở ZIP sau xử lý và tìm các chuỗi phiên/khóa; nếu bước che thất bại (`exit 1` do lỗi ZIP) thì giữ artifact ngoài hồ sơ bàn giao và ghi lỗi.
- Bằng chứng trong hồ sơ này chỉ dùng bí mật giả; không chứa cookie/CSRF/mật khẩu hay PII của tài khoản thật.

## 5. Tái kiểm sau đồng bộ #85/#89/#90 · 2026-12-09

- Chạy bằng `powershell.exe` (Windows PowerShell 5.1): `sanitize-traces.test.ps1` với script hiện tại và legacy sanitizer lấy từ `eb8b4bd`.
- Kết quả cuối: **147 PASS / 0 FAIL / 0 SKIP**, gồm cookie mảng JSON dạng chuỗi, cookie có `value` trước `name`, các khóa `sk-ant-...` trong JSON/header, giữ cookie thường và chạy idempotent.
- Ở lần kiểm ngay sau khi dừng stack B4, RAM là 1.743 MB, dưới ngưỡng 3.072 MB. Sau đó có lần đọc 3.198 MB, nhưng preflight ngay trước khi định dựng R1 lại chỉ còn 864 MB. Vì vậy không có trace hay `error-context.md` mới từ lượt C1; rà thư mục frontend/e2e và các thư mục test-results/playwright-report không tìm thấy artifact trace hoặc error-context nào.

## 6. Preflight live cuối · 2026-12-09

- Đo RAM khả dụng: 864 MB ngay trước R1, sau đó 886 MB và 1.792 MB; tất cả dưới 3.072 MB. Docker không có container đang chạy. `vmmemWSL` dùng khoảng 1.921 MB.
- Không gọi `docker compose` và không khởi chạy Playwright. Không dừng WSL/Docker Desktop dùng chung để giải phóng RAM.
- Vì không phát sinh trace hoặc `error-context.md`, không có live artifact nào cần sanitizer; trạng thái các ca ghi `CHƯA CHẠY` trong `live-run-results-2026-12-09.md`.
