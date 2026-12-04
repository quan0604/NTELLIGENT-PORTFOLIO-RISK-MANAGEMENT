# Biên bản QA chéo độc lập · V2S1A-QAC-1

**Verdict: PASS** cho PR #51 tại SHA đóng băng dưới đây, theo tiêu chí C1–C8. Có một phát hiện mức thấp (F1) không chặn merge nhưng nên có phiếu theo dõi.

| Mục | Giá trị |
| --- | --- |
| Vai | QA_TESTER độc lập, thay TV1 |
| PR / nhánh | #51 · `tv2/v2s1-pool-test` |
| SHA / tree | `f3f48f269c3462f5a756861bbec5269bcc2dfe1d` · `446e4882a504e4b27a81135b6ee1f984fd2631fd` |
| Base | `283497e63833094048ff059d8a4cc6753bed65ce` |
| CI | run 47315303972, kết thúc 04/12/2026 17:36 (giờ Việt Nam) |
| Thời gian đo | 04/12/2026, 17:53–18:27 (giờ Việt Nam, sau CI) |
| Nền tảng | Container Linux `python:3.12-slim-bookworm` (Python 3.12.16, kernel WSL2 6.6.87.2) trên máy chủ Windows 11, cài thêm `git`, uv 0.11.13; `uv sync --locked --group dev` |
| Cơ sở dữ liệu | PostgreSQL 17.12 riêng của lượt này, cổng 55933 |
| Thư viện chính | argon2-cffi 25.1.0, SQLAlchemy 2.1.8, pytest 9.2.0 |

Không sửa mã sản phẩm, không merge, không đổi trạng thái PR, không push vào nhánh PR.

## Tiêu chí (chốt 17:53:47, sau khi đọc mã, trước khi đo)

- **C1** HEAD, tree đúng; checkout sạch; diff base..SHA chỉ `backend/app/services/auth.py`.
- **C2** Toàn bộ `pytest -q` trên Linux: 0 failed, 0 error; ca skip phải giải thích được.
- **C3** Làm chậm hàm băm 1,5 s (lớn hơn `pool_timeout` 1,0 s), pool 1, giới hạn băm 2, 20 yêu cầu, ba loại tài khoản: base có 500 do `TimeoutError` ở mỗi loại; SHA PR chỉ 5×401 và 15×429. Ca `pool_smaller` 10 lượt đều đạt.
- **C4** Sai đồng thời cùng email: đúng 5×401 + 15×429; bộ đếm = 5; `locked_until` = lúc đó + 15 phút; audit đúng số dòng; đang khóa thì không đổi; hết hạn thì reset.
- **C5** Ba loại tài khoản: cùng ngưỡng, cùng thân phản hồi; trung vị thời gian max/min ≤ 1,25 hoặc chênh ≤ 25 ms, cho cả 401 và 429.
- **C6** Đang khóa, nhập đúng mật khẩu: 429, không cookie, không tạo phiên; kể cả khi khóa xảy ra lúc yêu cầu đúng đang băm.
- **C7** Vô hiệu trong lúc băm: nếu có phiên thì phiên đó bị 401 khi tài khoản còn bị vô hiệu. Đo thêm việc bật lại tài khoản, so với base, đánh giá mức riêng.
- **C8** Kịch bản vi sai base và PR cho mã phản hồi, trạng thái DB, audit giống hệt; nhánh vô hiệu có `actor_user_id` đúng; CI đúng SHA 3/3 job success, gồm job demo-flow 67/67.

## Kết quả

| Tiêu chí | Kết quả | Tóm tắt |
| --- | --- | --- |
| C1 | ĐẠT | HEAD và tree khớp; 1 tệp đổi, +16 −3; checkout với `core.autocrlf=false` |
| C2 | ĐẠT | **1833 passed, 1 skipped, 0 failed**, 1079,75 s (17:54:50–18:13:32). Skip: `test_assistant_fx8_gap01.py:257` do không đặt `IPRM_FX8_GAP01_OUT` |
| C3 | ĐẠT | Bảng dưới. `pool_smaller` 10 lượt × 3 ca = 30/30 (18:15:32–18:17:42) |
| C4 | ĐẠT | 10 vòng cho mỗi loại tài khoản |
| C5 | ĐẠT | Bảng dưới; PR còn sửa một chênh thời gian có sẵn ở base |
| C6 | ĐẠT | Khóa sẵn: 5/5 yêu cầu đúng mật khẩu nhận 429, 0 phiên mới. Khóa trong lúc băm: 10/10 vòng nhận 429, không cookie, 0 phiên mới |
| C7 | ĐẠT (kèm F1) | Đăng nhập trả 200; khi còn bị vô hiệu, `/auth/me`, `/portfolios`, `/auth/logout` đều 401 |
| C8 | ĐẠT | 33 bước vi sai, hai tệp kết quả giống hệt từng byte |

