# Bàn giao TV1-C1 / T37 · Playwright v2

**Trạng thái:** nhánh đã đồng bộ main, bỏ SKIP của C1-16, cổng cục bộ và sanitizer đạt. Playwright live chưa chạy: kiểm RAM ngay trước khi dựng stack chỉ còn 864 MB, dưới ngưỡng 3.072 MB. PR #87 vẫn Draft; chờ push/CI và QA_TESTER độc lập chạy live.

## 1. Git, phạm vi và nền

| Mục | Giá trị |
|---|---|
| Repository | quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT |
| Nhánh | tv1/t37-playwright-v2 |
| PR | [#87](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/87), giữ Draft |
| Head #87 trước lượt này | 88cbfa72415992a51d2e8e2e83efe1fa7093d77f |
| origin/main sau fetch | f7f4cb7e1284cbd9a32fabf2285fe92e3cb0de2e |
| Merge origin/main | 7994ffb54fa9bf5a2aeea71abd0d595f4532ee11 |
| Kiểm tra ancestry | git merge-base --is-ancestor f7f4cb7e1284cbd9a32fabf2285fe92e3cb0de2e HEAD: PASS |

origin/main tại SHA trên đã chứa #85 (B4, QA lần 2 PASS), #89 (kẹp as_of mặc định theo ngày New York) và #90 (worker healthcheck timeout). Không rebase. Merge không conflict. Sau khi push, mô tả PR #87 là nguồn ghi SHA head 40 ký tự, tree SHA, trạng thái CI và link run của final head.

Thay đổi trong lượt C1 chỉ ở frontend/e2e/** và docs/tv1/t37/**. Không sửa frontend ứng dụng, backend, hợp đồng, deploy hoặc workflow CI. So sánh PR với origin/main và phạm vi cuối cùng được ghi sau push.

## 2. C1-16 và giả định ngày

C1-16 không còn dùng test.skip. Ca kiểm tra A bật → reload, chờ trực tiếp GET /api/v1/profile và đối chiếu assistant_enabled=true với radio Bật; A tắt → reload, GET=false với radio Tắt; đăng xuất rồi đăng nhập B trên cùng trình duyệt, GET và radio phản ánh trạng thái của B. C1-16 đã typecheck nhưng chưa chạy live.

Helper newYorkToday() và assertions trong portfolio.e2e.ts xác nhận as_of mặc định không vượt ngày hiện tại theo America/New_York. Giá fixture gần nhất là 2026-10-23, trước ngày New York 2026-12-09 tại thời điểm kiểm tra. Các ca FX-3 dùng as_of tháng 11/2026 tường minh; ngày cuối 2026-12/2027 trong test nhóm giấy là ngày kết thúc nhóm, không phải kỳ vọng as_of mặc định. Rà soát không thấy ca nào kỳ vọng giá mới nhất nằm sau hôm nay New York.

Bộ mapping hiện có đủ 16 ca C1 và 16 kịch bản theo kế hoạch; ca công tắc Hồ sơ hoạt động trong danh sách Playwright, không còn là SKIP.

## 3. Cổng cục bộ

| Cổng | Kết quả cuối |
|---|---|
| npm test | PASS · 38 files / 348 tests |
| npm run build | PASS · v1 |
| npm run build:v2 | PASS |
| npm run check:offline | PASS · 0 URL ngoài bị cấm trong HTML/CSS |
| npm run test:e2e:typecheck | PASS |
| sanitize-traces.test.ps1 trên Windows PowerShell 5.1, kèm đối chiếu legacy | PASS · 147 PASS / 0 FAIL / 0 SKIP |
| Playwright --list v1 | PASS · 14 ca / 3 tệp |
| Playwright --list v2 | PASS · 62 ca / 15 tệp |

Lượt typecheck đầu sau khi thêm assertion ngày phát hiện dùng matcher số với chuỗi ngày ISO. Đã đổi sang so sánh thứ tự chuỗi YYYY-MM-DD và chạy lại toàn bộ cổng; kết quả cuối ở bảng trên đều PASS.

Sanitizer được kiểm với cookie mảng JSON (mảng chuỗi, cả hai thứ tự name/value) và khóa sk-ant- trong JSON/header; dữ liệu giả chỉ nằm trong thư mục tạm của script. Xem [che-bi-mat-trace.md](che-bi-mat-trace.md).

## 4. Playwright live và RAM

Đã dừng hai container của stack iprm-gui5-b4 để chỉ giữ một stack tại một thời điểm. RAM sau đó dao động: 3.198 MB ở lần kiểm tra sớm, rồi 864 MB ngay trước khi dựng R1; các lần kiểm tra kế tiếp là 886 MB và 1.792 MB. Docker không có container chạy. Ngưỡng an toàn là 3.072 MB, vì vậy không có lệnh compose hay Playwright live nào được chạy. Tại lúc kiểm tra, `vmmemWSL` dùng khoảng 1.921 MB; không dừng WSL/Docker Desktop vì đây là dịch vụ dùng chung trên máy.

| Lượt | v1 | v2 | Đối chiếu v1→v2 | Kết quả |
|---|---:|---:|---:|---|
| R1 | 14 ca | 62 ca | 14 cặp | CHƯA CHẠY |
| R2 | 14 ca | 62 ca | 14 cặp | CHƯA CHẠY |
| R3 | 14 ca | 62 ca | 14 cặp | CHƯA CHẠY |

R1 bị chặn ở bước preflight RAM nên R2/R3 cũng chưa khởi chạy. Không ghi PASS/FAIL/SKIP cho ca chưa khởi chạy. Trạng thái từng ca R1–R3 ở [live-run-results-2026-12-09.md](live-run-results-2026-12-09.md); danh sách Playwright đầy đủ ở [v1](playwright-list-v1-2026-12-09.txt) và [v2](playwright-list-v2-2026-12-09.txt). Cần cấp máy/slot có ít nhất 3 GB RAM khả dụng để chạy tuần tự từng stack, restart edge giữa các tệp đăng nhập, mỗi stack dùng tag frontend riêng và provider stub; sau đó chạy đủ 14 v1, 62 v2 và 14 đối chiếu trong ba lượt liên tiếp.

Không có trace, tệp .network hoặc error-context.md mới do Playwright live chưa chạy. Rà frontend/e2e, test-results và playwright-report không thấy artifact trace/error-context. Không có secret hoặc PII thật được tạo/ghi vào evidence.

## 5. CI, Draft và bàn giao

Sau khi push, CI phải xanh 6/6 trên đúng head; link run và SHA/tree cuối được ghi trong mô tả PR #87. CI hiện không có job Playwright, nên 6/6 không thay thế các lượt live chưa chạy.

PR giữ Draft, không merge. Bàn giao QA_TESTER độc lập với trạng thái rõ ràng: cổng tĩnh PASS; v1 14, v2 62 và đối chiếu 14 đều CHƯA CHẠY do RAM dưới 3.072 MB; C1-16 đã unskip/typecheck nhưng chưa có kết quả live. Không có live trace hoặc error-context mới; chỉ bàn giao các danh sách ca và ma trận CHƯA CHẠY hiện có.

## 6. Tái kiểm sau QA lần 1

- Ca đổi tài khoản ở thẻ trợ lý đăng nhập tài khoản A trước khi tạo danh mục. Ca phân quyền báo cáo đăng nhập cả hai tài khoản qua cùng trợ giúp đăng nhập có hỗ trợ `Retry-After` từ edge. Vẫn restart edge **giữa các tệp** theo quy trình chạy tuần tự.
- Câu miễn trừ có hai bản trong DOM: kết quả ở tab Tóm tắt và tab Tin tức đang ẩn. Kiểm tra bản trong kết quả. Các mục thiếu dữ liệu được kiểm tra trong vùng **Dữ liệu còn thiếu**.
- Trạng thái `failed` của lịch sử sao kê hiện **Ghi thất bại** theo mô hình hiển thị và kiểm thử đơn vị.
- B4 đính kèm snapshot JSON và tệp xuất vào kết quả Playwright. Dùng `IPRM_E2E_OUTPUT_DIR` và `IPRM_E2E_HTML_REPORT` để đặt kết quả ở vùng làm việc dành cho QA. Các tệp bằng chứng đã theo dõi trong Git không phải đích ghi của bộ kiểm.
- Bộ che đã đạt 182 kiểm tra trên Windows PowerShell 5.1. Bộ kiểm thêm giá trị `X-Api-Key` có khoảng trắng hoặc dấu phẩy, JSON lồng trong chuỗi log và đối tượng header có trường xen giữa `name` và `value`.
- Khi đủ 3.072 MB RAM, dựng stack v2 riêng với stub, seed theo hướng dẫn ở trên, rồi bật `IPRM_E2E_V2=on` và `IPRM_E2E_TRACE=on`. Trong `frontend/`, chạy riêng `npm run test:e2e -- v2-da-tien-te-fx.e2e.ts -g "tỷ giá không phải số"`. Ghi bước cuối, HTTP method/path, payload đã che, status/body đã che và thời gian. Kiểm tra liệu UI dừng tại `validateTransactionDraft` trước POST và hiển thị lỗi trường. Nếu không có POST, ghi rõ điều đó và kiểm hợp đồng 422 bằng request API trực tiếp trên fixture. Che trace và kết quả trước khi chia sẻ. Ca hiện vẫn giữ assert 422 và **chưa chạy lại**.
- Ba lượt C1 trên SHA sửa vẫn **chưa chạy** do RAM dưới ngưỡng. Các số ở phần lịch sử bên dưới hoặc ở biên bản QA lần 1 không được dùng làm verdict cho SHA sửa.
