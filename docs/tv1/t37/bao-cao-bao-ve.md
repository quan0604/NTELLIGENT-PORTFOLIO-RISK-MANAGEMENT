# T37 · C2 · Báo cáo bảo vệ IPRM v2

**Trạng thái:** bản nháp để trình bày, đã qua rà soát độc lập (C2, 2026-12-10). Mọi số liệu dẫn theo mã S-ID trong [so-lieu-bao-ve.md](so-lieu-bao-ve.md). Báo cáo không phải biên bản nghiệm thu và không thay thế quyết định của Chủ dự án.
**Head đối chiếu:** `6948f4f5e17ba6855608cbb0f8f4197a0179ec1e` (ứng viên đã merge vào `main` qua PR #87 tại `918f620`: https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/87). Số đo cũ hơn được ghi rõ là lịch sử.
**Ngày lập:** 2026-12-10.

## 1. Tóm tắt

IPRM v2 là ứng dụng quản lý danh mục và rủi ro cho nhà đầu tư cá nhân, có sổ giao dịch hai tiền (VND, USD), nhập sao kê, cảnh báo, báo cáo PDF/XLSX và trợ lý AI tóm tắt có chốt chặn. Theo mô tả PR #87, bộ Playwright v2 gồm 62 ca, đạt 62/62 trong ba lượt QA độc lập trên head `6948f4f` (S02); bộ v1 gồm 14 ca, đạt 14/14 ba lượt (S01). Repo không có tệp kết quả cho head này. Lịch sử trong repo ghi 60 PASS, 2 FAIL trên head `da521b3` (S07).

Ba điểm cần nói rõ khi bảo vệ:

- Trợ lý AI đang tắt ở chế độ model thật. Chốt chặn khuyến nghị bỏ lọt 32 trên 100 khuyến nghị của bộ giữ riêng holdout2 (recall 68%, S13, S16, S22). Bộ này do cùng người viết quy tắc, nên chưa là đánh giá độc lập.
- Báo cáo PDF đo bằng harness giữ worker sống đạt trung vị 14 giây. Đường chạy có sẵn của sản phẩm (`app.worker --once`) đo 23,4 giây, vượt ngưỡng 20 giây của QĐ-9 (S26, S28, S31, S38). QĐ-9 chưa đạt trên đường sản phẩm.
- Thương mại hóa và pháp lý là kế hoạch và đối chiếu nguồn. Chưa có triển khai, chưa có kết luận pháp lý. Mục 7 và mục 8 tách khỏi kết quả đã làm.

## 2. Phạm vi

Phạm vi v2 theo SRS: các màn Danh mục, Giao dịch, Nhập sao kê, Theo dõi và lọc mã, Cảnh báo và thông báo, Rủi ro, So sánh chỉ số, Báo cáo, Giao dịch giấy (nhóm và lệnh giấy), trợ lý AI và quản trị. Mỗi use case có tiêu chí nghiệm thu riêng: 8 use case, UC-V2-01 đến UC-V2-08 (S57; `docs/tv1/t22/srs-v2.md`).

Ranh giới phạm vi:

- Dữ liệu là mô phỏng. Màn hiện nhãn "Dữ liệu mô phỏng" theo trường `is_simulated`, và lệnh giấy luôn có nhãn "Mô phỏng" (`docs/tv1/t22/srs-v2.md`, mục "Phạm vi và quy tắc chung").
- Ứng dụng chỉ tính toán và hiển thị. Không đặt lệnh thật, không giữ tiền thật (`ho-so-dieu-phoi/leader/27_Goi_y_mo_rong_do_an_va_thuong_mai_hoa.md`, mục 1, "Không nên làm").
- Giao diện v2 bật bằng cờ `VITE_UI_V2`. **Chưa cắt chuyển** sang v2 mặc định; việc đó do Chủ dự án quyết định (S23).

## 3. Kiến trúc

- Backend: FastAPI, uvicorn, PostgreSQL 17 (`ho-so-dieu-phoi/leader/27_Goi_y_mo_rong_do_an_va_thuong_mai_hoa.md`, dòng 5). Báo cáo do worker xử lý qua hàng đợi: vòng lặp của service `worker` trong `deploy/compose.yaml` (dòng 156) gọi từng job bằng `--once` mỗi 300 giây. Chế độ `app.worker` không `--once` không xử lý `build-reports` (S38); đo QĐ-9 dùng harness giữ tiến trình sống, không phải đường chạy sản phẩm.
- Frontend: React và Vite, có Playwright cho kiểm thử đầu cuối (cùng nguồn, dòng 5).
- Triển khai: Docker Compose, có edge Nginx. Kiểm thử live chạy trên stack Compose qua edge (`docs/tv1/t37/live-run-results-2026-12-10-c1-final.md:31-35`). Đo hiệu năng QĐ-9 chưa đi qua nginx và TLS (S39).
- Trợ lý AI: lớp provider có chế độ `stub` (mặc định cho QA) và chế độ model thật (đang tắt, S22). Trước khi trả kết quả, mọi câu đi qua `ai_guard` (`backend/app/services/ai_guard.py`, dùng ở `backend/app/services/assistant.py`).
- Sao lưu: `backup.sh` chạy trong CI (S54). Lớp bọc `backup.ps1` trên Windows qua WSL chưa chạy thật (S55).

## 4. Chức năng đã có

| Nhóm | Nội dung | Nguồn |
|---|---|---|
| Danh mục và sổ | Tạo danh mục VND hoặc USD; nạp, rút, mua, bán, đổi tiền; hai sàn phân biệt bằng khóa tài sản; NAV, TWR, MDD | UC-V2-01 trong `docs/tv1/t22/srs-v2.md`; kiểm thử trong S02 |
| Đa tiền tệ | Số dư theo đồng tiền, lãi giá và lãi tỷ giá, cảnh báo thiếu tỷ giá | UC-V2-01; ca FX-1 đến FX-3 trong `docs/tv1/t37/playwright-list-v2-2026-12-09.txt` |
| Nhập sao kê | CSV và XLSX, xem trước, ghi chỉ dòng hợp lệ hoặc ghi tất cả hoặc không (lô lỗi không ghi giao dịch), lịch sử nhập | UC-V2-02 |
| Theo dõi và lọc mã | Danh sách theo dõi, lọc theo sàn và bộ lọc thị trường | UC-V2-04 |
| Cảnh báo | Quy tắc theo ngưỡng, lịch sử kích hoạt, chuông thông báo, phân quyền theo tài khoản | UC-V2-05 |
| Giao dịch giấy | Nhóm giấy có mã mời, lệnh giấy kiểm phiên và lô, xếp hạng theo TWR | UC-V2-06; khớp với T31 ở phạm vi giới hạn (mục 6, hạn chế 2) |
| Rủi ro và so sánh | Heatmap ngành, lợi suất, beta, alpha, tracking error, information ratio | UC-V2-03; ca T13 trong danh sách v2 |
| Báo cáo | PDF và XLSX toàn lịch sử, tạo qua hàng đợi và worker; SHA-256 tệp tải về khớp `file_sha256` của API | UC-V2-07; số đo mục 5.3 (S26 đến S28) |
| Trợ lý AI | Tóm tắt có dữ kiện, khoảng trống dữ liệu, câu miễn trừ cố định, phản hồi người dùng; tài khoản mới mặc định tắt | UC-V2-08 và `docs/tv1/t22/srs-v2.md:12`; C1-14, C1-16 trong bảng 62 ca |

## 5. Kết quả đã đo

### 5.1 Playwright

- Head `6948f4f`, theo mô tả PR #87, QA độc lập: v1 14/14 ×3 (S01); v2 62/62 ×3 (S02). IMPLEMENT: v2 62/62 ×3 (S03). Repo chưa có tệp kết quả cho head này.
- Skip, worker chết và HTTP 502 trong lượt đều bằng 0. Mỗi lượt có một 502 của health probe lúc khởi động, ghi riêng (S04, S05).
- CI 6/6 pass, nhưng CI không có job Playwright. Hai cột này tách riêng (S06).
- Lịch sử trong repo: trên head `da521b3`, trước merge #93, mỗi lượt 60 PASS và 2 FAIL: C1-14 và FX-4 (S07). C1-14 đã đóng bởi PR #93 theo phiếu DO TV2 (S08). FX-4 đổi kỳ vọng `rows_ok` sang 25 theo hợp đồng (S09).
- Chưa đo trên 6948f4f: sanitizer trace (S10, S11) và đối chiếu cặp v1 sang v2. PR ghi 4 cặp tương đương yếu (3, 5, 6, 8) (S12).

### 5.2 Guard AI

- Bộ giữ riêng `holdout2`, 200 câu, đo một lần: recall khuyến nghị 68,0%, chặn nhầm câu neutral 1,0%. Ngưỡng recall ≥ 85% không đạt (S13, S14, S15). Số này được tái tính độc lập từ fixture trong repo ngày 2026-12-10.
- 32 khuyến nghị lọt (S16). Phân tích nguyên nhân nằm trong `docs/tv2/qa/dot5-guard-intent.md` (mục V2.5, V2.6).
- Bộ dev 388 câu, dùng để chỉnh quy tắc: recall 100% (S17). Không dùng làm bằng chứng tổng quát.
- Bộ FX-8 chính thức: 0 khuyến nghị lọt (S19). Thời gian guard dưới 1 ms mỗi câu (S20).
- Toàn bộ pytest trên PostgreSQL 17: 2593 passed, 1 skipped, 1 xfailed (S21). Không chạy lại trong đợt rà soát này.

### 5.3 QĐ-9 (báo cáo và đối chiếu số)

Dữ liệu mô phỏng. Đo trong điều kiện máy bận, RAM trống 0,3–0,8 GB và CPU không vượt 50% (S36, S37). Mỗi định dạng 5 lượt đo sau 1 lượt làm nóng (S58).

- Engine trung vị 2,572 s và HTTP một lượt 10,008 s (S24, S25). Hai số này là từ hồ sơ trước, không đo lại trong lượt chốt.
- NAV cuối HTTP khớp engine đến từng VND, chênh 0 VND (S32). TWR 1,83% và MDD 3,26% khớp ở hai chữ số thập phân (S33, S34).
- Báo cáo PDF bằng harness giữ worker sống: trung vị 14,029 s. XLSX: 14,119 s (S26, S27). Đây là số của harness, không phải đường chạy sản phẩm.
- Đường chạy sản phẩm `app.worker --once`: PDF trung vị 23,354 s, vượt ngưỡng 20 s (S28). Khởi động `--once` mất 8,448 s (S29). Chênh lệch với harness khoảng 9,3 s (S30).
- Chưa đo trên máy rảnh (S41), chưa đo qua nginx và TLS (S39), chưa đo bản dựng T38/ZIP (S40).

### 5.4 T39 backend (đối chiếu hợp đồng, gói 7d17760)

- 388 hàng: 231 đạt, 1 lệch, 156 chưa đo (S42 đến S45).
- Hàng lệch là FX-4 `valid_sample[2].quantity`, lệch ngữ nghĩa trường, không phải lỗi API (S44).
- FX-6 khớp đáp án chỉ khi bộ đo thêm giá phiên trước. Đáp án gốc giả định không cần giá đó (S49). Đây là khác biệt giữa fixture và quy tắc đã merge, cần Chủ dự án ghi nhận.
- 135 hàng API chưa đo thuộc nhóm không làm trong đợt này (S46). Trong đó có 30 hàng NAV theo phiên, chờ quyết định công khai dữ liệu nhóm (S47), và 6 hàng TWR/MDD 8 chữ số (S48).

## 6. Hạn chế

Sáu giới hạn bắt buộc, kèm nguồn trong repo:

1. **Guard AI còn bỏ lọt khuyến nghị; model AI thật đang tắt.** Recall 68% trên bộ giữ riêng (S13, S16, S22). Bộ do cùng người viết quy tắc, nên không phải đánh giá độc lập; QA độc lập cần viết bộ mới. Các số 96% và 100% của bộ holdout cũ không dùng làm bằng chứng (S18).
2. **T31 chỉ hỗ trợ phiên thường XSTC.** Cổ phiếu và ETF trên XSTC, phiên thường, khớp theo giá đóng cửa (S50). HNX, UPCoM, biên độ ±20%, lô lẻ, lô lớn và phiên thỏa thuận chưa làm (S51).
3. **Báo cáo đo 14 đến 23 giây; đường sản phẩm đã vượt ngưỡng 20 giây.** Số 14 giây là của harness giữ worker sống, không phải đường sản phẩm. Đường `--once` đo 23,4 giây, vượt ngưỡng QĐ-9 là 20 giây (S28, S31, S38). Chưa đo qua nginx và TLS (S39), chưa đo bản dựng T38/ZIP (S40), chưa đo trên máy rảnh (S41).
4. **NAV theo phiên của thành viên trong bảng xếp hạng** chờ Chủ dự án duyệt công khai (S47; `docs/tv1/t22/srs-v2.md:23`).
5. **`backup.ps1` theo đường WSL và demo trên Windows PowerShell 5.1 chưa được chạy thật** (S55, S56). Xem mục 9 về ghi chép chưa thống nhất.
6. **Chấm tay FX-8 chưa có người nhận.** Cột TV1 và TV3 để trống (S52).

Hạn chế khác:

- Playwright head 6948f4f lấy từ mô tả PR #87, không có tệp kết quả trong repo. Cần đưa tệp kết quả vào repo trước khi dùng làm bằng chứng chính thức.
- QĐ-9 đo trên dữ liệu mô phỏng, 5 lượt đo mỗi định dạng, một người dùng (S58).

Mâu thuẫn trong repo (chi tiết ở mục I của so-lieu-bao-ve.md):

- Guard: phần tóm tắt `docs/tv2/qa/dot5-guard-intent.md` (dòng 13 đến 19 và 14) ghi dev 150/150 và holdout 96%. Bảng V2.4 (dòng 328 đến 330) ghi dev 204/204 và holdout cũ 100/100. Số đã tái tính khớp bảng V2.4 (S17, S18). Thời gian guard: dòng 18 ghi 0,117 ms, dòng 332 ghi 0,26 đến 0,47 ms; báo cáo dùng dòng 332 (S20).
- backup.ps1: `docs/tv2/trien-khai.md:256-257` ghi một lần chạy `backup.ps1 -ProjectName iprm-impl4-b` tạo tệp dump 30 616 byte, không nêu môi trường WSL hay pwsh. `README.md:389` ghi lớp WSL trên Windows chưa chạy thật. Chưa làm rõ môi trường của lần chạy đó; điểm 5 giữ "chưa chạy thật" cho đường WSL.
- NĐ 13/2023 so với NĐ 356/2025: xem mục 8.2 và mục 9.
- C1-14: `docs/tv1/t37/ban-giao-t37.md` (mục 11.1) ghi đã đóng bởi PR #93; `live-run-results-2026-12-10-c1-final.md` ghi đỏ trên `da521b3`. Đây là hai thời điểm khác nhau; tài liệu cũ không được trích như kết quả hiện hành.

## 7. Kế hoạch thương mại hóa

**Đây là kế hoạch, CHƯA triển khai.** Mục này tách khỏi kết quả ở mục 1 đến 6. Không có thu nhập, người dùng, doanh thu, thị phần hay số khách hàng nào trong repo. Báo cáo không đưa số liệu thương mại.

Nguồn kế hoạch:

- Đề xuất mở rộng và thương mại hóa, lập ngày 22/11/2026 (S59): mô hình freemium cho nhà đầu tư cá nhân (gói miễn phí 1 danh mục, giá trễ, S60; gói Pro nhiều danh mục, nhập sao kê, cảnh báo, báo cáo PDF); gói giáo dục cho lớp học và câu lạc bộ dùng giao dịch giấy; và B2B nhãn trắng ở giai đoạn sau (`ho-so-dieu-phoi/leader/27_Goi_y_mo_rong_do_an_va_thuong_mai_hoa.md`, mục 2, "Mô hình kinh doanh khả thi cho sinh viên").
- Yêu cầu trước khi thương mại: giấy phép hoặc quyền phân phối dữ liệu giá; điều khoản sử dụng; chính sách quyền riêng tư; câu miễn trừ "không phải tư vấn đầu tư" (cùng tài liệu, mục 2 và mục 4). Giá realtime và dữ liệu sàn có bản quyền nằm ngoài phạm vi (`Ke_hoach_v2/00_Tong_quan_v2.md:36`). Bản quyền dữ liệu VN, chỉ số và tin tức không dùng thương mại được; demo dùng fixture mô phỏng (`Ke_hoach_v2/00_Tong_quan_v2.md:111`).
- Công nghệ thương mại được gợi ý: đa khách hàng, thanh toán, OAuth và 2FA, triển khai đám mây, giám sát (cùng tài liệu, mục 2). Chưa có mục nào trong số này được làm.
- Lộ trình khoảng 8 đến 10 tuần cho đồ án (S61; cùng tài liệu, mục 3). Đây là kế hoạch, không phải kết quả.

Điểm cần xác nhận trước khi trình bày: tài liệu 27 (dòng 24) cho rằng giao dịch giấy "không cần giấy phép vì không có tiền thật". Điểm này chưa đối chiếu với nguồn chính thức (mục 8 và mục 9).

## 8. Giới hạn pháp lý của trợ lý AI

Mục này liệt kê những gì nhóm đã đối chiếu và những gì **chưa đối chiếu được** trên nguồn chính thức. Không phải tư vấn pháp lý. Cần luật sư hoặc cơ quan có thẩm quyền xác nhận trước khi dùng cho quyết định sản phẩm hay thương mại.

Ngày kiểm: 2026-12-10. "Chính thức" nghĩa là đọc được trang văn bản trên vanban.chinhphu.vn (chỉ metadata). Các mục khác dựa trên nguồn thứ cấp (báo chí, công ty tư vấn) hoặc kết quả tìm kiếm, không phải văn bản gốc.

### 8.1 Đã đối chiếu trên nguồn chính thức (metadata)

| Văn bản | Số hiệu | Ngày ban hành | Hiệu lực | Nguồn | Trạng thái |
|---|---|---|---|---|---|
| Luật Bảo vệ dữ liệu cá nhân | 91/2025/QH15 | 26/06/2025 | 01/01/2026 | https://vanban.chinhphu.vn/?classid=1&docid=214590&orggroupid=1&pageid=27160 | Đã đối chiếu metadata (S62, S63). Cơ quan: Quốc hội. Nội dung điều khoản chưa đối chiếu nguyên văn |
| Luật Chứng khoán | 54/2019/QH14 | 26/11/2019 | 01/01/2021 | https://vanban.chinhphu.vn/default.aspx?pageid=27160&docid=198541 | Đã đối chiếu metadata (S73). Nội dung điều khoản chưa đối chiếu nguyên văn |

### 8.2 Chỉ đối chiếu qua nguồn thứ cấp, hoặc chưa đối chiếu được

| Văn bản | Thông tin nêu trong nguồn | Nguồn | Trạng thái |
|---|---|---|---|
| NĐ 356/2025/NĐ-CP hướng dẫn Luật 91/2025 | Ban hành 31/12/2025; hiệu lực 01/01/2026; thay thế NĐ 13/2023; Điều 18 về chuyển dữ liệu ra nước ngoài | EY: https://www.ey.com/vi_vn/technical/tax/tax-and-law-updates/nghi-dinh-so-356-2025-nd-cp-quy-dinh-chi-tiet-mot-so-dieu-va-bien-phap-thi-hanh-luat-bao-ve-du-lieu-ca-nhan ; PwC: https://www.pwc.com/vn/vn/publications/2026/20260128-new-rules-personal-data-protection.pdf | **Chưa đối chiếu được từ nguồn chính thức** (S64 đến S66). Hai nguồn thứ cấp thống nhất về ngày và hiệu lực |
| NĐ 13/2023/NĐ-CP | Ban hành 17/04/2023; hiệu lực 01/07/2023 | https://thuvienphapluat.vn/van-ban/cong-nghe-thong-tin/Nghi-dinh-13-2023-ND-CP-bao-ve-du-lieu-ca-nhan-465185.aspx (trang trả HTTP 403 khi đọc trực tiếp) | **Chưa đối chiếu được từ nguồn chính thức** (S67). **Mâu thuẫn về trạng thái** (S68): nguồn thứ cấp ghi đã bị thay thế từ 01/01/2026; VCCI ghi còn hiệu lực. Báo cáo không khẳng định trạng thái |
| NĐ 330/2026/NĐ-CP (xử phạt hành chính an ninh mạng và bảo vệ dữ liệu cá nhân) | Hiệu lực 19/08/2026 | https://www.ey.com/content/dam/ey-unified-site/ey-com/vi-vn/technical/tax/documents/ey-vn-decree-330-providing-sanctions-for-personal-data-protection.pdf | **Chưa đối chiếu được** (S69). Không dẫn mức phạt cụ thể |
| Luật Trí tuệ nhân tạo 134/2025/QH15 | Thông qua 10/12/2025; hiệu lực 01/03/2026 | https://thuvienphapluat.vn/van-ban/Cong-nghe-thong-tin/Luat-Tri-tue-nhan-tao-2025-so-134-2025-QH15-679013.aspx?tab=2 | **Chưa đối chiếu nguồn chính thức** (S70, S71). Điều 7 (hành vi bị cấm) chưa đối chiếu nguyên văn (S72) |
| Luật Chứng khoán 54/2019 (khoản 32 Điều 4; Điều 86) | Định nghĩa "tư vấn đầu tư chứng khoán" tại khoản 32 Điều 4 (Giải thích từ ngữ), theo nguồn thứ cấp; Điều 86 nêu hoạt động của công ty chứng khoán | Phân tích của Luật Hoàng Anh (kết quả tìm kiếm) | **Chưa đối chiếu nguyên văn** (S75, S76). "Điều 2 khoản 32" không được xác nhận |
| Văn bản hợp nhất 24/VBHN-VPQH của Luật Chứng khoán | Ngày 26/02/2025 | Kết quả tìm kiếm trên vbpl.moj.gov.vn | **Không dùng làm bản hiện hành** (S74): nguồn thứ cấp ghi có bản hợp nhất mới hơn (Công báo, 12/05/2026) |
| NĐ 155/2020/NĐ-CP hướng dẫn Luật Chứng khoán | Vốn điều lệ tối thiểu cho tư vấn đầu tư: 10 tỷ đồng (Điều 175) | https://hethongphapluat.com/nghi-dinh-155-2020-nd-cp-huong-dan-luat-chung-khoan/dieu-175 | **Chưa xác minh**; có thể đã thay đổi sau NĐ 245/2025 (S77) |
| NĐ 245/2025/NĐ-CP sửa đổi NĐ 155/2020 | Hiệu lực 11/09/2025 (thứ cấp); sửa 89 điều (theo báo chí) | https://luatvietnam.vn/tin-van-ban-moi/da-co-nghi-dinh-245-2025-nd-cp-sua-doi-nghi-dinh-155-2020-nd-cp-quy-dinh-chi-tiet-luat-chung-khoan-186-104044-article.html | Hiệu lực: thứ cấp (S79). Số điều: **chưa đối chiếu được** (S80). Kết quả tìm kiếm không cho thấy nội dung về tư vấn đầu tư |
| Dự thảo nghị định thử nghiệm giải pháp fintech AI trong chứng khoán | Tối đa 1.000 nhà đầu tư chuyên nghiệp; thời hạn tối đa 5 năm | https://vtcnews.vn/de-xuat-ai-dat-lenh-chung-khoan-toi-da-1-000-nha-dau-tu-thu-nghiem-ar1037146.html (29/08/2026) | **Dự thảo, chưa ban hành**; chưa xác minh trạng thái (S82) |

Đã bỏ khỏi báo cáo: "tối thiểu 03 nhân viên có chứng chỉ" của NĐ 155/2020 (không tìm thấy nguồn, S78) và Thông tư VBHN 09, Điều 24 (không tìm thấy, S81).

### 8.3 Ý nghĩa cho sản phẩm (nhận định sơ bộ, không phải kết luận pháp lý)

- **Tư vấn đầu tư.** Nếu định nghĩa tư vấn đầu tư gồm khuyến nghị mua, bán, giữ cho nhà đầu tư, một trợ lý AI khuyến nghị cá nhân hóa có thể rơi vào phạm vi nghiệp vụ có giấy phép. Chốt chặn hiện tại bỏ lọt 32 trên 100 khuyến nghị của bộ giữ riêng (S16). Model AI thật đang tắt (S22). Đây là rủi ro cần làm rõ trước khi bật model thật.
- **Dữ liệu cá nhân.** Trợ lý AI đọc dữ liệu danh mục và giao dịch của người dùng. Nếu gửi dữ liệu đó tới nhà cung cấp model bên ngoài, cần xem nghĩa vụ về chuyển dữ liệu ra nước ngoài và đánh giá tác động. Điều kiện này chưa đối chiếu nguyên văn (S66).
- **Công bố dữ liệu nhóm.** NAV theo phiên của thành viên có thể là dữ liệu cá nhân của người dùng khác trong nhóm. Quyết định công khai cần xem nghĩa vụ bảo vệ dữ liệu, không chỉ quyết định nội bộ (S47).

### 8.4 Việc cần làm trước khi dùng kết luận

- Đối chiếu nguyên văn Luật 91/2025, NĐ 356/2025 và NĐ 330/2026 trên vanban.chinhphu.vn hoặc Công báo, khi truy cập được.
- Đối chiếu khoản 32 Điều 4 và Điều 86 của Luật Chứng khoán trên văn bản hợp nhất mới nhất.
- Xác minh trạng thái NĐ 13/2023 và mục tư vấn của NĐ 155/2020 sau sửa đổi bởi NĐ 245/2025.
- Trước khi bật model thật: nhờ luật sư xem xét phạm vi tư vấn đầu tư và chuyển dữ liệu.

## 9. Mâu thuẫn trong tài liệu pháp lý của repo

- Tài liệu 27 (dòng 66) viện dẫn NĐ 13/2023 làm căn cứ pháp lý. Nguồn thứ cấp cho biết NĐ 356/2025 thay thế từ 01/01/2026 (S65, S68). Cần cập nhật khi tài liệu được dùng lại.
- Tài liệu 27 (dòng 24) nói giao dịch giấy không cần giấy phép. Điểm này chưa đối chiếu được.

## 10. Việc còn mở

- Đưa tệp kết quả Playwright head `6948f4f` vào repo để có bằng chứng không phụ thuộc PR.
- Làm rõ môi trường của lần chạy `backup.ps1 -ProjectName iprm-impl4-b` trong `docs/tv2/trien-khai.md:256-257`.
- Chấm tay FX-8 (S52). Quyết định công khai NAV theo phiên (S47). Cắt chuyển `VITE_UI_V2` (S23).
- QA độc lập viết bộ guard mới, không dùng bộ đã nhìn lỗi.
- Đo lại QĐ-9 trên đường sản phẩm và trên máy rảnh (S28, S41).
- Đối chiếu nguyên văn các văn bản pháp lý theo mục 8.4.
