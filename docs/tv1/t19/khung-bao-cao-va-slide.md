# T19 · Khung báo cáo và slide

**Mốc nền** `8eee6c142d688fad0991d1be9f4cdbed46e45aee` (main đã ghép T13 `d4cefcb` và T16 `5cfc669`).
Tài liệu chốt cấu trúc báo cáo, bộ slide và danh sách bằng chứng cho buổi bảo vệ 12 phút. Mọi hình và số liệu chưa
lấy từ gói nộp cuối ghi `<chờ gói cuối>`; số đo hoặc đối chiếu engine·API·UI ghi `<chờ T18/T21>`.

## 1. Khung báo cáo

| Chương | Nội dung trình bày | Hình/bảng | Nguồn và bằng chứng |
|---|---|---|---|
| 1. Giới thiệu | Bài toán theo dõi danh mục cá nhân; mục tiêu; nhóm người dùng; phạm vi USD, cổ phiếu Mỹ/ETF/ETF vàng, giá đóng cửa XNYS. Phân biệt **hồ sơ rủi ro tự khai** (UC-03) với **rủi ro danh mục tính từ dữ liệu** (UC-07). | — | [SRS T19, mục 1](srs-va-so-do.md) |
| 2. Yêu cầu và nghiệp vụ | Tác nhân; UC-01…UC-08; quy tắc nghiệp vụ và quy ước số; yêu cầu phi chức năng NF-01…NF-06. | H-09 Use Case; H-10 Activity ghi giao dịch | [SRS T19, mục 2–6](srs-va-so-do.md) |
| 3. Thiết kế hệ thống | React/TypeScript + Vite + Tailwind; Nginx HTTPS; FastAPI modular monolith; PostgreSQL; engine thuần của TV3. Kiến trúc tầng, lớp dữ liệu, ERD và bốn sequence chính. | H-01…H-07 | [Phụ lục sơ đồ](phu-luc-so-do-ky-thuat.md), [kiến trúc TV2](../../tv2/architecture.md), [ERD](../../tv2/erd.md) |
| 4. Triển khai và tính toán | Phiên–CSRF–quyền sở hữu; sổ chỉ thêm và phát lại; định giá, TWR, Volatility, Sharpe, MDD, Pearson, tỷ trọng; xử lý thiếu giá và NAV âm/không dương. Một ví dụ tính tay MDD: đỉnh 100 → 120 → 120, đáy 90 ⇒ `(120 − 90) / 120 = 25,00%`. | H-05, H-08; bảng ví dụ | [Hợp đồng API](../../hop-dong/openapi.yaml), [quy ước TV3](../../tv3/quy-uoc-tinh.md), [fixture MDD](../../hop-dong/fixtures-t03/max_drawdown.json), đối chiếu trên gói: `<chờ T18/T21>` |
| 5. Kiểm thử và đối chiếu | 82 test frontend; 14 ca Playwright (8 rủi ro, 4 giao dịch/Dashboard, 2 quyền truy cập); tiêu chí 13 a–f của T17; so sánh engine·API·UI cùng `as_of`. | Bảng đối chiếu UI/API | T16: ảnh, báo cáo HTML, trace đã khử — `<chờ gói cuối>`; số đo và đối chiếu — `<chờ T18/T21>` |
| 6. Kết luận và giới hạn | Chức năng đã nghiệm thu; giới hạn (dữ liệu mô phỏng 5 phiên, một tiền tệ, engine tối thiểu 20 quan sát); cách xử lý thiếu giá, lịch sử ngắn, NAV bằng 0; hướng phát triển. | — | `<chờ gói cuối>` (SHA, VERSION), `<chờ T18/T21>` (biên bản) |

**Phụ lục báo cáo.** (1) Hướng dẫn chạy từ gói — trích [hướng dẫn sử dụng](../huong-dan-su-dung.md); (2) ma trận yêu
cầu–phép kiểm–bằng chứng — trích [SRS, mục 7](srs-va-so-do.md); (3) 11 sơ đồ — [phụ lục sơ đồ](phu-luc-so-do-ky-thuat.md);
(4) mẫu phản hồi API đã che; (5) kết quả test và Playwright; (6) [kịch bản bảo vệ](kich-ban-bao-ve.md).

## 2. Bộ slide (12 slide · 12 phút)

