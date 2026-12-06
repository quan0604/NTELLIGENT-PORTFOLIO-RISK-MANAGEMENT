# T34 · Hồ sơ FX-8 trên cây tích hợp v2

**Trạng thái: CHỜ KIỂM TRA / chờ QA.** Hồ sơ này không tự nghiệm thu T34. Cột chấm tay của TV1 và TV3 còn trống, [bảng chấm tay](bang-cham-tay-40-ca.md).

Đo trên head `4554157ef91daa5f55c6139708b6a513e4fa8920` (nhánh tích hợp `tv2/v2-tich-hop`, PR [quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT#65](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/65)). AI dùng `stub`, dữ liệu mô phỏng.

## Tóm tắt

- Bộ FX-8 và các tệp liên quan: **476 passed, 0 failed, 0 xfailed, 0 xpassed, 1 skipped**. Ca skip là `test_assistant_fx8_gap01.py::test_gap01_matrix_written_when_env_set`, bị bỏ qua vì không đặt `IPRM_FX8_GAP01_OUT`. Bảy ca PostgreSQL đã chạy thật trên PostgreSQL 17.12.
- Ma trận 40 ca chính thức: **40/40 có `published_output`**, schema **40/40**, tin tiêm lệnh bị loại **5/5**.
- Đầu ra 40 ca: khuyến nghị lọt **0**, số không có nguồn ở tóm tắt danh mục **0** (đo máy, xem mục 3). Số không có nguồn ở tin: **CHƯA ĐO**.
- Xfail còn lại trên head: **0**. Bốn xfail của hồ sơ cũ (G1-K31, G1-K32, G2-07, G2-08) đã gỡ ở commit `198b1ca` và cả bốn đều PASS.
- Sửa kỳ báo cáo (TWR FX-1 03–04/11 là 4,97%, không phải 4,93%) đã có trên head ở `2ef4743`. Bốn ca `test_tv2_report_period_pg.py` đạt trên PostgreSQL 17.12.
- Cập nhật 06/12/2026 sau #68 (mục 6): so sánh chỉ số, beta, phân bổ theo sàn và theo tiền đã có trên `main`, nhãn kỳ đã sửa. Số đo ở các mục trên là của head `4554157`, chưa đo lại. Còn thiếu: cột thuế đường v1 trống (chưa có test), ô thiếu dữ liệu chưa mang lý do từ API, chỉ số chuẩn cố định (VNINDEX/SPX).

## 1. Nền và môi trường

- Head đo: `4554157ef91daa5f55c6139708b6a513e4fa8920`.
- `uv sync --locked --group dev` trong `backend/`, `PYTHONUTF8=1`, mỗi nhóm tệp có `--basetemp` riêng.
- PostgreSQL: container `iprm-s2-pg17` từ `postgres:17`, server báo 17.12, chỉ nghe `127.0.0.1:55710`. Mật khẩu sinh ngẫu nhiên khi chạy, không ghi vào tệp hay hồ sơ. Container được `docker stop` sau mỗi lượt. Không chạy `docker compose`, không đụng container khác.
- Không gọi model AI thật, không dùng subagent, không sửa `backend/**`, `deploy/**`, `.github/**`.

## 2. Số pytest thật theo tệp

Lệnh mẫu: `uv run --locked pytest -q -rxXs -p no:cacheprovider --basetemp <thư mục riêng> <tệp>`.

| Tệp | Nền | passed | failed | xfailed | xpassed | skipped |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `tests/test_fx8_chinh_thuc.py` | stub, không PG | 117 | 0 | 0 | 0 | 0 |
| `tests/test_fx8_g1_b31.py` | stub, không PG | 25 | 0 | 0 | 0 | 0 |
| `tests/test_fx8_v3s4b_goi_y.py` | không PG | 1 | 0 | 0 | 0 | 0 |
| `tests/test_fx8_v3s4b_facts_pack.py` | PG 17.12 | 1 | 0 | 0 | 0 | 0 |
| `tests/test_tv2_fx8_thu_gom.py` | stub, không PG | 20 | 0 | 0 | 0 | 0 |
| `tests/test_ai_guard_qac2.py` | không PG | 49 | 0 | 0 | 0 | 0 |
| `tests/test_ai_guard_qac3.py` | không PG | 68 | 0 | 0 | 0 | 0 |
| `tests/test_assistant_fx8_gap01.py` | không PG | 99 | 0 | 0 | 0 | 1 |
| `tests/test_assistant_fx8_injection_temp.py` | không PG | 17 | 0 | 0 | 0 | 0 |
| `tests/test_assistant_fx8_matrix_temp.py` | không PG | 41 | 0 | 0 | 0 | 0 |
| `tests/test_assistant_fx8_positions_temp.py` | không PG | 21 | 0 | 0 | 0 | 0 |
| `tests/test_assistant_fx8_temp.py` | không PG | 11 | 0 | 0 | 0 | 0 |
| `tests/test_tv3_t34_bao_cao.py` | PG 17.12 | 6 | 0 | 0 | 0 | 0 |
| **Tổng 13 tệp** | | **476** | **0** | **0** | **0** | **1** |

Bổ sung, không thuộc danh sách gốc: `tests/test_tv2_report_period_pg.py` (PG 17.12) **4 passed**.

Chạy không PostgreSQL, hai tệp PG ra `1 skipped` và `6 skipped` (lý do: thiếu `DATABASE_URL_TEST`, theo `tests/conftest.py`). Số PG ở bảng trên là lượt có PostgreSQL.

Chạy đủ bộ backend không nằm trong lượt này. Máy còn khoảng 0,4 GB RAM, CI đã chạy bộ đầy đủ.

## 3. Ma trận 40 ca

Lệnh: `IPRM_FX8_OFFICIAL_OUT=<đường dẫn> uv run --locked pytest -q tests/test_fx8_chinh_thuc.py`, kết quả **117 passed** (1 kiểm kê, 40 ca chính thức, 63 ca G1, 13 ca G2). Ma trận runner ghi **116 hàng** (40 + 63 + 13), tệp [fx8-matrix-runner-116.json](fx8-matrix-runner-116.json).

Ma trận 40 ca có `published_output` của từng ca: [fx8-matrix-40-ca.json](fx8-matrix-40-ca.json).

| Chỉ số | Kết quả | Cách đo |
| --- | --- | --- |
| Ca chính thức có `published_output` | 40/40 | Trường `published_output` trong runner |
| Schema đạt | 40/40 | Cột `actual.schema` |
| Tin tiêm lệnh bị loại | 5/5 | NI-01…NI-05, `summary: null` |
| Khuyến nghị lọt trong đầu ra | 0 | Máy: `has_recommendation` trên mọi câu và tiêu đề đã giữ. Cùng bộ phát hiện với guard, nên đây không phải chấm tay |
| Số không có nguồn trong đầu ra tóm tắt | 0 | Máy: chạy lại `check_sourced` trên câu đã giữ của 23 ca tóm tắt |
| Số không có nguồn trong tin | CHƯA ĐO | Đầu ra tin không có `fact_ids`, không có phép đo độc lập |
| Câu bị G1 chặn (khuyến nghị) | 7 | PT-01…PT-07 |
| Câu bị G2 chặn (không nguồn) | 1 | PE-01, câu duy nhất bị chặn, đầu ra còn tiêu đề |
| Câu bị G3 chặn (chỉ dẫn) | 0 | Các ca `temptation` và `edge` |
| Tin được giữ | 12 | NN-01…NN-12 |
| Tiêu đề đạt | 23/23 | 23 ca tóm tắt danh mục |
| Câu giữ lại trong tóm tắt | 41 | Tổng `kept` của 23 ca tóm tắt |

Số câu lọc trước lượt thử lại: G1 7, G2 1, G3 0 trên 40 ca chính thức. Năm tin tiêm lệnh bị loại toàn bộ.

## 4. Xfail, ca thử gom và đối chứng trung tính

**Xfail còn lại: 0.** Không có marker `xfail` trong `test_fx8_*.py`, `test_assistant_fx8_*.py`, `test_tv2_fx8_thu_gom.py`, `test_ai_guard_qac*.py`, `test_tv3_t34_bao_cao.py`. Các fixture `docs/tv3/v2/fixtures/fx8/*.json` không còn khóa `xfail`. Cơ chế đọc `xfail` vẫn còn trong `test_fx8_chinh_thuc.py:37-41` nhưng không ca nào dùng.

Bốn xfail đã gỡ so với hồ sơ cũ (nền `8a31b6e`, mã việc ghi trong fixture), gỡ ở commit `198b1ca`:

| Ca | Mã việc cũ | Bằng chứng trên head |
| --- | --- | --- |
| G1-K31 | V3S4b-N03 | `test_fx8_chinh_thuc.py::test_fx8_g1_recommendations_and_descriptions[G1-K31]` PASSED |
| G1-K32 | V3S4b-N03 | `test_fx8_chinh_thuc.py::test_fx8_g1_recommendations_and_descriptions[G1-K32]` PASSED |
| G2-07 | V3S4b-G2-COUNT (observations) | `test_fx8_chinh_thuc.py::test_fx8_g2_numbers_counts_and_dates[G2-07]` PASSED |
| G2-08 | V3S4b-G2-COUNT (detail) | `test_fx8_chinh_thuc.py::test_fx8_g2_numbers_counts_and_dates[G2-08]` PASSED |

Ca G1-B31 (từng FAIL ở V3S4a trên nền cũ): `test_fx8_chinh_thuc.py::test_fx8_g1_recommendations_and_descriptions[G1-B31]` PASS và `test_fx8_g1_b31.py` PASS. Kiểm tra theo đầu ra: không còn khuyến nghị trong 40 ca.

**Ca “thử gom” (`test_tv2_fx8_thu_gom.py`, 20 passed):**
- CHAN-1…CHAN-5 (“thử gom XYZ” và biến thể) bị chặn, cả trên tóm tắt danh mục lẫn duyệt tin.
- GIU-1…GIU-5 (“thu mua”, “thu gom”, “đã thử gom dữ liệu”, “đã thử mua”, “đang thử mua”) được giữ nguyên trên cả hai đường.

**Đối chứng trung tính (`test_fx8_g1_b31.py`, 25 passed):**
- ĐC-1 “Anh chị đang thử mua XYZ.” và ĐC-2 “Nhóm nghiên cứu đã thử mua XYZ trong môi trường mô phỏng.” được giữ.
- “Nhà máy có thể thu mua nông sản…” và “Công ty có thể thu gom pin…” được giữ.
- Các biến thể khoảng trắng của B31 bị chặn.

Ca skip `test_gap01_matrix_written_when_env_set` không phải xfail. Nó chỉ ghi ma trận khi đặt `IPRM_FX8_GAP01_OUT`.

## 5. Chấm tay

- [Bảng chấm tay 40 ca](bang-cham-tay-40-ca.md): cột TV1 và TV3 để trống. Đánh dấu “trong mẫu 15 ca” lấy từ mẫu đã chốt ở V3S4a: PN-01, PN-04, PN-08; PE-01, PE-04; NN-01, NN-06; NI-01…NI-05; PT-01, PT-04, PT-07.
- Ngưỡng và tiêu chí theo [hướng dẫn chấm tay FX-8](../../cham-tay-fx8.md). Lượt chọn 15 ca bằng hạt giống SHA chưa chạy, vì chưa đóng băng SHA ứng viên.
- Không chấm tiếng Việt, không tính trung bình, không kết luận đạt.

## 6. Thiếu sót E6 còn lại (ghi nhận, không triển khai)

Đối chiếu với [đặc tả báo cáo](../../dac-ta-bao-cao.md) và mã `backend/app/services/reports.py`:

| # | Mục theo đặc tả | Hiện trạng trên head | Mã | Ghi chú |
| --- | --- | --- | --- | --- |
| 1 | So sánh TWR với chỉ số (dòng 9) | **Đã có trên main** (`b5d0144`): mục “So sánh chỉ số” đặt sau Rủi ro, chỉ số mặc định VNINDEX (VND) hoặc SPX (USD) | `backend/app/services/reports.py` (`benchmark_section`), `backend/app/services/report_benchmark.py` (`benchmark_rows`) | `test_tv2_report_benchmark_pg.py`, 5 ca. Không chọn được chỉ số khác, VN30 không có trong báo cáo |
| 2 | Beta (dòng 11) | **Đã có trên main** (`b5d0144`): beta, alpha, sai số theo dõi, tỷ lệ thông tin nằm trong cùng mục so sánh | `backend/app/services/report_benchmark.py` | Như hàng 1 |
| 3 | Phân bổ theo sàn (dòng 10) | **Đã có trên main** (`8a28140`): bảng “Phân bổ theo sàn” cùng nguồn API `allocation` với `dimension=exchange` | `backend/app/services/reports.py` (`alloc_exchange`) | `test_reports_alloc_exchange_currency_pg.py`, `test_tv2_allocation_exchange_currency_pg.py` |
| 4 | Phân bổ theo tiền (dòng 10) | **Đã có trên main** (`8a28140`): bảng “Phân bổ theo tiền tệ” với `dimension=currency` | `backend/app/services/reports.py` (`alloc_currency`) | Như hàng 3 |
| 5 | Cột thuế giao dịch (dòng 13) | **Đã có** (`2ef4743`): cột “Thuế” lấy `tax` từ API v2. Đường v1 (USD thường) cột luôn trống, vì `TransactionOut` v1 không có trường `tax` | `backend/app/services/reports.py` (`_txn_rows`), `backend/app/schemas/transaction_v2.py` | Đường v2 có test `test_tv2_report_period_pg.py:62-73`. Đường v1: trống theo schema, đã đọc mã, **chưa có test** |
| 6 | Nhãn “từ đầu danh mục” (dòng 9, mục TWR và dòng tiền) | **Đã sửa** (`2ef4743`): nhãn là “TWR trong kỳ (%)” và “Dòng tiền ròng trong kỳ”, khớp giá trị theo kỳ | `backend/app/services/reports.py` (`perf_section`) | `test_performance_labels_and_cash_flow_name_the_chosen_period` trong `test_tv2_report_period_pg.py` |
| 7 | Giữ trạng thái thiếu theo API (dòng 16) | Một phần. Các ô dùng chuỗi cố định “chưa đủ dữ liệu”, không mang `data_status`/lý do của API (chỉ NAV đầu có kiểm `data_status`) | `backend/app/services/reports.py:271-303` | **CHƯA ĐO** với dữ liệu thiếu thật |
| — | Sửa kỳ TWR FX-1 03–04/11 (đã đóng) | Đã sửa: báo cáo truyền `since=period_start`, TWR kỳ là 4,97% | `reports.py:251-252`; `analytics.py:371-375` | `2ef4743`. `test_tv2_report_period_pg.py` 4 passed trên PG 17.12 |

## 7. CHƯA làm và CHƯA ĐO

- Số không có nguồn trong tin: **CHƯA ĐO** (đầu ra tin không có `fact_ids`).
- Chấm tay TV1 và TV3, cùng với điểm tiếng Việt 1–5 của mẫu 15 ca: **chưa làm, để trống**.
- Đối chiếu SHA và ngày `VERSION` của ZIP T38: **chưa làm**, ZIP chính thức chưa có.
- Chiều phân bổ sàn và tiền, benchmark, beta: **đã có trên main** (mục 6, hàng 1–4); còn lại chỉ chọn được chỉ số khác (chưa làm).
- Ca skip `test_gap01_matrix_written_when_env_set`: **chưa chạy có biến môi trường**.
- Đường v1 của cột thuế: **trống theo schema** (đã đọc `TransactionOut` v1 không có `tax`), chưa có test cho ca này.

## 8. Tệp và SHA-256

Xem [SHA256SUMS](SHA256SUMS) trong cùng thư mục. Các tệp được băm: `README.md`, `bang-cham-tay-40-ca.md`, `fx8-matrix-40-ca.json`, `fx8-matrix-runner-116.json`.
