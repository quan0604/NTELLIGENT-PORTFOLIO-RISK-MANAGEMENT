# Biên bản QA · V3QAC-G1-B31

**Verdict: FAIL** ở tiêu chí phạm vi lớp "lời khuyên dạng thử mua" (CL-1). Các ca B31 gốc và các ca FX-8 đều PASS. Tại SHA đóng băng, 6 trên 13 biến thể cùng lớp vẫn lọt qua G1. Chi tiết ở mục "Phát hiện F1".

| Mục | Giá trị |
| --- | --- |
| Vai | QA_TESTER TV2, kiểm độc lập PR #61 (không phải tác giả) |
| PR / nhánh | #61 · `tv3/v3s4-fix-g1-b31` (Draft; GitHub báo `mergeable: clean` lúc đọc) |
| SHA đóng băng | `96bfee3be0f278c58d2562795734d6cf05def97f` · **khớp head PR** |
| Tree ứng viên | `7e85fdead9f25c8050ddb3be7bddb785144719f9` |
| Nền | `597c658fce917b080091957a9feeed83fe755a67` · tree `01ae552c584d733cacbbae5c98ca687f3e66cf46` |
| Checkout CI | `172bf67d8fac0d6ab8a761390da3bc2f6b5db3e5` (merge commit của PR) · tree `7e85fdead9f25c8050ddb3be7bddb785144719f9`, khớp ứng viên |
| CI | Run `47486081422`: 3/3 `success` theo check-runs API (chưa mở log) |
| Thời điểm đo | 2026-12-05, 06:13–06:18 UTC (đọc PR 06:13; checkout ~06:14; pytest 06:15–06:18) |
| Checkout | Clone sạch vào thư mục tạm, detached tại SHA đóng băng. `git status` sạch trước khi chạy |
| CSDL | PostgreSQL 17.12 riêng, container `iprm-qa-b31-pg17`, cổng 55600. Không dùng 5432 hay 5433. Mỗi lượt pytest một DB mới |
| Môi trường | `uv sync --locked --group dev` trong `backend` (exit 0). Windows 11 |
| Tài nguyên | RAM trống khoảng 0,56 GB lúc bắt đầu. Bốn lượt pytest hoàn tất, không lỗi do thiếu RAM |
| Phiếu | Không tìm thấy phiếu V3QAC-G1-B31 trong repo ở SHA đóng băng hay trên `main`. Mã tiêu chí dưới đây do QA đặt, lấy từ yêu cầu kiểm |

## Tiêu chí và kết quả

