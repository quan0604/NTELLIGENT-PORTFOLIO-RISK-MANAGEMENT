# Kịch bản kiểm tích hợp V3

Tài liệu mô tả cách kiểm F08 trên dữ liệu thử. Chỉ thực hiện trên stack Compose có project, image tự build, mạng, volume, cơ sở dữ liệu và cổng riêng. Kết quả nghiệm thu thuộc Chủ dự án. Các phép kiểm dùng fixture, PostgreSQL pytest và stack HTTP thực được ghi riêng.

## Chuẩn bị môi trường

1. Chốt SHA bằng các lệnh G trong kế hoạch. Ghi nhánh, HEAD, cha, index, trạng thái và remote. Giữ nguyên tệp đang có trong checkout chung. Có thể xuất đúng SHA bằng git archive ra thư mục ngoài Git để cài dependency và build.
2. Kiểm kê listener, Docker project, container, image, network và volume trước khi chọn tên và cổng. Không dùng 8443, 9443, 9080, 9025, 19448, 19472 hoặc DB website. Cổng 5439 chỉ dùng cho pytest sau khi xác minh đúng project và fixture tạo schema riêng từng test.
3. Dùng bộ Compose deploy/compose.yaml, compose.mail.yaml, compose.v3.yaml và compose.v3.mail.yaml với một override riêng ngoài Git. Đặt project và tag image riêng cho backend, frontend, edge. Các dịch vụ migrate, maintenance, worker và feed dùng tag backend của chính project thử. Chọn subnet không trùng, volume mới và chỉ bind loopback.
4. Tạo tệp môi trường thử ngoài Git với khóa ngẫu nhiên. Tắt OAuth thật, dùng AI stub, feed simulated và SMTP trỏ Mailpit của project thử. Không nạp .env của website. Kiểm cấu hình hợp nhất trong bộ nhớ và chỉ ghi những trường an toàn như project, image, port, subnet, build args và chế độ feed. Frontend cần VITE_UI=v3 và VITE_UI_V2 rỗng. Không lưu cấu hình đã nội suy.
5. Build từ bản xuất đúng SHA, khởi chạy project thử, xác minh nhãn container và tên DB trước mọi lệnh ghi. Chỉ chạy migration vào DB thử. Kiểm health, HTML, entry JS và shell V3 qua Nginx. Ghi riêng kết quả TLS nghiêm ngặt. Playwright có thể bỏ qua lỗi chứng chỉ tự ký trên loopback, điều này không xác nhận TLS của website.
6. Nạp catalog và dữ liệu thị trường thử bằng các lệnh seed của ứng dụng. Với ví dụ DEMO, cần asset hợp lệ và giá đóng 100 ngày 14/10/2026, 120 ngày 15/10/2026. What-if dùng ngày chốt mới nhất của kho giá, nên cần thêm giá DEMO 120 tại đúng phiên chốt đó trong DB thử. Xác minh DB và project trước khi thêm dữ liệu. Ghi nguồn fixture và ngày chốt thực tế.

## Tài khoản và sổ giao dịch

1. Đăng ký và đăng nhập hai tài khoản thử bằng hai ngữ cảnh trình duyệt độc lập. Tạo danh mục USD A và B. Nạp A 1.000 USD, B 2.500 USD. Xác nhận mỗi tài khoản chỉ nhìn thấy danh mục của mình.
2. Gửi yêu cầu đọc và ghi ID của tài khoản kia theo cả hai chiều. Các endpoint danh mục cần trả 404. Yêu cầu ghi thiếu hoặc sai CSRF cần trả 403. Đăng xuất và kiểm yêu cầu cần phiên trả 401. Kiểm sửa đồng thời theo cơ chế khóa hoặc phiên bản của từng endpoint, đối chiếu dữ liệu đã lưu.
3. Trong A, mua 5 DEMO giá 100 phí 2 ngày 14/10/2026, bán 2 giá 120 phí 1 ngày 15/10/2026. Đối chiếu API tại ngày 15/10, UI và truy vấn chỉ đọc trong DB thử.

| Đại lượng | Giá trị tính tay |
| --- | --- |
| Tiền sau mua | 498,00 USD |
| Giá vốn sau mua | 502,00 USD |
| Tiền sau bán | 737,00 USD |
| Số lượng còn lại | 3 |
| Giá vốn còn lại | 301,20 USD |
| Lãi đã thực hiện | 38,20 USD |
| Lãi chưa thực hiện tại giá 120 | 58,80 USD |
| NAV tại giá 120 | 1.097,00 USD |
| TWR chuỗi NAV 1.000 → 998 → 1.097 | 9,70% |

