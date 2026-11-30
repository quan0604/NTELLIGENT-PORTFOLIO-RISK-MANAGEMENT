# G-UI1-IMP-1 · Bằng chứng khung L1 và trạng thái dùng chung L2

- Phiếu: GitHub Issue #48 · IMPLEMENT TV1 · PR Draft [#49](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/49) (head `e675469`, không đổi trong G-UI1-E2E-1)
- Nền: `17bcae93af2da7d7fe1c1f23ff9becf14b5e4271` (merge PR #47), tree `e85a2fc090be292c0a670ce8a6f4dc7178fabdd3`
- Ứng viên: `0e1e3457169a3c76fa48aa66f83e1fa6deb32bb6` (mã app, `VITE_UI_V2` tắt). Commit `e675469` (tree `e4fcd350bdc522940d2353ee2efe88c58c2244ab`) chỉ thêm tài liệu so với `0e1e345`; không đổi `frontend/src`, `backend`, `deploy`.
- Nhánh: `tv1/g-ui1-khung-ung-dung`
- Bộ Playwright ổn định (G-UI1-E2E-1): nhánh `tv1/g-ui1-e2e-on-dinh`, commit `2d8ae5c33d565151843583ab2afff7b5331f84aa`, tree `9a3e9dc367bd821ddcbc644314bbf518ea9cd16d`. Commit này chỉ chứa spec, fixture, công cụ nạp dữ liệu, ảnh nền và log.

## 1. Bằng chứng Playwright v1 (14 ca, cùng fixture, cờ tắt)

### 1.1 Điều kiện chạy

- Mỗi lượt: `docker compose -p iprm-g-ui1-base -f compose.yaml down -v --remove-orphans` (xóa volume), `up -d --build`, `wait-healthy.sh`, `demo-seed.sh -p iprm-g-ui1-base`, rồi nạp dữ liệu rủi ro và danh mục. DB mới cho mỗi lượt.
- Cổng: `EDGE_HTTP_PORT=38080`, `EDGE_HTTPS_PORT=38443`, `IPRM_API_SUBNET=10.201.0.0/24` (biến môi trường, không đổi repo).
- Trình duyệt: Playwright, Desktop Chrome, 1280×720, không trace (`IPRM_E2E_TRACE=off`).
- Nạp dữ liệu: `frontend/e2e/provision-risk.py` (21 mã M01–M21 giá 100,00 ngày 13/10; MSFT 29 phiên 01/09–12/10) và `frontend/e2e/provision-portfolio.py` (AAPL giữ giá 104,00 cho 20–23/10, `source = fixture`, `is_simulated = true`). Cả hai chạy trong container backend qua `docker compose exec`. Ca `risk` gọi cùng script qua `IPRM_E2E_PROVISION_VIA=host` (Docker của máy Windows), không cần bật WSL integration.
- Spec: cùng một bản vá test (commit `2d8ae5c`) cho cả hai SHA. Nghỉ 75 s giữa các tệp spec (giới hạn đăng nhập 5/phút/IP).

### 1.2 Kết quả từng ca

Ảnh nền có trong `docs/tv1/g-ui1/anh-nen-v1/base-17bcae9-e2e1/` (14 ảnh, đặt theo mã ca). Ảnh của lượt ứng viên không commit.

| Ca | Spec:dòng | Nền `17bcae9` | Ứng viên `e675469` | Ảnh nền | Log |
|---|---|---|---|---|---|
| T17-13c · người dùng thường vào quản trị rồi đăng xuất | access:4 | PASS | PASS | `T17-13c.png` | `r4-base-access.log` / `r5-cand-access.log` |
| T17-13b/d/e · quản trị xem đủ ba phần qua HTTPS và tải lại | access:22 | PASS | PASS | `T17-13b-d-e.png` | như trên |
| T17-13a/d/e · tạo danh mục USD, nạp, mua, Dashboard rồi bán | portfolio:17 | PASS | PASS | `T17-13a-d-e.png` | `r4-base-portfolio.log` / `r5-cand-portfolio.log` |
| T07 · mất phản hồi sau khi API ghi và gửi lại | portfolio:96 | PASS | PASS | `T07-mat-phan-hoi.png` | như trên |
| T07 · danh mục trống, form lỗi và mua ngoài phiên | portfolio:148 | PASS | PASS | `T07-danh-muc-trong.png` | như trên |
| T10 · Dashboard hiển thị vị thế có phiên thiếu giá | portfolio:182 | PASS | PASS | `T10-dashboard-thieu-gia.png` | như trên |
| T13 · mở Rủi ro từ chi tiết danh mục | risk:70 | PASS | PASS | `T13-chi-tiet-danh-muc.png` | `r4-base-risk.log` / `r5-cand-risk.log` |
| T13 · mở Rủi ro từ Dashboard, đối chiếu cùng kỳ | risk:91 | PASS | PASS | `T13-dashboard.png` | như trên |
| T13 · chỉ số đủ 20 lợi suất khớp getRisk | risk:109 | PASS | PASS | `T13-20-quan-sat.png` | như trên |
| T13 · lịch sử ngắn hiện, kèm lý do | risk:125 | PASS | PASS | `T13-lich-su-ngan.png` | như trên |
| T13 · thiếu giá hiện, kèm cặp mã/phiên | risk:141 | PASS | PASS | `T13-thieu-gia.png` | như trên |
| T13 · NAV bằng 0 hiện bảng rỗng và lý do | risk:160 | PASS | PASS | `T13-nav-0.png` | như trên |
| T13 · 21 mã, heatmap 20 mã, ngành Chưa phân loại | risk:175 | PASS | PASS | `T13-21-ma.png` | như trên |
| T13 · lỗi 404 khi mở danh mục không tồn tại | risk:200 | PASS | PASS | `T13-404.png` | như trên |

Tổng kết:

| Lượt | Ngày / cách chạy | Access | Portfolio | Risk | Kết quả |
|---|---|---|---|---|---|
| Nền `17bcae9` | Reset đầy đủ, nạp đầy đủ | 2/2 | 4/4 | 8/8 | **14/14 PASS** |
| Ứng viên `e675469` (lượt sạch) | Reset đầy đủ, nạp đầy đủ | 2/2 | 4/4 | 8/8 | **14/14 PASS** |

Ghi chú lượt ứng viên:
- Lượt `r4-cand` (đầu tiên, cũng 14/14) có provisioning báo `inserted = 0` cho cả hai script, dù stack vừa reset. Điều này không khớp với lượt nền và với lượt sạch. Chưa xác định được nguyên nhân; kết quả lượt đó không dùng làm căn cứ. Log giữ trong `logs/r4-cand-*.log`.
- Lượt sạch `r5-cand` đã nạp đầy đủ (21 mã, MSFT 29 phiên, AAPL 4 phiên) và chạy 14/14. Lượt này là căn cứ cho ứng viên.
- Lượt `r5` đầu tiên bị hủy vì `run-shot` trỏ tới `playwright.shot.config.ts`, tệp đã xóa trước khi commit. Lỗi do quy trình chạy, không do spec. Spec chạy lại không dùng cấu hình ảnh. Log: `logs/r5-chain-failed-config.log`.

### 1.3 T17-13a/d/e: danh mục USD, tiền mặt và NAV 23/10

- Ca tạo danh mục qua API với `base_currency = USD`, xác minh `base_currency` trên phản hồi và trên màn hình trước khi dùng (`createUsdPortfolio` trong `fixtures.ts`). Lý do: danh mục VND mặc định đọc qua engine v2, không quy đổi được vì bảng tỷ giá dừng ở 23/10, nên tiền mặt báo 0 (`missing_fx`).
- Kỳ vọng sau khi sửa (đều được assert trong spec, cả hai SHA đều qua):
  - Ngày chốt mặc định của valuation: `2026-10-23` (`seed.latestPricedSession`, phiên giá mới nhất trong kho).
  - Valuation tại 23/10: `cash = "498.00"`, `nav = "1018.00"` (498 + 5 × 104,00); UI hiện `1.018,00 USD`.
  - Performance `period=ALL` tại 23/10: `twr = 1.80 %`.
  - Lượng giữ nguyên `498,00 USD` trên lưới giao dịch.
- Ca demo tại 15/10 vẫn assert `cash 498.00`, `nav 1003.00`, `twr 0.30 %`. Holdings tại 19/10: `cash 737.00`, `realized_pnl 38.20`.
- Phản hồi JSON thô không lưu trong log (trace tắt). Giá trị được kiểm bằng assertion trong spec; xem mục 6.

### 1.4 T10: Dashboard có phiên thiếu giá

- Ca đọc `as_of` từ phản hồi `valuation` (23/10), rồi chờ đúng request `performance?period=ALL&as_of=2026-10-23`. Lỗi cũ là chờ `as_of=2026-10-19` cố định, nên hết 45 s.
- Kết quả: `twr.value = null`, `reason = missing_prices`; `missing_prices` chứa `AAPL · 2026-10-12`; UI hiện "—" với lý do.
- Ca risk tương ứng (`T13 · thiếu giá hiện`) cũng qua với cùng cặp mã/phiên.

### 1.5 Ca risk: provisioning

- Lượt sạch `r5-cand`: `{"symbols": 21, "symbol_prices_inserted": 21, "history_symbol": "MSFT", "history_sessions": 29, "history_inserted": 29, ...}`; AAPL `{"carry_sessions": 4, "carry_inserted": 4, "carry_close": "104.00"}`.
- Lượt nền `r4-base` có cùng số lượng chèn. Truy vấn DB nền sau lượt chạy: MSFT có 34 dòng từ 01/09 đến 19/10, và mỗi mã M01–M21 có 1 dòng ngày 13/10, khớp với nạp đầy đủ.
- Ca risk không còn `skip`. Hai ca trước đó bị BLOCKED do WSL không có Docker; đã giải quyết bằng `IPRM_E2E_PROVISION_VIA=host`, không đổi cài đặt hệ thống.

### 1.6 Ảnh nền và an toàn dữ liệu

- `docs/tv1/g-ui1/anh-nen-v1/base-17bcae9-e2e1/`: 14 ảnh lượt nền, đặt theo mã ca. Đây là lượt đầy đủ của G-UI1-E2E-1.
- Các thư mục `anh-nen-v1/base-17bcae9/` và `candidate-0e1e345/` của lượt trước (12 ảnh mỗi SHA, nhiều ca chưa đạt) **đã cũ**, giữ để đối chiếu và không dùng làm bằng chứng.
- Ảnh tự chụp (`screenshot: "on"`) không che dữ liệu. Ảnh có email tài khoản thử nghiệm ngẫu nhiên `t16-…@example.com` và email admin demo `admin@example.com`. Không có mật khẩu, token hay mã phiên trên ảnh.
- Kiểm tra log: không có giá trị mật khẩu admin trong bất kỳ log nào đã commit (grep giá trị từ `admin.env`, 0 khớp). Log HTML và `error-context.md` không đưa vào repo.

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
| `npm run test:e2e:typecheck` | Thành công (cả trên `2d8ae5c`) |
| `npm run build:v2` | Thành công |
| `npm run check:offline` | 0 tham chiếu ngoài bị cấm |
| `python docs/tv1/g-ui0/src/build.py` | Thành công |
| `python docs/tv1/g-ui0/src/check.py` | ĐẠT: token đồng bộ, tương phản 64/64, cấu trúc 44/44, IMP-10/11/12/13 |
| `reset-run2.sh` (reset, `up -d --build`, `wait-healthy.sh`, `demo-seed.sh`, `provision-risk.py`, `provision-portfolio.py`) | Thành công, lượt nền và lượt sạch ứng viên |
| `npx playwright test <spec>` (access, portfolio, risk), `IPRM_E2E_PROVISION_VIA=host` | Nền 14/14, ứng viên lượt sạch 14/14 (mục 1.2) |

Kiểm tài nguyên mạng ngoài:
- `check:offline`: 0 URL bị cấm trong HTML/CSS. Một URL nằm trong chú thích bản quyền Tailwind của CSS v1 (không tải lúc chạy). Các chuỗi URL trong JS là namespace SVG/MathML/XML và liên kết lỗi React.
- Trình duyệt: yêu cầu mạng lúc chạy chỉ đến cùng origin; font Inter đóng gói cục bộ.

## 5. Ràng buộc phạm vi

- Không đổi backend, không đổi hợp đồng API, không làm L3–L6. Lượt G-UI1-E2E-1 chỉ đổi spec, fixture và công cụ nạp dữ liệu.
- Không gỡ giao diện v1. `main.tsx` chỉ rẽ nhánh theo `VITE_UI_V2`, mặc định tắt.
- Giữ VND là mặc định tạo danh mục. Ca T17 tạo danh mục USD qua API để kiểm, không đổi mặc định.
- Không dùng nhánh T22, không dùng PR #7.
- PR #49 ở trạng thái Draft, head `e675469` không đổi.

## 6. Còn lại, chưa hoàn tất

1. **Phản hồi JSON thô của T17/T10 không được lưu.** Giá trị được kiểm bằng assertion và các assertion đều qua trên cả hai SHA. Nếu cần bản ghi thô, phải thêm log phản hồi hoặc bật trace ở lượt sau.
2. **Ảnh lượt ứng viên chưa commit**, vì yêu cầu chỉ có ảnh lượt nền. Ảnh nằm trong `scratchpad/g-ui1/r5-cand-*/` nếu cần.
3. **Nguyên nhân `inserted = 0` của lượt `r4-cand` chưa xác định.** Lượt sạch `r5-cand` không tái hiện. Lượt `r4-cand` không dùng làm căn cứ.
4. **Bằng chứng nằm trên nhánh `tv1/g-ui1-e2e-on-dinh` (`2d8ae5c`), chưa gộp vào PR #49.** Gộp hoặc cherry-pick vào PR là quyết định của người dùng.
5. **CI chưa kiểm tra** trên `2d8ae5c` hoặc `e675469`. QAC-1 chưa giao: cần ứng viên đóng băng trên remote và CI xanh đúng SHA.
6. Stack Compose `iprm-g-ui1-base` đang chạy lượt sạch ứng viên `e675469`. Chưa gỡ.
