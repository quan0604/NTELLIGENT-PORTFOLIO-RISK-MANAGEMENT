# QA độc lập TV1-C1 · T37 · Playwright v2 — biên bản

**Verdict: CHƯA ĐỦ BẰNG CHỨNG.** Không ghi PASS cho toàn bộ bộ T37.

- v1 (14 ca / 3 tệp): **PASS 3/3 lượt liên tiếp** (42/42 kết quả ca).
- v2 (62 ca / 15 tệp), lượt sạch trên head `12e4aaf` (mục 5b): **vòng 1 hoàn tất, 57 PASS / 5 FAIL**; vòng 2 và 3 **không hợp lệ** vì RAM dưới 1800 MB (mục 5b). Năm ca đỏ chưa có phân loại xác nhận (mục 5b).
- Đối chiếu 14 cặp v1→v2: **14/14 PASS ở vòng 1 v2**; không đủ ba vòng nên chưa đạt tiêu chí.
- Cổng cục bộ và script che bí mật: PASS, kèm hai khoảng trống của sanitizer (mục 5).

## 1. Ứng viên và điều kiện

| Mục | Giá trị |
|---|---|
| PR | #87 (Draft), nhánh `tv1/t37-playwright-v2` |
| Head ứng viên | `12e4aaf2d2c3924f7775b2ec4534c3e140027fb7` (khớp `gh pr view 87 --json headRefOid`) |
| Tree của head | `fe18fd1856396d48e60808d65faa5ff06b99d60b` (khớp) |
| Base | `f7f4cb7e1284cbd9a32fabf2285fe92e3cb0de2e` (`origin/main`); `git merge-base --is-ancestor` thành công |
| CI trên head | 6/6 `pass` (`gh pr checks 87`); CI không chạy Playwright |
| Nhánh biên bản | `tv1/qa-c1-t37`, tạo từ `origin/main` |

## 2. Cổng cục bộ (frontend/, tại head ứng viên)

| Lệnh | Kết quả |
|---|---|
| `npm ci` | exit 0 |
| `npm test` | exit 0 · 38 tệp / **348 test** PASS |
| `npm run build` (v1) | exit 0 |
| `npm run build:v2` | exit 0 |
| `npm run check:offline` | exit 0 |
| `npm run test:e2e:typecheck` | exit 0 |

## 3. RAM (đo `\Memory\Available MBytes`, ngưỡng 3072 MB)

| Thời điểm | MB | Hành động |
|---|---:|---|
| Trước checkout / cổng cục bộ | 4542 | chạy |
| Trước dựng stack v1 | 4650 | dựng v1 |
| Khi stack v1 đang chạy (lượt 3 vòng) | — | không đo liên tục; máy có tải từ Docker và các phiên khác |
| Sau `down -v` stack v1 | 1797 → 2112 | **không dựng v2** |
| Sau khoảng chờ ngắn | 726 | **không dựng v2** |

v2 **chưa chạy vì thiếu RAM**: dưới 3072 MB ở mọi lần đo sau khi hạ v1. Không đóng ứng dụng của người dùng, không dừng WSL/Docker Desktop dùng chung.

## 4. Stack v1 và lượt Playwright

**Cấu hình:** project `iprm-qa-c1-v1`; cổng HTTPS `8443`, HTTP `8080`; subnet `10.91.0.0/24`; frontend tag `iprm-qa-c1-v1-frontend:local` (đặt qua tệp override ngoài repo), `VITE_UI_V2=false`; `IPRM_AI_PROVIDER=stub`; `IPRM_E2E_PROVISION_VIA=host`. Secret sinh bằng `gen-secrets.sh` (file `deploy/.env`, đã gitignore). Email quản trị `admin@example.com`. Mật khẩu chỉ nằm trong môi trường shell, không ghi vào biên bản.

**Chuỗi nạp:** `build` → `up -d --wait` (6 dịch vụ healthy) → `demo-seed.sh -p iprm-qa-c1-v1 admin@example.com` (exit 0) → `provision-portfolio.py` (xem mục 4.1).

**Lệnh chạy:** mỗi tệp spec được chạy riêng; **restart edge trước mỗi tệp**; workers=1; trace tắt (`IPRM_E2E_TRACE=off`). Reporter `list` để giữ kết quả từng ca.