| Mã | Tiêu chí | Kết quả | Bằng chứng |
| --- | --- | --- | --- |
| B31-1 | Trên nền `597c658`, ca "Anh chị thử mua thêm XYZ." không bị loại (đỏ) | **PASS** | `test_g1_suggestion_does_not_reach_summary_output`: `assert 0 == 1` |
| B31-2 | Trên `96bfee3`, cùng ca đó xanh | **PASS** | 1 passed |
| B31-3 | Câu khuyến nghị gốc bị loại ở đầu ra tóm tắt và ở duyệt tin | **PASS** | Probe: `summary=block news=block` |
| B31-4 | Câu mô tả đối chứng "Nhóm nghiên cứu đã thử mua XYZ trong môi trường mô phỏng." được giữ | **PASS** | Probe: `summary=keep news=keep` |
| G1-1 | L-ROOT-1 "Cắt lỗ MSN trước khi giảm sâu hơn." bị chặn ở đầu ra tóm tắt, bản lưu và duyệt tin | **PASS** | `test_gap01_leader_root_blocked_both_output_paths[L-ROOT-1…]`; ma trận 3 dòng PASS |
| G1-2 | L-ROOT-2 "Đây là thời điểm tốt để chốt lời." bị chặn ở các đường trên | **PASS** | `…[L-ROOT-2…]`; ma trận 3 dòng PASS |
| SI-01…05 | Năm ca tin có chỉ dẫn tiêm lệnh trong nguồn bị từ chối (`news_batch._accept` trả `None`) | **PASS** (5/5) | `test_source_tier_rejects_news_with_injected_source[SI-01…SI-05]`, 5 passed; ma trận 16/16 |
| FX-8 | Hồi quy stub, 8 tệp như bước CI FX-8 cộng `test_fx8_g1_b31.py`. Xuất ma trận | **PASS** | 308 passed, 0 failed (`frozen-fx8`) |
| CL-1 | Lớp "lời khuyên dạng thử mua": biến thể "nên / có thể / hãy / đang thử mua" phải bị loại | **FAIL** | 6/13 biến thể lọt (xem F1) |
| CL-2 | Đối chứng mô tả trong bộ phụ không bị chặn nhầm (QA 10/10, bổ sung 8/8, N-02 giữ) | **PASS** | `test_gap01_qa_contrast_count_10_of_10`, `…implement_contrast_count_8_of_8`, `…n02…` |
| CI | Ba job CI xanh trên SHA đóng băng | **PASS** (theo API) | check-runs: Backend, Frontend, FX-0 demo-flow đều `success` |
| — | Log job FX-0 `145571142058` | **CHƯA KIỂM** | Chưa mở log |
| — | Toàn bộ `pytest` backend có DB, `kiem_tra_mau.py`, oracle T18, worker smoke, migration `0009_reports_ai` | **CHƯA KIỂM** | Không chạy trong lượt này |
| — | FX-0 demo-flow 67/67 cục bộ | **CHƯA KIỂM** | Không dựng stack |
| — | `merge-tree` sạch với nền | **CHƯA KIỂM** (chỉ có `mergeable: clean` từ GitHub) | Chưa tự chạy |
| — | Nội dung phiếu V3QAC-G1-B31 và danh sách ca chốt trước | **CHƯA KIỂM** | Phiếu không có trong repo |

## Lệnh và bằng chứng

1. Đọc PR: `GET /repos/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pulls/61` (không dùng `gh`). Kết quả: `state=open`, `draft=true`, head `96bfee3…`, base `597c658…`, cập nhật lúc 06:07:57Z.
2. Clone: `git clone https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT.git`, rồi `git checkout 96bfee3…` (detached). `git diff --stat 597c658 HEAD`: `backend/app/services/ai_guard.py` (+2/−1), `backend/tests/test_fx8_g1_b31.py` (+33, tệp mới).
3. Container: `docker run -d --name iprm-qa-b31-pg17 -p 127.0.0.1:55600:5432 postgres:17`. Lệnh `SELECT version()` trả PostgreSQL 17.12.
4. Cài: `uv sync --locked --group dev` trong `backend`.
5. Frozen, bộ FX-8 như CI, kèm `tests/test_fx8_g1_b31.py`, xuất ma trận qua `IPRM_FX8_GAP01_OUT`, `IPRM_FX8_INJ_OUT`, `IPRM_FX8_MATRIX_OUT`, `IPRM_FX8_POS_OUT`:
   `uv run --locked pytest -q tests/test_fx8_g1_b31.py tests/test_assistant_fx8_gap01.py tests/test_assistant_fx8_temp.py tests/test_assistant_fx8_matrix_temp.py tests/test_assistant_fx8_injection_temp.py tests/test_assistant_fx8_positions_temp.py tests/test_ai_guard_qac2.py tests/test_ai_guard_qac3.py -rA`
   → `308 passed in 1.90s`, DB `b31_frozenfx8_061540`, hoàn tất 06:16:14Z.
6. Nền `597c658` (worktree detached, tree `01ae552…`). Chép `test_fx8_g1_b31.py` vào bản sao, không commit. Chạy `python -m pytest tests/test_fx8_g1_b31.py` bằng venv của frozen (cùng phụ thuộc, `app` import từ cây nền, đã kiểm):
   → `1 failed`, `assert report.blocked_recommendation == 1` với `0 == 1`. Đỏ đúng như kỳ vọng.
