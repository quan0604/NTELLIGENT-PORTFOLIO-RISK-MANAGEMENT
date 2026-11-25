# 43 · DO TV2 · Nhận lệnh chặng backend v2

**Ngày 25/11/2026 · UTC+07.** TV2 hoàn thành backend E1–E9 trên main trước khi chuyển chặng cho TV3 rồi TV1. Áp dụng lệnh tuần tự ngày 25/11 cho lịch triển khai và thứ tự merge. Dùng hồ sơ Leader 29 mục 2 làm căn cứ cho nội dung LĐ-V2-01…04.

## Mốc đã kiểm

| Mục | SHA commit | SHA tree | Căn cứ |
| --- | --- | --- | --- |
| main | f72e384741c9ee42bb153a47376990457fc70141 | 3a4be75118607b9d91e1c5dc1ad7fb989f440fc8 | GitHub xác nhận ref trùng SHA. PR #37 là nền kế hoạch v2. |
| v1.0 (commit của tag) | 5320257ffcadb5c5d1d1511de2316f3ba500fd96 | ebe5664052c604dd1a41a99fc570a10bd6bb93bb | GitHub xác nhận tag trùng commit. |
| T23 · PR #38 | c0cb28b327fda6132acfd9b21604e29be28753ee | 0c828f69eabc721f451eca674658c312d7c52d54 | GitHub xác nhận PR đang mở vào main, CI run 45411107444 đạt 3/3 job. |
| T24 · tv3/t24-imp5-fx6-cutoff | 86d91ded1c52284bed045ec0f67e831124d7627a | 04d9a4948f7673713cb72555c98cb54dfc01ad2f | GitHub xác nhận ref trùng SHA. DO TV2 chọn làm mốc đối chiếu T24 từ lượt này. |

SHA tree lấy từ Git local. GitHub dùng để kiểm remote khi Git/gh trên máy lỗi kết nối. Kết quả QA dưới đây đến từ biên bản đã đọc, phép đo giữ theo SHA của biên bản.

- **T23-QAC-6, TV1:** PASS phạm vi TLS/F-02/CI trên c0cb28b. F-02 đạt 10/10 ở mức hợp đồng planned, FX-0 demo-flow 67/67. Mốc T22 dùng trong biên bản là 37e3146dff264d8e3568642f4fba766e008979a9. Hồ sơ Leader 29 đã chốt nội dung bốn dòng còn mở. T23-IMP-9 sẽ cập nhật chúng vào hợp đồng.
- **T24-QAC-3, TV2:** PASS trên cặp T24 1117aa60f74bda3733d65076c94ecb87a343a25d và T23 8c265e39303672bf3914a25c0daa829ae0053fe8. F5-05 PASS kỹ thuật trên 86d91de. DO TV2 xác nhận nâng mốc T24 lên 86d91de, chờ mốc hợp đồng từ IMP-9 để ban hành verdict tích hợp trên đúng cặp. Nếu hợp đồng mới ảnh hưởng đến fixture, chuyển Leader để DO TV3 xử lý.
- **T22:** chuyển phần việc và verdict của T22 về chặng TV1. SHA T22 trong QAC-6 được giữ theo lịch sử phép đo. Trạng thái QA của ứng viên T22 mới nằm ngoài phạm vi đối chiếu của B0 backend.

## Kế hoạch B0–B5

| Lượt | IMPLEMENT · TV2 | QA_TESTER · Kiểm chéo TV1 |
| --- | --- | --- |
| B0 | T23-IMP-9 chốt hợp đồng. Tích hợp T24 và chuẩn bị PR chốt tracker backend. | T23-QAC-7 kiểm delta LĐ-V2-01…04 và CI trên ứng viên mới. QA tích hợp T24 do TV2 kiểm theo đúng mốc. |
| B1 | E1–E2. Engine thị trường VN, đa tiền tệ, migration 0006, adapter, API. | FX-0…3, nâng cấp dữ liệu v1 và ca biên tiền tệ. |
| B2 | E3/E4/E7. Nhập sao kê, benchmark, watchlist/screener, migration 0007. | FX-0, FX-4/5, hồi quy các phần liên quan và kiểm quyền nhập. |
| B3 | E5/E8. Cảnh báo, giao dịch giấy, lịch nền, migration 0008. | FX-0, FX-6/7, cutoff, chống gửi lặp và quyền xem nhóm. |
| B4 | E6/E9. Báo cáo PDF/XLSX, trợ lý AI, migration 0009. | Đối chiếu báo cáo với API, FX-8 stub, quota và lỗi dịch vụ. |
| B5 | Hoàn thiện demo API, kiểm bảo mật, CI, tài liệu backend và đo QĐ-9. | Stack sạch, FX-0…7, FX-8 stub, demo-flow v2 API và đo QĐ-9. |

