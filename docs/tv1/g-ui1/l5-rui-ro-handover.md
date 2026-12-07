# G-UI1 · L5 Rủi ro và hồ sơ rủi ro (TV1-A2) — bàn giao

Nhánh: `tv1/g-ui1-rui-ro-l5`, tạo từ `origin/main`.

- SHA nền (`origin/main` khi bắt đầu): `245b54f1c19312a587918915a6a88e1afb7afb5a`
- SHA head đã push: ghi trong mô tả Draft PR (không ghi trong tài liệu này để tránh vòng lặp SHA).

## Phạm vi

Thay hai trang chờ `#/rui-ro` và `#/ho-so-rui-ro` trên giao diện v2 bằng màn Rủi ro danh mục và màn Hồ sơ rủi ro.
Chỉ sửa `frontend/**` và `docs/tv1/**`. Giao diện v1 giữ nguyên mặc định.

| Thành phần | Vị trí |
| --- | --- |
| Màn Rủi ro | `frontend/src/v2/pages/RiskPage.tsx` |
| Nội dung Rủi ro (chỉ số, tập trung, tương quan, lỗi) | `frontend/src/v2/risk/RiskView.tsx`, `risk.css` |
| Tải rủi ro, chống ghi đè khi đổi lựa chọn | `frontend/src/v2/risk/riskQuery.ts` |
| Màn Hồ sơ rủi ro | `frontend/src/v2/pages/ProfilePage.tsx` |
| Form hồ sơ (chỉ hiển thị) | `frontend/src/v2/profile/ProfileForm.tsx` |
| Logic bản nháp, kiểm tra, lưu và tải lại | `frontend/src/v2/profile/profile-logic.ts` |
| Nối tuyến và truyền dữ liệu | `frontend/src/v2/App.tsx` (hai tuyến L5 và `portfolioId`, `csrfToken`, kỳ mở đầu) |
| Đường vào từ Danh mục | `frontend/src/v2/pages/PortfolioPage.tsx` (liên kết "Xem rủi ro") |

## Hành vi đã nối

- **Đường vào:** liên kết "Xem rủi ro" nằm trong chi tiết danh mục của v2 (`#/danh-muc`). Trong v2, chi tiết danh mục và Dashboard
  là cùng một màn, nên một liên kết phục vụ cả hai đường vào. Liên kết có dạng `#/rui-ro?p=<id>&period=<kỳ>`.
- **Giữ ID và kỳ:** ID lấy từ hash (`?p=`) và kỳ từ `&period=`. Kỳ 1 ngày không có ở rủi ro nên đưa về Tất cả.
  ID không tồn tại vẫn được giữ trên hash để máy chủ trả 404 đúng như v1; màn không tự đổi sang danh mục đầu tiên.
- **Chống ghi đè:** mỗi truy vấn có mã khóa theo (danh mục, kỳ, ngày chốt, lần thử). Kết quả của mã khác bị bỏ qua, nên
  màn không bao giờ hiện số liệu của lựa chọn cũ. Đổi lựa chọn sẽ hủy yêu cầu đang chạy.
- **Số liệu:** lấy từ `getRisk`, không tính lại. `as_of` lấy từ phản hồi API. MDD thiếu dữ liệu hiện `—` kèm lý do.
  Ca `missing_prices` liệt kê cặp mã và phiên. Ngành `unclassified` hiện "Chưa phân loại". Heatmap tối đa 20 mã,
  ghi "Hiển thị 20 / 21 mã đang nắm giữ". 404 và 422 không có nút "Thử lại".
- **Hồ sơ:** tải bằng `getRiskProfile`. Lưu bằng `saveRiskProfile` với CSRF của phiên shell. Kiểm tra hợp lệ trước khi gửi,
  rồi tải lại từ máy chủ sau khi lưu. Lưu lỗi thì giữ nguyên bản nháp và hiện lỗi theo trường. Nếu lưu được nhưng tải lại lỗi,
  màn báo đã lưu nhưng chưa tải lại được.

## Kiểm thử

Chạy tại `frontend/`, trên SHA nền cộng các thay đổi của A2 chưa commit.

| Lệnh | Kết quả |
| --- | --- |
| `npm ci` | Thành công, `found 0 vulnerabilities` |
| `npm test` | 18 file, 205 ca đạt (nền 17 file, 190 ca; thêm 15 ca v2) |
| `npm run build` | Thành công |
| `npm run build:v2` | Thành công |
| `npm run check:offline` | Thành công, 0 tham chiếu URL ngoài khi chạy |
| `npm run test:e2e:typecheck` | Thành công |
| `npx playwright test` với `IPRM_E2E_V2=on` (`e2e/v2-rui-ro-l5.e2e.ts`) | **Chưa chạy cục bộ.** Cần stack HTTPS thử nghiệm (Docker) |
| Hồi quy v1 Playwright 14/14 | **Chưa chạy cục bộ.** Cần stack |

