# Phiếu G-UI0-IMP-10 và IMP-11 · Phiếu chuyển giao

**Nguồn:** phiếu G-UI0-IMP-10 "Sửa các phát hiện QA trên nguyên mẫu" · **Nhánh:** `tv1/g-ui0-imp05-sua-qa` → push `refs/heads/tv1/g-ui0-imp04-ung-vien-qa` · **PR:** #47 (Draft, giữ nguyên)
**Kết quả kiểm tĩnh:** `check.py` exit 0 · **SHA phát hành:** `<điền SHA sau khi push>`

Tệp này gồm hai phần. Phần A là phiếu tái kiểm cho TV3, chỉ phát khi CI xanh đúng SHA ở trên. Phần B là phiếu nháp cho T27/G-UI2, **chưa phát**, chờ Leader xác nhận phạm vi.

---

## Phần A · Phiếu QAC-3: tái kiểm IMP-10 đến IMP-13 cho TV3

**Trạng thái:** CHƯA PHÁT. Điều kiện phát: toàn bộ CI PASS trên đúng SHA ở đầu tệp. Lưu ý: `.github/workflows/ci.yml` không chạy kiểm g-ui0, nên CI xanh không chứng minh gói nguyên mẫu đạt. TV3 chạy `check.py` và kiểm Chrome như dưới đây.

**Phạm vi tái kiểm**

1. **Màn 04 · F-01 đến F-03** (đơn giá và số lượng)
   - Đơn giá USD nhận tối đa 4 chữ số thập phân; chấp nhận `104.125` và `104,125`.
   - Lỗi hiện cạnh ô giá hoặc ô số lượng khi dữ liệu sai.
   - Khi giá hoặc số lượng trống, bằng 0, âm, sai định dạng: phí và thuế hiện `—`.
   - Nhập lại giá trị hợp lệ: phí và thuế tính lại ngay.
   - Chạy bốn biến thể Chrome: sáng/tối × desktop/mobile.
2. **Màn 08 · F-05 và IMP-13 · ca A2 FX-6** (ca A trong bảng Chrome)
   - Nhãn “Phiên dự kiến”, ngày `05/11/2026`; không còn ngày 27/11 hay 28/11 của bản trước.
   - Lệnh A2: “Từ chối — thiếu số dư (reject_reason = insufficient_cash). Không có giao dịch khớp.” Phí dự kiến nếu khớp `3.090.000 ₫` (200000 × 10300 × 0,0015).
   - Nhãn cutoff: `close_time 14:45 (Asia/Ho_Chi_Minh)`; `cutoff_rule` theo schema.
   - Ca VCB 150 cổ phần (minh họa riêng, không lấy từ FX-6): thông báo “150 cổ phần không đủ lô 100…”, phí `14.175 ₫`, không còn “Lệnh vẫn được gửi”.
3. **Ma trận và build · F-06, F-07**
   - Chuỗi thông báo UI khớp `ma-tran-ui-api-g-ui0.md` mục 5.4.
   - Build hai lần sạch cho cùng 47 tệp giống hệt từng byte; phiên bản CSS = hash của `tokens.css` + `app.css`.
4. **Đổi tiền · F-04, kết quả A** (kiểm tĩnh, không thuộc phiếu này khi chưa có kết quả B)
5. **IMP-11 · màn 04 số lượng:** `1,5`, `1.5`, `0.000001` hợp lệ; `1.0000001`, `0`, trống, `-1`, `abc`, phần nguyên 13 chữ số báo lỗi cạnh ô, phí và thuế `—`; nhập lại tính lại.
6. **IMP-11 · màn 04 thiếu số dư:** ca mua gắn vào ô Số lượng (`details[0].field = quantity`); ca đổi tiền gắn vào ô Số tiền nguồn (`details[0].field = amount`).
7. **IMP-11 · màn 08 lệnh giấy:** trạng thái Từ chối, `reject_reason = insufficient_cash`; phí minh họa `14.175 ₫`, ghi là dữ liệu minh họa.
8. **IMP-13 · màn 08 bảng xếp hạng** (ca B trong bảng Chrome): thứ tự Thành viên B (hạng 1), C (hạng 2), A (hạng 3); số lệnh khớp `3`, `4`, `3` theo `expect.filled_counts` của FX-6. TWR và MDD hiển thị `—` vì fixture không có. Không còn nhãn “Nhóm A”, “Nhóm C”, “Bạn”.
9. **IMP-13 · giá USD sau khi rời ô** (ca C trong bảng Chrome): gõ `1.500`, rời ô, xác nhận hiển thị `1,500`; gợi ý “1.500 USD được hiểu là 1,5 USD. Một nghìn năm trăm USD nhập 1500 hoặc 1.500,00.” hiện cạnh ô. Kiểm hồi quy `104.125`, `1500` và `1.500,00`.

