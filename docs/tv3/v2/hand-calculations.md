# T24 · Lời giải tính tay cho FX-1 … FX-7

Tài liệu này là lời giải độc lập, viết trước khi chạy `oracle.py`. Mọi số VND giữ Decimal đầy đủ khi tính; cột hiển thị API làm tròn 0 chữ số bằng `ROUND_HALF_UP` một lần. Input nằm trong `fixtures/`; đáp án máy đọc ở `fixtures/answers_v2.json`.

## Quy ước chung

- `gross = quantity × price`.
- Phí mua/bán = `max(gross × 0,0015, min_fee)`; demo `min_fee = 0`.
- Thuế bán = `gross × 0,001` (0,1%), lưu riêng `tax`.
- Giá vốn mua = `gross + fee`; giá vốn bán giải phóng = `basis × quantity_sold / quantity_before`.
- Lãi đã thực hiện = `gross − fee − tax − released_basis`.
- VND hiển thị 0 chữ số; quantity 6; price 4; percent 2.

## FX-1 · phí, thuế, giá vốn

Input: nạp 100.000.000; mua 1.000 ABC giá 25.000; bán 400 giá 30.000.

1. Mua: `gross = 1.000 × 25.000 = 25.000.000`.
2. Phí mua: `25.000.000 × 0,0015 = 37.500`.
3. Giá vốn mua: `25.000.000 + 37.500 = 25.037.500`; tiền còn `100.000.000 − 25.037.500 = 74.962.500`.
4. Bán: `gross = 400 × 30.000 = 12.000.000`.
5. Phí bán: `12.000.000 × 0,0015 = 18.000`; thuế: `12.000.000 × 0,001 = 12.000`.
6. Thu ròng: `12.000.000 − 18.000 − 12.000 = 11.970.000`.
7. Giá vốn giải phóng: `25.037.500 × 400 / 1.000 = 10.015.000`.
8. Lãi đã thực hiện: `11.970.000 − 10.015.000 = 1.955.000`.
9. Tiền cuối: `74.962.500 + 11.970.000 = 86.932.500`; còn 600 ABC; basis còn `25.037.500 − 10.015.000 = 15.022.500`.
10. NAV ngày bán: `86.932.500 + 600 × 30.000 = 104.932.500`; lãi chưa thực hiện `600 × 30.000 − 15.022.500 = 2.977.500`.
11. Giá vốn bình quân: sau mua `25.037.500 / 1.000 = 25.037,5000`; sau bán `15.022.500 / 600 = 25.037,5000` (không đổi vì bán theo cùng đơn giá vốn).

Đáp án: cash `86932500`; quantity `600.000000`; average cost `25037.5000`; basis `15022500`; realized `1955000`; fee `55500`; tax `12000`; NAV `104932500`; unrealized `2977500`.

## FX-2 · cổ tức cổ phiếu

Input: nạp 50.000.000; mua 1.000 XYZ giá 20.000; nhận 250 cổ phiếu thưởng; bán 250 giá 22.000.

1. Mua: gross `20.000.000`; phí `30.000`; basis `20.030.000`; cash `29.970.000`.
2. Cổ tức cổ phiếu: quantity `1.000 + 250 = 1.250`; basis **không đổi** `20.030.000`; giá vốn đơn vị `20.030.000 / 1.250 = 16.024`.
3. Không có dòng tiền và không có thuế cho stock dividend.
4. Bán 250: gross `5.500.000`; phí `8.250`; thuế `5.500`; net `5.486.250`.
5. Giải phóng basis: `20.030.000 × 250 / 1.250 = 4.006.000`; realized `5.486.250 − 4.006.000 = 1.480.250`.
6. Còn 1.000; basis `16.024.000`; cash `29.970.000 + 5.486.250 = 35.456.250`.
7. NAV: `35.456.250 + 1.000 × 22.000 = 57.456.250`; unrealized `22.000.000 − 16.024.000 = 5.976.000`.

Đáp án: quantity `1000`; average cost `16024.0000`; basis `16024000`; cash `35456250`; realized `1480250`; NAV `57456250`.

**Thuế:** cổ tức cổ phiếu không tạo dòng tiền và không được hạch toán thuế vào NAV. Nghĩa vụ thuế thu nhập từ đầu tư vốn/cổ tức cổ phiếu (nếu có) theo Điều 52 Nghị định 253/2026/NĐ-CP là nghĩa vụ riêng; khi bán phần nhận từ cổ tức, thuế chuyển nhượng 0,1% theo Điều 54 tính trên gross bán.

