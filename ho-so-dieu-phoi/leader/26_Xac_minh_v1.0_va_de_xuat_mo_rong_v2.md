# Xác minh bản v1.0 và đề xuất mở rộng v2 · 22/11/2026

## 1. Xác minh báo cáo v1.0 (Leader kiểm trên remote lúc 18:00 +07)

| Nội dung báo cáo | Kết quả kiểm |
|---|---|
| `main` sau PR chốt G5 #36 | `d2926da4decc8198ad2b41049de0c1f1f24c1351` ✅ |
| PR #30–#36 đã vào `main` | T18 #30, tracker G4 #31, T16-IMP-4 #32, T21 #33, T20-IMP-6 #34, T19 #35, tracker G5 #36 ✅ |
| Tag `v1.0` | Annotated tag `4f5f623…`, trỏ về `5320257ffcadb5c5d1d1511de2316f3ba500fd96`. Commit này nằm trong `main` ✅ |
| Tracker 21/21 "Hoàn thành" | ✅ T01–T21 trên `main` |
| ZIP `iprm-submission-5320257.zip` | Tệp ở `C:\workspace\iprm-g5-final\5320257\`. 6.987.930 byte. SHA-256 `f0675f22…e395`. `sha256sum -c SHA256SUMS` cho ZIP và MANIFEST đều OK. VERSION ghi `5320257…` ✅ |
| Mã ứng dụng so với G4 | Trong `backend`, `deploy`, `frontend/src`, `docs/hop-dong`, chỉ khác **một dòng định dạng** ở `DashboardPage.tsx`. Đúng như mô phỏng hôm 21/11 ✅ |

**Ghi nhận lệch quy trình:**
- PR #35 và #36 vào `main` dưới dạng commit một cha (`5320257` và `d2926da`), tức là **squash**, không phải merge commit như quy ước. Nội dung vẫn đúng, nhưng lịch sử nhánh `tv1/t19-ho-so` không còn trên `main`.
- Đề nghị giữ nguyên trạng thái này, ghi chú vào hồ sơ, và áp lại quy ước merge commit cho giai đoạn v2.

**Chưa xác minh:**
- Bình luận PR #35 (T19-QAC-1 PASS).
- Nội dung biên bản T20-QAC-2.
- CI trên GitHub.

Lý do: phiên Leader không đăng nhập GitHub.

## 2. Nguyên tắc cho giai đoạn mở rộng

1. **Giữ IPRM là công cụ theo dõi và phân tích.** Không đặt lệnh, không giữ tiền, không đưa khuyến nghị mua bán cá nhân. Lý do:
   - Ba việc này kéo theo yêu cầu pháp lý của sàn và cơ quan quản lý.
   - Rủi ro bảo mật lớn hơn nhiều.
2. **Kết nối sàn và broker chỉ ở chế độ đọc** (read-only API key, hoặc nhập sao kê). Khoá được mã hoá khi lưu. Khoá không bao giờ xuất hiện trong log hay bằng chứng QA.
3. **Bản quyền dữ liệu.**
   - Dữ liệu sàn (giá realtime, sổ lệnh) thường có điều khoản cấp phép riêng.
   - Demo và QA tiếp tục dùng dữ liệu mô phỏng hoặc dữ liệu trễ của nhà cung cấp có điều khoản cho phép.
   - Nhãn "giá thực" và "mô phỏng" phải luôn đúng (rút kinh nghiệm từ lỗi F4).
4. **Mỗi loại tài sản hoặc thị trường mới phải có fixture đối chiếu tính tay**, như T03/T18/T21, trước khi viết engine.

## 3. Hướng mở rộng đề xuất

### A. Nền tảng đa thị trường (làm đầu tiên, mọi hướng khác phụ thuộc)

| Hạng mục | Nội dung | Tác động lên v1.0 |
|---|---|---|
| Mô hình sàn | Bảng `exchange` theo mã MIC (XNYS, XNAS, XHKG, XTKS, XLON, HOSE/HNX/UPCoM…). Mỗi sàn có múi giờ, giờ giao dịch, đơn vị giá, bước giá, lô | `asset` gắn với sàn; giữ XNYS làm mặc định |
| Lịch phiên đa sàn | Lịch nghỉ lễ và nửa phiên theo từng sàn. Crypto giao dịch 24/7. `as_of` phân giải theo lịch của từng sàn | Mở rộng quy tắc L2. Phải chốt cách gộp NAV khi các sàn có ngày phiên khác nhau |
| Đa tiền tệ | Mỗi tài sản có tiền niêm yết. Danh mục có tiền cơ sở. Thêm bảng tỷ giá theo ngày; TWR và NAV quy đổi về tiền cơ sở. Tách lãi/lỗ do giá và do tỷ giá | Thay đổi schema và engine lớn nhất. Cần đặc tả T03-v2 |
| Sự kiện doanh nghiệp | Chia tách, gộp cổ phiếu, cổ tức tiền và cổ phiếu, quyền mua, đổi mã | Điều chỉnh lịch sử giá và số lượng, ghi vào sổ dưới dạng sự kiện |

### B. Đa loại tài sản

| Loại | Điểm riêng cần xử lý |
|---|---|
| Cổ phiếu Việt Nam (HOSE/HNX/UPCoM) | Biên độ giá, lô chẵn/lô lẻ, T+2, phí và thuế bán, cổ tức bằng cổ phiếu. So hiệu suất với VN-Index, VN30 |
| ETF và quỹ mở | NAV công bố theo ngày; phí quản lý; thành phần quỹ để tính tập trung vốn xuyên quỹ |
| Crypto (Binance, Coinbase, OKX… qua API đọc) | Giao dịch 24/7; số lẻ nhiều chữ số; phí trả bằng token; chuyển ví; stablecoin; staking |
| Ngoại hối | Cặp tiền, pip, swap qua đêm. Dùng được cho cả việc phòng ngừa tỷ giá của danh mục |
| Trái phiếu | Lợi suất đến hạn, duration, convexity, lãi dồn tích, lịch trả coupon |
| Phái sinh (hợp đồng tương lai, quyền chọn) | Ký quỹ, đáo hạn, mark-to-market hằng ngày; Greeks cho quyền chọn. Để giai đoạn sau, vì engine phức tạp |
| Hàng hoá, vàng | Theo giá giao ngay hoặc qua ETF; đơn vị đo riêng (oz, lượng) |

### C. Nguồn dữ liệu và kết nối

- **Đa nhà cung cấp giá có thứ tự ưu tiên và dự phòng.** Mở rộng adapter T12: Twelve Data, các nhà cung cấp khác, dữ liệu sàn Việt Nam qua nhà cung cấp có giấy phép.
  - Kèm kiểm tra chất lượng dữ liệu: giá nhảy bất thường, thiếu phiên, giá trùng.
- **Nhập sao kê broker và sàn** từ CSV/XLSX, có mẫu ánh xạ cho từng nguồn. Nhập lại phải idempotent, dùng cùng cơ chế `Idempotency-Key`.
- **Đồng bộ tự động bằng API đọc của sàn crypto và broker** có API:
  - giao dịch, số dư, phí;
  - đối soát số dư sổ IPRM với số dư sàn, cảnh báo khi lệch.
- **Benchmark và chỉ số:** S&P 500, Nasdaq 100, VN-Index, MSCI. Dùng để so hiệu suất và tính beta.

### D. Phân tích rủi ro và hiệu suất nâng cao

| Chức năng | Ghi chú |
|---|---|
| Alpha, beta, tracking error, information ratio so với benchmark | Cần mục C (benchmark) |
| VaR và CVaR (lịch sử, tham số, Monte Carlo) ở mức 95/99% | Chốt quy ước kỳ và độ dài cửa sổ |
| Kịch bản sốc (stress test) | Theo giai đoạn lịch sử (2008, 2020) hoặc tự đặt (lãi suất +2%, tỷ giá −10%) |
| Phơi nhiễm theo ngành, quốc gia, tiền tệ, loại tài sản | Mở rộng mục tập trung vốn hiện có |
| Phân tích nhân tố (giá trị, quy mô, động lượng) | Cần dữ liệu nhân tố có bản quyền |
| Mô phỏng tái cân bằng "nếu thì" | Chỉ tính toán, không đặt lệnh |
| Lô thuế (FIFO/LIFO/bình quân) và báo cáo lãi lỗ đã thực hiện theo năm | Hiện đã có giá vốn; thêm phương pháp chọn lô |
| Xuất báo cáo PDF/XLSX định kỳ | Dùng cùng ngày chốt và công thức như API |

### E. Lịch thị trường và cảnh báo

- **Lịch tổng hợp:** nghỉ lễ các sàn, ngày giao dịch không hưởng quyền cổ tức, ngày công bố kết quả kinh doanh của các mã đang nắm, ngày đáo hạn hợp đồng tương lai và quyền chọn, ngày trả coupon trái phiếu.
- **Lịch kinh tế:** lãi suất FED/NHNN, CPI, việc làm. Đánh dấu các sự kiện ảnh hưởng tới tài sản đang nắm.
- **Cảnh báo:**
  - ngưỡng tỷ trọng (mục cảnh báo tập trung vốn T21 đã đề xuất nhưng chưa làm);
  - mức sụt giảm, biến động;
  - giá thiếu, đồng bộ lỗi.
  - Gửi qua email hoặc webhook. Người dùng tự đặt ngưỡng.

### F. Trải nghiệm và vận hành

- Danh sách theo dõi và bộ lọc mã theo sàn, ngành, vốn hoá.
- Nhiều danh mục cho mỗi người, gộp danh mục, chia sẻ chế độ chỉ xem.
- Giao diện điện thoại; đa ngôn ngữ Việt/Anh.
- **Vận hành thật:** chứng chỉ HTTPS tin cậy, quản lý bí mật, sao lưu và khôi phục, giám sát, giới hạn tốc độ theo người dùng, nhật ký kiểm toán.

### Không khuyến nghị đưa vào phạm vi

- Đặt lệnh hoặc giao dịch tự động qua sàn.
- Giữ hoặc chuyển tiền và tài sản số của người dùng.
- Đưa khuyến nghị mua bán cá nhân hoá.

Ba hạng mục này cần giấy phép và mức kiểm soát rủi ro vượt xa phạm vi đồ án.

## 4. Lộ trình đề xuất (giữ cách làm DO / IMPLEMENT / QA chéo và cổng)

| Mốc | Nội dung | Cổng nghiệm thu |
|---|---|---|
| **v1.1 · Đa thị trường** | Mục A: sàn theo MIC, lịch đa sàn, đa tiền tệ cùng bảng tỷ giá, sự kiện doanh nghiệp. Thêm **một** thị trường thứ hai làm mẫu (HOSE hoặc crypto) | Fixture T03-v2 tính tay cho đa tiền tệ; đối chiếu engine/API/UI như T18 |
| **v1.2 · Kết nối dữ liệu** | Mục C: nhập sao kê, API đọc của sàn, đa nhà cung cấp, benchmark | Nhập lại idempotent; đối soát số dư; không lộ khoá |
| **v1.3 · Phân tích nâng cao** | Mục D: beta/alpha, VaR/CVaR, stress test, phơi nhiễm, lô thuế, xuất báo cáo | Fixture có đáp án cho từng chỉ số mới |
| **v1.4 · Lịch và cảnh báo** | Mục E | Kiểm ngưỡng bằng, dưới, trên; lịch đúng theo từng sàn |
| **v2.0 · Đa tài sản** | Mục B còn lại: ETF xuyên quỹ, trái phiếu, rồi phái sinh | Mỗi loại tài sản có bộ đối chiếu riêng |

**Gợi ý phân vai theo nhóm hiện có:**
- **TV3:** đặc tả và engine (tiền tệ, sự kiện doanh nghiệp, VaR, trái phiếu), fixture đối chiếu.
- **TV2:** schema, migration, adapter đa nguồn, API đọc sàn, bảo mật khoá, đóng gói.
- **TV1:** giao diện đa thị trường, chọn tiền cơ sở, lịch, cảnh báo, báo cáo, kiểm Playwright.

## 5. Cần Chủ dự án chốt trước khi lập kế hoạch chi tiết

1. **Thị trường thứ hai ưu tiên:** cổ phiếu Việt Nam, crypto, hay một sàn quốc tế khác.
2. **Tiền cơ sở mặc định** (USD hay VND), và có cho mỗi danh mục tự chọn không.
3. **Mục tiêu của v2:** tiếp tục là đồ án, demo dữ liệu mô phỏng; hay hướng tới cho người dùng thật. Lựa chọn này quyết định phần F (vận hành) và bản quyền dữ liệu.
4. **Thời lượng và số mốc** cho giai đoạn mới.
