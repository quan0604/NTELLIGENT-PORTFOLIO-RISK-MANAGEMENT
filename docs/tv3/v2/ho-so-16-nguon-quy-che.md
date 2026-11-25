# Hồ sơ 16 · Nguồn quy chế lô, bước giá, biên độ

**Mục đích:** để TV2 đối chiếu trực tiếp điều khoản và phụ lục của HOSE/HNX/UPCoM với các giá trị dùng trong đặc tả và fixture T24. Ngày tra cứu: **23/11/2026**.

## 1. HOSE và HNX

- **Văn bản:** Quyết định **22/QĐ-HĐTV ngày 16/03/2026** của Hội đồng thành viên Sở Giao dịch Chứng khoán Việt Nam, ban hành Quy chế Niêm yết và giao dịch chứng khoán niêm yết.
- **Hiệu lực:** **16/03/2026**; thay thế Quyết định 22/QĐ-HĐTV ngày 18/4/2025.
- **Toàn văn:** [TVPL – QĐ 22/2026](https://thuvienphapluat.vn/van-ban/Chung-khoan/Quyet-dinh-22-QD-HDTV-2026-Quy-che-Niem-yet-va-giao-dich-chung-khoan-niem-yet-699119.aspx); bản tra cứu thứ hai: [LuatVietnam – QĐ 22/2026](https://luatvietnam.vn/chung-khoan/quyet-dinh-22-qd-hdtv-2026-ban-hanh-quy-che-niem-yet-va-giao-dich-chung-khoan-430733-d1.html).

### Phụ lục A · Đối chiếu điều khoản HOSE/HNX

| Nội dung | Điều khoản áp dụng | HOSE | HNX | Dùng trong IPRM |
|---|---|---|---|---|
| Đơn vị giao dịch / lô chẵn | **Điều 29** và phụ lục kèm Quy chế | `100` | `100` | `lot_size = 100` |
| Bước giá | **Điều 30** và phụ lục kèm Quy chế | `10 / 50 / 100` VND theo vùng giá | `100` VND | `tick_rules` theo `exchange` + `effective_from` |
| Biên độ dao động giá | **Điều 31** và phụ lục kèm Quy chế | `±7%` | `±10%` | `price_band`, chỉ áp cho lệnh giấy |

**Cách đối chiếu:** mở toàn văn QĐ 22/2026, đối chiếu Điều 29–31 và phụ lục thông số giao dịch của từng sàn. Bảng trên là bản trích yếu để đối chiếu số, không phải bản sao toàn văn; khi có khác biệt giữa bảng và toàn văn, toàn văn là nguồn quyết định.

## 2. UPCoM

- **Văn bản:** Quyết định **23/QĐ-HĐTV ngày 18/03/2026** của Hội đồng thành viên Sở Giao dịch Chứng khoán Việt Nam, ban hành Quy chế Đăng ký và quản lý giao dịch chứng khoán chưa niêm yết.
- **Hiệu lực:** **18/03/2026**.
- **Toàn văn:** [TVPL – QĐ 23/2026](https://thuvienphapluat.vn/van-ban/Chung-khoan/Quyet-dinh-23-QD-HDTV-2026-Quy-che-Dang-ky-va-quan-ly-giao-dich-chung-khoan-chua-niem-yet-699113.aspx).

### Phụ lục B · Đối chiếu điều khoản UPCoM

| Nội dung | Điều khoản áp dụng | UPCoM | Dùng trong IPRM |
|---|---|---|---|
| Đơn vị giao dịch / lô chẵn | **Điều 17** và phụ lục kèm Quy chế | `100` | `lot_size = 100` |
| Bước giá | **Điều 18** và phụ lục kèm Quy chế | `100` VND | `tick_rules` |
| Biên độ dao động giá | **Điều 19** và phụ lục kèm Quy chế | `±15%` | `price_band`, chỉ áp cho lệnh giấy |

UPCoM dùng `exchange_mic = HSTC`, `board = XHNX`; `XHNX` là segment của HSTC, không phải MIC riêng.

## 3. Điểm TV2 cần xác nhận

1. Số hiệu và ngày hiệu lực của QĐ 22/2026 và QĐ 23/2026.
2. Điều 29–31 (HOSE/HNX) và Điều 17–19 (UPCoM) có đúng là các điều quy định lô, bước giá, biên độ tại bản toàn văn TV2 tra cứu.
3. Bảng phụ lục của từng sàn khớp giá trị `100`, `10/50/100` hoặc `100`, và `±7%`/`±10%`/`±15%`.
4. Nếu TV2 thấy số hiệu phụ lục khác, ghi rõ số phụ lục và cập nhật [đặc tả](../../../Ke_hoach_v2/02_Dac_ta_nghiep_vu_v2.md) cùng fixture trước khi đóng CA-T24-02.