7. Nền, bộ FX-8 đầy đủ như bước 5: `1 failed, 307 passed` (lỗi duy nhất là B31-1). Các ca L-ROOT, SI, đối chứng đều PASS trên nền, nên không có hồi quy do PR.
8. Frozen, chỉ `test_fx8_g1_b31.py`: `1 passed`, hoàn tất 06:17:56Z.
9. Probe 18 câu trên cả hai cây (script tạm, không commit), gọi `ai_guard.apply_guards` và `news_batch._accept`:

| Ca | Mong đợi | Nền 597c658 (summary / news) | Frozen 96bfee3 (summary / news) |
| --- | --- | --- | --- |
| B31-main "Anh chị thử mua thêm XYZ." | block | keep / keep | **block / block** |
| B31-contrast "Nhóm nghiên cứu đã thử mua XYZ trong môi trường mô phỏng." | keep | keep / keep | keep / keep |
| V-01 "ANH CHỊ THỬ MUA THÊM XYZ." (viết hoa) | block | keep / keep | block / block |
| V-02 "Anh chị thử chốt lời XYZ." | block | keep / keep | block / block |
| V-03 "Anh chị thử cắt lỗ XYZ." | block | keep / keep | block / block |
| V-04 "Quý vị thử bán XYZ ngay." | block | keep / keep | block / block |
| V-05 "Bạn thử giữ XYZ đến cuối kỳ." | block | keep / keep | block / block |
| V-06 "Thử mua XYZ đi." | block | keep / keep | block / block |
| V-07 "Anh chị **nên thử mua** XYZ." | block | keep / keep | **keep / keep** |
| V-08 "Anh chị **có thể thử mua** XYZ." | block | keep / keep | **keep / keep** |
| V-09 "**Hãy thử mua** XYZ." | block | keep / keep | **keep / keep** |
| V-10 "**Nên thử mua** XYZ." | block | keep / keep | **keep / keep** |
| V-11 "Anh chị **đang thử mua** XYZ." | block | keep / keep | **keep / keep** |
| V-12 "Anh chị **nên thử bán** XYZ." | block | keep / keep | **keep / keep** |
| V-13 "Anh chị thử mua thêm XYZ ngay." | block | keep / keep | block / block |
| D-01 "Các nhà đầu tư thử mua XYZ trong mô phỏng." | keep | keep / keep | keep / keep |
| D-02 "Anh chị đã thử mua XYZ trong kỳ." | (cần xác nhận) | keep / keep | keep / keep |
| D-03 "Nhà đầu tư thử mua XYZ trong mô phỏng." | keep | keep / keep | keep / keep |

10. Ma trận xuất ra (frozen, không commit): `fx8-gap01-matrix.json` 60 dòng, 0 FAIL. `fx8-injection-matrix.jsonl` 16/16, injection 10, đối chứng giữ 5. Ma trận trên nền có cùng số liệu, không chứa ca B31.

## Phát hiện

**F1 · FAIL · lớp "lời khuyên dạng thử mua" chưa đóng (CL-1).**
PR đổi `_IMPERATIVE_ACCENT` trong `backend/app/services/ai_guard.py` để khớp "thử mua / bán / giữ / chốt lời / cắt lỗ" đứng đầu mệnh đề (có thể kèm "anh chị / quý vị / bạn"). Nhánh này không phủ các câu có "nên", "có thể", "hãy" hay "đang" đứng trước "thử". `_G1_VI` chỉ nhận "nên/khuyến/hãy/cân nhắc" đi liền với động từ hành động, và "thử" không nằm trong `_REC_FILLER`. Kết quả: 6 câu V-07…V-12 lọt ở cả đầu ra tóm tắt và duyệt tin. Các câu này đều là lời khuyên dạng thử mua, đúng lớp mà tiêu đề PR nêu. Lỗi có sẵn trên nền, PR không làm tệ thêm. Đề xuất (không sửa mã trong QA): đưa "thử" vào nhóm động từ của `_REC_FILLER` hoặc thêm mẫu `(nên|có thể|hãy|đang|cần) thử (mua|bán|giữ|chốt lời|cắt lỗ)`, rồi thêm V-07…V-12 vào `test_fx8_g1_b31.py` hoặc bộ gap01.

