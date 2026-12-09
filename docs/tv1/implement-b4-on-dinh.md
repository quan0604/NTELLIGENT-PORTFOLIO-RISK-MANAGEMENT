# IMPLEMENT TV1 · Bản sửa hồi quy B4 để QA chạy lại

**Nhánh thay đổi:** `claude/implement-b4-regression` (nền `main` `eb8b4bda`, có #86).
**Ứng viên tích hợp:** `claude/implement-b4-candidate-85` = #85 `d87c0a1` + bản sửa của nhánh này. Mã tested là `5ae60af` (cây `c358b04f`); commit ghi tài liệu nằm ngay trên đó, không đổi mã. SHA và tree cuối cùng ghi ở phần bàn giao trong tin nhắn.
**Ngoài phạm vi:** không đổi backend, không đổi kiểm tra `in_future`, không đổi kỳ vọng của ca kiểm, không đổi trạng thái #85, không merge.

## 1. Thay đổi

| File | Thay đổi | Lý do |
|---|---|---|
| `frontend/src/features/dashboard/dashboard-data.ts` | Thông báo của 422 allocation chọn theo `details[].code`/`field`: `in_future` → "Ngày chốt không được sau hôm nay theo giờ New York."; `as_of` khác → "Ngày chốt không hợp lệ."; còn lại → "Cách nhóm phân bổ không hợp lệ." Không hiển thị câu thô của máy chủ. | Quy ước lỗi UI TV1: chuỗi giao diện theo mã; backend vẫn kiểm ngày |
| `frontend/src/features/dashboard/dashboard.test.ts` | Ba ca `it.each`: `in_future`, `as_of`/`invalid_format`, `dimension`/`invalid_choice`. Máy chủ trả câu khác để chứng minh chuỗi UI lấy theo mã | Khóa từng trường hợp |
| `frontend/e2e/v2-b3-stack.ts` | Thêm `snapshotPrices` (chụp id và giá của mã trong khoảng ngày) và `restorePrices` (xóa dòng do ca tạo, trả giá gốc cho dòng đã có, giữ id) | Dùng chung cho FX-6 và FX-7 |
| `frontend/e2e/v2-b3-fx6.e2e.ts` | Chụp giá ABC 20/10–13/11 trước khi ghi; `afterAll` khôi phục. Thay lệnh `DELETE` cũ (xóa cả dòng của lượt khác) | Chỉ xóa dữ liệu của lượt test; giá ghi đè được trả lại |
| `frontend/e2e/v2-b3-fx7.e2e.ts` | Cùng cơ chế cho hai phiên FX-7; `test.setTimeout(120_000)` cho ca 1 | Như trên; ca 1 vượt 45 s |
| `frontend/e2e/provision-b2.py` | Mốc "hôm nay" theo New York thay vì UTC | Đúng quy tắc backend |

Không có thay đổi backend, không đổi kỳ vọng của ca nào.

## 2. Điều kiện tái lập (runbook)

Chạy trên stack HTTPS riêng, `VITE_UI_V2=true` cho v2 và B4, `VITE_UI_V2=false` cho v1. Port và subnet lấy từ `deploy/.env` của stack: B4 `28843` / `10.120.0.0/24` (project `iprm-qa85-b4`); v1 `31843` / `10.121.0.0/24` (project `iprm-qa85-v1`). Biến admin đọc từ tệp env của QA, không ghi vào tài liệu.

**Chuẩn bị chung (mỗi stack):**
```sh
docker compose -p <project> -f deploy/compose.yaml down -v
docker compose -p <project> -f deploy/compose.yaml up -d --build --wait
sh deploy/demo-seed.sh -p <project> "$ADMIN_EMAIL"
```

**B4 (8 ca) · FX-3 cần `demo-seed.sh`.** Không seed thì FX-3 nhận 422 `non_trading_session`.
```sh
IPRM_E2E_BASE_URL=https://localhost:28843 IPRM_E2E_V2=on IPRM_E2E_PROVISION_VIA=host \
IPRM_E2E_COMPOSE_PROJECT=iprm-qa85-b4 IPRM_E2E_COMPOSE_FILE=deploy/compose.yaml IPRM_AI_PROVIDER=stub \
node node_modules/@playwright/test/cli.js test e2e/v2-b4.e2e.ts --workers=1
```

**v1 (14 ca) · cần `demo-seed.sh` và `provision-portfolio.py`.** Thiếu bước thứ hai thì `T17-13a` có `nav=null` (AAPL không có giá 20–23/10).
```sh
docker compose -p iprm-qa85-v1 -f deploy/compose.yaml exec -T backend python - < frontend/e2e/provision-portfolio.py
IPRM_E2E_BASE_URL=https://localhost:31843 IPRM_E2E_PROVISION_VIA=host IPRM_E2E_COMPOSE_PROJECT=iprm-qa85-v1 \
IPRM_E2E_COMPOSE_FILE=deploy/compose.yaml IPRM_AI_PROVIDER=stub \
node node_modules/@playwright/test/cli.js test --workers=1
```

**Chuỗi v2 · FX-6 → FX-7 → B1.** Chạy đúng thứ tự, `restart edge` trước mỗi tệp (giới hạn đăng nhập 5/phút):
`v2-b3-fx6` → `v2-b3-fx7` → `v2-da-tien-te-fx` (B1/FX-1..3) → `v2-da-tien-te` (B1). Sau mỗi tệp, giá ABC 20/10–13/11 phải khớp trạng thái trước tệp (xem mục 5).

## 3. Nguyên nhân đã xác minh

**B2 `in_future` (B1/FX-1..3, T10, giữ T17).**
- Giá ABC 12/08 và 12/09 do `v2-b3-fx7` nạp theo ngày sàn VN (`exchangeLocalDate`), không phải ngày UTC. Lượt chạy cũ đếm 25 dòng ABC = 23 dòng FX-6 + 2 dòng FX-7.
- `valuation` không truyền `as_of` lấy phiên có giá mới nhất toàn kho (`resolve_as_of`, không chặn theo New York). UI gửi `valuation.as_of` cho `allocation`; `validate_as_of` trả 422 `in_future` khi ngày đó sau hôm nay theo New York.
- Tái hiện ở mức hàm, UTC 02:00 (NY 08/12), `latest=2026-12-09`: allocation `as_of=2026-12-09` → 422 `in_future`. UTC 12:00 (NY 09/12) → 200.
- UI ghi đè mọi 422 allocation thành "Cách nhóm phân bổ không hợp lệ." (`dashboard-data.ts`). Đã sửa (mục 1).
- **Biên bản QA mục 6.6 và 7.3 ghi nguồn là `provision-b2`. Không đúng**: nguồn là `v2-b3-fx7` (xem mục 6).

**V1 `T17-13a` (`nav=null`).** Gói demo không có giá AAPL 20–23/10. Bước `provision-portfolio.py` thiếu trong runbook v1. Kỳ vọng `nav=1018.00` không đổi.

**FX-6/FX-7 timeout.** Worker không phải nguyên nhân: `workerOnce` gọi `docker compose exec` trực tiếp, mỗi lần 3–5 s. FX-7 ca 1 gọi nhiều lần nên vượt 45 s. Timeout 120 s; ca vẫn chạy được thật, không bỏ qua. Lượt này FX-6 27,3 s, FX-7 48,8 s (hai ca).

**B1/FX-1 NAV sai.** FX-6 ghi ABC 03/11 = 10.100 và 04/11 = 10.200 bằng `ON CONFLICT DO UPDATE`, ghi đè đúng dòng `provision-b1` cần (25.000/30.000); `provision-b1` bỏ qua ngày đã có giá. Cleanup cũ xóa toàn bộ dòng fixture trong khoảng, kể cả dòng của lượt khác; cleanup mới khôi phục (mục 1).

## 4. Bảng bàn giao

Cột "main" lấy từ biên bản QA (control `main`). Cột "ứng viên" lấy từ lượt QA trên #85 `d87c0a1`. Cột "sau sửa" là lượt chạy của nhánh này trên ứng viên tích hợp `5ae60af`.

| Ca lỗi | Kết quả trên main | Kết quả trên ứng viên | Nguyên nhân đã xác minh | Bản sửa / người xử lý | Kết quả sau sửa |
|---|---|---|---|---|---|
| v1 `T17-13a/d/e` | Đỏ (`nav=null`) | Đỏ (cùng dòng) | Thiếu `provision-portfolio.py` trong runbook | Runbook (mục 2); Leader chốt trong #85 | PASS 14/14 (lượt trước bản này; xem mục 7) |
| v2 `B1/FX-1..3`, `B1` | Đỏ (11:05) | Đỏ (`in_future` và NAV sai do FX-6) | FX-6 ghi ABC 03–04/11; FX-7 ghi giá theo ngày VN | Cleanup FX-6/FX-7 khôi phục giá; UI theo mã | **PASS** 7/7 |
| v2 `FX-6` | Đỏ (11:05) | Timeout 45 s | Exec 3–5 s mỗi lần cộng UI; ghi đè giá | Timeout 120 s + khôi phục giá | **PASS** 1/1 (27,3 s) |
| v2 `FX-7` | Đỏ (11:05) | Timeout 45 s (ca 1) | Như trên | Timeout 120 s + khôi phục giá | **PASS** 2/2 (48,8 s) |
| v2 `giữ T17`, `T10 Hiệu suất` | Đỏ | Đỏ trước sửa (`in_future`) | `in_future` qua giá FX-7 | Như trên | Không đỏ trong lượt đầy đủ trước đó; chưa chạy lại trên bản này |
| B4 (8 ca) | Chưa chạy trên main | — | — | — | **8/8 PASS** (06:30 UTC) |
| UI · lỗi ngày | Hiện "Cách nhóm…" | — | UI ghi đè mã lỗi | `dashboard-data.ts` | **PASS** (xem mục 5) |
| UI · lỗi dimension | Hiện "Cách nhóm…" | — | — | `dashboard-data.ts` | **PASS** (xem mục 5) |

## 5. Kết quả trên ứng viên tích hợp `5ae60af`

**Build và stack.** Stack B4 (`iprm-qa85-b4`, 28843) dựng lại từ cây ứng viên bằng `down -v`, `up -d --build --wait` và `demo-seed.sh`. Các lệnh đều exit 0. Trước đó stack chạy từ `C:\iprm-qa85` (d87c0a1, không có bản sửa UI).

**Chuỗi FX-6 → FX-7 → B1** (cùng một stack, sau B4 8/8; `restart edge` trước mỗi tệp):

| Tệp | Kết quả | Thời điểm (UTC) |
|---|---|---|
| `v2-b4` | 8/8 PASS (2,0 phút) | 06:30 |
| `v2-b3-fx6` | 1/1 PASS (27,3 s) | 06:32 |
| `v2-b3-fx7` | 2/2 PASS (48,8 s) | 06:33 |
| `v2-da-tien-te-fx` | 4/4 PASS (B1/FX-1..3 và cùng symbol hai sàn) | 06:34 |
| `v2-da-tien-te` | 3/3 PASS | 06:34 |

**Bằng chứng giá ABC (XSTC, 20/10–13/11), chụp sau mỗi tệp:**

| Mốc | Dòng ABC trong khoảng |
|---|---|
| Trước FX-6 (stack vừa seed) | không có |
| Sau B4 | không có |
| Sau FX-6 (đã khôi phục) | không có |
| Sau FX-7 (đã khôi phục) | không có |
| Sau B1/FX (B1 nạp) | 03/11 = 25.000,00 `fixture`; 04/11 = 30.000,00 `fixture` |
| Sau B1 | 03/11 = 25.000,00 `fixture`; 04/11 = 30.000,00 `fixture` |

Không còn 10.100/10.200 của FX-6 hay giá FX-7 sau khi chạy. B1 dùng đúng giá fixture.

**UI trên bundle đã dựng lại** (Playwright, trình duyệt thật, `IPRM_E2E_BASE_URL=https://localhost:28843`, admin, danh mục demo):
- Lỗi ngày: 422 `in_future` với câu thô của máy chủ khác → hiện "Ngày chốt không được sau hôm nay theo giờ New York.", không hiện "Cách nhóm…". PASS.
- Lỗi dimension: 422 `invalid_choice` → hiện "Cách nhóm phân bổ không hợp lệ.". PASS.
- Lượt thường: bảng phân bổ hiện, không có thông báo lỗi. PASS.
- Ảnh chụp: `ui-date-in-future.png`, `ui-dimension-invalid.png`, `ui-allocation-ok.png` (thư mục scratchpad của phiên, không đưa vào repo).
- Lỗi UI được **giả lập** qua chặn yêu cầu `allocation` (không có ngày `in_future` thật trên stack ở giờ này). Lượt thường dùng dữ liệu thật.

**Chưa kiểm:**
- `in_future` thật qua HTTP và UI trong cửa sổ UTC 00:00–05:00 (VN 07:00–12:00). Giờ kiểm là 06:30 UTC, ngoài cửa sổ. Lần mở kế tiếp là 10/12 UTC 00:00–05:00.
- v1 14 ca và `giữ T17`, `T10 Hiệu suất` chưa chạy lại trên bản này; kết quả v1 ở trên là lượt trước khi sửa UI và cleanup.
- CI của #85 và của nhánh chưa theo dõi.

## 6. Đính chính biên bản QA (gửi Leader để sửa `qa-pr85-evidence/BIEN-BAN-QA-PR85.md`)

1. **Mục 6.6 và 7.3, nguồn `in_future`:** ghi `provision-b2` là sai. Nguồn là giá ABC do `v2-b3-fx7` nạp theo ngày VN; FX-6 cũng góp dòng ABC. `provision-b2` chỉ ghi phiên đến 05/11 và 16–17/11.
2. **Mục 9, FX-6/FX-7:** không đợi worker vòng lặp. `workerOnce` gọi `docker compose exec`. Timeout 120 s có lý do đo đạc (mục 3).
3. **Mục 6.5:** sự cố worker chết một lần chưa điều tra; ngoài phạm vi.

## 7. Đề xuất cho Leader (không làm trong nhánh này)

1. **Quyết định sản phẩm:** `valuation` mặc định chọn phiên có giá mới nhất toàn kho mà không chặn theo New York. Phải chọn: chặn trong backend, hoặc UI gửi `as_of` đã kẹp. Không làm ở IMPLEMENT vì đổi hành vi sản phẩm.
2. `deploy/demo-flow-v2.ps1:379` ghi giá ABC theo lịch XSTC `>= hôm nay` (VN). Cùng mẫu lỗi; cần sửa cùng đợt.
3. Thêm `provision-portfolio.py` vào runbook v1 của #85 (mục 2 đã có lệnh).
4. Dữ liệu test còn trong `iprm-tv1-b3-v1clean` và bốn container `Created` của `iprm-gui5-b4`: chủ stack quyết định dọn.
5. QA chạy lại v1 14/14 và hai ca `T10`/`giữ T17` trên `5ae60af` trước khi merge; ca `in_future` thật cần chạy trong cửa sổ UTC 00:00–05:00.

## 8. Log và bằng chứng (thư mục scratchpad của phiên, không đưa vào repo)

- `integ-run.log`: B4 8/8 và chuỗi FX-6 → FX-7 → B1 trên ứng viên `5ae60af`.
- `integ-price-*.txt`: chụp giá ABC sau mỗi tệp (bảng mục 5).
- `integ-b4-up.log`, `integ-b4-reset.log`, `integ-b4-seed.log`: dựng lại stack từ cây ứng viên.
- `ui-out/`: ảnh chụp UI sau sửa.
- `impl-run.log`, `impl-rerun.log`, `impl-fx67b-run.log`, `fix-t17-run.log`: lượt trước khi dựng lại (tham chiếu).