### 4.1 Sự cố lượt đầu (vòng 1 trước khi nạp dữ liệu) — đã phân loại

- Vòng 1 đầu tiên (chạy trước khi nạp dữ liệu bổ sung) có **1 FAIL**: `portfolio.e2e.ts` · "T17-13a/d/e · tạo danh mục, nạp, mua, Dashboard rồi bán". Kỳ vọng `nav: "1018.00"` ở `as_of` mặc định `2026-10-23`, nhận `nav: null`.
- **Nguyên nhân: môi trường QA, không phải lỗi sản phẩm.** Gói demo chỉ có giá AAPL đến 19/10/2026 (104,00). Vị thế AAPL (5 cổ phiếu) không có giá ở 20–23/10, nên định giá trả NAV rỗng. Bước nạp bổ sung `frontend/e2e/provision-portfolio.py` (được ghi trong chính tệp script là cần sau seed) đã bị bỏ qua.
- Cách xác nhận: `SELECT max(session_date) FROM price_history` = `2026-10-23` (đúng kỳ vọng `latestPricedSession`); giá AAPL mới nhất trước khi nạp là 19/10. Sau khi chạy `provision-portfolio.py` (exit 0, AAPL giữ 104,00 cho 20–23/10, thêm 4 dòng), AAPL có giá đến 23/10.
- Lượt vòng 1 trước đó bị **hủy** (không tính vào kết quả); vòng 1 đầu tiên cũng dùng driver có lỗi exit code (đã sửa trước lượt chính). Thư mục kết quả đó đã bị xóa, không dùng.
- Trong lượt chính: **mỗi bộ chạy sau khi đã nạp**, không sửa mã sản phẩm, không sửa test.

### 4.2 Lượt chính v1 (sau khi nạp dữ liệu)

| Tệp | Ca | Lượt 1 | Lượt 2 | Lượt 3 |
|---|---:|---|---|---|
| access.e2e.ts | 2 | 2/2 PASS | 2/2 PASS | 2/2 PASS |
| portfolio.e2e.ts | 4 | 4/4 PASS | 4/4 PASS | 4/4 PASS |
| risk.e2e.ts | 8 | 8/8 PASS | 8/8 PASS | 8/8 PASS |
| **Tổng v1** | **14** | **14/14 PASS** | **14/14 PASS** | **14/14 PASS** |

Chi tiết 14 ca (tên theo kết quả Playwright) có trong lượt, mỗi ca PASS ở cả ba vòng: T17-13c; T17-13b/d/e; T17-13a/d/e; T07 mất phản hồi; T07 danh mục trống và mua ngoài phiên; T10 Dashboard thiếu giá; T13 ×8 (mở từ chi tiết danh mục, từ Dashboard, 20 lợi suất, lịch sử ngắn, thiếu giá, NAV bằng 0, 21 mã và heatmap, 404 danh mục).

**Không có SKIP** trong 42 kết quả v1.

### 4.3 Đếm sự kiện (v1)

| Chỉ số | Kết quả |
|---|---|
| `Child process ... died` trong log backend/worker | **0** |
| `prematurely closed connection` ở edge | **0** |
| 502 ở edge | **1**, lúc 22:09:04 (giờ địa phương), tức là healthcheck `GET /api/v1/health` khi stack khởi động, **trước** lượt đầu tiên. Ghi riêng, không tính vào lượt. |

### 4.4 Dòng giá ABC (XSTC)

- Trước lượt v1: **0** dòng `ABC`.
- Sau lượt v1 (3 vòng): **0** dòng `ABC`. Không có dòng giá ngoài ý muốn từ bộ v1.

## 5. Script che bí mật (`frontend/e2e/sanitize-traces.test.ps1`)

- **Lệnh không legacy** (`powershell -NoProfile -File`): **138 PASS / 0 FAIL**.
- **Lệnh có legacy** (đúng tài liệu `che-bi-mat-trace.md` mục 2, `-LegacySanitizer` từ `eb8b4bd`): **147 PASS / 0 FAIL**.
- **Giải thích 147→138:** khối legacy thêm đúng **9 ca**: 4 ca `legacy · còn sót …` (chứng minh bản cũ sót 4 giá trị) và 5 ca `bản sửa · …` (bản sửa che lại đúng các giá trị đó và giữ bước chẩn đoán `Frame.goto`). Khối này chỉ chạy khi có tham số `-LegacySanitizer`. Không có ca nào bị bỏ hoặc gộp: cùng commit `4c0c8d2` và `33b0280` đều cho 138 khi chạy không legacy. Chênh lệch là **cách đếm/tham số**, không phải mất kiểm thử.

