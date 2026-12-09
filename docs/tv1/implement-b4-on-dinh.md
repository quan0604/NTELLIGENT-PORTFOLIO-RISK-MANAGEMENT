# IMPLEMENT TV1 · Ổn định hồi quy B4

**Nhánh:** `claude/implement-b4-regression` (chưa push). **Nền:** `main` `eb8b4bda` (có #86).
**Cây đã kiểm:** ứng viên #85 `d87c0a1` (tree `25435cc3`) cho stack chạy; thay đổi ở nhánh này chỉ nằm trong e2e và một file UI.
**Ngoài phạm vi:** không đổi backend, không đổi kiểm tra `in_future`, không đổi kỳ vọng của ca kiểm, không đổi trạng thái #85.

## 1. Thay đổi

| File | Thay đổi | Lý do |
|---|---|---|
| `frontend/src/features/dashboard/dashboard-data.ts` | `AllocationValidationError` giữ thông điệp của máy chủ khi chi tiết là `in_future`; các lỗi 422 khác vẫn hiện "Cách nhóm phân bổ không hợp lệ." | Lỗi ngày bị hiển thị thành lỗi cách nhóm |
| `frontend/src/features/dashboard/dashboard.test.ts` | Thêm ca `in_future` | Khóa hành vi mới |
| `frontend/e2e/v2-b3-fx7.e2e.ts` | `afterAll` xóa hai giá ABC do FX-7 nạp; `test.setTimeout(120_000)` cho ca 1 | Giá phiên VN hôm nay có thể sau ngày New York; ca 1 vượt 45 s |
| `frontend/e2e/v2-b3-fx6.e2e.ts` | `afterAll` xóa giá ABC 20/10–13/11 do FX-6 nạp; `test.setTimeout(120_000)` | Giá FX-6 chặn giá của B1 (`provision-b1` chỉ nạp ngày chưa có giá); ca dài sát 45 s |
| `frontend/e2e/provision-b2.py` | Mốc "hôm nay" theo New York thay vì UTC | Đúng quy tắc backend |

Không có thay đổi ngoài các file trên.

## 2. Điều kiện tái lập (cần ghi vào bàn giao của #85)

- **B4 FX-3** cần `demo-seed.sh`. Không seed thì lỗi 422 `non_trading_session`.
- **v1 T17-13a** cần `demo-seed.sh` **và** `frontend/e2e/provision-portfolio.py` (AAPL giữ 104,00 cho 20–23/10). Thiếu bước thứ hai thì NAV `null`.
- **v2** chạy mỗi file sau khi reset stack và `restart edge` (giới hạn đăng nhập 5/phút). Thứ tự file là `v2-b3-*` trước `v2-da-*`: FX-6 và FX-7 ghi giá ABC, nên phải xóa sau mỗi ca (đã thêm).
- Mốc ngày: lịch và giá fixture theo **New York** (quy tắc `in_future`). `local_today` của worker và `FX-7` dùng ngày sàn XSTC (VN). Hai mốc lệch nhau trong 00:00–05:00 UTC.

## 3. Nguyên nhân đã xác minh

**B2 `in_future` (B1/FX-1..3, T10, giữ T17).**
- Ngày 12/09 (UTC) không phải nguồn. Giá ABC 12/08 và 12/09 do `v2-b3-fx7.e2e.ts` nạp theo ngày sàn VN (`exchangeLocalDate`). Đếm được 25 dòng ABC = 23 dòng FX-6 + 2 dòng FX-7.
- `valuation` không truyền `as_of` lấy phiên có giá mới nhất toàn kho (`resolve_as_of`, không chặn theo New York). UI gửi `valuation.as_of` cho `allocation`, và `validate_as_of` trả 422 `in_future` khi ngày đó sau hôm nay theo New York.
- **Tái hiện (hàm, dữ liệu candidate):** `python -` trong backend, `latest=2026-12-09`:
  - UTC 02:00 (NY 08/12): valuation mặc định `2026-12-09`; allocation `as_of=2026-12-09` → **422 `validation_error` / `in_future`**, thông điệp "Ngày chốt không được sau hôm nay theo giờ New York."
  - UTC 12:00 (NY 09/12): → 200.
  - Cửa sổ lệch hai ngày chỉ mở UTC 00:00–05:00 (VN 07:00–12:00). Không tái hiện qua HTTP ở giờ hiện tại; lần mở kế tiếp là 10/12 UTC 00:00–05:00.
- UI: `AllocationValidationError` ghi đè mọi 422 allocation thành "Cách nhóm phân bổ không hợp lệ." (`dashboard-data.ts:136`). Đã sửa.
- **Biên bản QA** (mục 6.6, 7.3) ghi nguồn là `provision-b2`. Điều này **không đúng**: `provision-b2` chỉ ghi phiên đến 05/11 và 16–17/11. Cần sửa biên bản.

**V1 `T17-13a` (nav null).** Gói demo không có giá AAPL 20–23/10. Bước `provision-portfolio.py` thiếu trong runbook v1, không phải lỗi sản phẩm. Kỳ vọng `nav=1018.00` giữ nguyên.

**FX-6/FX-7 timeout.** Worker không phải nguyên nhân: `workerOnce` gọi `docker compose exec` trực tiếp, mỗi lần đo 3–5 s. FX-7 ca 1 gọi nhiều lần nên vượt 45 s ở bước cuối. Log: `impl-fx67-run.log` (timeout), `impl-fx67b-run.log` (3/3 PASS sau khi tăng timeout). Ghi chú sai trong comment FX-6 ("đã dừng vòng lặp nền") cần sửa: container worker vẫn lặp `sleep 300`.

**B1/FX-1 (chạy đầy đủ, lượt 1).** NAV `93.052.500` thay vì `104.932.500`. ABC 03/11 = 10.100 và 04/11 = 10.200 (của FX-6). `provision-b1.py` bỏ qua ngày đã có giá, nên 25.000/30.000 không được nạp. Đã sửa bằng cleanup FX-6.

## 4. Bảng bàn giao

Cột "main" lấy từ biên bản QA (control `main`, 11:05 và lượt v1). Cột "ứng viên" lấy từ lượt QA trên #85. Cột "sau sửa" là lượt chạy của IMPLEMENT (cùng nhánh này).

| Ca lỗi | Kết quả trên main | Kết quả trên ứng viên | Nguyên nhân đã xác minh | Bản sửa / người xử lý | Kết quả sau sửa |
|---|---|---|---|---|---|
| v1 `T17-13a/d/e` | Đỏ (`nav=null`, `main-v1-run.log`) | Đỏ (cùng dòng) | Thiếu `provision-portfolio.py` trong runbook | Thêm vào runbook v1 (Leader chốt #85) | **PASS** (lượt đầy đủ 14/14) |
| v2 `B1/FX-1` | Đỏ (11:05, mục 7.4) | Đỏ trước 12:00 (`in_future`); lượt đầy đủ của IMPLEMENT đỏ do NAV sai (FX-6) | FX-6 ghi ABC 03–04/11; `provision-b1` không ghi đè | `v2-b3-fx6.e2e.ts` afterAll | **PASS** (4/4) |
| v2 `B1/FX-2`, `B1/FX-3` | Đỏ (11:05); B1/FX-3 đỏ lúc 12:00 | Đỏ trước 12:00 (`in_future`) | `in_future` qua giá FX-7 | `v2-b3-fx7` afterAll; UI | **PASS** (4/4) |
| v2 `FX-6` | Đỏ (11:05) | Timeout 45 s lúc 12:00; PASS khi chạy riêng | Exec 3–5 s/lần cộng UI; giá FX-6 chặn B1 | Timeout 120 s + afterAll | **PASS** (1/1, 25,9 s) |
| v2 `FX-7` | Đỏ (11:05) | Timeout 45 s (ca 1) | Như trên; `evaluate-alerts` gọi qua exec | Timeout 120 s + afterAll (xóa ABC FX-7) | **PASS** (2/2, 48,1 s) |
| v2 `giữ T17`, `T10 Hiệu suất` | Đỏ (`giữ T17` 11:05) | Đỏ trước 12:00 (`in_future`) | `in_future` | Như `B1/FX-1` | Không đỏ trong lượt đầy đủ (11 file PASS) |
| v2 `rui-ro-l5` | Đỏ (11:05) | Không đỏ lúc 12:00 | Thứ tự file và DB | Như trên | **PASS** |
| B4 (8 ca) | Chưa chạy trên main | 8/8 PASS (lượt QA, stack sạch) | — | — | **8/8 PASS** (chạy từ spec candidate, stack sạch, `impl-rerun.log`) |

**Đã chạy sau sửa (nhánh này):**
- Vitest dashboard + portfolio: 57/57 PASS.
- v1 14 ca (stack reset, seed, `provision-portfolio.py`): **14/14 PASS** (`impl-run.log`).
- v2 11 file (reset và restart edge trước mỗi file): **toàn bộ PASS** trừ lượt đầu `v2-da-tien-te-fx` (xem trên), đã xử lý bằng cleanup FX-6.
- Rerun `v2-b3-fx6 → v2-b3-fx7 → v2-da-tien-te-fx` trên stack sạch: **4/4 + 2/2 + 1/1 PASS**; ABC sau chạy chỉ còn 25.000/30.000 của B1 (không còn 10.100/10.200 hay 12/08–12/09).
- B4 8 ca từ spec candidate trên stack sạch: **8/8 PASS**.

**Kiểm `in_future` đã làm (lúc 06:21 UTC 9/12, stack B4 ứng viên):**
- `allocation?as_of=10/12` (sau ngày New York hôm nay) → HTTP 422, `details[0].code = in_future`, thông điệp máy chủ "Ngày chốt không được sau hôm nay theo giờ New York.". Backend giữ nguyên.
- `allocation?as_of=9/12` (ngày New York hôm nay) → HTTP 200.
- Đường lỗi UI (`AllocationValidationError`) được khóa bằng vitest (ca `in_future`), chưa kiểm trên giao diện đã build.

**Chưa kiểm:**
- Ca lệch ngày trong cửa sổ UTC 00:00–05:00 (định giá mặc định là phiên VN chưa tới ngày New York) qua HTTP và trên UI. Đã chạy tái hiện ở mức hàm với mốc UTC 02:00; ca HTTP trong cửa sổ đã được đặt lịch nhưng hủy theo yêu cầu đóng task, chưa có kết quả.
- Thông báo UI mới chưa được build lại trong image frontend; mới được kiểm bằng vitest.
- CI #85 chưa xác minh.

## 5. Đề xuất cho Leader (không làm trong nhánh này)

1. **Quyết định sản phẩm:** `valuation` mặc định chọn phiên có giá mới nhất toàn kho mà không chặn theo New York. Phải chọn: chặn theo New York trong backend, hoặc UI gửi `as_of` đã kẹp. Thay đổi này sửa hành vi sản phẩm, nên không làm ở IMPLEMENT.
2. `deploy/demo-flow-v2.ps1:379` ghi giá ABC theo lịch XSTC `>= hôm nay` (VN). Cùng mẫu lỗi, chưa chạy trong QA nhưng cần sửa cùng đợt.
3. Sửa biên bản `qa-pr85-evidence/BIEN-BAN-QA-PR85.md` mục 6.6, 7.3 và 9 (nguồn `provision-b2` không đúng; FX-6/FX-7 không đợi worker vòng lặp).
4. Thêm `provision-portfolio.py` vào runbook v1 của #85.
5. Sự cố worker chết (biên bản mục 6.5) và dữ liệu test trong DB của `iprm-tv1-b3-v1clean` vẫn chưa xử lý, ngoài phạm vi này.

## 6. Log và bằng chứng (thư mục scratchpad của phiên, không đưa vào repo)

- `impl-run.log`: lượt đầy đủ (B4 spec không tìm thấy trên main worktree, v1 14/14, v2 có một FAIL trước sửa).
- `impl-rerun.log`: rerun FX-6, FX-7, B1 và B4 (8/8) từ spec candidate trên stack sạch.
- `impl-fx67-run.log`, `impl-fx67b-run.log`: timeout trước sửa và PASS sau sửa.
- `fix-t17-run.log`: T17-13a PASS sau `provision-portfolio.py`.
- `repro_b2_window.py`: tái hiện `in_future` theo mốc UTC.
