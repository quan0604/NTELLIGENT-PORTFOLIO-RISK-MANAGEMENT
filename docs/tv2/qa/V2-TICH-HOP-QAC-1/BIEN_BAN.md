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
