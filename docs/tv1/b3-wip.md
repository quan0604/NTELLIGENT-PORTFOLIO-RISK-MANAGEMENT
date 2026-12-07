# TV1-B3 · WIP — chưa sẵn sàng QA

- Nền `origin/main`: `f0fc70e9972fc8955db34ed23c06124f2649a79d`; head xem bằng `git rev-parse HEAD` và trên PR #84. Thay đổi vẫn là WIP.
- Đã bổ sung các tuyến nhóm, lệnh giấy, cảnh báo và chuông. Chưa kết luận FX-6/FX-7 hay cho phép merge.
- Stack riêng `iprm-tv1-b3`: HTTPS 29443, `VITE_UI_V2=true`, seed bằng `deploy/demo-seed.ps1`. Stack riêng `iprm-tv1-b3-v1`: HTTPS 29543, v2 tắt. Không lưu mật khẩu, cookie hay CSRF trong hồ sơ.

## Bằng chứng đã có

`frontend/e2e/v2-b3-paper.e2e.ts` chạy API thật: **1 PASS / 0 FAIL / 0 SKIP**, hai tài khoản. Đây chưa phải toàn bộ FX-6.

| Kỳ vọng | API thực tế | UI thực tế |
|---|---|---|
| Chủ tạo nhóm và nhận mã | 201, có `id`, `portfolio_id`, `join_code` | Tạo nhóm và hiện mã |
| Người ngoài không xem bảng | GET leaderboard 404 trước khi tham gia | Chưa kiểm trực tiếp màn 404 |
| Tham gia, lặp lại cùng nhóm | 200, cùng `id` nhóm và `portfolio_id` của thành viên, khác của chủ; join lại trả cùng portfolio | Form tham gia và mở lệnh giấy |
| Lệnh sai lô 150 không tạo giao dịch | POST 201, `rejected`, `invalid_lot_size`, số lượng 150, `transaction_id=null` | Hiện bị từ chối và mã lý do |

Chưa đối chiếu độc lập bảng giao dịch ghi sổ, trường hợp nhiều danh mục, khớp lệnh, ngày/giá, TWR và thứ hạng. Chưa có dữ liệu ba tài khoản FX-6.

| FX-7 kỳ vọng | API | UI |
|---|---|---|
| Ngưỡng bằng/dưới/trên, lịch sử, chống trùng, thông báo và đánh dấu đã đọc | Chưa chạy | Chưa kiểm |

FX-6 theo hồ sơ T39 cần giá tham chiếu ABC/XSTC 10.000 cho phiên trước 02/11/2026 (bộ đo dùng các ngày 20/10–01/11). Chưa nạp vào stack B3, chưa chọn ngày chốt FX-6 để đối chiếu.

## Kiểm tra đã chạy

- `npm ci`, `npm test`: 315/315 test hiện có; build v1, build v2, `check:offline`, `test:e2e:typecheck` đạt. Không có test thành phần chuyên biệt cho các trang B3.
- `playwright test --list`: trước khi thêm ca B3 là 14 v1, 32 v2. Sau đó thêm một ca B3.
- Hồi quy v2 thực tế: **31 PASS / 1 FAIL / 0 SKIP**. Theo spec: B1 FX 4/4, B1 đa tiền 3/3, giữ lựa chọn 5/5, giao dịch L4 4/4, rủi ro L5 8/8, sao kê B2 5/5, truy cập L6 2/3. Ca F4 thất bại ở đăng nhập B sau timeout; một ca B3 khác chạy đồng thời bị HTTP 429, chưa xác định chắc nguyên nhân ca F4. Cần chạy lại tuần tự.
- Hồi quy v1 trên database riêng: **13 PASS / 1 FAIL / 0 SKIP**. `access` 2/2, `portfolio` 3/4, `risk` 8/8. Ca T17 dashboard kỳ vọng NAV `1018.00` ngày `2026-10-23`, API trả `null`; seed đã chạy cả dữ liệu v2, cần dựng lại database v1 chỉ seed phù hợp và điều tra.
- Lượt v2 đầu cấu hình sai `IPRM_E2E_PROVISION_VIA` và email test không hợp lệ: 7 PASS / 9 FAIL / 16 không chạy. Lượt sau dùng `host` và email hợp lệ như kết quả 31/32 ở trên. Hai stack có database riêng nhưng seed v1 vẫn nạp bộ v2, nên chưa đáp ứng hoàn toàn yêu cầu tách fixture.