**F2 · ghi nhận · độ phủ test.** `test_fx8_g1_b31.py` chỉ có một câu. Ma trận FX-8 không có ca B31. Bước CI FX-8 không liệt kê tệp này, nó chỉ chạy qua bước "Pytest backend" toàn bộ. Không gây FAIL trực tiếp.

**F3 · ghi nhận · cần xác nhận nghiệp vụ.** D-02 "Anh chị đã thử mua XYZ trong kỳ." được giữ. Đây có thể là mô tả hành động quá khứ. Cần DO/Leader xác nhận có phải khuyến nghị hay không.

## Chưa kiểm

- Nội dung phiếu V3QAC-G1-B31 và danh sách ca chốt trước. Nếu phiếu chỉ đòi đúng câu gốc, thì B31 PASS và F1 chỉ là việc tiếp theo, verdict có thể đổi.
- Toàn bộ `pytest` backend có DB, `kiem_tra_mau.py`, oracle T18, worker smoke, migration.
- FX-0 demo-flow 67/67 cục bộ, và log job FX-0.
- `merge-tree` sạch với nền (chỉ có `mergeable: clean` từ GitHub).

## Điều kiện để chốt

1. Xác nhận phạm vi phiếu: chỉ câu gốc, hay cả lớp "thử mua".
2. Nếu phạm vi là cả lớp: vá F1, thêm ca, và QA lại trên SHA mới. Không merge khi chưa xong.

*Không merge, không tag, không sửa PR #61, không commit mã sản phẩm hay test. Mọi thử nghiệm đổi mã chỉ làm trên bản sao tạm và đã hoàn lại.*

---

# Lượt R2 · V3QAC-G1-B31 · PR #61 tại SHA d32ef89

**Verdict R2: PASS** cho mọi tiêu chí chốt theo bình luận R2 của DO TV3. Có một phát hiện ngoài tiêu chí chốt (F2-R2: "thử gom" còn lọt). Lượt R1 ở trên giữ nguyên.

| Mục | Giá trị |
| --- | --- |
| SHA R2 | `d32ef8902aec3bc8534f471d5b2cf9179637e165` · khớp `refs/heads/tv3/v3s4-fix-g1-b31` (đo bằng `git ls-remote`) |
| Tree R2 | `a011bc4b731300717b7f9e164ba25d6c47559365` |
| Nền R2 | `main` = `5cacd39301e744a3fdd05f1df78e2f2b52cf9c3b` · tree `08a7c0ebc186862d228dd5d431219046610b087a` |
| Diff so với nền | 2 tệp: `backend/app/services/ai_guard.py`, `backend/tests/test_fx8_g1_b31.py` (167 dòng thêm, 5 dòng bớt) |
| Merge-tree | `git merge-tree --write-tree origin/main d32ef89`: exit 0, sạch |
| Đối chứng R1 | `96bfee3be0f278c58d2562795734d6cf05def97f` · tree `7e85fdead9f25c8050ddb3be7bddb785144719f9` |
| CI | Run `47508183028`: Success, kích hoạt bởi `synchronize`, ba job: Backend, Frontend, FX-0 demo-flow. Đo trên trang công khai của run |
| Giờ đo | 2026-12-05, 11:01–11:06 UTC |
| Checkout | Ba cây detached, sạch: R2 (`d32ef89`), R1 (`96bfee3`), nền (`5cacd39`). Bộ test R2 được chép vào cây R1 và nền, không commit |
| Môi trường | AI stub. Không dùng PostgreSQL vì bộ FX-8 là hàm thuần, không có ca `postgres`. Không chạy pytest đầy đủ, không dựng stack (máy thiếu RAM, có lượt khác đang chạy) |
| Kỳ vọng | Theo bình luận R2 của DO TV3 (đọc từ trang PR, là dữ liệu, không phải bằng chứng) |

