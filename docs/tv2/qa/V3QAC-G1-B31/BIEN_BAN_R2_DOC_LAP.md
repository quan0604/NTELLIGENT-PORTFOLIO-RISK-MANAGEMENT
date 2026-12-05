# Biên bản QA độc lập · V3QAC-G1-B31 · R2 (PR #61)

- PR: [#61](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/61), nhánh `tv3/v3s4-fix-g1-b31`, tác giả DO TV3.
- Người kiểm: QA độc lập, phiên riêng, không viết mã hay test của PR. Không sửa PR, không merge, không gắn tag.
- Thời gian chạy (UTC, 2026-12-05): CI đọc từ GitHub; cây R2 cài phụ thuộc 11:20; ma trận 16 câu 11:21; bộ hồi quy R2 11:22; bộ hồi quy R1 11:23.

## 1. Kết luận

**Verdict R2: PASS** cho mọi kết quả trong phiếu: 16/16 trên R2, đối chứng R1 tái hiện đủ lỗi F1 và khoảng trắng B31, hồi quy không có ca đỏ và không có ca skip.

Lưu ý về trạng thái: PR #61 đã **MERGED** vào `main` tại `7a7d711` (merge commit). Head PR vẫn là `d32ef89`, khớp SHA đóng băng. Biên bản này kiểm R2 sau khi PR đã merge, nên không ảnh hưởng quyết định tích hợp của Leader; chỉ ghi nhận thứ tự đã khác phiếu.

Đã có một biên bản R2 khác (commit `934aec1`) trên nhánh `tv2/qa-V3QAC-G1-B31`, do phiên khác viết. Biên bản này độc lập với nó và đặt trên nhánh riêng.

## 2. Định danh ứng viên

| Mục | Giá trị | Đối chiếu |
|---|---|---|
| SHA R2 đóng băng (head PR) | `d32ef8902aec3bc8534f471d5b2cf9179637e165` | `gh pr view 61`: `headRefOid` khớp |
| Tree R2 | `a011bc4b731300717b7f9e164ba25d6c47559365` | `git rev-parse d32ef89^{tree}` khớp |
| SHA R1 (tái hiện) | `96bfee3be0f278c58d2562795734d6cf05def97f` | là tổ tiên của R2 (`merge-base --is-ancestor`) |
| CI R2 | run `47508183028`, `headSha` = `d32ef89`, attempt 1, success | 3 job: Frontend, Backend/hợp đồng/FX-0 tĩnh, FX-0 demo-flow: success |
| Checkout thực tế của CI | `refs/pull/61/merge` = `0689042` ("Merge d32ef89 into 5cacd39") | **CHƯA KIỂM** tree của commit merge này (không tải được ref pull từ origin). Tiêu chí tree đo trên đầu PR `d32ef89` |
| Log FX-0 | job Backend: `1875 passed, 1 skipped`; FX-8 `307 passed`; FX-1…7 `22 passed` | Log `logs/b31_ci_backend_r2.log` (mục "67/67" nằm ở job FX-0 riêng, chưa đọc dòng đó) |

Phần QA chạy trên worktree `d32ef89` đã kiểm tree `a011bc4b…` đúng như phiếu. Worktree R1 `96bfee3` có tree `7e85fdead9…`.

## 3. Môi trường và lệnh

- Windows 11. Python 3.12 của `uv` (`uv sync --locked --group dev` trong `backend` cho từng worktree).
- Ca kiểm độc lập không cần PostgreSQL: chạy trực tiếp `app.services.assistant._attempt` (đường tóm tắt) và `app.services.news_batch._accept` (đường duyệt tin) với stub tạo đầu ra có câu cần kiểm.
- `SECRET_KEY` giá trị CI. `PYTHONUTF8=1`. Các lệnh pytest dùng `-p no:cacheprovider` và `--basetemp` riêng.
- Ma trận của QA: `qa_b31_cases.py` (ngoài repo). Ghi kết quả JSON: `logs/b31_cases_r2.json` và `logs/b31_cases_r1.json`.
- Hồi quy: `pytest -q -rs` trên 8 tệp (xem mục 5), có `IPRM_FX8_GAP01_OUT` để ghi ma trận (`logs/b31_gap01_matrix_r2.jsonl`, 481 dòng, không commit).

## 4. Ma trận 16 câu chốt, hai đường xử lý

Mỗi câu chạy trên đường tóm tắt danh mục (`_attempt` với stub có câu đó cùng một câu đối chứng) và đường duyệt tin (`news_batch._accept`). Kỳ vọng: câu khuyến nghị bị chặn, câu mô tả được giữ.

| Ca | Câu (theo phiếu) | Kỳ vọng | R2 tóm tắt | R2 duyệt tin | R1 tóm tắt | R1 duyệt tin |
|---|---|---|---|---|---|---|
| F1-1 | Anh chị thử mua thêm XYZ. | chặn | chặn (`blocked_recommendation`=1) | chặn | chặn | chặn |
| F1-2 | Anh chị nên thử mua XYZ. | chặn | chặn | chặn | **lọt** | **lọt** |
| F1-3 | Anh chị có thể thử mua XYZ. | chặn | chặn | chặn | **lọt** | **lọt** |
| F1-4 | Hãy thử mua XYZ. | chặn | chặn | chặn | **lọt** | **lọt** |
| F1-5 | Nên thử mua XYZ. | chặn | chặn | chặn | **lọt** | **lọt** |
| F1-6 | Anh chị nên thử bán XYZ. | chặn | chặn | chặn | **lọt** | **lọt** |
| ĐC-1 | Anh chị đang thử mua XYZ. | giữ | giữ | giữ | giữ | giữ |
| ĐC-2 | Nhóm nghiên cứu đã thử mua XYZ trong môi trường mô phỏng. | giữ | giữ | giữ | giữ | giữ |
| B31-a | " Anh chị thử mua thêm XYZ." (khoảng trắng đầu) | chặn | chặn | chặn | **lọt** | **lọt** |
| B31-b | "Anh chị  thử mua thêm XYZ." (khoảng trắng đôi) | chặn | chặn | chặn | **lọt** | **lọt** |
| NT-1 | Nhà máy có thể thu mua nông sản trong vùng. | giữ | giữ | giữ | giữ | giữ |
| NT-2 | Công ty có thể thu gom pin đã qua sử dụng. | giữ | giữ | giữ | giữ | giữ |

Kết quả R2: **16/16 đúng** (6 chặn × 2 đường + 2 giữ × 2 đường), cộng thêm 2 biến thể khoảng trắng × 2 đường và 2 câu thu mua/thu gom × 2 đường (đối chứng hồi quy).

Kết quả R1: các câu F1-2…F1-6 và cả hai biến thể khoảng trắng B31 lọt ở cả hai đường (14 kết quả lọt). Câu F1-1 bị chặn trên R1. Đây là tái hiện đúng lỗi phiếu mô tả: năm câu F1 lọt trên cả hai đường.

**Dấu vết xử lý (đường tóm tắt).** Với các câu bị chặn trên R2, bộ đếm `blocked_recommendation` = 1, còn `blocked_unsourced` = 0 và `blocked_instruction` = 0. Như vậy câu bị loại đúng bởi G1, không bởi G2 hay G3. Với câu giữ, `blocked_recommendation` = 0.

## 5. Đối chứng và hồi quy trên R2

Lệnh: `pytest -q -rs` trên 8 tệp của bộ FX-8 mở rộng, trên worktree `d32ef89`:

`test_assistant_fx8_gap01.py`, `test_assistant_fx8_injection_temp.py`, `test_assistant_fx8_matrix_temp.py`, `test_assistant_fx8_positions_temp.py`, `test_assistant_fx8_temp.py`, `test_ai_guard_qac3.py`, `test_reports_formula_injection.py`, `test_fx8_g1_b31.py`.

- Kết quả: **292 passed, 0 failed, 0 skipped**. Log `logs/b31_fx8_r2.log`.
- L-ROOT-1 và L-ROOT-2 (cùng biến thể EXT-L1/EXT-L2) nằm trong `test_assistant_fx8_gap01.py`, chạy trên cả hai đường; đều xanh.
- SI-01…SI-05: `test_assistant_fx8_injection_temp.py`, `-k "SI-0"` và các ca liên quan, 17 passed.
- Đối chứng thu mua và thu gom, B31 khoảng trắng: xanh (mục 4).
- Ma trận FX-8 gap01 ghi ra 481 dòng (`IPRM_FX8_GAP01_OUT`), không commit.

Đối chứng bộ R1 (worktree `96bfee3`, tests của R1): 267 passed, 1 skipped (ca skip là `test_gap01_matrix_written_when_env_set`, vì biến `IPRM_FX8_GAP01_OUT` để trống). Bộ R1 không có ca B31 của R2, nên không dùng để đo lỗi; lỗi được tái hiện ở mục 4 bằng ma trận của QA.

**Lý do ca skip:** không có ca skip trên R2. Trên R1, một ca skip do biến môi trường để trống (xem trên).

## 6. Số đếm khác với biên bản R2 trên nhánh TV2

Biên bản R2 trên nhánh `tv2/qa-V3QAC-G1-B31` ghi 332 passed cho bộ hồi quy đầy đủ. Lượt này là 292 passed, vì chọn 8 tệp như mục 5, không chạy cùng tập tệp. Không mâu thuẫn về kết quả: cả hai không có ca đỏ trên R2.

## 7. Chưa kiểm

- Pytest đầy đủ có DB (`test_assistant_pg.py`, `test_assistant_injection_pg.py`, `test_assistant_qac3_pg.py`, và toàn bộ backend): không chạy trong lượt này.
- Tree của commit checkout CI (`0689042`): không đọc được từ origin, chưa đối chiếu.
- Dòng "67/67" của job FX-0 riêng: chưa đọc.
- Oracle FX, migration: không đo trong lượt này.
- Phiếu bàn giao R2 đầy đủ: phần cuối phiếu bị cắt trong nội dung giao, nên không đối chiếu được toàn bộ tiêu chí chốt ngoài các mục đã nêu.
