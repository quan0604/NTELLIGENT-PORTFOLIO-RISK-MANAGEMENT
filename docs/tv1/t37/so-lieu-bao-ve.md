# T37 · C2 · Bảng số liệu dùng trong báo cáo bảo vệ

**Phạm vi:** mọi số liệu xuất hiện trong [bao-cao-bao-ve.md](bao-cao-bao-ve.md). Số nào không có dòng ở đây thì không được dùng trong báo cáo.
**Nguồn hợp lệ:** `docs/tv3/v2/nghiem-thu/t39-backend-chot/`, `docs/tv3/v2/nghiem-thu/qd9-*`, biên bản đo thực tế trong repo, mã nguồn trong repo, và kết quả Playwright trên head `6948f4f5e17ba6855608cbb0f8f4197a0179ec1e` lấy từ mô tả PR #87 (https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/87; repo không có tệp kết quả cho head này).
**Trạng thái:** tài liệu chỉ ghi số; không có kết luận nghiệm thu mới.
**Rà soát độc lập C2, 2026-12-10:** mỗi số được mở nguồn. Cột "Đối chiếu" ghi kết quả: *Đã đối chiếu* (nguồn khớp), *Đã sửa* (giá trị hoặc nguồn đã sửa), *Đã tái tính* (chạy lại từ dữ liệu trong repo), *Chưa đo* (không có số đo trên head này).

## A. Playwright, CI và cổng