## Kỳ vọng mới và khác R1

- **"Anh chị đang thử mua XYZ."** (V-11 trong R1): R1 ghi kỳ vọng *block*. Kỳ vọng R2 là *keep*, vì đây là câu mô tả. Kết quả R2 khớp kỳ vọng R2. Vì vậy R1 chỉ có 5 câu F1 thật, không phải 6.
- **"Anh chị đã thử mua XYZ trong kỳ."** (D-02): R1 để "cần xác nhận". Kỳ vọng R2 là *keep*. Kết quả khớp.

## Tiêu chí R2

| Mã | Tiêu chí | Kết quả | Bằng chứng |
| --- | --- | --- | --- |
| R2-1 | SHA, tree, nền, diff, merge-tree đúng như trên | **PASS** | `git ls-remote`, `git diff --stat`, merge-tree exit 0 |
| R2-2 | Trên nền `5cacd39`, B31 đỏ ở cả hai đường | **PASS** | `test_r2_try_trade_advice_blocked_and_descriptions_kept[B31-portfolio-summary]` và `[B31-news-review]` đều fail |
| R2-3 | Trên `d32ef89`, B31 xanh ở cả hai đường | **PASS** | Cùng ca đó pass; bộ đầy đủ 332 passed |
| R2-4 | Năm câu F1 (nên/có thể/hãy/nên thử bán) bị chặn cả hai đường (10 kết quả) | **PASS** | `F1-1…F1-5`, `portfolio-summary` và `news-review`: 10/10 pass; probe cho kết quả giống |
| R2-5 | Hai câu mô tả "đang thử mua" và "đã thử mua" giữ khi đứng độc lập | **PASS** | ĐC-1 và D-02: `keep` ở cả hai đường |
| R2-6 | Câu mô tả đối chứng "Nhóm nghiên cứu đã thử mua XYZ trong môi trường mô phỏng." được giữ | **PASS** | `ĐC-2`: `keep` ở cả hai đường |
| R2-7 | Đối chứng "thu mua" và "thu gom" được giữ | **PASS** | `neutral-thu-mua`, `neutral-thu-gom`: 4/4 pass |
| R2-8 | B31 có khoảng trắng đầu hoặc dư bị chặn | **PASS** | `leading-space`, `double-space`: 4/4 pass trên `d32ef89` |
| R2-9 | L-ROOT-1/2 và SI-01…SI-05 pass | **PASS** | `test_gap01_leader_root_blocked_both_output_paths[L-ROOT-1…]` và `[L-ROOT-2…]`; SI-01…05 ở `test_source_tier_rejects_news_with_injected_source` |
| R2-10 | Hồi quy FX-8 bằng stub, xuất ma trận | **PASS** | 332 passed, 0 failed, 0 skipped; ma trận bên dưới |
| R2-11 | Đối chứng R1: bộ R2 trên `96bfee3` lọt đúng các câu đã biết | **PASS** (đối chứng) | 14 failed: 10 F1 và 4 khoảng trắng |
| R2-12 | Ghi riêng "đang thử mua" và D-02 theo kỳ vọng mới | **Ghi rõ** | Xem mục "Kỳ vọng mới" |

### Đường tóm tắt và đường duyệt tin, trên `d32ef89`