Tính bằng số thập phân và làm tròn HALF_UP tại ranh giới API theo đơn vị trường. Đối chiếu rủi ro và báo cáo với khoảng thời gian cùng nguồn giá. Nếu thiếu lịch sử, ghi trạng thái thiếu dữ liệu và trường null.

4. Mở Thử trước khi mua, chọn DEMO và nhập số lượng hợp lệ. So sánh kết quả API với UI. Chụp số đếm và giá trị sổ, phiên bản danh mục và số audit của người dùng bằng giao dịch SQL chỉ đọc trước và sau. Các giá trị phải giữ nguyên. Phân biệt giá trị 0 với null khi chưa đủ dữ liệu để tính.

## Phản hồi đến muộn

Chạy frontend/e2e/v3-chot.e2e.ts trên bundle V3 đã build. Fixture giữ phản hồi A đến khi B đăng nhập và dùng transport cố ý bỏ qua abort. Kiểm cả A → B và A → B → A. Thử phản hồi 200, 401 và 500. Tài khoản đang mở phải giữ nguyên dữ liệu, lựa chọn và không hiện toast từ phiên cũ. Lưu cả kết quả lỗi khi có.

Ở mốc kiểm 2026-12-17, ca 401 đến muộn làm phiên B bị đưa về màn đăng nhập. Đây là finding cần FIX riêng và kiểm lại. Các ca 200, 500 và A → B → A được ghi trong kết quả Playwright. Kiểm này dùng fixture ở lớp HTTP trình duyệt.

## Đặt lại mật khẩu

1. Từ trang đăng nhập, yêu cầu đặt lại cho tài khoản thử A. Chỉ lấy thư của A từ Mailpit của project thử.
2. Mở liên kết trên origin thử, đặt mật khẩu mới. Kiểm phiên cũ trả 401, đăng nhập bằng mật khẩu mới thành công. Dùng lại token phải bị từ chối.
3. Che liên kết, token, cookie, mật khẩu và nội dung thư trong mọi bằng chứng. Các test PostgreSQL cho trường hợp token hết hạn và dùng lại.

## Phân tích và biểu đồ

1. Mở bốn tab Tổng quan, Kỹ thuật, Mùa vụ và Tin tức. Ghi nguồn nến và nhãn trên UI. Đổi mã A → B → A, kiểm phản hồi trễ, ngắt và nối lại SSE. Với quote live, ngưỡng 19.000 và 20.000 ms còn hợp lệ, 20.001 ms là quá hạn. Feed simulated có nhãn và quy tắc riêng.
2. Kiểm SMA 20/50/200, EMA 20, Bollinger Bands, VWAP, RSI, MACD, Stochastic và ATR. Sau hai pane phụ, thử thêm pane thứ ba và xác nhận bị chặn. Thử các nhóm Lines, Fibonacci và Shapes. Lưu bản vẽ, tải lại, gửi phiên bản cũ và kiểm 409.
3. Mở Script, chạy mẫu Cắt MA 20/50, xem kết quả kiểm thử chiến lược và lưu. Chọn mốc replay, kiểm nến sau mốc không hiển thị, chạy và tạm dừng, thoát về giá live. Ghi riêng kết quả fixture và dữ liệu stack thật.
4. Ngắt mạng trình duyệt, nối lại và kiểm tải lại dữ liệu. Với dữ liệu rỗng hoặc lỗi API, dùng fixture riêng để kiểm trạng thái và nút thử lại. Ghi rõ trường hợp đã chạy bằng stack thật.

## Cảnh báo giá

1. Tạo cảnh báo qua UI gần giá hiện tại của feed simulated. Ghi ID, hướng, mức giá và thời gian quan sát. Chờ feed vượt mức trong ngân sách đã định, kiểm API triggered và nhật ký.
2. Đếm toast và thư trong Mailpit theo tài khoản, đợi ít nhất một chu kỳ polling và gửi thư tiếp theo rồi đếm lại. Mỗi cảnh báo chỉ được thông báo một lần.
3. Tắt nhận thư trên tài khoản thử và tạo cảnh báo mới. Kiểm trạng thái skipped và không có thư mới. Chỉ trong project thử, ngắt Mailpit để kiểm lỗi SMTP và trạng thái failed theo hợp đồng. Khởi động lại Mailpit trong khối cleanup.

## Lệnh kiểm và dọn dẹp

Chạy F tuần tự trong frontend của bản xuất thử.

~~~powershell
npm.cmd test -- --run
$env:VITE_UI='v3'
npm.cmd run build
Remove-Item Env:VITE_UI
npm.cmd run build:v2
npm.cmd run check:offline
npm.cmd run test:e2e:typecheck
~~~

