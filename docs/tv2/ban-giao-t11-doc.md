# Bàn giao T11 — sửa mô tả `as_of` cho khớp hành vi

Nền: `9b8afa14d8bc89b36a949252e50c807e94f9480e`, nhánh `tv2/t11-api-phan-tich`. Lượt này chỉ sửa chữ trong tài liệu dưới `docs/`; không đổi hành vi, mã lỗi, schema, ví dụ nhúng hay JSON mẫu.

Đối chiếu hành vi: `backend/app/services/analytics.py` (`resolve_as_of`) và `backend/tests/test_analytics_t11_params_pg.py` (chỉ đọc, không sửa).

## 1. Hành vi được mô tả

1. `as_of` bỏ trống: dùng `latest_session_date` của `/prices/status`. Kho chưa có dữ liệu giá thì dùng phiên XNYS gần nhất không sau hôm nay theo giờ New York.
2. `as_of` tường minh là phiên XNYS: giữ đúng ngày đó, kể cả khi kho chưa có giá của một phần hay toàn bộ mã. Định giá, hiệu suất và phân bổ trả `data_status = missing_prices` và liệt kê từng cặp (mã, ngày) thiếu; không lùi sang phiên khác.
3. `as_of` tường minh không phải phiên XNYS (cuối tuần, ngày lễ): lùi về phiên XNYS gần nhất trước đó; phản hồi ghi `as_of` là phiên đã dùng.
4. Giữ nguyên các lỗi 422: `in_future`, `out_of_range`, `invalid_format`.
5. `/holdings` không đổi: `as_of` là ngày dương lịch.

## 2. Bảng trước/sau

