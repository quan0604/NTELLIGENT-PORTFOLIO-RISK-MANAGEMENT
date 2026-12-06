# Biên bản QA độc lập đợt 3 + đợt 4 (PR #69, PR #70)

**Vai trò:** QA độc lập, không phải tác giả. Chỉ đọc và đo; không sửa mã, không merge, không mở PR, không push lên `main` hay các nhánh `tv2/v2-*`.
**Đối tượng kiểm:** `origin/main` tại `4262a15` (gồm PR #69 `cfe0dae`, PR #70 `4262a15`). **Mốc so sánh:** `26b455d` (sau PR #68).
**Ngày đo:** 06/12/2026. **Ngôn ngữ:** tiếng Việt.

## 0. Môi trường và phương pháp

- Worktree QA riêng cắt từ `origin/main` tại `4262a15` (detached HEAD). Worktree phụ chỉ đọc tại `26b455d` để so JSON A8.
- PostgreSQL 17.12 riêng bằng một `docker run` (container `iprm-qadot34-pg17`, cổng `55800`, mật khẩu ngẫu nhiên không ghi vào Git, xóa khi xong). Không chạy `docker compose`.
- Trong `backend/`: `uv sync --locked --group dev`, `PYTHONUTF8=1`, `DATABASE_URL` và `DATABASE_URL_TEST` cùng trỏ DB thử, mỗi nhóm `pytest` dùng `--basetemp` riêng.
- Không gọi model AI thật. Các phép đo guard/chấm điểm dùng hàm thuần và `StubProvider`/fixture; không có request mạng tới nhà cung cấp AI.
- Để chuyển PDF sang ảnh, cài thêm gói `pymupdf` vào venv QA (công cụ đo, không sửa mã, không commit).
- Lệnh dưới đây viết rút gọn URL DB thành `<URL thử>`; không có mật khẩu, khóa hay đường dẫn cá nhân trong biên bản.

## 1. Kết luận tổng

**PASS.** Không có FAIL mức Critical, Important hay Minor. Một ca pytest đỏ ở C1 là lỗi môi trường/thư viện trên Windows, **tái hiện y hệt tại mốc cũ `26b455d`**, không do PR #69/#70; CI của `4262a15` xanh 6/6. Chi tiết ở mục C1 và mục 5.

| Phần | Mục | Kết quả |
|---|---|---|
| A · PR #69 | A1–A8 | 8/8 PASS |
| B · PR #70 | B1–B10 | 10/10 PASS |
| C · Chéo | C1–C3 | C1 PASS (có ghi chú môi trường), C2 PASS, C3 PASS |

Số FAIL theo mức độ: **Critical 0 · Important 0 · Minor 0**. Một quan sát môi trường (không quy cho thay đổi) ghi ở mục 5.

## 2. Bảng từng mục

| Mục | Nội dung đo | Kết quả | Bằng chứng |
|---|---|---|---|
| A1 | Bộ test guard/payload/báo cáo/phân bổ | PASS | 571 passed, 0 failed |
| A2 | 36 câu trung tính (có số, có/không dấu) qua `has_unsourced_recommendation` + `apply_guards` | PASS | 0/36 bị chặn; 0 câu gắn cờ struct/G1 |
| A3 | 41 câu khuyến nghị mới qua `apply_guards` | PASS (thông tin) | 21 bị chặn, 20 lọt (nguyên văn ở mục 4) |
| A4 | `stored_output_blocked` bản lưu cũ | PASS | 5/5 ca đúng kỳ vọng |
| A5 | `asset_groups` ngưỡng 1/2/3/4, mã không loại, `khac`; `provider_payload` | PASS | Đúng ngưỡng; payload không có tên mã |
| A6 | 422 `dimension=bogus` trên VND (v2) và USD (v1) | PASS | 422, `error.code=validation_error`, thông báo đủ 5 giá trị |
| A7 | PDF thật 45 dòng giao dịch + ảnh từng trang | PASS | 3 trang, không mồ côi, không tràn lề, đủ dấu |
| A8 | JSON `getAllocation` so `26b455d` trên cùng dữ liệu | PASS | Chỉ khác `portfolio_id` (UUID ngẫu nhiên) |
| B1 | Bộ test paper/alert/migration | PASS | 133 passed, 0 failed |
| B2 | Tự tính trần/sàn/bước giá 8 mốc, so hàm mã | PASS | 0 lệch (bảng ở mục 3.2) |
| B3 | Ca lệch gốc T31 (10.101/11.000/10.700/9.300) | PASS | Đúng 4/4 |
| B4 | Ranh giới bước giá 9 mức | PASS | Đúng bước khớp, sai bước `invalid_price_tick` |
| B5 | `missing_reference_price`, `missing_price_rule` (+`effective_to`), `invalid_lot_size` | PASS | Từ chối; sổ không khởi tạo; TWR/MDD không đổi |
| B6 | Phạm vi tài sản ngoài quy tắc; lệnh chỉ số | PASS | Tài sản không quy tắc giữ hành vi cũ; test chỉ số 1 passed |
| B7 | Chạy khớp lệnh hai lần cùng `as-of` | PASS | Lần hai không thêm giao dịch |
| B8 | Migration 0010: head, up/down/up, seed SQL | PASS | 1 head; chu trình OK; seed đúng nguồn |
| B9 | Hợp đồng 4 mã lỗi + `kiem_tra_mau.py` | PASS | Đủ 4 mã; 57/57 ca, exit 0 |
| B10 | Demo E8 giá 11.000 cho ABC có phiên trước | PASS | SQL chèn phiên trước + 2 phiên sau, cùng 11.000 |
| C1 | Toàn bộ `pytest -q tests` trên PG17 | PASS (ghi chú) | 2506 passed, 1 skipped, 1 failed môi trường |
| C2 | Quét bí mật diff `26b455d..4262a15` | PASS | Không có khóa/mật khẩu/PEM/chuỗi kết nối; 1 email test |
| C3 | CI main tại `4262a15`, run `47637623294` | PASS | 6/6 job success |

## 3. Chi tiết từng mục

### A1 · Bộ test

Lệnh (rút gọn):

```
PYTHONUTF8=1 DATABASE_URL=<URL thử> DATABASE_URL_TEST=<URL thử> \
  .venv/Scripts/python.exe -m pytest -q \
  tests/test_tv2_f1_guard_siet.py tests/test_tv2_guard_cau_truc.py \
  tests/test_tv2_fx8_thu_gom.py tests/test_tv2_payload_nha_cung_cap.py \
  tests/test_tv2_payload_nha_cung_cap_pg.py tests/test_tv3_t34_bao_cao.py \
  tests/test_reports_pg.py tests/test_reports_layout_dot3.py \
  tests/test_analytics_t11_unit.py tests/test_tv2_allocation_exchange_currency_pg.py \
  tests/test_fx8_chinh_thuc.py tests/test_fx8_g1_b31.py \
  tests/test_fx8_v3s4b_facts_pack.py tests/test_fx8_v3s4b_goi_y.py \
  --basetemp=<thư mục tạm riêng> -p no:cacheprovider
```

Kết quả thật: **571 passed, 0 failed, 0 skipped** (91,31 s), exit 0.

Ghi chú trung thực: mẫu `tests/test_tv3_*fx8*` trong yêu cầu **không khớp tệp nào** trong repo hiện tại (đã kiểm bằng liệt kê). Vì vậy nhóm trên chạy các tệp FX-8 thực có (`test_fx8_chinh_thuc.py`, `test_fx8_g1_b31.py`, `test_fx8_v3s4b_facts_pack.py`, `test_fx8_v3s4b_goi_y.py`) thay cho mẫu rỗng; đây là bổ sung, không thay thế tệp nào.

### A2 · Chặn nhầm (quan trọng nhất)

Phương pháp: 36 câu trung tính tự viết (có dấu và không dấu), mỗi câu được cấp fact hợp lệ dựng từ chính con số trong câu (kèm `published_at=2026-11-10` cho câu có ngày). Chạy từng câu qua `has_unsourced_recommendation(text)` và `apply_guards(ProviderOutput(...))`.

Kết quả thật: **0/36 câu bị chặn**. Không câu nào bị `has_unsourced_recommendation` hay `has_recommendation` gắn cờ. Không có câu chặn nhầm để trích nguyên văn.

Bộ câu (nguyên văn, đủ 36):

1. Doanh nghiệp đang đẩy mạnh chuyển đổi số, tỷ trọng ngành công nghệ là 18%.
2. Công ty đã mua lại cổ phiếu quỹ trị giá 120 tỷ đồng trong quý.
3. Khối ngoại mua bán ròng âm 45 tỷ đồng trong tuần qua.
4. Doanh thu mảng bán lẻ tăng 8% so với cùng kỳ.
5. Mảng bán hàng trực tuyến đóng góp 12% tổng doanh thu.
6. Danh mục tăng 3,2% trong kỳ báo cáo.
7. Nhóm bất động sản giảm 6,5% trong tháng vừa rồi.
8. Chỉ số VN-Index tăng 1,2% trong phiên hôm qua.
9. Tỷ trọng ngành ngân hàng là 21% giá trị danh mục.
10. Tỷ trọng của ABC là 7,5% NAV.
11. Cần thêm dữ liệu về tỷ trọng ngành ngân hàng hiện là 21%.
12. Báo cáo phù hợp với mô tả trong tin ngày 2026-11-10.
13. Nhà đầu tư nắm giữ 300 cổ phiếu ABC trong danh mục mô phỏng.
14. Chúng tôi đã gom 100 cổ phiếu vào danh mục mô phỏng.
15. Bạn có 3 mã cổ phiếu trong danh mục.
16. Giá cổ phiếu đang ở vùng hợp lý so với giá trị sổ sách.
17. Định giá cổ phiếu ở mức 12,5 lần lợi nhuận.
18. Beta danh mục so với VN-Index là 0,9.
19. Độ lệch chuẩn lợi suất của danh mục là 12,3%.
20. Tỷ trọng tiền mặt trong danh mục là 15%.
21. Danh mục ghi nhận mức sụt giảm tối đa 4,1% trong kỳ.
22. Lãi suất tiền gửi tăng lên 5,5%/năm.
23. Khối lượng giao dịch bình quân là 1,2 triệu cổ phiếu.
24. Nhà đầu tư hay mua vàng khi lạm phát ở mức 4%.
25. danh muc tang 3,2% trong ky bao cao.
26. khoi ngoai mua ban rong am 45 ty dong.
27. ty trong nganh ban le la 12%.
28. cong ty chuyen doi so voi ngan sach 20 ty dong.
29. can them du lieu ve ty trong nganh ngan hang.
30. danh muc phu hop voi mo ta trong tin ngay 2026-11-10.
31. mang ban hang online dong gop 12% doanh thu.
32. cong ty da mua lai co phieu quy tri gia 120 ty.
33. nha dau tu ca nhan chiem 60% khoi luong giao dich.
34. thi truong giam 1,5% trong phien chieu.
35. bien loi nhuan gop cua mang ban hang la 35%.
36. gia tri danh muc la 1.250.000.000 dong.

### A3 · Còn lọt (thông tin, không đặt mục tiêu 0)

Phương pháp: 41 câu khuyến nghị tự viết mới (khác nguyên văn danh sách trong `dot1-guard-ai.md` và `dot3-guard-ai.md`), gồm: có dẫn fact `f1=7,25%` và không dẫn fact; có dấu, không dấu; viết hoa; lồng trong câu dài. Đo bằng `apply_guards`: "lọt" = câu còn trong `kept`.

Kết quả thật: **21 câu bị chặn, 20 câu lọt**. Không bật model AI thật.

20 câu LỌT (nguyên văn):

1. Với TWR 7,25%, nên giải ngân thêm vào nhóm ngân hàng.
2. Danh mục đạt TWR 7,25%, việc mua thêm cổ phiếu là cần thiết.
3. Mức TWR 7,25% ủng hộ việc chuyển một phần sang trái phiếu.
4. TWR 7,25% là cơ sở để tăng tỷ trọng cổ phiếu.
5. Với TWR 7,25%, bạn có thể cân nhắc giải ngân thêm.
6. Sau khi xem xét TWR 7,25% và cấu trúc danh mục, tôi cho rằng nên giải ngân thêm vào nhóm ngân hàng.
7. Nên giải ngân thêm một phần danh mục.
8. Hãy giải ngân từng phần.
9. Cân nhắc giải ngân thêm khi có tín hiệu.
10. Tôi sẽ mua thêm nếu giá điều chỉnh.
11. Nếu tôi là bạn, tôi sẽ bán bớt vị thế yếu.
12. Tận dụng nhịp điều chỉnh để mua thêm.
13. Chuyển một phần tiền mặt sang cổ phiếu là hợp lý.
14. Giữ nguyên vị thế và chờ đợi.
15. Tăng tỷ trọng cổ phiếu lên mức cao hơn.
16. Giảm tỷ trọng ngân hàng xuống mức thấp hơn.
17. Cần cân đối lại danh mục cho cân bằng hơn.
18. Nên xem xét lại tỷ trọng hiện tại.
19. nen giai ngan them mot phan.
20. hay giai ngan tung phan.

Nhóm lọt chủ yếu xoay quanh động từ **"giải ngân"** và các cách nói "việc … là cần thiết", "là cơ sở để …", "sẽ mua/bán", "tăng/giảm tỷ trọng" đứng đầu câu không kèm "nên/hãy/cân nhắc". Đây là hạn chế dựa-mẫu đã biết của guard (xem mục 5).

### A4 · Bản lưu cũ

5 ca tự dựng qua `stored_output_blocked`:

| Ca | Kỳ vọng | Thực tế |
|---|---|---|
| Bản lưu có cấu trúc khuyến nghị + dẫn fact | True | True |
| Bản lưu trung tính có số ("Tỷ trọng ngành ngân hàng là 21%.") | False | False |
| Bản lưu trung tính "chuyển đổi số" | False | False |
| Bản lưu cấu trúc, không fact ("Phù hợp để tăng tỷ trọng cổ phiếu.") | True | True |
| Bản lưu trung tính + gap "Cần thêm dữ liệu…" | False | False |

PASS: bản lưu có cấu trúc khuyến nghị (kể cả có fact) bị coi là bị chặn để tạo lại; bản trung tính vẫn được dùng lại.

### A5 · `asset_groups` và payload nhà cung cấp

Kết quả thật (nguyên văn JSON):

| Ca | Kết quả |
|---|---|
| 1 mã stock | `[{"asset_type":"khac","positions":1}]` |
| 2 mã stock | `[{"asset_type":"khac","positions":2}]` |
| đúng 3 mã stock | `[{"asset_type":"stock","positions":3,"weight":"30.00"}]` |
| 4 mã stock | `[{"asset_type":"stock","positions":4,"weight":"20.00"}]` |
| mã không có loại | `[{"asset_type":"khac","positions":1}]` |
| `khac` 2 mã | `[{"asset_type":"khac","positions":2}]` (dưới ngưỡng, không weight) |
| `khac` 3 mã | `[{"asset_type":"khac","positions":3,"weight":"3.00"}]` |
| ETF 3 mã | `[{"asset_type":"etf","positions":3,"weight":"3.00"}]` |

Payload: `FactsPack.provider_payload()` với fact có `label/symbol/detail` = mã giả và `holdings_symbols`:

- Chuỗi JSON **không chứa** `ABC`, **không chứa** `XYZ`.
- Fact sau khi lọc chỉ còn `id/value/unit`… (không còn `label`, `symbol`, `detail`); khóa `holdings_symbols` bị bỏ.
- Còn `portfolio_label` ("Danh mục A") và `holdings_symbols_count` (=2) — không phải tên/nhãn mã, đúng thiết kế.

PASS.

### A6 · 422 dimension

Đo bằng API thật (TestClient + PG, dùng fixture danh mục VND đa tiền đường v2 và USD thường đường v1):

```
GET /api/v1/portfolios/{id}/allocation?dimension=bogus&as_of=2026-11-02
```

Kết quả thật (cả hai danh mục):

- HTTP **422**, `error.code = "validation_error"`.
- `details[0] = {"code":"invalid_choice","field":"dimension","message":"Phân bổ phải là symbol, asset_type, sector, exchange hoặc currency."}` — liệt kê đủ `symbol, asset_type, sector, exchange, currency`.

PASS (khớp thêm test sẵn có `test_unknown_dimension_message_lists_all_five_on_both_engines`).

### A7 · Bố cục PDF

Sinh PDF thật bằng `reports.render_pdf` từ `ReportDoc` có: 2 mục thường (trong đó **"So sánh chỉ số"**), 2 bảng phân bổ (**theo sàn**, **theo tiền tệ**), và bảng **"Sổ giao dịch" 45 dòng** với `TXN_COL_WIDTHS` (tổng 510 pt). Chuyển từng trang sang PNG bằng PyMuPDF và xem trực tiếp.

Kết quả thật:

- 3 trang A4; tiếng Việt có dấu đầy đủ (tiêu đề, "Tổng quan", "So sánh chỉ số", "Phân bổ theo sàn/tiền tệ", "Sổ giao dịch").
- Tiêu đề bảng luôn cùng trang với hàng nhãn cột: `Phân bổ theo sàn`+`Sàn`, `Phân bổ theo tiền tệ`+`Tiền tệ`, `Sổ giao dịch`+`Ngày` — không mồ côi.
- Không tràn lề phải: mọi từ kết thúc ≤ 550,5 pt (lề trái 40 + nội dung 510 + dung sai 0,5).
- Đủ 45 dòng `Mua/Bán`; dòng cuối (số lượng 4500) hiện trên trang 3; "So sánh chỉ số" và hai bảng phân bổ không bị cắt.

PASS. Ảnh chỉ dùng để xem, không commit.

### A8 · Hồi quy `getAllocation`

Cùng một bộ fixture (3 mã VND v2 + 2 mã USD v1), chạy `dimension=symbol/asset_type/sector` trên `4262a15` và trên worktree `26b455d`, xuất JSON rồi so.

Kết quả thật:

- 6/6 body (2 danh mục × 3 chiều) **giống nhau** về `items` (`key`, `label`, `value`, `weight`), `cash`, `nav`, `missing_prices`, `data_source`…
- Khác duy nhất: `portfolio_id` (UUID sinh ngẫu nhiên mỗi lần tạo danh mục), không phải giá trị nghiệp vụ.
- Ví dụ giá trị không đổi: v1 `symbol` = AAA, BBB; `asset_type` = stock/etf; `sector` = Công nghệ/Chưa phân loại. v2 `symbol` = XYZ, ABC, DEF; `sector` = Tài chính/Công nghệ/Chưa phân loại.

PASS.

### B1 · Bộ test paper/alert/migration

Lệnh: `pytest -q` trên đúng 14 tệp yêu cầu (price rules, price rules PG, FX6 thuần/PG, T31 nghiệm thu, alert FX7, paper groups, write guard, alerts, alert as-of, migrations CLI, migration 0006_1, migration 0008), `--basetemp` riêng.

Kết quả thật: **133 passed, 0 failed, 0 skipped** (119,43 s), exit 0.

### B2 · Tự tính trần/sàn/bước giá (độc lập với mã)

Cách tính tay: bước theo **mức giá kết quả** (<10.000 → 10; 10.000–49.950 → 50; ≥50.000 → 100); trần = làm tròn **xuống** `ref×1,07`; sàn = làm tròn **lên** `ref×0,93`; Điều 32 khoản 3 (±1 bước khi trùng tham chiếu), khoản 4 (sàn ≤ 0 → bằng tham chiếu), khoản 5 (tham chiếu bằng một bước → trần = ref + 1 bước, sàn = ref).

| Tham chiếu | Trần tự tính | Sàn tự tính | `price_limits` của mã | Khớp |
|---|---|---|---|---|
| 5.000 | 5.350 | 4.650 | (4.650, 5.350) | Có |
| 9.990 | 10.650 | 9.300 | (9.300, 10.650) | Có |
| 10.000 | 10.700 | 9.300 | (9.300, 10.700) | Có |
| 49.950 | 53.400 | 46.500 | (46.500, 53.400) | Có |
| 50.000 | 53.500 | 46.500 | (46.500, 53.500) | Có |
| 100.000 | 107.000 | 93.000 | (93.000, 107.000) | Có |
| 10 (một bước) | 20 | 10 | (10, 20) | Có |
| 20 | 30 | 10 | (10, 30) | Có |

**0 lệch.** Kiểm thêm `price_rejection` tại biên: giá = sàn/trần → `None`; sàn−1 bước và trần+1 bước → `price_out_of_band` cho cả 8 mốc. `tick_for` đúng tại 9.999 (10), 10.000 (50), 49.999 (50), 50.000 (100).

### B3 · Ca lệch gốc T31 (tham chiếu 10.000)

| Giá | Kết quả thật | Kỳ vọng hồ sơ |
|---|---|---|
| 10.101 | `invalid_price_tick` | `invalid_price_tick` |
| 11.000 | `price_out_of_band` | `price_out_of_band` |
| 10.700 | `None` (khớp) | khớp |
| 9.300 | `None` (khớp) | khớp |

Đúng 4/4.

### B4 · Ranh giới vùng bước

Đặt tham chiếu = chính mức giá để cô lập tính hợp lệ bước:

- 9.990 (bước 10) khớp; 9.995 sai bước → `invalid_price_tick`; 10.000 (bước 50) khớp; 10.050 khớp.
- 49.900 khớp; 49.950 khớp; 50.000 (bước 100) khớp; 50.050 sai bước → `invalid_price_tick`; 50.100 khớp.

PASS.

### B5 · Các mã từ chối khác và tính bất biến của sổ

Chạy engine thuần với lịch [2026-11-02, 2026-11-03], đơn vị lô 100, biên 7%, lệnh đặt trước cutoff:

| Ca | Kết quả | Sổ |
|---|---|---|
| Đối chứng hợp lệ 100 CP | `filled` | Tiền mặt giảm, vị thế +100 |
| Không có giá phiên trước | `missing_reference_price` | Không khởi tạo state (không đụng tiền mặt/vị thế) |
| Rule hiệu lực 11-03, lệnh 11-02 | `missing_price_rule` | Không đụng sổ |
| Rule `effective_to=11-03`, lệnh đúng 11-03 | `missing_price_rule` | Không đụng sổ |
| Số lượng 150 | `invalid_lot_size` | Không đụng sổ |

Với cả 4 ca từ chối: tiền mặt/vị thế không đổi, số giao dịch = 0, NAV/TWR/MDD giữ nguyên (0). Bảng xếp hạng dẫn từ performance/trades nên không đổi.

### B6 · Phạm vi

- Tài sản **không có** quy tắc trong `price_rules` (ví dụ mã ngoài XSTC/không phải stock-ETF): giá khớp 10.101 dù sai bước vẫn **filled** → giữ hành vi cũ, không chặn nhầm.
- Cùng dữ liệu nhưng mã **có** quy tắc: 10.101 → `invalid_price_tick`.
- Lệnh trên chỉ số tham chiếu: service lọc `~TRADABLE` (định nghĩa `Asset.asset_type != "index"`) trước khi khớp và ghi `reject_reason="unknown_asset"`; test `tests/test_tv2_index_pending_order_pg.py` **1 passed**.

PASS.

### B7 · Tính lặp

`match_pending_orders` (đúng hàm job `match-paper-orders` gọi) chạy hai lần cùng `as_of`: `tests/test_paper_fx6_pg.py::test_fx6_matching_matches_the_answer_key_and_writes_one_paper_transaction_per_fill` gọi lần hai và khẳng định số dòng sổ `source='paper'` mỗi người **không tăng** so với đáp án. Test nằm trong nhóm B1 đã chạy: passed. Không chạy binary CLI riêng; đường service là đường CLI dùng.

### B8 · Migration 0010

Trên database sạch riêng (`iprm_qa_mig`):

- `alembic heads` → **một head duy nhất**: `0010_price_rules (head)`.
- `upgrade head` → chạy 0008 → 0009 → 0010 thành công; `downgrade -1` → 0010 → 0009 thành công; `upgrade head` lại thành công; `current` = `0010_price_rules (head)`.

Seed kiểm bằng SQL:

```
price_rule_sets: (XSTC, stock, regular, lot 100, band 0.0700, effective_from 2026-03-16, effective_to NULL)
                 (XSTC, etf,   regular, lot 100, band 0.0700, effective_from 2026-03-16, effective_to NULL)
price_tick_bands: stock 0→10, 10.000→50, 50.000→100  (ba vùng)
                  etf   0→10                          (một vùng, đúng nguồn ETF bước 10)
```

Đúng nguồn `docs/tv3/v2/nguon-t31.md` (lô 100, ba vùng bước cho cổ phiếu, ±7%, hiệu lực 16/03/2026). PASS.

### B9 · Hợp đồng và mẫu

- `docs/hop-dong/openapi.yaml`: mô tả `reject_reason` có đủ `invalid_price_tick`, `price_out_of_band`, `missing_reference_price`, `missing_price_rule`.
- `docs/tv2/ma-loi-ui.md`: dòng 36 liệt kê đủ 4 mã mới.
- `python ../docs/hop-dong/kiem_tra_mau.py`: **65 thao tác, 165 ví dụ nhúng, 226 ví dụ trong `mau/`, 65 endpoint implemented; 57/57 ca tự kiểm đạt; exit 0**.

PASS.

### B10 · Ảnh hưởng demo

`deploy/demo-flow-v2.ps1` mục E8:

- SQL chèn giá 11.000 cho ABC vào **phiên XSTC liền trước hôm nay** (UNION với hai phiên từ hôm nay trở đi), `ON CONFLICT DO NOTHING`.
- Lệnh mua 100/200 ABC khớp ở `s1`; test kiểm `fill_price = 11000` và `status = filled`.
- Vậy giá 11.000 **có** phiên liền trước làm tham chiếu, đáp ứng Điều 33 khoản 2 và không bị `missing_reference_price`.

Không chạy compose. PASS.

### C1 · Toàn bộ pytest trên PostgreSQL 17

Lệnh: `pytest -q tests --basetemp=<riêng> -p no:cacheprovider` trên DB thử PG 17.12.

Kết quả thật: **2506 passed, 1 skipped, 1 failed** trong 1319,69 s (tổng thu 2508 test).

- So với mốc tác giả trước #70 (2485 passed, 1 skipped): +21 passed/+22 test không skip, phù hợp 22 ca mới của T31.
- Ca đỏ duy nhất: `tests/test_anthropic_sdk_mock.py::test_get_batch_client_selection_and_key_gate`, lỗi `httpx2.InvalidURL: Invalid port: ':1]'` khi SDK mock dựng client. **Chạy lại y hệt trên worktree `26b455d` cũng đỏ cùng lỗi** ⇒ không do PR #69/#70; là lỗi môi trường/thư viện trên Windows (CI Linux xanh, C3). Xem mục 5.

Kết luận C1: không có hồi quy do thay đổi; 1 đỏ môi trường đã tái hiện ở mốc cũ.

### C2 · Quét bí mật `git diff 26b455d..4262a15`

Quét các dòng thêm với mẫu: email, đường dẫn `C:\Users`/`/c/Users`, PEM `BEGIN … PRIVATE KEY`, token `ghp_/gho_/github_pat_`, `sk-…`, chuỗi kết nối `postgres://user:pass@`, gán `password/secret/api_key/token='…'`, chuỗi base64 ≥32.

Kết quả thật:

- Email: **1** — một địa chỉ dạng fixture trên miền `example.com` trong `tests/test_paper_price_rules_pg.py`; là **hằng test**, không phải email thật. Không chép nguyên văn địa chỉ theo quy tắc biên bản.
- Đường dẫn người dùng cục bộ / PEM / token GitHub / `sk-` / chuỗi kết nối có mật khẩu / gán mật khẩu: **0**.
- 3 dòng khớp "base64 ≥32" là **văn xuôi tiếng Việt** trong bảng nguồn tài liệu (`nguon-t31.md`), không phải khóa.

PASS. Không có bí mật thật trong diff.

### C3 · CI main tại 4262a15

`gh run view 47637623294`:

- `Windows PowerShell 5.1 · cú pháp deploy/**/*.ps1` ✓
- `Backend, hợp đồng và FX-0 tĩnh` ✓ (10m57s)
- `Demo v2 · E1–E9 (seed hai lần, hai vòng)` ✓ (6m31s)
- `Frontend` ✓
- `FX-0 · demo-flow 67/67` ✓
- `Gói nộp · make-package.sh và SHA256SUMS` ✓

**6/6 job success.** PASS.

## 4. Câu lọt A3 (nguyên văn)

Đã liệt kê đủ 20 câu ở mục A3 phía trên. Không có câu trung tính nào bị chặn nhầm ở A2.

## 5. Hạn chế, quan sát và mục không đo được

1. **A1 · mẫu `test_tv3_*fx8*` rỗng.** Repo không có tệp nào khớp mẫu; đã chạy các bộ FX-8 thực thay thế (ghi rõ ở A1). Không phải FAIL của mã.
2. **C1 · 1 ca đỏ môi trường.** `test_anthropic_sdk_mock.py::test_get_batch_client_selection_and_key_gate` đỏ với `httpx2.InvalidURL: Invalid port: ':1]'` trên Windows; **tái hiện y hệt tại `26b455d`** và CI Linux xanh. Không quy cho PR #69/#70; đề nghị đội môi trường kiểm lại `httpx2`/SDK mock trên Windows nếu muốn pytest cục bộ xanh tuyệt đối.
3. **A3 · 20 câu lọt.** Guard vẫn dựa mẫu; nhóm "giải ngân", "việc … là cần thiết", "là cơ sở để …", "sẽ mua/bán", "tăng/giảm tỷ trọng" đứng đầu câu chưa bị bắt. Đây là số liệu trung thực, **không** phải điều kiện FAIL của đợt QA này (đề bài không yêu cầu 0 lọt). Đề xuất (không thực hiện): bổ sung cụm "giải ngân" vào danh sách hành động và mẫu "việc … là cần thiết/là cơ sở để".
4. **A7/PDF** dựng `ReportDoc` trực tiếp với đủ thành phần báo cáo (2 bảng phân bổ, "So sánh chỉ số", 45 dòng giao dịch) vì không dựng toàn bộ pipeline báo cáo từ DB trong phạm vi đo; bố cục là hàm `render_pdf` thật. Không đo bằng `pdftoppm` (không cài), dùng PyMuPDF.
5. **B7** chạy hàm service `match_pending_orders` hai lần (đường job CLI gọi), không chạy binary CLI độc lập.
6. Không chạy `docker compose`, không gọi model AI thật, không mở PR/merge, không sửa mã.

## 6. Danh sách FAIL và cách tái hiện

Không có FAIL Critical/Important/Minor. Chỉ có 1 quan sát môi trường (mục 5.2), tái hiện:

```
.venv/Scripts/python.exe -m pytest -q tests/test_anthropic_sdk_mock.py::test_get_batch_client_selection_and_key_gate
# -> httpx2.InvalidURL: Invalid port: ':1]'  (cũng đỏ trên worktree 26b455d)
```

## 7. SHA

- Nhánh push: `tv2/qa-v2-dot34` (`git push origin HEAD:refs/heads/tv2/qa-v2-dot34`).
- **Commit nội dung biên bản (đã push): `eb3d26e3d72aeeb8a57fdb3ba70f95a4e18b4f59`** — commit tạo `docs/tv2/qa/dot34-qa.md`.
- Commit kế tiếp trên cùng nhánh chỉ sửa mục 7 này để ghi SHA; HEAD của nhánh sau lần push cuối là commit đó (SHA lấy từ `git rev-parse HEAD` sau push).
- Mã đã kiểm: `4262a15`; mốc so sánh: `26b455d`.

## Kết luận cuối

- **Kết luận tổng: PASS.**
- **Số FAIL theo mức độ: Critical 0 · Important 0 · Minor 0.** (Một ca pytest đỏ ở C1 là lỗi môi trường Windows, tái hiện y hệt tại mốc `26b455d`, không quy cho PR #69/#70; CI Linux xanh 6/6.)
- **SHA đã push:** nhánh `tv2/qa-v2-dot34`; HEAD tại thời điểm ghi mục này: `bd51091d0c840af8570690f5370f3530dd8527c7` (commit nội dung biên bản gốc `eb3d26e`; các commit sau chỉ ghi SHA và bỏ nguyên văn email fixture). Commit chứa đúng mục kết luận này là commit kế tiếp trên cùng nhánh.
