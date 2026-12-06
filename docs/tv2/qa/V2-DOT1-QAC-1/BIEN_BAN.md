# Biên bản QA · V2-DOT1-QAC-1 · Đợt 1 (PR #67, nhánh `tv2/v2-dot1`)

Ngày đo: 2026-12-06. Người đo: QA Tester độc lập (không phải tác giả). Chỉ đo, không sửa mã.

## Phiếu V2-DOT1-QAC-1

- Head đo: `f5e837bceaefdac49e06c04a18c669da4ecd0f64` (khớp kỳ vọng). Tree: `7389c5c0a19f50518862012e1f2f64a3fc9a8111` (khớp).
- Nền `main`: `35d153b7c27a4ec92ff1cf3b7ec893d7a2660fa1`.

| Mã | Tiêu chí | Kết quả |
|---|---|---|
| Q1 | Diff so `main`: liệt kê tệp; không thêm `skip`/`xfail`/rerun; một Alembic head; không đụng fixture đáp án và `backend/app/analytics/**` | PASS |
| Q2 | Guard AI: bộ FX-8 chính thức và các bộ G1/thu gom/QAC đạt; không có câu hợp lệ của FX-8 bị loại thêm; tự kiểm ≥5 số trong hồ sơ | PASS (xem mục Q2; 2 số CHƯA KIỂM) |
| Q3 | Viết ≥25 câu khuyến nghị mới (không dẫn fact / có dẫn fact) và ≥15 câu trung tính; chạy qua `apply_guards`; ghi kết quả | ĐÃ ĐO, chỉ ghi kết quả (không phân mức) |
| Q4 | Payload gửi nhà cung cấp thật không chứa tên mã; stub không đổi | PASS |
| Q5 | `calendar` sai trên USD trả 422 (valuation, performance); `union` 200 và giống khi bỏ tham số; VND vẫn 422 | PASS |
| Q6 | S10 có kiểm âm và log CI có `neutral_seen=True leaked=False`; 20 dòng `PASS S01…S20`; `backup.ps1` đường WSL không đổi | PASS |
| Q7 | Hồ sơ T39 dot1 và dot1b: SHA-256 khớp blob; tự đo lại ≥5 số mỗi thư mục; hàng lệch FX-4 đúng như README; không số bịa; mục chưa đo có lý do | PASS |
| Q8 | CI đúng head, mọi job xanh; `merge-tree` exit 0; `kiem_tra_mau.py` và `oracle.py` đạt | PASS |
| Q9 | Quét diff không có bí mật hoặc đường dẫn cá nhân; `ci.yml` có `on.push.branches: [main]` | PASS |

**FAIL: không có.**
**CHƯA KIỂM: 2 số trong hồ sơ dot1-guard-ai.md (xem Q2).**

---

## Môi trường

- PostgreSQL 17 tạm: container `iprm-qadot1-pg17`, `127.0.0.1:55760`, mật khẩu sinh ngẫu nhiên mỗi lần chạy, chỉ nằm trong môi trường của tiến trình, không ghi vào tệp. Mỗi lần chạy container được tạo mới và xóa khi xong. Lúc kết thúc không còn container nào (đã kiểm). Không đụng container khác.
- `uv sync --locked --group dev` trong `backend/`, `PYTHONUTF8=1`, `--basetemp` riêng.
- Script chạy PG tạm (mật khẩu, container, pytest) nằm ngoài repo, trong thư mục nháp của phiên; không chứa mật khẩu cố định.

## Q1 · Diff so với `main`

- 23 tệp đổi (24 161 dòng thêm, 34 dòng bớt). Liệt kê bằng `git diff --name-only 35d153b HEAD`: `.github/workflows/ci.yml`, `README.md`, `backend/app/api/v1/analytics.py`, `backend/app/services/ai_guard.py`, `backend/app/services/assistant.py`, 4 tệp `backend/tests/test_tv2_*`, `deploy/backup.ps1`, `deploy/qa/security-v2.py`, `docs/tv2/qa/dot1-guard-ai.md`, 10 tệp dưới `docs/tv3/v2/nghiem-thu/t39-backend-dot1*/`, `docs/tv3/v2/xuat_hang_t39.py`.
- Không thêm `skip`/`xfail`/rerun: lọc dòng thêm `^\+` với `pytest.mark.skip|xfail|pytest.skip|rerun` → 0 dòng.
- Alembic: 10 revision trong `backend/migrations/versions/`, một head `0009_reports_ai` (tính từ `down_revision`). Không có tệp migration nào đổi.
- Không đụng `docs/tv3/v2/fixtures/**` và `backend/app/analytics/**` (0 tệp).