## FX-3 · NAV VND và tách lãi giá/lãi tỷ giá

Input: nạp 254.000.000 VND; đổi 10.000 USD tại 25.400; mua 50 XYZ giá 100 USD, phí 0. D2 XYZ 110, USD/VND 25.900.

1. Đổi tiền: 10.000 × 25.400 = 254.000.000 VND; cash USD 10.000; mua hết 5.000 USD, còn 5.000 USD.
2. NAV D1: `(5.000 + 50 × 100) × 25.400 = 254.000.000`.
3. NAV D2: `(5.000 + 50 × 110) × 25.900 = 10.500 × 25.900 = 271.950.000`.
4. Lãi giá XYZ: `(110 − 100) × 50 × 25.900 = 12.950.000`.
5. Lãi tỷ giá vị thế: `5.000 USD × (25.900 − 25.400) = 2.500.000`.
6. Lãi tỷ giá tiền mặt USD: `5.000 × 500 = 2.500.000`.
7. Tổng lãi chưa thực hiện: `12.950.000 + 2.500.000 + 2.500.000 = 17.950.000` = `271.950.000 − 254.000.000`.
8. TWR D2: `271.950.000 / 254.000.000 − 1 = 0,070669291…` → API `7,07%`.
9. D8 2026-11-11 không có tỷ giá; bản gần nhất 2026-11-03 đã 8 ngày > 5 → NAV `null`, `missing_fx`, cặp USD/VND ngày 11-11.

Đáp án: NAV D1 `254000000`; D2 `271950000`; price gain `12950000`; FX position `2500000`; FX cash `2500000`; TWR `7.07`; D8 `missing_fx`.

### FX-3 · tuổi tỷ giá đúng 5 và 6 ngày lịch

Dùng cặp USD/VND có bản ghi gần nhất trước ngày định giá là `2026-11-03` = `25900`; đếm tuổi theo ngày lịch, không theo ngày phiên:

1. `age_5_days`: valuation `2026-11-08`; `2026-11-08 − 2026-11-03 = 5` ngày. Ngày thứ 5 **còn hợp lệ**; dùng rate `25900`, `usd_vnd = 25900.0000`, `status = ok`, không có `missing_fx`.
2. `age_6_days`: valuation `2026-11-09`; hiệu là `6` ngày. Ngày thứ 6 **không còn hợp lệ**; trả `status = missing_fx`, `reason = missing_fx`, cặp thiếu `USD/VND` ngày `2026-11-09`, không dùng rate cũ.
3. Quy tắc biên: `age = 5` hợp lệ; `age = 6` thiếu. Không dùng `>= 5` và không đếm theo số phiên.

Hai ca này chỉ kiểm tra tuổi tỷ giá; không thay thế valuation đầy đủ vì FX-3 chỉ có close XYZ ở `2026-11-02`, `2026-11-03`, `2026-11-11`.

### FX-3 · `calendar=primary` dùng ngày phiên và giá

Ba ca trong `calendar_primary_cases` kiểm tra cùng một quy tắc: **chỉ phiên của sàn chính là ngày định giá**; mã của sàn khác được carry-forward khi sàn đó nghỉ, nhưng là `missing_prices` khi sàn đó mở mà thiếu close.

1. `one_exchange`: chỉ giữ ABC trên `XSTC`; các phiên `2026-11-02`, `2026-11-03` đều có giá. Kết quả `ok`, không carry-forward, không thiếu giá.
2. `multi_exchange`:
   - `XSTC` mở `2026-11-02`, `2026-11-03`, `2026-11-04`; `XNYS` mở `2026-11-02`, `2026-11-04` và **nghỉ** `2026-11-03`.
   - ABC (`XSTC`) có close `10000`, `10100`, `10200`; XYZ (`XNYS`) chỉ có close `100` ngày `2026-11-02`.
   - Ngày `2026-11-03`: XYZ không có giá vì `XNYS` nghỉ, nên lấy close `100` ngày `2026-11-02`; ghi carry-forward, **không** `missing_prices`.
   - Ngày `2026-11-04`: `XNYS` mở nhưng XYZ không có close; ghi `missing_prices` cho XYZ ngày `2026-11-04`, **không** carry-forward.
   - Trạng thái cả ca là `missing_prices` vì có ít nhất một mã thiếu giá; danh sách carry-forward và missing tách riêng để thấy đúng ngày.
3. `no_positions`: không có vị trí và không có `primary_exchange`; trả `422 primary_exchange_required`, không dựng chuỗi NAV.