Unit và contract (`frontend/tests/risk-contract.test.tsx`) hiện render giao diện v2, gồm:

- Đủ 18 ca 200 và 4 ca lỗi của `docs/hop-dong/mau/rui-ro.json` qua `RiskReport` và `RiskFailure` của v2.
- Đọc hồ sơ (`getRiskProfile`) và hiện form đúng giá trị; 404 `risk_profile_not_set` là lỗi có mã.
- Lưu hồ sơ: lưu rồi tải lại; chưa có CSRF không gọi máy chủ; giá trị ngoài miền không gọi API;
  **ca lưu thất bại 422** lấy lỗi theo trường, không tải lại và giữ bản nháp; lỗi 500 báo thông điệp kèm mã yêu cầu;
  đã lưu nhưng tải lại lỗi vẫn báo thành công và đánh dấu chưa tải lại.

Lưu ý: bộ v1 `RiskContent` được khôi phục riêng tại `frontend/tests/risk-contract-v1.test.tsx` (F3, QA lượt 1–2), cùng chạy trong `npm test`; bộ v2 giữ nguyên tại `risk-contract.test.tsx`.

## Spec e2e v2 (8 ca T13)

`frontend/e2e/v2-rui-ro-l5.e2e.ts` dựng dữ liệu qua API thật (đăng ký, đăng nhập một lần, danh mục, giao dịch),
không dùng form v1. Tám ca: mở từ chi tiết danh mục; mở từ Danh mục giữ kỳ 3 tháng; đủ 20 lợi suất; lịch sử ngắn;
thiếu giá; NAV bằng 0; 21 mã và ngành Chưa phân loại; 404. Ca cần dữ liệu bổ sung dùng `provisionRiskFixtures`
và đỏ nếu thiếu cấu hình, như bộ v1.

Đối chiếu dùng `expectRiskScreenMatchesApi` của `e2e/risk.ts`. Các lớp `.risk-summary`, `article.risk-metric`,
`.risk-weights`, `.risk-weight-table`, `table.risk-heatmap`, `.risk-missing` và `.risk-panel` được giữ nguyên trong v2.

## Chưa kiểm

- Chưa chạy spec e2e v2 và hồi quy v1 14/14. Cần stack HTTPS thử nghiệm với `VITE_UI_V2=true` và `IPRM_E2E_V2=on`.
  Workflow `.github/workflows/ci.yml` của nhánh này không có job Playwright, nên phần chạy trên CI cần được gắn ở nơi khác.
- Chưa kiểm trực quan trên trình duyệt. Mọi kiểm tra là đơn vị, hợp đồng, build và kiểu.
- Chưa có ca e2e cho Hồ sơ rủi ro. Phạm vi T13 chỉ có 8 ca Rủi ro; luồng lưu hồ sơ được kiểm trong contract test.
- Dashboard v2 chưa tách màn riêng. Đường vào hiện nằm trong chi tiết danh mục; nếu L3 tách Dashboard, cần thêm liên kết tương ứng.
- Chưa có QA độc lập. Theo hướng dẫn, A2 chuyển cho `QA_TESTER` trên đúng SHA head; Leader xử lý merge sau QA và CI 6/6.

## Sửa F3 theo QA lượt 1–2

- Thêm `frontend/tests/risk-contract-v1.test.tsx` khôi phục đúng bộ hợp đồng v1 `RiskContent`/`RiskError` từ `origin/main`
  (18 ca 200, 4 ca lỗi, nhãn ngành, 2 ca tải rủi ro), giữ nguyên bộ v2 `frontend/tests/risk-contract.test.tsx`.
- Kiểm riêng: `npx vitest run tests/risk-contract-v1.test.tsx` → **26/26 PASS**;
  `npx vitest run tests/risk-contract.test.tsx` → **34/34 PASS**; `npm test` → **231/231 PASS** (19 tệp).
- `npm run build`, `npm run build:v2`, `npm run check:offline`, `npm run test:e2e:typecheck` đều exit 0.
- Playwright v2 trên HTTPS (`VITE_UI_V2=true`, `IPRM_E2E_V2=on`, seed + provision portfolio/risk):
  `v2-danh-muc-giu-lua-chon` 4/4 + `v2-rui-ro-l5` 8/8 = **12/12 PASS**.
- Các assertion thiếu giá, lý do MDD và cặp mã/phiên vẫn giữ trong cả hai bộ; luồng lưu hồ sơ lỗi còn giữ bản nháp nằm ở bộ v2.
- Head sửa F3 ghi trong Draft PR #78 và bảng bàn giao gửi QA; QA chạy lại trên đúng head này.
