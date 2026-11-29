# 01 · Bàn giao chặng giao diện mới IPRM v2

**Phiếu** `G-UI0-IMP-01` · **Vai trò** IMPLEMENT TV1 · **Ngày** 29/11/2026
**Kết quả** Đã tiếp nhận và khảo sát tĩnh frontend v1. Việc ghi hình giao diện đang chờ cài được phụ thuộc.

## Điểm xuất phát

- `main` `4f72a2c3ab6e715a4137b09df22adef56e1d12bb`, tree `dd229e3251c6caee4b77de5e2d00572bd6e0cae1`, sau PR #46. DO TV1 xác minh GitHub và [CI #46244572886](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/46244572886) đạt 3/3. Agent đối chiếu `git rev-parse origin/main origin/main^{tree}` từ các ref đã có ở máy.
- Nhánh T22 giữ làm đầu vào SRS và ma trận trường. Đầu nhánh `tv1/t22-luong-wireframe-v2` là `9103d738736e56b69bfae7b353697ea621553679`, `tv1/t22-imp17-f02` là `397523b58d78252956f95f3176995f7cb95ed102`, `tv1/t22-imp18-f02` là `494c5774270ab42631187c7819d87c5f7f9a35fa`. Giá trị khớp ref cục bộ và thông tin DO đã kiểm từ GitHub.
- QAC-3 và QAC-4 của T22 giữ kết luận **FAIL** ở đúng các ứng viên cũ. IMP-18 là đầu vào để rà lại, chưa phải xác nhận QA cho thiết kế mới.
- Khảo sát thực hiện trên bản xuất sạch từ `git archive` ở `C:\workspace\iprm-tv1-gui0-imp01`. Git clone cục bộ không đọc được kho qua tiến trình con. Bản xuất có frontend, tài liệu kế hoạch, hợp đồng và hồ sơ điều phối. Không dùng checkout chính đang ở commit cũ.

## Quyết định tiếp nhận từ Leader

| Mã | Yêu cầu đã chốt |
| --- | --- |
| LĐ-UI-01 | Làm lại giao diện theo bản sắc IPRM với chủ đề tối và sáng. Tiếp tục duy trì giao diện v1 đến khi giao diện mới đạt tương đương các luồng hiện có. |
| LĐ-UI-02 | Trình Chủ dự án duyệt hình ảnh và nguyên mẫu G-UI0 qua Leader trước khi dựng toàn bộ giao diện. |
| LĐ-UI-03 | Dựng song song trên nhánh tính năng. Sau khi Playwright chứng minh tương đương v1, dùng một PR cắt chuyển riêng và QA chéo TV3. |
| LĐ-UI-04 | Dùng quy ước trình bày dữ liệu của nền tảng chứng khoán hiện đại, phát triển hệ thống thị giác riêng của IPRM. |
| LĐ-UI-05 | Hiển thị nhãn mô phỏng theo `is_simulated` và cho giao dịch giấy. Nội dung trung tính, tránh khuyến nghị giao dịch. AI chỉ có tóm tắt theo mẫu và hiển thị nguyên văn câu miễn trừ backend ở mọi kết quả. |

## Khảo sát giao diện v1

| Hạng mục | Kết quả xác minh trên mã nguồn |
| --- | --- |
| Nền tảng | React 19, Vite 8, TypeScript 5.9, Tailwind 4. `App.tsx` điều hướng qua History API, chưa có thư viện router, biểu đồ, bảng dữ liệu hoặc cache dữ liệu máy chủ. |
| Luồng hiện có | `AuthPage` và `AuthProvider` xử lý trang đăng nhập và phiên. `PortfoliosPage` quản lý danh sách danh mục. `DashboardPage` hiển thị nắm giữ, hiệu suất, phân bổ và gắn `PortfolioTransactions`. `RiskPage`, `RiskProfilePage`, `AdminPage` có nhánh riêng trong `App.tsx`. |
| Điều hướng | `/portfolios`, `/portfolios/:id`, `/portfolios/:id/dashboard`, `/portfolios/:id/risk`, `/profile/risk`, `/admin`. Khách đi vào màn hình đăng nhập. Route quản trị có nhánh chặn người dùng thường. |
| Hồi quy | `frontend/` có 15 tệp TSX (gồm tệp test), 10 tệp Vitest và 3 spec Playwright (`access`, `portfolio`, `risk`). Playwright dùng HTTPS loopback, một worker và cơ chế khử bí mật khỏi trace. |
| Phạm vi mới | Chưa tìm thấy màn hình độc lập triển khai E1–E9 trong các route frontend ở SHA nền. Hồ sơ v1 trong `docs/tv1/hinh-anh/` có ảnh tham chiếu lịch sử. |

**Kiểm tại máy.** Node `24.14.0`, npm `11.9.0` phù hợp `frontend/package.json`. `npm ci --no-audit --no-fund --fetch-retries=0 --fetch-timeout=6000` thoát 1 với `Exit handler never called!`. Lượt offline thoát 1 với `ENOTCACHED` ở gói `why-is-node-running@2.3.0` và cảnh báo `EPERM` trong lúc npm dọn thư mục cài dở của bản xuất. Build, Vitest và chụp ảnh hiện trạng chưa chạy. Khi có nguồn gói truy cập được, dùng `npm ci`, `npm run build`, `npm test` trong bản sạch. Nếu cần ghi hình luồng có đăng nhập, dùng fixture mô phỏng, stack riêng và cổng riêng.

## Đầu vào hợp đồng cho thiết kế

