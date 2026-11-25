# Gợi ý mở rộng IPRM cho đồ án chuyên ngành, theo hướng web app thương mại được

Lập ngày 22/11/2026. Ước lượng dựa trên nhóm 3 sinh viên, quy trình hiện có (DO / IMPLEMENT / QA chéo) và nền v1.0.

**Nền v1.0:** FastAPI, PostgreSQL 17, React/Vite, Docker Compose, Nginx HTTPS, Playwright. Đã có sổ giao dịch, NAV/TWR, rủi ro cơ bản và trang quản trị.

**Thang đo:**
- **Độ khó:** ★ dễ · ★★ vừa · ★★★ khó · ★★★★ nghiên cứu.
- **Công sức:** số tuần làm việc của 1 người, chưa tính QA chéo. QA chéo cộng thêm khoảng 30%.

## 1. Bảng tổng hợp

### Nhóm A · Làm được chắc chắn trong đồ án, giá trị thương mại cao

| # | Mở rộng | Độ khó | Công sức | Áp dụng | Giá trị khi bán |
|---|---|---|---|---|---|
| A1 | **Thị trường Việt Nam:** HOSE/HNX/UPCoM, lịch nghỉ lễ VN, T+2, phí và thuế bán 0,1%, so với VN-Index | ★★ | 3–4 | Thêm bảng `exchange` theo MIC; lịch phiên từ cấu hình; engine tính phí/thuế; fixture tính tay | Rất cao: người dùng VN cần nhất |
| A2 | **Đa tiền tệ** (VND/USD…): bảng tỷ giá theo ngày, tiền cơ sở của danh mục, tách lãi do giá và do tỷ giá | ★★★ | 4–5 | Bảng `fx_rate`, quy đổi trong engine TWR/NAV, Decimal và ROUND_HALF_UP như hiện tại | Cao: điều kiện để có danh mục quốc tế |
| A3 | **Nhập sao kê CSV/XLSX** từ công ty chứng khoán và sàn crypto, có mẫu ánh xạ cột và xem trước trước khi ghi | ★★ | 2–3 | `pandas`/`openpyxl`; nhập lại idempotent theo `Idempotency-Key`; báo cáo dòng lỗi | Rất cao: giảm công nhập tay |
| A4 | **Chỉ số tham chiếu và chỉ số so sánh:** beta, alpha, tracking error, information ratio so với VN-Index hoặc S&P 500 | ★★ | 2 | Dùng engine rủi ro sẵn có; thêm chuỗi chỉ số; biểu đồ chồng | Cao |
| A5 | **Cảnh báo:** ngưỡng tỷ trọng, mức sụt giảm, biến động giá, đồng bộ lỗi; gửi email hoặc Telegram | ★★ | 2–3 | Bảng `alert_rule`; tác vụ định kỳ (APScheduler hoặc Celery/RQ + Redis); SMTP, Telegram Bot API | Cao: lý do người dùng quay lại app |
| A6 | **Báo cáo định kỳ PDF/XLSX** (tháng, quý, năm): hiệu suất, phân bổ, rủi ro, lãi/lỗ đã thực hiện | ★★ | 2 | WeasyPrint hoặc Playwright in PDF; `openpyxl`; cùng ngày chốt và công thức như API | Cao: tính năng trả phí phổ biến |
| A7 | **Danh sách theo dõi và bộ lọc mã** theo sàn, ngành, vốn hoá | ★ | 1–2 | API danh mục mã sẵn có; bảng có lọc và sắp xếp | Vừa |
| A8 | **Giao dịch giấy (paper trading):** tài khoản ảo có số dư khởi đầu, đặt lệnh giả theo giá đóng cửa, xếp hạng lớp học hoặc câu lạc bộ | ★★ | 3 | Dùng lại sổ giao dịch với cờ `simulated`; khớp lệnh theo giá phiên; bảng xếp hạng theo TWR | Rất cao cho thị trường giáo dục. **Không cần giấy phép** vì không có tiền thật |

### Nhóm B · Làm được nhưng nặng; chọn 1–2 mục để thể hiện chiều sâu