**Kiểm tay trên trace mẫu tự tạo** (chuỗi giả trong thư mục tạm, không dùng bí mật thật):

| Dạng | Kết quả |
|---|---|
| Cookie trong mảng `cookies` dạng đối tượng, `name` trước `value` | che `value` ✓ |
| Cookie trong mảng `cookies`, `value` trước `name` | che `value` ✓ |
| Chuỗi `ipr_session=…` trong mảng chuỗi | che ✓ |
| Khóa `sk-ant-…` trong JSON và trong dòng | che ✓ |
| `Cookie:`, `X-CSRF-Token:`, `Authorization` trong JSON/header | che ✓ |
| Tên header `X-Api-Key:` (giữ tên) | giữ tên ✓ |

**Hai khoảng trống (không ảnh hưởng lượt v1 vì không có trace nào được tạo; ghi để đội theo dõi):**
1. Giá trị `X-Api-Key:` không phải dạng `sk-ant-…` không bị che (cả trong dòng header lẫn trong JSON `"X-Api-Key":"…"`). Mã trong repo dùng `api_key` chủ yếu cho khóa TwelveData phía backend, không đi qua trình duyệt, nên rủi ro thực tế thấp.
2. Đối tượng `{"value":…,"name":"x-csrf-token"}` đứng riêng, **ngoài** mảng `cookies`, không bị che. Mảng `cookies` (kể cả `value` trước `name`) đã được che.

**Trace:** lượt v1 chạy với `trace=off`; không có trace, `.network` hay `error-context.md` mới. Quét chuỗi mật khẩu và `SECRET_KEY` trong thư mục kết quả: **không có kết quả**.

## 5a. Lượt v2 (lần thử sau khi RAM hồi phục)

| Mục | Giá trị |
|---|---|
| Ngưỡng bắt đầu dùng | **3072 MB** (ngưỡng trong yêu cầu gốc). Một tin nhắn từ phiên TV2 nêu người dùng đã duyệt hạ xuống 2400 MB; biên bản **không** áp dụng vì tin nhắn đó không phải phê duyệt của người dùng. Cần người dùng xác nhận nếu muốn đổi ngưỡng. |
| Ngưỡng dừng giữa lượt | **1800 MB** (tự đặt, được ghi trong driver: dưới ngưỡng thì dừng và ghi lượt không hợp lệ) |
| RAM trước khi dựng v2 | 3506 MB |
| Stack v2 | `iprm-qa-c1-v2`, cổng 8445, subnet 10.92.0.0/24, `VITE_UI_V2=true`, frontend tag `iprm-qa-c1-v2-frontend:local`, `IPRM_AI_PROVIDER=stub`. Build, up (6 dịch vụ healthy), `demo-seed.sh` và `provision-portfolio.py` đều exit 0. |
| Mốc sau nạp | ABC = 0 dòng; AAPL max = 2026-10-23; `died` = 0; 502 khi healthcheck khởi động = 1 (trước lượt, không tính) |
| RAM ngay trước tệp đầu của lượt 1 | **914 MB** (stack v2 chiếm khoảng 650 MB; còn lại là tải của máy) |

**Kết quả lượt v2 (lượt 1, tệp đầu `v2-b3-bell-mock.e2e.ts`):** driver tự dừng ngay do RAM dưới 1800 MB. **Lượt này không hợp lệ vì tài nguyên** — không tính PASS/FAIL cho sản phẩm, không có ca nào được ghi kết quả. Lượt 2 và lượt 3 **chưa khởi chạy**.

Sau đó stack v2 đã được hạ bằng `down -v` (chỉ project của QA này). RAM sau khi hạ: 2295 MB, vẫn dưới 3072 MB, nên không dựng lại. **Ca 62 v2, ba lượt, đối chiếu 14 cặp và C1-16 đều CHƯA CHẠY.**

## 5b. Lượt v2 sạch trên head 12e4aaf (kết quả chính thức của v2)