| Tệp | Dòng nền → dòng mới | Câu cũ | Câu mới | Đối chiếu |
|---|---|---|---|---|
| `docs/hop-dong/openapi.yaml` | 944 → 944 | Khác với `/valuation`: ở đó `as_of` là phiên ~~có giá~~, và tiền ghi ngày nghỉ được tính vào phiên XNYS kế tiếp. | Khác với `/valuation`: ở đó `as_of` là phiên XNYS (xem `AsOf`), và tiền ghi ngày nghỉ được tính vào phiên XNYS kế tiếp. | Quy tắc 2-3: ngày dùng là phiên XNYS. |
| `docs/hop-dong/openapi.yaml` | 1713 → 1713 | ``Đây cũng là mặc định của `as_of` (xem `AsOf`).`` | ``Đây cũng là mặc định của `as_of` khi `as_of` bỏ trống (xem `AsOf`).`` | Quy tắc 1: `latest_session_date` chỉ là mặc định khi bỏ trống. |
| `docs/hop-dong/openapi.yaml` | 2147 → 2147, 2150 | ``Bỏ qua thì dùng `latest_session_date` của `/prices/status`, tức phiên mới nhất (xem `/prices/status`). Phiên đó có thể là hôm nay nếu hôm nay là phiên XNYS và đã có giá. Kho chưa có giá thì dùng phiên XNYS gần nhất không sau hôm nay theo giờ New York.`` | ``**Bỏ trống:** dùng `latest_session_date` của `/prices/status`, tức phiên mới nhất trong kho đã có dữ liệu giá. Phiên đó có thể là hôm nay nếu hôm nay là phiên XNYS và kho đã có giá của hôm nay. Kho chưa có dữ liệu giá thì dùng phiên XNYS gần nhất không sau hôm nay theo giờ New York.`` | Quy tắc 1. Chỉ nói phiên mới nhất "có giá" cho nhánh bỏ trống; hai nhánh tường minh ở hai dòng dưới. |
| `docs/hop-dong/openapi.yaml` | 2147 → 2157 | Chỉ `/holdings` dùng ngày dương lịch (`HoldingsAsOf`). Tham số này của phân tích khác `HoldingsAsOf` của `/holdings`: phân tích **luôn** dùng phiên XNYS ~~có giá~~, không dùng ngày dương lịch. | Khác `HoldingsAsOf` của `/holdings`: `/holdings` nhận ngày dương lịch bất kỳ, còn tham số này chỉ dùng phiên XNYS. | Bỏ mệnh đề sai; giữ điểm khác với `/holdings`. |
| `docs/hop-dong/openapi.yaml` | 2150 → 2152 | ``Ngày không phải phiên XNYS (cuối tuần, ngày lễ) được **lùi về phiên XNYS gần nhất trước đó**. Phản hồi ghi `as_of` là phiên đã dùng, không phải ngày đã gửi.`` | ``**Ngày tường minh không phải phiên XNYS** (cuối tuần, ngày lễ): **lùi về phiên XNYS gần nhất trước đó**. Phản hồi ghi `as_of` là phiên đã dùng, không phải ngày đã gửi.`` | Quy tắc 3. Thêm chữ "tường minh" để không đọc thành lùi cả khi ngày đã là phiên. |
| `docs/hop-dong/openapi.yaml` | 2147 (khối) → 2151 | (chưa có) | ``**Ngày tường minh là phiên XNYS:** giữ đúng ngày đó, kể cả khi kho chưa có giá của một phần hay toàn bộ mã đang nắm giữ. Khi đó định giá, hiệu suất và phân bổ trả `data_status` là `missing_prices` và liệt kê từng cặp (mã, ngày) thiếu; không lùi sang phiên khác.`` | Quy tắc 2, trước đây hợp đồng không nói. |
| `docs/hop-dong/openapi.yaml` | 2152 → 2154 | ``Ngày trước `2015-01-01` trả 422 `out_of_range`.`` | ``Ngày trước `2015-01-01`, hoặc không có phiên XNYS nào để lùi, trả 422 `out_of_range`.`` | Giữ mã lỗi; thêm nhánh không có phiên nào để lùi (cùng mã lỗi trong `resolve_as_of`). |
| `docs/hop-dong/openapi.yaml` | 2168 → 2172 | ... còn các thao tác phân tích (định giá, hiệu suất, phân bổ) dùng phiên XNYS ~~có giá~~ (xem `AsOf`). | ... còn các thao tác phân tích (định giá, hiệu suất, phân bổ) dùng phiên XNYS (xem `AsOf`). | Bỏ chữ "có giá" ở phần mô tả `HoldingsAsOf`. |
| `docs/tv2/architecture.md` | 135 → 135 | Khác với `/valuation`, nơi `as_of` là phiên ~~có giá~~ và tiền ngày nghỉ được tính vào phiên XNYS kế tiếp. | Khác với `/valuation`, nơi `as_of` là phiên XNYS (xem `AsOf`) và tiền ngày nghỉ được tính vào phiên XNYS kế tiếp. | Cùng nội dung với mô tả `/holdings` trong hợp đồng. |
| `docs/tv2/ban-giao-t11-1.md` | 53 → 53 | `` `as_of` mặc định là phiên có giá mới nhất trong kho. Kho trống thì là phiên XNYS gần nhất không sau hôm nay theo New York. `as_of` rơi vào cuối tuần hoặc ngày nghỉ thì lùi về phiên làm việc trước đó. Ngày tường minh là phiên XNYS nhưng kho chưa có giá của mã đang nắm giữ thì vẫn giữ ngày đó: khi hôm nay là phiên `2026-10-15` mà kho mới có giá `2026-10-14`, `as_of=2026-10-15` trả `as_of` là `2026-10-15` và `data_status` là `missing_prices`, không lùi về `2026-10-14`. `` | Sửa "phiên của hôm nay" thành "phiên XNYS gần nhất không sau hôm nay", đối chiếu `resolve_as_of` ở `backend/app/services/analytics.py`. Câu về ngày tường minh nằm trong cùng đoạn, sau câu về cuối tuần. | Quy tắc 2. Ngày và số lấy từ `test_today_without_price_keeps_latest_priced_default_and_explicit_today` (`2026-10-15`, giá `2026-10-14`, `missing_prices`). |
| `docs/tv2/thu-api-t11.md` | 119 → 119 | ``Không gửi `as_of` thì định giá lấy phiên có giá mới nhất (`19/10` với dữ liệu mẫu). Gửi `as_of=2026-10-17` (thứ Bảy) thì lùi về `16/10`, không báo lỗi.`` | Thêm sau câu cũ: ``Gửi `as_of` đúng một phiên XNYS nhưng phiên đó chưa có giá của mã đang nắm giữ thì máy chủ vẫn giữ ngày đó và trả `data_status = missing_prices` kèm danh sách cặp (mã, ngày) thiếu, không lùi sang phiên khác.`` | Quy tắc 2; không thêm ví dụ số vì kịch bản mẫu không có ca này. |