Đã đọc `Ke_hoach_v2/05_Task_TV1_Giao_dien_v2.md`, `Ke_hoach_v2/03_Hop_dong_API_v2.md`, các operation và schema liên quan trong `docs/hop-dong/openapi.yaml`, cùng `docs/hop-dong/mau/v2.json` ở SHA nền. Đối chiếu tĩnh được 65/65 operation có `x-status: implemented`. `v2.json` chứa 111 ví dụ trong tổng 221 ví dụ của tám tệp mẫu. Khung API trong kế hoạch có những chi tiết cũ, dùng OpenAPI và ví dụ trên `main` để chốt payload và tên trường. Lệnh `python docs/hop-dong/kiem_tra_mau.py` ở bản xuất giới hạn dừng vì thiếu `app`. Bản kiểm có runtime phải chạy bằng môi trường `backend/` theo hướng dẫn của checker. CI nền đã chạy bước kiểm hợp đồng và các ví dụ.

| Mã T22 | Việc cần thể hiện trong ma trận G-UI0 |
| --- | --- |
| MT-06-04 | Chọn sàn trước mã từ `listAssets`, gửi `asset_id` theo `createTransaction`. Đối chiếu ví dụ mã trùng sàn và `ambiguous_symbol`. |
| MT-06-09 | Mẫu `fx_exchange` dùng `fx_from`, `fx_to`, `fx_rate` và trường phí theo hợp đồng. Thể hiện rõ chiều tỷ giá và đọc kết quả từ API. |
| MT-06-10 | `ErrorDetailV2` có `shortfall` và `currency`. Gắn lỗi vào ô theo `details[].field`, trình bày đơn vị theo `currency`. |
| MT-09-01 | `ImportBatch.created_at` bắt buộc, `file_name` đã làm sạch và có thể vắng theo schema. Thiết kế cách hiển thị khi lịch sử thiếu tên tệp. |
| MT-05-07 | Xử lý FAIL cũ bằng `alpha` quy đổi tỷ lệ sang phần trăm đúng một lần, hiển thị hai chữ số thập phân. `0` hiển thị `0,00%`, `null` kèm trạng thái `alpha_status` theo ca hợp đồng. |
| MT-08-06 | Xử lý FAIL cũ bằng `ImportBatch.sample` là mảng bắt buộc, tối đa 20 dòng hiển thị. `[]` là trạng thái rỗng, thiếu trường hoặc `null` là lỗi hợp đồng. |

Đầu vào tái sử dụng là `docs/tv1/v2/srs-luong-nguoi-dung-v2.md` và `docs/tv1/v2/ma-tran-truong-ui-api.md` ở nhánh IMP-18. Dựng nguyên mẫu mới và ghim ma trận cập nhật vào hợp đồng hiện tại. Leader xác nhận bốn dòng đang giữ và QA chéo kiểm lại hai FAIL cũ. Các đề nghị về hợp đồng API hoặc số tài chính chuyển Leader điều phối TV2/TV3.

## Đề bài để DO giao Agent IMPLEMENT thiết kế

- **Nền và nhánh.** Ghim SHA nền 40 ký tự đã đối chiếu và ghi nhánh tính năng mới trong phiếu của DO. Sản phẩm của lượt là gói thiết kế G-UI0 và nguyên mẫu mô phỏng.
- **11 màn hình × 2 chủ đề × 2 cỡ màn.** Tổng quan, chi tiết danh mục, bảng giá và theo dõi, đặt giao dịch, nhập sao kê, so sánh chỉ số, cảnh báo, giao dịch giấy, báo cáo, trợ lý AI, đăng nhập. Bàn giao đầy đủ 44 tổ hợp desktop/mobile × tối/sáng có thể kiểm.
- **Thiết kế hệ thống.** Gồm bảng token hai chủ đề, mẫu nút/ô nhập/bảng/thẻ/tab/hộp thoại/thông báo/biểu đồ, tương phản WCAG AA, trạng thái focus bàn phím và màu thị trường có ký hiệu. Mỗi màn chỉ rõ trạng thái tải, rỗng, lỗi, thiếu dữ liệu, quyền và hạn mức khi áp dụng.
- **Nguồn số liệu.** Ma trận chỉ rõ operation, đường dẫn trường, đơn vị, `as_of`, trạng thái, mẫu JSON và cách hiển thị ở cả hai chủ đề. Tái đối chiếu sáu mã MT ở trên. Số tài chính lấy từ API. Dữ liệu mô phỏng và nội dung AI có nhãn theo quy định.
- **Chuyển tiếp.** Kèm kế hoạch dựng, hồi quy v1, phương án PR cắt chuyển và ảnh hoặc đường dẫn nguyên mẫu để Leader trình Chủ dự án. Chờ duyệt hình ảnh G-UI0 trước khi dựng G-UI1.
- **Bàn giao ứng viên.** Agent Implement ghi SHA, tree, PR Draft nếu được giao, lệnh kiểm, kết quả đo tương phản và danh mục ảnh/viewport. QA Tester TV3 nhận phiếu riêng khi ứng viên đã ở remote và CI xanh trên đúng SHA. Dùng checkout/DB thử nghiệm riêng và bàn giao PASS/FAIL kèm bằng chứng đã che bí mật.

**Giới hạn báo cáo.** Xác minh runtime UI, ảnh chụp mới và QA chéo còn chờ. Lượt này ghi hồ sơ và chuẩn bị đầu vào thiết kế, chưa có thay đổi mã ứng dụng hay PR.
