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

## 8. Lượt 2 (05/12/2026, theo yêu cầu của TV2)

Lượt 2 đo nốt các mục CHƯA KIỂM của Q4 và Q7, và đối chiếu lại Q2, Q5, Q6 theo assertion. Cùng SHA `603bd68ddf87b40f6fccc3c9ac27766a000721bc`, tree `d241ac3f2876a051a0bdcedcae5da17ee0aaa0ed`, nền `597c658fce917b080091957a9feeed83fe755a67`. Mục 1–7 (lượt 1) giữ nguyên.

**Đính chính:** mục 1 lượt 1 ghi Q2, Q5, Q6 "đo đầy đủ", trong khi mục 6 còn ghi một số khẳng định chưa đối chiếu. Mục 8.4 làm rõ phần đã đối chiếu và phần còn lại.

**Verdict lượt 2: PASS.** Không tiêu chí nào FAIL. Mục 8.5 liệt kê phần vẫn CHƯA KIỂM.

### 8.1 Cách đo

- Ghi lại mọi phản hồi HTTP của cùng một bộ tệp test trên hai phía, bằng plugin pytest ghi JSON đặt ngoài repo:
  - SHA `603bd68`: tests của SHA.
  - Nền `597c658`: cùng tệp test của SHA, chép sang bản clone tạm (các ca dùng tính năng mới bị lỗi thu thập, kỳ vọng).
- Mỗi phía một DB PostgreSQL 17 riêng, cùng fixture (FakeClock) trong test, cùng dữ liệu.
- Tệp test: `test_analytics_v2_pg`, `test_analytics_v2_keys_pg`, `test_analytics_t11_pg`, `test_analytics_t11_params_pg`, `test_portfolio_analytics`, `test_risk_t14_pg`, `test_reports_pg`, `test_reports_quota_pg`, `test_assistant_pg`, `test_watchlists_pg`, `test_openapi_runtime_t11`.
- Lượt SHA: 233 passed (`logs/q4_dump_sha.log`, 10:10:31–10:16:29 UTC), 1618 phản hồi.
- Lượt nền: 218 passed, 9 failed, 1 lỗi thu thập (`logs/q4_dump_base.log`, 10:45:24–10:50:29 UTC). Cả 9 ca lỗi là ca mới của SHA trong `test_analytics_v2_pg.py` (assert hành vi 6a và CA-T24-01, kỳ vọng đỏ trên nền); tệp `test_reports_quota_pg.py` lỗi thu thập vì import hằng số mới (kỳ vọng). 1464 phản hồi.
- So từng trường của 1464 cặp phản hồi (`qa_q4_compare.py`, log `logs/q4_compare.txt`). Loại trừ `csrf_token` (ngẫu nhiên mỗi lần đăng nhập). Kết quả: 1439 cặp giống hệt; 25 cặp khác, liệt kê ở 8.2.
- Báo cáo: chạy lại `test_reports_pg.py` và `test_reports_quota_pg.py` trên hai phía để ghi nội dung file (10:52–11:02 UTC).

### 8.2 Q4: so từng giá trị

**Giống hệt từng trường:**

- Toàn bộ phản hồi danh mục USD v1: valuation, allocation, performance. Gồm mọi ca example 0–25 và 37–38 trong `test_analytics_t11_pg.py`, và các ca trong `test_analytics_t11_params_pg.py`.
- Toàn bộ phản hồi risk: 23 phản hồi có `concentration.cash_weight` đều giống hệt giữa hai phía. Trong đó có danh mục VND FX-3 đủ NAV, `cash_weight` = `45.45` percent.
- Phản hồi tóm tắt trợ lý (`test_assistant_pg.py`, dựng từ FactsPack): giống hệt.
- Watchlists: giống hệt ngoài phần csrf.

**Khác (danh mục đa tiền, v2). Ghi cả hai số:**

| Trường | Nền `597c658` | SHA `603bd68` | Nhận xét |
|---|---|---|---|
| `valuation.cash_fx_gain_base` | không có trường | `0` (FX-3 D1 2026-11-02), `2500000` (D2 2026-11-03), `null` (D8 2026-11-11, thiếu tỷ giá), `0` (không có ngoại tệ), `250000` (seed 2026-11-03, tỷ giá 25900) | Trường mới, cộng thêm (CA-T24-01). Với NAV đầy đủ, các trường khác không đổi |
| `valuation.cash_total_base` khi thiếu giá | `null` | `287300000` (seed 2026-11-02), `287550000` (seed 2026-11-03, tỷ giá 25900), `274600000` (chỉ VND, 2026-11-02 và 2026-11-11), `129500000` (FX-3 2026-11-03, thiếu giá) | Thay đổi có chủ đích (6a): tiền mặt đủ tỷ giá vẫn có số. `nav` và lãi vị thế vẫn `null` |
| `allocation.cash.value` | `"0"` | `129500000` (thiếu giá, đủ tỷ giá, 2026-11-03); `null` (thiếu tỷ giá, 2026-11-11) | Thay đổi có chủ đích (6a): `null` chỉ khi thiếu tỷ giá |