Đáp án máy đọc giữ `valuation_dates`, `carry_forward`, `missing_prices`, `status` (hợp lệ/lỗi) và `valuation_status` (`ok`/`missing_prices`) cho từng ca; oracle tính từ `exchange_sessions` và `prices`, không hard-code kết quả.

## FX-4 · nhập sao kê

Input: 30 dòng; 1 nạp 500.000.000; 12 cặp mua/bán 100 ABC; 5 lỗi.

1. 24 dòng mua/bán + 1 nạp = 25 dòng hợp lệ.
2. Mỗi cặp: mua 100 tại `10.000 + 100i`; bán 100 tại `10.100 + 100i` (i=1…12).
   - Mua phí `1.500 + 15i`; bán phí `1.515 + 15i`; thuế `1.010 + 10i`.
   - Chênh gross mỗi cặp là 10.000; trừ phí/thuế còn `5.975 − 40i`.
3. Tổng 12 cặp: `12×5.975 − 40×(1+…+12) = 71.700 − 3.120 = 68.580`; cash cuối `500.000.000 + 68.580 = 500.068.580`.
4. 5 lỗi: dòng 26 Chủ nhật `non_trading_session`; 27 mã `UNKNOWN` `unknown_symbol`; 28 bán khi quantity 0 `insufficient_quantity`; 29 quantity âm `invalid_quantity`; 30 trùng `external_id` `duplicate_external_id`.
5. Nhập lại cùng tệp: 25 khóa đã có → `reimport_new = 0`.

Đáp án: rows `30/25/5`; final cash `500068580`; quantity `0`; reimport `0`.

## FX-5 · benchmark

25 cặp: 12 phiên +1%, 12 phiên −1%, 1 phiên 0; `mean_b = 0`; `var_b` mẫu = `24 × 0,0001 / 24 = 0,0001`.

Portfolio: `p = 1,2b + e + 0,00002`, với `e` nhận 6 × (+0,001) và 6 × (−0,001) trên nhóm b tăng, tương tự nhóm b giảm; `mean_e=0`, `cov(e,b)=0`.

1. Beta: `cov(p,b)/var_b = 1,2`.
2. Alpha: `(mean_p − β×mean_b) × 252 = 0,00002 × 252 = 0,00504` (0,504%/năm).
3. Active `a = p − b = 0,2b + e + 0,00002`.
   - `var(a) = 0,04×0,0001 + 0,000001 = 0,000005`.
   - `sd(a) = 0,0022360679…`; TE = `sd(a)×√252 = 0,03549648`.
   - `mean(a)=0,00002`; IR = `0,00002×252/0,03549648 = 0,14198591`.
4. TWR: tích `(1+p)`/`(1+b)`; oracle cho `twr_portfolio=-0,00123930`, `twr_benchmark=-0,00119934`, excess `-0,00003996`.
5. Flat: var_b=0 → beta `undefined/zero_variance`, TE `0`, IR `undefined/zero_variance`; cấp response vẫn `ok/null` (25 quan sát tính được, LĐ-V2-06). Short 19 cặp → `insufficient_data/insufficient_observations`.

Đáp án: beta `1.2000`; alpha `0.00504000`; TE `0.03549648`; IR `0.14198591`; excess `-0.00003996`; flat/short đúng trạng thái.

## FX-6 · giao dịch giấy

10 phiên; ABC tăng 100 mỗi phiên từ 10.000. Mỗi người vốn 100.000.000; phí 0,15%; thuế 0,1%.

**Quy tắc lô lệnh giấy:** dùng `lot_size = 100` của ABC; `quantity` phải là bội số dương của 100. Không áp cờ `allow_odd_lot` của sổ thật và không làm tròn lên/xuống. Vì vậy `150` bị từ chối `invalid_lot_size`; `150` không được coi là 100 hay 200.

**Giờ đóng cửa mô phỏng của XSTC:** `timezone = Asia/Ho_Chi_Minh`, `close_time = 14:45`. Đây là cutoff mô phỏng theo mốc xác định giá đóng cửa tại phụ lục HOSE của QĐ 22/QĐ-HĐTV ngày 16/03/2026, không phải giờ giao dịch thật. Quy tắc: đặt **trước 14:45** khớp close phiên hiện tại; đặt **bằng hoặc sau 14:45** chuyển sang phiên kế tiếp theo lịch fixture.