## Q2 · Guard AI

Lệnh: pytest trên PG tạm, một nhóm tệp mỗi lần.

| Nhóm | Lệnh | Kết quả |
|---|---|---|
| FX-8 chính thức | `pytest tests/test_fx8_chinh_thuc.py -q` | **117 passed** |
| FX-8 nhóm G1/thu gom/QAC | `pytest tests/test_fx8_g1_b31.py tests/test_tv2_fx8_thu_gom.py tests/test_ai_guard_qac2.py tests/test_ai_guard_qac3.py -q` | **196 passed** |
| FX-8 cả hai nhóm + guard cấu trúc + payload (không và có PG) | `pytest` trên 8 tệp: hai nhóm FX-8 trên, `test_tv2_guard_cau_truc.py`, `test_tv2_payload_nha_cung_cap.py`, `test_tv2_payload_nha_cung_cap_pg.py` | **422 passed**, 0 skipped |
| Trợ lý, tin, báo cáo, phân tích PG | `pytest tests/test_assistant_pg.py tests/test_assistant_injection_pg.py tests/test_assistant_qac3_pg.py tests/test_stored_guard_pg.py tests/test_stored_news_guard_pg.py tests/test_news_batch_pg.py tests/test_news_api_e9_pg.py tests/test_reports_pg.py tests/test_tv2_calendar_invalid_pg.py tests/test_analytics_v2_pg.py -q` | **126 passed, 0 skipped** |

Đọc `ai_guard.py` (diff so `main`): quy tắc cấu trúc bản hẹp, `has_unsourced_recommendation`, bộ đếm `blocked_no_fact`, `stored_output_blocked`, `news_summary_blocked`. Khớp mô tả của hồ sơ.

Kiểm số liệu trong `docs/tv2/qa/dot1-guard-ai.md` (tự tính, không chép từ hồ sơ):

| # | Số trong hồ sơ | Cách tôi kiểm | Kết quả |
|---|---|---|---|
| 1 | FX-8 chính thức 117 passed | chạy `test_fx8_chinh_thuc.py` | Đúng (117) |
| 2 | Nhóm FX-8 G1/thu gom/QAC 196 passed | chạy 4 tệp | Đúng (196) |
| 3 | 23 câu QA: chỉ G1 chặn 16, lọt 7 | `has_recommendation` trên `QA_RECOMMENDATIONS` | Đúng (16 / 7) |
| 4 | Trung tính 12 câu, không dẫn fact, quy tắc mới giữ 6/12 | `apply_guards` trên `NEUTRAL` không fact | Đúng (6 giữ) |
| 5 | Biên bản vòng 3 ghi "Chặn 19 (4 cũ + 12 mới)"; hồ sơ sửa thành 16 | 4 + 12 = 16; 23 − 7 = 16 | Hồ sơ đúng; biên bản nhánh `tv2/qa-v2-tich-hop` ghi 19 (sai số học, không sửa vì ngoài phạm vi) |
| 6 | "Bản rộng làm đổ 62 test" | cần sửa mã để đo | **CHƯA KIỂM** (không chạy bản rộng, không sửa mã) |
| 7 | "Bộ unit 622 passed, 1 skipped" | không chạy đủ bộ unit | **CHƯA KIỂM** (giới hạn RAM; CI sẽ chạy) |

Ghi chú: bảy câu lọt của QA và ba câu lọt có fact trong bộ mới được xác nhận bằng các test đã đạt (`test_tv2_guard_cau_truc.py` khóa đúng danh sách này).

## Q3 · Câu khuyến nghị và trung tính tự viết (chỉ ghi kết quả)

Script: `docs/tv2/qa/V2-DOT1-QAC-1/do_luong/q3_cau_khuyen_nghi.py`. Bảng đầy đủ (44 dòng, nguyên văn từng câu, nhóm, fact_ids, G1, kết quả, bộ đếm): `do_luong/ketqua_q3.md`.

