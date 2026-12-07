# Theo dõi tiến độ IPRM v2

Bảng này chỉ được cập nhật bằng PR chốt riêng ở cuối mỗi đợt. Không sửa bảng trong PR của task.

**Trạng thái:** Chưa bắt đầu · Đang làm · Chờ kiểm tra · Hoàn thành · Bị chặn.

**Ngày khởi động:** chờ Chủ dự án chốt (D-V2-05).

| Task | Nội dung | Chủ | Kiểm | Tuần | Phụ thuộc | Hạng mục | Trạng thái | Minh chứng hoặc vướng mắc |
|---|---|---|---|---|---|---|---|---|
| [T22](05_Task_TV1_Giao_dien_v2.md#t22) | Đặc tả luồng và wireframe v2 | TV1 | TV3 | 2 | T23, T24 | E1–E9 | Chưa bắt đầu | |
| [T23](06_Task_TV2_Backend_v2.md#t23) | Kiến trúc, schema, hợp đồng API v2, khung `worker` và CI | TV2 | TV1 | 2 | T22, T24 | E1–E9 | Hoàn thành | [PR #38](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/38), merge `d512f52`. QAC-8 PASS trên `f1daf56`; IMP-11 đồng bộ bảng FX-5 tại `0d79bd8`. [Manifest tổng T23](../docs/tv2/t23-manifest-b0.md). |
| [T24](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t24) | Đặc tả nghiệp vụ v2, fixture FX-1…7, oracle v2 | TV3 | TV2 | 2 | T23 | E1–E8 | Hoàn thành | [PR #39](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/39), merge `6594949`. T24-QAC-5 PASS, hồ sơ 55; oracle FX-1…7 và hash PASS trên bản xuất sạch `8c83e27`. Leader chấp nhận theo LĐ-V2-08; hồ sơ DO TV3 còn nợ. |
| [T25](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t25) | Engine phí/thuế VN, quy đổi tiền tệ | TV3 | TV2 | 4 | T24 | E1, E2 | Chờ kiểm tra | QA Q6 tự tính FX-1 và FX-3 đạt trong đợt tích hợp #65. [Kiểm engine FX-1…3](../backend/tests/test_v2_engine_fx.py). |
| [T26](06_Task_TV2_Backend_v2.md#t26) | Migration sàn/tiền/tỷ giá, API đa tiền tệ | TV2 | TV1 | 4 | T25 | E1, E2 | Hoàn thành | Backend đã merge qua [PR #42](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/42), merge SHA `9de884eb872658514037e122ec27c479d7df3b0b`. [Migration và dữ liệu v1](../backend/tests/test_migration_0006_v1_data_pg.py), [API đa tiền](../backend/tests/test_portfolio_v2_pg.py), [422 khi replay thiếu tỷ giá](../backend/tests/test_missing_fx_replay_pg.py). |
| [T27](05_Task_TV1_Giao_dien_v2.md#t27) | UI đa thị trường, đa tiền tệ | TV1 | TV3 | 4 | T25, T26 | E1, E2 | Chưa bắt đầu | |
| [T28](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t28) | Ánh xạ sao kê, engine chỉ số tham chiếu | TV3 | TV2 | 6 | T25 | E3, E4 | Chờ kiểm tra | QA Q2 đạt trong đợt tích hợp #65. [Kiểm nhập sao kê FX-4](../backend/tests/test_imports_pg.py), [kiểm chỉ số tham chiếu FX-5](../backend/tests/test_benchmark_unit.py). |
| [T29](06_Task_TV2_Backend_v2.md#t29) | API nhập sao kê, chỉ số tham chiếu, theo dõi, bộ lọc | TV2 | TV1 | 6 | T28 | E3, E4, E7 | Hoàn thành | Backend đã merge qua [PR #43](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/43), merge SHA `38c8b65d46a8e0a01a71aa5795058bf83dd0e12b`. [Đối chiếu hợp đồng và runtime B2](../docs/tv2/b2-doi-chieu-hop-dong-runtime.md) ghi FX-4 25/5, nhập lại 0 dòng mới, đối chiếu FX-5, theo dõi và bộ lọc. |
| [T30](05_Task_TV1_Giao_dien_v2.md#t30) | UI nhập sao kê, theo dõi, bộ lọc, so với chỉ số | TV1 | TV3 | 6 | T28, T29 | E3, E4, E7 | Chưa bắt đầu | |
| [T31](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t31) | Khớp lệnh giấy, đánh giá cảnh báo | TV3 | TV2 | 8 | T28 | E5, E8 | Chờ kiểm tra | PR #70 triển khai và QA PASS cho XSTC phiên thường, kiểm khi khớp lệnh giấy với bước giá, biên độ ±7% và lô 100. Chưa làm HNX, UPCoM, ±20%, lô lẻ và ngoại lệ Điều 33 khoản 4–7. Chưa xác minh sửa đổi QĐ 22 sau 16/03/2026. [Hồ sơ T31](../docs/tv3/v2/nghiem-thu/t31.md). |
| [T32](06_Task_TV2_Backend_v2.md#t32) | `worker`, cảnh báo, thông báo, API giao dịch giấy | TV2 | TV1 | 8 | T31 | E5, E8 | Hoàn thành | Backend đã merge qua [PR #44](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/44), merge SHA `2c154531cafb115f42f46bad22d5408cedd34d08`. [API/lệnh giấy FX-6](../backend/tests/test_paper_fx6_pg.py), [cảnh báo FX-7 và chạy lại](../backend/tests/test_alert_fx7_pg.py). Phần theo dõi lượt worker chốt ở [PR #45](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/45), merge SHA `2136d5335bbddc52b97ec4b9395afd3426de4aea`, có [kiểm job_runs và chạy lại](../backend/tests/test_worker_job_runs_b4_pg.py). |
| [T33](05_Task_TV1_Giao_dien_v2.md#t33) | UI giao dịch giấy, xếp hạng, cảnh báo | TV1 | TV3 | 8 | T31, T32 | E5, E8 | Chưa bắt đầu | |
| [T34](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t34) | Đặc tả báo cáo, gói dữ kiện AI, G1/G2, FX-8 | TV3 | TV2 | 10 | T31 | E6, E9 | Chờ kiểm tra | PDF/XLSX đã có phân bổ theo sàn và tiền tệ, so sánh chỉ số, thuế và tiền mặt. Chờ hai người chấm tay FX-8. QA dot34 ghi nhận guard còn lọt 20/41 câu khuyến nghị mới, 0/36 câu trung tính bị chặn nhầm. AI tiếp tục dùng stub. |
| [T35](06_Task_TV2_Backend_v2.md#t35) | Dịch vụ báo cáo và dịch vụ AI | TV2 | TV1 | 10 | T34 | E6, E9 | Hoàn thành | Backend đã merge qua [PR #45](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/45), merge SHA `2136d5335bbddc52b97ec4b9395afd3426de4aea`. [PDF/XLSX và SHA-256](../backend/tests/test_reports_pg.py), [AI và hạn mức](../backend/tests/test_assistant_pg.py). [PR #46](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/46), merge SHA `4f72a2c3ab6e715a4137b09df22adef56e1d12bb`, bổ sung [minh chứng G1-GAP-01 và E1–E9](../docs/tv2/ban-giao-v2b5.md). |
| [T36](05_Task_TV1_Giao_dien_v2.md#t36) | UI báo cáo và trợ lý AI | TV1 | TV3 | 10 | T34, T35 | E6, E9 | Chưa bắt đầu | |
| [T37](05_Task_TV1_Giao_dien_v2.md#t37) | Playwright v2, hướng dẫn, hồ sơ bảo vệ | TV1 | TV3 | 12 | T38, T39 | Tất cả | Chưa bắt đầu | |
| [T38](06_Task_TV2_Backend_v2.md#t38) | Bảo mật, CI, đóng gói v2.0 | TV2 | TV1 | 12 | T37, T39 | Tất cả | Chưa bắt đầu | |
| [T39](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t39) | Đối chiếu v2, hiệu năng, đánh giá AI, tài liệu thuật toán | TV3 | TV2 | 12 | T38 | Tất cả | Đang làm | Đợt chốt #75 ghi API đạt 247, lệch 1 do ngữ nghĩa trường, chưa đo 140 trên 388 hàng. So với đợt 1b, đo thêm 5 hàng FX-4 `external_id` và 9 hàng FX-5 lý do từng chỉ số. Trong 140 hàng còn lại, 135 không áp dụng cho lớp API và 5 chờ bổ sung trường hoặc dữ liệu kiểm. Cột UI của TV1 và chấm tay FX-8 vẫn mở. [Ma trận chốt T39](../docs/tv3/v2/nghiem-thu/t39-backend-chot/README.md). |

## Cổng

| Cổng | Tuần | Task | Trạng thái |
|---|---|---|---|
| V1 · Hợp đồng và đặc tả | 2 | T22, T23, T24 | Chưa bắt đầu |
| V2 · Đa thị trường, đa tiền tệ | 4 | T25, T26, T27 | Chưa bắt đầu |
| V3 · Nhập sao kê, chỉ số, theo dõi | 6 | T28, T29, T30 | Chưa bắt đầu |
| V4 · Giao dịch giấy, cảnh báo | 8 | T31, T32, T33 | Chưa bắt đầu |
| V5 · Báo cáo, trợ lý AI | 10 | T34, T35, T36 | Chưa bắt đầu |
| V6 · Bản nộp v2.0 | 12 | T37, T38, T39 | Chưa bắt đầu |

## Nhật ký đợt V2S0

- PR #51 (V2S1A-IMP-1, không giữ kết nối pool khi băm mật khẩu lúc đăng nhập) đã merge vào `main` tại `60343686d43a4b484e78bc46a4ff409c8a407334`. Biên bản QA chéo V2S1A-QAC-1 verdict PASS tại `f3f48f269c3462f5a756861bbec5269bcc2dfe1d`, nằm ở commit [`38bfd48`](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/commit/38bfd486464538fa8c8dab5529107bcd6ca633fb) trên nhánh `tv1/qa-v2s1a`, tệp `docs/tv1/qa/V2S1A-QAC-1/BIEN_BAN.md`; chưa vào `main`.
- T25, T28, T31, T34 giữ **Chờ kiểm tra**, chờ TV3 nghiệm thu.

## Chốt phần TV2 hợp nhất · 06/12/2026

Mốc ghi nhận là main tại `266874d3a5996a4459e6918fb0f65966426f0ffb`. PR #65–#72 đã merge. CI main của #71 và #72 đều 6/6, gồm FX-0 67/67. [CI #71](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47648853305) · [CI #72](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47654704753).

| PR | Phần đã tích hợp |
|---|---|
| [#65](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/65) | Lịch union/primary, tiền mặt, thuế, TWR theo kỳ, facts pack và guard AI, seed, demo E1–E9, bảo mật, README và CI v2. |
| [#66](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/66) | MDD và TWR trên đường v2 trả thiếu dữ liệu khi chuỗi kỳ thiếu giá. |
| [#67](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/67) | Guard cấu trúc, bỏ tên mã khỏi payload nhà cung cấp, S10, calendar sai, backup.ps1 và hồ sơ T39. |
| [#68](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/68) | Phân bổ theo sàn và tiền tệ, báo cáo thêm phân bổ và so sánh chỉ số. |
| [#69](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/69) | Guard cho câu có fact, ngưỡng asset_groups, thông báo 422, bố cục PDF và hồ sơ T34. |
| [#70](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/70) | T31 trong phạm vi XSTC phiên thường và migration 0010. |
| [#71](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/71) | Số đo QĐ-9 v2 tầng engine. |
| [#72](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/72) | Số đo QĐ-9 v2 tầng HTTP và sinh PDF/XLSX. |

- **QA đợt 3–4.** Biên bản dot34 verdict PASS, 18/18 mục, 0 FAIL. C1 có một test đỏ do môi trường Windows, tái hiện ở mốc cũ `26b455d`. [Biên bản độc lập tại c0126da](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/blob/c0126da70bc5fef00ef0a2d5a0f366f985ecd303/docs/tv2/qa/dot34-qa.md).
- **QĐ-9 · Đạt có điều kiện.** Trung vị engine 2,572 s và lượt 7 GET tuần tự 10,008 s. `deploy/compose.yaml` chạy `app.worker --once` theo vòng lặp. Với chế độ này, PDF đo khoảng 17,7–23,4 s qua hai đợt, gồm trung vị 17,68 s ở #72 và 23,35 s khi máy bận ở #74. XLSX `--once` đo 17,38 s ở #72, chưa đo lại ở #74. Harness dùng worker thường trực ở #74 đo PDF 14,03 s và XLSX 14,12 s. Số đo PDF `--once` khi máy bận vượt ngưỡng 20 s. Chờ đo lại khi RAM trống ít nhất 1 GB, qua nginx/TLS và trên bản dựng T38. [Hồ sơ engine](../docs/tv3/v2/nghiem-thu/qd9-engine-v2.md) · [Hồ sơ HTTP](../docs/tv3/v2/nghiem-thu/qd9-http-v2.md) · [Hồ sơ đính chính đã merge qua #74](../docs/tv3/v2/nghiem-thu/qd9-chot-v2.md).
- **FX-8 và AI.** Chờ phân công hai người chấm tay độc lập. Giữ AI stub. Trước khi bật model thật, cần bổ sung lớp chặn khuyến nghị theo ý định và nghiệm thu lại. Bật model thật, tag v2.0 và phát hành theo lệnh Chủ dự án.
- **Kiểm Windows còn mở.** Chờ máy Windows có WSL và đủ RAM để kiểm khôi phục thật qua backup.ps1 và demo v2 trọn luồng bằng Windows PowerShell 5.1.
- **Bàn giao TV1.** Bộ chọn Sàn/Tiền tệ đã có trong [PR #50](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/50), đang chờ tích hợp. Cột UI của T39 vẫn mở. Định giá và hiệu suất hỗ trợ primary. Phân bổ, nắm giữ và rủi ro dùng union.
