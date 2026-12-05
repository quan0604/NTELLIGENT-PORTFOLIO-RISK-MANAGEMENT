# Biên bản QA V2S1C-QAC-1 · PR #57 (V2S-C, Gói C)

- PR: [#57](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/57), tác giả: DO TV2. Phiếu QA đóng băng theo comment [7434130475](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/57#issuecomment-7434130475).
- Người kiểm: QA độc lập, phiên riêng, không phải tác giả, không viết mã hay test của PR. Không sửa PR, không merge, không gắn tag.
- Thời gian chạy có log: 2026-12-05, 07:28–10:02 UTC (theo `logs/index.txt` của phiên QA). Các lệnh git và đọc CI chạy trước đó.

## 1. Kết luận

**Verdict: PASS.** Không có tiêu chí nào FAIL. Có mục **CHƯA KIỂM** ở mục 6, nên verdict chỉ phủ phần đã đo.

- Đo đầy đủ và đạt: Q1, Q2, Q3, Q5, Q6, Q9, Q10, Q11.
- Đạt một phần, còn CHƯA KIỂM: Q4, Q7. Q8 đạt trên bộ đầy đủ nhưng chạy dưới tải, không đạt điều kiện "máy ít tải" của phiếu.

## 2. Định danh

| Mục | Giá trị |
|---|---|
| SHA đóng băng (head PR, khớp phiếu) | `603bd68ddf87b40f6fccc3c9ac27766a000721bc` |
| Tree | `d241ac3f2876a051a0bdcedcae5da17ee0aaa0ed` |
| Nền (merge-base với `main` cũ) | `597c658fce917b080091957a9feeed83fe755a67` |
| `origin/main` lúc kiểm | `5cacd39301e744a3fdd05f1df78e2f2b52cf9c3b` (đã có #58) |
| CI của `main` `5cacd39` (run 47493587004) | completed, success: Frontend, Backend (hợp đồng và FX-0 tĩnh), FX-0 demo-flow 67/67 |

## 3. Môi trường

- Windows 11; Docker Desktop. PostgreSQL 17 (image `postgres:17`) riêng, container `iprm-qa-v2c-pg17`, cổng `127.0.0.1:55620` (không dùng 5432).
- Mỗi lượt pytest có một DB riêng, tạo mới trước khi chạy. Lệnh chạy: `uv run --locked pytest -p no:cacheprovider --basetemp=<thư mục riêng>` trong `backend`, sau `uv sync --locked --group dev`.
- Biến môi trường: `SECRET_KEY` (giá trị CI), `DATABASE_URL` = `DATABASE_URL_TEST` (trỏ tới DB của lượt), `PYTHONUTF8=1`. Mật khẩu PG tạm cục bộ không ghi trong biên bản.
- AI dùng stub, theo phiếu.
- Checkout: bản clone tạm, detached tại SHA đóng băng. Trước mỗi lượt đều kiểm `HEAD` = `603bd68`, tree = `d241ac3f`. Bản copy ở nền `597c658` dùng cho Q2 và Q4. Mutant làm trên bản sao tạm, kiểm `git diff` trước khi chạy và khôi phục sau khi chạy.
- Tải máy: RAM thấp, các phiên khác đang chạy stack Docker và pytest. Lượt full backend mất 2 giờ 8 phút. Lượt PR #57 không ghim CPU.

## 4. Lệnh đã chạy và thời gian (UTC, theo log)

| Lượt | Lệnh tóm tắt | Thời gian | Kết quả |
|---|---|---|---|
| Q2 đối chứng | `pytest tests/test_tv2_login_race_pg.py` trên `597c658` (tệp test chép sang) | 07:29:51–07:30:23 | 2 failed, 1 passed |
| Q5 mutant | `pytest tests/test_analytics_v2_pg.py` với `multicurrency.py` của `94f3dce` (bản sao) | 07:36:06–07:36:59 | 5 failed, 13 passed |
| Q6 mutant ×3 | `-k test_concurrent_creates_never_exceed_the_limit`, bỏ `.with_for_update()` (bản sao) | 07:37:15–07:38:28 | 1 failed mỗi lượt (3/3) |
| Q6 SHA ×3 | cùng ca, trên SHA | 07:39:09–07:40:37 | 1 passed mỗi lượt (3/3) |
| Q8 FX-8 stub | bảy tệp FX-8 stub theo CI, trên SHA | 07:41:30–07:41:56 | 307 passed |
| Q8 FX-1…7 | `tests/test_v2_engine_fx.py` và các tệp FX liên quan, trên SHA | 07:42:06–07:42:29 | 22 passed |
| Q8 full backend | `pytest` toàn bộ backend, trên SHA, dưới tải | 07:42:33–09:51:57 | 1857 passed, 1 skipped |
| Q10 ghép với `main` | `test_login_concurrency_pg.py` và `test_tv2_login_race_pg.py` trên cây ghép | 09:52:33–09:53:31 | 16 passed (`q10_merged_main.log`) |
| Q4 USD v1, SHA | `test_analytics_t11_pg.py`, `test_analytics_t11_params_pg.py`, trên SHA | 09:54:42–09:56:50 | 61 passed |
| Q4 USD v1, nền | cùng hai tệp, trên `597c658` | 09:56:53–09:59:08 | 61 passed |
| Q5 SHA | `pytest tests/test_analytics_v2_pg.py`, trên SHA | 10:01:31–10:02:27 | 18 passed |
| Q7 | `uv run --locked python ../docs/hop-dong/kiem_tra_mau.py` | (log `q7_kiem_tra_mau.log`) | 65 thao tác, 225 ví dụ, 57/57 ca tự kiểm |
| Q7 oracle | `docs/tv3/v2/oracle.py`, `docs/tv3/t18/oracle.py` | (logs `q7_docs_tv3_*`) | PASS, PASS |
| Q9 | `gh run view 47493587004`; `gh run view 47473001665` | — | run 47493587004 success (main); run 47473001665 attempt 3 success, `headSha` `603bd68` |
| Q10 merge-tree | `git merge-tree --write-tree 603bd68 origin/main` và `… 63cc21b…` | — | exit 0 cả hai |
| Q1 | `git diff --stat 597c658...603bd68`, `git ls-tree` migrations | — | xem mục 5 |

## 5. Kết quả theo tiêu chí

| Mã | Kết quả | Ghi chú ngắn |
|---|---|---|
| Q1 | PASS | 13 tệp, đúng cơ cấu phiếu; không xóa dòng test; không có migration mới |
| Q2 | PASS | Đối chứng đỏ/xanh đúng; toàn bộ backend trên SHA xanh |
| Q3 | PASS | Seed 23/10: tiền mặt `287300000`, `cash.weight` `null` |
| Q4 | PARTIAL | 61 passed trên SHA và nền; chưa so từng giá trị; còn CHƯA KIỂM |
| Q5 | PASS | Bốn số seed khớp; mutant đỏ đúng 5 ca; còn CHƯA KIỂM tính tay |
| Q6 | PASS | Ca song song xanh 3/3 trên SHA, đỏ 3/3 khi bỏ khóa hàng |
| Q7 | PARTIAL | Kiểm mẫu, oracle, 429 OpenAPI đạt; còn CHƯA KIỂM một số mục |
| Q8 | PASS (dưới tải) | 1857 passed, 1 skipped; chưa đạt điều kiện máy ít tải |
| Q9 | PASS | Attempt 3 success trên đúng SHA; FX-0 67/67 ở cả ba attempt (log) |
| Q10 | PASS | merge-tree exit 0 với `main` và #53; 16 passed trên cây ghép |
| Q11 | PASS (ý kiến QA) | Đồng ý để lại đường rehash, xem chi tiết dưới |

### Q1: phạm vi

- `git diff --stat 597c658...603bd68`: 13 tệp, +613 / −24.
- 7 tệp `backend/app`: `analytics/multicurrency.py`, `api/v1/reports.py`, `schemas/analytics.py`, `schemas/analytics_v2.py`, `services/analytics_v2.py`, `services/auth.py`, `services/reports.py`.
- 3 tệp test: `test_analytics_v2_pg.py` (+80), `test_reports_quota_pg.py` (+142), `test_tv2_login_race_pg.py` (+101). Không có dòng bị xóa trong test, nên assertion cũ không bị nới.
- 3 tệp docs: `docs/hop-dong/mau/v2.json`, `docs/hop-dong/openapi.yaml`, `docs/tv2/ma-loi-ui.md`.
- Không tìm thấy `skip` hoặc `xfail` trong dòng thêm vào test và docs.
- Migration: không có tệp mới; head vẫn `0009_reports_ai`.

### Q2: đăng nhập, tài khoản đổi trong lúc băm

- Đối chứng trên `597c658` với `tests/test_tv2_login_race_pg.py` chép sang: 2 ca đỏ là `test_deactivated_during_hashing_is_401_without_session` và `test_password_changed_during_hashing_is_401_without_session`. Ca đối chứng xanh (1 passed). Log `q2_race_on_base.log`.
- Trên SHA, bộ backend đầy đủ (1857 passed, 1 skipped) gồm tệp này và xanh.
- Chưa đọc từng khẳng định (xem mục 6).

### Q3: 6a, tiền mặt cộng theo đồng tiền

- Seed `seed-demo-v2`, danh mục đa tiền (USD + VND), ngày 23/10/2026, trên SHA (`logs/seed_603bd68_2026-10-23.json`):
  - `allocation.cash.value` = `287300000`, `allocation.cash.weight.value` = `null`.
  - valuation: `cash_total_base` = `287300000`; `data_status` = `missing_prices` (thiếu giá AAPL); `nav` = `null`.
- Khớp kỳ vọng của phiếu: có số tiền mặt khi đủ tỷ giá dù thiếu giá cổ phiếu, còn tỷ trọng `null`.

### Q4: 6a không đổi số đang dùng

- USD v1 (`test_analytics_t11_pg.py`, `test_analytics_t11_params_pg.py`): 61 passed trên SHA và 61 passed trên `597c658`.
- Chưa so từng giá trị giữa hai phía. Chưa kiểm NAV và `cash_weight` của risk. Chưa so báo cáo và facts pack. Xem mục 6.

### Q5: CA-T24-01, `cash_fx_gain_base`

- Seed 23/10 (tỷ giá gốc): `cash_fx_gain_base` = `"0"`, khớp kỳ vọng.
- Seed với tỷ giá ngày chốt 25900: `cash_total_base` = `287550000`, `cash_fx_gain_base` = `"250000"`, `data_status` vẫn `missing_prices`, `nav` = `null`.
- Đối chiếu nội bộ: 287550000 − 287300000 = 250000, khớp `cash_fx_gain_base`.
- `test_analytics_v2_pg.py` trên SHA: 18 passed (log `q5_final_analytics_v2_603bd68.log`).
- Mutant: với `multicurrency.py` của `94f3dce` (bản sao tạm), `test_analytics_v2_pg.py` có 5 ca đỏ, 13 xanh (log `q5_mutant_multicurrency_94f3dce.log`). Khớp kỳ vọng "5 ca đỏ".

### Q6: 6b, giới hạn tạo báo cáo

- `test_concurrent_creates_never_exceed_the_limit` trên SHA: 3/3 passed.
- Khi bỏ `.with_for_update()` trong `enforce_create_rate` (bản sao tạm): 3/3 failed. Đây là kiểm âm mà tác giả chưa đo, và nó đỏ đúng.
- `test_reports_quota_pg.py` nằm trong bộ backend đầy đủ trên SHA, xanh.
- Chưa đọc từng ca của quota (xem mục 6).

### Q7: hợp đồng và tài liệu

- `kiem_tra_mau.py`: 65 thao tác, 225 ví dụ trong `mau/`, 57/57 ca tự kiểm đạt, "Hợp đồng và JSON mẫu khớp nhau" (log `q7_kiem_tra_mau.log`).
- Oracle `docs/tv3/v2/oracle.py`: PASS (FX-7, hash tệp). Oracle `docs/tv3/t18/oracle.py`: PASS (chuỗi giao dịch, số dư kế toán, số quan sát, liên kết thiếu và đầu ra đã sửa).
- `createReport` có mã 429 trong OpenAPI. Test `test_openapi_documents_429_with_retry_after_for_create_report` nằm trong bộ đầy đủ và xanh.
- `Error.code`: đếm bằng script không thấy ký tự điều khiển trong `openapi.yaml` tại SHA. Nền `597c658` cũng 0, nên đây chỉ xác nhận không có hồi quy.
- Chưa kiểm: bốn ví dụ mới trong `mau/v2.json` với phản hồi runtime; giới hạn danh sách theo dõi (422 `limit_reached`); `docs/tv2/ma-loi-ui.md`.

### Q8: hồi quy

- Bộ backend đầy đủ trên SHA: 1857 passed, 1 skipped, rc 0, không có ca đỏ. Khớp CI ghi 1857 passed, 1 skipped.
- Lượt này chạy dưới tải (RAM thấp, phiên khác đang chạy pytest), mất 2 giờ 8 phút. Không đạt điều kiện "máy ít tải" của phiếu, và không chạy lại.
- FX-8 stub: 307 passed. Tác giả ghi 306 passed, 1 skipped cục bộ. CI ghi 307 passed.
- FX-1…7: 22 passed.
- Oracle: PASS (xem Q7).

### Q9: CI

- Run 47473001665: attempt 3 `success`, `headSha` `603bd68ddf87b40f6fccc3c9ac27766a000721bc` (đọc qua `gh run view`).
- Job FX-0 · demo-flow: `67/67` ở attempt 1, 2, 3 (log `ci_fx0_attempt1–3.log`, bắt đầu 03:34, 03:51, 04:20 UTC).

### Q10: ghép với `main` và PR đang mở

- `git merge-tree --write-tree 603bd68 origin/main` (`5cacd39`): exit 0, tree `c36c3b30b5fe…`.
- `git merge-tree --write-tree 603bd68 63cc21b416b0a5b1e98264d398c48d4f129951ce` (#53): exit 0, tree `ad2650a1eef0…`.
- Trên cây ghép với `main`: `test_login_concurrency_pg.py` và `test_tv2_login_race_pg.py` có 16 passed (`q10_merged_main.log`).

### Q11: quyết định F2, đường rehash giữ kết nối và khóa hàng

- QA đồng ý để lại, và nêu rủi ro đã được tác giả ghi trong thân PR.
- Lý do: rehash chỉ chạy khi `password_needs_rehash` đúng, nên mỗi tài khoản chỉ bị một lần. Đã đối chiếu với `services/auth.py`: nhánh thành công có `password_needs_rehash`. Mọi lượt đăng nhập đều đi qua `login_slot`, giới hạn tối đa 2 kết nối cùng lúc trên container, nhỏ hơn pool mặc định (5 + 10 overflow).
- Đưa băm lại lên trước khóa hàng sẽ tạo lỗ hổng thời gian, như PR đã nêu. Đây là lý do hợp lý để giữ như hiện tại.
- Con số đo của tác giả (20 tài khoản, 90–163 ms) QA không đo lại, vì phiếu không yêu cầu.

## 6. CHƯA KIỂM

- **Q2:** chưa đọc từng khẳng định: mã 401 cùng thân với tài khoản vô hiệu hóa, `reason=credentials_changed` trong audit, không có dòng `sessions` mới. Kết quả đỏ/xanh chứng minh qua chạy test.
- **Q4:** chưa so từng giá trị giữa `597c658` và SHA; chưa kiểm NAV và `cash_weight` của risk (cần NAV); chưa so báo cáo và facts pack.
- **Q5:** chưa tự tính tay D2 (`2500000`) và D8 (`null`) từ fixture; ca thiếu tỷ giá 6 ngày với tiền đã dùng hết (`"0"`, `missing_fx`) chưa kiểm riêng ngoài kết quả pytest chung.
- **Q6:** chưa đọc từng ca của quota: 20 lần đầu, lần 21 trả 429 `rate_limited`, `Retry-After`, cửa sổ trượt, người dùng khác không bị chặn, yêu cầu 422 không tính, 25 yêu cầu song song không vượt 20.
- **Q7:** bốn ví dụ mới trong `mau/v2.json` khớp phản hồi runtime; giới hạn danh sách theo dõi (422 `limit_reached`); `docs/tv2/ma-loi-ui.md` khớp hành vi.
- **Q8:** chạy đủ bộ trên máy ít tải chưa đạt. Lượt đo dưới tải không có ca đỏ, nhưng chưa phải lượt chuẩn của phiếu.
- **Q9:** attempt 1 và 2 chỉ đọc từ log job, chưa đọc conclusion qua API.

## 7. Ghi chú

- Không có FAIL. Không có ca đỏ trên SHA.
- Mọi thay đổi thử nghiệm (mutant) chỉ làm trên bản sao tạm, không commit, không đẩy lên.
- Biên bản không chứa mật khẩu, cookie, `.env`, email hay đường dẫn cá nhân.
- Container `iprm-qa-v2c-pg17` là của phiên QA này, sẽ được dừng sau khi push.
