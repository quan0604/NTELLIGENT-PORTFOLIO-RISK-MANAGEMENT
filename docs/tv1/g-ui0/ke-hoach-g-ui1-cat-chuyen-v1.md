# G-UI0 · Kế hoạch dựng G-UI1 và phương án cắt chuyển từ v1

**Phiếu:** G-UI0-IMP-02 và IMP-03 · **Nền:** `4f72a2c3ab6e715a4137b09df22adef56e1d12bb`
**Phạm vi tài liệu này:** kế hoạch cho G-UI1 (frontend v2) và PR cắt chuyển riêng. Không thực hiện G-UI1 trong phiếu này.

## 1. Điều kiện mở G-UI1

Phát phiếu G-UI1-IMP-1 sau khi TV3 QA chéo PASS, Chủ dự án duyệt hình ảnh qua Leader, Leader ra verdict, Chủ dự án cho phép merge G-UI0 và CI trên main đạt.

G-UI1 dựng khung giao diện mới và đạt tương đương luồng v1. T27/G-UI2 tích hợp đa thị trường, đa tiền tệ trên API v2 đã có tại nền. T30/G-UI3 đối chiếu fixture chuẩn cho so sánh chỉ số và nhập sao kê. Leader đã duyệt quy tắc alpha hai chữ số lẻ (hồ sơ 29, xác nhận lại ở hồ sơ 48). DO đã chốt `Asia/Ho_Chi_Minh` cho thời điểm lô nhập.

## 2. Phạm vi và cấu trúc G-UI1

**Công nghệ giữ như v1** để tránh đổi nhiều thứ cùng lúc: React 19, TypeScript, Vite 8, Vitest, Playwright (xem `frontend/package.json`). LĐ-UI-06 cho phép router có lazy loading ở L1. Trình Leader đánh giá thư viện biểu đồ trước G-UI2, kèm giấy phép dùng thương mại, dung lượng gói và hỗ trợ hai chủ đề. Thư viện gọi API hoặc bảng dữ liệu chỉ bổ sung khi có lý do. Hồ sơ mỗi phụ thuộc ghi lý do, giấy phép và dung lượng.

**Vị trí mã:** G-UI1 nằm trong `frontend/` nhưng đi sau cờ tính năng, để v1 chạy nguyên trạng cho đến khi cắt chuyển. Đề xuất đặt trong `frontend/src/v2/`, cờ `VITE_UI_V2` mặc định tắt.

**Token (LĐ-UI-07):** trong G-UI0 dùng `docs/tv1/g-ui0/src/tokens.css`. Khi làm L1, chuyển nguồn này vào `frontend/src/v2/tokens.css` và cập nhật bộ sinh, bộ kiểm và liên kết CSS để cùng dùng nguồn đó.

**Thứ tự lát cắt (mỗi lát có kiểm riêng):**

| Lát | Nội dung | Nguồn đối chiếu | Kiểm |
|---|---|---|---|
| L1 | Khung: topbar, sidebar, thanh điều hướng dưới (mobile), chuyển tối/sáng, token | nguyên mẫu 01 | Vitest cho định dạng số; ảnh chụp 4 tổ hợp khung |
| L2 | Trạng thái dùng chung: đang tải, rỗng, lỗi, thiếu dữ liệu, 403/404, 429, 503 | nguyên mẫu mục “Trạng thái” | Playwright mỗi trạng thái; kiểm câu “—” kèm lý do |
| L3 | Danh mục v1, tổng quan, nắm giữ, hiệu suất và phân bổ | App và API v1 tại SHA nền | So cùng fixture danh mục USD của v1 |
| L4 | Giao dịch sổ thật theo luồng v1, lỗi gắn vào ô và gửi lại yêu cầu | Playwright danh mục và giao dịch v1 | Mất phản hồi, idempotency, lỗi số dư và ngoài phiên |
| L5 | Rủi ro danh mục và hồ sơ rủi ro | Màn v1, `frontend/e2e/risk.e2e.ts` | Ca ngắn lịch sử, thiếu giá, NAV bằng 0, tương quan và 404 |
| L6 | Đăng nhập, phiên, quản trị và quyền truy cập | Màn 11, `frontend/e2e/access.e2e.ts` | Quyền quản trị, phiên và đăng xuất |

**Các cổng tích hợp sau G-UI1**

| Cổng | Phạm vi tích hợp | Ca đối chiếu |
|---|---|---|
| T27/G-UI2 | Đa thị trường, đa tiền tệ, giao dịch v2 | FX-1…3, `asset_id`, `fx_exchange`, 409 thiếu số dư và phản hồi kèm `currency` |
| T30/G-UI3 | Sao kê, chỉ số tham chiếu, bảng giá và theo dõi | FX-4/5 và [ca mô phỏng nguyên mẫu](fixtures/ui-preview-cases.json) |
| T33/G-UI4 | Cảnh báo, thông báo, giao dịch giấy | FX-6/7 |
| T36/G-UI5 | Báo cáo, AI và tin tức | FX-8, miễn trừ nguyên văn và hạn mức 20 lượt |

## 3. Luồng v1 phải kiểm hồi quy

Đây là bộ ca v1 hiện có trong `frontend/e2e/` và `frontend/src/`. G-UI1 phải pass toàn bộ trên giao diện v2 với cùng dữ liệu, trước khi cắt chuyển.