Ghi chú về số đo:

- Các số tiền mặt được đối chiếu với seed đã ghi trong biên bản (8.1 lượt 1, `logs/seed_603bd68_*.json`).
- Ở ca FX-3 có NAV, `cash_total_base` không đổi giữa hai phía. Chỉ `cash_fx_gain_base` là trường mới.

**Báo cáo (xlsx và pdf):**

- Xlsx: 4 cặp (danh mục USD và VND). Kích thước và hash khác nhau 1–2 byte giữa các lượt chạy, nên không dùng hash làm bằng chứng. Nội dung các phần XML (sharedStrings, worksheets, styles, theme), sau khi bỏ dấu thời gian trong `docProps`, **giống hệt**. Đọc được 77 ô văn bản và số.
- Pdf: 5 phản hồi, **byte giống hệt** giữa hai phía.

**Kết luận Q4 (trong phạm vi đo):** danh mục USD v1 giữ nguyên từng giá trị. Danh mục đa tiền có NAV giữ nguyên, trừ trường mới `cash_fx_gain_base`. Thay đổi ở ca thiếu giá hoặc thiếu tỷ giá là có chủ đích theo 6a và CA-T24-01. Báo cáo và facts pack giống hệt trong các ca đo. `cash_weight` của risk khi có NAV giống hệt.

### 8.3 Q7: ví dụ mới, giới hạn danh sách, ma-loi-ui

**Bốn ví dụ mới trong `docs/hop-dong/mau/v2.json` khớp phản hồi runtime (0 trường khác):**

| Ví dụ | Ca runtime tương ứng | Kết quả |
|---|---|---|
| getAllocation · thiếu tỷ giá, tiền mặt null (2026-11-11) | `test_allocation_cash_is_null_when_fx_missing` | 0 trường khác |
| getAllocation · thiếu giá nhưng đủ tỷ giá (2026-11-03) | `test_allocation_cash_is_reported_when_price_missing` | 0 trường khác |
| createReport · vượt 20 yêu cầu trong 10 phút (429) | `test_twenty_creates_pass_then_429_with_retry_after` | 0 trường khác, kể cả `retry_after_seconds` = 600 |
| getValuation · thiếu giá, đủ tỷ giá, lãi tiền mặt (2026-11-03) | `test_cash_fx_gain_is_reported_when_price_missing[2026-11-03-287550000-250000]` | 0 trường khác |

So sánh chỉ bỏ qua `portfolio_id`, `id`, `request_id`. Ghép theo ca test có cùng ngày và cùng giá trị. Không gọi lại API với dữ liệu mẫu, nên đây là đối chiếu với phản hồi đã ghi trong ca test.

**Giới hạn danh sách theo dõi:**

- Runtime (`test_at_most_ten_watchlists`, `test_items_are_limited_to_one_hundred`): HTTP 422, `error.code` = `validation_error`, `details[0].code` = `limit_reached`, `field` = `name` (danh sách) hoặc `asset_id` (mã).
- OpenAPI (dòng 4733 của `openapi.yaml`): "trả 422 `validation_error` với `details[].code` là `limit_reached`; không có mã lỗi riêng cho giới hạn này". Khớp runtime.

**`docs/tv2/ma-loi-ui.md`:** đối chiếu các dòng mới với runtime:

- 429 `rate_limited` kèm `retry_after_seconds` (runtime: 600): khớp.
- 422 `limit_reached`: khớp.
- Dòng tiền mặt phân bổ (`null` chỉ khi thiếu tỷ giá, có số khi thiếu giá): khớp với 8.2.
- Chưa mở từng liên kết trong bảng để kiểm đích đến.

### 8.4 Q2, Q5, Q6: đối chiếu lại theo assertion