| # | Mở rộng | Độ khó | Công sức | Áp dụng | Ghi chú |
|---|---|---|---|---|---|
| B1 | **Đồng bộ chỉ đọc với sàn crypto** (Binance, OKX…): giao dịch, số dư, phí, đối soát với sổ | ★★★ | 3–4 | API key chỉ đọc, mã hoá khi lưu (Fernet hoặc KMS), giới hạn tốc độ, đồng bộ tăng dần | Không bao giờ yêu cầu quyền rút hoặc giao dịch |
| B2 | **VaR/CVaR** (lịch sử, tham số, Monte Carlo) và **kịch bản sốc** (2008, 2020, tỷ giá −10%, lãi suất +2%) | ★★★ | 3–4 | `numpy`/`scipy`; fixture có đáp án; công bố độ dài cửa sổ và độ tin cậy | Điểm học thuật mạnh cho đồ án tài chính |
| B3 | **Giá gần thời gian thực** cho trang đang mở | ★★★ | 3 | WebSocket (FastAPI) và Redis pub/sub; nhà cung cấp có gói realtime | Chi phí bản quyền dữ liệu là rào cản chính |
| B4 | **Lịch thị trường:** ngày giao dịch không hưởng quyền cổ tức, kết quả kinh doanh, đáo hạn, lịch kinh tế (FED, NHNN, CPI) gắn với mã đang nắm | ★★ | 2–3 | Nguồn lịch có API; bảng `market_event`; giao diện lịch | Kết hợp tốt với A5 |
| B5 | **Lô thuế FIFO/LIFO/bình quân** và báo cáo lãi lỗ theo năm | ★★★ | 3 | Mở rộng engine T09; fixture tính tay | Hữu ích khi quyết toán thuế ở các nước tính thuế theo lãi vốn |
| B6 | **Mô phỏng tái cân bằng:** nhập tỷ trọng mục tiêu, xem lệnh cần làm và chi phí | ★★ | 2 | Chỉ tính toán, không đặt lệnh | Giữ đúng ranh giới "không tư vấn" |
| B7 | **Nhiều danh mục, gộp danh mục, chia sẻ chỉ xem**, vai trò thành viên câu lạc bộ | ★★ | 2–3 | Bảng quyền theo danh mục; kiểm thử phân quyền như T05/T14 | Cần cho gói gia đình hoặc câu lạc bộ |

### Nhóm C · Nghiên cứu, chỉ nên làm phần trình diễn

| # | Mở rộng | Độ khó | Ghi chú |
|---|---|---|---|
| C1 | Trái phiếu (YTM, duration, coupon), quỹ mở và ETF xuyên quỹ | ★★★ | Cần đặc tả tài chính kỹ |
| C2 | Quyền chọn và hợp đồng tương lai (ký quỹ, Greeks) | ★★★★ | Engine phức tạp; nên để sau đồ án |
| C3 | Trợ lý AI: tóm tắt danh mục, trả lời câu hỏi bằng ngôn ngữ tự nhiên trên dữ liệu của chính người dùng, tóm tắt tin tức của mã đang nắm | ★★★ | Dùng API LLM với dữ liệu đã tính sẵn. **Không đưa khuyến nghị mua/bán.** Có câu miễn trừ |
| C4 | Dự báo bằng học máy (giá, biến động) | ★★★★ | Dễ bị chấm điểm thấp nếu không có kiểm định chặt; chỉ nên làm như thí nghiệm có đánh giá |

### Không nên làm trong phạm vi đồ án hoặc sản phẩm thương mại giai đoạn đầu

- **Đặt lệnh thật qua sàn hoặc giao dịch tự động.**
- **Giữ tiền hoặc tài sản số của người dùng.**
- **Khuyến nghị mua/bán cá nhân hoá.** Tư vấn đầu tư chứng khoán là hoạt động cần giấy phép theo Luật Chứng khoán.

Ba việc này cần giấy phép, bảo hiểm trách nhiệm và kiểm soát rủi ro vượt khả năng nhóm sinh viên.

## 2. Để trở thành web app thương mại

| Hạng mục | Cần làm | Độ khó | Công nghệ gợi ý |
|---|---|---|---|
| **Đa khách hàng (SaaS)** | Tách dữ liệu theo người dùng hoặc tổ chức (đã có kiểm quyền theo chủ sở hữu), giới hạn theo gói | ★★ | Cột `tenant_id` hoặc `org_id`; kiểm thử phân quyền tự động |
| **Gói dịch vụ và thanh toán** | Free / Pro / Câu lạc bộ; dùng thử; gia hạn; hoá đơn | ★★ | Stripe (quốc tế); VNPay, MoMo, PayOS (VN). Webhook có ký và idempotent |
| **Đăng nhập an toàn** | Google/Apple OAuth, xác thực 2 lớp TOTP, quên mật khẩu, xác minh email | ★★ | `authlib`/`pyotp`. Giữ cookie HttpOnly và CSRF như v1.0 |
| **Bảo mật** | Theo OWASP ASVS mức 1–2; mã hoá khoá API của người dùng; nhật ký kiểm toán; giới hạn tốc độ theo người | ★★ | Đã có nền từ T17 (34 ca bảo mật). Thêm quét phụ thuộc trong CI |
| **Triển khai đám mây** | PostgreSQL có sao lưu tự động, HTTPS chứng chỉ thật, tên miền, CDN cho frontend | ★★ | Render, Fly.io, Railway, hoặc VPS + Compose; Let's Encrypt; Cloudflare |
| **CI/CD** | Chạy test backend, frontend, Playwright mỗi PR; tự đóng gói; triển khai staging rồi production | ★★ | GitHub Actions; tái dùng `make-package` và `demo-flow` làm smoke test |
| **Giám sát** | Lỗi, hiệu năng, thời gian đồng bộ giá, cảnh báo khi hỏng | ★ | Sentry; Prometheus + Grafana hoặc dịch vụ có gói miễn phí |
| **Pháp lý** | Điều khoản sử dụng; chính sách quyền riêng tư theo Nghị định 13/2023 về bảo vệ dữ liệu cá nhân; câu miễn trừ "không phải tư vấn đầu tư"; giấy phép dữ liệu giá cho mục đích thương mại | ★★ | Đọc kỹ điều khoản của nhà cung cấp dữ liệu. Gói miễn phí thường cấm dùng thương mại |
| **Trải nghiệm** | Trang giới thiệu, hướng dẫn lần đầu, giao diện điện thoại (PWA), tiếng Việt và tiếng Anh, chế độ tối | ★★ | PWA với Vite; i18next |
| **Đo lường sản phẩm** | Số người đăng ký, giữ chân, chuyển đổi sang trả phí | ★ | PostHog hoặc Plausible (tôn trọng quyền riêng tư) |

