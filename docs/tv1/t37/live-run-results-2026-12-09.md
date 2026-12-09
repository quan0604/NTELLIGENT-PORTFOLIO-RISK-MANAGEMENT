# TV1-C1 · Trạng thái Playwright live · 2026-12-09

## Điều kiện chạy

Đã dừng stack iprm-gui5-b4. Lần kiểm sớm cho 3.198 MB khả dụng, nhưng preflight ngay trước R1 chỉ còn 864 MB; hai lần đo sau đó là 886 MB và 1.792 MB. Mọi số đều được kiểm bằng `Get-Counter '\Memory\Available MBytes'`; ngưỡng là 3.072 MB. Docker không có container chạy, `vmmemWSL` dùng khoảng 1.921 MB. Không dựng compose, không khởi chạy E2E thật và không dừng WSL/Docker Desktop dùng chung.

R1 bị chặn ở preflight RAM nên R2/R3 cũng **CHƯA CHẠY**. Không phát sinh kết quả PASS, FAIL hoặc SKIP vì Playwright không được khởi chạy; mọi ca dưới đây ghi CHƯA CHẠY cho cả R1–R3. Ca C1-16 đã được bỏ điều kiện test.skip nhưng cũng chưa có kết quả live.

## Tóm tắt lượt

| Suite | Quy mô | R1 | R2 | R3 |
|---|---:|---|---|---|
| V1 | 14 ca / 3 tệp | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | 62 ca / 15 tệp | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| Đối chiếu 14 kịch bản v1→v2 | 14 cặp | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |

## Trạng thái từng ca

Mỗi trạng thái CHƯA CHẠY áp dụng riêng cho R1, R2 và R3. Danh sách tên lấy từ Playwright --list sau khi đồng bộ #85/#89/#90.