### C3 · Tái hiện lỗi gốc (bản chẩn đoán tạm)

| Loại tài khoản | Base: 401 / 429 / 500 | PR: 401 / 429 / 500 |
| --- | --- | --- |
| Không tồn tại | 5 / 5 / **10** | 5 / 15 / 0 |
| Đang hoạt động | 5 / 8 / **7** | 5 / 15 / 0 |
| Bị vô hiệu | 5 / 4 / **11** | 5 / 15 / 0 |

Mọi lỗi 500 trên base là `sqlalchemy.exc.TimeoutError` (QueuePool). Base là bản sao của SHA PR với `auth.py` thay bằng đúng blob của base (`f4f13548e2ce7031e51a5875c7a011645f23b9ae`).

### C4 · Bộ đếm khi sai đồng thời

Giới hạn băm 20, đặt barrier sau bước băm để 20 yêu cầu cùng tranh bước khóa hàng. Mỗi vòng gồm:

1. 20 sai đồng thời: 5×401, 15×429; bộ đếm 5; `locked_until` = +15 phút; audit 5 `login_failed`, 1 `max_attempts_reached`, 15 `attempt_while_locked`.
2. Sau 5 phút, 20 sai nữa: 20×429, `Retry-After` 600; bộ đếm và `locked_until` không đổi.
3. Đúng thời điểm hết hạn, 20 sai: lại 5×401, 15×429, mốc khóa mới.
4. Hết hạn, 1 sai: 401, bộ đếm 1, `locked_until` null.
5. Riêng tài khoản hoạt động: khóa lại, hết hạn, nhập đúng: 200, bộ đếm 0.

### C5 · Thân phản hồi và thời gian (uvicorn thật, 1 worker, đo tuần tự, xen kẽ ngẫu nhiên)

16 email mỗi loại; 80 mẫu 401 và 48 mẫu cho mỗi nhóm 429. Trung vị (ms):

| Nhóm | Bản | Không tồn tại | Hoạt động | Vô hiệu | max/min | Kết quả |
| --- | --- | --- | --- | --- | --- | --- |
| 401 | PR | 112,7 | 109,4 | 114,7 | 1,049 | đạt |
| 429, mật khẩu sai | PR | 112,2 | 122,6 | 116,7 | 1,093 | đạt |
| 429, mật khẩu đúng | PR | 106,6 | 106,2 | 106,1 | 1,005 | đạt |
| 401 | base | 103,6 | 107,5 | 108,6 | 1,049 | đạt |
| 429, mật khẩu sai | base | 100,2 | **12,0** | 108,9 | 9,08 | không đạt |
| 429, mật khẩu đúng | base | 102,8 | **11,2** | 100,4 | 9,18 | không đạt |

Tập (mã, thân trừ `request_id` và số giây chờ, tên header) giống nhau giữa ba loại; `retry_after_seconds` khớp header `Retry-After`. Không có 5xx trong log của hai lượt đo.

Ở base, tài khoản hoạt động đang khóa trả 429 nhanh hơn khoảng 9 lần, tức lộ được email nào là tài khoản hoạt động. PR xóa chênh lệch này (đổi lại, yêu cầu vào tài khoản đang khóa nay cũng tốn một lần băm, như hai loại kia).

Ghi nhận trung thực: lượt đo thời gian đầu tiên của SHA PR bị loại vì một tiến trình uvicorn cũ của chính lượt QA còn giữ cổng. Đã khởi động lại container chạy thử, đo lại cả hai bản trên database mới, xác nhận 16 tài khoản hoạt động và 16 bị vô hiệu ở mỗi bản.

### C8 · Hành vi giữ nguyên

- Kịch bản gồm đăng nhập đúng (email viết hoa, thừa khoảng trắng), sai, rehash, 7 lần sai rồi nhập đúng khi đang khóa cho ba loại tài khoản, hết hạn khóa, đăng nhập tài khoản vô hiệu. So mã, thân lỗi, tên header, thuộc tính cookie (giá trị đã che), bảng `users`, `login_attempts`, `sessions`, `audit_logs`. Tổng mã: 4×200, 20×401, 9×429. Base và PR giống hệt.
- Rehash: hash tham số yếu được nâng lên `m=65536,t=3,p=4`; đăng nhập lần sau vẫn 200.
- Nhánh vô hiệu: `auth.login_failed`, `reason=inactive`, `actor_user_id` đúng người dùng. Email không tồn tại: `actor_user_id` null.
- CI (API công khai của GitHub): run 47315303972, `head_sha` đúng, 3/3 job `success`; bước "Chạy demo-flow 67/67" `success`. `demo-flow.ps1` thoát khác 0 nếu có bước FAIL. **Giới hạn:** không đọc log job (cần đăng nhập) và không chạy lại demo-flow tại máy, nên con số 67 lấy theo tên job, chưa tự đếm.

