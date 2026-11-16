# Bàn giao T06 · Danh mục mã và nhập giá lịch sử

| Mục | Chi tiết |
|---|---|
| Task | T06 · TV3 · `tv3/t06-du-lieu-gia-lich-su` |
| Trạng thái | **Chờ review**. Đây là bàn giao Implement, chưa phải QA hoặc nghiệm thu T06. |
| Cơ sở ERD | T02 `tv2/t02-kien-truc-api`, SHA `0d4c9dd5df7af779318e85e6405bcff4dffbb46a`. Khóa logic `price_history` là `(asset_id, session_date)`; T06 nhận dạng đầu vào bằng `(symbol, session_date)` rồi lớp lưu trữ sẽ ánh xạ mã sang `asset_id`. |
| Quy ước phiên | T03, SHA `13b3649406ba78f15d279033492b07e85af0f733`: ngày giá theo phiên XNYS; ngày ngoài phiên không được nhập. |
| Phạm vi | Danh mục demo, giá CSV mô phỏng, bộ nhập kiểm thử độc lập và hướng dẫn TV2. Không tạo model/migration/API hoặc adapter PostgreSQL. |

## Danh mục và nguồn dữ liệu

Danh mục nằm trong [`asset_catalog.json`](../../backend/app/market_data/data/asset_catalog.json). Ngành của cổ phiếu theo nhóm `Information Technology`; ETF thị trường rộng dùng nhãn demo `Broad Market`; ETF vàng dùng `Gold`. Hai nhãn ETF là nhóm trình bày của đồ án, không phải mã ngành GICS.

| Mã | Loại | Ngành/nhóm | Tiền | Sàn ghi trong danh mục |
|---|---|---|---|---|
| AAPL | `stock` | Information Technology | USD | NASDAQ |
| MSFT | `stock` | Information Technology | USD | NASDAQ |
| SPY | `etf` | Broad Market | USD | NYSE Arca |
| GLD | `gold_etf` | Gold | USD | NYSE Arca |

Bộ [`price_history_demo.csv`](../../backend/app/market_data/data/price_history_demo.csv) có 20 giá mô phỏng: 4 mã × 5 phiên từ **2026-10-13 đến 2026-10-19**. Từng dòng dùng `source=fixture`; lệnh nhập nhận `is_simulated=True`. Giá trong bộ này là số giả lập để kiểm chứng importer, không phải giá giao dịch, không đại diện lợi suất và không lấy từ nhà cung cấp. Do không có giá thực, rà soát điều chỉnh chia tách được ghi `not_applicable`; trước khi nhập giá thực cần ghi nhà cung cấp cùng phạm vi ngày đã rà soát chia tách.