| # | Tiêu đề slide | Nội dung nói | Hình/dữ liệu trên slide | Trạng thái |
|---|---|---|---|---|
| 1 | Đề tài và phạm vi | Tên đề tài, nhóm, phạm vi: danh mục USD, cổ phiếu/ETF/ETF vàng, giá XNYS; phiên bản đang bảo vệ. | Ảnh trang đăng nhập; dòng phiên bản lấy từ `VERSION` của gói | `<chờ gói cuối>` |
| 2 | Bài toán và tác nhân | Người dùng cần ghi giao dịch, thấy hiệu suất và biết mức rủi ro; ba tác nhân; hai khái niệm rủi ro. | H-09 Use Case rút gọn | — |
| 3 | Luồng sử dụng chính | Đăng nhập → danh mục → nạp/mua → nắm giữ → Dashboard. | Ảnh chi tiết danh mục và nắm giữ | `<chờ gói cuối>` |
| 4 | Dashboard và Rủi ro | NAV, TWR, phân bổ; rồi thẻ chỉ số, tập trung vốn, heatmap; “—” kèm lý do; **Chưa phân loại**. | Ảnh Dashboard chốt 19/10 và ảnh Risk đủ mẫu | `<chờ gói cuối>`, số: `<chờ T18/T21>` |
| 5 | Kiến trúc | Trình duyệt → Nginx HTTPS → FastAPI → PostgreSQL; engine thuần tách khỏi API; migration. | H-01 kiến trúc | — |
| 6 | Dữ liệu và ghi giao dịch | Sổ chỉ thêm, `sequence`, phát lại, idempotency, 409 shortfall. | H-03 ERD rút gọn, H-10 Activity | — |
| 7 | Đối chiếu một phép tính | MDD từ chuỗi TWR 100 → 120 → 90; cách engine, API và UI cho cùng kết quả 25,00% (số của gói: `<chờ T18/T21>`). | H-05 + bảng 3 dòng engine/API/UI | `<chờ T18/T21>` |
| 8 | Bảo mật | Argon2id, phiên SHA-256, cookie HttpOnly/SameSite, CSRF cho ghi, 404 che quyền sở hữu, 403 admin, giới hạn đăng nhập. | Sơ đồ H-07 đăng nhập rút gọn | `<chờ gói cuối>` |
| 9 | Kiểm thử | 82/82 frontend, 14/14 Playwright trên hai lượt volume mới, tiêu chí 13 a–f. | Bảng PASS/FAIL rút gọn + 1 ảnh đã che | `<chờ gói cuối>` |
| 10 | Kết quả đối chiếu | Bảng UI ↔ API cùng `as_of` cho Dashboard và 6 trạng thái Risk. | Bảng 8 dòng | `<chờ T18/T21>` |
| 11 | Giới hạn | Dữ liệu mô phỏng, 5 phiên giá, một tiền tệ, engine tối thiểu 20 quan sát; cách xử lý ngoại lệ. | Danh sách gạch đầu dòng | — |
| 12 | Tổng kết | Điều đã chứng minh, điều chưa, hướng phát triển, lời cảm ơn. | Ảnh tổng hợp 3 màn hình | `<chờ gói cuối>` |

**Nguyên tắc trình bày.** Mỗi slide một ý; số trên slide phải trùng bảng đối chiếu ở phụ lục; ảnh phải là ảnh của gói
đang bảo vệ và đã che thông tin nhận diện; không đưa cookie, CSRF, mật khẩu, khóa hay email đầy đủ lên slide.

## 3. Danh sách bằng chứng cần chốt

| Mã | Dữ liệu cần ghi | Nguồn chịu trách nhiệm | Trạng thái |
|---|---|---|---|
| B01 | Tên ZIP, SHA-256, commit 40 ký tự, ngày trong `VERSION` | TV2 · T20 | `<chờ gói cuối>` |
| B02 | Hai lượt Playwright trên volume mới: số ca, tiêu chí 13 a–f, ảnh đã che, trace đã khử | TV1 · T16/T19 | `<chờ gói cuối>` |
| B03 | Dashboard và Risk cùng `as_of`, kỳ; đối chiếu UI/API/engine và nguồn giá | TV3 · T18/T21 | `<chờ T18/T21>` |
| B04 | P-01, P-02, P-03 và lần chạy lại; số đo kèm cỡ mẫu, môi trường | TV3 · T18/T21 | `<chờ T18/T21>` |
| B05 | 5/5 dịch vụ healthy, seed hai lần, demo-flow, kiểm bảo mật, thời gian dựng | QA chéo · T20-QAC-1 | `<chờ gói cuối>` |
| B06 | Slide/ảnh đúng phiên bản, thời lượng diễn tập, sai lệch còn mở | TV1 tổng hợp · TV3 rà | `<chờ gói cuối>` |

## 4. Việc phải làm trước khi xuất bản

- [ ] Thay toàn bộ ảnh tạm bằng ảnh chụp từ gói cuối, cùng commit và cùng chế độ dữ liệu (API thật, ghi rõ nếu ảnh dùng chế độ mẫu).
- [ ] Điền mọi ô `<chờ gói cuối>` và `<chờ T18/T21>`; không để sót nhãn nào trong bản phát hành.
- [ ] Đối chiếu số trên slide 4, 7, 9, 10 với bảng đối chiếu UI/API và biên bản T18/T21.
- [ ] Kiểm liên kết chéo: SRS ↔ phụ lục sơ đồ ↔ kịch bản bảo vệ ↔ hướng dẫn sử dụng.
- [ ] Xuất PDF/PPTX; kiểm chính tả tiếng Việt và thuật ngữ thống nhất (Volatility, Sharpe, Maximum Drawdown, TWR, NAV, `as_of`, `period`).
- [ ] Rà bí mật trong ảnh, log và tệp xuất: không có cookie, `X-CSRF-Token`, mật khẩu, `SECRET_KEY`, email đầy đủ.