Mỗi lượt ghim SHA full, nền main và phạm vi trước khi giao. IMPLEMENT tự kiểm, QA_TESTER TV1 chạy kiểm chéo độc lập trên SHA đã có ở remote. DO TV2 đối chiếu bằng chứng trước khi trình Leader. Chủ dự án quyết định merge sau QA PASS. Lượt sau lấy nền main mới. B0 theo thứ tự PR T24 → PR #38 → PR chốt tracker backend. T22 giữ trạng thái theo chặng TV1. LĐ-V2-05 giao TV2 triển khai engine theo đặc tả và fixture TV3. Khi cần chốt công thức, DO TV2 chuyển câu hỏi qua Leader cho DO TV3.

## Phiếu phát B0 · IMPLEMENT · T23-IMP-9

**Agent:** IMPLEMENT TV2. **DO:** TV2. **QA chéo:** TV1. Trả lời bằng tiếng Việt.

**Repo:** quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT. **Nhánh đích:** tv2/t23-kien-truc-api-ci-v2, [PR #38](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/38). **Nền:** c0cb28b327fda6132acfd9b21604e29be28753ee · tree 0c828f69eabc721f451eca674658c312d7c52d54. Kiểm remote, base PR và worktree trước khi bắt đầu. Dùng checkout sạch mới dưới C:/workspace, ví dụ C:/workspace/iprm-t23-imp9-c0cb28b. Nếu nền thay đổi, báo DO và ghi chênh lệch trước khi bắt đầu sửa.

**Mục tiêu:** đưa bốn quyết định của Leader vào docs/hop-dong/openapi.yaml, docs/hop-dong/mau/v2.json và docs/hop-dong/kiem_tra_mau.py. Đồng bộ ví dụ và đường dẫn JSON của các thao tác liên quan. Bảo toàn hợp đồng đang phục vụ client USD v1 và phản hồi FX-0. Các phần v2 chưa có runtime vẫn ở mức planned. Dùng schema/ví dụ planned riêng ở nơi quy tắc v2 ảnh hưởng hợp đồng runtime v1. Checker phải kiểm được cả hai mức. Nếu cần chạm file ngoài ba file trên để giữ cách kiểm hiện hành, trình DO phạm vi chính xác kèm căn cứ trước khi mở rộng. Runtime, migration, frontend, fixture T24 và tracker thuộc các lượt sau.

| Quyết định | Triển khai và ca kiểm bắt buộc |
| --- | --- |
| **LĐ-V2-01 · MT-06-04** | Hợp đồng v2 của buy/sell/stock_dividend yêu cầu asset_id. Đường tương thích của client v1 chấp nhận symbol khi đúng một tài sản đang hoạt động có mã đó. Symbol trùng nhiều sàn trả 422 ambiguous_symbol theo hợp đồng v2. Response giao dịch tài sản kèm symbol và exchange_mic. Bàn giao ví dụ theo asset_id, symbol duy nhất và symbol trùng sàn. |
| **LĐ-V2-02 · MT-06-09** | fx_exchange có fx_from, fx_to, amount, fx_rate, fee. Hai đồng tiền USD/VND phải khác nhau. amount là tiền nguồn dương, tỷ giá dương luôn là VND cho 1 USD, phí tính theo tiền nguồn và ghi nợ nguồn amount + fee. Dùng Decimal, VND→USD chia, USD→VND nhân. ROUND_HALF_UP một lần ở kết quả tiền đích, USD 2 lẻ và VND 0 lẻ. Kiểm 254000000 / 25400 = 10000.00 USD và một ca chiều ngược có phí và điểm giữa làm tròn, ví dụ 0.01 USD × 25450 = 254.50 VND → 255 VND, phí 0.01 USD thì tổng ghi nợ 0.02 USD. Kiểm ca cùng đồng tiền và amount/rate không dương. |
| **LĐ-V2-03 · MT-06-10** | Ví dụ insufficient_cash v2 có details[0].currency và shortfall theo đúng đồng tiền âm. Kiểm USD 2 lẻ, VND 0 lẻ. insufficient_quantity giữ đơn vị cổ phần và currency null theo hợp đồng v2. Giữ shape lỗi v1 theo regression hiện có. |
| **LĐ-V2-04 · MT-09-01** | ImportBatch có file_name, template_code, created_at, committed_at nullable và created_by_display. file_name là tên tệp, bỏ đường dẫn và ký tự điều khiển, tối đa 120 ký tự. created_at bắt buộc. Kiểm preview với committed_at null và lô đã commit với timestamp. Giữ liên kết id của upload/list với batch_id khi commit. Hợp đồng giữ quy tắc không lưu nội dung tệp gốc. |

**Kiểm và bàn giao**

1. Chạy từ backend: uv sync --locked --group dev, uv run --locked python ../docs/hop-dong/kiem_tra_mau.py, rồi chạy kiểm F-02 bằng uv run --locked python ../docs/hop-dong/kiem_tra_f02_mt1604.py. Ghi exit code, số thao tác, ví dụ và mẫu so với mốc 65/161/200/24. Mỗi quyết định có ví dụ hợp lệ và ca âm phù hợp để chứng minh checker bắt sai. Kiểm tài liệu và fixture T24 từ đúng SHA, không lấy fixture từ head trôi.
2. Tái kiểm runtime v1, gồm các bài kiểm OpenAPI T08/T11 và FX-0, dùng DB thử nghiệm riêng nếu cần. Khi chạy stack, dùng project, volume và cổng riêng, tránh tj_postgres:5432. QA chỉ dùng dữ liệu mô phỏng. Log bàn giao phải che cookie, CSRF, mật khẩu, khóa API và thông tin SMTP.
3. Trả SHA/tree, parent, git diff --check, git diff --stat c0cb28b327fda6132acfd9b21604e29be28753ee..<SHA>, bảng bốn quyết định → operation/schema/JSON path → expected/actual → verdict, manifest SHA-256 của diff và bằng chứng. Ghi riêng tác động lên FX-1…7 hoặc fixture cần chuyển TV3.
4. Khi có ủy quyền đúng phạm vi để sửa mã, agent thực hiện trên checkout riêng. Khi có ủy quyền push, cập nhật đúng nhánh PR #38 bằng fast-forward và lấy CI 3/3 trên đúng SHA, gồm FX-0 67/67. Nếu CI dùng merge ref, trả head và base tương ứng. Không force-push, merge hoặc đổi tracker trong lượt này. Nếu còn thiếu ủy quyền, báo trạng thái cụ thể và bằng chứng đã có. DO TV2 đóng băng head trên remote để giao QAC-7.

## Phiếu chờ ứng viên · QA_TESTER · T23-QAC-7

**Agent:** QA_TESTER TV1 độc lập. **Mở kiểm** khi DO TV2 bổ sung SHA đầy đủ và tree của T23-IMP-9 trên GitHub. Nền kiểm delta c0cb28b327fda6132acfd9b21604e29be28753ee, biên bản QAC-6 và bảng expected của T23-IMP-9. Dùng checkout sạch riêng và dữ liệu mô phỏng.

1. Xác nhận SHA/tree, base PR #38, manifest và CI đúng ứng viên. Ghi lệnh git diff --name-status c0cb28b..<SHA> và diff theo tệp bị chạm để giải thích phần bằng chứng QAC-6 được dùng lại.
2. Tự kiểm từng quy tắc LĐ-V2-01…04, đối chiếu OpenAPI/examples/checker và các ca âm. Chú ý giữ đường symbol cũ cho client v1, hai chiều tỷ giá cùng đơn vị, phí ghi nợ riêng bằng tiền nguồn, shortfall đúng tiền bị âm và nullable của committed_at. Giữ kiểm upload dùng đúng ID cho commit. Phân biệt kết quả hợp đồng planned với kết quả runtime v1.
3. Ghi rõ ba job CI và demo-flow 67/67. Trả lệnh, expected/actual, verdict PASS/FAIL/BLOCKED từng dòng và tổng thể, phát hiện kèm bằng chứng SHA-256 đã che bí mật. Mọi sửa lỗi đi qua phiếu IMPLEMENT mới trên ứng viên mới.

## Nháp báo Leader · 25/11/2026 UTC+07

Main f72e384741c9ee42bb153a47376990457fc70141 đã xác minh trên GitHub. PR #38 mở tại c0cb28b327fda6132acfd9b21604e29be28753ee, CI run 45411107444 đạt 3/3. QAC-6 của TV1 PASS phạm vi TLS/F-02/CI theo biên bản.

| Lượt | Vai trò | Quyết định DO | Bước tiếp |
| --- | --- | --- | --- |
| B0 · T23-IMP-9 | IMPLEMENT TV2 | Chốt phạm vi bốn LĐ-V2-01…04, phiếu đã sẵn sàng giao kèm mốc PR #38. | Nhận bàn giao SHA, chốt quyền push theo Chủ dự án và lấy CI ứng viên mới. |
| B0 · T23-QAC-7 | QA_TESTER TV1 | Dùng lại QAC-6 theo diff, kiểm độc lập bốn dòng và CI. | Giao sau khi đóng băng SHA mới trên remote. |
| B0 · T24 | QA_TESTER TV2 / DO TV2 | Nâng mốc T24 lên 86d91ded1c52284bed045ec0f67e831124d7627a; F5-05 đã PASS kỹ thuật theo QAC-3. | Đối chiếu với mốc hợp đồng mới, ban hành verdict tích hợp, rồi trình PR T24 trước #38. |

T22 xử lý ở chặng TV1 theo lệnh tuần tự ngày 25/11. B1 bắt đầu trên main sau B0. Hiện chờ bàn giao ứng viên T23-IMP-9 và ủy quyền sửa/push theo phạm vi Chủ dự án giao.

**Nguồn**

- [Lệnh điều phối DO TV2 ngày 25/11](https://chatgpt.com/library?file_id=libfile_9b69177c97148191a58653fff5b0424c&account_id=personal).
- Hồ sơ Leader 29, mục 2; hồ sơ DO TV2 30–42; T23-QAC-6 và T24-QAC-3 trên máy.
- [PR #38](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/38) · [Run 45411107444](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/45411107444).
