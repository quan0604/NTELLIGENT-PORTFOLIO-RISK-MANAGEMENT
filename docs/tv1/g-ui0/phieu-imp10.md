# Phiếu G-UI0-IMP-10 đến IMP-14 · Phiếu chuyển giao

**Nguồn:** phiếu G-UI0-IMP-10 "Sửa các phát hiện QA trên nguyên mẫu" · **Nhánh:** `tv1/g-ui0-imp04-ung-vien-qa` · **PR:** #47 (Draft, giữ nguyên)
**Kết quả kiểm tĩnh:** `check.py` exit 0 · **SHA phát hành:** `<điền SHA sau khi CI xanh>`

Tệp này gồm hai phần. Phần A là phiếu tái kiểm cho TV3, phát dưới mã **G-UI0-QAC-4**, chỉ khi CI PASS trên đúng SHA ở trên. Phiếu QAC-3 chưa phát nên nội dung được gộp vào phần A. Phần B là phiếu nháp cho T27/G-UI2, **chưa phát**, chờ Leader xác nhận phạm vi.

**Đính chính (IMP-14):** phiếu và hồ sơ trước đây ghi cách hiểu `1.500` = 1,5 USD là chỉ đạo của Leader. Không có chỉ đạo đó trong hồ sơ. Đây là đề xuất của TV1 ở IMP-12, và đã được thay bằng quy ước vi-VN LĐ-UI-08 ở IMP-14: `1.500` = 1500.

---

## Phần A · Phiếu G-UI0-QAC-4: tái kiểm IMP-10 đến IMP-14 cho TV3

**Trạng thái:** CHƯA PHÁT. Điều kiện phát: toàn bộ CI PASS trên đúng SHA ở đầu tệp. Lưu ý: `.github/workflows/ci.yml` không chạy kiểm g-ui0, nên CI xanh không chứng minh gói nguyên mẫu đạt. TV3 chạy `check.py` và kiểm Chrome như dưới đây.

**Phạm vi tái kiểm**

1. **Màn 04 · quy ước vi-VN cho các ô số (LĐ-UI-08, IMP-14)**
   - Dấu chấm là nhóm nghìn, dấu phẩy là phần thập phân. Giới hạn theo trường: giá USD tối đa 4 chữ số lẻ; số tiền USD tối đa 2 chữ số lẻ; số lượng tối đa 6 chữ số lẻ.
   - Hợp lệ: `1.500` và `1.500,00` → 1500; `1,5` và `1,500` → một phẩy năm; `104.125` → 104125; `104,125` → 104 phẩy 125; `1.500.000,25` → 1500000,25.
   - Báo lỗi cạnh ô: `1.5` và `104.12345` sai định dạng nhóm nghìn, kèm gợi ý “Dùng dấu phẩy cho phần thập phân, ví dụ 1,5”; `104,12345` vượt 4 chữ số lẻ.
   - Khi rời ô hợp lệ, số được chuẩn hóa theo trường và dòng “Xem trước” hiện ngay bên dưới. Số trong dòng xem trước là đúng số dùng để tính phí và thuế.
   - Lỗi giá hoặc số lượng: phí và thuế hiện `—`. Nhập lại giá trị hợp lệ: tính lại ngay.
   - Gợi ý cũ về `1.500` (IMP-12) đã gỡ.
2. **Màn 04 · đổi tiền (F-04, kết quả A):** `Số tiền nguồn` `50,00` USD và tỷ giá `25.400` cho tiền đích `1.270.000 ₫`. `50.00` báo lỗi. Kiểm tĩnh; kết quả B thuộc Phần B.
3. **Màn 05 · nhập tệp (IMP-14):** `413 · file_too_large` ghi giới hạn **2 MB (2.097.152 byte)**. `413 · payload_too_large` là ngưỡng **3 MB của Nginx**, ghi riêng và không phải giới hạn tệp.
4. **Màn 08 · F-05 và IMP-13 · ca A2 FX-6**
   - Nhãn “Phiên dự kiến”, ngày `05/11/2026`; không còn ngày 27/11 hay 28/11 của bản trước.
   - Lệnh A2: “Từ chối — thiếu số dư (reject_reason = insufficient_cash). Không có giao dịch khớp.” Phí dự kiến nếu khớp `3.090.000 ₫` (200000 × 10300 × 0,0015).
   - Nhãn cutoff: `close_time 14:45 (Asia/Ho_Chi_Minh)`; `cutoff_rule` theo schema.
   - Ca VCB 150 cổ phần (minh họa riêng, không lấy từ FX-6): thông báo “150 cổ phần không đủ lô 100…”, phí `14.175 ₫`.
