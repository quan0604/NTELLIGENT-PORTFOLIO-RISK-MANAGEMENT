# Biên bản QA — V2 đợt 2 (E2-A + E2-B)

- Nhánh được kiểm: `origin/tv2/v2-dot2` (SHA `a747e6c`, PR #68: E2-A phân bổ theo sàn và tiền tệ, E2-B so sánh chỉ số trong báo cáo).
- Mốc so sánh: `origin/main` (SHA `4a66e84`).
- Người kiểm: QA độc lập. Chỉ đọc và đo. Không sửa mã, không merge, không push lên `tv2/v2-dot2`.
- Ngày: 2026-12-06.

## Kết luận

**PASS tổng.** Cả sáu mục đều đạt, không có FAIL. Các mục không đo được được ghi ở cuối biên bản.

## Môi trường

- PostgreSQL 17.12 trong container dùng một lần `iprm-qadot2-pg17`, cổng `55790`. Mật khẩu ngẫu nhiên, không ghi vào Git. Container đã xóa sau khi đo.
- Backend: `uv sync --locked --group dev`, `PYTHONUTF8=1`, `--basetemp` riêng cho từng lần chạy.
- Worktree QA tách từ `origin/tv2/v2-dot2`. Worktree tham chiếu tách từ `origin/main` để so sánh mục 2.
- Không chạy `docker compose`. Không gọi model AI thật.

## Mục 1 — Bộ test allocation, benchmark, báo cáo, analytics

Lệnh (trong `backend/`):

```
uv run --locked pytest -q -p no:cacheprovider --basetemp=<thư mục tạm riêng> <danh sách file>
```

| Nhóm | Số file | Kết quả |
|---|---|---|
| Nhóm yêu cầu: `test_tv2_allocation_exchange_currency_pg`, `test_reports_alloc_exchange_currency_pg`, `test_tv2_report_benchmark_pg`, `test_reports_pg`, `test_tv3_t34_bao_cao`, `test_analytics_v2_pg`, `test_tv2_calendar_union_alloc_pg`, `test_benchmark_pg`, `test_benchmark_unit`, `test_tv3_v3s2b_benchmark_demo`, `test_tv2_report_cash_base_pg` | 11 | 94 passed, 0 failed, 0 skipped |
| Mục allocation/benchmark/báo cáo khác: `test_tv2_t28_chi_so_cung_cay_pg`, `test_tv3_t28_nghiem_thu`, `test_analytics_t11_pg`, `test_analytics_t11_unit`, `test_analytics_t11_params_pg`, `test_portfolio_analytics`, `test_single_listing_v1_pg`, `test_usd_duplicate_symbol_pg`, `test_missing_fx_replay_pg`, `test_tv2_report_period_pg`, `test_tv2_calendar_union_pg`, `test_reports_formula_injection`, `test_openapi_runtime_t11` | 13 | 229 passed, 0 failed, 0 skipped |
| Mục còn lại có chữ allocation/benchmark/dimension: `test_imports_b2_pg`, `test_migration_0008_pg`, `test_migrations_cli_pg`, `test_risk_engine`, `test_risk_t14_pg`, `test_deploy_config`, `test_analytics_t11_pg` (chạy lại), `test_tv3_t28_nghiem_thu` (chạy lại), `test_tv2_t28_chi_so_cung_cay_pg` (chạy lại) | 9 | 182 passed, 0 failed, 0 skipped |

Tổng: 505 ca đạt trên 33 file. Không ca nào bị bỏ qua (`-rs` không in ca skip). Chạy trên PostgreSQL thật, không dùng SQLite.

**PASS**

## Mục 2 — Bất biến phân bổ: đường VND đa sàn (v2) và USD thường (v1)

Cách đo: một probe tạm (không commit) chạy cùng bốn fixture của `test_tv2_allocation_exchange_currency_pg.py` (`vnd_portfolio`, `usd_portfolio`, `vnd_missing_portfolio`, `usd_missing_portfolio`) với bảy `dimension` (`symbol`, `asset_type`, `sector`, `exchange`, `currency`, `ticker`, `bogus`). Probe ghi JSON của cả hai nhánh rồi so sánh. Các trường `id` và `request_id` (ngẫu nhiên) được bỏ qua khi so sánh.

- **2a. Không đổi so với `origin/main`.** `symbol`, `asset_type`, `sector`, `ticker` và `bogus` trả cùng mã HTTP và cùng thân JSON trên hai nhánh cho cả 4 fixture: 20/20 cặp giống nhau.
- **2b. Dimension lạ trả 422.** `ticker`, `bogus` và các biến thể trong `test_unknown_dimension_is_still_422` đều trả 422 `validation_error`, field `dimension`.
- **2c. Tổng tỷ trọng nhóm + tiền mặt = 100%.** Khi `data_status = ok`: `vnd_portfolio` exchange = 100,00; `vnd_portfolio` currency = 100,00; `usd_portfolio` exchange = 100,00; `usd_portfolio` currency = 100,00.

**PASS**

Ghi chú (không phải FAIL): thông báo 422 của `dimension` trên `tv2/v2-dot2` vẫn ghi "Phân bổ phải là symbol, asset_type hoặc sector." Thông báo chưa nhắc `exchange` và `currency`. Đây là chuỗi thông báo cũ, cần sửa ở đợt sau.

## Mục 3 — Mã thiếu giá cho `value = null`, không phải 0

Kết quả đo từ probe (mục 2):

- `vnd_missing_portfolio` exchange: `{"XSTC": "1000000", "ARCX": null}`, mọi `weight` là `null`, `nav = null`, `data_status = missing_prices`, thiếu `QQQ`.
- `vnd_missing_portfolio` currency: `{"VND": "1000000", "USD": null}`.
- `usd_missing_portfolio` exchange: `{"XNYS": null}`, thiếu `CCC`.

Test khớp: `test_v2_missing_price_group_is_null_not_zero`, `test_usd_missing_price_group_is_null_v1`.

**PASS**

## Mục 4 — Số trong báo cáo khớp API; trạng thái khi thiếu dữ liệu

Các ca đã chạy và đạt (`pytest -v`):

- `test_exchange_and_currency_sections_reconcile_api_pdf_xlsx` (`vnd_portfolio`, `usd_portfolio`): hai bảng phân bổ trong PDF và XLSX khớp API.
- `test_vnd_portfolio_report_shows_vnindex_cell_for_cell_with_api`: mục so sánh chỉ số dùng VNINDEX, từng ô khớp API `getBenchmarkAnalytics`.
- `test_usd_portfolio_report_uses_spx_by_default`: danh mục USD dùng SPX.
- `test_short_series_writes_status_and_no_invented_numbers`: chuỗi ngắn ghi trạng thái, không có số bịa.
- `test_portfolio_without_transactions_still_builds_report`: danh mục trống vẫn tạo báo cáo.
- `test_base_without_default_benchmark_writes_message_not_a_guess`: tiền cơ sở không có chuẩn mặc định, báo cáo ghi thông điệp, không đoán số.
- `test_default_code_follows_base_currency`, `test_unknown_code_is_rejected_with_422`, `test_flat_benchmark_with_25_pairs_is_ok_with_null_beta`, `test_short_benchmark_with_19_pairs_is_insufficient_data`: đúng ngưỡng 20 cặp quan sát; 19 cặp trả `insufficient_data` với `beta = null`.

Tổng: 11/11 ca đạt.

**PASS**

Ghi chú: mục 4 dựa vào các test đối chiếu API với PDF/XLSX đã có trong repo. QA không tự trích số từ file PDF/XLSX bằng công cụ riêng.

## Mục 5 — Kiểm mẫu hợp đồng

Lệnh (trong `backend/`):

```
uv run --locked --with pyyaml --with openapi-spec-validator --with jsonschema --with referencing python ../docs/hop-dong/kiem_tra_mau.py
```

Kết quả, exit code 0:

- 65 thao tác, 165 ví dụ nhúng, 226 ví dụ trong `mau/`, 65 endpoint implemented.
- 57 ca tự kiểm, 57 đạt.
- "Hợp đồng và JSON mẫu khớp nhau."

**PASS**

## Mục 6 — Quét bí mật trong `git diff origin/main...origin/tv2/v2-dot2`

Diff có 13 file, 852 dòng thêm, 705 dòng thêm không tính dòng trống hoặc dòng tiêu đề. Quét các mẫu: mật khẩu, secret, khóa API, khóa riêng tư (PEM), AKIA, token GitHub, `sk-`, chuỗi kết nối PostgreSQL có mật khẩu, email thật, đường dẫn người dùng cục bộ.

- Không có mật khẩu, secret, khóa API, khóa riêng tư, token, hay chuỗi kết nối có mật khẩu.
- Không có đường dẫn cá nhân.
- Hai email có trong test (`e2a.report@example.com`, `e2a.allocation@example.com`) là email giả thuộc miền `example.com`.
- Các dòng khớp `token` đều là biến xác thực trong test (`client, token = owner`), không phải giá trị.

**PASS**

## Mục không đo được hoặc ngoài phạm vi

- Chưa chạy toàn bộ bộ test backend. Chỉ chạy các file liên quan allocation, benchmark, báo cáo, analytics.
- Chưa kiểm giao diện (frontend). Chưa trích số từ file PDF/XLSX bằng công cụ độc lập; mục 4 dựa vào test đối chiếu đã có trong repo.
- Chưa chạy `docker compose` theo yêu cầu.

## Việc không làm trong QA này

- Không sửa mã, không merge, không push lên `tv2/v2-dot2`.
- Không commit file probe tạm.