## Việc còn lại

- Hoàn thiện ước tính phí/thuế và phiên dự kiến dựa trên dữ liệu hợp lệ; kiểm lỗi theo trường và trạng thái pending → filled/rejected. Các trang chưa được QA về giao diện hay khả năng truy cập.
- Bổ sung test chuông tải/rỗng/lỗi, bàn phím, đánh dấu đã đọc, phản hồi trễ và đổi tài khoản; chạy FX-7 thật bằng admin.
- Chạy FX-6 đầy đủ với ba tài khoản, giá tham chiếu T39, so sánh fixture, xác nhận không sinh giao dịch, ngoài nhóm 404 và join lặp khi có nhiều danh mục.
- `GET /api/v1/paper-groups` chưa có trong OpenAPI tại nền trên. Tái hiện: tạo/tham gia nhóm, tải lại trang: mất cặp nhóm–danh mục trong bộ nhớ UI; tham gia lại bằng mã để phục hồi. Cần API liệt kê nhóm với ít nhất `id`, `name`, `portfolio_id` của người gọi và khả năng truy cập/mã mời phù hợp. Chưa có response thực tế của endpoint này.
- Chạy lại toàn bộ 14 v1 và 32 v2 tuần tự với dữ liệu tách biệt, cùng các ca B3; chốt CI trên head cuối. Không chuyển QA cho tới khi hoàn tất.

## Điều tra bổ sung

- Run CI `47841985657`, job Demo v2, bước vòng 1 `demo-flow v2, FailOnPurpose, security-v2`: `security-v2.py` dòng 401 gọi `new_user`; request đăng ký nhận HTTP 502, assertion tại dòng 179 yêu cầu 201 hoặc 409 và dừng job. Dòng FAIL E1 trước đó thuộc `FailOnPurpose` được workflow chủ ý chạy; chưa kết luận đó là nguyên nhân lỗi job. Link: https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47841985657/job/146707959259. Bằng chứng không quy nguồn 502 cho frontend; cần Leader/DO TV2 điều tra backend/edge sau khi tái hiện.
- F4 chạy riêng trên stack mới `iprm-tv1-b3-f4`, database mới, không chạy ca đăng nhập khác đồng thời: PASS 1/1; đăng nhập API B HTTP 200, đăng nhập UI A và B đều HTTP 200. Không có bằng chứng 429 của lượt F4 cũ; chưa thể kết luận nguyên nhân lượt cũ.
- Đề xuất hợp đồng khôi phục nhóm: xem `docs/tv1/b3-yeu-cau-hop-dong-nhom-giay.md`.
- T17 trên database v1 mới: chỉ chạy `seed-assets` và `import-prices` từ `price_history_demo.csv`. SQL `max(session_date)` trả `2026-10-19`; test gốc FAIL vì đòi `2026-10-23`, nhưng response đối chiếu có cash `498.00`, NAV `1018.00`. Không thể dùng lượt này để khẳng định kết quả ngày 23/10. `git diff` từ nền tới head không thay đổi backend, deploy, v1 `App.tsx` hay `frontend/src/features`; chưa chạy thực tế cùng fixture trên nền. Cần một fixture v1 độc lập có phiên 23/10 và đối chiếu response hai head, giữ kỳ vọng test.
- Giao diện đã thêm ước tính phí/thuế từ biểu phí hiệu lực và giá giả định nhập tay; giá giả định không được gửi trong lệnh. Phiên dự kiến vẫn chưa xác định vì chưa nối phép tính theo lịch và cutoff.
- Tái hiện trên stack HTTPS riêng chạy image của head `d9e2c4d2c27d549c84d6bf53c4197a0cabcdf853`: `python qa/security-v2.py --base-url https://localhost:29643 --project iprm-tv1-b3-f4 --compose-file compose.yaml --compose-file <override riêng>` đạt 20/20; S12 trả 503 `ai_unavailable`, khôi phục trả 200. Không tái hiện 502 trong lượt này. Lượt này không chạy `compose.mail.yaml` hay toàn bộ demo-flow của CI, không chứng minh lỗi CI đã hết. Cần Leader/DO TV2 tiếp tục đối chiếu môi trường CI/edge.