5. **Màn 08 · bảng xếp hạng (IMP-13):** Thành viên B (hạng 1), C (hạng 2), A (hạng 3); số lệnh khớp `3`, `4`, `3` theo `expect.filled_counts` của FX-6. TWR và MDD hiển thị `—` vì fixture không có. Không còn nhãn “Nhóm A”, “Nhóm C”, “Bạn”.
6. **Màn 09, 10 và trang thành phần · miễn trừ AI (IMP-14):** câu miễn trừ khớp nguyên văn với câu backend trong `docs/hop-dong/openapi.yaml` và ví dụ trong `docs/hop-dong/mau/v2.json`. `v2.json` có trên nhánh, không có trên `main`; đối chiếu này ghi rõ điều đó. `check.py` tự kiểm.
7. **IMP-11 · màn 08 lệnh giấy:** trạng thái Từ chối, `reject_reason = insufficient_cash`; phí minh họa `14.175 ₫`, ghi là dữ liệu minh họa.
8. **IMP-11 · màn 04 thiếu số dư:** ca mua gắn vào ô Số lượng (`details[0].field = quantity`); ca đổi tiền gắn vào ô Số tiền nguồn (`details[0].field = amount`).
9. **Ma trận và build · F-06, F-07:** chuỗi thông báo khớp `ma-tran-ui-api-g-ui0.md` mục 5.4; build hai lần sạch cho 47 tệp (46 HTML của build, 1 báo cáo của check) giống hệt từng byte; phiên bản CSS = hash của `tokens.css` + `app.css`.

**Lệnh kiểm**

```powershell
python -B docs/tv1/g-ui0/src/build.py
python -B docs/tv1/g-ui0/src/check.py
```

Kết quả kỳ vọng: `check.py` exit 0; 64/64 độ tương phản; 44/44 cấu trúc; dòng `Quy tắc IMP-10/11/12/13` đạt (IMP-14 kiểm trong cùng khối).

**Ca Chrome (bắt buộc)**

Bốn ca, chạy trên mỗi biến thể trong bảng. Gõ bằng bàn phím thật, rời ô bằng Tab, chụp ảnh sau khi rời ô.

- **Ca A · màn 08, lệnh A2:** nhãn “Phiên dự kiến” `05/11/2026`; lệnh A2 Từ chối, `reject_reason = insufficient_cash`, không có giao dịch khớp; phí dự kiến nếu khớp `3.090.000 ₫`; ca VCB 150 có nhãn minh họa riêng và lỗi “không đủ lô 100”.
- **Ca B · màn 08, bảng xếp hạng:** Thành viên B, C, A (hạng 1 đến 3); số lệnh khớp `3`, `4`, `3`; TWR và MDD là `—`.
- **Ca C · màn 04, giá USD (LĐ-UI-08):** gõ lần lượt `1.500`, `1.500,00`, `1,5`, `1.5`, `104.12345`. Mỗi lần ghi dòng xem trước (`1.500,00 USD`, `1.500,00 USD`, `1,50 USD`) hoặc lỗi cạnh ô (`1.5` và `104.12345` cùng hiện “Dùng dấu phẩy cho phần thập phân, ví dụ 1,5”). Phí và thuế khớp số trong dòng xem trước; lỗi thì hiện `—`.
- **Ca D · màn 04, số lượng và đổi tiền:** số lượng `0,000001` hợp lệ, `1.5` báo lỗi, `0` → phí `—`; số tiền nguồn `50,00` hợp lệ, `50.00` báo lỗi.

| # | Biến thể | Ca |
|---|---|---|
| 1 | Sáng, desktop | A, B, C, D |
| 2 | Sáng, mobile | A, B, C, D |
| 3 | Tối, desktop | A, B, C, D |
| 4 | Tối, mobile | A, B, C, D |

**Cách báo kết quả:** mỗi dòng ghi PASS/FAIL, SHA, biến thể, và đính kèm ảnh chụp vào `docs/tv1/g-ui0/anh-kiem-imp14/`.

**Việc còn mở (không chặn tái kiểm)**
- MT-06-10: TV2 xác nhận trường mang thông báo `insufficient_cash`. Hợp đồng liệt kê cho lệnh mua và rút tiền; lệnh giấy chưa được liệt kê.
- Biểu phí lệnh giấy: TV2 và TV3 xác nhận, A2 dùng 0,0015 (FX-6) còn ca VCB minh họa dùng 0,001.
- TWR và MDD: fixture FX-6 không có. TV3 xác nhận nguồn hoặc giữ `—`.
- Hồ sơ LĐ-UI-08 (nguồn chữ của quy ước vi-VN) không có trong repo; Leader đối chiếu với hồ sơ của Leader.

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
6. Chuỗi nhập liệu trên màn 04: giữ đúng giá trị khi gửi, không làm tròn thêm. Theo LĐ-UI-08, chuỗi gửi là số đã chuẩn hóa (ví dụ `50,00` → 50), không phải chuỗi gõ.

**Điều kiện phát:** Leader xác nhận phạm vi T27/G-UI2 có nhận ca B, và chỉ rõ người chạy (TV1, TV2 hay T27).
