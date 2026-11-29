# G-UI0 · Kế hoạch dựng G-UI1 và phương án cắt chuyển từ v1

**Phiếu:** G-UI0-IMP-02 · **Nền:** `4f72a2c3ab6e715a4137b09df22adef56e1d12bb`
**Phạm vi tài liệu này:** kế hoạch cho G-UI1 (frontend v2) và PR cắt chuyển riêng. Không thực hiện G-UI1 trong phiếu này.

## 1. Điều kiện mở G-UI1

Chỉ mở G-UI1 khi đủ cả bốn điều kiện:

1. **Chủ dự án duyệt hình ảnh** 44 tổ hợp qua Leader, có biên bản. Duyệt riêng từng màn, không duyệt chung.
2. **Quyết định của Leader** cho các điểm trong `ma-tran-ui-api-g-ui0.md` mục 4: quy tắc alpha 2 lẻ (MT-05-07), múi giờ hiển thị thời điểm lô nhập (MT-09-01).
3. **Hợp đồng và runtime** cho các trường v2 mà màn 04 và 05 cần: `asset_id`, `fx_exchange`, `currency` của lỗi `insufficient_cash`, `ImportBatch.file_name`, `created_at`, `sample`. Nếu runtime chưa có, G-UI1 chỉ được dựng bằng fixture hợp đồng và phải ghi rõ trong báo cáo.
4. **Fixture QA** cho ca alpha = `"0.00000000"`, `sample = []` và mảng trên 20 dòng (F7-11, F7-12).

## 2. Phạm vi và cấu trúc G-UI1

**Công nghệ giữ như v1** để tránh đổi nhiều thứ cùng lúc: React 19, TypeScript, Vite 8, Vitest, Playwright (xem `frontend/package.json`). Không thêm thư viện biểu đồ trong G-UI1 trừ khi Leader duyệt; biểu đồ dựng bằng SVG như nguyên mẫu.

**Vị trí mã:** G-UI1 nằm trong `frontend/` nhưng đi sau cờ tính năng, để v1 chạy nguyên trạng cho đến khi cắt chuyển. Đề xuất đặt trong `frontend/src/v2/`, cờ `VITE_UI_V2` mặc định tắt.

**Token:** `docs/tv1/g-ui0/src/tokens.css` là nguồn duy nhất cho màu, chữ, khoảng cách, viền, focus. Không sao chép giá trị khác vào G-UI1. Nếu cần đổi màu, sửa token trước rồi chạy lại `src/check.py`.

**Thứ tự lát cắt (mỗi lát có kiểm riêng):**

| Lát | Nội dung | Nguồn đối chiếu | Kiểm |
|---|---|---|---|
| L1 | Khung: topbar, sidebar, thanh điều hướng dưới (mobile), chuyển tối/sáng, token | nguyên mẫu 01 | Vitest cho định dạng số; ảnh chụp 4 tổ hợp khung |
| L2 | Trạng thái dùng chung: đang tải, rỗng, lỗi, thiếu dữ liệu, 403/404, 429, 503 | nguyên mẫu mục “Trạng thái” | Playwright mỗi trạng thái; kiểm câu “—” kèm lý do |
| L3 | Màn 01 và 02: Tổng quan, Chi tiết, tiền mặt đa tiền, nắm giữ có sàn và tiền | MT-01-*, MT-03-02…05, MT-04-04/05 | Ca v1 đầu tiên trên danh mục USD (phải giữ như v1.0) |
| L4 | Màn 04: đặt giao dịch có sàn trước mã, khối đổi tiền, lỗi `insufficient_cash` | MT-06-04, MT-06-09, MT-06-10 | Vitest cho làm tròn tiền đích; ca lỗi theo `field` |
| L5 | Màn 05 và 09: nhập sao kê, xem trước, lịch sử, báo cáo | MT-08-05/06, MT-09-01, MT-19-* | Ca `sample = []` và >20 dòng; fixture FX-4 |
| L6 | Màn 06: so sánh chỉ số, quy tắc alpha | MT-12-*, MT-05-07 | Ba ca alpha (0,50% / 0,00% / —) |
| L7 | Màn 03, 07, 08: theo dõi, cảnh báo, giao dịch giấy | MT-10…MT-18 | Theo ca FX-5, FX-6, FX-7 |
| L8 | Màn 10, 11: trợ lý AI, tin tức, đăng nhập | MT-07-*, MT-20-*, MT-21-* | Câu miễn trừ nguyên văn; quota 20 lượt |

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