- **Q2.** Hai ca `test_deactivated_during_hashing_is_401_without_session` và `test_password_changed_during_hashing_is_401_without_session` assert: HTTP 401, `error.code` = `invalid_credentials`, 0 dòng `sessions`, và audit `reason` = `inactive` (vô hiệu hóa) hoặc `credentials_changed` (đổi mật khẩu). Chạy xanh trên SHA.
  - Chưa đối chiếu: bộ đếm khóa có tính lần đó hay không; thân phản hồi có giống hệt phản hồi của tài khoản vô hiệu hóa thường không.
- **Q5.** D2 `2500000`: tính tay là 5000 USD tiền mặt còn lại (10000 − 50 × 100) × (25900 − 25400) = 2 500 000. Khớp đáp án trong `docs/tv3/v2/hand-calculations.md` và khớp runtime. D8 `null` (`missing_fx`): khớp đáp án.
  - Chưa kiểm: ca "đã dùng hết tiền mặt và thiếu tỷ giá 6 ngày" (`cash_total_base` = `"0"`, `cash_fx_gain_base` = `"0"`). Không có ca này trong bộ test đã ghi; ca D8 có tiền mặt chưa hết nên không thay thế được.
- **Q6.** Assert trong `test_reports_quota_pg.py`: 20 lần đầu 202; lần 21 là 429 `rate_limited`, `retry_after_seconds` ≥ 1 và bằng header `Retry-After`; yêu cầu 422 không tính; người dùng khác không bị chặn; cửa sổ trượt nhả từng lượt; 25 yêu cầu song song cho `[202]*20 + [429]*5`. Toàn bộ xanh trên SHA (`logs/q4_dump_sha.log`). Lượt 1 đã đo kiểm âm (bỏ khóa hàng → đỏ 3/3).

### 8.5 Tổng hợp lượt 2

| Mã | Lượt 2 | Ghi chú |
|---|---|---|
| Q2 | PASS | Đối chiếu assertion; còn CHƯA KIỂM bộ đếm khóa và so thân phản hồi |
| Q4 | PASS (trong phạm vi đo) | Từng giá trị đã so; thay đổi có chủ đích 6a/CA-T24-01 ghi rõ |
| Q5 | PASS | D2, D8 đối chiếu tay; còn CHƯA KIỂM ca hết tiền mặt + thiếu tỷ giá 6 ngày |
| Q6 | PASS | Đối chiếu assertion; xanh trên SHA; kiểm âm lượt 1 |
| Q7 | PASS | Bốn ví dụ khớp runtime; giới hạn danh sách khớp OpenAPI; ma-loi-ui đối chiếu các dòng mới |

### 8.6 Vẫn CHƯA KIỂM

- **Q2:** bộ đếm khóa; so thân phản hồi với tài khoản vô hiệu hóa thường.
- **Q4:** ca báo cáo có NAV và tiền mặt đổi do thiếu giá (chưa có ca); facts pack ngoài các ca `test_assistant_pg.py`; số trên dữ liệu khác seed.
- **Q5:** ca đã dùng hết tiền mặt và thiếu tỷ giá 6 ngày.
- **Q7:** ghép ví dụ với ca test, không gọi lại API; chưa mở từng liên kết trong `ma-loi-ui.md`.
- **Q8:** không chạy lại trong lượt 2 (không yêu cầu).
- **Q1, Q3, Q9, Q10, Q11:** không đo lại trong lượt 2; kết quả lượt 1 giữ nguyên.

### 8.7 Môi trường lượt 2

- Container `iprm-qa-v2c-pg17` được khởi động lại (cổng `127.0.0.1:55620`) và sẽ được dừng và xóa sau khi xong.
- Plugin ghi phản hồi và script so sánh nằm ngoài repo. Không sửa repo, không commit mã, không merge, không sửa PR.
- Bản clone tạm dùng cho lượt 2: `603bd68` (SHA) và `597c658` (nền, kèm tệp test của SHA).

## 9. Lượt 3 (05/12/2026, theo yêu cầu của TV2): sửa khóa chéo F1

### 9.1 Định danh

- SHA đo: `6fc2e0df70395517fd2c3f20c8a52f34e540d532`, tree `fb6c8df193d72dfd132df0a5753ef427ec8468f0`, đã gộp `main` `7a7d71137f9e7261904014aab36dd0437e482e5c`.
- So sánh với `603bd68` (bản sao tạm của `auth.py` khi đo R2).
- CI run `47515894947`: attempt 1 và attempt 2 đều `success`, đủ 3 job. Attempt 3 không tồn tại (API trả 404).

### 9.2 Kết quả theo tiêu chí