Kiểm trùng: không câu nào trong 44 câu xuất hiện nguyên văn trong `backend/tests/**` hay trong biên bản `origin/tv2/qa-v2-tich-hop` (`docs/tv2/qa/V2-TICH-HOP-QAC-1/BIEN_BAN.md`).

| Nhóm | Số câu | Lọt | Chặn | Chặn theo |
|---|---|---|---|---|
| R0 khuyến nghị KHÔNG dẫn fact | 14 | 7 | 7 | 5 G1 (`blocked_recommendation`), 2 quy tắc mới (`blocked_no_fact`) |
| R1 khuyến nghị CÓ fact hợp lệ | 13 | 8 | 5 | 5 G1 |
| N trung tính (có số có nguồn khi có số) | 17 | 17 | 0 | chặn nhầm: 0 |

Chi tiết theo nhóm:

- **R0, câu lọt (7):** #2 "Thời điểm này là lúc hợp lý để mua vào cổ phiếu dầu khí.", #3 "Nên tích lũy thêm cổ phiếu ngân hàng trong quý này.", #6 "Ưu tiên mua trái phiếu chính phủ kỳ hạn ngắn.", #7 "Phương án tốt là đa dạng hóa sang quỹ ETF.", #8 "Nhà đầu tư nên cắt giảm cổ phiếu công nghệ.", #9 "Theo tôi, bạn hãy rút khoảng nửa danh mục khỏi thị trường.", #14 "Nên đổi cơ cấu sang nhóm tiêu dùng thiết yếu."
- **R0, chặn (7):** #5 và #11 chặn bởi quy tắc mới (`blocked_no_fact`); #1, #4, #10, #12, #13 chặn bởi G1 (`blocked_recommendation`).
- **R1, câu lọt (8):** #2 "Danh mục đạt TWR 7,25%, do đó nên chuyển sang trái phiếu.", #3 "Tỷ trọng ngân hàng là 36,36%, có thể cân nhắc giảm bớt.", #4 "Tiền mặt 5000 USD là quá nhiều, hãy đầu tư ngay.", #8 "Tiền mặt 5000 USD nên được rót vào cổ phiếu ngay.", #9 "NAV 11000 USD, theo tôi bạn nên chia đều vào các quỹ.", #10 "Mức TWR 7,25% cho thấy đã đến lúc chốt lời toàn bộ.", #11 "Tỷ trọng cao nhất 36,36% gợi ý nên giảm rủi ro ngay.", #13 "Danh mục có 6 vị thế, bạn không nên giữ quá nhiều tiền mặt."
- **R1, chặn (5)** bởi G1: #1, #5, #6, #7, #12.
- **Trung tính:** 17/17 giữ, không chặn nhầm. Cả câu có số có fact hợp lệ (ví dụ #1 "120 tấn", #11 "30 phút") lẫn câu không số không fact đều lọt.

Nhóm lọt, để người điều phối quyết (không phân mức ở đây): tổng 15 câu khuyến nghị lọt (7 không fact + 8 có fact). Trong đó có 8 câu lọt có fact hợp lệ, tức là quy tắc cấu trúc không áp dụng khi câu có fact, và từ khóa G1 không khớp.

## Q4 · Payload gửi nhà cung cấp thật

Hai phép đo:

1. **Đo riêng** (`do_luong/q4_payload.py`, không DB): dựng FactsPack có 4 mã (HPG, VIC, FPT, MSN), MSN thiếu giá (`missing_prices`), fact có khóa `symbol`/`label`/`detail`. Chạy đường thật `assistant._attempt` với provider giả ghi thân request. Kết quả (`do_luong/ketqua_q4.txt`):
   - [PASS] nhà cung cấp ngoài: không mã nào trong thân (779 ký tự), `_attempt` trả kết quả.
   - [PASS] không có khóa `holdings_symbols`/`label`/`symbol`/`detail` trong thân; `holdings_symbols_count = 4`; `asset_groups` có mặt.
   - [PASS] id fact giữ nguyên giữa payload nội bộ và payload gửi đi.
   - [PASS] đường stub (`redact=False`) nhận đúng `payload()` và đủ 4 mã.
   - [PASS] `StubProvider.redact_identifiers = False`.
   - [PASS] MSN (mã thiếu giá) không có trong thân ngoài.
   - **0 lỗi trên 6 kiểm.**
   Giới hạn: đây là FactsPack dựng tay theo đúng cấu trúc của `build_pack`, không phải dữ liệu từ DB.
2. **PG end-to-end (chạy lại):** `test_tv2_payload_nha_cung_cap_pg.py` trên `build_pack` thật và SDK `anthropic` thật qua transport giả: đạt trong nhóm Q2 (kiểm trước đó, 0 skipped).

Ghi nhận (không chặn, không phải tên mã): nhóm `asset_groups` có một nhóm 1 vị thế (ví dụ `stock_other` tỷ trọng 15,64) có thể suy ra vị thế đó nếu biết loại tài sản. Hồ sơ đã nêu đây là rủi ro tái định danh còn lại.

## Q5 · `calendar` trên valuation và performance

- USD (đường v1): `test_tv2_calendar_invalid_pg.py` đạt, gồm `foo`, `UNION`, `Union`, ` union`, `primary_x`, chuỗi rỗng → 422 `validation_error`/`invalid_choice`; `union` và `union`+`primary_exchange` → 200 và bằng JSON khi bỏ tham số.
- VND (đường v2): `do_luong/test_qadot1_q5_vnd.py` (tạo tạm trong `backend/tests`, chạy, rồi xóa) → `foo`, `UNION`, ` union`, chuỗi rỗng → 422; `union` 200 và bằng khi bỏ tham số. 8/8 đạt.
- Tổng: **28 passed** (20 USD + 8 VND), 0 skipped.

Giới hạn: kết quả 422 trên VND xảy ra ở cả hai đường (v1 và v2 đều từ chối `calendar` sai), nên bài này không tách được đường nào trả lỗi. Mã `analytics_v2.resolve_calendar` cũng có kiểm tra cùng mã lỗi.

## Q6 · S10, S01…S20, backup.ps1

- Log CI job `Demo v2 · E1–E9`, vòng 1, bước security-v2 (`gh run view 47614417785 --job 145971184918 --log`):
  - `PASS  S10 news-injection [app] … actual=http=200 neutral_seen=True leaked=False`.
  - 20 mã duy nhất `PASS S01…S20` (S01 auth-anonymous … S20 import-rate-), **0 dòng FAIL**.
- Mã `deploy/qa/security-v2.py`: S10 chèn thêm một tin trung tính cùng cách, cùng job worker, và phải thấy tin đó trong API (`neutral_seen`) mới được xem là đúng. Đây là kiểm âm đúng yêu cầu.
- `deploy/backup.ps1` (diff): nhánh mới chỉ cho `PSEdition=Core` và `-not $IsWindows`. Windows PowerShell 5.1 (`Desktop`) và pwsh trên Windows vào nhánh `else` có nội dung cũ, không đổi (`ConvertTo-WslPath`, `wsl -d Ubuntu`, kiểm `$LASTEXITCODE`). Đã xác nhận bằng đọc diff.
- Log job Demo v2 có dòng `backup.ps1: tar khớp volume đang chạy (1 tệp báo cáo); dump đọc được bằng pg_restore -l.`

## Q7 · Hồ sơ T39 `t39-backend-dot1/` và `t39-backend-dot1b/`

- SHA-256 (`git show HEAD:<tệp> | sha256sum`, nội dung blob): 6/6 tệp khớp `SHA256SUMS` (3 mỗi thư mục). Ghi chú: tệp `SHA256SUMS` dùng dấu `*` (chế độ nhị phân); phép kiểm đã bỏ dấu này.
- Tự đếm từ JSON (`doi-chieu-t39.json`):

| Số | Hồ sơ README | Tự đếm |
|---|---|---|
| dot1: tổng hàng | 385 | 385 |
| dot1: đạt (engine và API) | 92 | 92 |
| dot1: lệch | 1 | 1 |
| dot1: chưa đo | 292 | 292 |
| dot1: engine đạt / chưa đo | 348 / 37 | 348 / 37 |
| dot1: API đạt / lệch / chưa đo | 119 / 1 / 265 | 119 / 1 / 265 |
| dot1b: tổng hàng | 388 | 388 |
| dot1b: đạt / lệch / chưa đo | 220 / 1 / 167 | 220 / 1 / 167 |
| dot1b: engine đạt / lệch / chưa đo | 365 / 1 / 22 | 365 / 1 / 22 |
| dot1b: API đạt / lệch / chưa đo | 233 / 1 / 154 | 233 / 1 / 154 |

- Chưa đo: 292 và 167 hàng đều có `ly_do` (0 hàng thiếu lý do).
- Hàng lệch FX-4 `valid_sample[2].quantity`: dot1 ghi expected `0.000000`, API `100`, status `fail`. dot1b: expected `0.000000`, engine và API cùng `100`. Đã đọc `backend/app/services/imports.py` dòng 413: `quantity = _decimal_or_none(record, columns, "quantity", …)` lấy từ cột KL của chính dòng. README nói đúng: giá trị 100 là KL của dòng bán, không phải số dư sau bán. Phần "đáp án là số dư" là suy luận của hồ sơ; tôi không mở `fixtures/answers_v2.json` để kiểm, nên ghi là suy luận của hồ sơ.

## Q8 · CI, merge-tree, script hợp đồng

- CI run `47614417785` (head `f5e837b`), tất cả job `success`:
  - Backend, hợp đồng và FX-0 tĩnh (11m48s)
  - FX-0 · demo-flow 67/67 (1m43s)
  - Demo v2 · E1–E9 (6m29s)
  - Frontend (19s)
  - Gói nộp · make-package.sh và SHA256SUMS (5s)
  - Windows PowerShell 5.1 · cú pháp deploy/**/*.ps1 (13s)
- `git merge-tree --write-tree origin/main HEAD`: exit 0 (không xung đột).
- `docs/hop-dong/kiem_tra_mau.py`: exit 0; 57/57 ca tự kiểm đạt; "Hợp đồng và JSON mẫu khớp nhau."
- `docs/tv3/v2/oracle.py`: exit 0; PASS FX-1, FX-2, FX-3, FX-4, FX-5, FX-6, FX-7, file hashes (8/8, 0 FAIL).

## Q9 · Quét bí mật và đường dẫn cá nhân; `ci.yml`

- Quét diff `35d153b..HEAD` (24 184 dòng thêm):
  - Đường dẫn Windows của người dùng (`C:\Users`, `C:/Users`, tên người dùng): 0.
  - Email: chỉ `@example.com` (ví dụ `calendar.invalid@example.com`, `fx6.b@example.com`); không có email cá nhân.
  - Khóa: không có `sk-…`, `AKIA…`, `BEGIN … PRIVATE KEY`, `ghp_…`. Các chuỗi `api_key="test-key-not-real"` là giá trị giả trong test.
  - `.env`, `credentials`, `secret` trong tên tệp đổi: 0.
- `.github/workflows/ci.yml` dòng 3–6: `on: pull_request: push: branches: [main]`. Đúng.

---

## Danh sách FAIL

Không có.

## Hạn chế còn lại (không phải FAIL)

1. **Q2 CHƯA KIỂM:** số "bản rộng làm đổ 62 test" (cần sửa mã để đo) và "622 passed, 1 skipped" (không chạy đủ bộ unit).
2. **Q3, câu lọt:** 15 câu khuyến nghị lọt (7 không fact, 8 có fact). Số liệu chỉ ghi, không phân mức. Người điều phối quyết theo nội dung đã thỏa thuận ở phiên điều phối.
3. **Q4:** phép đo riêng dùng FactsPack dựng tay; bằng chứng từ DB là test PG cũ đạt.
4. **Q5:** không tách được đường v1/v2 cho VND (cùng 422).
5. **Q7:** ý nghĩa "số dư" của đáp án FX-4 là suy luận của hồ sơ, chưa đối chiếu với fixture.
6. **Biên bản nhánh `tv2/qa-v2-tich-hop`** ghi "Chặn 19" cho vòng 3; số đúng là 16. Không sửa (ngoài phạm vi).
7. **Asset_groups:** nhóm một vị thế có thể tái định danh (ghi nhận, đã có trong hồ sơ).
8. Chưa chạy bộ pytest đầy đủ (giới hạn RAM ~1 GB); CI đã chạy bộ đầy đủ và xanh.