**Mô hình kinh doanh khả thi cho sinh viên:**
1. **Freemium cho nhà đầu tư cá nhân.**
   - Gói miễn phí: 1 danh mục, giá trễ.
   - Gói Pro: nhiều danh mục, nhập sao kê, cảnh báo, báo cáo PDF, chỉ số rủi ro nâng cao.
2. **Gói giáo dục.** Giao dịch giấy cho lớp học hoặc câu lạc bộ đầu tư sinh viên, kèm bảng xếp hạng và báo cáo cho giảng viên.
   - Ít rào cản pháp lý.
   - Hợp với đồ án.
3. **B2B nhãn trắng (giai đoạn sau).** Câu lạc bộ đầu tư, trung tâm đào tạo dùng làm công cụ theo dõi cho học viên.

## 3. Gói đề xuất cho đồ án chuyên ngành

Mục tiêu: thể hiện chiều sâu kỹ thuật và tài chính, demo được hoàn chỉnh, có lộ trình thương mại rõ.

**Thời gian:** khoảng **8–10 tuần**.

| Giai đoạn | Nội dung | TV1 (giao diện) | TV2 (backend, hạ tầng) | TV3 (dữ liệu, thuật toán) |
|---|---|---|---|---|
| 1 (tuần 1–3) | **A1 Thị trường VN + A2 đa tiền tệ** | Chọn sàn, tiền cơ sở, hiển thị VND | Schema `exchange`, `fx_rate`, migration, API | Đặc tả T03-v2, fixture tính tay VND/USD, engine phí/thuế |
| 2 (tuần 3–5) | **A3 Nhập sao kê + A4 chỉ số tham chiếu** | Màn hình nhập có xem trước | Bộ nhập idempotent, mẫu ánh xạ | Beta/alpha/tracking error, đối chiếu |
| 3 (tuần 5–7) | **A8 Giao dịch giấy + A5 cảnh báo** | Bảng xếp hạng, đặt cảnh báo | Tác vụ định kỳ, email/Telegram | Quy tắc khớp lệnh giả, kiểm ngưỡng bằng/dưới/trên |
| 4 (tuần 7–9) | **B2 VaR/kịch bản sốc + A6 báo cáo PDF** | Trang kịch bản, xuất báo cáo | Sinh PDF, lưu tệp | VaR lịch sử/tham số, fixture có đáp án |
| 5 (tuần 9–10) | **Nền thương mại tối thiểu** | Trang giới thiệu, PWA | OAuth + 2FA, CI/CD GitHub Actions, triển khai staging | Kiểm hiệu năng (QĐ‑9 mở rộng), hồ sơ thuật toán |

**Nếu thời gian ngắn hơn (4–6 tuần):** chỉ làm A1 + A3 + A5 + A8, và dùng tỷ giá cố định thay cho A2 đầy đủ.

**Tiêu chí bảo vệ:**
- Mỗi tính năng có fixture tính tay.
- Đối chiếu engine/API/UI như T18.
- Có Playwright và kiểm bảo mật.
- Gói nộp có checksum.
- Thêm một trang "Kế hoạch kinh doanh": mô hình freemium, chi phí dữ liệu, rủi ro pháp lý.

## 4. Rủi ro cần nói rõ khi trình bày

1. **Bản quyền dữ liệu giá.** Demo dùng dữ liệu mô phỏng hoặc dữ liệu trễ hợp lệ. Khi thương mại phải mua gói có quyền phân phối.
2. **Pháp lý tư vấn đầu tư.** App chỉ tính toán và hiển thị. Mọi chỉ số kèm câu miễn trừ. Không xếp hạng "nên mua".
3. **Bảo mật khoá API của người dùng.** Chỉ nhận khoá chỉ đọc. Mã hoá khi lưu. Không ghi vào log.
4. **Độ đúng của số liệu.** Giữ nguyên kỷ luật v1.0: fixture tính tay, QA chéo, đối chiếu ba tầng.
