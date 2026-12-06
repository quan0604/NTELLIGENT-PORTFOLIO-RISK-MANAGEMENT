# T39 backend · đợt 1 (FX-1…FX-7)

Bộ hàng đối chiếu sinh bằng `docs/tv3/v2/xuat_hang_t39.py` và `docs/tv3/v2/doi_chieu_t39.py --backend`. Không ghi đè hồ sơ cũ `../t39-backend/`.

## Nguồn và môi trường

- Bản dựng: `35d153b7c27a4ec92ff1cf3b7ec893d7a2660fa1` (main sau PR #66). Gói ứng viên là `git archive` của SHA đó, SHA-256 gói `663222c05eb629eb9f81d29b3550109136e4c95934159c5c7ae2619d71158fe1`. Gói không nằm trong repo; tái tạo bằng `git archive --format=zip <SHA>`.
- PostgreSQL 17 tạm (container riêng, `127.0.0.1`), mỗi ca dựng một schema bằng migration thật rồi xóa. Container đã dừng khi xong.
- Kỳ vọng: `fixtures/answers_v2.json` (không sửa). Fixture và `backend/` không đổi.
- Mã băm: tính trên nội dung LF như lưu trong Git (`hang-doi-chieu.json`, `doi-chieu-t39.json`, `manifest-t39.json`).

## Số liệu

| Mục | Số hàng |
|---|---|
| Tổng hàng | 385 |
| Đạt cả engine và API | 92 |
| Lệch | 1 |
| Chưa đo | 292 |

- Engine: 348 đạt, 0 lệch, 37 chưa đo.
- API: 119 đạt, 1 lệch, 265 chưa đo.
- UI: cho TV1, không đo ở đây.

**Hàng lệch (1):** `FX-4 valid_sample[2].quantity`. Đáp án ghi 0 (số dư sau khi bán hết 100 cổ phiếu ABC), API trả 100 (số lượng của chính dòng bán). Hai trường có nghĩa khác nhau. Ghi nguyên trạng, không sửa đáp án.

**Chưa đo, gom theo lý do:**

- 156 hàng API: lớp API chưa dựng trong lượt này. FX-5 (44 hàng, `getBenchmarkAnalytics` cần chuỗi NAV danh mục khớp fixture) và FX-6 (112 hàng, lệnh giấy qua HTTP và khớp lệnh chưa dựng).
- 81 hàng API FX-7: 78 hàng vì `alert_events` và tóm tắt chỉ lưu sự kiện đã kích hoạt và số đếm theo lý do (không có bản ghi từng sự kiện bị chặn hoặc không kích hoạt); 3 hàng vì `observed_value` chỉ lưu số (giá trị văn bản hoặc bool không đối chiếu được).
- 8 hàng API FX-4: `errors[]` không có `external_id` (5); số dư lũy kế theo dòng không có trong mẫu (3).
- 36 hàng engine FX-4: kiểm dòng sao kê chạy trong `services.imports._validate`, cần lịch phiên, tài sản và số dư trong DB. Đo qua API, không có engine thuần.
- 20 ô cũ vẫn `chua_do` vì API không trả trường đó:
  - FX-1: gross và net theo lệnh, tiền giải phóng, lãi đã thực hiện theo lệnh (5). Trường `amount` của buy/sell là null.
  - FX-2: trạng thái sau cổ tức trước lệnh bán cùng ngày 11-04 (5); gross, net, lãi đã thực hiện, giá vốn giải phóng theo lệnh (4).
  - FX-3: TWR API chỉ trả phần trăm làm tròn hai chữ số (1); tuổi tỷ giá và ngày tỷ giá không có trong valuation/holdings (4).
  - FX-3 `calendar_primary` (1): API có `calendar=primary&primary_exchange`, nhưng chưa dựng dữ liệu lịch sàn như test T25 trong lượt này.

## Cái đã làm khác so với hồ sơ cũ

- FX-4 đo qua API: xem trước (30/25/5), commit, nạp lại (`reimport_new` 0), tiền cuối, số dư ABC sau khi bán hết, và mẫu dòng.
- FX-5, FX-6 đo engine: `compute_metrics`/`_format_metrics`, `match`, `nav_series`, `performance`, `rank` và `cutoff_rule` trên fixture.
- FX-7 đo engine (`evaluate`) và tầng dịch vụ trên PG (`evaluate_alerts` với feed mô phỏng của fixture, không qua HTTP).

## Lệnh đã chạy

- `uv sync --locked --group dev` trong `backend/`.
- `uv run python ../docs/tv3/v2/xuat_hang_t39.py --package GOI.zip --sha 35d153b7… --out hang-doi-chieu.json` với `DATABASE_URL_TEST` trỏ tới container tạm.
- `doi_chieu_t39.py --rows … --package GOI.zip --sha 35d153b7… --out . --backend`.

## Chưa làm

- API FX-5 (`getBenchmarkAnalytics`) và API FX-6 (lệnh giấy qua HTTP, khớp lệnh) chưa dựng.
- Engine FX-4 thuần chưa tách khỏi DB.
- Dữ liệu lịch sàn cho `calendar_primary` chưa dựng.
- Không chạy bộ pytest đầy đủ (giới hạn RAM).
