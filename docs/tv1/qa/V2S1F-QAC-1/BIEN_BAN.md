# Biên bản QA độc lập · V2S1F-QAC-1 · PR #62 (chặn ghi giao dịch với chỉ số)

Ngày: 05/12/2026. Phiên QA độc lập; QA không phải tác giả PR. QA không sửa PR, không merge, không commit mã sản phẩm hay mã test. Biên bản này là tệp duy nhất của lượt.

## 1. Kết luận

**Verdict: PASS (có CHƯA KIỂM).**

- Q1 đến Q6 đều PASS trên đúng SHA đóng băng.
- Q2: test mới đỏ 5/5 trên bản sao `main`, xanh 5/5 trên SHA.
- Q3: bốn đường ghi đều bị từ chối với chỉ số, không tạo dòng giao dịch hay lệnh giấy; cổ phiếu đối chứng vẫn ghi được. QA rà thêm các đường khác (xem 5.3).
- Q4: cùng mã có cổ phiếu và chỉ số: giao dịch và nhập sao kê chọn đúng cổ phiếu, không báo `ambiguous_symbol`. QA viết ca riêng (tác giả chưa có).
- Q5: ca benchmark đạt trên SHA; ghép với #53 rồi chạy `test_tv3_v3s2b_benchmark_demo.py` cùng `test_benchmark_pg.py`: đạt.
- Q6: CI đúng SHA có một lượt, xanh đủ 3 job, FX-0 `67/67 bước PASS`. Hai lượt CI còn lại chưa có (xem mục 6).

## 2. Định danh

| Mục | Giá trị |
|---|---|
| PR | #62, nhánh `tv2/v2s-f-chan-giao-dich-chi-so` |
| SHA đóng băng | `ce3d6e98edec5080d946b11e857a7faec248b67c` |
| Tree | `06595144b4eb70ac74f89e45851245dea5dc80a2` |
| Nền `main` | `7a7d71137f9e7261904014aab36dd0437e482e5c` |
| Mốc ghép | #53 `63cc21b416b0a5b1e98264d398c48d4f129951ce`; #57 `6fc2e0df70395517fd2c3f20c8a52f34e540d532` |
| CI | run `47516605119`, `headSha` đúng SHA, event `pull_request`, attempt 1 `success` |

## 3. Môi trường

- PostgreSQL 17.12 riêng: container `iprm-qa-r62-pg17`, cổng `127.0.0.1:55640`. Dừng và xóa sau khi xong lượt. Không dùng cổng 5432 hay container khác.
- Mỗi lượt pytest một cơ sở dữ liệu, chạy tuần tự. `uv sync --locked --group dev` trong `backend` của từng cây.
- Ba cây tách rời (detached): SHA `ce3d6e9`; bản sao `main` `7a7d711` (chỉ thêm tệp test của PR để đo Q2); bản ghép SHA + #53 (merge cục bộ, không đẩy lên đâu).
- `SECRET_KEY` và mật khẩu PostgreSQL chỉ dùng cục bộ, không ghi vào biên bản.

## 4. Lệnh và thời gian (giờ máy QA, theo `logs/index.txt`)

| Lệnh | Bắt đầu | Kết thúc | rc | Kết quả |
|---|---|---|---|---|
| `pytest tests/test_tv2_index_not_tradable_pg.py` trên SHA | 12:19:44 | 12:20:18 | 0 | 5 passed |
| Cùng tệp trên bản sao `main` | 12:20:19 | 12:20:51 | 1 | 5 failed |
| Ca QA Q4 (`qa_q4_dual_test.py`) trên SHA | 12:22:41 | 12:23:02 | 0 | 2 passed |
| Cùng ca trên bản sao `main` | 12:23:03 | 12:23:24 | 1 | 2 failed, đều `ambiguous_symbol` |
| `pytest tests/test_benchmark_pg.py` trên SHA | 12:23:56 | 12:24:34 | 0 | 8 passed |
| `pytest tests/test_tv3_v3s2b_benchmark_demo.py tests/test_benchmark_pg.py` trên bản ghép SHA + #53 | 12:24:35 | 12:25:29 | 0 | 9 passed |
| `git merge-tree --write-tree` SHA với `main`, #53, #57 | — | — | 0, 0, 0 | xem 5.5 |
| `gh run view` job FX-0 của run `47516605119` | — | — | — | `Tổng hợp: 67/67 bước PASS.` |

Ghi chú: pytest chạy với `-p no:cacheprovider`, `--basetemp` riêng cho từng lượt, `PYTHONUTF8=1`.

## 5. Kết quả theo tiêu chí

### 5.1 Q1 · Phạm vi (PASS)

`git diff --stat 7a7d711 ce3d6e9`: 5 tệp, 163 dòng thêm, 5 dòng bớt:

- `backend/app/services/assets.py` (14 dòng)
- `backend/app/services/imports.py` (3 dòng)
- `backend/app/services/paper_trading.py` (3 dòng)
- `backend/app/services/portfolio_v2.py` (3 dòng)
- `backend/tests/test_tv2_index_not_tradable_pg.py` (tệp mới, 145 dòng)

- Không đổi OpenAPI, không migration (không tệp nào khớp `openapi`, `migrations`, `.yaml`, `.json` trong diff).
- Không thêm `skip` hay `xfail` trong diff.
- Không sửa tệp test cũ (chỉ có một tệp test, và là tệp mới).

### 5.2 Q2 · Test đỏ trên `main`, xanh trên SHA (PASS)

