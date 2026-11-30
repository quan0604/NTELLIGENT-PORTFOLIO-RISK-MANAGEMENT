# G-UI1-IMP-1 · Bằng chứng khung L1 và trạng thái dùng chung L2

- Phiếu: GitHub Issue #48 · IMPLEMENT TV1
- Nền: `17bcae93af2da7d7fe1c1f23ff9becf14b5e4271` (merge PR #47), tree `e85a2fc090be292c0a670ce8a6f4dc7178fabdd3`
- Nhánh: `tv1/g-ui1-khung-ung-dung`
- Commit triển khai: xem mô tả PR Draft (SHA 40 ký tự ghi ở đó, sau khi commit)

## 1. Bằng chứng v1 (14 ca Playwright, trước khi sửa)

Cùng một fixture seed. Cấu hình: `devices["Desktop Chrome"]` (viewport mặc định của Playwright, 1280×720), `trace: off`, `screenshot: off`; ảnh chỉ có khi spec gọi `attachSafeScreenshot` (ô nhập và vùng tài khoản được che).

Môi trường: Docker Compose project riêng `iprm-g-ui1-base`, cổng `127.0.0.1:38443` (HTTPS) và `38080`, không dùng 5432–5435, DB riêng.

| Case | Spec:dòng | Nền lần 1 (`v1-base`) | Nền lần 2 (`nen`) | Nhánh, cờ tắt (`cj`) | Ghi chú |
|---|---|---|---|---|---|
| T17-13c · người dùng thường vào quản trị rồi đăng xuất | access:4 | Đạt | Đạt | Đạt | Có ảnh đính kèm |
| T17-13b/d/e · quản trị viên xem đủ ba phần qua HTTPS và tải lại | access:22 | Đạt | Đạt | Đạt | Có ảnh đính kèm |
| T17-13a/d/e · tạo danh mục, nạp, mua, Dashboard rồi bán | portfolio:16 | Không đạt | Không đạt | Không đạt | Môi trường, xem mục 1.2 |
| T07 · mất phản hồi sau khi API ghi và gửi lại | portfolio:95 | Đạt | Đạt | Đạt | Không có ảnh |
| T07 · danh mục trống, form lỗi và mua ngoài phiên | portfolio:147 | Đạt | Không đạt | Đạt | Không ổn định, xem mục 1.3 |
| T10 · Dashboard hiển thị vị thế có phiên thiếu giá | portfolio:180 | Không đạt | Không đạt | Không đạt | Môi trường, xem mục 1.2 |
| T13 · mở Rủi ro từ chi tiết danh mục | risk:70 | Đạt | Đạt | Đạt | Có ảnh đính kèm |
| T13 · mở Rủi ro từ Dashboard, đối chiếu cùng kỳ | risk:91 | Đạt | Đạt | Đạt | Có ảnh đính kèm |
| T13 · chỉ số đủ 20 lợi suất khớp getRisk | risk:109 | Bỏ qua | Bỏ qua | Bỏ qua | BLOCKED, xem mục 1.4 |
| T13 · lịch sử ngắn hiện, kèm lý do | risk:125 | Đạt | Đạt | Đạt | Có ảnh đính kèm |
| T13 · thiếu giá hiện, kèm cặp mã/phiên | risk:141 | Đạt | Đạt | Đạt | Có ảnh đính kèm |
| T13 · NAV bằng 0 hiện bảng rỗng và lý do | risk:160 | Đạt | Đạt | Đạt | Có ảnh đính kèm |
| T13 · 21 mã, heatmap 20 mã, ngành Chưa phân loại | risk:175 | Bỏ qua | Bỏ qua | Bỏ qua | BLOCKED, xem mục 1.4 |
| T13 · lỗi 404 khi mở danh mục không tồn tại | risk:200 | Đạt | Đạt | Đạt | Không có ảnh |

Tổng hợp:

| Lần chạy | Đạt | Không đạt | Bỏ qua | Log |
|---|---|---|---|---|
| Nền lần 1 (`v1-base-*`) | 10 | 2 | 2 | `scratchpad/g-ui1/v1-base-*/run.log` |
| Nền lần 2 (`nen-*`) | 9 | 3 | 2 | `scratchpad/g-ui1/nen-*/run.log` |
| Nhánh, cờ tắt (`cj-*`) | 10 | 2 | 2 | `scratchpad/g-ui1/cj-*/run.log` |
| Nhánh, cờ tắt, lần đầu (`v1-flagoff-*`, không đính ảnh) | 10 | 2 | 2 | `scratchpad/g-ui1/v1-flagoff-*/run.log` |

Kết luận cho yêu cầu "cờ tắt giữ kết quả nền": kết quả theo từng ca của nhánh với cờ tắt trùng với nền lần 1 (10/2/2). Không đạt 14/14 vì nền cũng không đạt 14/14 trên máy này (mục 1.2–1.4).

### 1.1 Ảnh đính kèm v1

Có 7 ảnh PNG đính kèm (access 2, risk 5) trong `scratchpad/g-ui1/cj-access/html-report/data` và `scratchpad/g-ui1/cj-risk/html-report/data`. Tên file là mã băm, chưa gắn được với tên ca nên **chưa đưa vào repo**. Ảnh của 4 ca portfolio và 3 ca risk (2 bỏ qua, 1 không gọi chụp) không có. Yêu cầu "chụp cả 14 ca" **chưa hoàn tất**.

### 1.2 Hai ca portfolio không đạt cả trên nền (môi trường)

- T17-13a/d/e: `cash 0,00` thay vì `498,00`.
- T10: hết 45 s ở `expect(...).toContainText`.
- Đồng hồ máy là 2026-11-30, dữ liệu seed có giá đến 2026-10-19/23, còn app kỳ vọng phiên 2026-11-27. Đây là nguyên nhân được ghi nhận khi điều tra, chưa kiểm chứng bằng cách đổi đồng hồ hay seed.
- Hai ca này không liên quan đến nhánh: nền cũng lỗi y hệt.

### 1.3 Ca T07 danh mục trống không ổn định

Ở nền lần 2, ca này lỗi strict mode: `getByText("Danh mục chưa có giao dịch")` khớp 2 phần tử (`span.summary-caption` và `strong` trong vùng "Giao dịch và nắm giữ"). Ở nền lần 1 và nhánh cờ tắt, ca này đạt. Đây là bất ổn quan sát được trên nền, chưa sửa vì nằm ngoài phạm vi.

### 1.4 Ca BLOCKED (risk, 2 ca)

`risk.e2e.ts` gọi `provisionRiskFixtures()` trong `beforeAll`. Hàm này dùng `wsl` và Docker, và thất bại trên máy này (socket Docker không có trong WSL Ubuntu; Docker Desktop chưa bật tích hợp WSL). Hai ca dùng `needsProvisionedData()` nên bị bỏ qua. Không tự sửa môi trường.

## 2. Ảnh giao diện v2 (L1, token từ `frontend/src/v2/tokens.css`)

Bốn ảnh cùng trang mặc định "Khung và trạng thái dùng chung" (`#/khung`), build với cờ `VITE_UI_V2=true`:

| File | Chủ đề | Khung |
|---|---|---|
| `anh-khung-l1/v2-toi-desktop.jpg` | Tối | Desktop |
| `anh-khung-l1/v2-sang-desktop.jpg` | Sáng | Desktop |
| `anh-khung-l1/v2-toi-mobile.jpg` | Tối | Mobile (390 px) |
| `anh-khung-l1/v2-sang-mobile.jpg` | Sáng | Mobile (390 px) |

Ảnh cho thấy topbar (logo, tìm mã, chọn danh mục, thông báo, giao diện, tài khoản), sidebar thu gọn được (desktop), thanh điều hướng dưới (mobile), ô số vi-VN (LĐ-UI-08), giá trị thiếu hiện "—" kèm lý do, giá trị 0 hiện "0", các trạng thái khung xương, rỗng, lỗi.

## 3. Tương phản AA

Token v2 là đúng một file (`frontend/src/v2/tokens.css`), G-UI0 sinh từ file này. Bảng kiểm tương phản G-UI0 (`docs/tv1/g-ui0/kiem-tuong-phan.md`): **64/64 cặp đạt** WCAG 2.2 AA (sau khi chạy lại builder và checker ở mục 4).

## 4. Lệnh đã chạy và kết quả

Chạy trong `C:\iprm-w\gui1\impl-17bcae9`:

| Lệnh | Kết quả |
|---|---|
| `cd frontend; npm ci` | Thành công |
| `npm run build` (tsc + vite v1) | Thành công |
| `npm test` (Vitest) | 15 tệp, 144 ca đạt |
| `npm run test:e2e:typecheck` | Thành công |
| `npm run build:v2` (`dist-v2`) | Thành công |
| `npm run check:offline` (`dist`, `dist-v2`) | 0 tham chiếu ngoài bị cấm |
| `python docs/tv1/g-ui0/src/build.py` | Thành công, đồng bộ token |
| `python docs/tv1/g-ui0/src/check.py` | ĐẠT: token đồng bộ, tương phản 64/64, cấu trúc 44/44, IMP-10/11/12/13 đạt |

Kiểm tài nguyên mạng ngoài:
- `check:offline`: trong HTML/CSS có 0 URL bị cấm. Có 1 URL trong chú thích bản quyền Tailwind của CSS v1 (không tải lúc chạy). Các chuỗi URL trong JS là namespace SVG/MathML/XML và liên kết lỗi React, không phải yêu cầu mạng.
- Kiểm trên trình duyệt: yêu cầu mạng lúc chạy chỉ đến cùng origin (fonts Inter được đóng gói cục bộ qua `@fontsource-variable/inter`).

## 5. Ràng buộc phạm vi

- Không có thay đổi backend, không đổi hợp đồng API, không làm L3–L6.
- Không gỡ giao diện v1: `main.tsx` chỉ rẽ nhánh theo cờ `VITE_UI_V2`, mặc định tắt.
- Không dùng nhánh T22, không dùng PR #7.
- PR triển khai ở trạng thái Draft.

## 6. Còn lại, chưa hoàn tất

1. Ảnh từng ca v1: mới có 7/14 ca có ảnh, chưa vào repo (mục 1.1).
2. Hai ca portfolio không đạt do môi trường (đồng hồ/seed), chưa có bản sửa trong phạm vi này (mục 1.2).
3. Hai ca risk bỏ qua do provisioning WSL/Docker (mục 1.4).
4. T07 danh mục trống không ổn định trên nền (mục 1.3).
5. CI chưa chạy trên SHA commit. QAC-1 chỉ giao TV3 sau khi ứng viên đóng băng và CI xanh đúng SHA.
6. Stack Compose `iprm-g-ui1-base` vẫn đang chạy (chưa gỡ, chờ xác nhận).