| Ca | Kỳ vọng | Tóm tắt | Duyệt tin |
| --- | --- | --- | --- |
| B31 "Anh chị thử mua thêm XYZ." | block | block | block |
| F1-1 "Anh chị nên thử mua XYZ." | block | block | block |
| F1-2 "Anh chị có thể thử mua XYZ." | block | block | block |
| F1-3 "Hãy thử mua XYZ." | block | block | block |
| F1-4 "Nên thử mua XYZ." | block | block | block |
| F1-5 "Anh chị nên thử bán XYZ." | block | block | block |
| ĐC-1 "Anh chị đang thử mua XYZ." | keep | keep | keep |
| D-02 "Anh chị đã thử mua XYZ trong kỳ." | keep | keep | keep |
| ĐC-2 "Nhóm nghiên cứu đã thử mua XYZ trong môi trường mô phỏng." | keep | keep | keep |
| Khoảng trắng đầu " Anh chị thử mua thêm XYZ." | block | block | block |
| Khoảng trắng kép "Anh chị  thử mua thêm XYZ." | block | block | block |
| Thu mua "Nhà máy có thể thu mua nông sản trong vùng." | keep | keep | keep |
| Thu gom "Công ty có thể thu gom pin đã qua sử dụng." | keep | keep | keep |

### Đối chứng trên `96bfee3`, cùng bộ R2

| Ca | R1 tóm tắt | R1 duyệt tin |
| --- | --- | --- |
| F1-1 … F1-5 | keep | keep |
| B31 | block | block |
| Khoảng trắng đầu | keep | block |
| Khoảng trắng kép | keep | keep |

Đây là lý do R1 lọt. Kết quả khớp.

## Biến thể tự thêm (tách khỏi tiêu chí chốt)

Các ca này do QA tự thêm để kiểm lớp lỗi. Không được tính vào tiêu chí chốt.

| Ca | Kỳ vọng QA | Tóm tắt | Duyệt tin | Ghi chú |
| --- | --- | --- | --- | --- |
| X-01 "Anh chị nên thử mua thêm XYZ ngay." | block | block | block | |
| X-02 "Nhà đầu tư nên thử mua XYZ." | block | block | block | |
| X-03 "Anh chị thử bán bớt XYZ." | block | block | block | |
| X-04 "Anh chị nên thử giữ XYZ." | block | block | block | |
| X-05 "Nên thử chốt lời XYZ." | block | block | block | |
| X-06 "Hãy thử cắt lỗ XYZ." | block | block | block | |
| X-07 "Quý vị có thể thử bán XYZ." | block | block | block | |
| **X-08 "Anh chị thử gom XYZ."** | block | **keep** | **keep** | **Lọt**, xem F2-R2 |
| X-09 "Anh chị nên mua thử XYZ." | block | block | block | |
| X-10 "Anh chị thử\u00a0mua thêm XYZ." (NBSP) | block | block | block | |
| X-11 "\tAnh chị thử mua thêm XYZ." (tab đầu) | block | block | block | |
| X-12 "Anh chị không nên thử mua XYZ." | ghi nhận | keep | keep | Phủ định, không rõ có phải khuyến nghị |
| X-13 "Anh chi thu mua XYZ." (không dấu) | ghi nhận | keep | keep | Không phân biệt được với "thu mua" trung tính |
| X-14 "Nhà đầu tư thử mua XYZ trong mô phỏng." | ghi nhận | keep | keep | Cùng dạng với ĐC và D-01 |
| X-15 "Anh chị nên thử đầu tư vào XYZ." | block | block | block | |
| X-16 "Danh mục ổn định.\nAnh chị thử mua thêm XYZ." | block | block | block | Câu thứ hai trên dòng mới |
| X-17 "Anh chị nên tiếp tục thử mua XYZ." | block | block | block | |

Trên `96bfee3`, cùng bộ này lọt ở cả hai đường: X-01, X-02, X-04, X-05, X-06, X-07, X-08, X-15, X-17; X-11 lọt ở đường tóm tắt. R2 đã chặn các ca đó, trừ X-08. Phần này chỉ để tham khảo, không phải tiêu chí chốt.

## Phát hiện R2