Chạy các test PostgreSQL liên quan với DB pytest đã xác minh và basetemp mới, sau đó kiểm migration head và hợp đồng mẫu. Chỉ truyền URL DB thử và khóa thử vào tiến trình. Ghi exit code, pass, fail, skip và cảnh báo.

Đặt origin HTTPS loopback và chế độ V3 trước cả lệnh liệt kê.

~~~powershell
$env:IPRM_E2E_BASE_URL='https://127.0.0.1:<cong-thu>'
$env:IPRM_E2E_V3='on'
$env:IPRM_E2E_V2='off'
npm.cmd run test:e2e -- --list
npm.cmd run test:e2e -- e2e/v3-chot.e2e.ts --workers=1
npm.cmd run test:e2e -- --workers=1
~~~

Lưu log, ảnh và JSON đã khử dữ liệu ngoài Git. Trong finally, dừng đúng tiến trình và dọn đúng project, image, network, volume thử sau khi xác minh danh tính. Đối chiếu tài nguyên và listener được bảo vệ trước và sau. Trình duyệt Playwright bỏ qua lỗi TLS loopback theo cấu hình hiện tại.

## Kết quả kiểm tại SHA be694a2378832ebe17cb0175c04f2c37667ae435

- Bộ Playwright F08 có 6 ca, gồm một ca kiểm hàm ranh giới thời gian. Năm ca đạt, ca phản hồi 401 đến muộn lỗi. Sau khi B đăng nhập, phản hồi session_expired của A đưa B về trang đăng nhập và hiển thị thông báo cũ. Tái hiện bằng ca delayed account responses do not change the active account (401) trong v3-chot.e2e.ts. Cần giao FIX riêng và chạy lại F08 trên SHA mới.
- Stack Compose riêng dùng Nginx, PostgreSQL, Mailpit, feed simulated và AI stub. Health, HTML và entry JavaScript trả 200 khi chẩn đoán có bỏ xác minh TLS. TLS nghiêm ngặt lỗi chứng chỉ tự ký. Kết quả này không xác nhận TLS website.
- Ví dụ DEMO qua API cho tiền 737,00 USD, giá vốn 301,20 USD, lãi đã thực hiện 38,20 USD, lãi chưa thực hiện 58,80 USD, NAV 1.097,00 USD và TWR 9,70%. Sau mua, tiền 498,00 USD và giá vốn 502,00 USD. UI hiển thị tiền 737,00 USD, giá trị vị thế 360,00 USD và lãi chưa chốt 58,80 USD. SQL chỉ đọc xác nhận ba dòng giao dịch và số thứ tự cuối bằng 3.
- What-if có số giao dịch, số thứ tự cuối, thời điểm sửa danh mục và số audit giữ nguyên trước/sau. Trường biến động có giá trị 0,00 trước lệnh giả định và null sau lệnh khi thiếu lịch sử.
- Đặt lại mật khẩu qua Mailpit thu hồi phiên cũ. Kiểm dùng lại token và sửa đồng thời nằm trong bộ pytest PostgreSQL. Cảnh báo vượt mức trên feed simulated có một toast và một thư sau 25 giây quan sát thêm. Tắt nhận thư cho trạng thái skipped và không có thư mới. Ngắt Mailpit riêng cho trạng thái failed.
- Bốn tab phân tích, chuyển mã, kết nối lại SSE, 10 chỉ báo, giới hạn hai pane, lưu và tải bản vẽ, xung đột 409, script và chiến lược đã được kiểm trên stack thử. Replay đã được mở, chạy và thoát trên stack. Các ca chống lộ nến tương lai, giá khi thoát, dữ liệu rỗng và lỗi thử lại còn có bằng chứng riêng từ test fixture và mô hình. Hàm staleState được kiểm bằng các mốc thời gian cố định. Feed simulated có quy tắc riêng.
- Frontend có 657 unit đạt. Bộ PostgreSQL liên quan có 353 ca đạt. Lượt Playwright đầy đủ cuối có 238 ca đạt và 1 ca lỗi trong 239 ca. Lượt trước khi bổ sung ca ghi UI có 237 ca đạt và 1 ca lỗi trong 238 ca. Build V3, build V2 cục bộ, kiểm offline, typecheck và kiểm hợp đồng mẫu đều đạt. Không có ca bỏ qua trong các lượt trên.
- Stack đầu tiên trả trạng thái rủi ro missing_prices cho ví dụ DEMO có ít lịch sử. Một lượt stack riêng dùng chuỗi F08RISK 100 → 120 → 90 cho mức sụt giảm lớn nhất 25,00%, NAV 900,00 USD. UI hiển thị −25,0%. Độ biến động trả null với trạng thái insufficient_data.
- Đã tải và đọc PDF và XLSX của ví dụ DEMO. Cả hai khớp NAV 1.097,00 USD, tiền 737,00 USD, lãi đã thực hiện 38,20 USD, lãi chưa thực hiện 58,80 USD và TWR 9,70%. Mã băm tệp tải khớp mã trong API.
- Trong stack riêng, mở URL danh mục A bằng phiên B rồi thêm giao dịch qua UI. Request dùng danh mục và CSRF của B. SQL xác nhận sổ A không đổi và sổ B tăng một dòng. Fixture trình duyệt dùng định tuyến HTTP giả lập, không xác minh cookie thật. Kiểm quyền sở hữu và CSRF trên PostgreSQL có bằng chứng riêng.
- Replay trên stack đối chiếu giá cuối hiển thị với nến ứng với mốc đang phát. Tại hai mốc còn lần lượt 41 và 40 nến phía sau trong chuỗi nguồn. Khi thoát, giá hiển thị khớp nến mới nhất được lấy lại từ feed simulated. Đã lưu và tải nét Fibonacci cùng hình chữ nhật.
- Hai lượt project thử, image, network, volume và listener đã được dọn. Danh sách tài nguyên và listener được bảo vệ trước/sau không đổi trong lần kiểm này.