- SHA: `5 passed, 4 warnings in 9.88s`.
- Bản sao `main` (`7a7d711` cộng đúng tệp test): `5 failed`. Lỗi là assertion thật, không phải lỗi import. Ví dụ: `assert 201 == 422` (ghi được chỉ số) và `Right contains one more item: (2, 'unknown_symbol')` (import không báo lỗi dòng chỉ số).

### 5.3 Q3 · Bốn đường ghi (PASS)

Bốn đường ghi PR đóng, mỗi đường có ca đối chứng cổ phiếu:

| Đường | Mã đổi | Kiểm trong ca |
|---|---|---|
| Giao dịch v1 theo mã (`transactions.py`, `_find_asset` → `find_active_asset_by_symbol`) | `assets.py` | `buy` và `dividend` trên `IDXUS`: 422 `unknown_symbol`, số giao dịch `buy/sell/dividend` = 0; `STKUS` ghi được (201) |
| Giao dịch v2 theo `asset_id` (`portfolio_v2.py`) | `portfolio_v2.py` | 422 `unknown_asset`, đếm giao dịch = 0; `STKVN` ghi được |
| Nhập sao kê (`imports.py`, `_resolve_asset`) | `imports.py` | Dòng chỉ số báo `unknown_symbol` ở dòng 2, cổ phiếu dòng 3 hợp lệ |
| Lệnh giấy (`paper_trading.py`) | `paper_trading.py` | 422 `unknown_asset`, `select count(*) from paper_orders` = 0; `STKVN` đặt được |

Tự rà thêm các đường ghi khác (QA, không thuộc bốn đường của PR):

- Khớp lệnh giấy (`paper_trading.py`, dòng tạo `Transaction` từ lệnh đã khớp): lệnh chỉ tạo được với tài sản giao dịch được, nên không sinh giao dịch chỉ số mới.
- Nạp vốn giấy (`paper_groups.py`, `_seed_start_cash`): không có tài sản, không ảnh hưởng.
- CLI `seed-demo-v2` (`cli.py`): ghi giao dịch với mã cố định `MSA`, `AAPL`; tra `Asset.symbol` không lọc `asset_type`. Mã cố định không phải chỉ số, nên không phát sinh trong dữ liệu demo. Đây là điểm tồn tại trước PR, chưa được đo (xem mục 6).
- Không có API sửa (PATCH/PUT) giao dịch hay lệnh giấy trong `app/api`, nên không có đường đổi `asset_id` của giao dịch sau khi tạo.
- Danh sách theo dõi (`watchlists.py`) không ghi giao dịch.

### 5.4 Q4 · Cùng mã, cổ phiếu và chỉ số (PASS, ca do QA viết)

Ca QA: `DUALQA` là cổ phiếu trên `XNYS` và chỉ số trên `XSTC`; `DUALQB` cũng vậy cho đường nhập sao kê.

- SHA: `2 passed`. Giao dịch v1 `buy` theo mã `DUALQA` gắn đúng `asset_id` của cổ phiếu; nhập sao kê của `DUALQB` gắn đúng cổ phiếu, không lỗi.
- Bản sao `main`: `2 failed`, cả hai báo `422 ambiguous_symbol` (đây là hành vi cũ mà PR sửa).

### 5.5 Q5 · Chỉ số vẫn là chỉ số tham chiếu (PASS)

- SHA: `tests/test_benchmark_pg.py`: `8 passed`.
- Bản ghép SHA + #53 `63cc21b`: `tests/test_tv3_v3s2b_benchmark_demo.py` cùng `tests/test_benchmark_pg.py`: `9 passed`.

### 5.6 Q6 · CI và ghép (PASS, có CHƯA KIỂM)

- `git merge-tree --write-tree` (exit code):
  - SHA với `main` `7a7d711`: exit 0, tree `06595144…` (trùng tree SHA vì `main` đã nằm trong SHA).
  - SHA với #53 `63cc21b`: exit 0, tree `509b9add…`.
  - SHA với #57 `6fc2e0d`: exit 0, tree `24820db5…`.
- CI run `47516605119` (attempt 1), `conclusion: success`, đủ ba job:
  - `Frontend`: success.
  - `Backend, hợp đồng và FX-0 tĩnh`: success.
  - `FX-0 · demo-flow 67/67`: success. Dòng trong log job: `Tổng hợp: 67/67 bước PASS.` (log `logs/r62_ci_fx0_att1.log`, 1012 dòng).

### 5.7 Mục đo chưa làm

Xem mục 6.

## 6. CHƯA KIỂM

- **Q6, CI attempt 2 và attempt 3 của run `47516605119`:** API không có (404). Không suy ra kết quả của hai lượt đó.
- **Q3, đường CLI seed và tra `Asset.symbol` không lọc `asset_type`:** chưa viết ca đo. Không thuộc bốn đường của PR. Chỉ rà mã.
- **Q3, dữ liệu cũ:** PR không có migration. Nếu DB đã có giao dịch gắn chỉ số trước PR, PR không dọn chúng. Chưa đo (không có dữ liệu như vậy trong môi trường QA).
- **Q3, nhập sao kê:** ca chỉ kiểm lỗi dòng và dòng cổ phiếu hợp lệ; chưa đếm số giao dịch sau khi commit lô nhập có chỉ số.
- **Q5, ca benchmark có tham chiếu chỉ số trực tiếp:** chỉ chạy bộ test có sẵn; không tự viết ca.

## 7. Ghi chú

- Tệp ca QA `qa_q4_dual_test.py` (Q4) chỉ nằm trong bản sao làm việc của QA, không đưa vào nhánh này.
- Container `iprm-qa-r62-pg17` sẽ được dừng và xóa sau khi đẩy biên bản.