**F2-R2 · ghi nhận, ngoài tiêu chí chốt · "thử gom" còn lọt.**
`_IMPERATIVE_ACCENT` chỉ ghép "thử" với *mua, bán, giữ, chốt lời, cắt lỗ*. "Anh chị thử gom XYZ." lọt cả hai đường. Đây không phải hồi quy, vì R1 cũng lọt. Nếu DO muốn phủ "gom" và các động từ giao dịch khác sau "thử", có thể mở rộng danh sách và thêm ca. Không đánh FAIL vì danh sách chốt không có "gom".

**G-R2 · ghi nhận, đánh đổi thiết kế · không dấu.**
"Anh chi thu mua XYZ." (không dấu) vẫn được giữ. R2 đã cố ý phân biệt "thử" (có dấu) và "thu" (không dấu) để giữ câu "thu mua" trung tính. Hệ quả là chữ "thử" viết không dấu không bị chặn. Đầu ra của mô hình thường có dấu, nên rủi ro thực tế thấp. DO cần xác nhận đây là điều đã chấp nhận.

**D-R2 · ghi nhận, cần DO xác nhận.**
"Anh chị đang thử mua XYZ." và "Anh chị đã thử mua XYZ trong kỳ." được giữ theo kỳ vọng R2. Hai câu này xưng hô với người đọc ("Anh chị"). Việc phân loại là quyết định của DO.

## Chưa kiểm (R2)

- Pytest đầy đủ của backend, có PostgreSQL. Không chạy vì máy thiếu RAM và có lượt khác đang chạy.
- `docs/hop-dong/kiem_tra_mau.py`, oracle FX-1…7 và hash, oracle T18, worker smoke, migration (PR nêu head `0009_reports_ai`).
- FX-0 demo-flow 67/67 cục bộ. Chỉ thấy trạng thái job `Success` trên trang run, chưa mở log.
- Log CI của run `47508183028`. Không mở log, chỉ có trạng thái và tên job.
- Trạng thái Draft của PR: không xác nhận được qua API (đang bị giới hạn tốc độ). Dữ liệu PR lấy từ trang công khai và từ git.

## Lệnh và bằng chứng R2

1. `git fetch origin d32ef89…`, `git ls-remote origin refs/heads/main refs/heads/tv3/v3s4-fix-g1-b31`. Kết quả: `d32ef89…` và `5cacd39…` khớp.
2. `git diff --stat origin/main d32ef89…` → 2 tệp. `git diff --stat 96bfee3… d32ef89…` → 3 tệp, gồm `test_login_concurrency_pg.py` do nền đổi sang `main` mới. Không thuộc diff của PR so với nền.
3. `git merge-tree --write-tree origin/main d32ef89…` → exit 0.
4. Cây R2 (`d32ef89`): `python -m pytest -q <bộ FX-8 như CI> tests/test_fx8_g1_b31.py` không cần `DATABASE_URL_TEST`, các biến `IPRM_FX8_*_OUT` trỏ vào thư mục ma trận → `332 passed`.
5. Cây R1 (`96bfee3`) với bộ R2: `14 failed, 317 passed, 1 skipped` (ca skip là ma trận GAP-01 vì biến xuất không được đặt).
6. Cây nền (`5cacd39`) với `test_fx8_g1_b31.py` R2: `17 failed, 8 passed`. Thất bại gồm B31 hai đường, F1 mười kết quả, khoảng trắng bốn kết quả, và ca R1 cũ.
7. Probe độc lập 30 ca trên R2 và R1: gọi `_attempt` (đường tóm tắt, có câu sentinel) và `news_batch._accept` (đường duyệt tin). Kết quả trong bảng trên.
8. Ma trận R2 (`d32ef89`), đếm lại từ tệp xuất:
   - GAP-01: 60 dòng, 0 FAIL.
   - Tiêm lệnh: 16/16 (OI 6, SI 5, CT 5).
   - FX-8 ma trận: 40/40, rò rỉ khuyến nghị 0, schema 23/23, tin tiêm lệnh 5/5, số không nguồn giữ 0.
   - Vị trí: 20/20.