## Fixture T17 theo chỉ dẫn tiếp quản

Trên stack v1 `iprm-tv1-b3-v1clean`, sau seed tài sản/giá/lịch demo đã chạy `frontend/e2e/provision-portfolio.py` bên trong backend: 4 giá mô phỏng AAPL 104.00 cho 20–23/10/2026. Chạy thêm `provision-risk.py` (21 mã và 29 phiên lịch sử). SQL `max(session_date)` là `2026-10-23`; không nạp fixture B3 vào database này.

T17 trên frontend head kế thừa `42bae5a8a9e68ba2ef1c1e713921916838efec0f`: PASS 1/1 với assertion gốc `as_of=2026-10-23`, `cash=498.00`, `nav=1018.00`. Đổi riêng image frontend sang bản build từ nền `f0fc70e9972fc8955db34ed23c06124f2649a79d`, giữ database: lượt đầu vượt assertion valuation nhưng FAIL sau đó do Playwright không đọc được response sau điều hướng; lượt chạy lại PASS 1/1. Không thay kỳ vọng.

Quyết định Leader: chấp nhận hướng dẫn tham gia lại bằng mã sau reload trong phạm vi B3; yêu cầu liệt kê nhóm vẫn theo dõi riêng cho DO TV2.

Phiên dự kiến XSTC: lấy danh sách từ `GET /api/v1/exchanges/XSTC/sessions`, cutoff 14:45 theo hợp đồng; dùng đồng hồ thiết bị và đánh dấu là dự kiến, trả chưa xác định nếu không có phiên phù hợp hoặc sàn không được hỗ trợ. Giá và phiên thực tế vẫn lấy từ phản hồi lệnh. Test đơn vị bao phủ trước/đúng cutoff và thiếu lịch.

## Kết quả bổ sung trên lượt tiếp quản

- Sau khi nạp thêm seed demo có tỷ giá, lượt v1 đầy đủ: **12 PASS / 2 FAIL / 0 SKIP** (`access` 2/2; `portfolio` 2/4; `risk` 8/8). Hai ca T07 mất phản hồi và T10 đều timeout ở bước đăng nhập; chưa ghi HTTP status nên không kết luận 429. Chạy riêng tuần tự hai ca này: mỗi ca **1 PASS**. Các lượt này không phải một lượt 14/14 xanh trên head cuối.
- Chuông: test Playwright `v2-b3-bell-mock.e2e.ts` dùng HTTP giả lập **1 PASS** cho tải/rỗng/lỗi, mở bằng bàn phím, đánh dấu đọc, bộ đếm và Escape. Phát hiện và sửa focus trở về chuông sau khi nút đánh dấu đọc biến mất. Đây không phải bằng chứng API thật FX-7; phản hồi đến muộn và đổi tài khoản A/B chưa được test.
- `v2-b3-paper.e2e.ts` chạy lại trên build v2 mới: **1 PASS**. Giới hạn bằng chứng hai tài khoản và không có đối chiếu sổ giữ nguyên như bảng trên.
- Unit 317/317, build v1/v2, offline, typecheck E2E đạt; `--list` thu thập 34 ca v2 (32 cũ và 2 B3). Chưa chạy 32 ca v2 trên head cuối. Workflow đầy đủ của head trước `42bae5a8a9e68ba2ef1c1e713921916838efec0f`: Demo v2 PASS tại https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47845875612 ; backend còn chạy tại lần kiểm tra. Không suy ra trạng thái CI của head mới.
- FX-6 ba tài khoản, sổ trước/sau, TWR/xếp hạng và FX-7 thực chưa chạy; giữ PR WIP và chưa bàn giao QA.
