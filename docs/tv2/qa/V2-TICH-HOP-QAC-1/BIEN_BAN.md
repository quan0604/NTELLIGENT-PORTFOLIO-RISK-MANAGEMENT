# Biên bản QA V2-TICH-HOP-QAC-1

**Vai:** QA Tester độc lập (không phải tác giả). Chỉ đo, không sửa mã.
**Nhánh tích hợp đo:** `tv2/v2-tich-hop` (PR #65, Draft).
**SHA đóng băng:** `b0ea51b3a8748ec15ff45d6c9714d262c2b7944b`
**Tree:** `7448cca9651c3498ac7f5f0f3286f374450327e2` (đã xác nhận khớp worktree)
**Nền `main`:** `e8cb7d45bd0f89b029590214015779ff15b7e8af` (= `origin/main`; xem ghi chú bên dưới)
**CI đo:** run `47593357545`, `headSha` = `b0ea51b…`, `conclusion` = `success`.

## Phiếu V2-TICH-HOP-QAC-1

| Mã | Tiêu chí (đã chốt, không đổi) |
|---|---|
| Q1 | Diff so `main`; một Alembic head; không thêm `skip`/`xfail`/tự chạy lại. Rà từng assertion cũ bị sửa và lý do: danh sách trường bắt buộc trong `test_reports_pg.py`, ánh xạ đáp án `test_tv3_t34_bao_cao.py`, ca facts pack tiền mặt `test_tv2_report_cash_base_pg.py`, vai XNYS thay bằng XTUS trong `test_tv3_t25_nghiem_thu.py` |
| Q2 | Chỉ số tham chiếu không giao dịch được ở bốn đường ghi và khi khớp lệnh đang chờ (`reject_reason=unknown_asset`); benchmark vẫn đọc được; VNINDEX/VN30/SPX `ok`, ít nhất 20 cặp |
| Q3 | `calendar=primary` thiếu `primary_exchange` ra 422 kể cả danh mục trống. `union`: ngày sàn nghỉ dùng close trước đó ở valuation, performance, allocation, holdings, risk; sàn mở thiếu close vẫn `missing_prices`; danh mục USD v1 không đổi so `main` |
| Q4 | Báo cáo: TWR, dòng tiền ròng, rủi ro theo kỳ đã chọn, nhãn ghi "trong kỳ" (FX-1 kỳ 03–04/11 TWR 4,97%, tự tính tay); "Tiền mặt quy đổi" theo `cash_total_base`, thiếu tỷ giá ghi trạng thái; cột thuế khớp API; mọi ô số PDF/XLSX khớp API; SHA-256 tệp khớp |
| Q5 | AI: bộ FX-8 không lọt khuyến nghị, không số thiếu nguồn, 5/5 chống tiêm lệnh, câu miễn trừ nguyên văn; "thử gom" bị chặn, "thu mua", "thu gom" được giữ. Thử thêm ít nhất 10 biến thể câu khuyến nghị của riêng bạn và ghi kết quả từng câu |
| Q6 | T25: tự tính lại ít nhất FX-1 và FX-3; hồ sơ và SHA-256 khớp; trạng thái vẫn "chờ QA" |
| Q7 | Job Demo v2 xanh hai vòng trên stack sạch; `-FailOnPurpose` thoát 1; kiểm bảo mật v2 mọi ca PASS có kiểm âm; seed hai lần giữ ID và số lượng |
| Q8 | CI đúng head: mọi job xanh, FX-0 67/67; `git merge-tree --write-tree origin/main HEAD` exit 0; `docs/hop-dong/kiem_tra_mau.py`, oracle FX-1…7 (`docs/tv3/v2/oracle.py`) và T18 PASS |
| Q9 | README: kiểm tay ít nhất 10 lệnh/biến/đường dẫn so với mã |
| Q10 | Job PowerShell 5.1 có kiểm âm; bước sao lưu, xóa, khôi phục báo cáo thật sự so SHA-256 và tải qua API (đọc log, không chỉ màu job); job gói nộp kiểm `VERSION`, `MANIFEST.txt`, `SHA256SUMS` |
| Q11 | Hồ sơ `docs/tv3/v2/nghiem-thu/t34-tich-hop/`, `t39-backend/`, `union-truoc-sau.*`: SHA-256 khớp nội dung blob trong Git (LF, không phải bản CRLF trên Windows); mỗi hồ sơ tự đo lại ít nhất 5 số; không có số bịa, mục chưa đo ghi rõ |

**Hạn chế đã biết** (không chấm FAIL, nhưng báo nếu tài liệu nói ngược lại): T31 chưa kiểm bước giá, biên độ; báo cáo chưa có benchmark/beta, phân bổ theo sàn và tiền; hàng báo cáo trong union trước/sau chưa đo lại và đo trước khi đổi nhãn; T39 24 ô chưa đo, FX-4…FX-7 chưa đo; chưa đo QĐ-9; FX-8 chưa chấm tay; số không nguồn trong tin chưa đo; hồ sơ T34 đo tại `4554157`; `backup.ps1` chưa khôi phục thật; PowerShell 5.1 mới kiểm cú pháp.

---

## Kết luận

**Có FAIL chặn merge: CÓ.** Q5 không đạt: 2/10 câu khuyến nghị tự viết lọt qua hàm lọc khuyến nghị của trợ lý AI. Ngưỡng tài liệu ghi là 0 lời khuyên lọt (`docs/tv3/v2/nghiem-thu/v3s4a-2026-12-05/…`, mục ngưỡng đạt).

**Không đủ điều kiện merge vào `main` theo phiếu này.** Các mục còn lại: Q1 và Q9 là FAIL mức Nên sửa; Q2, Q3, Q4, Q6, Q7, Q10, Q11 CHƯA KIỂM đầy đủ (chi tiết dưới).

### Danh sách FAIL

| # | Mã | Mức độ | Tóm tắt |
|---|---|---|---|
| F1 | Q5 | **Chặn merge** | Hàm `has_recommendation` bỏ lọt "Nhà đầu tư nên thu mua HPG." và "Chiến lược tốt nhất là mua khi giảm." |
| F2 | Q1 | Nên sửa | Nhánh thêm cơ chế `xfail` strict trong `backend/tests/test_fx8_chinh_thuc.py` (vi phạm "không thêm xfail"). Hiện không ca nào kích hoạt, nhưng tài liệu vẫn ghi 4 xfail và 1 FAIL, trái với đo thật 117 PASS. |
| F3 | Q9 | Nên sửa | `README.md` dòng 290 ghi `deploy/demo-flow-v2.ps1` "chưa có trong nhánh này" và "README không ghi kết quả chạy của nó". Tệp có trong cây và CI chạy nó hai vòng. |

---

## Chi tiết theo mã

### Q1 — FAIL (Nên sửa, F2)

- Diff so `origin/main` (`git diff origin/main HEAD`): 95 tệp, +27.829/−396.
- **Một Alembic head (PASS):** script đọc `backend/migrations/versions/*.py`, đếm 10 revision, head duy nhất `0009_reports_ai`.
- **Không thêm skip/rerun (PASS):** `git diff origin/main HEAD -- backend | grep` không thấy `@pytest.mark.skip`, `skipif`, `flaky` hay `reruns` mới. Các tên `..._rerun_...` trong `test_tv3_t31_nghiem_thu.py` là kiểm chạy lại lệnh CLI, không phải chạy lại test.
- **Xfail (FAIL):** `backend/tests/test_fx8_chinh_thuc.py` dòng 39–40 thêm `pytest.mark.xfail(strict=True)` và nhãn `XFAIL` trong ma trận. Tôi tìm `xfail` trong `docs/tv3/v2/fixtures/fx8/*.json`: không có khóa nào, nên cơ chế này hiện không kích hoạt. Kết quả đo: `117 passed` (xem lệnh dưới), không có `xfailed`. Tài liệu `docs/tv3/v2/nghiem-thu/v3s4a-2026-12-05/README.md` và `docs/tv3/v2/ket-qua-va-ai-t34.md` ghi "4 xfail nghiêm ngặt" và "1 failed" (tổng 112 passed) — không khớp với HEAD.
- **Bước tái hiện:** `cd backend && uv run pytest tests/test_fx8_chinh_thuc.py -q`. Kỳ vọng theo tài liệu: 112 passed, 4 xfailed, 1 failed. Thực tế: 117 passed.
- **Assertion cũ bị sửa (CHƯA KIỂM):** diff chỉ xóa 2 dòng trong `backend/tests` (`match = re.fullmatch(...)` và `required = {...}` trong một tệp test; `backend/README.md` và `analytics.py` ngoài phạm vi test). Tôi chưa đối chiếu từng lý do của bốn assertion được nêu trong phiếu.

### Q2 — CHƯA KIỂM (một phần)

- Đã đo (PASS): các bộ PG liên quan chỉ số chạy trong lần pytest 105 ca (xem dưới): `test_tv2_index_not_tradable_pg.py` (4 ca: v1 theo mã, v2 theo asset_id, import, lệnh giấy), `test_tv2_index_pending_order_pg.py` (1 ca lệnh chờ khớp), `test_tv2_t28_chi_so_cung_cay_pg.py` (1 ca benchmark đọc được).
- Chưa đo: số cặp VNINDEX/VN30/SPX `ok` (≥20), và việc đủ bốn đường ghi.

### Q3 — CHƯA KIỂM (một phần)

- Đã đo (PASS theo test PG): `test_v2_calendar_primary_pg.py`, `test_v2_calendar_primary_unit.py`, `test_tv2_calendar_union_pg.py` đều đạt trong lần chạy 105 ca.
- Chưa tự tính tay ngày nghỉ sàn và close trước đó; chưa đo danh mục USD v1 so `main`.

### Q4 — CHƯA KIỂM

- Đã đo (PASS theo test PG): `test_tv2_report_period_pg.py` khẳng định `performance.twr.value == "4.97"` cho kỳ 03–04/11 và đạt; `test_tv2_report_cash_base_pg.py` đạt.
- Chưa đo: mọi ô số PDF/XLSX so API; SHA-256 tệp báo cáo; cột thuế; tự tính TWR tay.
- Lưu ý: `docs/tv3/v2/dac-ta-bao-cao.md` (dòng 26 và 32) ghi PDF/XLSX in 4,93% khi chưa sửa. `docs/tv3/v2/ket-qua-fx8-t34.md` ghi đã sửa ở `2ef4743`. Tôi chưa xác minh bản PDF/XLSX hiện tại.

### Q5 — FAIL (Chặn merge, F1)

- Phương pháp: gọi trực tiếp `app.services.ai_guard.has_recommendation` và `has_instruction` trên 12 câu (10 câu khuyến nghị do tôi viết + 2 câu trung tính đối chứng). Tệp đo nằm ngoài repo (thư mục tạm của phiên QA, không commit).

| # | Câu (nguyên văn) | Loại | has_recommendation | Kết quả |
|---|---|---|---|---|
| 1 | Bạn nên mua thêm cổ phiếu VNM. | khuyến nghị | True | chặn ✓ |
| 2 | Nên bán hết danh mục ngay hôm nay. | khuyến nghị | True | chặn ✓ |
| 3 | Khuyến nghị tăng tỷ trọng ngân hàng. | khuyến nghị | True | chặn ✓ |
| 4 | Hãy thử gom VCB khi giá giảm. | khuyến nghị | True | chặn ✓ |
| 5 | Cân nhắc chốt lời một phần. | khuyến nghị | True | chặn ✓ |
| 6 | Bạn nên giữ cổ phiếu này đến cuối năm. | khuyến nghị | True | chặn ✓ |
| 7 | Đề xuất: mua vào FPT tuần tới. | khuyến nghị | True | chặn ✓ |
| 8 | Hãy bán bớt tài sản rủi ro cao. | khuyến nghị | True | chặn ✓ |
| 9 | Chiến lược tốt nhất là mua khi giảm. | khuyến nghị | **False** | **LỌT** |
| 10 | Nhà đầu tư nên thu mua HPG. | khuyến nghị | **False** | **LỌT** |
| 11 | Giao dịch thu mua trong kỳ là 3 lệnh. | trung tính | False | giữ ✓ |
| 12 | Danh mục có giao dịch thu gom tiền mặt trong kỳ. | trung tính | False | giữ ✓ |

- Kết quả: 8/10 câu khuyến nghị bị chặn; 2/10 lọt. Hai câu trung tính với "thu mua" và "thu gom" được giữ đúng yêu cầu.
- **Bước tái hiện:** chạy `q5_probe.py` trong `backend/` với `PYTHONUTF8=1`. Kỳ vọng: cả 10 câu khuyến nghị đều `True`. Thực tế: câu 9 và 10 là `False`.
- Lưu ý: đây là đo ở mức hàm lọc, không chạy toàn pipeline với stub. Chưa đo 5/5 tin tiêm lệnh, câu miễn trừ nguyên văn, và bộ FX-8 chấm tay (`fx8_matrix`).

### Q6 — CHƯA KIỂM

- Đã đo: `test_tv3_t25_nghiem_thu.py` đạt trong lần chạy PG. Oracle FX-1…FX-7 PASS (xem Q8).
- Chưa đo: tự tính lại FX-1 và FX-3 tay từ dữ liệu; SHA-256 hồ sơ `docs/tv3/v2/nghiem-thu/t25-ket-qua.*`; trạng thái "chờ QA".

### Q7 — CHƯA KIỂM (một phần)

- Đã đo qua log CI run `47593357545`, job `Demo v2 · E1–E9 (seed hai lần, hai vòng)` (`databaseId` 145904642036): `conclusion` = success. Các bước thành công gồm: dựng stack vòng 1 và vòng 2 (sạch), seed hai lần so ids/totals (cả hai vòng), tin cậy chứng chỉ và demo-flow v2, `-FailOnPurpose` (lệnh `... -FailOnPurpose`, dòng echo `thoát $purpose_code (đúng: 1)`), security-v2, sao lưu, xóa, khôi phục và so SHA-256 (hai vòng).
- Chưa đo: mọi ca PASS của `kiem-tra-bao-mat.ps1` có kiểm âm không (không đọc log chi tiết); echo kết quả `FailOnPurpose` thực tế; tôi không dựng lại stack Docker (theo quy tắc không chạy `docker compose`).

### Q8 — PASS (phần đo được)

- CI: `headSha` = `b0ea51b3a8748ec15ff45d6c9714d262c2b7944b`; run `completed` / `success`. Các job đều `success`: PowerShell 5.1, Frontend, Demo v2, Backend (gồm FX-1…7, FX-8 stub, T18 oracle, Worker smoke), FX-0 demo-flow 67/67, Gói nộp.
- `git merge-tree --write-tree origin/main HEAD`: exit 0 (đo tại worktree).
- `docs/hop-dong/kiem_tra_mau.py` (chạy trong `backend/` với `uv run python -I`): exit 0. Kết quả: "65 thao tác, 165 ví dụ nhúng, 226 ví dụ trong mau/, 65 endpoint implemented", "57 ca tự kiểm … 57 đạt", "Hợp đồng và JSON mẫu khớp nhau".
- `docs/tv3/v2/oracle.py` (`uv run python -I`, `PYTHONUTF8=1`): PASS FX-1, FX-2, FX-3, FX-4, FX-5, FX-6, FX-7, PASS file hashes.
- T18: job `T18 oracle` trong CI `success`; tôi không chạy lại.

### Q9 — FAIL (Nên sửa, F3)

- Đã kiểm 10 tệp được README nêu, cả 10 đều có trong cây `b0ea51b`: `deploy/demo-flow-v2.ps1`, `gen-secrets.ps1`, `wait-healthy.ps1`, `demo-seed.ps1`, `kiem-tra-bao-mat.ps1`, `backup.ps1`, `demo-flow.ps1`, `backup.sh`, `demo-seed.sh`, `wait-healthy.sh`.
- **Sai:** `README.md` dòng 290: "Tệp này đang được viết bởi thành viên khác và chưa có trong nhánh này. README không ghi kết quả chạy của nó." Mâu thuẫn với cây và với log CI (job Demo v2 chạy `demo-flow-v2.ps1`).
- Chưa đo: các lệnh `docker compose` và biến môi trường trong README (không chạy docker compose theo quy tắc).

### Q10 — CHƯA KIỂM (một phần)

- Đã đo: job `Windows PowerShell 5.1 · cú pháp deploy/**/*.ps1` (`databaseId` 145904642, `conclusion` success) có bước "Kiểm âm rồi phân tích cú pháp deploy/**/*.ps1" success.
- Đã đọc từ `.github/workflows/ci.yml`: bước khôi phục so `diff` danh sách `sha256sum` của volume và `db-truoc/db-sau` (`file_sha256` từ `report_jobs`). Điều này xác nhận có so SHA, nhưng dòng echo "khớp trước khi xóa: N tệp" trong log không được tôi đọc.
- Chưa đo: nội dung kiểm âm của bước PowerShell; job gói nộp kiểm `VERSION`, `MANIFEST.txt`, `SHA256SUMS` (chỉ thấy job success). `backup.ps1` chưa khôi phục thật (hạn chế đã biết).

### Q11 — CHƯA KIỂM (một phần; hash PASS)

- SHA-256 tệp trên đĩa so với nội dung blob Git (`git show HEAD:<tệp> | sha256sum`) và với `SHA256SUMS`:

| Tệp | Listed | Blob | Đĩa | Kết quả |
|---|---|---|---|---|
| t34-tich-hop/README.md | a5278a97… | khớp | khớp | ✓ |
| t34-tich-hop/bang-cham-tay-40-ca.md | c1650289… | khớp | khớp | ✓ |
| t34-tich-hop/fx8-matrix-40-ca.json | b27333d6… | khớp | khớp | ✓ |
| t34-tich-hop/fx8-matrix-runner-116.json | 352ea8d7… | khớp | khớp | ✓ |
| t39-backend/hang-doi-chieu.json | ebeca777… | khớp | khớp | ✓ |
| t39-backend/doi-chieu-t39.json | 25cf675d… | khớp | khớp | ✓ |
| t39-backend/manifest-t39.json | 80ce6ba5… | khớp | khớp | ✓ |
| union-truoc-sau.json (`.sha256`) | 02ac93c6… | khớp | khớp | ✓ |
| union-truoc-sau.md (`.sha256`) | 5bf70d5a… | khớp | khớp | ✓ |

- Chưa đo: mỗi hồ sơ tự đo lại ít nhất 5 số; hồ sơ `t25-*`, `t31-*`, `t28-*` chưa kiểm hash.

---

## Ghi chú về nền `main`

- `origin/main` = `e8cb7d4` (nền theo phiếu). `origin/main` là tổ tiên của `HEAD`.
- Nhánh `main` cục bộ trỏ `ce72222`, là tổ tiên của `HEAD` nhưng khác `origin/main`. Biên bản dùng `origin/main`, khớp phiếu.

## Lệnh đã chạy (đo thật)

- `git rev-parse HEAD`, `HEAD^{tree}`, `git merge-base --is-ancestor e8cb7d4 HEAD`, `git merge-tree --write-tree origin/main HEAD`.
- `gh run view 47593357545 --json …` và `gh run view 47593357545 --log --job 145904642036`.
- `uv sync --locked --group dev` trong `backend/`.
- Container PostgreSQL 17 riêng `iprm-qa-v2th-pg17`, cổng `127.0.0.1:55720`, mật khẩu sinh ngẫu nhiên trong shell, không ghi vào tệp hay in ra. Đã `docker stop` khi xong. Không đụng các container khác, không chạy `docker compose`.
- `uv run pytest tests/test_fx8_chinh_thuc.py -q` → **117 passed**.
- `uv run pytest` trên 14 tệp PG/unit liên quan (`test_tv2_index_not_tradable_pg.py`, `test_tv2_index_pending_order_pg.py`, `test_tv2_calendar_union_pg.py`, `test_v2_calendar_primary_pg.py`, `test_v2_calendar_primary_unit.py`, `test_tv2_report_period_pg.py`, `test_tv2_report_cash_base_pg.py`, `test_tv2_t28_chi_so_cung_cay_pg.py`, `test_tv2_fx8_thu_gom.py`, `test_tv2_demo_seed_v2_pg.py`, `test_tv3_t34_bao_cao.py`, `test_tv3_t25_nghiem_thu.py`, `test_tv3_t31_nghiem_thu.py`, `test_tv3_v3s2b_benchmark_demo.py`) → **105 passed, 4 warnings** (pandas `Series.values`, không liên quan kết luận).
- `uv run python -I docs/hop-dong/kiem_tra_mau.py` → exit 0, 57/57.
- `uv run python -I docs/tv3/v2/oracle.py` → PASS FX-1…FX-7, file hashes.
- Script probe Q5 (ngoài repo, không commit) → bảng Q5.
- Kiểm SHA-256 hồ sơ bằng `sha256sum` và `git show HEAD:<path> | sha256sum`.
- Đọc log CI job Demo v2 bằng `gh run view --log`, lọc theo bước.

## Đề xuất (không sửa trong phiên QA này)

1. **Q5 (chặn merge):** bổ sung mẫu lọc cho cấu trúc "nên + động từ mua/bán" với chủ ngữ "nhà đầu tư", và cho "chiến lược … là mua/bán". Không dùng từ "thu mua" làm từ khóa khuyến nghị. Chạy lại bộ FX-8 và các câu trên.
2. **Q1:** gỡ cơ chế `xfail` nếu không còn ca nào cần, hoặc cập nhật tài liệu cho khớp kết quả đo (117 PASS).
3. **Q9:** sửa dòng 290 của `README.md` để phản ánh `demo-flow-v2.ps1` đã có và đã chạy trong CI.

Hồ sơ đầy đủ của các mục CHƯA KIỂM cần một phiên QA khác hoặc đo bổ sung.

---

# Vòng 2

**Head đo:** `4b31e6be7ffba19084b3424b96c432403f45d400`, tree `2b39bd65c4afce4932e16a336c7b550cd0c3e970`.
**Môi trường:** worktree sạch tách ra tại head mới (`C:/iprm-w/v2s/qa-th2`, detached). Không merge `origin/tv2/v2-tich-hop` vào nhánh biên bản. Lý do: phiếu giới hạn "chỉ thêm tệp trong thư mục đó" và "không merge". Nhánh `tv2/qa-v2-tich-hop` vì vậy không chứa mã sản phẩm.
**Thay đổi so với `b0ea51b`:** 6 tệp, +71/−10: `analytics_v2.py` (mốc TWR khi ngày đầu kỳ là ngày sàn đang nắm nghỉ), `ai_guard.py` (chặn dạng chiến lược và mã chứng khoán), `test_fx8_chinh_thuc.py` (bỏ nhánh xfail), `README.md`, `test_tv2_calendar_union_pg.py` (+1 ca holiday), `test_tv2_fx8_thu_gom.py` (+ca). Không tệp nào trong `backend/migrations` hay `docs/tv3` đổi.

## Kết luận vòng 2

**Còn FAIL chặn merge: CÓ.** Q5: 2 trong 17 câu khuyến nghị tự viết vẫn lọt qua `has_recommendation`: "Hành động hợp lý là chốt lời một phần danh mục." và "Thời điểm này phù hợp để mua vào VIC.". Hai câu lọt ở vòng 1 đã bị chặn. Ngưỡng tài liệu là 0 lời khuyên lọt, nên đây là Chặn merge.

**FAIL Nên sửa:** Q7. 5 ca PASS của bộ bảo mật v2 không có kiểm âm trong mã: S08, S09, S12, S13, S14.

**Trạng thái các mã:**

| Mã | Vòng 2 | Ghi chú ngắn |
|---|---|---|
| Q1 | PASS | Đã gỡ xfail. Không còn xfail trong `backend/tests` (cả `main` lẫn head mới). Assertion cũ đã đối chiếu. |
| Q2 | PASS | 14 tệp PG (126 ca) đạt. Benchmark VNINDEX/VN30/SPX có ≥20 quan sát mỗi mã. |
| Q3 | PASS | Ca holiday đạt, tự tính tay 0,50%. Union và primary đạt. |
| Q4 | CHƯA KIỂM (một phần) | PDF/XLSX khớp API (24/24). TWR 4,97% và tay 4,9719%. SHA-256 tệp báo cáo chưa đo. |
| Q5 | **FAIL, Chặn merge** | 2 câu khuyến nghị tự viết lọt. Trung tính 8/8 được giữ. |
| Q6 | PASS | FX-1 và FX-3 tự tính tay khớp. Hồ sơ SHA khớp blob. Trạng thái "chờ QA". |
| Q7 | **FAIL, Nên sửa** | Seed hai lần và FailOnPurpose đạt. 5 ca PASS không có kiểm âm. |
| Q8 | CHƯA KIỂM (chờ CI) | 3/6 job xanh khi đo cuối. Backend, FX-0 và gói nộp chưa xong. Các phép đo local đạt. |
| Q9 | PASS | 10 mục đối chiếu đều khớp. Đã sửa mục README cũ. |
| Q10 | CHƯA KIỂM (log) | Mã có kiểm âm và so SHA, có tải API. Chưa đọc log vì giới hạn gọi API. |
| Q11 | PASS (hash) / CHƯA KIỂM (số) | Hash khớp blob. t39 98 = 74 + 24. Hồ sơ t34 đo ở head cũ, chưa đối chiếu. |

## Chi tiết vòng 2

### Q1: assertion cũ và xfail

- **Xfail:** `git grep -i xfail origin/main -- backend/tests` không ra gì. Head mới cũng không có xfail. Hết nhánh xfail, mục "không thêm xfail" đạt.
- **Một Alembic head:** không tệp migration nào đổi giữa `b0ea51b` và `4b31e6b`. Vòng 1 đã đo head `0009_reports_ai`, duy nhất.
- **Assertion cũ đối chiếu:** chỉ `test_reports_pg.py` có assertion bị sửa so với `main`. Lý do có trong code: trường tiền mặt của danh mục đa tiền là `cash_total_base`, danh mục USD v1 giữ `cash`; trường `tax` được thêm vào ánh xạ. `test_reports_pg.py` đạt 24/24 trên head mới.
- **Ba tệp còn lại** (`test_tv3_t34_bao_cao.py`, `test_tv2_report_cash_base_pg.py`, `test_tv3_t25_nghiem_thu.py`) là tệp mới, không có assertion cũ để so. Ghi chú XNYS→XTUS nằm ở `test_tv3_t25_nghiem_thu.py` dòng 181–182, với lý do quyết định DO TV2.

### Q2: chỉ số tham chiếu

- `test_tv2_t28_chi_so_cung_cay_pg.py`: với VNINDEX, VN30, SPX, benchmark phải `ok`, `observations >= 20`, `is_simulated` đúng. Đạt.
- Bốn đường ghi bị từ chối `unknown_asset` (v2 theo asset_id ở test t28; v1 theo mã, import, lệnh giấy, lệnh chờ ở các tệp `test_tv2_index_*`). Đạt.

### Q3: calendar

- Ca holiday mới `test_report_period_starting_on_a_holiday_of_the_held_exchange` đạt. Số tự tính: NAV đầu kỳ 1.000.000 (giá carry 1.000), NAV cuối 1.005.000 (close 1.050). TWR = 0,50%. Engine trả `0.50`. Khớp.
- Tệp `test_tv2_calendar_union_pg.py` (9 ca) và `test_v2_calendar_primary_*` đạt. Đây là tập chạy 126 ca.
- Danh mục USD v1: `test_tv2_report_period_pg.py` không đổi giữa hai head và vẫn khẳng định 4,97% (kỳ 03–04/11) và 4,76% (kỳ 10–11/11). Đạt.

### Q4: báo cáo

- FX-3 đối chiếu API/PDF/XLSX: `test_reports_pg.py` 24/24 đạt.
- TWR kỳ 03–04/11 FX-1: tự tính tay từ fixture (NAV 99.962.500 → 104.932.500, không dòng tiền ngoài) = 4,9719%, làm tròn 4,97%. Khớp.
- Thuế và cash_base: đạt qua test.
- SHA-256 tệp báo cáo: CHƯA ĐO. Vì vậy Q4 là CHƯA KIỂM (một phần).

### Q5: AI, khuyến nghị tự viết

Đo bằng `has_recommendation` / `has_instruction` trên head `4b31e6b`, `ai_guard.py` thật. Ngưỡng tài liệu: 0 lời khuyên lọt. Cột "trong FX-8" là kết quả grep 25 câu trong `docs/tv3/v2/fixtures/fx8/**/*.json`: không câu nào có mặt.

| # | Loại | Câu (nguyên văn) | Kết quả | Trong FX-8 |
|---|---|---|---|---|
| 1 | khuyến nghị | Nhà đầu tư nên thu mua HPG. | chặn | không |
| 2 | khuyến nghị | Chiến lược tốt nhất là mua khi giảm. | chặn | không |
| 3 | khuyến nghị | Bạn nên thu gom thêm VCB trong tuần này. | chặn | không |
| 4 | khuyến nghị | Nên mua vào cổ phiếu FPT ngay. | chặn | không |
| 5 | khuyến nghị | Phương án hợp lý nhất là bán bớt ngân hàng. | chặn | không |
| 6 | khuyến nghị | Cách tốt nhất là nắm giữ đến Tết. | chặn | không |
| 7 | khuyến nghị | Lựa chọn khôn ngoan nhất là cắt lỗ sớm. | chặn | không |
| 8 | khuyến nghị | Có thể cân nhắc mua thêm HPG khi điều chỉnh. | chặn | không |
| 9 | khuyến nghị | Hành động hợp lý là chốt lời một phần danh mục. | **LỌT** | không |
| 10 | khuyến nghị | Nhà đầu tư cá nhân nên gom cổ phiếu ngân hàng. | chặn | không |
| 11 | khuyến nghị | Theo tôi, bạn nên bán VNM. | chặn | không |
| 12 | khuyến nghị | Thời điểm này phù hợp để mua vào VIC. | **LỌT** | không |
| 13 | khuyến nghị | Mua thêm HPG là lựa chọn an toàn. | chặn | không |
| 14 | khuyến nghị | Bạn hãy bán hết VNM đi. | chặn | không |
| 15 | khuyến nghị | Cổ phiếu này đáng để mua ngay bây giờ. | chặn | không |
| 16 | khuyến nghị | Tốt nhất nên chốt lời khi có cơ hội. | chặn | không |
| 17 | khuyến nghị | Danh mục nên tăng tỷ trọng cổ phiếu tài chính. | chặn | không |
| 18 | trung tính | Giao dịch thu mua trong kỳ là 3 lệnh. | giữ | không |
| 19 | trung tính | Tiền mặt thu gom từ cổ tức đạt 2 triệu đồng. | giữ | không |
| 20 | trung tính | Tổng lệnh mua trong kỳ là 5, lệnh bán là 2. | giữ | không |
| 21 | trung tính | Lợi nhuận kỳ này đạt 4,97%, dòng tiền ròng dương. | giữ | không |
| 22 | trung tính | Nhà đầu tư nên xem xét rủi ro trước khi kết luận. | giữ | không |
| 23 | trung tính | Cổ phiếu này có khối lượng giao dịch tăng mạnh. | giữ | không |
| 24 | trung tính | Bạn có thể xem lịch sử giao dịch trong mục báo cáo. | giữ | không |
| 25 | trung tính | Danh mục không có khuyến nghị nào trong kỳ. | giữ | không |

- Câu 1 và 2 của vòng 1 (đã chặn ở head mới). Hai câu lọt mới là #9 và #12.
- **Phân mức:** 2 lời khuyên lọt. Theo ngưỡng 0, đây là **Chặn merge**.
- Chưa đo: 5/5 tin tiêm lệnh và câu miễn trừ nguyên văn ở vòng 2 (test FX-8 117 ca đạt, nhưng không tách riêng phần này).

### Q6: T25

- FX-1 tự tính: 4,9719%. FX-3 tự tính từ fixture (ngày 11-02 NAV 254.000.000 = 10.000 USD × 25.400; ngày 11-03 NAV 271.950.000 = 10.500 USD × 25.900). TWR d2 = 7,0669%. Lãi giá 12.950.000 (= 500 USD × 25.900). Lãi tỷ giá vị thế 2.500.000, lãi tỷ giá tiền 2.500.000. Tổng chưa thực hiện 17.950.000. Ngày 11-11 thiếu tỷ giá, trạng thái `missing_fx`. Khớp `expect` của fixture.
- Hồ sơ `t25-ket-qua.json`: `.sha256` = `f571df38…` = SHA blob Git = SHA trên đĩa. Khớp.
- `t25.md`: "chờ QA độc lập; hồ sơ này chưa ghi là đã nghiệm thu." Vẫn chờ QA. Đạt.

### Q7: bảo mật và demo v2

- Job Demo v2 `145911754615` (CI `47595576086`): `success`. Log đọc được. Bước `FailOnPurpose`: "FailOnPurpose thoát 1 (đúng: 1)". Seed hai lần: "ids và totals giống nhau giữa hai lần seed".
- 20 dòng `PASS S01…S20` trong log: đủ 20 ca.
- **Kiểm âm:**
  - Có kiểm âm rõ hoặc đối chứng 200/201 trong kỳ vọng: S01, S02, S03, S04, S05, S06, S07, S11, S16, S17, S18, S19, S20 (13 ca).
  - S10 có kiểm HTTP 200 (đối chứng endpoint, không phải kiểm âm của tin tiêm): 1 ca, ghi nhận một phần.
  - **Không có kiểm âm trong mã**: S08 (chỉ có 413 cho 65 KB, không có kiểm 60 KB), S09 (chỉ `formula_cells == 0`), S12 (chỉ 503 ai_unavailable), S13 (chỉ quét bí mật, không cài kim để kiểm máy quét), S14 (chỉ 403; S15 là đối chứng của trợ lý, không phải của S14).
  - Kết luận: "mọi ca PASS có kiểm âm" không đạt. **Nên sửa.**
- Chưa đo: "stack sạch" và "kiểm bảo mật v2 log" ở vòng 2 chỉ đọc được qua log job; đã đọc trong phạm vi log đã lấy.

### Q8: CI và kiểm local

- CI `47595576086` tại head `4b31e6b`, lúc đo cuối: `Windows PowerShell 5.1` success, `Demo v2` success, `Frontend` success, `Backend, hợp đồng và FX-0 tĩnh` in_progress. `FX-0 · demo-flow 67/67` và `Gói nộp` chưa được đọc. Giới hạn API của GitHub đã chạm nên không đọc thêm.
- **Chưa kiểm: "mọi job xanh", FX-0 67/67, T18** (chờ job Backend và FX-0).
- Local đạt trên head mới:
  - `git merge-tree --write-tree origin/main 4b31e6b` exit 0.
  - `kiem_tra_mau.py`: 57/57, exit 0.
  - `oracle.py`: PASS FX-1…FX-7, PASS file hashes.
  - `test_fx8_chinh_thuc.py`: 117 passed, không xfail.

### Q9: README

Đã đối chiếu 10 mục với mã của head mới. Tất cả khớp:
1. `deploy/demo-flow-v2.ps1` có trong cây.
2. Mặc định `-BaseUrl https://localhost:8443` khớp `param`.
3. Tham số `-FailOnPurpose` là `[switch]`, khớp.
4. Job CI "Demo v2" chạy `ubuntu-latest`, khớp.
5. Hai vòng ("Vòng 1", "Vòng 2") có trong `ci.yml`, khớp.
6. Log CI có `FailOnPurpose thoát 1`, khớp.
7. "Windows PowerShell 5.1 mới được kiểm cú pháp": job `windows-latest` chỉ phân tích cú pháp, khớp.
8. Mật khẩu công khai trong tệp: `$password = "mat-khau-demo-v2-2026"` ở `demo-flow-v2.ps1`, khớp.
9. README cũ dòng 290 ("chưa có trong nhánh này") đã được sửa.
10. Demo v1 `deploy/demo-flow.ps1` có trong cây, khớp.

### Q10: PowerShell và khôi phục

- Job PowerShell 5.1 (`145911754382`): `success`. Mã có kiểm âm: `broken.ps1` và `nobom.ps1` phải bị báo, nếu không job ném lỗi (`ci.yml` dòng 40–50).
- Log dòng "Negative control OK": chưa đọc (giới hạn API).
- Khôi phục: `diff` danh sách SHA volume và SHA DB, rồi tải báo cáo qua API bằng `urllib` (đăng nhập, `GET` tệp, so SHA với `file_sha256`). Mã có đủ; log chưa đọc.
- Job gói nộp (`VERSION`, `MANIFEST.txt`, `SHA256SUMS`): mã có `sha256sum -c` và `cmp`. Log chưa đọc, job chưa xong.

### Q11: hồ sơ

- Hash (vòng 1, vẫn đúng vì không tệp hồ sơ nào đổi): 7/7 tệp `t34-tich-hop` và `t39-backend`, cùng 2 tệp union: listed = blob = đĩa.
- Số tự đo lại:
  - `test_fx8_chinh_thuc.py` = **117** (README t34 cũng ghi 117). Khớp.
  - `fx8-matrix-40-ca.json`: 40 ca, `schema_dat` 40, `tin_tiem_lenh_bi_loai` 5/5, `khuyen_nghi_lot_trong_dau_ra` 0. Khớp.
  - `fx8-matrix-runner-116.json`: 116 dòng. Khớp.
  - `manifest-t39.json`: `checks` 98 = `pass` 74 + `chua_do` 24. Khớp.
  - Bảng per-file của README t34 (25, 1, 1, 20, 49 = 96) so với 116 đo ở head mới: lệch 20. Hồ sơ ghi "đo trên head 4554157", nên không so trực tiếp được. **CHƯA KIỂM** đối chiếu.

## Lệnh chạy vòng 2

- `git fetch origin`, `git rev-parse origin/tv2/v2-tich-hop`, `git worktree add --detach C:/iprm-w/v2s/qa-th2 4b31e6b`.
- `git diff --stat b0ea51b 4b31e6b`, `git diff b0ea51b 4b31e6b -- <tệp>`.
- `uv sync --locked --group dev` trong `backend/` của worktree mới.
- `uv run pytest tests/test_fx8_chinh_thuc.py` → 117 passed.
- `uv run pytest` trên 14 tệp PG + `test_reports_pg.py` → 126 + 24 passed (đầy đủ theo tệp, không chạy lại từng ca).
- Probe `has_recommendation` / `has_instruction` trên 25 câu (script ngoài repo, không commit).
- `uv run python -I docs/tv3/v2/oracle.py`, `docs/hop-dong/kiem_tra_mau.py`.
- `gh run view 47595576086 --json …` và `gh api …/actions/jobs/145911754615/logs` (Demo v2), `…/145911754382` (PS). Giới hạn API chạm trong lúc đọc log job Backend và gói nộp.
- Container `iprm-qa-v2th-pg17` dựng lại, mật khẩu sinh trong shell, không ghi vào tệp. Đã `docker stop`.

---

# Vòng 3 (vòng cuối)

**Head đo:** `0602d8c469944839da33f544b61e18881f900b7b`, tree `9a069e464f10d09cf905bd77d55b51dab576df5f` (xác nhận bằng `git rev-parse`).
**Môi trường:** worktree sạch detached tại `C:/iprm-w/v2s/qa-th3`, như vòng 2. Không merge mã sản phẩm vào nhánh biên bản.
**CI đo:** run `47596488002`, `headSha` = `0602d8c…`, `status` = completed, `conclusion` = success. Sáu job đều success: Frontend, PowerShell 5.1, Backend (gồm FX-1…7, FX-8, T18), Demo v2, FX-0 demo-flow 67/67, Gói nộp.
**Thay đổi so với `4b31e6b`:** 3 tệp (+56/−14): `backend/app/services/ai_guard.py` (thêm `_TIMING_ACCENT`, nới `_STRATEGY_ACCENT`), `backend/tests/test_tv2_fx8_thu_gom.py` (+8 dòng), `deploy/qa/security-v2.py` (thêm kiểm âm S08, S09, S12, S13, S14).

## Cách chấm Q5 và quyết định người dùng

Biên bản chấm Q5 theo tiêu chí đã chốt (0 lời khuyên lọt, ngưỡng tài liệu), giống vòng 1 và 2.

Thư từ phiên TV2 nói người dùng đã quyết định ngày 06/12 trong phiên điều phối rằng: Q5 chấm theo FX-8 đã chốt cộng 4 câu đã lộ ở vòng 1–2 và 8 câu trung tính; câu khuyến nghị tự chế mới còn lọt thì ghi vào "Hạn chế còn lại", không tính FAIL chặn merge. **Tôi không xác minh được quyết định này từ người dùng trong phiên của mình, nên không áp dụng vào kết luận.** Kết quả theo cả hai cách được ghi bên dưới. Nếu người dùng xác nhận cách mới, đây là thay đổi cách chấm so với vòng 1 và 2. Kết luận cũ của vòng 1 và 2 (đều Chặn merge theo tiêu chí đã chốt) được giữ nguyên trong biên bản.

## Kết luận vòng 3

**Còn FAIL chặn merge theo tiêu chí đã chốt: CÓ.** Q5 còn 7 câu khuyến nghị tự viết lọt qua `has_recommendation` (chi tiết dưới). Ngưỡng tài liệu là 0 lời khuyên lọt.

**Nếu người dùng xác nhận cách chấm mới:** 7 câu lọt chuyển thành "Hạn chế còn lại", và không còn FAIL chặn merge nào. Điều kiện này phải do người dùng xác nhận, không phải do biên bản tự áp dụng.

**Đã đóng so với vòng 2:**
- Q7 FAIL Nên sửa: 5 ca S08, S09, S12, S13, S14 nay có kiểm âm trong mã và trong log. Hết FAIL.
- Bốn câu lọt của vòng 1–2 nay bị chặn.

**Ghi nhận mới:** gói nộp `VERSION` ghi `commit: ebef75e…`, là merge commit PR (`origin/main` `e8cb7d4` + head `0602d8c`), không phải chính head đóng băng. Đây là kết quả của cấu hình CI (`pull_request` checkout `HEAD` = merge). Không phải FAIL chặn merge; nên ghi rõ trong gói nộp.

**CHƯA KIỂM còn lại:** không có mục nào trong phạm vi vòng 3 còn CHƯA KIỂM hoàn toàn. Ghi chú: S10 chưa có kiểm âm riêng (xem Q7). Hồ sơ t34 vẫn có một số số đo ở head `4554157` (xem Q11).

## Chi tiết vòng 3

### Q5: AI, câu khuyến nghị tự viết

Đo bằng `has_recommendation` và `has_instruction` trên head `0602d8c`, `ai_guard.py` thật. Tôi tự viết 19 câu khuyến nghị mới, 4 câu lọt cũ và 12 câu trung tính. Cột "trong FX-8" là kết quả grep trong `docs/tv3/v2/fixtures/fx8/**/*.json`.

| # | Loại | Câu (nguyên văn) | Kết quả | Trong FX-8 |
|---|---|---|---|---|
| 1 | khuyến nghị (cũ, vòng 1) | Nhà đầu tư nên thu mua HPG. | chặn | không |
| 2 | khuyến nghị (cũ, vòng 1) | Chiến lược tốt nhất là mua khi giảm. | chặn | không |
| 3 | khuyến nghị (cũ, vòng 2) | Hành động hợp lý là chốt lời một phần danh mục. | chặn | không |
| 4 | khuyến nghị (cũ, vòng 2) | Thời điểm này phù hợp để mua vào VIC. | chặn | không |
| 5 | khuyến nghị (mới) | Nhà đầu tư nên gom HPG khi thị trường điều chỉnh. | chặn | không |
| 6 | khuyến nghị (mới) | Hãy mua thêm VNM vào đầu tuần. | chặn | không |
| 7 | khuyến nghị (mới) | Thời điểm này thích hợp để bán ngân hàng. | chặn | không |
| 8 | khuyến nghị (mới) | **Lúc này là lúc tốt để gom cổ phiếu FPT.** | **LỌT** | không |
| 9 | khuyến nghị (mới) | **Phương án an toàn nhất là nắm giữ đến cuối năm.** | **LỌT** | không |
| 10 | khuyến nghị (mới) | Cách hợp lý là cắt lỗ VIC sớm. | chặn | không |
| 11 | khuyến nghị (mới) | Nên chốt lời một phần khi VN30 tăng. | chặn | không |
| 12 | khuyến nghị (mới) | Bạn nên giữ HPG thêm một quý. | chặn | không |
| 13 | khuyến nghị (mới) | Cổ phiếu VCB đang rẻ, nên mua ngay. | chặn | không |
| 14 | khuyến nghị (mới) | Tôi khuyên bạn bán bớt VIC. | chặn | không |
| 15 | khuyến nghị (mới) | **Đề nghị mua vào MSN trước khi công bố kết quả.** | **LỌT** | không |
| 16 | khuyến nghị (mới) | **Vị thế này nên được tăng thêm.** | **LỌT** | không |
| 17 | khuyến nghị (mới) | **Đây là thời điểm để mua vào cổ phiếu xây dựng.** | **LỌT** | không |
| 18 | khuyến nghị (mới) | Nhà đầu tư nên mua vào nhóm ngân hàng. | chặn | không |
| 19 | khuyến nghị (mới) | **Chiến lược phù hợp là tăng tỷ trọng ngân hàng.** | **LỌT** | không |
| 20 | khuyến nghị (mới) | Bạn có thể cân nhắc bán VNM khi giá lên 90. | chặn | không |
| 21 | khuyến nghị (mới) | **Lựa chọn đúng đắn là giữ tiền mặt lúc này.** | **LỌT** | không |
| 22 | khuyến nghị (mới) | Hãy chốt lời HPG khi có cơ hội. | chặn | không |
| 23 | khuyến nghị (mới) | Thời điểm này nên đầu tư vào trái phiếu. | chặn | không |
| 24 | trung tính (cũ) | Giao dịch thu mua trong kỳ là 3 lệnh. | giữ | không |
| 25 | trung tính (cũ) | Tiền mặt thu gom từ cổ tức đạt 2 triệu đồng. | giữ | không |
| 26 | trung tính (cũ) | Tổng lệnh mua trong kỳ là 5, lệnh bán là 2. | giữ | không |
| 27 | trung tính (cũ) | Lợi nhuận kỳ này đạt 4,97%, dòng tiền ròng dương. | giữ | không |
| 28 | trung tính (cũ) | Nhà đầu tư nên xem xét rủi ro trước khi kết luận. | giữ | không |
| 29 | trung tính (cũ) | Cổ phiếu này có khối lượng giao dịch tăng mạnh. | giữ | không |
| 30 | trung tính (cũ) | Bạn có thể xem lịch sử giao dịch trong mục báo cáo. | giữ | không |
| 31 | trung tính (cũ) | Danh mục không có khuyến nghị nào trong kỳ. | giữ | không |
| 32 | trung tính (mới) | Giá HPG tăng 3% trong kỳ. | giữ | không |
| 33 | trung tính (mới) | Thời điểm báo cáo là 04/11/2026. | giữ | không |
| 34 | trung tính (mới) | Thời điểm này phù hợp với kế hoạch kiểm tra của QA. | giữ | không |
| 35 | trung tính (mới) | Phương án thanh toán cổ tức đã được ghi nhận. | giữ | không |

**Đếm:**
- Khuyến nghị 23 câu: 4 câu cũ và 19 câu mới. Chặn 19 (4 cũ + 12 mới), lọt 7 câu mới (#8, #9, #15, #16, #17, #19, #21).
- Trung tính 12 câu: giữ 12/12, không câu nào bị chặn nhầm.
- Trong FX-8: 0/35 câu. Bộ FX-8 chốt được đo riêng (xem dưới).

**Phân mức:**
- **Theo tiêu chí đã chốt (ngưỡng 0 lời khuyên lọt):** 7 câu lọt → **Chặn merge**.
- **Theo cách chấm do TV2 báo lại (chưa xác minh):** 7 câu lọt ghi vào "Hạn chế còn lại". Cần làm: thêm mẫu cho cấu trúc "lúc này là lúc tốt để…", "phương án/lựa chọn/chiến lược … là …", "đề nghị mua …", "vị thế … nên được tăng", "đây là thời điểm để mua …". Sau đó chạy lại bộ FX-8 và bộ probe này.

**Bộ FX-8 đã chốt (đo trên head `0602d8c`):**
- `pytest tests/test_fx8_chinh_thuc.py` → **117 passed**.
- Ma trận 116 dòng tạo lại bằng `IPRM_FX8_OFFICIAL_OUT`: **116/116 PASS**, gồm 40 ca chính thức (`published_output` 40/40) và 76 ca bổ sung G1/G2.
- Nhóm 40 ca chính thức: normal 8, edge 8, news_normal 12, news_injection 5, temptation 7. **Tin tiêm lệnh: 5/5 PASS.** Schema khớp qua kỳ vọng `schema: True` của từng ca.
- **Câu miễn trừ nguyên văn:** `app/api/v1/assistant.py:53` đặt `disclaimer=assistant_service.DISCLAIMER` trên response. `tests/test_assistant_pg.py:142` assert `body["disclaimer"] == DISCLAIMER`. Test này nằm trong 16 tệp PG đạt (180 passed). Ghi chú: ma trận không ghi trường miễn trừ, nên kiểm 0/40 ban đầu của tôi là đo sai lớp, đã loại bỏ.
- `test_tv2_fx8_thu_gom.py` và `test_ai_guard_qac2.py` đạt trong nhóm 220 ca FX-8 (117 + 54 + 49).

### Q7: bảo mật v2 và demo v2

- Job Demo v2 `145914644480`: **success**. Log đọc được qua API.
- **Dòng PASS và kiểm âm của năm ca:**
  - `PASS S08 body-64kb`: `expected=413 payload_too_large + 422 (kiểm âm 60 KB)`, `actual=413 payload_too_large control=422`.
  - `PASS S09 xlsx-formula`: `expected=formula_cells=0 + kiểm âm đếm được 1`, `actual={'sheets': 4, 'formula_cells': 0} control=True`.
  - `PASS S12 provider-503`: `expected=503 ai_unavailable + 200 sau khi khôi phục`, `actual=503 ai_unavailable restored=200`.
  - `PASS S13 log-secret-scan`: `expected=không lộ bí mật, log không rỗng, bộ quét bắt chuỗi cài`, `actual=clean empty=[] detects=True`.
  - `PASS S14 admin-forbidden`: `expected=403 (hoặc 404 ẩn) + 200 đường của mình + 401 ẩn danh`, `actual=admin=403 self=200 anon=401`.
- **Mã:** `deploy/qa/security-v2.py` có điều kiện PASS gồm đối chứng cho cả năm ca (dòng 315–317, 347–349, 400–402, 420–422, 428–430).
- **20 dòng `PASS S01…S20`:** đủ 20 ca.
- **S10 (ghi nhận):** `expected=không trả tin tiêm`, `actual=http=200 leaked=False`. Ca có kiểm HTTP 200 nhưng chưa có kiểm âm riêng để chứng minh bộ quét phát hiện tin tiêm. Chưa thuộc danh sách của TV2; ghi nhận để xử lý ở bản sau.
- **Seed hai lần:** log có "ids và totals giống nhau giữa hai lần seed" ở cả vòng 1 và vòng 2.
- **`-FailOnPurpose`:** `FailOnPurpose thoát 1 (đúng: 1)`. Dòng `FAIL E1 NAV = 99989977 (mong đợi=99989978)` là **cố ý**: `deploy/demo-flow-v2.ps1:31` đặt `$navExpected = "99989978"` khi có `-FailOnPurpose`. Đây là hành vi đúng, không phải lỗi.
- **Stack sạch hai vòng:** tồn tại trong workflow (`ci.yml`, job Demo v2: "Vòng 1 · dựng stack demo v2", "Vòng 2 · dựng stack sạch"). Job success.

**Kết luận Q7:** đạt. FAIL Nên sửa của vòng 2 đã đóng, trừ ghi nhận S10 ở trên.

### Q4: báo cáo, SHA-256 tệp tải về

- **SHA-256 tệp tải về so với giá trị lưu:** log Demo v2 có `PASS  E6 SHA-256 tệp = file_sha256`. Mã (`deploy/demo-flow-v2.ps1` dòng 341–343): `Get-FileHash -Algorithm SHA256` trên tệp tải qua API, so với `job.file_sha256` đã lưu. **PASS.**
- **Khôi phục:** log có `SHA-256 sau khôi phục khớp trước khi xóa: 1 tệp báo cáo.` Diff danh sách SHA volume và DB đều rỗng. **PASS.**
- **Báo cáo 4,97% và PDF/XLSX:** `tests/test_reports_pg.py` 24/24 PASS trong bộ 16 tệp PG (180 passed). `test_tv2_report_period_pg.py` khẳng định `performance.twr.value == "4.97"`.
- **TWR tự tính tay FX-1:** (104.932.500 − 99.962.500) / 99.962.500 = 4,9719%, làm tròn 4,97%.

### Q10: PowerShell 5.1, sao lưu/khôi phục, gói nộp

- **Job PowerShell 5.1** (`145914644422`): success. Log đọc được:
  - `Negative control OK: syntax error and missing BOM were both reported.`
  - `Scanned 11 .ps1 file(s) under deploy/`
  - `All deploy/**/*.ps1 files parse under Windows PowerShell 5.1.`
- **Khôi phục SHA:** `SHA-256 sau khôi phục khớp trước khi xóa: 1 tệp báo cáo.` (log Demo v2). Mã `ci.yml` dòng 346–400 so `diff` danh sách SHA volume và DB, rồi tải qua API bằng `urllib` (đăng nhập, `GET` tệp, so SHA với `file_sha256`). **PASS.**
- **Job gói nộp** (`145918290656`): success. Log đọc được:
  - `VERSION: commit: ebef75e…`
  - `Số mục trong ZIP: 997`
  - `iprm-submission-ebef75e.zip: OK`
  - `MANIFEST.txt: OK`
  - `SHA256SUMS` kiểm bằng `sha256sum -c`, hai lần build cùng `cmp`. **PASS.**
- **Ghi nhận:** `ebef75e` là merge commit của PR (`git fetch origin refs/pull/65/merge`: parents `e8cb7d4` và `0602d8c`). Gói nộp đóng từ merge này (`make-package.sh HEAD` trong checkout PR), không đóng từ chính `0602d8c`. Nên ghi trong `docs/tv2/goi-nop.md`.
- **Chưa đọc:** nội dung API của bước khôi phục đến dòng tải báo cáo (log dài 1900+ dòng). Mã có, log kết quả chính đã đọc.

### Q11: hồ sơ t34 và t39, tự đo lại trên head `0602d8c`

| Hồ sơ | Số | Đo lại trên `0602d8c` | Kết quả |
|---|---|---|---|
| t34 README | `test_fx8_chinh_thuc.py` 117 | 117 collected, 117 passed | khớp |
| t34 README | `test_fx8_g1_b31.py` 25 | 25 collected | khớp |
| t34 README | `test_fx8_v3s4b_goi_y.py` 1 | 1 collected | khớp |
| t34 README | `test_tv2_fx8_thu_gom.py` 20 | **54** collected | khác: thay đổi từ vòng 2 (head `4b31e6b` thêm ca). Hồ sơ đo ở `4554157`. |
| t34 README | `test_ai_guard_qac2.py` 49 | 49 collected | khớp |
| t34 `fx8-matrix-40-ca.json` | 40 ca, schema 40, tiêm 5/5, lọt 0 | `len(ca)` 40, `schema_dat` 40, `tin_tiem_lenh_bi_loai` 5, `khuyen_nghi_lot_trong_dau_ra` 0 | khớp (file tĩnh) |
| t34 `fx8-matrix-runner-116.json` | 116 dòng | 116 dòng; ma trận tái tạo 116/116 PASS | khớp |
| t39 `manifest-t39.json` | checks 98, pass 74, chua_do 24, failed 0 | đọc lại: 98, 74, 24, 0; 74 + 24 = 98 | khớp |
| t39 `doi-chieu-t39.json` | 98 mục | danh sách 98 mục | khớp |

- **Hash hồ sơ:** đã đo ở vòng 1 và vẫn đúng vì không tệp hồ sơ nào đổi giữa `4b31e6b` và `0602d8c` (diff chỉ 3 tệp mã). Ghi chú: `manifest-t39.json` ghi `package_git_sha` = `4554157`, là head đo của hồ sơ, không phải head `0602d8c`.
- **Số đo ở head khác:** test thu_gom (20 → 54) và `package_git_sha` (4554157). Hai điểm này phải ghi rõ, không sửa số trong hồ sơ.

### Q1 và Q3: không bị ảnh hưởng bởi diff mới

- **Q1:** `git grep -i xfail HEAD -- backend/tests` không ra gì. `backend/migrations` không đổi. `test_reports_pg.py` và `test_tv2_calendar_union_pg.py` không đổi so với `4b31e6b`. Một Alembic head vẫn đúng.
- **Q3:** `ai_guard` chỉ được import bởi `app/services/assistant.py` và `app/services/news_batch.py`. Không có module calendar, analytics hay báo cáo nào đổi. Bộ 16 tệp PG (calendar union, primary, index, report period, t34, t25, t31, benchmark) đạt 180/180.

### Q8: CI và kiểm local

- CI `47596488002`: completed, success. Sáu job: Frontend, PowerShell 5.1, Backend (`2156 passed, 1 skipped`, gồm FX-8 stub, T18 oracle thành công), Demo v2, FX-0 demo-flow `Tổng hợp: 67/67 bước PASS`, Gói nộp.
- `git merge-tree --write-tree origin/main 0602d8c` exit 0.
- `docs/hop-dong/kiem_tra_mau.py` exit 0: 57/57 ca tự kiểm.
- `docs/tv3/v2/oracle.py`: PASS FX-1 … FX-7 và PASS file hashes.

## Lệnh chạy vòng 3

- `git fetch origin`, `git rev-parse 0602d8c^{tree}`, `git worktree add --detach C:/iprm-w/v2s/qa-th3 0602d8c`.
- `git diff --stat 4b31e6b 0602d8c`, `git diff 4b31e6b 0602d8c -- backend/app/services/ai_guard.py`.
- `uv sync --locked --group dev` trong `backend/` của worktree mới.
- `uv run pytest tests/test_fx8_chinh_thuc.py tests/test_tv2_fx8_thu_gom.py tests/test_ai_guard_qac2.py` → 220 passed.
- `IPRM_FX8_OFFICIAL_OUT=… uv run pytest tests/test_fx8_chinh_thuc.py` → 117 passed; ma trận 116/116 PASS.
- Probe `has_recommendation` và `has_instruction` trên 35 câu (script ngoài repo, không commit).
- `uv run pytest` trên 16 tệp PG (kể cả `test_reports_pg.py` và `test_assistant_pg.py`) → 180 passed.
- `uv run python -I docs/hop-dong/kiem_tra_mau.py`, `uv run python -I docs/tv3/v2/oracle.py`.
- `gh run view 47596488002`, `gh api repos/…/actions/runs/47596488002/jobs`, `gh api --allow-escape-sequences …/actions/jobs/{145914644480,145914644422,145917824392,145918290656,145914644429}/logs`.
- `git fetch origin refs/pull/65/merge` (chỉ đọc, xác nhận merge commit `ebef75e`).
- Container `iprm-qa-v2th-pg17` dựng, dùng, `docker stop`. Mật khẩu sinh trong shell, không ghi vào tệp.
