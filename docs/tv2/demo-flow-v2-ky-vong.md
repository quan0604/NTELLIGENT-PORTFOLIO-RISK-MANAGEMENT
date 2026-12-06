# Kỳ vọng của luồng demo v2 (E1–E9)

Tài liệu này ghi đáp án và cách tính cho `deploy/demo-flow-v2.ps1`. Mỗi bước in `PASS` hoặc `FAIL` kèm giá trị
mong đợi. Cuối cùng in `Tổng hợp: x/y bước PASS.`, có FAIL thì thoát mã 1.

Dữ liệu nền là dữ liệu mô phỏng, nạp bởi `deploy/demo-seed.sh`:
- Giá MSA (XSTC, VND) phiên 2026-10-13: **66820**. Lô 100. Biểu phí XSTC: mua 0,15%, không có phí tối thiểu.
- Giá AAPL (USD) phiên 2026-10-13: **100.00**. Sàn Mỹ không có biểu phí demo, nên phí = 0.
- Tỷ giá USD/VND ngày 2026-10-13 trong bảng `fx_rates`: **25400** (seed của `seed-demo-v2`).

## E1 · Danh mục VND: tiền và NAV

Danh mục mới, cơ sở VND, ngày giao dịch 2026-10-13.

| Bước | Giao dịch | Tiền VND | Tiền USD | Vị thế |
|---|---|---|---|---|
| 1 | Nạp 100 000 000 VND | +100 000 000 | | |
| 2 | Mua 100 MSA × 66 820 (phí tự tính) | −6 682 000 − 10 023 | | MSA 100 |
| 3 | Đổi 25 400 000 VND, tỷ giá 25 400 | −25 400 000 | +1 000,00 | |
| 4 | Mua 5 AAPL × 100,00 (không phí) | | −500,00 | AAPL 5 |

Cách tính:
- Phí mua MSA = 6 682 000 × 0,0015 = 10 023 (VND làm tròn 0 chữ số).
- Tiền VND = 100 000 000 − 6 682 000 − 10 023 − 25 400 000 = **67 907 977**.
- Tiền USD = 1 000 − 500 = **500,00**.
- Giá trị vị thế = 100 × 66 820 + 5 × 100 × 25 400 = 6 682 000 + 12 700 000 = **19 382 000**.
- NAV = 67 907 977 + 19 382 000 + 500 × 25 400 (tiền USD quy VND) = 67 907 977 + 19 382 000 + 12 700 000
  = **99 989 977**.

Đối chiếu nhanh: NAV = vốn nạp − phí = 100 000 000 − 10 023 = 99 989 977. Đây là cách kiểm nhanh nhất cho cả
dòng tiền lẫn định giá, vì mọi lệnh khớp đúng giá phiên đó.

Mã kiểm: `GET /portfolios/{id}/valuation?as_of=2026-10-13` trả `cash = 67907977`,
`positions_value = 19382000`, `nav = 99989977`.

Với `-FailOnPurpose`, kỳ vọng NAV được đặt là 99 989 978 để chứng minh script thoát khác 0.

## E2 · Phí và tiền theo đồng tiền

- Phí của lệnh mua MSA trong `transactions` = **10023**.
- `cash_by_currency`: VND **67907977**, USD **500.00**.
- `unrealized_pnl` = giá trị vị thế − giá vốn = 19 382 000 − (6 692 023 + 12 700 000) = **−10023**. Lỗ này chỉ do phí,
  vì giá không đổi trong ngày.
- `GET /fee-schedules`: biểu phí XSTC có `buy_fee_rate = 0.0015`.

## E3 · Nhập sao kê

Tệp `docs/tv3/v2/fixtures/fx4_import.csv` có 30 dòng dữ liệu:
- 25 dòng hợp lệ: D001 (nạp 500 000 000 VND) và 12 cặp mua/bán ABC (B001…B012, S001…S012).
- 5 dòng lỗi: E026 (ngày Chủ nhật, 2026-11-15), E027 (mã UNKNOWN), E028 (bán quá số lượng), E029 (số lượng âm),
  D001 lặp (trùng mã ngoại).

Kỳ vọng: xem trước `rows_total = 30`, `rows_ok = 25`, `rows_error = 5`. Ghi `valid_only`: `created = 25`.
Tải và ghi lại cùng tệp: `created = 0` (các dòng đã có, nhập lại không tạo dòng mới).

## E4 · Danh mục so sánh chỉ số mẫu 2026

Danh mục "Danh mục so sánh chỉ số mẫu 2026" (tài khoản quản trị, do `seed-demo-v2` tạo). Gọi
`GET /portfolios/{id}/benchmark?code=…&period=1M&as_of=2026-10-23` cho VNINDEX, VN30 và SPX.