| Suite | Ca | R1 | R2 | R3 |
|---|---|---|---|---|
| V1 | access.e2e.ts · T17-13c · người dùng thường vào quản trị rồi đăng xuất | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | access.e2e.ts · T17-13b/d/e · quản trị viên xem đủ ba phần qua HTTPS và tải lại | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | portfolio.e2e.ts · T17-13a/d/e · tạo danh mục, nạp, mua, Dashboard rồi bán | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | portfolio.e2e.ts · T07 · mất phản hồi sau khi API ghi và gửi lại cùng yêu cầu | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | portfolio.e2e.ts · T07 · danh mục trống, form lỗi và mua ngoài phiên | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | portfolio.e2e.ts · T10 · Dashboard hiển thị vị thế có phiên thiếu giá | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | risk.e2e.ts · T13 · mở Rủi ro từ chi tiết danh mục và đối chiếu getRisk | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | risk.e2e.ts · T13 · mở Rủi ro từ Dashboard và đối chiếu cùng kỳ, as_of | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | risk.e2e.ts · T13 · chỉ số đủ 20 lợi suất khớp getRisk | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | risk.e2e.ts · T13 · lịch sử ngắn hiện — kèm lý do và khớp getRisk | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | risk.e2e.ts · T13 · thiếu giá hiện — kèm cặp mã/phiên và khớp getRisk | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | risk.e2e.ts · T13 · NAV bằng 0 hiện bảng rỗng và lý do | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | risk.e2e.ts · T13 · 21 mã, heatmap 20 mã và ngành Chưa phân loại | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V1 | risk.e2e.ts · T13 · lỗi 404 khi mở danh mục không tồn tại | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b3-bell-mock.e2e.ts · B3 chuông · tải, rỗng, lỗi, bàn phím và đánh dấu đã đọc | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b3-fx6.e2e.ts · FX-6 · ba tài khoản, khớp lệnh bằng worker thật và đối chiếu đáp án | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b3-fx7.e2e.ts · FX-7 · worker lịch sử khớp đáp án, lịch sử quy tắc và chuông qua API thật | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b3-fx7.e2e.ts · FX-7 · endpoint admin, đánh dấu đã đọc và đổi tài khoản A→B với phản hồi tới muộn | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b3-paper.e2e.ts · B3 · tạo nhóm, tham gia và giữ nguyên lệnh sai lô trên API thật | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4-ai-toggle.e2e.ts · B4 FX-8 · A bật/tắt trợ lý AI qua tải lại; B đăng nhập thấy đúng trạng thái của B | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4-ai-toggle.e2e.ts · B4 FX-8 · GET /profile giữ công tắc sau reload và đổi tài khoản | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4.e2e.ts · FX-3 · báo cáo tháng đủ dữ liệu PDF/XLSX đối chiếu API và SHA qua UI | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4.e2e.ts · FX-3 · báo cáo tháng PDF/XLSX nhận job, hoàn tất và SHA khớp tệp tải qua UI | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4.e2e.ts · FX-8 · mặc định tắt, lưu bật qua Hồ sơ, tóm tắt có dữ kiện, feedback và tin mô phỏng | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4.e2e.ts · B4 đổi danh mục · phản hồi Tin tức đến muộn của danh mục cũ không ghi đè | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4.e2e.ts · B4 đổi phiên · phản hồi GET tài khoản cũ không ghi đè trạng thái tài khoản mới | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4.e2e.ts · B4 lỗi báo cáo · 422 gắn trường, 429 khóa nút theo Retry-After | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4.e2e.ts · B4 poll · queued → running → done và failed qua phản hồi kiểm soát | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4.e2e.ts · B4 trợ lý lỗi · tóm tắt xử lý 429, 503 và 422 từ phản hồi kiểm soát | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4.e2e.ts · C1 · báo cáo thuộc tài khoản khác trả 404 cho cả danh sách và tệp | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4.e2e.ts · C1 · tóm tắt AI khi thiếu dữ liệu nêu dữ liệu còn thiếu, giữ câu miễn trừ | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-b4.e2e.ts · C1 · tin tức từ chối days ngoài 1..30 và tab vẫn tải được với days hợp lệ | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-c1-alerts-access.e2e.ts · C1 · ngưỡng cảnh báo không phải số bị 422, không tạo quy tắc | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-c1-alerts-access.e2e.ts · C1 · người dùng thường không đặt được quy tắc sync_failed và không gọi được admin | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-c1-alerts-access.e2e.ts · C1 · tắt rồi bật lại quy tắc giữ đúng một quy tắc và trạng thái cuối | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-c1-alerts-access.e2e.ts · C1 · chưa đăng nhập không đọc được thông báo/quy tắc và không thấy điều hướng | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-c1-paper-access.e2e.ts · C1 · lệnh giấy số lượng không hợp lệ bị 422, không thêm lệnh | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-c1-paper-access.e2e.ts · C1 · người ngoài nhóm đọc/đặt lệnh trên danh mục giấy nhận 404 | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-da-tien-te-fx.e2e.ts · B1/FX-1 · mua bán VND qua form khớp phí, thuế, tiền mặt, giá vốn, lãi và NAV | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-da-tien-te-fx.e2e.ts · B1/FX-2 · ghi stock_dividend qua form, đúng asset_id/sàn và nắm giữ sau ghi | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-da-tien-te-fx.e2e.ts · B1/FX-3 · đổi ngoại tệ, số dư từng đồng tiền, NAV/lãi và missing_fx | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-da-tien-te-fx.e2e.ts · B1 · cùng symbol hai sàn gửi đúng asset_id và lịch sử phân biệt sàn | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-da-tien-te-fx.e2e.ts · C1 · danh mục tên trống bị chặn tại form, không gửi yêu cầu tạo | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-da-tien-te-fx.e2e.ts · C1 · đổi ngoại tệ với tỷ giá không phải số bị 422, sổ không thêm dòng | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-da-tien-te.e2e.ts · B1 · tạo danh mục VND, ghi nạp và đổi ngoại tệ qua form v2 | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-da-tien-te.e2e.ts · B1 · form chọn sàn trước, lọc mã và hiện phí dự kiến theo biểu phí | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-da-tien-te.e2e.ts · B1 · danh mục đa tiền seed hiện tiền theo đồng tiền, lãi giá/lãi tỷ giá và phân bổ Sàn/Tiền tệ | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-danh-muc-giu-lua-chon.e2e.ts · giữ T17 qua Khung và trạng thái → Danh mục (desktop, light) | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-danh-muc-giu-lua-chon.e2e.ts · giữ T17 qua Khung và trạng thái → Danh mục (mobile-390, light) | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-danh-muc-giu-lua-chon.e2e.ts · giữ T17 qua Khung và trạng thái → Danh mục (desktop, dark) | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-danh-muc-giu-lua-chon.e2e.ts · giữ T17 qua Khung và trạng thái → Danh mục (mobile-390, dark) | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-danh-muc-giu-lua-chon.e2e.ts · T10 · Hiệu suất Danh mục v2 hiện thiếu giá của phiên mua với TWR — | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-giao-dich-l4.e2e.ts · T17-13a/d/e · nạp, mua, đối chiếu Danh mục, bán và tải lại sổ | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-giao-dich-l4.e2e.ts · T07(a) · mất phản hồi sau khi API ghi và gửi lại cùng yêu cầu | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-giao-dich-l4.e2e.ts · T07(b) · danh mục trống, lỗi form và mua ngoài phiên | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-giao-dich-l4.e2e.ts · bổ sung L4 · rút tiền, 409 thiếu số dư, phân trang và đổi danh mục | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-rui-ro-l5.e2e.ts · T13 · mở Rủi ro từ chi tiết danh mục và đối chiếu getRisk | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-rui-ro-l5.e2e.ts · T13 · mở Rủi ro từ Danh mục giữ kỳ đang xem và đối chiếu cùng kỳ, as_of | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-rui-ro-l5.e2e.ts · T13 · chỉ số đủ 20 lợi suất khớp getRisk | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-rui-ro-l5.e2e.ts · T13 · lịch sử ngắn hiện — kèm lý do và khớp getRisk | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-rui-ro-l5.e2e.ts · T13 · thiếu giá hiện — kèm cặp mã/phiên và khớp getRisk | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-rui-ro-l5.e2e.ts · T13 · NAV bằng 0 hiện bảng rỗng và lý do | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-rui-ro-l5.e2e.ts · T13 · 21 mã, heatmap 20 mã và ngành Chưa phân loại | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-rui-ro-l5.e2e.ts · T13 · lỗi 404 khi mở danh mục không tồn tại | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-sao-ke-theo-doi.e2e.ts · FX-4 · nhập fx4_import.csv qua form, xem trước 25/5, ghi valid_only và nhập lại 0 dòng | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-sao-ke-theo-doi.e2e.ts · FX-4 · danh mục giấy báo 403 forbidden khi xác nhận ghi | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-sao-ke-theo-doi.e2e.ts · theo dõi · tạo, đổi tên, thêm/bỏ mã, giá có as_of, xóa danh sách | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-sao-ke-theo-doi.e2e.ts · bộ lọc · lọc kết hợp đúng tham số và phân trang | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-sao-ke-theo-doi.e2e.ts · FX-5 · beta 1,20; ca phẳng và dưới 20 cặp hiện đúng lý do | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-sao-ke-theo-doi.e2e.ts · C1 · nhập sao kê chế độ tất cả hoặc không gì: có dòng lỗi thì ghi 0 dòng | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-sao-ke-theo-doi.e2e.ts · C1 · xác nhận ghi cùng lô lần hai trả 409 và không nhân đôi giao dịch | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-sao-ke-theo-doi.e2e.ts · C1 · theo dõi: thêm cùng mã lần hai không nhân bản, đổi tên rỗng bị khóa | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-sao-ke-theo-doi.e2e.ts · C1 · so sánh chỉ số trước khi đủ 20 cặp hiện lý do, không bịa số | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-truy-cap-l6.e2e.ts · T17-13b/d/e · quản trị viên xem đủ vùng quản trị qua HTTPS và tải lại (v2) | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-truy-cap-l6.e2e.ts · T17-13c · người dùng thường mở thẳng quản trị, đăng xuất rồi tải lại (v2) | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| V2 | v2-truy-cap-l6.e2e.ts · F4 · A chọn ?p=X, đăng xuất; B đăng nhập về mặc định và không chạm X | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 1 · `access` T17-13c người dùng thường vào quản trị rồi đăng xuất → `v2-truy-cap-l6` “T17-13c … mở thẳng quản trị, đăng xuất rồi tải lại (v2)” | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 2 · `access` T17-13b/d/e quản trị viên xem ba phần + tải lại → `v2-truy-cap-l6` “T17-13b/d/e … vùng quản trị … (v2)” | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 3 · `portfolio` T17-13a/d/e tạo danh mục, nạp, mua, Dashboard, bán → `v2-giao-dich-l4` “T17-13a/d/e · nạp, mua, đối chiếu Danh mục, bán …” | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 4 · `portfolio` T07 mất phản hồi, gửi lại cùng yêu cầu → `v2-giao-dich-l4` “T07(a) …” | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 5 · `portfolio` T07 danh mục trống, lỗi form, mua ngoài phiên → `v2-giao-dich-l4` “T07(b) …” | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 6 · `portfolio` T10 Dashboard có phiên thiếu giá → `v2-danh-muc-giu-lua-chon` “T10 · Hiệu suất Danh mục v2 … TWR —” | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 7 · `risk` T13 mở từ chi tiết danh mục → `v2-rui-ro-l5` ca 1 | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 8 · `risk` T13 mở từ Dashboard, giữ kỳ/as_of → `v2-rui-ro-l5` ca 2 | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 9 · `risk` T13 đủ 20 lợi suất → `v2-rui-ro-l5` ca 3 | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 10 · `risk` T13 lịch sử ngắn hiện — + lý do → `v2-rui-ro-l5` ca 4 | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 11 · `risk` T13 thiếu giá hiện cặp mã/phiên → `v2-rui-ro-l5` ca 5 | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 12 · `risk` T13 NAV bằng 0 → `v2-rui-ro-l5` ca 6 | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 13 · `risk` T13 21 mã, heatmap 20 → `v2-rui-ro-l5` ca 7 | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |
| v1→v2 | 14 · `risk` T13 404 danh mục không tồn tại → `v2-rui-ro-l5` ca 8 | CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |

## Danh sách nguồn

- V1: playwright-list-v1-2026-12-09.txt
- V2: playwright-list-v2-2026-12-09.txt