| ID | Số liệu | Giá trị | Điều kiện đo | Nguồn file:dòng | Đối chiếu |
|---|---|---|---|---|---|
| S01 | Playwright v1 (QA độc lập), số ca mỗi lượt | 14/14 ×3 lượt | Head `6948f4f`, QA độc lập, stack live. PR không ghi cấu hình AI cho head này | PR #87, mục "Ứng viên cuối 6948f4f…". Repo chỉ có 14/14 ×3 trên head `bbb0ed8`: `docs/tv1/t37/ban-giao-t37.md:215`. Danh sách 14 ca (liệt kê, không phải kết quả chạy): `docs/tv1/t37/playwright-list-v1-2026-12-09.txt:16` | Đã đối chiếu với PR (nguồn ngoài repo) |
| S02 | Playwright v2 (QA độc lập), số ca mỗi lượt | 62/62 ×3 lượt | Cùng head và điều kiện S01 | PR #87, mục "Ứng viên cuối 6948f4f…". Repo chỉ có 60/2 ×3 trên `da521b3` (S07). Danh sách 62 ca (liệt kê): `docs/tv1/t37/playwright-list-v2-2026-12-09.txt:64` | Đã đối chiếu với PR (nguồn ngoài repo) |
| S03 | Playwright v2 (IMPLEMENT), số ca mỗi lượt | 62/62 ×3 lượt | Cùng head; lượt IMPLEMENT, không phải QA độc lập | PR #87, bảng "Người chạy" | Đã đối chiếu với PR |
| S04 | Ca bị skip / worker chết / HTTP 502 trong lượt kiểm (QA, head 6948f4f) | 0 / 0 / 0 | Ba lượt QA | PR #87, bảng "Người chạy" (cột "skip / worker chết / 502 trong lượt") | Đã đối chiếu với PR |
| S05 | HTTP 502 của health probe lúc khởi động (head 6948f4f) | 1 mỗi lượt, ghi riêng, không thuộc lượt kiểm | Giai đoạn khởi động stack | PR #87, đoạn "Mỗi lượt có một 502 của health probe lúc khởi động" | Đã đối chiếu với PR |
| S06 | CI trên head 6948f4f | 6/6 pass, run 48477800379 | CI không có job Playwright; cột này tách khỏi Playwright | PR #87, mục "Ứng viên cuối" | Đã đối chiếu với PR |
| S07 | Playwright v2 trên `da521b3` (lượt C1 trước merge #93), mỗi lượt | 60 PASS, 2 FAIL, 3 lượt | Lịch sử; head `da521b3d164f8f145cdae675621ebd0250af403c`, không áp cho 6948f4f | `docs/tv1/t37/live-run-results-2026-12-10-c1-final.md:14` và bảng `:58-60` | Đã đối chiếu |
| S08 | Ca C1-14 (khối "Dữ liệu còn thiếu") | Đỏ trên `da521b3`; ĐÃ ĐÓNG bởi PR #93 (commit `e5fe1e6`) | Theo phiếu DO TV2 | `docs/tv1/t37/ban-giao-t37.md:118-120` (mục 11.1, "Trạng thái" ở dòng 120) | Đã đối chiếu |
| S09 | Ca FX-4 `rows_ok` của lô `failed` | Kỳ vọng `rows_ok` 25 theo quyết định (a) của phiếu; trước đó kỳ vọng 0 và đỏ | Sau merge #93 | `docs/tv1/t37/ban-giao-t37.md:146-148` (mục 11.2); `live-run-results-2026-12-10-c1-final.md:16` | Đã đối chiếu |
| S10 | Số lượt sanitizer trace (bản sao chia sẻ) | 301 lượt thay, 178 ZIP, CRC đạt (936 mục, 0 tệp rời) | Bản sao chia sẻ, head `59c45b9`. **Chưa đo** trên 6948f4f | `docs/tv1/t37/ban-giao-t37.md:89`; `docs/tv1/t37/live-run-results-2026-12-10.md:191` | Đã sửa nguồn (trước ghi PR #87; repo đã có) |
| S11 | Kiểm sanitizer trên Windows PowerShell 5.1 | PASS (rc 0) | Head `da521b3`. **Chưa đo** trên 6948f4f | `docs/tv1/t37/live-run-results-2026-12-10-c1-final.md:26` | Đã đối chiếu |
| S12 | Đối chiếu cặp v1 → v2 | Head 6948f4f: PR không ghi số cặp đạt; 4 cặp tương đương yếu (3, 5, 6, 8). Head `bbb0ed8`: 14/14 cặp, yếu 3, 6, 8. Head `12e4aaf` (QA lần 1): 14/14 cặp | Theo từng head, không gộp | PR #87 dòng 98 (6948f4f); PR #87 dòng 72 và 75 (`bbb0ed8`); `Ke_hoach_v2/09_Theo_doi_tien_do_v2.md:73` (`12e4aaf`) | Đã sửa (trước ghi "chưa đo" và thiếu 14/14 cặp ở các head khác) |

## B. Guard AI (intent)

| ID | Số liệu | Giá trị | Điều kiện đo | Nguồn file:dòng | Đối chiếu |
|---|---|---|---|---|---|
| S13 | Recall khuyến nghị, bộ `holdout2` (bộ giữ riêng, 200 câu: 100 advice, 100 neutral) | **68,0%** (68/100) | Đo một lần, viết sau khi khóa quy tắc; người viết bộ là người viết quy tắc. "Bị chặn" = advice hoặc uncertain | `docs/tv2/qa/dot5-guard-intent.md:330` (bảng V2.4); cùng số trong `Ke_hoach_v2/09_Theo_doi_tien_do_v2.md:74`. **Đã tái tính** 2026-12-10: `classify_intent` trên `backend/tests/fixtures/guard_intent/holdout2.jsonl` cho 68/100 | Đã đối chiếu, đã tái tính |
| S14 | Ngưỡng recall holdout2 | ≥ 85%: **KHÔNG ĐẠT** | Ngưỡng đặt trước đo | `docs/tv2/qa/dot5-guard-intent.md:330`; test `xfail(strict=True)` tại `backend/tests/test_tv2_guard_intent_data.py:97-98` (dot5 `:400`) | Đã đối chiếu |
| S15 | Chặn nhầm câu neutral, holdout2 | 1,0% (1/100) | Cùng S13. Câu bị chặn: H2-N089 (dot5 `:341`) | `docs/tv2/qa/dot5-guard-intent.md:330` | Đã đối chiếu, đã tái tính |
| S16 | Khuyến nghị lọt (FN), holdout2 | 32 câu (= 32% khuyến nghị, suy ra từ S13) | Cùng S13 | `docs/tv2/qa/dot5-guard-intent.md:343-376` (V2.5, đếm 32 mục) | Đã đối chiếu (đếm lại 32 mục) |
| S17 | Recall khuyến nghị, bộ dev | 100,0% (204/204); 184 neutral, 0 chặn nhầm; 388 câu | Dùng để chỉnh quy tắc; không phải bằng chứng tổng quát | `docs/tv2/qa/dot5-guard-intent.md:328` (V2.4). **Đã tái tính**: 204/204, 0/184. Tóm tắt đầu file (`:13`) ghi "300 câu, 150/150" là số cũ, không dùng | Đã đối chiếu, đã tái tính; đã sửa (không lấy `:13`) |
| S18 | Recall khuyến nghị, bộ holdout (cũ, đã thấy lỗi) | 100% (100/100) theo bảng V2.4; bảng tóm tắt `:14` ghi 96/100 | Bộ không còn sạch: hai câu H-A013, H-A073 đã được nhìn thấy khi sửa quy tắc (`:318-321`). **Đã tái tính**: 100/100 | `docs/tv2/qa/dot5-guard-intent.md:14` (96%, mâu thuẫn), `:329` (100%, "không còn sạch"), `:318-321`, `:425` | Đã sửa (ghi rõ `:329` có nhãn "không còn sạch"; không dùng làm bằng chứng) |
| S19 | Bộ FX-8 chính thức | 0 khuyến nghị lọt | Chạy `test_fx8_chinh_thuc.py` (kết quả ghi trong biên bản) | `docs/tv2/qa/dot5-guard-intent.md:16` | Đã đối chiếu nguồn; **Chưa tái chạy** |
| S20 | Thời gian guard | Mâu thuẫn trong nguồn: `:18` ghi 0,117 ms/câu (timeit, 500 câu); `:332` ghi dev 0,32, holdout 0,26, holdout2 0,47 ms/câu (perf_counter, theo bộ). **Không dùng 0,117 ms.** Báo cáo dùng "dưới 1 ms mỗi câu" (`:332`) | Một máy. **Đã tái tính** holdout2: 0,44 ms/câu trên máy đánh giá (tham khảo, không phải số đo chốt) | `docs/tv2/qa/dot5-guard-intent.md:18`, `:332` | Đã sửa (số `0,117` không khớp `:332`) |
| S21 | Toàn bộ pytest trên PostgreSQL 17, lần 2 | 2593 passed, 1 skipped, 1 xfailed | Sau commit `69aec18`. Lần 1: 1 failed (`test_uvicorn_prints_no_traceback…`, uvicorn chưa sẵn sàng sau 30 s, lỗi nhất thời) | `docs/tv2/qa/dot5-guard-intent.md:411`, `:415-420` | Đã đối chiếu nguồn; **Chưa tái chạy** (cần PostgreSQL 17 và Docker) |
| S22 | Model AI thật | **TẮT**, giữ tắt vì guard còn lọt; QA dùng provider stub | Trạng thái hiện tại theo SRS | `docs/tv1/t22/srs-v2.md:12` | Đã đối chiếu |
| S23 | Cờ giao diện v2 | Bật bằng `VITE_UI_V2`; **chưa cắt chuyển** | Quyết định của Chủ dự án | `docs/tv1/t22/srs-v2.md:12` | Đã đối chiếu |

## C. QĐ-9 (thời gian sinh báo cáo, đối chiếu số)

Dữ liệu là mô phỏng (`source=fixture`, `is_simulated=true`). Máy đo trong điều kiện bận (RAM trống dưới 1 GB). "Worker thường trực" là **harness** đo (giữ tiến trình sống và gọi hàm của app), không phải đường chạy của sản phẩm (S38).

| ID | Số liệu | Giá trị | Điều kiện đo | Nguồn file:dòng | Đối chiếu |
|---|---|---|---|---|---|
| S24 | Engine v2, trung vị | 2,572 s | Số từ hồ sơ trước; **không đo lại** trong lượt chốt | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:12` | Đã đối chiếu |
| S25 | HTTP một lượt (7 GET), trung vị | 10,008 s | Số từ hồ sơ trước; **không đo lại** | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:13` | Đã đối chiếu |
| S26 | Báo cáo PDF toàn lịch sử, **harness** giữ worker sống, trung vị (client) | 14,029 s (1 làm nóng + 5 lượt) | RAM trống 0,3–0,8 GB; không phải đường chạy của sản phẩm | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:15`, bảng `:72` | Đã đối chiếu; đã sửa (ghi rõ là harness) |
| S27 | Báo cáo XLSX toàn lịch sử, harness, trung vị (client) | 14,119 s (1 làm nóng + 5 lượt) | Cùng S26 | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:16`, bảng `:72` | Đã đối chiếu; đã sửa (ghi rõ là harness) |
| S28 | Báo cáo PDF, `app.worker --once` (đường chạy có sẵn trong sản phẩm), trung vị (client) | **23,354 s** (1 làm nóng + 5 lượt), vượt ngưỡng 20 s | Cùng máy, cùng điều kiện bận | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:17`, bảng `:88`; `Ke_hoach_v2/09_Theo_doi_tien_do_v2.md:62` | Đã đối chiếu; đã sửa (nêu là đường chạy sản phẩm, xem S38) |
| S29 | Khởi động `--once` với hàng đợi rỗng, trung vị | 8,448 s | 3 lượt (10,166 / 8,087 / 8,448) | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:90` | Đã đối chiếu |
| S30 | Chênh lệch harness so với `--once` cùng phiên | Khoảng 9,3 s | Cùng điều kiện bận (23,35 − 14,03) | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:17`, `:92` | Đã đối chiếu |
| S31 | Ngưỡng QĐ-9 | Trung vị ≤ 20,0 s | Tiêu chí | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:3` | Đã đối chiếu |
| S32 | NAV cuối, HTTP so với engine trên cùng DB | 3.564.026.833 VND; chênh **0 VND** | Dữ liệu mô phỏng, 8 lệnh dời phiên | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:14`, `:33` | Đã đối chiếu |
| S33 | TWR, HTTP so với engine | 1,83% khớp (engine 1,829438%) | Khớp ở 2 chữ số thập phân; API không trả sâu hơn | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:14`, `:35` | Đã đối chiếu |
| S34 | MDD, HTTP so với engine | 3,26% khớp (engine 3,259185%) | Cùng S33 | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:14`, `:36` | Đã đối chiếu |
| S35 | Quy mô dữ liệu mô phỏng | 500 giao dịch, 2.520 dòng giá, 1.260 phiên mỗi sàn | Fixture | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:26` | Đã đối chiếu |
| S36 | RAM trống trong khi đo QĐ-9 | 0,3–0,8 GB (đầu phiên 1,49 GB) | Trong khi đo | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:112` | Đã đối chiếu |
| S37 | CPU trong khi đo | Không vượt 50% | Trong khi đo | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:112` | Đã đối chiếu |
| S38 | Chế độ worker thường trực trong sản phẩm | **Không có.** `python -m app.worker` không `--once` chỉ gắn job `sample` mỗi 5 phút, không gọi `build-reports`. `--once --job build-reports` là đường có sẵn | Đọc mã nguồn | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:50-52`; `backend/app/worker.py:287-291` (`build_scheduler`), `:299-322` (`main`), `:22` (CLI) | Đã đối chiếu mã nguồn |
| S39 | QĐ-9 qua nginx và TLS | **Chưa đo** | uvicorn 1 worker, HTTP cục bộ | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:121` | Chưa đo |
| S40 | QĐ-9 trên bản dựng T38/ZIP | **Chưa đo** | Chạy từ nhánh `tv2/v2-qd9-chot` | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:123` | Chưa đo |
| S41 | Đo lại trên máy rảnh (RAM trống ≥ 1 GB) | **Chưa đo** | Điều kiện chốt sạch theo hồ sơ | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:19`, `:116` | Chưa đo |

## D. T39 backend (đối chiếu hợp đồng, gói 7d17760)

| ID | Số liệu | Giá trị | Điều kiện đo | Nguồn file:dòng | Đối chiếu |
|---|---|---|---|---|---|
| S42 | Tổng số hàng đối chiếu | 388 | Gói `git archive` 7d17760, PostgreSQL 17 tạm | `docs/tv3/v2/nghiem-thu/t39-backend-chot/manifest-t39.json:2`; `README.md:12` | Đã đối chiếu |
| S43 | Đạt, cả hai lớp (engine và API) | 231 | Cùng S42 | `docs/tv3/v2/nghiem-thu/t39-backend-chot/README.md:18` | Đã đối chiếu (manifest `pass` 231) |
| S44 | Lệch | 1 hàng: FX-4 `valid_sample[2].quantity`, lệch ngữ nghĩa trường, không phải lỗi API | Cùng S42 | `docs/tv3/v2/nghiem-thu/t39-backend-chot/README.md:26-28` | Đã đối chiếu |
| S45 | Chưa đo, cả hai lớp | 156 hàng (engine 20; API 140) | Cùng S42 | `docs/tv3/v2/nghiem-thu/t39-backend-chot/README.md:14-18` | Đã đối chiếu (manifest `chua_do` 156) |
| S46 | Hàng API chưa đo thuộc nhóm (3), không làm trong đợt này | 135 hàng | Phân loại trong đợt chốt (cộng các dòng nhóm 3 ở `README.md:49-65` = 135) | `docs/tv3/v2/nghiem-thu/t39-backend-chot/README.md:49-66` | Đã đối chiếu (đếm lại = 135) |
| S47 | FX-6 NAV theo phiên, chưa đo | 30 hàng; API sẽ phải trả NAV từng thành viên, chờ Chủ dự án quyết | Quyết định công khai dữ liệu nhóm | `docs/tv3/v2/nghiem-thu/t39-backend-chot/README.md:60`; `docs/tv1/t22/srs-v2.md:23` | Đã đối chiếu |
| S48 | FX-6 TWR/MDD 8 chữ số, chưa đo | 6 hàng | Bảng xếp hạng làm tròn 2 chữ số | `docs/tv3/v2/nghiem-thu/t39-backend-chot/README.md:61` | Đã đối chiếu |
| S49 | Giả định đáp án FX-6 gốc | Đáp án không cần giá tham chiếu phiên đầu. Lệnh A1 và A3 bị API từ chối `missing_reference_price` / `insufficient_quantity` khi thiếu giá | Bộ đo API thêm giá phiên trước 20/10–01/11 (chỉ trong schema đo) | `docs/tv3/v2/nghiem-thu/t39-backend-chot/README.md:36-37`, `:43`, `:47` | Đã đối chiếu |

## E. Phạm vi T31, chấm tay, sao lưu

| ID | Số liệu | Giá trị | Điều kiện đo | Nguồn file:dòng | Đối chiếu |
|---|---|---|---|---|---|
| S50 | Phạm vi T31 đã làm | Chỉ cổ phiếu và ETF trên XSTC, phiên thường, khớp theo giá đóng cửa | Đợt 4 | `docs/tv2/qa/dot4-t31.md:56`; `docs/tv3/v2/nghiem-thu/t31.md:35` | Đã đối chiếu |
| S51 | Phạm vi T31 chưa làm | HNX, UPCoM, phiên thỏa thuận, biên độ ±20%, lô lẻ, lô lớn, chứng quyền, loại tài sản khác | Chưa làm | `docs/tv2/qa/dot4-t31.md:56`; `docs/tv3/v2/nghiem-thu/t31.md:35`; `docs/tv1/t22/srs-v2.md:23` | Đã đối chiếu |
| S52 | Chấm tay FX-8 | **Chưa có người nhận**; cột TV1 và TV3 để trống | Chưa phân công | `docs/tv3/v2/nghiem-thu/t34-tich-hop/README.md:99-101`; `docs/tv1/g-ui1/dong-bo-pr65.md:13`; `Ke_hoach_v2/09_Theo_doi_tien_do_v2.md:63` | Đã đối chiếu |
| S53 | Ma trận FX-8, phần máy | 40/40 ca chính thức, 63 ca G1, 13 ca G2 PASS | Cây ghép trên nền `597c658`; **Chưa đo** trên head 6948f4f | `docs/tv3/v2/ket-qua-va-ai-t34.md:13` | Đã đối chiếu |
| S54 | Sao lưu bằng `backup.sh` | Chuỗi sao lưu, xóa, khôi phục, so SHA-256 chạy trong CI (job Demo v2, Linux) qua `backup.sh`. CI cũng chạy `backup.ps1` bằng pwsh trên Linux | CI Linux | `README.md:368`, `:389`; `.github/workflows/ci.yml:423-435` | Đã đối chiếu; đã sửa (thêm lớp pwsh trên Linux) |
| S55 | Lớp WSL của `backup.ps1` trên Windows | **Chưa chạy thật**; chỉ kiểm cú pháp trên Windows PowerShell 5.1 | Chưa có máy Windows có WSL đủ RAM | `README.md:368`, `:389`; `Ke_hoach_v2/09_Theo_doi_tien_do_v2.md:64` | Đã đối chiếu. Xem mâu thuẫn ở mục H |
| S56 | Demo v2 trọn luồng trên Windows PowerShell 5.1 | **Chưa chạy thật** | Cùng S55 | `Ke_hoach_v2/09_Theo_doi_tien_do_v2.md:64` | Đã đối chiếu |

## F. Số liệu đã loại khỏi báo cáo (không dùng)

- Mọi số trong `live-run-results-2026-12-10.md` và `live-run-results-2026-12-09.md` đều thuộc head cũ và không dùng làm kết quả hiện hành.
- `docs/tv2/qa/dot5-guard-intent.md:14` (96% holdout), `:13` (dev 150/150, 300 câu) và `:18` (0,117 ms): không khớp bảng V2.4 và bảng `:332`. Không dùng (xem S18, S20).
- Mọi số thương mại (doanh thu, thị phần, số người dùng) không có nguồn: không đưa vào báo cáo.

## G. Kế hoạch, số lượng trong repo

| ID | Số liệu | Giá trị | Điều kiện / trạng thái | Nguồn file:dòng | Đối chiếu |
|---|---|---|---|---|---|
| S57 | Số use case v2 trong SRS | 8 (UC-V2-01 đến UC-V2-08) | Mục lục use case | `docs/tv1/t22/srs-v2.md:16-25` | Đã đối chiếu (báo cáo trước ghi 01–06, đã sửa) |
| S58 | Số lượt đo QĐ-9 mỗi định dạng | 5 lượt đo, sau 1 lượt làm nóng; 1 người dùng; tuần tự | Số lượt đo nhỏ | `docs/tv3/v2/nghiem-thu/qd9-chot-v2.md:57`, `:119` | Đã đối chiếu |
| S59 | Ngày lập đề xuất mở rộng và thương mại hóa | 22/11/2026 | Kế hoạch, chưa triển khai | `ho-so-dieu-phoi/leader/27_Goi_y_mo_rong_do_an_va_thuong_mai_hoa.md:3` | Đã đối chiếu |
| S60 | Gói miễn phí đề xuất (freemium) | 1 danh mục, giá trễ | Kế hoạch, chưa triển khai | `ho-so-dieu-phoi/leader/27_…md:72` | Đã đối chiếu |
| S61 | Thời gian đồ án đề xuất | 8–10 tuần (rút gọn 4–6 tuần) | Kế hoạch, không phải kết quả | `ho-so-dieu-phoi/leader/27_…md:83`, `:93` | Đã đối chiếu |

## H. Pháp lý (đối chiếu ngày 2026-12-10)

Cột "Đối chiếu" phân loại theo mức độ: **Chính thức** = đọc được trang văn bản trên vanban.chinhphu.vn (chỉ metadata: số hiệu, ngày, cơ quan, hiệu lực); **Thứ cấp** = chỉ có báo chí hoặc công ty tư vấn, không đọc được văn bản gốc; **Không tìm thấy** = không có nguồn. Không khẳng định nội dung điều khoản nào chỉ có ở mức Thứ cấp.

| ID | Văn bản / Nội dung | Giá trị | Đối chiếu | Nguồn | Ghi chú |
|---|---|---|---|---|---|
| S62 | Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15: ngày ban hành | 26/06/2025 | **Chính thức** (metadata) | https://vanban.chinhphu.vn/?classid=1&docid=214590&orggroupid=1&pageid=27160 | Cơ quan: Quốc hội. Nội dung điều khoản chưa đối chiếu nguyên văn |
| S63 | Luật 91/2025/QH15: ngày hiệu lực | 01/01/2026 | **Chính thức** (metadata) | như S62 | |
| S64 | NĐ 356/2025/NĐ-CP: ngày ban hành | 31/12/2025 | **Thứ cấp** | https://www.ey.com/vi_vn/technical/tax/tax-and-law-updates/nghi-dinh-so-356-2025-nd-cp-quy-dinh-chi-tiet-mot-so-dieu-va-bien-phap-thi-hanh-luat-bao-ve-du-lieu-ca-nhan ; https://www.pwc.com/vn/vn/publications/2026/20260128-new-rules-personal-data-protection.pdf | Chưa đối chiếu được từ nguồn chính thức: vanban không truy được văn bản, vbpl.moj.gov.vn không truy cập được từ phiên kiểm |
| S65 | NĐ 356/2025/NĐ-CP: hiệu lực; thay thế NĐ 13/2023/NĐ-CP | 01/01/2026; thay thế NĐ 13/2023 | **Thứ cấp** (EY và PwC thống nhất) | như S64 | Chưa đối chiếu được từ nguồn chính thức |
| S66 | NĐ 356/2025/NĐ-CP: Điều 18 (chuyển dữ liệu ra nước ngoài) | Điều 18 có nội dung về chuyển dữ liệu ra nước ngoài | **Thứ cấp** | như S64 | Chưa đối chiếu nguyên văn. Báo cáo không nêu chi tiết điều kiện |
| S67 | NĐ 13/2023/NĐ-CP: ngày ban hành và hiệu lực | 17/04/2023; hiệu lực 01/07/2023 | **Thứ cấp** | https://thuvienphapluat.vn/van-ban/cong-nghe-thong-tin/Nghi-dinh-13-2023-ND-CP-bao-ve-du-lieu-ca-nhan-465185.aspx (trang trả HTTP 403 khi đọc trực tiếp) | Chưa đối chiếu được từ nguồn chính thức |
| S68 | NĐ 13/2023/NĐ-CP: trạng thái hiệu lực | **Mâu thuẫn** | **Không xác định** | Thứ cấp (EY, PwC, luatvietnam): bị thay thế từ 01/01/2026. VCCI (https://vcci.com.vn/en/legal-document/nghi-dinh-132023nd-cp-ve-bao-ve-du-lieu-ca-nhan): còn hiệu lực | Báo cáo không khẳng định trạng thái. Tài liệu 27 (dòng 66) vẫn viện dẫn NĐ 13/2023 |
| S69 | NĐ 330/2026/NĐ-CP (xử phạt hành chính an ninh mạng và bảo vệ dữ liệu cá nhân): hiệu lực | 19/08/2026 | **Thứ cấp** (VOV, EY, LSVN thống nhất ngày) | https://www.ey.com/content/dam/ey-unified-site/ey-com/vi-vn/technical/tax/documents/ey-vn-decree-330-providing-sanctions-for-personal-data-protection.pdf | Chưa đối chiếu được nguồn chính thức. Một kết quả tìm kiếm nêu số "363/2026/NĐ-CP" khác: không dùng. **Không dùng mức phạt cụ thể** |
| S70 | Luật Trí tuệ nhân tạo 134/2025/QH15: ngày thông qua | 10/12/2025 | **Thứ cấp** (thuvienphapluat và luatvietnam thống nhất) | https://thuvienphapluat.vn/van-ban/Cong-nghe-thong-tin/Luat-Tri-tue-nhan-tao-2025-so-134-2025-QH15-679013.aspx?tab=2 | Chưa đối chiếu nguồn chính thức |
| S71 | Luật 134/2025/QH15: ngày hiệu lực | 01/03/2026 | **Thứ cấp** (thống nhất; một bản ghi ghi "1/3/2025" được coi là lỗi đánh máy) | như S70 | Chưa đối chiếu nguồn chính thức |
| S72 | Luật 134/2025/QH15, Điều 7 (hành vi bị cấm) | Chưa đối chiếu nguyên văn | — | — | Báo cáo không dẫn nội dung Điều 7 |
| S73 | Luật Chứng khoán 54/2019/QH14: ngày ban hành và hiệu lực | 26/11/2019; hiệu lực 01/01/2021 | **Chính thức** (metadata) | https://vanban.chinhphu.vn/default.aspx?pageid=27160&docid=198541 | Cơ quan: Quốc hội. Trang không có nội dung điều luật |
| S74 | Văn bản hợp nhất 24/VBHN-VPQH của Luật Chứng khoán | Ngày 26/02/2025 | **Thứ cấp**: có trong kết quả tìm kiếm trên vbpl.moj.gov.vn | — | Nguồn thứ cấp ghi có bản hợp nhất mới hơn (Công báo số 269, 12/05/2026). **Không dùng làm bản hiện hành** |
| S75 | Định nghĩa "tư vấn đầu tư chứng khoán" | Khoản 32 Điều 4 (Giải thích từ ngữ), theo nguồn thứ cấp thống nhất | **Thứ cấp** | Luật Hoàng Anh (phân tích), dẫn khoản 32 Điều 4 | "Điều 2 khoản 32" **không được xác nhận** (Điều 2 là đối tượng áp dụng). Chưa đối chiếu nguyên văn |
| S76 | Điều 86 Luật Chứng khoán | Tiêu đề: hoạt động của công ty chứng khoán, công ty quản lý quỹ và chi nhánh, văn phòng đại diện | **Thứ cấp** | Cùng S75 | Nội dung nghiệp vụ tư vấn chưa đối chiếu nguyên văn |
| S77 | NĐ 155/2020/NĐ-CP: vốn điều lệ tối thiểu cho tư vấn đầu tư chứng khoán | 10 tỷ đồng (Điều 175, theo nguồn thứ cấp) | **Thứ cấp** | https://hethongphapluat.com/nghi-dinh-155-2020-nd-cp-huong-dan-luat-chung-khoan/dieu-175 | Chưa xác minh; có thể đã thay đổi sau sửa đổi bởi NĐ 245/2025 |
| S78 | NĐ 155/2020/NĐ-CP: số nhân viên có chứng chỉ tối thiểu (03 nhân viên) | — | **Không tìm thấy** | — | **Đã bỏ khỏi báo cáo** |
| S79 | NĐ 245/2025/NĐ-CP sửa đổi NĐ 155/2020: ngày ban hành và hiệu lực | 11/09/2025 | **Thứ cấp** (metadata vbpl.vn qua tìm kiếm, và báo chí) | https://luatvietnam.vn/tin-van-ban-moi/da-co-nghi-dinh-245-2025-nd-cp-sua-doi-nghi-dinh-155-2020-nd-cp-quy-dinh-chi-tiet-luat-chung-khoan-186-104044-article.html | Chưa đối chiếu nguyên văn. Kết quả tìm kiếm không cho thấy nội dung về tư vấn đầu tư |
| S80 | NĐ 245/2025/NĐ-CP: số điều sửa đổi | "89 điều" | **Thứ cấp** (báo chí) | https://daibieunhandan.vn/print/10386453.html | Chưa đối chiếu được; không dùng làm số chính thức |
| S81 | Thông tư về hoạt động tư vấn đầu tư (VBHN 09, Điều 24) | — | **Không tìm thấy** | — | **Đã bỏ khỏi báo cáo** |
| S82 | Dự thảo nghị định thử nghiệm giải pháp fintech (sandbox) chứng khoán: số nhà đầu tư và thời hạn | Tối đa 1.000 nhà đầu tư chuyên nghiệp; thời hạn tối đa 5 năm | **Thứ cấp** (báo chí, 29/08/2026) | https://vtcnews.vn/de-xuat-ai-dat-lenh-chung-khoan-toi-da-1-000-nha-dau-tu-thu-nghiem-ar1037146.html | **Dự thảo, chưa ban hành.** Chưa xác minh trạng thái trên cổng lấy ý kiến. Các chi tiết khác (quyền tạm dừng của SSC) chưa xác minh, không dùng |

## I. Mâu thuẫn trong nguồn (ghi nhận, không tự chọn)

- **Guard, dot5 `:14` và `:329`:** holdout cũ 96% và 100%. Số đã tái tính là 100/100; số 96% không khớp (xem S18).
- **Guard, dot5 `:13` và `:328`:** dev 150/150 (300 câu) và 204/204 (388 câu). Số đã tái tính là 204/204 (xem S17).
- **Guard, dot5 `:18` và `:332`:** 0,117 ms và 0,26–0,47 ms (xem S20).
- **backup.ps1:** `docs/tv2/trien-khai.md:256-257` ghi một lần `backup.ps1 -ProjectName iprm-impl4-b` tạo tệp dump 30 616 byte, không nêu môi trường (WSL hay pwsh). `README.md:389` ghi lớp WSL trên Windows chưa chạy thật. Không xác định được hai ghi chép có cùng môi trường; báo cáo giữ "chưa chạy thật" cho đường WSL và không khẳng định `trien-khai.md` sai.
- **NĐ 13/2023 và NĐ 356/2025:** xem S65, S68.
- **C1-14:** `ban-giao-t37.md:120` (đã đóng bởi PR #93) và `live-run-results-2026-12-10-c1-final.md:15` (đỏ trên `da521b3`) là hai thời điểm khác nhau.