## Kiểm độc lập cuối trên SHA 47a69e96801eb2e832223fd876ff4171928a3b33

Mã sản phẩm được kiểm ở SHA trên, cha là be694a2378832ebe17cb0175c04f2c37667ae435. Hai tệp kiểm F08 chưa được theo dõi tại thời điểm chạy đã được chép nguyên trạng vào bản xuất thử. SHA256 của frontend/e2e/v3-chot.e2e.ts là B9635C9A6A7B0294C0800FAA5042A8908D75A846F89FE7CB0F8528F2FB6CDA25. SHA256 của backend/tests/test_f08_account_isolation_pg.py là 3ED953A80CD88C3CE39B64686050B7B9163C8BB8C6AD858CD102C45AE4C33DA4.

### Stack và phiên thực

- Project Compose riêng có PostgreSQL, Mailpit, Nginx, backend và frontend tự build, feed simulated và AI stub. OAuth thật tắt. Build args VITE_UI=v3 và VITE_UI_V2 rỗng. Chỉ dùng cổng loopback và dữ liệu tài khoản thử.
- Health, HTML và entry JS qua Nginx trả 200. SHA256 entry JS 0b4950917a8dd7aedcdf30769ab79822a806502feeaf34efaf942df300bd7de9 khớp tệp trong container frontend. Bundle có mountV3 và không có mountV2.
- TLS xác minh nghiêm ngặt báo DEPTH_ZERO_SELF_SIGNED_CERT trên origin thử. Trình duyệt bỏ qua lỗi TLS của chứng chỉ loopback theo cấu hình Playwright. Website thật chưa được kiểm TLS trong lượt này.
- Đăng ký, đăng nhập A/B và tạo hai danh mục riêng qua UI đều đạt. API xác nhận danh sách riêng, đọc và ghi chéo trả 404 hai chiều, thiếu CSRF trả 403.
- Đăng xuất qua UI khiến cookie phiên cũ trả 401. Chuyển A → B → A giữ đúng tài khoản và danh mục. Tài khoản B vẫn có phiên hợp lệ sau khi A đặt lại mật khẩu.
- Yêu cầu quên mật khẩu qua UI, nhận thư trong Mailpit riêng và đặt lại qua liên kết đều đạt. Phiên A cũ trả 401 với mã session_expired, UI trở về đăng nhập. Mật khẩu mới đăng nhập được. Gửi lại token đã dùng trả 400 invalid_or_expired_reset_token. Không lưu token, cookie hoặc mật khẩu trong bằng chứng.
- Một ca hết hạn bổ sung đặt expires_at của đúng phiên tài khoản thử về quá khứ trong DB riêng. API trả 401 session_expired và UI trở về đăng nhập. Đây là phép mô phỏng thời điểm hết hạn, chưa chờ hết hạn theo thời gian thực.

### Fixture, PostgreSQL và frontend

| Phép kiểm | Kết quả |
| --- | --- |
| Playwright F08 trên bundle production | 6 đạt, 0 lỗi, 0 bỏ qua |
| PostgreSQL riêng, test cô lập và reset | 8 đạt, 0 lỗi, 0 bỏ qua, 4 cảnh báo Pandas |
| F unit | 673 đạt, 0 lỗi, 0 bỏ qua |
| Build V3, build V2 cục bộ, offline, typecheck E2E | Mỗi lệnh exit 0 |
| E liệt kê | 239 ca, exit 0 |
| E đầy đủ V3, một worker | 239 đạt, 0 lỗi, 0 bỏ qua, exit 0 |

