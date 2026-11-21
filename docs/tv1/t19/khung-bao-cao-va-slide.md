# T19 · Khung báo cáo, slide và nguồn bằng chứng

**Đầu vào T19.** [Ứng viên G5 iprm-submission-71b66e0.zip](https://chatgpt.com/library?file_id=libfile_6ee07820881081918b7dc020e61a25d2&account_id=personal), `VERSION` commit `71b66e0f3cfff3e1599c7bd8665b5d219cc9d377`, SHA-256 `f835362e48e55fbd076a330325ffe58a779fe8a0331619c725e2377779eae3bd`. Manifest 355/355 tệp và 2/2 checksum khớp.
**T19-QAC-1.** Các bước cần hệ thống đang BLOCKED trước khi Compose khởi chạy. [Log build](https://chatgpt.com/library?file_id=libfile_2e448df07f748191a0b40a792cc91978&account_id=personal).

**Bằng chứng thực nghiệm.** Gói **G4** do Leader xác nhận: `iprm-submission-8eee6c1.zip` — 1.531.708 byte, 341 tệp,
SHA-256 `f73f1aefc0c4752457db8308de9d00e10d7024d5e9ba4734b80602ecda0a77ed`, manifest `6cb52dde…a36e0b`,
`VERSION` commit `8eee6c142d688fad0991d1be9f4cdbed46e45aee`, cây `d12c39ab…a93a`, ngày `2026-11-20T22:20:22+07:00`.
**T21 nguồn** `326265dac9c0e3f7a8587090cb8570a950cbce6c`. **T21-QAC-1 PASS kỹ thuật có ghi chú** trên SHA phát hành này theo [verdict DO TV2](https://chatgpt.com/library?file_id=libfile_b2a81574aa888191a950db23c9119dd3&account_id=personal). Lượt QA độc lập vòng 2 đạt tại `c53b20fda39c3604eff403772ff39a0bacc26f8b`.
**T18** `tv3/t18-doi-chieu @ 804181421ff6d20d90cb88f35bedc5c3f9e61309` (PASS theo hồ sơ 50).

## 1. Khung báo cáo

| Chương | Nội dung | Số liệu/hình dẫn nguồn | Nguồn |
|---|---|---|---|
| 1. Giới thiệu | Bài toán, mục tiêu, tác nhân, phạm vi USD/cổ phiếu Mỹ/ETF/ETF vàng, giá đóng cửa XNYS; phân biệt hồ sơ rủi ro tự khai với rủi ro danh mục tính từ dữ liệu | H-09 Use Case | SRS T19 |
| 2. Yêu cầu và nghiệp vụ | UC-01…UC-08; quy tắc `as_of`, kỳ hiệu lực, làm tròn, trạng thái/lý do; NF-01…NF-06 | H-10 Activity ghi giao dịch | SRS T19 mục 2–6 |
| 3. Thiết kế | React/TypeScript + Vite, Nginx HTTPS, FastAPI modular monolith, PostgreSQL, engine thuần; bốn sequence | H-01…H-07 | `docs/tv2/architecture.md` (G4), ERD |
| 4. Triển khai và tính toán | Phiên–CSRF–quyền sở hữu; sổ chỉ thêm + phát lại; NAV, TWR, Volatility, Sharpe, MDD, Pearson, tỷ trọng; xử lý thiếu giá và NAV 0 | H-05, H-08; ví dụ MDD 100 → 120 → 90 ⇒ 25,00% | T21 mục 3–7; fixture `max_drawdown.json` |
| 5. Kiểm thử và đối chiếu | Playwright 14/14 × 2 lượt trên G4; T18 bốn lớp; QA độc lập; tiêu chí 13 a–f | Bảng đối chiếu Dashboard/Risk, ảnh G4 | T16-IMP-3, T18-IMP-5, T18-QAC-1 |
| 6. Kết luận và giới hạn | Đã chứng minh (UI↔API khớp, bảo mật, kiểm toàn vẹn ứng viên G5), giới hạn (dữ liệu mô phỏng 5 phiên, một tiền tệ, ≥ 20 quan sát), hướng phát triển | — | T16, T18, T20-QAC-1 |

**Phụ lục báo cáo.** (1) Hướng dẫn chạy từ gói — [hướng dẫn sử dụng](../huong-dan-su-dung.md); (2) ma trận yêu cầu–phép
kiểm–bằng chứng — [SRS, mục 7](srs-va-so-do.md); (3) 11 sơ đồ — [phụ lục sơ đồ](phu-luc-so-do-ky-thuat.md); (4) bảng nguồn
bằng chứng dưới đây; (5) log/trace đã khử bí mật; (6) [kịch bản bảo vệ](kich-ban-bao-ve.md).

## 2. Bảng nguồn bằng chứng

| Mã | Nội dung | Giá trị đã chốt | Đường dẫn/nguồn |
|---|---|---|---|
| B01 | Ứng viên G5 | `iprm-submission-71b66e0.zip`, `VERSION` `71b66e0f3cfff3e1599c7bd8665b5d219cc9d377`, SHA-256 `f835362e48e55fbd076a330325ffe58a779fe8a0331619c725e2377779eae3bd`, manifest 355/355, checksum 2/2 | [ZIP](https://chatgpt.com/library?file_id=libfile_6ee07820881081918b7dc020e61a25d2&account_id=personal), [build BLOCKED](https://chatgpt.com/library?file_id=libfile_2e448df07f748191a0b40a792cc91978&account_id=personal) |
| B02 | Playwright trên G4 | 14/14 mỗi lượt (Risk 8, Portfolio 4, Access 2), 0 fail, 0 skip; tiêu chí 13 a–f PASS | Báo cáo T16-IMP-3 (kèm `r1/`, `r2/`) |
| B03 | Dashboard G4 | 19/10 kỳ `ALL`: NAV 1.018,00 USD, TWR +1,80%, AAPL 51,08%, tiền mặt 48,92% (API `1018.00 / 1.80 / 51.08 / 48.92`); 15/10: `1003.00 / 0.30 / 50.35 / 49.65` | Ảnh `docs/tv1/hinh-anh/g4-dashboard-1910.png`, `ui-api.json` lượt chụp T19 |
| B04 | Risk G4 | 15/10: MDD 0,50%, Volatility/Sharpe — (2 quan sát); 21 mã: 20/21, ngành Chưa phân loại 4,76% | Ảnh `g4-risk-1510.png`, `g4-risk-21-ma.png` |
| B05 | T18 lượt IMPLEMENT | 104/104 phép (26/ca × 4 ca); 76/76 check engine/API; UI 4/4 ca; QĐ-9 engine trung vị **7,158995 s**, HTTP **18,586347 s** | T18-IMP-5 lượt 2, `case4-comparison.json`, `perf-*.json` |
| B06 | T18 QA độc lập S2 | 219/219 engine; 219/219 API; 63/63 ô UI (FULL 15, GAP-CHOT 17, GAP-SAU 16, RESTORE 15) + 15/15 trở lại FULL | [Hồ sơ 50 · Nghiệm thu T18](https://chatgpt.com/library?file_id=libfile_c4a8525efae481919d075784622cee14&account_id=personal); manifest `b7f93051…` |
| B07 | T18 QA độc lập S3 | GAP-CHOT `risk?period=ALL&as_of=2026-10-05` HTTP 200; 11/11 engine; 11/11 API; 18/18 ô Risk UI; kho 224 dòng (90 dòng sau 05/10); UI Volatility 15,82%/42, Sharpe 2,75, MDD —, tương quan AAPL/GLD −0,03 (43) | biên bản S3, manifest `adcd7d7c…` |
| B08 | QĐ-9 QA | engine trung vị **6,346352 s** (ngưỡng ≤ 20 s); HTTP **17,319476 s** đo riêng | T18-QAC-1 mục 12 |
| B09 | Bảo mật trên G4 | `deploy/kiem-tra-bao-mat.ps1` trên stack dựng từ **G4**: **34/34 PASS**, exit 0 (thiếu CSRF trả 403 `csrf_failed`; phiên đăng xuất 401; danh mục người khác 404) | T20-QAC-1, hồ sơ 40 |
| B09b | Hồi quy sanitizer | `frontend/e2e/sanitize-traces.test.ps1` trên commit **`303e48d`**: **86/86 PASS, 0 FAIL**, exit 0 (5 header × LF/CRLF × log rời/trace ZIP, ZIP toàn vẹn, chạy lại không đổi) | T16-IMP-4 (sửa hồi quy), `regression-log.txt` |
| B10 | T21 nguồn | `tv3/t21-tai-lieu-thuat-toan @ 326265dac9c0e3f7a8587090cb8570a950cbce6c` | DO TV3 xác nhận |
| B11 | T21-QAC-1 | PASS kỹ thuật có ghi chú trên SHA phát hành B10. Vòng 2 đạt tại `c53b20fda39c3604eff403772ff39a0bacc26f8b` | [Verdict DO TV2](https://chatgpt.com/library?file_id=libfile_b2a81574aa888191a950db23c9119dd3&account_id=personal) |

**Quy tắc dẫn số.** Số Dashboard/Risk lấy từ **đúng gói G4**; số T18 ghi rõ **IMP** hay **QA độc lập**; thời gian engine và
HTTP luôn tách riêng; mỗi số kèm `as_of` và kỳ tính khi áp dụng.

## 3. Bộ 12 slide (12 phút)

| # | Tiêu đề | Nội dung nói | Hình/số | Người | Thời lượng | Giây |
|---|---|---|---|---|---|---|
| 1 | Đề tài và phạm vi | Tên đề tài, phạm vi USD/cổ phiếu/ETF/ETF vàng, giá XNYS; ứng viên G5 làm đầu vào T19 và trạng thái chạy (B01) | Ảnh trang đăng nhập; dòng `VERSION` | TV1 | 0:00–0:45 | 45 |
| 2 | Bài toán và tác nhân | Ghi giao dịch, xem hiệu suất, biết mức rủi ro; bốn tác nhân; hai khái niệm rủi ro | H-09 Use Case rút gọn | TV1 | 0:45–1:40 | 55 |
| 3 | Luồng sử dụng chính | Đăng nhập → danh mục → nạp/mua → nắm giữ → Dashboard | Ảnh chi tiết danh mục + nắm giữ | TV1 | 1:40–2:40 | 60 |
| 4 | Dashboard trên G4 | Chốt 19/10, kỳ `ALL`: NAV 1.018,00 USD, TWR +1,80%, AAPL 51,08%, tiền mặt 48,92% | `g4-dashboard-1910.png` | TV1 | 2:40–4:00 | 80 |
| 5 | Rủi ro danh mục | Toàn cảnh + phóng to heatmap: nhãn “20 / 21 mã”, chú giải −1…1, ô “—” kèm “Thiếu mẫu”, ngành **Chưa phân loại** 4,76% | `g4-risk-1510.png`, `g4-risk-21-ma-toan-canh.png`, `g4-risk-21-ma-heatmap.png`, `g4-risk-21-ma-o-tuong-quan.png` | TV1 | 4:00–5:20 | 80 |
| 6 | Kiến trúc | React/Nginx/FastAPI/PostgreSQL; engine thuần; ERD; bốn sequence | H-01, H-03, H-04 | TV2 | 5:20–6:50 | 90 |
| 7 | Bảo mật | Argon2id, phiên SHA-256, cookie `HttpOnly`/`SameSite=Lax`, CSRF, 404 che quyền sở hữu, 403 admin, giới hạn đăng nhập | H-07, ảnh `g4-admin-chan-da-che.png` | TV2 | 6:50–7:50 | 60 |
| 8 | Kiểm thử tự động | 82/82 frontend; 14/14 × 2 lượt trên G4; tiêu chí 13 a–f | Bảng PASS + 1 ảnh | TV2 | 7:50–8:20 | 30 |
| 9 | Phép tính đối chiếu | MDD 100 → 120 → 90 ⇒ 25,00%; cùng kỳ, cùng `as_of`, engine = API = UI | H-05 + bảng 3 dòng | TV3 | 8:20–9:40 | 80 |
| 10 | Kết quả T18 bốn lớp | Khối IMP tổng hợp: **104/104 phép** đối chiếu trên **Dashboard và Risk** (26/ca × 4 ca); **76/76 phép engine ↔ API** ghi một lần; **UI 4/4 ca**. QA S2: 219/219 engine, 219/219 API, 63/63 ô UI (+15/15); QA S3: 11/11, 11/11, 18/18. **QĐ-9: ngưỡng 20 giây chỉ áp cho engine**; HTTP ghi riêng — IMP 7,158995 s / 18,586347 s; QA 6,346352 s / 17,319476 s | Bảng B05–B08 | TV3 | 9:40–11:00 | 80 |
| 11 | Giới hạn | Dữ liệu mô phỏng 5 phiên; một tiền tệ; cần ≥ 20 quan sát; không dùng giá sau `as_of` | Danh sách gạch đầu dòng | TV1 | 11:00–11:30 | 30 |
| 12 | Tổng kết | Bằng chứng G4/T18/T21, các bước chạy G5 đang chờ Docker, hướng phát triển | 3 ảnh tổng hợp | TV1 | 11:30–12:00 | 30 |

**Tổng theo người:** TV1 **6:20** (slide 1–5 và 11–12: 45+55+60+80+80+30+30 = 380 giây) · TV2 **3:00** (slide 6–8: 90+60+30 = 180 giây) · TV3 **2:40** (slide 9–10: 80+80 = 160 giây) · **tổng 720 giây = 12:00**. Slide 6 là 90 giây.
**Nguyên tắc.** Mỗi slide một ý; số trên slide trùng bảng nguồn B03–B08; ảnh là ảnh chụp từ G4 và đã rà bí mật; không đưa
cookie, CSRF, mật khẩu, khóa hay email đầy đủ lên slide.

## 4. Xuất bản

- [x] Thay toàn bộ nhãn chờ bằng số/ảnh từ G4 và T18; bộ T19 không còn nhãn chờ kiểu cũ.
- [x] Đối chiếu số trên slide 4, 5, 9, 10 với bảng nguồn B03–B08 và SRS mục 7.
- [x] Kiểm liên kết chéo: SRS ↔ phụ lục ↔ báo cáo ↔ kịch bản ↔ hướng dẫn.
- [x] Cập nhật DOCX, PPTX và PDF theo ứng viên G5.
- [x] Rà bí mật trong ảnh/log: ảnh chỉ chứa nội dung trang; log/trace đã khử bằng `sanitize-traces.ps1`.
## 5. Ảnh minh họa (chụp từ gói G4)

Năm ảnh dưới đây chụp từ stack dựng bằng chính ZIP G4 (`f73f1aef…`), viewport 1360×1000, tài khoản sinh tự động;
ảnh chỉ chứa nội dung trang, không có cookie/CSRF/mật khẩu.

| Ảnh | Nội dung | `as_of` / kỳ | Nguồn |
|---|---|---|---|
| `g4-dashboard-1910.png` | Dashboard đọc API thật: NAV 1.018,00 USD, TWR +1,80%, AAPL 51,08%, tiền mặt 48,92% (đã che email/mã tài khoản) | 19/10/2026 · `ALL` | G4, `ui-api.json` |
| `g4-risk-1510.png` | Risk: MDD 0,50%, Volatility/Sharpe — (2 quan sát), đã che định danh | 15/10/2026 · `ALL` 13–19/10 | G4 |
| `g4-risk-21-ma-toan-canh.png` | Toàn cảnh Risk 21 mã: 20/21 mã, ngành Chưa phân loại 4,76%, đã che định danh | 13/10/2026 · `ALL` | G4 + dữ liệu nạp bổ sung |
| `g4-risk-21-ma-heatmap.png` | Phóng to vùng Pearson: nhãn “Hiển thị 20 / 21 mã đang nắm giữ”, chú giải −1…1, đầu cột M01…M13 | 13/10/2026 · `ALL` | G4 |
| `g4-risk-21-ma-o-tuong-quan.png` | Phóng to ô heatmap: “—” kèm “Thiếu mẫu” | 13/10/2026 · `ALL` | G4 |
| `g4-admin-da-che.png` | Quản trị: 2 tài khoản, 30 sự kiện, trạng thái đồng bộ `success` (đã che email/tên/mã yêu cầu) | — | G4 |
| `g4-admin-chan-da-che.png` | Người dùng thường vào `/admin`: “Không có quyền truy cập” | — | G4 |

![Dashboard G4 chốt 19/10](../hinh-anh/g4-dashboard-1910.png)

![Risk G4 chốt 15/10](../hinh-anh/g4-risk-1510.png)

![Phóng to vùng Pearson 21 mã](../hinh-anh/g4-risk-21-ma-heatmap.png)

![Phóng to ô tương quan](../hinh-anh/g4-risk-21-ma-o-tuong-quan.png)

![Toàn cảnh Risk 21 mã](../hinh-anh/g4-risk-21-ma-toan-canh.png)

![Quản trị G4 đã che định danh](../hinh-anh/g4-admin-da-che.png)

![Chặn quản trị với người dùng thường](../hinh-anh/g4-admin-chan-da-che.png)
