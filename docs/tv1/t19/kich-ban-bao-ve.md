# T19 · Kịch bản bảo vệ 12 phút

**Đầu vào T19.** [Ứng viên G5 iprm-submission-71b66e0.zip](https://chatgpt.com/library?file_id=libfile_6ee07820881081918b7dc020e61a25d2&account_id=personal), `VERSION` commit `71b66e0f3cfff3e1599c7bd8665b5d219cc9d377`, SHA-256 `f835362e48e55fbd076a330325ffe58a779fe8a0331619c725e2377779eae3bd`. Manifest 355/355 tệp và 2/2 checksum khớp.
**Ứng viên G5.** Leader chấp nhận build sạch: exit 0 sau 88 giây, 5/5 dịch vụ healthy, migrate exit 0 tại `0005_login_attempts`. TV1 xác nhận HTTPS 200 trên máy dựng. **T19-QAC-1** chờ seed và diễn tập đủ ba vai.
Ảnh, kết quả Dashboard/Risk và kết quả kiểm thử có nhãn G4 được ghi từ lượt G4. Số đối chiếu T18 và kết quả QA T21 theo các nguồn đã dẫn.
**Nguồn số** T18 IMP `tv3/t18-doi-chieu @ 8041814` và T18-QAC-1 (S2/S3).
**T21 nguồn** `326265dac9c0e3f7a8587090cb8570a950cbce6c`. **T21-QAC-1 PASS kỹ thuật có ghi chú** trên SHA phát hành này theo [verdict DO TV2](https://chatgpt.com/library?file_id=libfile_b2a81574aa888191a950db23c9119dd3&account_id=personal). Lượt QA độc lập vòng 2 đạt tại `c53b20fda39c3604eff403772ff39a0bacc26f8b`.
**Phân vai** TV1: luồng người dùng (0:00–5:20, 11:00–12:00) · TV2: kiến trúc và bảo mật (5:20–8:20) · TV3: phép tính và đối
chiếu bốn lớp (8:20–11:00). Tổng 12:00; thời gian chuyển màn hình nằm trong từng mốc.

## 1. Chuẩn bị trước giờ

| Việc | Cách làm | Dấu hiệu đạt |
|---|---|---|
| Stack ứng viên G5 | Từ thư mục `deploy/` của ZIP giải nén sạch, tạo `.env` theo README. Chạy `docker compose -p iprm-t19-evidence -f compose.yaml build --no-cache` và `docker compose -p iprm-t19-evidence -f compose.yaml up -d --wait`. Seed một lần trên volume mới. | 5/5 dịch vụ healthy, migrate thoát 0, trang đăng nhập mở tại cổng HTTPS trong `.env` |
| Dữ liệu demo | Nạp 1.000,00 USD ngày 13/10/2026; mua 5 AAPL giá 100,00, phí 2,00 ngày 14/10/2026; kho giá mẫu tới 19/10/2026 | Tiền mặt 498,00 USD; 5 cổ phần; giá vốn 100,40 USD/cổ phần |
| Danh mục 21 mã | Chạy `frontend/e2e/provision-risk.py` (bản đã sửa ở `303e48d`) rồi tạo danh mục nạp 2.100,00 USD và 21 lệnh mua ngày 13/10 | Risk hiện *Hiển thị 20 / 21 mã đang gán giữ*, ngành Chưa phân loại 4,76% |
| Tài khoản | Một người dùng thử (đăng nhập sẵn), một quản trị viên thử; mật khẩu sinh tự động, không hiện màn hình | Đăng nhập được cả hai vai trò |
| Tab dự phòng | Dashboard chốt 19/10 · Risk chốt 15/10 · Risk 21 mã · `/admin` (admin) · `/admin` (người thường) | Mỗi tab đã tải xong trước khi vào phòng |
| Ảnh dự phòng | 5 ảnh G4 trong `docs/tv1/hinh-anh/` | Mở offline được nếu Docker/mạng lỗi |
| Bấm giờ | Mốc 0:45 · 1:40 · 2:40 · 4:00 · 5:20 · 6:50 · 7:50 · 8:20 · 9:40 · 11:00 · 11:30 | Lệch > 20 giây thì báo |

## 2. Tiến trình

| Mốc | Người | Thao tác màn hình | Nội dung nói (ý chính + số) | Nguồn |
|---|---|---|---|---|
| 0:00–0:45 | TV1 | Slide 1 | Chào hội đồng; phạm vi USD, cổ phiếu Mỹ/ETF/ETF vàng, giá đóng cửa XNYS; giới thiệu ứng viên G5 `71b66e0` (355 tệp) và kết quả build sạch | B01 |
| 0:45–1:40 | TV1 | Slide 2 | Bốn tác nhân; khác biệt **hồ sơ rủi ro tự khai** (UC-03) và **rủi ro danh mục tính từ dữ liệu** (UC-07); sổ chỉ thêm, không sửa lịch sử | SRS mục 1–2 |
| 1:40–2:40 | TV1 | Đăng nhập → danh mục → nạp → mua AAPL → lịch sử, nắm giữ | Tiền mặt 498,00 USD; 5 cổ phần; giá vốn 100,40 USD/cổ phần; nhấn mạnh đây là giao dịch đã thực hiện, ghi một lần | B02 |
| 2:40–4:00 | TV1 | Dashboard, kỳ **Tất cả** | Chốt **19/10/2026**: NAV **1.018,00 USD**, TWR **+1,80%**, AAPL **51,08%**, tiền mặt **48,92%**; đối chiếu API cùng `as_of` và kỳ | B03 |
| 4:00–5:20 | TV1 | Risk của danh mục demo → đổi ngày chốt 15/10 → Risk 21 mã | 15/10: MDD **0,50%**, Volatility/Sharpe **—** vì mới **2 quan sát** (< 20); 21 mã: ma trận **20/21**, ngành **Chưa phân loại 4,76%**; giải thích “—” luôn kèm lý do | B04 |
| 5:20–6:50 | TV2 | Slide kiến trúc → ERD → Activity ghi giao dịch | Trình duyệt → Nginx HTTPS → FastAPI → PostgreSQL; engine thuần tách khỏi API; sổ phát lại; khóa gửi lại + cùng nội dung chỉ ghi một dòng | H-01, H-03, H-04 |
| 6:50–7:50 | TV2 | `/admin` với admin → `/admin` với người thường | Ba vùng: tài khoản (2), nhật ký (30 sự kiện), trạng thái đồng bộ `success`; người thường thấy **Không có quyền truy cập** (API 403); thiếu CSRF trả 403 `csrf_failed`; phiên đăng xuất trả 401 | H-07, ảnh `g4-admin-da-che.png`, `g4-admin-chan-da-che.png`; T20-QAC-1 |
| 7:50–8:20 | TV2 | Slide kiểm thử | Frontend **82/82**; Playwright **14/14 mỗi lượt × 2 lượt**, 0 fail, 0 skip; tiêu chí 13 a–f PASS | B02 |
| 8:20–9:40 | TV3 | Slide phép tính | MDD: đỉnh **100 → 120 → 120**, đáy **90** ⇒ `(120 − 90) / 120 = 25,00%`; cùng kỳ và cùng `as_of`, engine = API = UI; nêu ca thiếu giá chọn 05/10 trên kho còn giá đến 16/11: kết quả không dùng giá sau ngày chốt | T21 mục 5,7; fixture `max_drawdown.json` |
| 9:40–11:00 | TV3 | Slide T18 | **IMP**: 104/104 là tổng phép đối chiếu trên **Dashboard và Risk** (26/ca × 4 ca), UI IMP **4/4 ca**, 76/76 check engine/API; **QA S2**: 219/219 engine, 219/219 API, 63/63 ô UI (15/15 trở lại FULL); **QA S3**: GAP-CHOT `as_of=2026-10-05` HTTP 200, 11/11 engine, 11/11 API, 18/18 ô Risk UI, kho 224 dòng (90 dòng sau 05/10). **QĐ-9 tách riêng theo nguồn và loại thời gian:** IMP engine **7,158995 s** / HTTP **18,586347 s**; QA độc lập engine **6,346352 s** (≤ 20 s) / HTTP **17,319476 s** | B05–B08 |
| 11:00–11:30 | TV1 | Slide giới hạn | Dữ liệu mô phỏng 5 phiên; một tiền tệ; cần ≥ 20 quan sát; không dùng giá sau `as_of`; không tư vấn đầu tư | SRS mục 1, 4 |
| 11:30–12:00 | TV1 | Slide tổng kết | Tóm tắt bằng chứng UI/API và bảo mật từ các lượt đã chạy. ZIP G5 đã qua kiểm toàn vẹn. G5 đạt build sạch và đang chờ diễn tập; hướng phát triển: đa tiền tệ, nguồn giá thật, báo cáo theo thời gian; cảm ơn | B01–B09 |

**Phân bổ thời gian (chốt):** TV1 **6:20** (slide 1–5, 11–12: 45+55+60+80+80+30+30 giây) · TV2 **3:00** (slide 6–8: 90+60+30 giây, slide 6 là 90 giây) · TV3 **2:40** (slide 9–10: 80+80 giây) · **tổng 720 giây = 12:00**. Không có phần đệm riêng: thời gian chuyển màn hình nằm trong từng mốc.

## 3. Lời thoại mẫu

- **Mở đầu.** “Ứng viên G5 `71b66e0` là đầu vào của hồ sơ T19. Gói có 355 tệp và đã qua kiểm toàn vẹn. Ảnh và các số liệu có nhãn G4 được ghi từ lượt G4.”
- **Khi Volatility/Sharpe là “—”.** “Danh mục mới có 2 lợi suất, dưới ngưỡng 20 quan sát của hợp đồng, nên hai thẻ để trống kèm
  lý do; MDD vẫn tính được vì chỉ cần chuỗi chỉ số TWR.”
- **Khi hỏi vì sao 404 thay vì 403.** “API kiểm phiên trước, rồi quyền sở hữu, rồi tham số; danh mục của người khác luôn trả 404
  để không tiết lộ sự tồn tại.”
- **Về số của T18.** “Số IMP là 104/104 phép trên bốn ca; số QA độc lập là 219/219 engine và 219/219 API ở S2, cộng S3 cho ca
  thiếu giá tại ngày chốt 11/11 engine và 18/18 ô UI. Thời gian engine và HTTP luôn đo riêng.”

## 4. Phương án dự phòng

| Sự cố | Xử lý trong 10 giây | Ghi chú |
|---|---|---|
| Stack không lên | Chuyển sang ảnh G4 đã chuẩn bị, nói rõ ảnh thuộc gói G4 (`f73f1aef…`) | Không sửa cấu hình trước hội đồng |
| Mạng/Docker chậm | Giữ tab Dashboard đã tải; tiếp tục phần kiến trúc bằng slide | Không bấm tải lại toàn bộ |
| Quên mật khẩu tài khoản thử | Dùng tab đã đăng nhập sẵn | Không đọc mật khẩu thành tiếng |
| Hết giờ | Bỏ phần `/admin` của TV2 (1 phút), giữ phép tính MDD | Ưu tiên: luồng chính → rủi ro → đối chiếu |
| Câu hỏi ngoài phạm vi | Ghi lại, hẹn trả lời sau | Không suy đoán số liệu |

## 5. Câu hỏi thường gặp

| Câu hỏi | Ý trả lời |
|---|---|
| Vì sao chọn TWR? | Loại ảnh hưởng nạp/rút, đo hiệu quả quản lý; phù hợp so sánh nhiều kỳ và nhiều danh mục. |
| Sharpe 5,16 có thực tế? | Thuộc bộ ví dụ hợp đồng với chuỗi ±1%/±0,5%; mục tiêu là kiểm đúng công thức và cách làm tròn, không dự báo thị trường. |
| Vì sao giới hạn 20 mã cho heatmap? | Ma trận N×N tăng bậc hai; 20 mã đọc được trên màn hình; vẫn ghi `symbols_total` để biết tổng. |
| Thiếu giá xử lý thế nào? | Loại lợi suất của phiên thiếu, ghi cặp mã·phiên, đặt chỉ số liên quan thành `null` kèm lý do; không nội suy; không dùng giá sau `as_of`. |
| NAV bằng 0 thì sao? | Không có mẫu số hợp lệ: hai bảng rỗng, thông báo “NAV bằng 0 tại ngày chốt”, MDD và tương quan `no_data`. |
| Vì sao có hai bộ số T18? | IMPLEMENT kiểm bốn lớp để phát triển; QA độc lập kiểm lại bằng bộ ca riêng (S2/S3); báo cáo tách rõ hai nguồn. |
| Thời gian QĐ-9 đo thế nào? | 500 giao dịch × 1.260 phiên × 3 mã; đo engine trực tiếp và HTTP riêng, lấy trung vị; ngưỡng ≤ 20 s. |
| Kiểm thử tái lập được không? | Lượt G4 ghi 82 test frontend và 14 ca Playwright. Lượt G5 dùng project Compose và volume sạch theo README, đã build sạch, diễn tập đang chờ. |

## 6. Biên bản diễn tập (T19-QAC-1 điền)

| Lần | Ngày/giờ | Gói | TV1 | TV2 | TV3 | Tổng | Sai lệch và cách sửa |
|---|---|---|---|---|---|---|---|
| 1 | | G5 `71b66e0` | | | | | |
| 2 | | G5 `71b66e0` | | | | | |
| Chính thức | | G5 `71b66e0` | | | | | |

**Điều kiện đạt sau diễn tập:** tổng ≤ 12:00; mỗi mốc lệch ≤ 20 giây; không đọc mật khẩu/cookie; ảnh dự phòng có nhãn G4;
mọi số trên slide khớp bảng nguồn B03–B08.

### Rà trước khi bấm giờ trên gói G5 ứng viên

- Đối chiếu `VERSION`, SHA-256 và manifest theo dòng đầu. Lưu log build, `docker compose ps -a`, `as_of`, kỳ tính và kết quả UI/API đã che định danh.
- Đối chiếu rui-ro-thieu-gia.png và rui-ro-nav-0.png với màn hình, ghi kỳ và ngày chốt. Kiểm F4 ở Dashboard và Rủi ro khi API trả giá mẫu.
- Thử O1 bằng thao tác người dùng sau khi tải trang. Thử O2 sau khi lưu lệnh mua, xác nhận giao diện thoát trạng thái Đang lưu và sổ chỉ ghi một giao dịch.
- Ghi thời lượng thực tế từng vai TV1 6:20, TV2 3:00, TV3 2:40 theo mốc dự kiến, cùng verdict và lỗi còn lại.