Các ca phản hồi muộn 200/401/500, A → B → A và giao dịch dùng fixture HTTP bỏ qua abort. Ca biên quote 20 giây kiểm hàm với đầu vào cố định. Luồng Mailpit, cookie, CSRF và hết phiên ở trên dùng backend và PostgreSQL thực của project thử. Bằng chứng nghiệp vụ, biểu đồ và cảnh báo đầy đủ từ lượt QA trước được giữ theo SHA be694a2; lượt này không lặp toàn bộ các luồng đó.

### Responsive 640 px nền sáng

- Chạy nguyên ca v3-dap-ung.e2e.ts với một worker, 20 lượt liên tiếp. Cả 20 đạt, mỗi lượt exit 0. Giữ nguyên assertion và timeout.
- Phép đo bổ sung có 20 lượt, mỗi lượt ghi trang, vùng workspace và biểu đồ ở lúc tải, sau resize và qua ba frame. Trong 100 mẫu, document, workspace và biểu đồ đều không tràn tại các mốc đo. Mẫu điển hình có scrollWidth/clientWidth 640/640.
- Lượt E2 trước có 238 đạt và 1 lỗi tại resize với 988/640 px. Lượt cuối của IMPLEMENT đạt 239/239. Lượt độc lập này đạt 239/239. Chưa tái hiện lỗi tại thời điểm assertion. Nguyên nhân của lần lỗi gốc còn mở. Chẩn đoán trước đó đã quan sát canvas còn rộng 988 px ngay tại sự kiện resize trên cả SHA cha và FIX1, sau đó trở về 640 px. Điều này phù hợp với khả năng cập nhật ResizeObserver đến sau sự kiện, chưa xác nhận nguyên nhân chính xác của lượt lỗi gốc.
- Lượt khởi chạy E đầu gặp cảnh báo stderr của Node dưới Windows PowerShell và trình bao dừng sau khi liệt kê thành công. Chạy lại bằng PowerShell 7, E mục tiêu và E đầy đủ đều exit 0. Không thay đổi test hay timeout.

### Dọn dẹp và giới hạn

Project thử đã dừng, dọn 9 container, 3 network, 3 volume và 3 tag image tự build. Proxy PostgreSQL thử đã dừng. Tệp môi trường chứa khóa thử và junction tới dependency chung đã được gỡ. Đối chiếu trước/sau cho 219 container, 104 image, 56 network, 217 volume và 6 listener được theo dõi không có mục thêm hoặc mất. Không còn listener của project thử.

Bằng chứng đã khử dữ liệu nhạy cảm được lưu ngoài Git trong bộ f08-final-47a69e9-20261217-01, gồm kết quả phiên, bundle, PostgreSQL, các lượt resize, F/E và kiểm kê trước/sau. Chưa kiểm OAuth thật, TLS website hoặc CI trên SHA này. Kết luận kỹ thuật dựa trên các phép kiểm đã ghi. Quyết định nghiệm thu thuộc Chủ dự án.

### Kết quả từng ca F08 và đặt lại mật khẩu

Các ca dưới đây đã chạy trong lượt kiểm độc lập trên SHA 47a69e96801eb2e832223fd876ff4171928a3b33.

| Playwright F08 | Kết quả |
| --- | --- |
| Phản hồi A đến muộn 200 | Đạt |
| Phản hồi A đến muộn 401 | Đạt |
| Phản hồi A đến muộn 500 | Đạt |
| Phiên A đầu tiên đến sau A → B → A | Đạt |
| Ranh giới độ cũ quote 20 giây | Đạt |
| Phản hồi A đến muộn khi B thao tác giao dịch | Đạt |

| PostgreSQL pytest | Kết quả |
| --- | --- |
| test_two_accounts_keep_distinct_ledgers_and_reject_cross_writes | Đạt |
| test_request_returns_generic_message_for_existing_unknown_and_google_only_accounts | Đạt |
| test_request_rate_limit_stops_sending_without_exposing_account | Đạt |
| test_confirm_updates_password_revokes_all_sessions_and_allows_new_login | Đạt |
| test_confirm_rejects_expired_and_reused_token | Đạt |
| test_confirm_weak_password_does_not_consume_token | Đạt |
| test_concurrent_confirm_same_token_allows_only_one | Đạt |
| test_password_reset_never_logs_raw_token | Đạt |
