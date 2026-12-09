# QA độc lập TV1-C1 · T37 · Playwright v2 — biên bản

**Verdict: CHƯA ĐỦ BẰNG CHỨNG.** Không ghi PASS cho toàn bộ bộ T37.

- v1 (14 ca / 3 tệp): **PASS 3/3 lượt liên tiếp** (42/42 kết quả ca).
- v2 (62 ca / 15 tệp): **CHƯA CHẠY, do thiếu RAM** (xem mục 3). Không có PASS/FAIL/SKIP cho v2.
- Đối chiếu 14 cặp v1→v2: **CHƯA CHẠY** (phụ thuộc v2).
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

## 6. Chưa chạy / còn lại

- **v2 62 ca:** chưa chạy (RAM, mục 3). Cần ≥3072 MB trước khi dựng stack v2 (project `iprm-qa-c1-v2`, cổng 8445, subnet 10.92.0.0/24, `VITE_UI_V2=true`, frontend tag `iprm-qa-c1-v2-frontend:local`). Các bước cần làm: seed → `provision-portfolio.py` → ba lượt liên tiếp, restart edge trước mỗi tệp `v2-*.e2e.ts`.
- **C1-16 (công tắc Hồ sơ):** nằm trong bộ v2, **chưa chạy live**, không có kết quả. Không ghi PASS.
- **14 cặp v1→v2:** chưa đối chiếu (phụ thuộc v2).
- **Các ca ngày:** chưa xác nhận trên v2; v1 đã chạy và không có ca nào vượt `as_of` hôm nay theo New York (`newYorkToday()`).

## 7. Vệ sinh

- Stack v1 đã hạ bằng `docker compose -p iprm-qa-c1-v1 … down -v` (chỉ project của QA này). Container/volume của các phiên khác không bị đụng.
- Không sửa mã sản phẩm, không sửa test, không đụng PR #87, không mở PR, không merge, không tag.
- Tệp ngoài repo (scratchpad) chứa log thô và `env.sh`; không đưa vào biên bản.