1. A:
   - D1 mua 100 tại 10.000; phí 1.500; cash 98.998.500.
   - D4 mua 200.000: thiếu tiền → `insufficient_cash`.
   - D5 bán 100 tại 10.400; phí 1.560; thuế 1.040; cash 100.035.900.
   - D6 15:01 mua 100, khớp D7 tại 10.600; phí 1.590; NAV cuối 100.064.310; TWR ratio `0,00065811` (hiển thị `0,07%`).
2. B:
   - D2 mua 200 tại 10.100; phí 3.030.
   - D3 ngày `2026-11-04` mua `150`: `150 % 100 = 50 ≠ 0` → `invalid_lot_size`; không khớp.
   - D7 bán 100 tại 10.600; D10 bán 100 tại 10.900; NAV cuối 100.121.595; TWR ratio `0,00121595` (hiển thị `0,12%`).
3. C:
   - D3 mua 100 tại 10.200.
   - D6 15:01 mua 100, khớp D7 tại 10.600.
   - D8 bán 100 tại 10.700; D10 bán 100 tại 10.900; NAV cuối 100.071.480; TWR ratio `0,00071480` (hiển thị `0,07%`).
4. Xếp hạng TWR: **B (0,00121595) → C (0,00071480) → A (0,00065811)**.
5. MDD lưu dạng ratio: B `0,00003030`, C `0,00001530`, A `0,00001589`; hiển thị percent 2 chữ số là `0,00%` cho cả ba. TWR/MDD trong `answers_v2.json` là **tỷ lệ**, không phải phần trăm; trường `*_display` mới là percent.
6. Hồi quy số lệnh khớp: A `3` (A1, A3, A4), B `3` (B1, B3, B4), C `4` (C1–C4); không đổi so với trước F5-05. Xếp hạng giữ **B → C → A**.

### FX-6 · ba ca biên cutoff

Ba ca này độc lập với ba tài khoản A/B/C, chỉ kiểm tra cách chọn phiên; không cộng vào NAV, TWR hay thứ hạng. Cùng đặt ngày `2026-11-03`, mua 100 ABC:

| Ca | Giờ đặt | So với 14:45 | Phiên khớp | Giá đóng cửa | Cách tính |
|---|---|---:|---|---:|---|
| `at_14_44` | `14:44` | trước cutoff | `2026-11-03` | `10100` | `14:44 < 14:45` → phiên hiện tại; close 11/03 |
| `at_14_45` | `14:45` | bằng cutoff | `2026-11-04` | `10200` | `14:45 >= 14:45` → phiên kế tiếp; close 11/04 |
| `at_14_46` | `14:46` | sau cutoff | `2026-11-04` | `10200` | `14:46 >= 14:45` → phiên kế tiếp; close 11/04 |

Kiểm tay: cả ba lệnh 100 cổ phiếu, đúng lô 100. Ca 14:44 có gross `100 × 10.100 = 1.010.000`; ca 14:45/14:46 có gross `100 × 10.200 = 1.020.000`. Oracle chỉ trả ngày/giá khớp cho ba ca này; không thêm lệnh vào tài khoản xếp hạng.

## FX-7 · cảnh báo

Điều kiện:

- `weight_above`: `value > threshold`; bằng **không** bật.
- `drawdown_below`: `value ≥ threshold`; bằng **bật**.
- `price_change`: `|value| ≥ threshold`; bằng **bật**.
- `missing_price`: bật khi true.
- `sync_failed`: bật khi `partial`/`failed`.
- Dedupe `(rule_id, session_date)`; cooldown 24h; phải về bình thường rồi vượt lại.

Kết quả:

| Ca | Kết quả |
|---|---|
| W-EQ 20,00 / W-UNDER 19,99 / W-OVER 20,01 | không / không / **bật** |
| DD-EQ 5,00 / DD-UNDER 4,99 / DD-OVER 5,01 | **bật** / không / **bật** |
| P-EQ 3,00 / P-UNDER 2,99 / P-OVER −3,01 | **bật** / không / **bật** |
| M-NO false / M-NO2 false / M-YES true | không / không / **bật** |
| S-OK success / S-PART partial / S-FAIL failed | không / **bật** / **bật** |
| W-OVER lặp D1 | suppressed `duplicate_dedupe_key` |
| W-OVER D2 20,02 | suppressed `cooldown` |
| W-OVER D2 19,00 | normal (reset) |
| W-OVER D3 20,02 | **bật** |

## Đối chiếu với oracle

`oracle.py` tính lại toàn bộ từ input và so từng trường với `answers_v2.json`. Sai lệch in theo mã ca; bản đúng thoát 0. Các số trên là mốc để TV2 kiểm ít nhất 2 ca mỗi fixture.