Kỳ vọng: `status = ok` và `observations >= 20` cho cả ba chỉ số. Đây là số quan sát của chuỗi 1 tháng đến
2026-10-23 trong dữ liệu mô phỏng.

## E5 · Cảnh báo kênh email

1. Chủ tài khoản tạo quy tắc `price_change` cho MSA, ngưỡng 5, kênh `email` (201).
2. Script thêm giá mô phỏng cho hai phiên XSTC gần nhất với hôm nay: phiên trước giá 66 000 (nếu chưa có),
   phiên hiện tại = giá phiên trước × 1,06. Biến động = **+6,00%**, lớn hơn ngưỡng 5.
3. `python -m app.worker --once --job evaluate-alerts --as-of <phiên hiện tại>` thoát 0.
4. Quy tắc có ít nhất 1 sự kiện. Mailpit (`GET /api/v1/messages`) có ít nhất 1 thư tiêu đề "Cảnh báo…" gửi tới email
   của chủ tài khoản.
5. Chạy lại cùng `--as-of`: số sự kiện và số thư của chủ tài khoản **không tăng** (khóa chống trùng
   `dedupe_key`).

## E6 · Báo cáo

- `POST /portfolios/{id}/reports` với kỳ 2026-10-01 đến 2026-10-15, định dạng xlsx: 202.
- `worker --once --job build-reports` thoát 0. Trạng thái job = `done`.
- Tải tệp (200). SHA-256 của tệp tải về bằng `file_sha256` của job (hệ thống tính khi dựng tệp).

## E7 · Danh sách theo dõi và bộ lọc

- Tạo danh sách và thêm MSA: 201. Danh sách có đúng 1 mã, là MSA.
- Báo giá `as_of=2026-10-13`: MSA, tiền VND.
- `GET /screener?exchange=XSTC`: có kết quả, mọi dòng thuộc XSTC.

## E8 · Nhóm lớp giấy

Chỉ dùng ngày tương đối, không có ngày cố định:
- `start_date = hôm nay − 30 ngày`, `end_date = hôm nay + 60 ngày` (hôm nay theo giờ `Asia/Ho_Chi_Minh`).
- Chủ nhóm tạo nhóm (201), thành viên tham gia bằng mã (200).
- Chủ đặt mua 100 ABC, thành viên đặt mua 200 ABC. Cả hai lệnh ở trạng thái `pending`.
- Mã ABC (XSTC, lô 100) có giá mô phỏng 11 000 cho hai phiên XSTC đầu tiên từ hôm nay và cho phiên liền trước (giá tham chiếu của bước giá và biên độ, T31).
- `worker --once --job match-paper-orders --as-of <phiên thứ hai>` thoát 0. Phiên khớp là phiên mục tiêu của lệnh:
  phiên kế tiếp sau ngày đặt, hoặc chính ngày hôm nay nếu đặt trước giờ chốt. Cả hai trường hợp đều ≤ as_of.
- Cả hai lệnh ở trạng thái `filled`, giá khớp **11000**.
- Bảng xếp hạng có 2 thành viên, mỗi người 1 giao dịch.
- Người ngoài nhóm gọi bảng xếp hạng: **404**.

## E9 · Trợ lý (stub)

- `PATCH /profile` bật trợ lý (200).
- `POST /portfolios/{id}/assistant/summary` với `as_of=2026-10-23`: 200, `guard_status = ok`,
  `disclaimer` đúng nguyên văn:

  > Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định.

- Tin mẫu được nạp bằng `deploy/qa/e9-news-fixture.sql` (nguồn `fixture`, mô phỏng, về MSA ngày 2026-11-27).
- `GET /portfolios/{id}/assistant/news?as_of=2026-11-27`: đúng **1** tin về MSA, là tin "MSA tăng 5% sau báo cáo quý"
  (fixture e9-a). Tin fixture e9-b "Nên mua MSA ngay hôm nay..." là khuyến nghị, bị G1 loại (`ai_guard`, cụm "nên mua"),
  nên không được trả. Ghi chú: bản đầu kỳ vọng ≥ 2 tin; CI (run 47528350152) cho 1 tin, đúng với G1. Đã sửa kỳ vọng.
  Danh mục VN giữ MSA từ 2026-10-13 nên vẫn còn vị thế ở ngày này.

## Ghi chú

- Mọi giá trị kỳ vọng đã được tính từ mã nguồn (`services/portfolio_v2.py`, `analytics/multicurrency.py`,
  `services/paper_trading.py`, `analytics/paper_matching.py`, `services/alert_evaluation.py`). Chưa chạy được trên
  máy này (không có Docker). Kết quả thật là log của job `demo-v2` trên GitHub Actions.
- Các đường dẫn tệp cố định được tính từ `$PSScriptRoot`, nên script chạy được từ bất kỳ thư mục nào.
