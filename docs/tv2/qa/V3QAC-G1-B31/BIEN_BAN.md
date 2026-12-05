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