| Mã ca | Nội dung | Tệp |
|---|---|---|
| T17-13a/d/e | Tạo danh mục, nạp, mua, Dashboard, bán | `frontend/e2e/portfolio.e2e.ts` |
| T17-13b/d/e | Quản trị viên xem đủ ba phần qua HTTPS và tải lại | `frontend/e2e/access.e2e.ts` |
| T17-13c | Người dùng thường vào quản trị rồi đăng xuất | `frontend/e2e/access.e2e.ts` |
| T07 (a) | Mất phản hồi sau khi API ghi và gửi lại cùng yêu cầu (idempotency) | `frontend/e2e/portfolio.e2e.ts` |
| T07 (b) | Danh mục trống, form lỗi và mua ngoài phiên | `frontend/e2e/portfolio.e2e.ts` |
| T10 | Dashboard hiển thị vị thế có phiên thiếu giá | `frontend/e2e/portfolio.e2e.ts` |
| T13 (×8) | Rủi ro: từ chi tiết và từ Dashboard; 20 lợi suất; lịch sử ngắn; thiếu giá; NAV bằng 0; 21 mã và heatmap; 404 | `frontend/e2e/risk.e2e.ts` |

Tổng cộng 14 ca Playwright, khớp với mục “giữ đủ 14 ca của v1” trong `Ke_hoach_v2/05` (T37).

**Kiểm đơn vị v1 hiện có** cần chạy lại trên G-UI1 khi dùng chung logic: `dashboard.test.ts`, `dashboard-source.test.ts`, `portfolio-ledger.test.ts`, `risk-contract.test.tsx`, `client.test.ts`, `transactions.test.ts`, `AdminPage.test.tsx`, `App.shell.test.tsx`, `health.test.ts`.

**Đối chiếu API v2 tại T27/G-UI2**
- Danh mục USD v1 phải hiển thị như v1.0: `cash` vẫn là chuỗi Decimal, không đổi ý nghĩa (MT-03-02…05).
- Đa tiền: `cash` không được coi là tổng quy đổi; tổng lấy từ `cash_total_base` (ví dụ 37.700.000 ₫).
- Thiếu tỷ giá: tổng hiện “—”, không hiện 0.
- Lệnh mua ngoài phiên vẫn báo lỗi đúng `non_trading_session`.

## 4. Phương án cắt chuyển (PR riêng)

Cắt chuyển là **PR riêng**, không gộp với PR thiết kế hay PR G-UI1.

1. **PR thiết kế (phiếu này):** chỉ thêm `docs/tv1/g-ui0/`. Không đổi `frontend/`, không đổi `openapi.yaml`.
2. **PR G-UI1 theo lát (L1…L6):** phát triển sau cờ `VITE_UI_V2`; đưa vào nhánh tính năng và mở PR Draft.
3. **PR cắt chuyển:** đổi tuyến mặc định sang giao diện mới và xóa mã giao diện cũ theo LĐ-UI-03 sau khi đạt các điều kiện ở mục 5.

**Rollback:** trước khi cắt chuyển, tắt cờ và build lại. Sau khi cắt chuyển, dùng bản build trước cắt chuyển hoặc revert PR cắt chuyển; tag `v1.0` giữ bản nộp v1.

## 5. Điều kiện để cắt chuyển

Cắt chuyển chỉ khi **đồng thời** đạt:

- 14 ca Playwright v1 pass trên v2 với cùng fixture; không ca nào bị bỏ đi để đạt.
- Mọi lát L1…L6 đã có biên bản QA chéo TV3 và CI xanh trên đúng SHA ứng viên.
- Các luồng v1 đang cắt đã đối chiếu hợp đồng, quyền truy cập và dữ liệu thử.
- Chủ dự án đã duyệt gói hình ảnh qua Leader và cho phép chuyển Ready/merge.

## 6. Rủi ro và cách giảm

| Rủi ro | Mức | Cách giảm |
|---|---|---|
| T27 cần chạy thực tế lỗi số dư v2 | trung bình | Giữ ca 409 kèm `currency` và ca fallback của phản hồi v1 trong phiếu T27 |
| Fixture chuẩn cho alpha và sample | trung bình | Dùng fixture mô phỏng để rà nguyên mẫu; TV3 cung cấp fixture chuẩn cho QA runtime T30 |
| Hai giao diện song song gây nhầm lẫn | thấp | Cờ tính năng, nhãn “v2 · nguyên mẫu” chỉ trong bản thử |
| Phông chữ khác nhau giữa máy | thấp | Dùng ngăn xếp phông hệ thống; kiểm trên Windows và macOS trước cắt chuyển |
| Bảng dài trên màn hẹp | thấp | Nguyên mẫu đã đổi bảng thành thẻ; G-UI1 kiểm với 100 mã và 20 dòng mẫu |

## 7. Việc tiếp theo, theo thứ tự

1. Leader trình `index.html` để Chủ dự án duyệt hình ảnh, kèm biên bản.
2. Mở phiếu G-UI1 L1 khi đủ các điều kiện ở mục 1.
3. Đưa ca giao dịch v2 vào phiếu T27. Đưa quyết định alpha đã duyệt và fixture chuẩn của TV3 vào phiếu T30.