Lịch demo XNYS giới hạn trong cùng khoảng ngày và được lưu ở [`xnys_calendar_demo.json`](../../backend/app/market_data/data/xnys_calendar_demo.json), đối chiếu [lịch giao dịch NYSE 2026](https://www.nyse.com/publicdocs/nyse/ICE_NYSE_2026_Yearly_Trading_Calendar.pdf). Importer yêu cầu lịch phiên được truyền vào; ngày ngoài phạm vi lịch trả `calendar_out_of_coverage`, còn ngày cuối tuần trong phạm vi trả `not_xnys_session`. Muốn nhập ngày khác phải cung cấp lịch XNYS có phạm vi phù hợp.

## Bộ nhập và hợp đồng dữ liệu

Module nằm tại [`backend/app/market_data/`](../../backend/app/market_data/README.md). CSV bắt buộc đúng bốn cột `symbol`, `session_date`, `close`, `source`. Mã được chuẩn hóa chữ hoa và phải có trong danh mục. Ngày phải đúng `YYYY-MM-DD` và là phiên thuộc lịch XNYS đã truyền vào. Giá được đọc trực tiếp bằng `Decimal`, phải hữu hạn và lớn hơn 0. `source` nhận `csv`, `twelvedata` hoặc `fixture`; dòng `fixture` bắt buộc bật `is_simulated=True`.

Lỗi dòng có `line_number`, `symbol`, `session_date`, mã lỗi và mô tả. Danh sách `missing_prices` dùng cặp mã/ngày kỳ vọng nhưng không có dòng giá hợp lệ. CSV có khóa trùng trong cùng một lần nạp sẽ trả lỗi `duplicate_price_key`. Importer trả các dòng hợp lệ qua `PriceHistoryRepository`; mỗi kho lưu trữ cần upsert theo mã và ngày phiên.

## Cách tái hiện và kết quả kỳ vọng

Chạy từ `backend/`:

```powershell
uv run --locked pytest tests/test_market_data_importer.py
```

Các ca dùng catalog, lịch XNYS và kho trong bộ kiểm thử:

| Đầu vào | Lượt nhập / kết quả kỳ vọng | Kết quả thực tế |
|---|---|---|
| `price_history_demo.csv` | Lần 1 vào kho rỗng: 20 insert, 0 update, tổng 20. | **PASS** — 20 insert; không lỗi dòng/giá thiếu; mọi bản ghi `source=fixture`, `is_simulated=True`. |
| Cùng `price_history_demo.csv` lần nữa | 0 insert, 0 update, 20 unchanged; tổng vẫn 20. | **PASS** — 20 unchanged; số khóa `(symbol, session_date)` vẫn 20. |
| `price_history_demo_corrected.csv` | 0 insert, 1 update, 19 unchanged; tổng vẫn 20. | **PASS** — một update tại `(AAPL, 2026-10-14)`, giá từ **102.00** lên **102.50 USD**; tổng vẫn 20. |
| `price_history_demo_invalid_rows.csv` | 0 dòng hợp lệ; 6 lỗi dòng có mã và ngày phiên. Coverage của ca giá sai gồm bốn cặp giá có mã trong danh mục. | **PASS** — `NaN`/`Infinity` → `non_finite_close`; 0/−1 → `non_positive_close`; `ZZZ/2026-10-14` → `unknown_symbol`; `AAPL/2026-10-17` → `not_xnys_session`. `missing_prices` gồm đúng AAPL/10-14, MSFT/10-15, SPY/10-16, GLD/10-19. |
| `price_history_demo_missing_session.csv` | 19 dòng hợp lệ; một cặp thiếu. | **PASS** — 19 insert; `missing_prices=[(GLD, 2026-10-15)]`, không lỗi dòng khác. |
| CSV lặp `(AAPL, 2026-10-13)` hai lần | Dòng đầu được giữ; dòng lặp báo `duplicate_price_key` kèm mã/ngày. | **PASS** — giữ một giá cho khóa trong tệp và báo lỗi đúng mã/ngày ở dòng trùng. |

Đối chiếu số bản ghi lặp/cập nhật hiện chạy trên kho trong bộ kiểm thử, không phải PostgreSQL. Trạng thái lớp lưu trữ: **chờ TV2** cung cấp model/migration `assets` và `price_history`, ràng buộc UNIQUE `(asset_id, session_date)`, cách ánh xạ symbol→asset_id, giao dịch upsert/rollback, và cách ghi `price_sync_runs` (số insert/update/reject, trạng thái, missing). Trong ERD T02 hiện có mô tả schema; branch T02 không có lớp lưu trữ giá để chạy tích hợp thật. Vì vậy bằng chứng hiện tại chỉ xác nhận bộ nhập và hợp đồng kho, chưa xác nhận ghi DB.

## Kiểm thử và điểm dừng

Kết quả được tách riêng:

- **Kiểm thử nền TV2:** `uv run --locked pytest tests/test_health.py -q` từ `backend/` — **1 passed**.
- **Kiểm chứng importer:** `uv run --locked pytest tests/test_market_data_importer.py -q` — **5 passed**; kiểm tra nhập đủ bộ, nhập lại, sửa giá, lỗi mã/ngày/giá, giá thiếu, lịch ngoài phạm vi và khóa trùng.
- **Lệnh tổng theo yêu cầu:** `uv run --locked pytest` từ `backend/` — **6 passed** (1 health + 5 importer).
- `git diff --check` — đạt; 20 dòng CSV demo có giá Decimal hữu hạn dương, nguồn `fixture`, cờ dataset `is_simulated=true`.

Giữ T06 ở trạng thái **Chờ review/QA**; Decision Owner giao TV2 `QA TESTER` trên SHA được đẩy. Nghiệm thu T06 vẫn cần xác nhận T02 và kết quả QA T06. T12 chưa bắt đầu từ bàn giao này.
