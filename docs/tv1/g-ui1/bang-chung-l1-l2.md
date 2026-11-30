# G-UI1-IMP-1 · Bằng chứng khung L1 và trạng thái dùng chung L2

- Phiếu: GitHub Issue #48 · IMPLEMENT TV1 · PR Draft [#49](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/49)
- Nền: `17bcae93af2da7d7fe1c1f23ff9becf14b5e4271` (merge PR #47), tree `e85a2fc090be292c0a670ce8a6f4dc7178fabdd3`
- Ứng viên: `0e1e3457169a3c76fa48aa66f83e1fa6deb32bb6`, tree `b4dde8043872fe2c5d0c831dd7705ed3ef1a7168`, cờ `VITE_UI_V2` tắt
- Nhánh: `tv1/g-ui1-khung-ung-dung`

## 1. Bằng chứng Playwright v1 (14 ca, cùng fixture, cùng điều kiện)

### 1.1 Điều kiện chạy

- Mỗi SHA: `docker compose -p iprm-g-ui1-base down -v` rồi `up -d --build` và `demo-seed.sh` từ đầu. DB mới cho mỗi lượt.
- Cổng: `EDGE_HTTP_PORT=38080`, `EDGE_HTTPS_PORT=38443`, `IPRM_API_SUBNET=10.201.0.0/24` (biến môi trường, không đổi repo). Không dùng 5432–5435.
- Trình duyệt: Playwright `Desktop Chrome` (viewport mặc định, 1280×720). Không trace (`IPRM_E2E_TRACE=off`). Ảnh chụp mọi ca bằng `playwright.shot.config.ts` (tệp tạm, không commit): `screenshot: "on"`.
- Spec: giữ nguyên `frontend/e2e/*.e2e.ts` của nhánh cho cả hai SHA. Ca `risk` dùng `provision.ts` qua WSL.
- Nghỉ 75 s giữa các tệp spec (giới hạn đăng nhập 5/phút/IP).

### 1.2 Kết quả từng ca

| Ca | Spec:dòng | Nền `17bcae9` | Ứng viên `0e1e345` | Ảnh (nền / ứng viên) | Căn cứ |
|---|---|---|---|---|---|
| T17-13c · người dùng thường vào quản trị rồi đăng xuất | access:4 | PASS | PASS | `anh-nen-v1/base-17bcae9/T17-13c.png` / `candidate-0e1e345/…` | Lượt chạy |
| T17-13b/d/e · quản trị xem đủ ba phần qua HTTPS và tải lại | access:22 | PASS | PASS | `T17-13bde.png` | Lượt chạy |
| T17-13a/d/e · tạo danh mục, nạp, mua, Dashboard rồi bán | portfolio:16 | **FAIL** | **FAIL** | `T17-13ade-loi.png` | Mục 1.3 |
| T07 · mất phản hồi sau khi API ghi và gửi lại | portfolio:95 | PASS | PASS | `T07-mat-phan-hoi.png` | Lượt chạy |
| T07 · danh mục trống, form lỗi và mua ngoài phiên | portfolio:147 | PASS | PASS | `T07-danh-muc-trong.png` | Lượt chạy; không tái hiện lỗi strict mode của lượt trước |
| T10 · Dashboard hiển thị vị thế có phiên thiếu giá | portfolio:180 | **FAIL** | **FAIL** | `T10-loi.png` | Mục 1.4 |
| T13 · mở Rủi ro từ chi tiết danh mục | risk:70 | PASS | PASS | `T13-chi-tiet-danh-muc.png` | Lượt chạy |
| T13 · mở Rủi ro từ Dashboard, đối chiếu cùng kỳ | risk:91 | PASS | PASS | `T13-dashboard.png` | Lượt chạy |
| T13 · chỉ số đủ 20 lợi suất khớp getRisk | risk:109 | **BLOCKED** | **BLOCKED** | không có | Mục 1.5 |
| T13 · lịch sử ngắn hiện, kèm lý do | risk:125 | PASS | PASS | `T13-lich-su-ngan.png` | Lượt chạy |
| T13 · thiếu giá hiện, kèm cặp mã/phiên | risk:141 | PASS | PASS | `T13-thieu-gia.png` | Lượt chạy |
| T13 · NAV bằng 0 hiện bảng rỗng và lý do | risk:160 | PASS | PASS | `T13-nav-0.png` | Lượt chạy |
| T13 · 21 mã, heatmap 20 mã, ngành Chưa phân loại | risk:175 | **BLOCKED** | **BLOCKED** | không có | Mục 1.5 |
| T13 · lỗi 404 khi mở danh mục không tồn tại | risk:200 | PASS | PASS | `T13-404.png` | Lượt chạy |

Tổng kết:

| SHA | PASS | FAIL | BLOCKED | Lệnh | Log |
|---|---|---|---|---|---|
| Nền `17bcae9` | 10 | 2 | 2 | `run-shot` ×3 | `scratchpad/g-ui1/r2-base-*/run.log` |
| Ứng viên `0e1e345` | 10 | 2 | 2 | `run-shot` ×3 | `scratchpad/g-ui1/r2-cand-*/run.log` |

Hai SHA cho cùng kết quả theo từng ca. **Chưa đạt 14/14 PASS** ở cả hai lượt, vì hai ca FAIL (T17, T10) là lỗi dữ liệu/kỳ vọng và hai ca BLOCKED cần quyền Docker WSL (mục 1.3–1.5).

### 1.3 T17-13a/d/e: tiền mặt `0,00` thay vì `498,00`

Đã tái hiện trên ứng viên (`r2-cand-portfolio`) và cả nền.

- Danh mục tạo ở giao diện mặc định có **đồng tiền cơ sở VND** (ảnh `T17-13ade-loi.png` hiện "Đồng tiền cơ sở VND").
- Giao dịch nạp 1.000 USD (ngày 13/10) và mua 5 AAPL (14/10, phí 2) đã được ghi.
- Lưới tổng hợp gọi `GET /holdings` không có `as_of`, nên ngày chốt là **hôm nay (2026-11-30)**.
- Với danh mục VND, đường đọc là engine v2. Phản hồi (chẩn đoán tạm, không commit): `currency: VND`, `cash: "0"`, `cash_by_currency: [{USD, 1000.00}]`, `data_status: missing_fx`, `missing_fx: [{USD→VND, 2026-11-30}]`.
- Bảng tỷ giá USD/VND trong DB chỉ đến **2026-10-23** (12 dòng), nên không quy đổi được và tiền mặt hiện 0.
- Đính chính: probe trước đó gọi `transaction_service.holdings` (đường v1, không quy đổi) và cho `498`. Đó không phải đường mà giao diện dùng cho danh mục VND.
- Kết luận: không phải lỗi nhánh. Nguyên nhân là kỳ vọng của spec (danh mục USD, ngày chốt 2026-10-19) không khớp với mặc định VND của tạo danh mục và với ngày chốt hôm nay của lưới tổng hợp, cộng với tỷ giá chỉ có đến 2026-10-23.

### 1.4 T10: hết thời gian chờ 45 s

- Spec chờ phản hồi `GET …/performance?as_of=2026-10-19`.
- Dashboard gọi `valuation` trước, rồi gọi `performance` với `as_of = valuation.as_of`. Backend chọn ngày giá mới nhất **toàn kho**, tức `max(price_history.session_date) = 2026-10-23` (các mã MS* có giá đến 23/10).
- Vì không có yêu cầu với `as_of=2026-10-19`, `waitForResponse` hết 45 s.
- Căn cứ: mã backend (`resolve_as_of`, `latest_price_session`), truy vấn DB và lỗi `page.waitForResponse: Test timeout`. Chưa tái hiện bằng yêu cầu HTTP trực tiếp.
- Không liên quan đến đồng hồ máy: ngày chốt phụ thuộc dữ liệu giá, không phụ thuộc giờ hệ thống.

### 1.5 Hai ca BLOCKED (risk: 109 và 175)

- `risk.e2e.ts` gọi `provisionRiskFixtures()` trong `beforeAll`. Hàm này chạy `wsl -- bash -lc "docker compose … exec backend …"`.
- Distro mặc định của WSL là Ubuntu, không có socket Docker (`/var/run/docker.sock` không tồn tại). Docker Desktop có distro `docker-desktop` đang chạy nhưng chưa bật tích hợp với Ubuntu.
- Ca 109 và 175 gọi `needsProvisionedData()` nên bị `skip`. Các ca còn lại không cần dữ liệu bổ sung và đều đạt.
- **Để chạy được cần:** Docker Desktop → Settings → Resources → WSL integration → bật Ubuntu. Đây là thay đổi cài đặt hệ thống, cần người dùng cho phép.

### 1.6 Ảnh v1

- Thư mục: `docs/tv1/g-ui1/anh-nen-v1/base-17bcae9/` và `candidate-0e1e345/`, 12 ảnh mỗi SHA, đặt tên theo mã ca.
- Không có ảnh cho hai ca BLOCKED.
- Ảnh có email tài khoản thử nghiệm ngẫu nhiên (`t16-…@example.com`, bị cắt bớt), không có mật khẩu hay mã phiên.
- Trace bị tắt, không có trace cần làm sạch. Log HTML và `error-context.md` không đưa vào repo vì chứa chuỗi mật khẩu thử nghiệm.

## 2. Ảnh giao diện v2 (L1, token từ `frontend/src/v2/tokens.css`)

Bốn ảnh cùng trang mặc định "Khung và trạng thái dùng chung" (`#/khung`), build với cờ `VITE_UI_V2=true`:

| File | Chủ đề | Khung |
|---|---|---|
| `anh-khung-l1/v2-toi-desktop.jpg` | Tối | Desktop |
| `anh-khung-l1/v2-sang-desktop.jpg` | Sáng | Desktop |
| `anh-khung-l1/v2-toi-mobile.jpg` | Tối | Mobile (390 px) |
| `anh-khung-l1/v2-sang-mobile.jpg` | Sáng | Mobile (390 px) |

## 3. Tương phản AA

Token v2 là một file (`frontend/src/v2/tokens.css`), G-UI0 sinh từ file này. `docs/tv1/g-ui0/kiem-tuong-phan.md`: **64/64 cặp đạt** WCAG 2.2 AA (chạy lại ở mục 4).

## 4. Lệnh đã chạy và kết quả

| Lệnh | Kết quả |
|---|---|
| `npm ci` | Thành công |
| `npm run build` | Thành công |
| `npm test` | 15 tệp, 144 ca đạt |
| `npm run test:e2e:typecheck` | Thành công |
| `npm run build:v2` | Thành công |
| `npm run check:offline` | 0 tham chiếu ngoài bị cấm |
| `python docs/tv1/g-ui0/src/build.py` | Thành công |
| `python docs/tv1/g-ui0/src/check.py` | ĐẠT: token đồng bộ, tương phản 64/64, cấu trúc 44/44, IMP-10/11/12/13 |
| `docker compose … down -v` + `up -d --build` + `wait-healthy.sh` + `demo-seed.sh -p iprm-g-ui1-base` | Thành công, cho cả hai SHA |
| `npx playwright test --config playwright.shot.config.ts <spec>` (access, portfolio, risk) | Kết quả như mục 1.2 |

Kiểm tài nguyên mạng ngoài:
- `check:offline`: 0 URL bị cấm trong HTML/CSS. Một URL nằm trong chú thích bản quyền Tailwind của CSS v1 (không tải lúc chạy). Các chuỗi URL trong JS là namespace SVG/MathML/XML và liên kết lỗi React.
- Trình duyệt: yêu cầu mạng lúc chạy chỉ đến cùng origin; font Inter đóng gói cục bộ.

## 5. Ràng buộc phạm vi

- Không đổi backend, không đổi hợp đồng API, không làm L3–L6.
- Không gỡ giao diện v1. `main.tsx` chỉ rẽ nhánh theo `VITE_UI_V2`, mặc định tắt.
- Không dùng nhánh T22, không dùng PR #7.
- PR #49 ở trạng thái Draft.

## 6. Còn lại, chưa hoàn tất

1. **T17 và T10 không đạt cả trên nền**, do kỳ vọng của spec (ngày chốt 2026-10-19, danh mục USD) không khớp với dữ liệu seed (giá và tỷ giá đến 2026-10-23) và mặc định VND. Sửa cần quyết định: đổi kỳ vọng spec, đổi fixture hoặc đổi mặc định tạo danh mục. Việc này thay đổi tiêu chí kiểm nên cần người dùng quyết định. Không sửa trong lượt này.
2. **Hai ca risk BLOCKED** do WSL chưa tích hợp Docker Desktop (mục 1.5). Cần người dùng bật.
3. CI chưa chạy trên SHA ứng viên tại thời điểm viết. QAC-1 chỉ giao TV3 sau khi ứng viên đóng băng và CI xanh đúng SHA.
4. Stack Compose `iprm-g-ui1-base` đang chạy lượt nền `17bcae9`. Chưa gỡ.