## Phát hiện

### F1 · Mức thấp, mới do PR: thay đổi tài khoản commit trong lúc băm không được kiểm lại

PR đọc `is_active` và `password_hash` rồi kết thúc giao dịch trước khi băm. Sau khi lấy khóa hàng, mã dùng kết quả `password_ok` cũ và không xét lại hai trường này. Đo bằng cách ghi thẳng DB trong lúc yêu cầu đăng nhập đúng đang băm:

| Thao tác trong lúc băm | Base | PR |
| --- | --- | --- |
| Vô hiệu tài khoản | Lệnh ghi phải chờ đăng nhập xong. Phiên 401 khi bị vô hiệu; bật lại thì 200 | Đăng nhập 200. Phiên 401 khi bị vô hiệu; bật lại thì 200 |
| Vô hiệu **và thu hồi phiên** | Thu hồi bao được phiên mới; bật lại vẫn **401** | Phiên mới lọt khỏi thu hồi; bật lại thì **200** |
| Đổi `password_hash` và thu hồi phiên (đo thêm sau C7) | Phiên bị thu hồi: `/auth/me` **401** | Mật khẩu cũ đăng nhập 200, `/auth/me` **200** |

Vì sao không chặn merge: ở SHA này, trong `backend/app` không có API hay lệnh CLI nào vô hiệu tài khoản hoặc đổi mật khẩu của tài khoản đã có (ngoài rehash khi đăng nhập), nên chỉ xảy ra khi quản trị viên sửa DB đúng lúc một lần đăng nhập đang băm. C7 vẫn đạt vì phiên không dùng được khi tài khoản còn bị vô hiệu.

Đề xuất: sau `SELECT … FOR UPDATE`, nếu `is_active` đã tắt hoặc `password_hash` khác bản đã verify thì từ chối (401). Bắt buộc xử lý trước khi thêm chức năng vô hiệu tài khoản hoặc đổi mật khẩu. Tạm thời, khi sửa DB thủ công nên chạy lại lệnh thu hồi phiên sau vài giây.

### F2 · Quan sát, có sẵn ở base: đường rehash vẫn băm khi giữ kết nối và khóa hàng

Pool 1, `pool_timeout` 1,0 s, làm chậm `hash_password` 1,8 s: đăng nhập cần rehash trả 200, yêu cầu khác trả 500 `TimeoutError`, trên cả base và PR. Chỉ xảy ra khi tham số argon2 thay đổi. Chú thích "mọi lần băm đều chạy sau rollback" trong `login()` vì vậy chưa đúng với bước rehash.

## Lệnh đã chạy

```
git clone <repo công khai> v2s1a        # C:\iprm-w\qa\v2s1a
git config core.autocrlf false ; git checkout f3f48f269c3462f5a756861bbec5269bcc2dfe1d
docker.exe run -d --name iprm-qa-v2s1a-qac1-pg ... postgres:17 -p 55933
docker.exe run -d --name iprm-qa-v2s1a-qac1-run --network container:iprm-qa-v2s1a-qac1-pg -v <checkout>:/src:ro ... python:3.12-slim-bookworm
# biến thử như .github/workflows/ci.yml, đổi cổng 5433 thành 55933; mã chạy trên bản sao /work
uv sync --locked --group dev
uv run --locked pytest -q -rs -p no:cacheprovider
uv run --locked pytest -q -p no:cacheprovider tests/test_login_concurrency_pg.py -k pool_smaller     # 10 lượt
python -m pytest -q -s tests/test_zz_qac_diag.py     # bản sao tạm cho PR và base; không commit
python -m pytest -q -s tests/test_zz_qac_pw.py
python -m uvicorn app.main:app --workers 1 ; python timing.py
```

Trên base, ca chẩn đoán "khóa trong lúc băm" không áp dụng được (base giữ khóa hàng khi băm nên các yêu cầu sai không chen vào được; ca tự hết giờ chờ). Ca C4 dùng barrier chỉ chạy trên SHA PR vì cùng lý do.

## Dọn dẹp

Đã xóa hai container `iprm-qa-v2s1a-qac1-pg` và `iprm-qa-v2s1a-qac1-run`. Không `prune`, không `volume rm`; volume ẩn danh `cb0e2f5fc069…` của container PostgreSQL còn lại. Image `python:3.12-slim-bookworm` được tải cho lượt này và còn lại. Không đụng stack khác.
