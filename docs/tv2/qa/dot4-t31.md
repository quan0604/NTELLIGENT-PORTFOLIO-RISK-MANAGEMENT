# Biên bản đợt 4 · V2-T31 bước giá và biên độ cho lệnh giấy

**Ngày:** 06/12/2026 · **Nhánh:** `tv2/v2-t31`, cắt từ `origin/main` `cfe0dae` (PR #69) · **Người thực hiện:** DO TV2 (backend) · **Dữ liệu:** mô phỏng và fixture, không gọi nhà cung cấp, không gọi model AI.

**Nguồn quy tắc:** [nguon-t31.md](../../tv3/v2/nguon-t31.md). Đã đọc QĐ 22/QĐ-HĐTV ngày 16/03/2026 (Điều 2, 14, 30–34) và Phụ lục III mục 1.1–1.3, từ tệp hình quét trên VNX. Bước 0 đạt, nên đã làm bước 1.

**Hạ tầng test:** một container PostgreSQL 17.12 riêng (`postgres:17`, `docker run`, cổng `127.0.0.1:55760`, không dùng `docker compose`, không đụng container của phiên khác). Mật khẩu chỉ nằm trong biến môi trường của lệnh shell, không ghi vào tệp này. Container được xóa khi xong.

## Lệnh đã chạy

```
cd backend
DATABASE_URL_TEST=<URL> DATABASE_URL=<URL> uv run --locked pytest -q -p no:cacheprovider --basetemp=<thư mục tạm> <tệp>
```

Nhóm chạy, một lần: `tests/test_paper_price_rules.py`, `tests/test_paper_price_rules_pg.py`, `tests/test_paper_matching_fx6.py`, `tests/test_paper_fx6_pg.py`, `tests/test_tv3_t31_nghiem_thu.py`, `tests/test_alert_eval_fx7.py`, `tests/test_alert_fx7_pg.py`, `tests/test_paper_groups_pg.py`, `tests/test_paper_write_guard_pg.py`, `tests/test_tv2_index_pending_order_pg.py`, `tests/test_alerts_pg.py`, `tests/test_alert_asof_pg.py`, `tests/test_migrations_cli_pg.py`, `tests/test_migration_0008_pg.py`, `tests/test_migration_0006_1_pg.py`, `tests/test_migration_0006_v1_data_pg.py`.

## Kết quả

- Nhóm trên: **141 passed**, 0 failed, 0 skipped, trên PostgreSQL 17.12, khoảng 91 giây.
- Trong 141 ca có 22 ca mới: 18 ca thuần (`test_paper_price_rules.py`) và 4 ca PG (`test_paper_price_rules_pg.py`).
- Lần chạy đầu có 11 lỗi, đã xử lý như sau (xem mục "Thay đổi kỳ vọng"). Lỗi CLI là lỗi môi trường: thiếu `DATABASE_URL`, không phải lỗi mã.
- Pytest đầy đủ `tests` không chạy trong đợt này. Chỉ chạy nhóm paper, alert và migration như DO TV2 yêu cầu.
- Không có `ruff` trong `pyproject.toml`, nên không chạy lint.

## Ca kiểm bước giá

| Ca | Giá tham chiếu | Giá khớp | Kết quả |
|---|---|---|---|
| Sai bước 50 | 10.000 | 10.101 | `rejected`, `invalid_price_tick` |
| Ngoài dải | 10.000 | 11.000 | `rejected`, `price_out_of_band` |
| Đúng trần | 10.000 | 10.700 | `filled` |
| Đúng sàn | 10.000 | 9.300 | `filled` |
| Ranh giới 49.950 và 50.000 | 49.950 | 49.950, 50.000 | khớp |
| Sai bước trên 50.000 | 49.950 | 50.050 | `rejected`, `invalid_price_tick` |
| Sai bước dưới 10.000 | 10.000 | 9.995 | `rejected`, `invalid_price_tick` |
| Làm tròn trần xuống | 9.990 | trần 10.650 | sàn 9.300 |
| Thiếu giá phiên trước | không có | 10.100 | `rejected`, `missing_reference_price` |
| Trước ngày hiệu lực | 02/03/2026 | 10.100 | `rejected`, `missing_price_rule` |
| Sai lô | 10.000 | 150 cổ phiếu | `rejected`, `invalid_lot_size` |
| Tài sản ngoài quy tắc | 10.000 | 10.101 | `filled`, giữ hành vi cũ |

Ngày hiệu lực 16/03/2026 có test riêng: ngày trước không có quy tắc, ngày hiệu lực có quy tắc, và quy tắc có `effective_to` thì dừng đúng tại ngày đó.

## Thay đổi kỳ vọng và lý do

1. **Head migration.** `test_migrations_cli_pg.py`, `test_migration_0008_pg.py` và `test_migration_0006_1_pg.py` gắn cứng head `0009_reports_ai`. Đổi thành `0010_price_rules`. Bảng `price_rule_sets` và `price_tick_bands` được thêm vào danh sách bảng. Đây là thay đổi đúng theo migration mới, không đổi ý nghĩa test.
2. **Giá tham chiếu trong ca FX-6 và alert-as-of.** Fixture FX-6 bắt đầu từ phiên 02/11 và không có giá của phiên trước. Quy tắc mới từ chối lệnh khớp đầu tiên vì thiếu giá tham chiếu (`missing_reference_price`), đúng như thiết kế, không đoán. Để ca test giữ đáp án, `tests/test_paper_fx6_pg.py` và `tests/test_alert_asof_pg.py` thêm giá trước phiên đầu, cùng mức với giá phiên đầu của fixture, từ 20/10 đến 01/11. Fixture `fx6_paper.json` và `answers_v2.json` không đổi. Đáp án FX-6 (khớp 3/3/4, thứ tự B, C, A, TWR, MDD) không đổi.

Mục 2 là giả định của ca test, không phải dữ liệu thật. Xem hạn chế bên dưới.

## Hạn chế

- **Fixture FX-6 thiếu giá phiên trước.** Đáp án gốc ngầm giả định có mốc tham chiếu cho phiên 02/11. Quy tắc mới cần mốc đó. Nếu TV2 hoặc Leader muốn đáp án gốc giữ nguyên, cần bổ sung giá phiên trước vào fixture. Đợt này không sửa fixture.
- **Diễn giải làm tròn trần sàn.** QĐ 22 Điều 32 khoản 1 không nói rõ dùng bước của mức giá kết quả hay của giá tham chiếu. Đợt này dùng bước của mức giá kết quả. Ví dụ tham chiếu 9.990 cho trần 10.650 (bước 50); cách dùng bước giá tham chiếu cho 10.689. Chờ TV2 xác nhận.
- **Phạm vi.** Chỉ áp cho cổ phiếu và ETF trên XSTC, phiên thường (khớp theo giá đóng cửa). Chưa làm: HNX, UPCoM, phiên thỏa thuận, biên độ ±20% (Phụ lục III mục 1.4), lô lẻ và lô lớn, chứng quyền có bảo đảm, loại tài sản khác (`gold_etf`, `index`).
- **Lệnh được kiểm lúc khớp, không lúc đặt.** Giá khớp chưa biết khi đặt lệnh, nên `create_order` chỉ kiểm lô như trước. Lệnh lệch bước hoặc ngoài dải bị từ chối khi khớp, với `reject_reason` tương ứng.
- **Sửa đổi sau 16/03/2026.** Chưa đối chiếu trang chính thức của SGDCKVN. Danh mục VNX không cho thấy sửa đổi QĐ 22 về giá. Cần kiểm lại trước khi nghiệm thu.
- **Chưa làm lint, chưa chạy pytest đầy đủ.**

## Tài liệu đã cập nhật

- `docs/hop-dong/openapi.yaml`: mô tả `reject_reason` của lệnh giấy thêm bốn mã mới.
- `docs/tv2/ma-loi-ui.md`: thêm mục về bốn mã mới và liên kết tới ca test.
- `docs/tv3/v2/nghiem-thu/t31.md`: mục trạng thái cập nhật. T31 vẫn "Chờ kiểm tra".
- `docs/tv3/v2/nguon-t31.md`: nguồn đã đọc, số điều, ngày hiệu lực, mã băm.
