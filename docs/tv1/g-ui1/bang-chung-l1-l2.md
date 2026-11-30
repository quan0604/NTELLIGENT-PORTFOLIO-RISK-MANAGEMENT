# G-UI1-IMP-1 · Bằng chứng khung L1 và trạng thái dùng chung L2

- Phiếu: GitHub Issue #48 · IMPLEMENT TV1 · PR Draft [#49](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/49)
- Nền: `17bcae93af2da7d7fe1c1f23ff9becf14b5e4271`, tree `e85a2fc090be292c0a670ce8a6f4dc7178fabdd3` (merge PR #47)
- Ứng viên (mã app): `0e1e3457169a3c76fa48aa66f83e1fa6deb32bb6`, tree `b4dde8043872fe2c5d0c831dd7705ed3ef1a7168`, cờ `VITE_UI_V2` tắt
- Ứng viên cuối đã kiểm (G-UI1-E2E-2): `b8aaaaf3f3e6a76bc9c19f9fd94cbc8f55e22ada`, tree `2d219d5d98a3e3b1f6d1ec2126e3119ebf8f0b93`. So với `0e1e345`, không đổi `frontend/src`, `backend`, `deploy`; chỉ thêm bản vá test (`frontend/e2e/`).
- Nhánh: `tv1/g-ui1-khung-ung-dung`

## 1. Bằng chứng Playwright v1 (14 ca, cùng bản vá test, cờ tắt)

### 1.1 Điều kiện chạy

- Mỗi lượt: reset project Compose thử nghiệm (`down -v --remove-orphans`), `up -d --build`, `wait-healthy.sh`, `demo-seed.sh`, rồi nạp dữ liệu bổ sung. DB mới cho mỗi lượt.
  - Nền: project `iprm-g-ui1-base`, mã từ `17bcae9`.
  - Ứng viên: project `iprm-g-ui1-final`, mã từ `b8aaaaf`.
- Build không đặt `VITE_UI_V2` và không dùng `--mode v2`, nên cờ tắt. `frontend/.env.v2` chỉ dùng cho `build:v2`.
- Nạp dữ liệu qua Docker của máy Windows (`IPRM_E2E_PROVISION_VIA=host`). Chỉ nạp vào project được đặt tên rõ (`iprm-…`); thiếu tên thì lỗi, không đoán tên mặc định.
  - `provision-risk.py`: 21 mã M01–M21 giá 100,00 ngày 13/10; MSFT 29 phiên 01/09–12/10.
  - `provision-portfolio.py`: AAPL giữ giá 104,00 cho 20–23/10, `source = fixture`, `is_simulated = true`.
- Cổng `EDGE_HTTP_PORT=38080`, `EDGE_HTTPS_PORT=38443`, `IPRM_API_SUBNET=10.201.0.0/24` (biến môi trường).
- Playwright, Desktop Chrome 1280×720, không trace (`IPRM_E2E_TRACE=off`). Ảnh nền chụp bằng `captureCase` (che sẵn), bật bằng `IPRM_E2E_CAPTURE=1`.
- Nghỉ 75 s giữa các tệp spec (giới hạn đăng nhập 5/phút/IP).

### 1.2 Kết quả từng ca

Ảnh nền của lượt nền nằm trong `docs/tv1/g-ui1/anh-nen-v1/base-17bcae9-e2e1/` (14 ảnh, đặt theo mã ca, đã che).

| Ca | Spec:dòng (ứng viên) | Nền `17bcae9` | Ứng viên `b8aaaaf` | Ảnh nền (lượt nền) |
|---|---|---|---|---|
| T17-13c · người dùng thường vào quản trị rồi đăng xuất | access:6 | PASS | PASS | `T17-13c.png` |
| T17-13b/d/e · quản trị xem đủ ba phần qua HTTPS và tải lại | access:24 | PASS | PASS | `T17-13b-d-e.png` |
| T17-13a/d/e · tạo danh mục USD, nạp, mua, Dashboard rồi bán | portfolio:19 | PASS | PASS | `T17-13a-d-e.png` |
| T07 · mất phản hồi sau khi API ghi và gửi lại | portfolio:98 | PASS | PASS | `T07-mat-phan-hoi.png` |
| T07 · danh mục trống, form lỗi và mua ngoài phiên | portfolio:150 | PASS | PASS | `T07-danh-muc-trong.png` |
| T10 · Dashboard hiển thị vị thế có phiên thiếu giá | portfolio:184 | PASS | PASS | `T10-dashboard-thieu-gia.png` |
| T13 · mở Rủi ro từ chi tiết danh mục | risk:73 | PASS | PASS | `T13-chi-tiet-danh-muc.png` |
| T13 · mở Rủi ro từ Dashboard, đối chiếu cùng kỳ | risk:94 | PASS | PASS | `T13-dashboard.png` |
| T13 · chỉ số đủ 20 lợi suất khớp getRisk | risk:112 | PASS | PASS | `T13-20-quan-sat.png` |
| T13 · lịch sử ngắn hiện, kèm lý do | risk:128 | PASS | PASS | `T13-lich-su-ngan.png` |
| T13 · thiếu giá hiện, kèm cặp mã/phiên | risk:144 | PASS | PASS | `T13-thieu-gia.png` |
| T13 · NAV bằng 0 hiện bảng rỗng và lý do | risk:163 | PASS | PASS | `T13-nav-0.png` |
| T13 · 21 mã, heatmap 20 mã, ngành Chưa phân loại | risk:178 | PASS | PASS | `T13-21-ma.png` |
| T13 · lỗi 404 khi mở danh mục không tồn tại | risk:203 | PASS | PASS | `T13-404.png` |

Tổng kết:

| Lượt | Access | Portfolio | Risk | Kết quả | Log |
|---|---|---|---|---|---|
| Nền `17bcae9` | 2/2 | 4/4 | 8/8 | **14/14 PASS**, 0 skip | `bang-chung-e2e-2/logs/r6-base-*.log` |
| Ứng viên `b8aaaaf` | 2/2 | 4/4 | 8/8 | **14/14 PASS**, 0 skip | `bang-chung-e2e-2/logs/r6-final-*.log` |

### 1.3 Nạp dữ liệu bổ sung (dòng fixture dự kiến)

| Lượt | `provision-risk.py` | `provision-portfolio.py` |
|---|---|---|
| Nền | `symbols 21`, `symbol_prices_inserted 21`, MSFT `history_inserted 29` (01/09–12/10) | AAPL `carry_sessions 4`, `carry_inserted 4` (20–23/10, giá 104,00) |
| Ứng viên | `symbols 21`, `symbol_prices_inserted 21`, MSFT `history_inserted 29` | AAPL `carry_sessions 4`, `carry_inserted 4` |

Cả hai lượt đều nạp đầy đủ trên DB vừa reset. Log: `logs/r6-*-prov-*.log`.

### 1.4 T17: danh mục USD, tiền mặt và NAV 23/10

- Ca tạo danh mục qua API với `base_currency = USD`, xác minh `base_currency` trên phản hồi và trên màn hình trước khi dùng (`createUsdPortfolio`). Lý do: danh mục VND mặc định đọc qua engine v2, không quy đổi được vì bảng tỷ giá dừng ở 23/10, nên tiền mặt báo 0 (`missing_fx`).
- Các giá trị được assert và đều qua trên cả hai SHA:
  - Ngày chốt mặc định của valuation: `2026-10-23` (`seed.latestPricedSession`, phiên giá mới nhất toàn kho).
  - Valuation tại 23/10: `cash = "498.00"`, `nav = "1018.00"` (498 + 5 × 104,00). UI hiện `1.018,00 USD`, tiền mặt `498,00 USD`.
  - Performance `period=ALL` tại 23/10: `twr = 1.80 %`.
  - Ca demo tại 15/10: `cash 498.00`, `nav 1003.00`, `twr 0.30 %`. Holdings tại 19/10: `cash 737.00`, `realized_pnl 38.20`.
- Ảnh nền `T10-dashboard-thieu-gia.png` cũng cho thấy NAV và tiền mặt đúng ở 23/10.

### 1.5 T10: Dashboard có phiên thiếu giá

- Ca đọc `as_of` từ phản hồi `valuation` (23/10), rồi chờ đúng request `performance?period=ALL&as_of=2026-10-23`. Lỗi cũ chờ `as_of=2026-10-19` cố định, nên hết 45 s.
- Kết quả: `twr.value = null`, `reason = missing_prices`; `missing_prices` chứa `AAPL · 2026-10-12`; UI hiện "—" kèm lý do.
- Quan sát chưa xử lý: Dashboard hiện dòng "Kho giá mới có đến 2026-10-23. Phiên kỳ vọng là 2026-11-27." Spec không assert dòng này. Đây là hành vi của ứng dụng, cần DO quyết định có giữ không.

### 1.6 Ca risk và cờ tắt

- Ca risk chạy đủ 8/8 với dữ liệu nạp qua Docker của máy Windows. Không còn ca skip; ca thiếu dữ liệu bổ sung bây giờ đỏ (`expect(...).not.toBeNull()`).
- Ảnh và log: không có email thật, mật khẩu, cookie, CSRF hay token. Log seed đã che email admin demo. Ảnh nền đã che email, tên hiển thị, avatar, ô nhập và bảng tài khoản.

### 1.7 Ảnh nền và an toàn dữ liệu

- `docs/tv1/g-ui1/anh-nen-v1/base-17bcae9-e2e1/`: 14 ảnh lượt nền đã che, đặt theo mã ca. Thay thế hoàn toàn các ảnh chưa che của lượt trước.
- Thư mục `anh-nen-v1/base-17bcae9/` và `candidate-0e1e345/` của lượt trước **đã cũ**, không dùng làm bằng chứng. Chúng vẫn nằm trên nhánh để đối chiếu.
- Ảnh lượt ứng viên không commit; chỉ có ảnh nền theo yêu cầu.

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

## 4. Lệnh đã chạy và kết quả (ứng viên `b8aaaaf`)

| Lệnh | Kết quả |
|---|---|
| `npm run build` (gồm `tsc --noEmit` và `vite build`) | Thành công (exit 0) |
| `npm test` | 15 tệp, **144/144 ca đạt** |
| `npm run test:e2e:typecheck` | Thành công (exit 0) |
| `npm ci` | Thành công (lượt trước) |
| `npm run build:v2` | Thành công (lượt trước) |
| `npm run check:offline` | 0 tham chiếu ngoài bị cấm (lượt trước) |
| `python docs/tv1/g-ui0/src/build.py` | Thành công (lượt trước) |
| `python docs/tv1/g-ui0/src/check.py` | ĐẠT: token đồng bộ, tương phản 64/64, cấu trúc 44/44, IMP-10/11/12/13 (lượt trước) |
| `reset-run3.sh` (reset, `up -d --build`, `wait-healthy.sh`, `demo-seed.sh`, `provision-risk.py`, `provision-portfolio.py`) | Thành công, cho cả hai lượt |
| `npx playwright test <spec>` (access, portfolio, risk), `IPRM_E2E_PROVISION_VIA=host` | Nền 14/14, ứng viên 14/14 (mục 1.2) |

Kiểm tài nguyên mạng ngoài (lượt trước, `0e1e345`):
- `check:offline`: 0 URL bị cấm trong HTML/CSS. Một URL nằm trong chú thích bản quyền Tailwind của CSS v1 (không tải lúc chạy). Các chuỗi URL trong JS là namespace SVG/MathML/XML và liên kết lỗi React.
- Trình duyệt: yêu cầu mạng lúc chạy chỉ đến cùng origin; font Inter đóng gói cục bộ.

## 5. Ràng buộc phạm vi

- Không đổi backend, không đổi hợp đồng API, không làm L3–L6. Lượt G-UI1-E2E-2 chỉ đổi `frontend/e2e/` và tài liệu.
- Không gỡ giao diện v1. `main.tsx` chỉ rẽ nhánh theo `VITE_UI_V2`, mặc định tắt.
- Giữ VND là mặc định tạo danh mục. Ca T17 tạo danh mục USD qua API để kiểm.
- Không dùng nhánh T22, không dùng PR #7.
- PR #49 ở trạng thái Draft. Không ready, không merge vào `main`.

## 6. Còn lại, chưa hoàn tất

1. **Phản hồi JSON thô của T17/T10 không được lưu.** Giá trị được kiểm bằng assertion. Nếu cần bản ghi thô, phải thêm log phản hồi ở lượt sau.
2. **CI** trên `HEAD` mới của PR chưa được xác minh tại thời điểm viết (xem mục 7).
3. **Quan sát về dòng "Phiên kỳ vọng là 2026-11-27"** trên Dashboard (mục 1.5). Cần DO xác nhận đây là hành vi đúng.
4. **QAC-1 chưa phát.** DO đóng băng SHA và phát sau khi CI xanh đúng SHA.
5. Stack Compose `iprm-g-ui1-final` đang chạy lượt ứng viên `b8aaaaf`. Stack `iprm-g-ui1-base` đã dừng.

## 7. Bàn giao cho DO

- SHA ứng viên đóng băng đề xuất: `b8aaaaf3f3e6a76bc9c19f9fd94cbc8f55e22ada` (tree `2d219d5d98a3e3b1f6d1ec2126e3119ebf8f0b93`). Commit tài liệu sau đó không đổi mã app.
- Đầu PR sau khi đẩy: xem commit `HEAD` của `tv1/g-ui1-khung-ung-dung`.
- Bằng chứng: `docs/tv1/g-ui1/anh-nen-v1/base-17bcae9-e2e1/` (14 ảnh nền), `docs/tv1/g-ui1/bang-chung-e2e-2/logs/` (log hai lượt và provisioning).

## 8. Lượt R1 (G-UI1-IMP-1-R1)

- Mã ứng viên R1: `748af24c5a400ea5c7bb2ebaa7e2de553e1d4d26`, tree `1564127a8658758650a4ed6cd711d7da25ace128` (commit `fix(g-ui1): điều hướng mobile …`, nằm trên `84c34e8`).
- Commit tài liệu này nằm sau `748af24` và không đổi mã app. SHA đẩy lên `HEAD` của `tv1/g-ui1-khung-ung-dung` là SHA dùng để bàn giao; xem commit `HEAD` trên PR #49.

### 8.1 Thay đổi

- Điều hướng mobile 390 px: thanh dưới hiện bốn mục đầu, mục "Thêm" mở khối chứa Hồ sơ rủi ro và Quản trị (chỉ admin). Mục đang chọn có `aria-current`, nút "Thêm" có `is-active` khi trang đang chọn nằm trong khối. Esc đóng và trả focus về "Thêm".
- Quản trị ẩn với tài khoản thường ở cả sidebar desktop và thanh dưới, dùng cùng quy tắc `visibleNavItems(role)` và vai trò lấy từ `/auth/me`. Trực tiếp vào `#/quan-tri` với tài khoản thường rơi về trang khung.
- Docker: `frontend/Dockerfile` nhận `ARG VITE_UI_V2=false`; `deploy/compose.yaml` truyền `build.args.VITE_UI_V2: ${VITE_UI_V2:-false}`. `.dockerignore` vẫn loại `.env` và `.env.*` khỏi build context.
- Cách chạy hai chế độ:
  - Cờ tắt (mặc định, v1): `docker compose -p <project> -f deploy/compose.yaml up -d --build`
  - Cờ bật (v2): `VITE_UI_V2=true docker compose -p <project> -f deploy/compose.yaml up -d --build`
- T10, dòng "Phiên kỳ vọng là 2026-11-27": giữ nguyên trong lượt này. Nguyên nhân hiển thị chưa được điều tra trong lượt này. DO/Leader quyết định giữ hay sửa; lượt này không đổi.

### 8.2 Kiểm mobile 390 px (cờ bật, stack `iprm-g-ui1-v2r1`)

- Lý do chạy với cờ bật: thanh dưới và khối "Thêm" chỉ tồn tại trong shell v2, chỉ render khi `VITE_UI_V2=true`.
- Kết quả: **28/28 đạt** ở sáng và tối (`anh-r1-mobile/r1-390-ket-qua.json`). Gồm: bốn mục đầu và "Thêm", khối có Hồ sơ rủi ro, không có Quản trị với tài khoản thường, không cuộn ngang, khối đóng mặc định, mở bằng tap và Enter, Esc trả focus, Tab vào liên kết trong khối, mục đang chọn trong khối làm "Thêm" active, sau điều hướng "Thêm" vẫn active; admin thấy Quản trị và mở được trang.
- Ảnh (đã kiểm không có email hay thông tin tài khoản): `anh-r1-mobile/r1-390-sang-anon.png`, `r1-390-toi-anon.png`, `r1-390-sang-admin.png`, `r1-390-toi-admin.png`.
- Lần đầu có 2 kiểm "sau điều hướng Thêm active" bị đỏ do đọc class trước khi React render lại. Đã thêm chờ 500 ms trước khi đọc; không đổi mã app.

### 8.3 Playwright v1, 14 ca, cờ tắt (ứng viên `748af24`)

- Stack: project `iprm-g-ui1-r1-off`, cổng `38080`/`38443`, `IPRM_API_SUBNET=10.201.0.0/24`; build không đặt `VITE_UI_V2`. Reset `down -v`, `up -d --build`, `wait-healthy`, `demo-seed`, `provision-risk.py` (21 mã, MSFT 29 phiên), `provision-portfolio.py` (AAPL 104,00 cho 20–23/10). Đều exit 0.
- Kết quả: access **2/2**, portfolio **4/4**, risk **8/8** → **14/14 PASS, 0 skip, 0 flaky**.
- Log: `bang-chung-r1/logs/r8-off-*.log`. Log seed đã che email admin demo.

### 8.4 Lệnh trên ứng viên 748af24

| Lệnh | Kết quả |
|---|---|
| `npm run build` (gồm `tsc --noEmit`, `vite build`) | exit 0 |
| `npm test` | 15 tệp, **149/149 ca đạt** |
| `npm run test:e2e:typecheck` | exit 0 |
| Playwright v1, cờ tắt | 14/14 (mục 8.3) |
| Kiểm mobile 390 px, cờ bật | 28/28 (mục 8.2) |

### 8.5 Trạng thái

- Chưa đẩy lên remote tại thời điểm viết tài liệu này. Sau khi đẩy, CI trên SHA `HEAD` mới phải xanh trước khi phát `G-UI1-QAC-2` cho TV3.
- PR #49 giữ Draft. Ready và merge chờ Chủ dự án.