**Lệnh kiểm**

```powershell
python -B docs/tv1/g-ui0/src/build.py
python -B docs/tv1/g-ui0/src/check.py
```

Kết quả kỳ vọng: `check.py` exit 0; 64/64 độ tương phản; 44/44 cấu trúc; dòng `Quy tắc IMP-10` đạt.

**Ca Chrome (bắt buộc)**

Bốn ca, chạy trên mỗi biến thể trong bảng:
- **Ca A · màn 08, lệnh A2:** nhãn “Phiên dự kiến” `05/11/2026`; lệnh A2 Từ chối, `reject_reason = insufficient_cash`, không có giao dịch khớp; phí dự kiến nếu khớp `3.090.000 ₫`; ca VCB 150 có nhãn minh họa riêng và lỗi “không đủ lô 100”.
- **Ca B · màn 08, bảng xếp hạng:** Thành viên B, C, A (hạng 1 đến 3); số lệnh khớp `3`, `4`, `3`; TWR và MDD là `—`.
- **Ca C · màn 04, USD sau khi rời ô:** gõ `1.500` → rời ô → `1,500`; gõ `1500` → `1500`; gõ `1.500,00` → `1500,00`; gõ `104.125` → `104,125`. Gợi ý cạnh ô hiện đúng.
- **Ca D · màn 04, số lượng và lỗi:** `104,125` hợp lệ; `104.12345` báo lỗi; số lượng `0` → phí `—`.

| # | Biến thể | Ca |
|---|---|---|
| 1 | Sáng, desktop | A, B, C, D |
| 2 | Sáng, mobile | A, B, C, D |
| 3 | Tối, desktop | A, B, C, D |
| 4 | Tối, mobile | A, B, C, D |

**Cách báo kết quả:** mỗi dòng ghi PASS/FAIL, SHA, biến thể, và đính kèm ảnh chụp vào `docs/tv1/g-ui0/anh-kiem-imp13/` (ca A, B, và ca C sau khi rời ô).

**Việc còn mở (không chặn tái kiểm)**
- MT-06-10: TV2 xác nhận trường mang thông báo `insufficient_cash`. Hợp đồng liệt kê cho lệnh mua và rút tiền; lệnh giấy chưa được liệt kê.
- Biểu phí lệnh giấy: TV2 và TV3 xác nhận, A2 dùng 0,0015 (FX-6) còn ca VCB minh họa dùng 0,001.
- TWR và MDD: fixture FX-6 không có. TV3 xác nhận nguồn hoặc giữ `—`.
- Phiên ngày 27/11 đã bỏ khỏi màn 08 (A2 dùng phiên 05/11 của fixture), nên mục F5-05 không còn áp dụng cho màn 08.

---

## Phần B · Phiếu nháp T27/G-UI2: MT-06-09, ca tương tác và API

**Trạng thái:** NHÁP, CHƯA PHÁT. **Chờ Leader xác nhận phạm vi.** Không gửi cho T27/G-UI2 cho đến khi Leader xác nhận.

**Bối cảnh:** Kết quả A (kiểm tĩnh trong G-UI0) đã đạt. Kết quả B là kiểm nhập liệu và gọi API thật trên `POST /api/v1/portfolios/{portfolio_id}/transactions` với `fx_exchange`.

**Ca cần kiểm (dự kiến)**

1. Nhập `fx_from = USD`, `fx_to = VND`, `fx_rate = 25400`, `amount = 50.00`: tiền đích `1.270.000 ₫`, phí tính theo USD.
2. `fx_to` trùng `fx_from`: API trả lỗi đầu vào (`422`), không tạo giao dịch.
3. `fx_rate` âm hoặc quá 8 chữ số thập phân: `422`.
4. Thiếu tỷ giá khi cần quy đổi: `422 missing_fx` (theo chi tiết lỗi trong hợp đồng).
5. Làm tròn: USD 2 lẻ, VND 0 lẻ, ROUND_HALF_UP, một lần duy nhất.
6. Chuỗi nhập liệu trên màn 04: giữ đúng giá trị khi gửi, không làm tròn thêm.

**Điều kiện phát:** Leader xác nhận phạm vi T27/G-UI2 có nhận ca B, và chỉ rõ người chạy (TV1, TV2 hay T27).
