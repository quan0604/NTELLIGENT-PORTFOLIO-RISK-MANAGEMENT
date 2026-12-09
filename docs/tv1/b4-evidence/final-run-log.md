# TV1 B4 · log chạy cuối để QA tái lập

**Ngày:** 2026-12-08 (Asia/Saigon) · **Nền:** `origin/main` `eb8b4bda717b9d9a524f617f81929b125f352fd5` có #86 · **Head:** xem SHA/tree cập nhật trực tiếp trong [PR #85](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/85) sau push.

Mật khẩu, email test, cookie, CSRF, token và thông tin cá nhân không được ghi vào log. Tài khoản quản trị dùng cho E2E được tạo tạm trong DB stack thử nghiệm; không dùng tài khoản thật.

## Frontend gates và danh sách Playwright

| Lệnh | Kết quả |
|---|---|
| `npm ci` | PASS · 75 packages; 0 vulnerabilities reported. |
| `npm test` | PASS · 38 test files, 345 tests. |
| `npm run build` | PASS · bản v1 mặc định. |
| `npm run build:v2` | PASS. |
| `npm run check:offline` | PASS · 0 URL ngoài bị cấm trong HTML/CSS. |
| `npm run test:e2e:typecheck` | PASS. |
| `npm run test:e2e -- --list` với `IPRM_E2E_V2` bỏ trống | PASS · 14 tests/3 files. |
| Cùng lệnh với `IPRM_E2E_V2=on` | PASS · 45 tests/12 files, gồm 37 hồi quy + 8 B4. |

## HTTPS E2E

| Stack/nhóm | Lệnh hoặc nhóm file | Kết quả |
|---|---|---|
| V1 riêng · `iprm-tv1-b3-v1clean`, `https://localhost:29743`, `VITE_UI_V2=false` | `access.e2e.ts` 2; `portfolio.e2e.ts` 4; `risk.e2e.ts` chia 4 + 4 | PASS 14/14. Image frontend v1 được dựng lại từ nhánh này. |
| V2 · `iprm-tv1-b3`, `https://localhost:29443`, UI/backend/worker dựng từ nhánh này, `IPRM_AI_PROVIDER=stub` | bell 1; access/F4 3; sao kê/theo dõi 5; L5 4 + 4; giao dịch L4 4; giữ lựa chọn 5; B1 đa tiền 3; FX-1/2/3 4; B3 paper 1; FX-6 1; FX-7 2 | PASS 37/37. |
| B4 · `iprm-gui5-b4`, `https://localhost:28843`, `VITE_UI_V2=true`, `IPRM_AI_PROVIDER=stub` | `npm run test:e2e -- e2e/v2-b4.e2e.ts` | PASS 8/8 trên lượt cuối. |

V1 dùng DB riêng, không dùng DB FX-3/B3. Lượt retest cuối xác nhận 14/14 V1 và 37/37 V2; V2 chạy tuần tự theo 11 tệp, reset riêng container `edge` giữa các tệp để tránh giới hạn đăng nhập 5/phút của stack. Backend B3 dùng `IPRM_AI_PROVIDER=stub`. Tài khoản admin E2E và dữ liệu seed đều nằm trong DB thử nghiệm. Lệnh seed V2 gặp mã tham gia demo cố định đã tồn tại trong DB; danh mục đa tiền được seed và xác nhận qua API, còn danh mục giấy dùng mã tham gia mới, duy nhất cho tài khoản kiểm thử. Không ghi thông tin đăng nhập hoặc mã tham gia vào evidence.

### Tám ca B4

| Ca | Nguồn phản hồi | Kết quả |
|---|---|---|
| FX-3 đủ dữ liệu, PDF/XLSX, 30 ô số, SHA | API/worker thật, tải qua UI | PASS 1/1. |
| FX-3 gốc thiếu giá/FX, PDF/XLSX, allocation `missing_fx` với value/weight null rồi thành ô trống (không phải 0), SHA | API/worker thật, tải qua UI | PASS 1/1. |
| FX-8 mặc định, GET/PATCH, reload A bật/tắt, B cùng trình duyệt, summary/facts/quota/feedback/news | API thật với provider stub | PASS 1/1. |
| News phản hồi danh mục cũ đến muộn | API thật, giữ route cũ trong Playwright | PASS 1/1. |
| GET profile A đến muộn sau chuyển sang B | GET thật được giữ rồi thả có kiểm soát | PASS 1/1; B giữ state của mình. |
| Báo cáo 422 field mapping và 429 `Retry-After` | Phản hồi kiểm soát | PASS 1/1. |
| Poll `queued → running → done` và `failed` | Phản hồi kiểm soát; `queued → done` còn được kiểm với worker thật ở FX-3 | PASS 1/1. |
| Trợ lý 429 `ai_quota_exceeded`, 503, 422; assistant disabled | Phản hồi kiểm soát cho 429/503/422; 403 thật khi tắt | PASS 1/1. |

Nginx test stack giới hạn đăng nhập 5 lượt/phút, burst 5, trả retry 12 giây. Helper đăng nhập B4 hiện chỉ retry `too_many_attempts` có `Retry-After` tối đa 12 giây; lượt 8/8 cuối đã chạy trọn. Lượt thử sớm hơn có lỗi cấu hình Compose (worker không nhận biến test stack) và 429 giới hạn đăng nhập; cả hai đã được sửa ở cách chạy/helper trước lượt cuối.

## FX-3 và FX-8 evidence

- Job ID, kỳ, `queued → done`, metadata, 30 ô số và SHA cho bốn tệp: [fx3-full-month-reconciliation.md](fx3-full-month-reconciliation.md), [fx3-month-api.json](fx3-month-api.json), [fx3-full-month-api.json](fx3-full-month-api.json).
- A: GET `false` → PATCH bật `true` → reload GET/UI `true` → PATCH tắt `false` → reload GET/UI `false`.
- B cùng trình duyệt: GET `false`, UI Tắt; test đổi phiên riêng lưu B=`true`, đăng xuất/đăng nhập lại B, GET/UI vẫn `true`. GET `false` cũ của A được thả sau đó và không thay state B.
- Dữ liệu API và UI đã lược danh tính tại [fx8-api.json](fx8-api.json) và [fx8-account-switch.json](fx8-account-switch.json).

## Trạng thái bàn giao

- Không còn blocker metadata sau khi #86 vào main; báo cáo thiếu dữ liệu lẫn đủ dữ liệu theo cùng quy tắc nguồn/mô phỏng.
- Không còn blocker đọc lại trạng thái trợ lý; GET theo phiên được đối chiếu với radio trên UI ở các bước A/B.
- Independent QA_TESTER chưa chạy verdict trong lượt IMPLEMENT này. PR #85 vẫn Draft; không merge.
- Link run CI cho SHA head cuối được gắn trong PR sau push; nếu còn job đang chạy thì ghi trạng thái chính xác tại Checks của PR.
