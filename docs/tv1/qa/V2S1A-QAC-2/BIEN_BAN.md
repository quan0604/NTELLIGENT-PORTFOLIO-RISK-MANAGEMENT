# Biên bản QA V2S1A-QAC-2 · PR #58 (V2S-E: sửa dứt ca pool đăng nhập)

- PR: [#58](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/58), nhánh `tv2/v2s-e-pool-test`, tác giả: DO TV2 (phiếu V2S1A-IMP-2).
- Người kiểm: QA độc lập, phiên riêng, không phải tác giả, không viết mã hay test của PR.
- Thời gian kiểm: 2026-12-05, từ 03:30 UTC đến 05:45 UTC (10:30–12:45 giờ UTC+7).

> **Cập nhật lượt 2 (SHA `aeeeddc284656d65586596506002b295d4a62a55`):** verdict hiện hành là PASS cho Q1–Q8 đo trong phiếu; xem mục 9. Các mục 1–8 giữ nguyên kết quả lượt 1 (SHA `de8e27e`, FAIL ở Q6).

## 1. Kết luận lượt 1 (SHA `de8e27e`, giữ nguyên)

**FAIL**, do một tiêu chí: **Q6**. Bảy tiêu chí còn lại (Q1–Q5, Q7, Q8) đạt.

- **Q6 (FAIL):** mọi lần chờ tường minh trong T1b có timeout, nhưng vòng thoát của `with ThreadPoolExecutor(...)` (`tests/test_login_concurrency_pg.py`, dòng 275) gọi `shutdown(wait=True)` không có timeout. Khi một yêu cầu đăng nhập không bao giờ trả về, ca T1b treo: đã đo, không tự kết thúc sau 150 s và 240 s. Stack trace xác nhận luồng kiểm thử đứng ở `ThreadPoolExecutor.__exit__` → `join()`. Hậu quả: nếu xảy ra trên CI, job sẽ treo đến khi hết thời gian của job thay vì báo đỏ nhanh. Điều kiện kích hoạt là một yêu cầu đăng nhập treo ngoài pool, nên tác động thực tế thấp, nhưng tiêu chí đã chốt là "mọi lần chờ có timeout".
- **Đề xuất cho Leader (QA không sửa PR):** TV2 cho luồng thoát có timeout (ví dụ sau khi `release.set()`, không dùng `with` mà gọi `shutdown(wait=False, cancel_futures=True)` cho các future còn lại), rồi QA kiểm lại Q6. Hoặc Leader chấp nhận rủi ro này và ghi nhận.
- Không merge, không gắn tag, không sửa PR. Head PR vẫn là `de8e27e` tại thời điểm kết thúc kiểm.

## 2. Định danh SHA

| Mục | Giá trị |
|---|---|
| Head PR khi kiểm (khớp SHA đóng băng) | `de8e27e611c58bb1ad14b3d8fc632ffd699631bb` |
| Tree | `6d6dce2f064c014b196988d7c4ce093d4aa54b1a` |
| Nền | `597c658fce917b080091957a9feeed83fe755a67` (= `origin/main` khi kiểm) |
| Diff của PR | một tệp: `backend/tests/test_login_concurrency_pg.py` (+233 / −21) |
| Cây gộp (Q7) | `2e636f56ea55233a0f8c004ed957073d18c43515`, gộp `origin/tv2/v2s-c-cung-co-backend` (`603bd68`) với `de8e27e` |

## 3. Môi trường

- Windows 11; Docker Desktop 29.9.3.
- PostgreSQL 17.12 (image `postgres:17`) riêng, container `iprm-qa-v2s1a2-pg17`, cổng `127.0.0.1:55600` (cổng trống, không dùng 5432). Mỗi lượt pytest dùng một DB riêng, tạo mới trước khi chạy.
- Python 3.12.13, uv 0.11.13, pytest 9.2.0. `uv sync --locked --group dev` trong `backend`: thành công.
- Biến môi trường cho mọi lượt: `SECRET_KEY` (giá trị CI), `DATABASE_URL` = `DATABASE_URL_TEST` = `postgresql+psycopg://postgres:<mật khẩu tạm cục bộ>@127.0.0.1:55600/<tên DB>`, `PYTHONUTF8=1`, `--basetemp` riêng mỗi lượt, `-p no:cacheprovider`.
- Bộ nhớ: máy 15,5 GB, trống khoảng 0,3 GB lúc bắt đầu và khoảng 0,4 GB trong Q5, do nhiều stack Docker của phiên khác đang chạy. Không có lỗi nào do thiếu bộ nhớ, nhưng thời gian chạy biến thiên mạnh (xem Q5).
- Giới hạn CPU cho Q5: tiến trình pytest bị ghim vào 2 CPU bằng mặt nạ `ProcessorAffinity 0x3` (plugin pytest ngoài repo). Đã xác nhận bằng `GetProcessAffinityMask`: tiến trình `0x3`, hệ thống `0x3ffff` (18 CPU logic). PostgreSQL trong container không bị giới hạn. Đây không tương đương `--cpuset-cpus 0,1` của tác giả trên container Linux.
- Mọi thử nghiệm đổi mã (mutation) làm trên bản clone tạm trong thư mục tạm, không commit, không đẩy lên; mỗi lần đổi đều kiểm `git diff` trước khi chạy và khôi phục bằng `git checkout` sau khi chạy.

## 4. Kết quả từng tiêu chí

| Tiêu chí | Kết quả | Verdict |
|---|---|---|
| Q1 | Diff chỉ một tệp; assertion, `BURST`, `HASH_LIMIT`, pool không đổi; không skip/xfail/chạy lại; `pool_timeout` đổi đúng 1,0 s → `DB_POOL_TIMEOUT_SECONDS` | PASS |
| Q2 | T1a đỏ 5/5 trên `auth.py` của `60343686^1`; ca `locked` đỏ vì lý do khác; main xanh 5/5 | PASS |
| Q3 | Thêm `db.execute(text("select 1"))` trước `login_slot`: T1b đỏ 3/3; main xanh 3/3 | PASS |
| Q4 | Một commit chậm 1,3 s: ca cũ trên `origin/main` đỏ 3/3 với `{429: 14, 401: 5, 500: 1}`; ca mới xanh 3/3 | PASS |
| Q5 | 30/30 lượt liên tiếp, rc=0, mỗi lượt 13 passed, 0 lỗi, CPU giới hạn 2 | PASS |
| Q6 | Mọi wait tường minh có timeout, nhưng vòng thoát `ThreadPoolExecutor` không có timeout; ca treo khi một yêu cầu không trả về | **FAIL** |
| Q7 | `merge-tree` thoát 0; trên cây gộp, 16 passed (13 ca PR + 3 ca `test_tv2_login_race_pg.py`) | PASS |
| Q8 | Run CI `47460791804`: attempt 1, 2, 3 đều `success`, cả 3 job đều `success`; log backend attempt 1 và 3 đều có "1850 passed, 1 skipped" | PASS (xem mục CHƯA KIỂM) |

### Q1 · Diff, assertion, pool

- `git diff --name-only 597c658 de8e27e` chỉ trả về `backend/tests/test_login_concurrency_pg.py`.
- Assertion của ca loạt đăng nhập vẫn là `Counter({401: MAX_ATTEMPTS, 429: BURST - MAX_ATTEMPTS})` = `{401: 5, 429: 15}`. Các hằng số: `MAX_ATTEMPTS = 5`, `BURST = 20`, `HASH_LIMIT = 2`, `TINY_POOL_SIZE = 1`, `max_overflow=0`. Không đổi.
- `grep -niE "skip|xfail|rerun|flaky"` trên tệp: không có kết quả.
- `TINY_POOL_TIMEOUT` đổi từ `1.0` sang `float(DB_POOL_TIMEOUT_SECONDS)`; giá trị sản phẩm `DB_POOL_TIMEOUT_SECONDS = 10` (`backend/app/db/session.py:25`).
- Baseline trên SHA đóng băng: `pytest -q tests/test_login_concurrency_pg.py` → **13 passed** (30,75 s).

### Q2 · T1a trên mã trước #51

- Lệnh: thay `backend/app/services/auth.py` bằng `git show 60343686^1:backend/app/services/auth.py`, rồi `pytest -k test_password_hash_runs_without_a_held_connection`.
- Kết quả: **5 failed**.
  - `unknown`, `inactive`, `wrong_password`, `correct_password`: lúc băm, luồng giữ 1 kết nối và pool đang mượn 1 kết nối (`('unknown', [('burn_password_check', 1, 1)])`, tương tự cho các ca còn lại).
  - `locked`: đỏ vì lý do khác. Mã cũ không gọi hàm băm nào khi tài khoản đang khóa (`locked: không có lần băm nào, ca không kiểm được gì`, `seen = []`). Ca này không đo được việc giữ kết nối trên mã cũ.
- Trên SHA đóng băng (main): T1a xanh 5/5.

### Q3 · T1b khi thêm một truy vấn trước `login_slot`

- Mutation: thêm `from sqlalchemy import text` và dòng `db.execute(text("select 1"))` ngay trước `with login_slot(settings):` trong `backend/app/api/v1/auth.py`.
- Kết quả: **3 failed**. Thông báo mẫu: `unknown: {'arrived': 20, 'hashing': 2}, đang mượn 18, Counter({429: 15, 401: 5})`.
- Trên SHA đóng băng (không mutation): T1b xanh 3/3.
- Lưu ý về một lượt bị loại: lần chạy đầu tiên của Q3 không áp dụng được mutation (máy không có lệnh `python3`) nên T1b xanh 3/3 trên mã gốc, không có giá trị. Lần đó đã bị loại, log đổi tên thành `INVALID_q3_no_mutation_applied.log` và không dùng. Lần đo hợp lệ được chạy lại sau khi kiểm `git diff`.

### Q4 · Commit chậm 1,3 s trong loạt đăng nhập

- Cách chèn: plugin pytest ngoài repo (không commit). Plugin đăng ký sự kiện `commit` lên engine nhỏ (`pool_size=1`, `max_overflow=0`), chỉ kích hoạt khi (a) đang chạy ca `test_connection_pool_smaller_than_burst_*` và (b) luồng đang nằm trong `auth_service.login`. Mỗi ca đúng một lần `sleep(1.3)`; plugin ghi log số lần kích hoạt.
- Ca cũ (tệp test lấy từ `origin/main` = `597c658`, `pool_timeout` 1,0 s): **3 failed**, cả ba `Counter({429: 14, 401: 5, 500: 1})`. Log: `fired=1` cho mỗi ca.
- Ca mới (tệp test của PR): **3 passed** với cùng cách chèn. Log: `fired=1` cho mỗi ca.

### Q5 · 30 lượt liên tiếp, CPU giới hạn 2

- Lệnh mỗi lượt: `pytest -p qa_affinity -q tests/test_login_concurrency_pg.py` trong `backend`, DB mới cho mỗi lượt.
- Giờ bắt đầu lượt 1: 03:38:49 UTC. Kết thúc lượt 30: 05:37:07 UTC.
- Kết quả: **30/30 rc=0**, mỗi lượt **13 passed**, **0 lỗi**, cả 30 dòng `affinity_set_ok=1 process_mask=0x3`.
- Thời gian pytest: 29 lượt từ 33 s đến 110 s; lượt 23 là 325 s (có một cảnh báo pydantic `alias` không thuộc tệp này).
- Thời gian thành tường (gồm tạo DB và migration): nhiều lượt 60–150 s. Lượt 25 ghi 3710 s, nhưng pytest chỉ chạy 110 s; khoảng trống giữa 04:30 và 05:31 UTC chưa xác định được nguyên nhân (nghi máy bị tạm ngưng hoặc quá tải bộ nhớ, không kiểm chứng được). Số liệu này được giữ nguyên, không bỏ.
- Lượt 1 của vòng đầu bị loại: lúc đó mặt nạ CPU chưa áp dụng được (lỗi khai báo kiểu `ctypes`, `set_ok=0`). Vòng lặp đã được dừng và chạy lại từ lượt 1 sau khi sửa. Tóm tắt hợp lệ nằm trong `q5_summary`, không dùng log cũ.

### Q6 · Mọi lần chờ trong T1b có timeout

Kiểm tĩnh (grep `wait|acquire|result|join|Event|Condition|sleep|shutdown` trên tệp):

- `release.wait(WAIT_TIMEOUT)` trong hàm băm giả (`blocked`): có timeout 20 s.
- `gate.wait_for(..., timeout=WAIT_TIMEOUT)`: có timeout 20 s.
- `future.result(timeout=WAIT_TIMEOUT)`: có timeout 20 s.
- `with ThreadPoolExecutor(max_workers=BURST) as pool:` (dòng 275): vòng thoát gọi `shutdown(wait=True)`, **không có timeout**.
- Trong `login_slot` (`backend/app/api/deps.py:121`, mã sản phẩm): `slots.acquire()` không có timeout. Đường này được giới hạn trong thực tế vì ca đã `release.set()` sau khi chờ, nên không ảnh hưởng kết luận.

Kiểm động (mutation tạm, không commit): chèn `import time as _qa_t; _qa_t.sleep(10**6)` trước `login_slot`, chạy `-k "test_requests_waiting and unknown"`:

- Lần 1, `timeout 240`: không kết thúc, bị giết sau 240 s (rc=124).
- Lần 2, `-o faulthandler_timeout=60`, `timeout 150`: không kết thúc, bị giết sau 150 s (rc=124). Dump stack lúc 60 s: luồng kiểm thử đứng ở `tests/test_login_concurrency_pg.py` dòng 275, trong `ThreadPoolExecutor.__exit__` → `shutdown` → `threading.join`. Các luồng yêu cầu đứng ở `login_user` dòng chèn `sleep`.
- Tiến trình còn sót được dọn theo PID, không ảnh hưởng máy khác.

### Q7 · Gộp với `origin/tv2/v2s-c-cung-co-backend`

- `git fetch origin tv2/v2s-c-cung-co-backend` → `603bd68`.
- `git merge-tree --write-tree origin/tv2/v2s-c-cung-co-backend de8e27e611c58bb1ad14b3d8fc632ffd699631bb` → **exit 0**, tree `2e636f56ea55233a0f8c004ed957073d18c43515`.
- Tham khảo: gộp với `origin/main` cũng exit 0 (tree `6d6dce2f…`, trùng tree PR).
- Gộp không chạm `pyproject.toml` hay `uv.lock`. Cây gộp được xuất ra thư mục riêng bằng `git archive`, `app` import từ cây gộp (đã kiểm).
- Chạy `pytest tests/test_login_concurrency_pg.py tests/test_tv2_login_race_pg.py` trên cây gộp: **16 passed**, rc=0 (13 ca PR đều đạt, 3 ca race đạt).

### Q8 · CI trên SHA đóng băng

- `gh run list --commit de8e27e…`: một run, `47460791804`, workflow `ci`, event `pull_request`.
- `gh api .../runs/47460791804/attempts/{1,2,3}`: cả ba attempt `completed` / `success`. Mỗi attempt có 3 job, cả 3 `success`:
  - Backend, hợp đồng và FX-0 tĩnh;
  - Frontend;
  - FX-0 · demo-flow 67/67.
- Log job backend, attempt 1 và 3: `1850 passed, 1 skipped` (attempt 1: 481 s; attempt 3: 576 s). Không có dòng FAILED.
- Không có lượt đỏ nào trên SHA này.

## 5. Điểm tác giả nêu, QA đối chiếu

1. **T1b dùng pool `BURST` kết nối:** đúng. Với mutation Q3, số kết nối đang mượn lộ ra là 18 (thay vì hết thời gian chờ).
2. **Ca `locked` của T1a đỏ trên mã cũ:** đúng. Lý do là mã cũ không băm khi khóa (`seen = []`), không phải do giữ kết nối.
3. **Thí nghiệm đỏ chạy trên Windows, lặp chỉ cho ca xanh:** QA đã chạy đỏ trên Windows (Q2, Q3, Q4) và lặp 30 lượt xanh trên Windows với CPU giới hạn bằng affinity. Không chạy trên container Linux.

## 6. Ghi chú ngoài phạm vi

- Lỗi hết pool hiện trả 500 (tác giả đã nêu). Không kiểm trong phiếu này.
- Đường rehash giữ kết nối và khóa hàng thuộc PR #57. Không kiểm.
- Giới hạn của `login_slot` (không timeout ở `acquire`, `backend/app/api/deps.py:121`): mã sản phẩm, không thuộc phạm vi QA; liên quan đến điểm Q6.

## 7. CHƯA KIỂM

- Q6: chỉ đo đường treo trên ca `[unknown]`. Hai ca `active`, `inactive` dùng cùng đường mã thoát, nên chưa đo riêng.
- Q8: attempt 2 chỉ đọc kết luận và 3 job, chưa đọc log backend của attempt 2. Ca "1 skipped" trong log CI chưa xác định là ca nào; tệp PR không có `skip`.
- Thời gian giữ kết nối trên runner GitHub: không đo, ngoài phạm vi.
- Chạy trên container Linux với `--cpuset-cpus` như tác giả: không làm.

## 8. Lệnh tái lập (rút gọn)

```bash
git clone https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT.git && cd NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT
git checkout --detach de8e27e611c58bb1ad14b3d8fc632ffd699631bb    # tree 6d6dce2f…
docker run -d --name iprm-qa-v2s1a2-pg17 -e POSTGRES_PASSWORD=<tạm> -p 127.0.0.1:55600:5432 postgres:17
cd backend && uv sync --locked --group dev
export SECRET_KEY=ci-only-secret-key-0123456789abcdef DATABASE_URL='postgresql+psycopg://postgres:<tạm>@127.0.0.1:55600/<db mới>' PYTHONUTF8=1
export DATABASE_URL_TEST="$DATABASE_URL"
uv run --locked pytest -p no:cacheprovider --basetemp=<thư mục tạm mới> -q tests/test_login_concurrency_pg.py     # baseline: 13 passed
```

Q2–Q4 và Q6 dùng mutation tạm trên `app/services/auth.py`, `app/api/v1/auth.py` hoặc tệp test lấy từ `597c658`, mỗi lần đều khôi phục bằng `git checkout`. Q5: 30 lượt với plugin affinity `0x3` ngoài repo.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

## 9. Lượt 2 · SHA `aeeeddc284656d65586596506002b295d4a62a55` (sau khi TV2 sửa Q6)

**Kết luận lượt 2: PASS** cho Q1–Q8 đo trong phiếu. Q6 đạt trên T1b: hai kịch bản treo đã kết thúc trong thời gian chặn thay vì treo. Phần giới hạn còn lại được ghi ở mục CHƯA KIỂM.

### 9.1 Định danh

- Head PR #58 khi kiểm: `aeeeddc284656d65586596506002b295d4a62a55` (khớp SHA đóng băng của lượt 2), tree `08a7c0ebc186862d228dd5d431219046610b087a`, nền `597c658fce917b080091957a9feeed83fe755a67`.
- Diff so với `de8e27e`: chỉ `backend/tests/test_login_concurrency_pg.py` (+46 / −19). `pyproject.toml` và `uv.lock` không đổi.
- Giờ kiểm lượt 2: từ 06:18 UTC (baseline) đến 06:58 UTC (kết thúc Q5), Q7 ngay sau đó.
- Môi trường: PostgreSQL 17.12 riêng, container `iprm-qa-v2s1a2-pg17`, cổng `127.0.0.1:55610`. Cổng 55600 đang được một phiên QA khác dùng nên không dùng chung. Mỗi lượt pytest một DB mới. Tác giả báo đang chạy pytest đầy đủ trên cùng máy; QA không xác minh thời điểm chồng lấn với Q5.

### 9.2 Bảng kết quả lượt 2

| Tiêu chí | Cách đo | Kết quả | Verdict |
|---|---|---|---|
| Q1 | diff; grep `skip/xfail/rerun`; hằng số; baseline | Baseline 13 passed. Assertion `{401: 5, 429: 15}`, `BURST` 20, `HASH_LIMIT` 2, pool 1 không đổi. Không có skip/xfail/rerun. `pool_timeout` của ca loạt = `DB_POOL_TIMEOUT_SECONDS` (10 s) | PASS |
| Q2 | T1a trên `auth.py` của `60343686^1` | 5 failed: 4 ca lúc băm thread giữ 1 kết nối, pool đang mượn 1; `locked` đỏ vì không có lần băm nào (`seen = []`) | PASS |
| Q3 | Thêm `select 1` trước `login_slot` | 3 failed: `arrived 20, hashing 2`, đang mượn 18, `{429: 15, 401: 5}` | PASS |
| Q4 | Một commit chậm 1,3 s, chỉ trong `login()` của ca burst | Ca cũ trên `origin/main`: 3 failed, mỗi ca `{429: 14, 401: 5, 500: 1}`. Ca mới: 3 passed. `fired=1` cho mỗi ca | PASS |
| Q5 | 30 lượt liên tiếp, pytest ghim 2 CPU bằng affinity `0x3` | 30/30 rc=0, 13 passed mỗi lượt, 0 lỗi; affinity `0x3` cả 30 lượt; 06:24:39 → 06:58:21 UTC; thời gian pytest 29,5–59,0 s. Đo lại, không kế thừa lượt 1 | PASS |
| Q6 | Kịch bản A: treo trước `login_slot`. Kịch bản B: treo khi đang giữ chỗ băm (mutation tạm, không commit) | A: `1 failed in 45 s`, `20 yêu cầu không trả về sau 20 s`, `arrived 0`. B: `1 failed in 45 s`, `arrived 20, hashing 0`, cùng thông điệp. Không treo | PASS |
| Q7 | `git merge-tree --write-tree origin/tv2/v2s-c-cung-co-backend aeeeddc…` (`603bd68`) | exit 0, tree `c36c3b30b5fea1c38ec130dcc92d649d17b54ab3`. Trên cây gộp: 16 passed (13 ca PR + 3 ca `test_tv2_login_race_pg.py`) | PASS |
| Q8 | CI run `47486363159`, mọi attempt | Attempt 1: success, 3/3 job xanh. Attempt 2: success, 3/3 job xanh. Log backend cả hai: `1850 passed, 1 skipped`, không có FAILED | PASS |

### 9.3 Chi tiết Q6 lượt 2

- Lệnh: `pytest -q tests/test_login_concurrency_pg.py -k "test_requests_waiting and unknown"`, có mutation tạm `import time; time.sleep(10**6)` ở một trong hai vị trí, `timeout` ngoài 240 s.
- Kịch bản A (trước `login_slot`): tiến trình kết thúc sau 68 s wall (pytest 45,2 s), không bị giết. Thông điệp: `20 yêu cầu không trả về sau 20 s; unknown: {'arrived': 0, 'hashing': 0}, đang mượn 0`.
- Kịch bản B (trong `login_slot`, sau khi giữ chỗ): tiến trình kết thúc sau 72 s wall (pytest 45,4 s). Thông điệp: `arrived 20, hashing 0`, cùng loại lỗi.
- So với lượt 1 (cùng kịch bản A, SHA `de8e27e`): khi đó không kết thúc sau 150 s và 240 s (mục 4, Q6). Lượt 2 đã khắc phục đúng điểm này.
- Lưu ý: luồng yêu cầu treo là daemon nên không chặn việc thoát tiến trình pytest; đã xác nhận bằng việc pytest thoát bình thường.

### 9.4 CHƯA KIỂM (lượt 2)

- Q6 cho T1a, ca loạt đăng nhập và ca giới hạn băm: không đo kịch bản treo. Tác giả tự nêu các ca này vẫn chờ không hạn nếu mã sản phẩm treo.
- Bộ pytest đầy đủ của backend và FX-0 demo-flow: không chạy trên máy này; chỉ đọc kết quả CI (mục Q8).
- Ca "1 skipped" trong log CI chưa xác định được là ca nào; tệp PR không có `skip`.
- Kiểm trên container Linux với `--cpuset-cpus` như tác giả: không làm. Q5 dùng affinity Windows.

### 9.5 Khuyến nghị QA (lượt 2)

- Theo các tiêu chí đã chốt, PR #58 ở SHA `aeeeddc` đạt Q1–Q8. Phần giới hạn ở mục 9.4 cần Leader xác nhận chấp nhận hoặc yêu cầu TV2 xử lý tiếp trước khi merge.
- QA không merge, không gắn tag, không sửa PR.