Ví dụ `as_of=2026-10-17` (thứ Bảy) dùng phiên `2026-10-16` được giữ nguyên. Không sửa `examples` trong `openapi.yaml`, không sửa `docs/hop-dong/mau/*.json`, không sửa `docs/hop-dong/kiem_tra_mau.py`.

## 3. Kết quả các lệnh kiểm

Đo trên cây làm việc; cây này là nội dung của commit. Lệnh đối chiếu nền dùng `9b8afa14d8bc89b36a949252e50c807e94f9480e`.

| Lệnh | Kết quả |
|---|---|
| `uv sync --locked --group dev` (từ `backend/`) | thoát 0, 58 gói đã kiểm |
| `uv run --locked --with pyyaml --with openapi-spec-validator --with jsonschema python ../docs/hop-dong/kiem_tra_mau.py` | thoát 0; `24 thao tác, 145 ví dụ nhúng, 82 ví dụ trong mau/, 21 endpoint implemented.` và `Hợp đồng và JSON mẫu khớp nhau.` |
| `git diff 9b8afa1 -- . ':!docs'` | 0 dòng |
| `git diff --name-only 9b8afa1 \| grep -v '^docs/'` | rỗng |
| `git grep -n -E "<bốn mẫu câu sai nêu ở đầu phiếu>" 9b8afa1 -- docs` | 4 dòng: `openapi.yaml` 944, 2147, 2168 và `docs/tv2/architecture.md` 135 |
| Cùng lệnh trên cây mới (không truyền SHA) | 0 dòng, thoát 1 (không khớp) |
| Lọc dòng thêm theo ba mẫu nhãn quyết định nội bộ của phiếu | rỗng |
| `git diff --stat` | 5 tệp `docs/`, 109 dòng thêm, 9 dòng bớt |

Kiểm mô tả `AsOf` bằng `pyyaml`, đọc `components.parameters.AsOf.description`:

| Cụm | Số lần |
|---|---|
| `latest_session_date` | 1 |
| `phiên XNYS gần nhất trước đó` | 1 |
| `missing_prices` | 1 |
| `in_future` | 1 |
| `out_of_range` | 1 |
| `invalid_format` | 1 |
| `phiên có giá` (không được có, dưới dạng quy tắc lùi ngày) | 0 |

## 4. Rà toàn cây `docs/` ở nền

Lệnh: `git grep -n -i -E "phiên (xnys )?(mới nhất |gần nhất )?có giá|luôn dùng|có giá mới nhất" 9b8afa14d8bc89b36a949252e50c807e94f9480e -- docs` — 14 dòng khớp.