**Hồi quy riêng theo hợp đồng v2:**
- Danh mục USD v1 phải hiển thị như v1.0: `cash` vẫn là chuỗi Decimal, không đổi ý nghĩa (MT-03-02…05).
- Đa tiền: `cash` không được coi là tổng quy đổi; tổng lấy từ `cash_total_base` (ví dụ 37.700.000 ₫).
- Thiếu tỷ giá: tổng hiện “—”, không hiện 0.
- Lệnh mua ngoài phiên vẫn báo lỗi đúng `non_trading_session`.

## 4. Phương án cắt chuyển (PR riêng)

Cắt chuyển là **PR riêng**, không gộp với PR thiết kế hay PR G-UI1.

1. **PR thiết kế (phiếu này):** chỉ thêm `docs/tv1/g-ui0/`. Không đổi `frontend/`, không đổi `openapi.yaml`.
2. **PR G-UI1 theo lát (L1…L8):** mỗi lát một PR, sau cờ `VITE_UI_V2`, v1 không đổi hành vi. Đưa vào nhánh tính năng và mở PR Draft.
3. **PR cắt chuyển:** đổi tuyến mặc định sang v2 chỉ khi đủ điều kiện ở mục 5. Giữ v1 trong mã nguồn ít nhất một phiên bản để quay lại.

**Rollback:** đổi cờ `VITE_UI_V2` về tắt và build lại. Không xóa mã v1 trong PR cắt chuyển.

## 5. Điều kiện để cắt chuyển

Cắt chuyển chỉ khi **đồng thời** đạt:

- 14 ca Playwright v1 pass trên v2 với cùng fixture; không ca nào bị bỏ đi để đạt.
- Mọi lát L1…L8 đã có biên bản QA độc lập (phiếu QA TESTER riêng).
- Ma trận UI ↔ API: không còn dòng `chờ` cho các màn đang cắt; mục 4 của `ma-tran-ui-api-g-ui0.md` đã đóng.
- Leader và Chủ dự án đã duyệt 44 tổ hợp.
- Backend runtime đã nhận `asset_id`, `fx_exchange`, `currency`, hoặc G-UI1 không gọi các trường đó trong bản cắt chuyển.

## 6. Rủi ro và cách giảm

| Rủi ro | Mức | Cách giảm |
|---|---|---|
| Runtime v1 chưa nhận trường v2 | cao | G-UI1 dựng theo hợp đồng và fixture; cắt chuyển chỉ sau khi backend sẵn sàng |
| Quy tắc alpha 2 lẻ chưa được duyệt | trung bình | Giữ quy tắc trong `ma-tran-ui-api-g-ui0.md` và chờ Leader; không đổi tay ở UI |
| Thiếu fixture alpha = 0 và sample rỗng | trung bình | TV3 bổ sung fixture trước L5/L6 |
| Hai giao diện song song gây nhầm lẫn | thấp | Cờ tính năng, nhãn “v2 · nguyên mẫu” chỉ trong bản thử |
| Phông chữ khác nhau giữa máy | thấp | Dùng ngăn xếp phông hệ thống; kiểm trên Windows và macOS trước cắt chuyển |
| Bảng dài trên màn hẹp | thấp | Nguyên mẫu đã đổi bảng thành thẻ; G-UI1 kiểm với 100 mã và 20 dòng mẫu |

## 7. Việc tiếp theo, theo thứ tự

1. Leader xem `index.html` và duyệt từng màn; ghi biên bản.
2. Leader chốt hai điểm ở mục 1, điểm 2.
3. TV2 xác nhận lịch runtime v2 cho `asset_id`, `fx_exchange`, `currency`.
4. TV3 bổ sung fixture alpha = 0 và sample rỗng/trên 20 dòng.
5. Mở phiếu G-UI1 L1 sau khi 1–4 đạt.