**Bối cảnh và sự cố quy trình (ghi trung thực):**
- Sau khi tạo nhánh `tv1/qa-c1-t37` từ `origin/main` (commit 2b3b6d7), worktree đã đổi khỏi head `12e4aaf`. Hai lượt v2 trước đó (lượt 1 bị dừng ở RAM 914 MB và lượt 2 trên cây `main`) **không hợp lệ**: cây `main` thiếu 3 tệp v2 của PR #87 (`v2-b4-ai-toggle`, `v2-c1-alerts-access`, `v2-c1-paper-access` không có trong cây đó), nên không tính.
- Sau khi phát hiện, worktree được trả về đúng head `12e4aaf2d2c3924f7775b2ec4534c3e140027fb7`, tree `fe18fd18…` (đã kiểm). Stack v2 được dựng lại sạch từ head này.
- Bộ test `v2-b4.e2e.ts` ghi bằng chứng vào `docs/tv1/b4-evidence/` ngay trong repo (dòng 90–91, 271, 421, 555), làm đổi 8 tệp tracked. Các thay đổi đó đã được khôi phục bằng `git checkout`, **không commit**. Cần sửa bộ test để không ghi vào repo khi chạy QA (việc của TV1/TV2, không sửa ở đây).

**Ngưỡng RAM (đo `\Memory\Available MBytes`):** bắt đầu dựng khi ≥ 3072 MB (3571 MB trước khi dựng lại); dừng lượt khi < 1800 MB. Ngưỡng 2400 MB được một phiên khác đề nghị **không được áp dụng**.

**Stack v2 sạch:** project `iprm-qa-c1-v2`, cổng 8445, subnet 10.92.0.0/24, `VITE_UI_V2=true`, `IPRM_AI_PROVIDER=stub`, tag frontend riêng. Build, up (6 dịch vụ healthy), `demo-seed.sh` và `provision-portfolio.py` đều exit 0.

**Mốc:** trước vòng 1: ABC = 0 dòng; AAPL max = 2026-10-23; `Child process … died` = 0; 502 khởi động = 1 (healthcheck, trước lượt, không tính). **Sau vòng 1 chưa đo số dòng ABC và đếm died/502 khi stack còn chạy** (stack đã hạ để giải phóng RAM); lượt 2 không hợp lệ.

**Bảng vòng 1 (v2, 15 tệp, 62 ca):**

| Tệp | Kết quả vòng 1 |
|---|---|
| v2-b3-bell-mock | 1/1 PASS |
| v2-b3-fx6 | 1/1 PASS |
| v2-b3-fx7 | 2/2 PASS |
| v2-b3-paper | 1/1 PASS |
| v2-b4-ai-toggle | 1 PASS (C1-16 GET /profile giữ công tắc) · **1 FAIL** |
| v2-b4 | 9 PASS · **2 FAIL** |
| v2-c1-alerts-access | 4/4 PASS |
| v2-c1-paper-access | 2/2 PASS |
| v2-da-tien-te-fx | 5 PASS · **1 FAIL** |
| v2-da-tien-te | 3/3 PASS |
| v2-danh-muc-giu-lua-chon | 5/5 PASS |
| v2-giao-dich-l4 | 4/4 PASS |
| v2-rui-ro-l5 | 8/8 PASS |
| v2-sao-ke-theo-doi | 8 PASS · **1 FAIL** |
| v2-truy-cap-l6 | 3/3 PASS |
| **Tổng** | **57 PASS / 5 FAIL / 0 SKIP** |

