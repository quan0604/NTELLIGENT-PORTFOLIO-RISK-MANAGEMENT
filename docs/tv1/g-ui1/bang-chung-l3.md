# G-UI1-IMP-2 · Bằng chứng L3 Danh mục trong khung v2

- Phiếu: G-UI1-IMP-2 (L3 Danh mục) · Nhánh: `tv1/g-ui1-danh-muc-l3`
- Nền: `main` `283497e63833094048ff059d8a4cc6753bed65ce`, tree `3d9dd4d12b1a78004ca88ac6b8609a88999e43cc` (đã gồm PR #49)
- Ứng viên mã app: `0abd8469571eb91fade6f933c39e06b55e506616`, tree `eafeff86b654518dd947487bcf111666a5ca7a40`
- Commit tài liệu này nằm sau ứng viên và không đổi mã app. SHA `HEAD` sau khi đẩy là SHA dùng để bàn giao; xem PR.
- `VITE_UI_V2` mặc định tắt (không đổi trong `Dockerfile` và `compose.yaml`).

## 1. Phạm vi đã làm

- **Tổng quan**: định giá (NAV, tiền mặt, lãi/lỗ đã và chưa thực hiện), chốt phiên, nguồn giá, danh sách giá thiếu.
- **Hiệu suất**: TWR, nạp/rút ròng, NAV đầu kỳ, bảng NAV và lợi suất theo ngày. Chọn kỳ: Ngày, 1 tháng, 3 tháng, 6 tháng, Từ đầu năm, 1 năm, Tất cả. Không dùng thư viện biểu đồ.
- **Phân bổ**: theo Mã, Loại, Ngành, kèm tiền mặt và tỷ trọng.
- **Nắm giữ**: tiền mặt, lãi/lỗ đã thực hiện, vị thế (số lượng, giá vốn bình quân, chi phí gốc, lãi/lỗ đã thực hiện).
- **Chọn danh mục**: ô ở thanh trên được nối vào danh sách API, đồng bộ với `#/danh-muc?p=<id>`.
- **Tạo danh mục**: form trong trang Danh mục, dùng CSRF của phiên; mặc định VND như v1.
- **Dữ liệu và API**: dùng `getDashboard` và `getHoldings` có sẵn; không thêm endpoint.

## 2. T10: ngày giá mới nhất và phiên kỳ vọng

- Hai ngày đều đọc từ `/prices/status`. Không có ngày cứng trong mã; chuỗi thông báo chỉ thay ngày từ API.
- Với fixture đã nghiệm thu: kho giá có đến `2026-10-23`, phiên kỳ vọng `2026-11-27`. Thông báo hiện: "Kho giá mới có đến 2026-10-23. Phiên kỳ vọng là 2026-11-27."
- Kho giá đủ thì không có thông báo (có test).

## 3. Trạng thái và định dạng

- Tải: khung xương có `role="status"` và `aria-busy`.
- Rỗng: "Chưa có danh mục", "Chưa có vị thế", "Chưa có chuỗi theo ngày", "Chưa có vị thế để phân bổ".
- Lỗi: mã HTTP chuẩn dùng nội dung L2 (401, 403, 404, 409, 413, 422, 429, 503); lỗi khác hiện thông điệp chung kèm mã yêu cầu.
- Thiếu dữ liệu: "—" kèm lý do; giá trị 0 thực hiện hiện "0,00 USD" hoặc "0,00 %", không bị coi là thiếu.
- Định dạng vi-VN: nhóm nghìn bằng dấu chấm, thập phân bằng dấu phẩy (`frontend/src/v2/portfolio/format.ts`).
- Màu và khoảng cách lấy từ token L1 (`tokens.css`); CSS riêng nằm trong `portfolio.css`.

## 4. Kết quả kiểm trên ứng viên `0abd846`

| Lệnh hoặc bộ kiểm | Kết quả |
|---|---|
| `npm test` (Vitest, toàn bộ) | 16 tệp, **170/170 ca đạt** (149 có sẵn + 21 mới) |
| `npm run build` (tsc và vite v1) | exit 0 |
| `npm run build:v2` | exit 0 |
| `npm run check:offline` | **0** tham chiếu ngoài bị cấm |
| `npm run test:e2e:typecheck` | exit 0 |
| Playwright v1, cờ tắt, stack `iprm-g-ui1-l3-off` | **14/14 PASS**, 0 skip: access 2/2, portfolio 4/4, risk 8/8 |
| Kiểm L3 trên stack cờ bật `iprm-g-ui1-l3-on` | **58/58 PASS** (xem mục 5) |

Log: `bang-chung-l3/logs/`.

## 5. Kiểm L3 trên stack cờ bật

- Stack: `VITE_UI_V2=true`, seed demo, provisioning rủi ro và giá AAPL (carry-forward 20–23/10 ở 104,00).
- Dữ liệu: danh mục USD tạo qua API; nạp 1.000,00 ngày 13/10; mua 5 AAPL giá 100,00, phí 2,00 ngày 14/10; và một danh mục trống.
- Ca đã kiểm (sáng và tối, desktop 1280×720 và mobile 390×844):
  - Ô chọn danh mục bật và liệt kê đúng danh mục.
  - Tổng quan: NAV `1.018,00 USD`, tiền mặt `498,00 USD`, thông báo T10 đúng ngày API.
  - Hiệu suất kỳ Tất cả: TWR `+1,80 %`.
  - Phân bổ: AAPL `520,00 USD`.
  - Nắm giữ: số lượng `5,00`, giá vốn bình quân `100,40 USD` (gồm phí), chi phí gốc `502,00 USD`.
  - Không hiện "Dữ liệu mô phỏng" cho danh mục thật; không cuộn ngang ở 390 px.
  - Danh mục trống: "Chưa có vị thế", NAV có lý do, T10 vẫn hiện từ API.
  - Không có lỗi JavaScript trên trang.
- Kết quả đầy đủ: `bang-chung-l3/logs/l3-qa-results.json`.

## 6. Ảnh bằng chứng

Trong `bang-chung-l3/anh-l3/`:

- `l3-sang-desktop.png`, `l3-toi-desktop.png`: 1280 px, toàn trang.
- `l3-sang-390.png`, `l3-toi-390.png`: 390 px, toàn trang.

Ảnh không có email, avatar hay thông tin tài khoản. Trên ảnh mobile, bảng lợi suất và bảng nắm giữ cuộn ngang trong thẻ; trang không cuộn ngang. Thanh điều hướng dưới xuất hiện giữa trang là đặc tính của ảnh toàn trang.

## 7. Điểm cần DO/Leader biết

1. **Nhãn ngày của Nắm giữ**: "Tại ngày chốt" lấy `as_of` của API holdings, mặc định là hôm nay (30/11/2026). Tổng quan và phân bổ dùng ngày chốt 23/10. Đây là hành vi API, v1 cũng hiển thị như vậy; lượt này không đổi.
2. **Bảng trên mobile**: cuộn ngang trong thẻ, trang không cuộn ngang. Nếu cần xếp dọc, làm ở lượt sau.
3. **T10 "Phiên kỳ vọng là 2026-11-27"**: hiển thị theo API, không sửa ngày. Quyết định giữ hay đổi thuộc DO/Leader.
4. **Tạo danh mục trong v2 dùng VND mặc định**, giống v1; không thêm lựa chọn tiền tệ trong lượt này.

## 8. Trạng thái

- Đã đẩy nhánh, mở PR Draft: xem PR.
- CI: chưa có kết quả tại thời điểm viết; DO phát QA chéo cho TV3 chỉ khi CI xanh đúng SHA.
- Ready và merge: chờ Chủ dự án.
