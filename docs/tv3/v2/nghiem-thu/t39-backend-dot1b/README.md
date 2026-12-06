# T39 backend · đợt 1b (API FX-5, FX-6, FX-4 engine)

Tiếp nối `../t39-backend-dot1/` (không ghi đè). Sinh bằng `docs/tv3/v2/xuat_hang_t39.py` và `doi_chieu_t39.py --backend`.

## Nguồn và môi trường

- Bản dựng: `35d153b7c27a4ec92ff1cf3b7ec893d7a2660fa1`. Gói ứng viên là `git archive` của SHA đó, SHA-256 gói `663222c05eb629eb9f81d29b3550109136e4c95934159c5c7ae2619d71158fe1` (không nằm trong repo).
- PostgreSQL 17 tạm (`127.0.0.1`), mỗi ca một schema bằng migration thật, xóa sau khi đo. Container dừng khi xong.
- Kỳ vọng: `fixtures/answers_v2.json`. Fixture và `backend/` không đổi.
- Mã băm tính trên nội dung LF như lưu trong Git.

## Số liệu (388 hàng)

| Lớp | Đạt | Lệch | Chưa đo |
|---|---|---|---|
| Engine | 365 | 1 | 22 |
| API | 233 | 1 | 154 |
| Cả hai (đạt) | 220 | 1 | 167 |

- UI: cho TV1, không đo ở đây.
- Đạt = engine và API đều khớp. Chưa đo = ít nhất một lớp chưa đo được (không tính đạt, không tính lệch).

**Hàng lệch (1):** `FX-4 valid_sample[2].quantity` (S001, bán 100). Đáp án ghi `0`, engine và API cùng trả `100`.
- Phân loại: **lệch ngữ nghĩa trường, không phải lỗi API.** Đã xác minh từ mã: `services/imports.py:413` đặt `quantity` của dòng sao kê từ cột KL của chính dòng, và `staged_rows` lưu nguyên giá trị đó; API trả đúng dữ liệu đã lưu.
- Đáp án dùng số dư sau dòng (cùng mẫu có `cash` lũy kế: 500 005 935 sau bán; quantity 0 sau khi bán hết). Hai bên đo hai đại lượng khác nhau. Ghi nguyên trạng, không sửa đáp án.

**Chưa đo, theo lý do:**

- Engine 22 hàng:
  - 13 hàng FX-4: nghiệp vụ `rows_ok`, `rows_error`, lỗi dòng 26–28, `cash` theo dòng, tổng `commit` nằm trong `services.imports._validate`, cần lịch phiên, tài sản và số dư trong DB.
  - 5 hàng FX-4: `RowError` không có `external_id`.
  - 1 hàng FX-4: số dư vị thế sau ghi (cần sổ đã ghi trong DB); 1 hàng nhập lại (cần lô đã ghi, khóa idempotency).
  - 1 hàng FX-6: nhóm mốc cutoff là khái niệm DB (engine thuần không có).
  - 1 hàng FX-3: `calendar_primary` (xem dưới).
- API 154 hàng:
  - FX-7 (81): `alert_events` và tóm tắt chỉ lưu sự kiện đã kích hoạt và số đếm theo lý do; không có bản ghi từng sự kiện bị chặn hoặc không kích hoạt (78); `observed_value` chỉ lưu số, giá trị văn bản hoặc bool không đối chiếu được (3).
  - FX-6 (36): API không trả NAV theo phiên, TWR và MDD thập phân 8 chữ số; bảng xếp hạng chỉ có phần trăm 2 chữ số.
  - FX-5 (9): API chỉ có `*_status` và `reason` tổng, không có `*_reason` riêng.
  - FX-4 (8): `errors[]` không có `external_id` (5); số dư lũy kế theo dòng không có trong mẫu (3).
  - FX-1 (5), FX-2 (9), FX-3 (6): giữ nguyên lý do của đợt 1 (API không trả trường đó; xem README đợt 1).

## Có gì mới so với đợt 1

- **FX-5 API** (`getBenchmarkAnalytics`): ba kịch bản, mỗi kịch bản một schema và một danh mục USD với một mã mô phỏng, dựng theo `test_benchmark_pg.py`:
  - `main`: 25 cặp, khớp đáp án (beta 1.20000000, alpha 0.00504000, TE, IR, twr).
  - `flat`: chỉ số và danh mục phẳng, beta `undefined`, TE 0.
  - `short`: 19 cặp, `insufficient_data`.
- **FX-6 API qua HTTP**: tạo nhóm, ba người tham gia, đặt lệnh theo giờ fixture, nhóm mốc cutoff riêng, bảng xếp hạng và giao dịch. Khớp lệnh chạy bằng `paper_trading.match_pending_orders`, đúng hàm mà worker gọi (`app/worker.py:186`), trong cùng schema. Không chạy CLI `python -m app.cli match-paper-orders` vì CLI đọc `DATABASE_URL` và không trỏ được tới schema của lượt đo.
- **FX-4 engine (một phần)**: `parse_csv` với mẫu `IPRM_STANDARD` dựng từ `SYSTEM_TEMPLATES`, không qua DB. Đo được `rows_total`, lỗi `invalid_quantity` (dòng 29) và `duplicate_external_id` (dòng 30), và ba dòng mẫu. Kiểm nghiệp vụ còn lại cần DB nên giữ `chua_do`.

## Chưa làm

- FX-6: TWR và MDD thập phân, NAV theo phiên qua API (API không trả); nhóm mốc cutoff chưa có engine thuần.
- FX-4: kiểm nghiệp vụ (`_validate`) và số dư lũy kế chỉ đo qua API ở mức tổng; engine thuần chưa tách được cho phần đó mà không sửa `backend/app`.
- `calendar_primary` (FX-3): chưa dựng dữ liệu lịch sàn.
- Bộ pytest đầy đủ không chạy (giới hạn RAM).

## Lệnh đã chạy

- `uv run python ../docs/tv3/v2/xuat_hang_t39.py --package GOI.zip --sha 35d153b7… --out hang-doi-chieu.json` với `DATABASE_URL_TEST` trỏ tới container tạm.
- `doi_chieu_t39.py --rows … --package GOI.zip --sha 35d153b7… --out . --backend`.