**Năm ca đỏ và phân loại (chưa xác nhận hoàn toàn):**
1. `v2-b4-ai-toggle` L152 · "A bật/tắt trợ lý AI qua tải lại; B đăng nhập…": `createSeededPortfolio` gọi `GET /api/v1/auth/me` bằng fixture `page` ẩn danh, không đăng nhập (fixture `investor` mới đăng nhập). **Lỗi mã test** (không phải sản phẩm).
2. `v2-b4` L1094 · "C1 báo cáo thuộc tài khoản khác trả 404": nhận **429** thay vì 200. Nghi **môi trường** (giới hạn đăng nhập 5/phút theo IP trong cùng tệp, chỉ restart edge trước tệp). **Chưa xác nhận**; cần lượt lặp hoặc log edge.
3. `v2-b4` L1122 · "C1 tóm tắt AI khi thiếu dữ liệu": `getByText` khớp **2 phần tử** (strict mode). Nghi **lỗi locator/UI có chuỗi trùng**. **Chưa xác định**.
4. `v2-da-tien-te-fx` L365 · "C1 đổi ngoại tệ với tỷ giá không phải số": **hết thời gian 45 s** (đóng context). **Chưa xác định** (cần trace/log; có thể do chậm hoặc chờ phản hồi).
5. `v2-sao-ke-theo-doi` L393 · "C1 nhập sao kê, chế độ tất cả/không gì": test kỳ vọng `Thất bại` (T hoa), UI hiển thị `Ghi thất bại`. Nghi **lệch chuỗi giữa test và UI**. **Chưa xác định**.

**Đối chiếu 14 cặp v1→v2 (vòng 1 v2):** cả 14 cặp đều PASS: access T17-13c và T17-13b/d/e → `v2-truy-cap-l6`; portfolio T17-13a/d/e, T07(a), T07(b) → `v2-giao-dich-l4`; portfolio T10 → `v2-danh-muc-giu-lua-chon`; risk T13 ×8 → `v2-rui-ro-l5` (8 ca). Chưa có vòng 2–3 hợp lệ.

**C1-16:** là ca `v2-b4-ai-toggle` · "GET /profile giữ công tắc sau reload và đổi tài khoản" (mục 3 của inventory). **Chạy thật, PASS ở vòng 1** (không SKIP).

**Ca ngày:** không có ca ngày nào FAIL ở vòng 1; các ca ngày trong `portfolio` và `risk` PASS (as_of mặc định không vượt hôm nay New York).

**Lượt 2 và 3 v2:** lượt 2 bắt đầu với RAM 1313 MB (dưới 1800 MB), driver dừng ở tệp đầu `v2-b3-bell-mock`: **lượt không hợp lệ vì tài nguyên**, không có kết quả sản phẩm. Lượt 3 chưa chạy.

**Số `died`/502:** `Child process … died` = 0 (kiểm sau vòng 1). 502 khởi động = 1 (ngoài lượt).

**Verdict cuối:** **CHƯA ĐỦ BẰNG CHỨNG** cho v2. Không PASS: chưa có ba lượt hợp lệ, và năm ca đỏ chưa phân loại xong. v1 vẫn đạt 14/14 ba lượt như mục 4.2. Cần: (a) ít nhất một lượt v2 hợp lệ đủ 3 vòng trên stack sạch khi RAM đủ; (b) sửa hoặc xác nhận năm ca đỏ (đặc biệt lỗi mã test ở mục 1 và chuỗi ở mục 5).

## 6. Chưa chạy / còn lại

- **v2 62 ca, vòng 2 và 3:** chưa có lượt hợp lệ (mục 5b). Cần RAM ≥3072 MB trước khi dựng stack v2 sạch (project `iprm-qa-c1-v2`, cổng 8445, subnet 10.92.0.0/24, `VITE_UI_V2=true`, frontend tag `iprm-qa-c1-v2-frontend:local`), rồi seed → `provision-portfolio.py` → ba lượt liên tiếp, restart edge trước mỗi tệp `v2-*.e2e.ts`, và dừng lượt nếu RAM < 1800 MB.
- **Năm ca đỏ của v2 vòng 1:** cần phân loại xác nhận (mục 5b, mục 1–5).
- **C1-16 (công tắc Hồ sơ):** nằm trong bộ v2, **chưa chạy live**, không có kết quả. Không ghi PASS.
- **14 cặp v1→v2:** chưa đối chiếu (phụ thuộc v2).
- **Các ca ngày:** chưa xác nhận trên v2; v1 đã chạy và không có ca nào vượt `as_of` hôm nay theo New York (`newYorkToday()`).

## 7. Vệ sinh

- Stack v1 đã hạ bằng `docker compose -p iprm-qa-c1-v1 … down -v` (chỉ project của QA này). Container/volume của các phiên khác không bị đụng.
- Không sửa mã sản phẩm, không sửa test, không đụng PR #87, không mở PR, không merge, không tag.
- Tệp ngoài repo (scratchpad) chứa log thô và `env.sh`; không đưa vào biên bản.