| Vị trí | Đoạn khớp (rút gọn) | Xếp loại | Lý do |
|---|---|---|---|
| `docs/hop-dong/openapi.yaml` 944 | `as_of` là phiên ~~có giá~~ | đã sửa | Mô tả sai `/valuation`; nay là phiên XNYS. |
| `docs/hop-dong/openapi.yaml` 1713 | phiên có giá mới nhất | đã sửa | Thêm điều kiện `as_of` bỏ trống. |
| `docs/hop-dong/openapi.yaml` 1983 | phiên đã có giá mới nhất của từng mã | đúng, giữ | Mô tả `start` mặc định của đồng bộ giá, không phải `as_of` phân tích. |
| `docs/hop-dong/openapi.yaml` 2147 | phân tích **luôn** dùng phiên XNYS ~~có giá~~ | đã sửa | Câu sai trung tâm của lượt này; thay bằng bốn quy tắc. |
| `docs/hop-dong/openapi.yaml` 2168 | dùng phiên XNYS ~~có giá~~ | đã sửa | Bỏ "có giá" ở mô tả `HoldingsAsOf`. |
| `docs/hop-dong/openapi.yaml` 3518 | phiên có giá mới nhất trong `price_history` | đúng, giữ | Định nghĩa schema `latest_session_date`; đúng hành vi. |
| `docs/hop-dong/mau/dinh-gia.json` 1068 | phiên đã có giá mới nhất của mã | đúng, giữ | Ghi chú khoảng đồng bộ giá; ngoài phạm vi sửa JSON mẫu. |
| `docs/tv2/architecture.md` 135 | `as_of` là phiên ~~có giá~~ | đã sửa | Cùng nội dung với mô tả `/holdings` trong hợp đồng. |
| `docs/tv2/architecture.md` 182 | phiên đã có giá mới nhất của mã | đúng, giữ | Khoảng đồng bộ giá mặc định, không phải `as_of`. |
| `docs/tv2/ban-giao-t11-1.md` 22 | phiên có giá mới nhất | đúng, giữ | Mô tả hàm đọc `price_history` trong `prices.py`; đúng. |
| `docs/tv2/ban-giao-t11-1.md` 53 | phiên có giá mới nhất | đã sửa (thêm câu) | Vế mặc định đúng; thêm quy tắc 2 về ngày tường minh. |
| `docs/tv2/ban-giao-t11-1.md` 67 | phiên có giá mới nhất | đúng, giữ | Định nghĩa `latest_session_date` của `/prices/status`; đúng. |
| `docs/tv2/ban-giao-t11-1.md` 233 | phiên có giá mới nhất | đúng, giữ | Bản trích `/openapi.json` tại một SHA cũ, là mô tả runtime do backend công bố; backend không đổi trong lượt này nên bản trích vẫn đúng. |
| `docs/tv2/ban-giao-t11-2.md` 43 | phiên có giá mới nhất của mã | đúng, giữ | Khoảng đồng bộ giá mặc định, không phải `as_of`. |
| `docs/tv2/thu-api-t11.md` 119 | phiên có giá mới nhất | đã sửa (thêm câu) | Vế mặc định đúng; thêm quy tắc 2 về ngày tường minh. |

## 5. Câu khác đã rà nhưng không cần sửa

- `docs/hop-dong/openapi.yaml` 999-1000 (`/valuation`): "Định giá tại `as_of` (sau khi lùi về phiên, xem `AsOf`)… dùng giá đóng cửa đúng phiên `as_of`." Không nói lùi sang phiên có giá; phần thiếu giá đã nêu `missing_prices` ở dòng 1002-1004. Đúng, giữ.
- `docs/hop-dong/openapi.yaml` 1203, 1324-1325: `baseline` là phiên XNYS liền trước `as_of`. Đúng, giữ.
- `docs/hop-dong/openapi.yaml` 1714, 3526: định nghĩa `expected_session_date`. Đúng, giữ.
- `docs/tv2/architecture.md` 163: chỉ nói trường hợp `as_of` không phải phiên XNYS thì lùi; không trái hành vi. Đúng, giữ.
- `docs/tv2/ban-giao-t11-1.md` 67, `docs/tv2/ban-giao-t11-2.md` 43, `docs/hop-dong/openapi.yaml` 1983: mô tả khoảng đồng bộ giá, không phải `as_of` phân tích. Đúng, giữ.
- `docs/hop-dong/mau/*.json`: ngoài phạm vi sửa của lượt này.

## 6. Chưa tự kiểm và điểm mở

- Không chạy `pytest` và không dựng PostgreSQL: lượt này không đổi mã. Các số về hành vi lấy từ test có sẵn ở nền.
- Chưa gọi lại các thao tác HTTP thật; kết quả dựa trên mã và test ở nền.
- Đã xử lý: `docs/tv2/ban-giao-t11-1.md` dòng 53 đã sửa thành "phiên XNYS gần nhất không sau hôm nay theo New York" và có thêm câu về ngày tường minh (xem hàng `ban-giao-t11-1.md` ở bảng trên). Cụm "phiên của hôm nay" không còn trong dòng đó.
- Điểm mở (ngoài phạm vi): mô tả `/valuation` (dòng 999-1000) có thể nêu rõ hơn ca `as_of` là phiên XNYS nhưng thiếu giá; hiện đã có ở dòng 1002-1004 nên không cần.