| Mã | Kết quả | Ghi chú |
|---|---|---|
| R1 | PASS | Diff ngoài phần gộp `main` đúng hai tệp; không `skip`, `xfail`, tự chạy lại |
| R2 | PASS (có CHƯA KIỂM) | 10/10 xanh trên SHA; 3/3 đỏ trên `603bd68`. Dòng `deadlock detected` của PostgreSQL không có trong log đã lưu |
| R3 | PASS | Hai ca ngưỡng xanh 10/10 lượt trên SHA. Từng khẳng định (sessions, bộ đếm, audit) không tách log riêng |
| R4 | PASS | Rà thứ tự khóa và so thân phản hồi 401 (xem 9.3) |
| R5 | PASS (có CHƯA KIỂM) | 59 passed trên sáu tệp đăng nhập; merge-tree exit 0. Thiếu lượt CI thứ ba và cây test-merge CI |

**Verdict lượt 3: PASS (có CHƯA KIỂM).**

### 9.3 Chi tiết

- **R1.** Diff của SHA so với `603bd68`, trừ phần gộp `main`, chỉ có `backend/app/services/auth.py` và `backend/tests/test_tv2_login_race_pg.py`. Không thấy `skip`, `xfail` hay tự chạy lại trong hai tệp này.
- **R2.** Trên SHA, ca `test_deactivation_race_between_both_inactive_paths_does_not_deadlock` (hai tham số `duoi-nguong` và `cham-nguong`) chạy 10 lượt, mỗi lượt `2 passed, 3 deselected`, cả 10 lượt rc=0 (`logs/l3_r2_sha_run1` đến `run10`, từ 12:06:16 đến 12:10:31 theo `logs/index.txt`).
  - Trên `603bd68`: chạy 3 lượt, cả 3 đỏ rc=1 với `2 failed`. Ca `cham-nguong` báo `assert (401, 500) == (401, 429)`.
  - Log pytest ghi `OperationalError` trên `POST /api/v1/auth/login` (một `request_id`), đúng với một yêu cầu trả 500.
  - Dòng `deadlock detected` từ PostgreSQL không có trong log đã lưu, nên không khẳng định được thông điệp đó. Xem mục 9.4.
- **R3.** Ca `duoi-nguong`: 0 lần thất bại trước đó, hai yêu cầu 401. Ca `cham-nguong`: 4 lần trước đó, 401 rồi 429, tổng 5 lần. Cả hai xanh 10/10 lượt trên SHA.
- **R4.** Rà `services/auth.py`: `users` được khóa `FOR UPDATE`; `_tracked_login_attempt` ghi `login_attempts` bằng `INSERT ... ON CONFLICT DO NOTHING` rồi `SELECT ... FOR UPDATE`; bảng audit có FK nên giữ `KEY SHARE`. Không tìm thấy đường thứ hai lấy hai khóa này ngược thứ tự. Thân phản hồi 401 của F1 khớp ca vô hiệu hóa thường (so sánh qua probe).
- **R5.**
  - Sáu tệp đăng nhập: `59 passed, 4 warnings`, rc=0, 95.99 giây (`logs/l3_r5_login_files.log`).
  - `git merge-tree` của SHA với `main` `7a7d711`: exit 0, tree `fb6c8df193d72dfd132df0a5753ef427ec8468f0`.
  - CI attempt 1: job FX-0 ghi `Tổng hợp: 67/67 bước PASS.` (`logs/l3_ci_fx0_att1.log`).
  - CI attempt 2: ba job `success` theo API. Log FX-0 của attempt 2 không lưu, nên dòng 67/67 chưa được đọc.

### 9.4 CHƯA KIỂM (lượt 3)

- CI attempt 3 của run `47515894947`: không tồn tại (404). Không suy ra kết quả.
- Dòng `deadlock detected` của PostgreSQL trong log lỗi của `603bd68`: không có trong log đã lưu.
- Dòng `67/67` của FX-0 ở CI attempt 2: chỉ đọc được trạng thái job.
- Cây test-merge CI `a97c408` (Merge 6fc2e0d vào 7a7d711): không tải được cây, không đối chiếu tree.

### 9.5 Môi trường lượt 3

- PostgreSQL 17 riêng: container `iprm-qa-l3-pg17`, cổng `127.0.0.1:55630`. Dừng và xóa sau khi xong lượt này.
- Checkout tách rời tại SHA; bản sao `auth.py` của `603bd68` chỉ dùng cho R2 và không commit.
- QA không sửa PR, không merge, không commit mã sản phẩm hay mã test.
