# Phiếu G-UI1-QAC-2 · Tái kiểm G-UI1-IMP-1-R1 cho TV3

- Phiếu gốc: G-UI1-IMP-1 (Issue #48) · PR Draft [#49](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/49)
- Phát lúc: 2026-11-30 18:53 (SEAST), chỉ sau khi CI xanh trên đúng SHA đóng băng bên dưới.

## 1. SHA đóng băng

- Ứng viên mã app: `9b08d6246d67bd8eb45bfc3e6b19c44290a0a412`, tree `dd53461cd18f17079b6b9b0f60c706034f2511ee`.
- Commit mã app R1: `748af24c5a400ea5c7bb2ebaa7e2de553e1d4d26`, tree `1564127a8658758650a4ed6cd711d7da25ace128`.
- Commit tài liệu nằm sau SHA đóng băng và không đổi mã app: xem `HEAD` của `tv1/g-ui1-khung-ung-dung` sau khi đẩy phiếu này.

## 2. CI

- PR #49, trên đúng `9b08d62`: **3 đạt, 0 lỗi, 0 đang chạy**, `mergeStateStatus = CLEAN`.
- Thời điểm CI xanh: trạng thái đầu tiên đọc được là 18:53 (SEAST). Công cụ không trả giờ kết thúc từng job, nên không ghi giờ kết thúc chính xác.
- Thời điểm bắt đầu QA: 18:53 (SEAST), lúc phát phiếu này.

## 3. Kết quả đã có trên `9b08d62` (mã app giống `748af24`)

| Kiểm | Kết quả |
|---|---|
| `npm run build` | exit 0 |
| `npm test` | 15 tệp, 149/149 |
| `npm run test:e2e:typecheck` | exit 0 |
| Playwright v1, 14 ca, cờ tắt (access 2/2, portfolio 4/4, risk 8/8) | 14/14, 0 skip, 0 flaky |
| Kiểm mobile 390 px, cờ bật (sáng và tối) | 28/28 |

Log và ảnh: `docs/tv1/g-ui1/bang-chung-r1/logs/`, `docs/tv1/g-ui1/anh-r1-mobile/`. Mục 8 trong `bang-chung-l1-l2.md` có chi tiết.

## 4. Việc TV3 cần tái kiểm

1. Dựng stack cờ tắt từ `9b08d62`: `docker compose -p <project> -f deploy/compose.yaml up -d --build`, không đặt `VITE_UI_V2`. Chạy 14 ca Playwright v1 và xác nhận 14/14, không skip.
2. Dựng stack cờ bật: `VITE_UI_V2=true docker compose -p <project> -f deploy/compose.yaml up -d --build`. Kiểm điều hướng ở 390 px, cả sáng và tối:
   - Thanh dưới có bốn mục đầu và "Thêm". "Hồ sơ rủi ro" đến được qua "Thêm".
   - Quản trị chỉ hiện với tài khoản admin. Tài khoản thường vào `#/quan-tri` thì rơi về trang khung.
   - Tap, Enter, Esc, Tab, nhãn, focus và trạng thái chọn đều đúng. Không cuộn ngang.
3. Ghi lại: SHA, tree, thời điểm bắt đầu và kết thúc QA, kết quả từng ca.

## 5. Ngoài phạm vi phiếu này

- Dòng "Phiên kỳ vọng là 2026-11-27" trên Dashboard (T10): giữ nguyên, DO/Leader quyết định.
- Ready và merge PR #49: chờ Chủ dự án. Phiếu này không cho phép Ready hay merge.
- Không dùng nhánh T22, không dùng PR #7.
