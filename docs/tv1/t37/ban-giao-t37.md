# Bàn giao TV1-C1 / T37 · Playwright v2

**Trạng thái:** ba lượt live v2 đã chạy đủ trên cùng head `59c45b9`, nhưng **không lượt nào sạch 62/62**. Hai lỗi sản phẩm đỏ đúng và lặp lại: C1-14 (`data_gaps` trùng) và FX-4 (`rows_ok` 25 trên batch thất bại). Lượt 2 và lượt 3 có ca không chạy hoặc đỏ do hạ tầng (`docker compose exec` treo, `ERR_NETWORK_CHANGED`). Ca tỷ giá không phải số PASS ở lượt 1, lượt 2 và khi chạy riêng; ở lượt 3 đỏ do hạ tầng trước bước UI. v1 (14 ca) và đối chiếu 14 cặp **chưa chạy**. PR #87 giữ Draft. Chi tiết từng ca: [live-run-results-2026-12-10.md](live-run-results-2026-12-10.md).

## 1. Git, phạm vi và nền

| Mục | Giá trị |
|---|---|
| Repository | quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT |
| Nhánh | tv1/t37-playwright-v2 |
| PR | [#87](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/87), giữ Draft |
| Head ứng viên kiểm thử (test) | `59c45b9d168c2303db0566aafa057e932f57efed` |
| Tree của head ứng viên | `09560505e3a09c053c6b199cdae060e239657340` |
| Nền: origin/main đã merge | `542cd1df036a9d6c7919a6a3fef9978fbc11b65c` (merge `48416e8` có hai cha: `a85b542…` là head PR trước đó, `542cd1d…` là main) |
| Commit trên head ứng viên | `054bd96` (tách ca tỷ giá), `055220d` (tải lại Danh mục trong ca AI), `59c45b9` (khóa khối data_gaps) |
| Mã sản phẩm | `backend`, `frontend/src`, `deploy` không đổi từ `48416e8` đến `59c45b9` |

Phạm vi thay đổi của lượt: `frontend/e2e/**` và `docs/tv1/t37/**`. Không sửa frontend ứng dụng, backend, hợp đồng, deploy hoặc workflow CI.

**Đính chính commit `59c45b9`:** commit message ghi nguyên nhân là tab Tin tức ẩn. Đó là sai. Trace cho thấy lỗi nằm ở API: `data_gaps` trùng (xem D1 bên dưới). Không sửa được message nếu không viết lại lịch sử, nên đính chính tại đây và trong mô tả PR.

## 2. C1-16 và giả định ngày

C1-16 là ca `v2-b4-ai-toggle` · "B4 FX-8 · GET /profile giữ công tắc sau reload và đổi tài khoản". Ca kiểm: A bật → reload, chờ trực tiếp `GET /api/v1/profile` và đối chiếu `assistant_enabled=true` với radio Bật; A tắt → reload, GET=false với radio Tắt; đăng xuất rồi đăng nhập B, GET và radio phản ánh trạng thái của B. **Ca chạy thật và PASS ở cả ba lượt (1.697 ms, 2.234 ms, 1.972 ms); không bị `test.skip`.**

`newYorkToday()` và các assertion trong `portfolio.e2e.ts` kiểm as_of mặc định không vượt ngày hiện tại theo America/New_York. Các ca FX-3 dùng as_of tháng 11/2026 tường minh.

## 3. Cổng cục bộ

Các cổng dưới đây được chạy lại hôm nay trên `59c45b9`:

| Cổng | Kết quả |
|---|---|
| `npm run test:e2e:typecheck` (`node ./node_modules/typescript/bin/tsc --project tsconfig.e2e.json`) | PASS, rc 0 |
| `git diff --check` | PASS, không có lỗi khoảng trắng |
| `git status --short` sau ba lượt live | Rỗng: bộ B4 không làm đổi tệp đã theo dõi |
| `Playwright --list` v2 | PASS · 62 ca / 15 tệp |
| `Playwright --list` v1 | PASS · 14 ca / 3 tệp (chỉ xác nhận số ca) |
| `sanitize-traces.test.ps1` trên Windows PowerShell 5.1 (5.1.26100.9818) | PASS |

Các cổng khác (`npm test`, `npm run build`, `npm run build:v2`, `npm run check:offline`) là kết quả của lượt trước trên SHA `88cbfa7`; **chưa chạy lại trên `59c45b9`**.

Sanitizer được kiểm với cookie mảng JSON, khóa sk-ant- trong JSON/header và các trường xen giữa `name`/`value`. Xem [che-bi-mat-trace.md](che-bi-mat-trace.md).

## 4. Playwright live: ba lượt trên `59c45b9`

**Đo RAM:** `\Memory\Available MBytes` trước khi dựng = **3.976 MB** (ngưỡng 3.072 MB), nên đã dựng một lần với tag `iprm-c1-t37-*:local`, `VITE_UI_V2=true`, `IPRM_AI_PROVIDER=stub`, seed demo rồi `provision-portfolio.py`. Ba lượt sau chỉ reset (`down -v`, `up -d --wait`) trên cùng image, không đo lại RAM trước mỗi lượt.

| Lượt | v2 PASS | FAIL sản phẩm | FAIL hạ tầng | KHÔNG CHẠY | 502 khi khởi động | `Child process … died` |
|---|---:|---:|---:|---:|---:|---:|
| Lượt 1 | 60 / 62 | 2 (D1, D2) | 0 | 0 | 1 | 0 |
| Lượt 2 | 52 / 62 | 1 (D1) | 1 (I1) | 8 | 0 | 0 |
| Lượt 3 | 56 / 62 | 2 (D1, D2) | 4 (I2) | 0 | 1 | 0 |
| v1 | — | — | — | — | — | **CHƯA CHẠY** |
| Đối chiếu 14 cặp v1→v2 | — | — | — | — | — | **CHƯA CHẠY** |

Số `502` đều là healthcheck `Wget` của compose trong lúc khởi động, không phải lưu lượng của bộ kiểm. Trong lượt kiểm không có `502` nào. Không có `Child process … died` trong cả ba lượt.

Lỗi hạ tầng:
- **I1 (lượt 2, `v2-sao-ke-theo-doi`):** `spawnSync docker ETIMEDOUT` sau khoảng 11 phút; tám ca còn lại trong tệp không chạy.
- **I2 (lượt 3, `v2-da-tien-te-fx`):** `ERR_NETWORK_CHANGED` ở FX-1 và ca tên trống; FX-2 hết 45 s; ca tỷ giá không phải số báo `docker ETIMEDOUT` trong `provisionB1` trước khi chạy UI. Tệp chạy gần 1 giờ 6 phút. Nguyên nhân gốc **chưa xác nhận**. `execFileSync` của `provisionB1` không có timeout.

Không có lượt nào được chọn lọc: cả ba lượt đều được báo cáo đầy đủ ở [live-run-results-2026-12-10.md](live-run-results-2026-12-10.md).

## 5. Lỗi sản phẩm cần DO TV2

Hai lỗi này do kiểm thử phát hiện, bằng phản hồi thật, và đỏ đúng. Chi tiết endpoint, request, phản hồi thực tế, phản hồi mong đợi và SHA nằm ở [live-run-results-2026-12-10.md](live-run-results-2026-12-10.md), mục "Lỗi sản phẩm đã xác nhận".

- **D1 · C1-14 · `POST /api/v1/portfolios/{id}/assistant/summary`:** HTTP 200 với 17 `data_gaps`, chỉ có 12 nội dung khác nhau (năm nội dung trùng), và một mã kỹ thuật `alloc_0_weight` hiện trong văn bản. Nguyên nhân đã đọc trong `backend/app/services/assistant.py`, dòng ghép `data_gaps` không khử trùng.
- **D2 · FX-4 · `GET /api/v1/portfolios/{id}/imports`:** batch `all_or_nothing` có 5 lỗi trả `status: failed` nhưng `rows_ok: 25`; mong đợi là 0. Nguyên nhân đã đọc trong `backend/app/services/imports.py`: bước xác nhận không đặt lại `rows_ok`.

Chưa tái hiện D1 và D2 bằng request mới trên stack; bằng chứng là phản hồi thật trong trace và json của lượt chạy.

## 6. Ca tỷ giá không phải số (`fx_rate`)

Ca `v2-da-tien-te-fx` · "C1 · đổi ngoại tệ với tỷ giá không phải số bị 422, sổ không thêm dòng" PASS khi chạy riêng (1.595 ms), và PASS ở lượt 1 (1.054 ms) và lượt 2 (1.225 ms). Phản hồi API thực tế: `POST /api/v1/portfolios/{id}/transactions` với `fx_rate: "abc"` trả **422**, `validation_error`, và `details` có `field: "fx_rate"`, `code: "invalid_format"`. Sổ chỉ có giao dịch nạp tiền. UI có `aria-invalid` và thông báo "Tỷ giá VND/USD phải là chuỗi số thập phân hợp lệ.", và không có POST đổi ngoại tệ. **Không có lỗi sản phẩm ở ca này.** Lượt 3 không chạy tới UI do I2.

## 7. Bàn giao cho QA độc lập

Trạng thái để QA đọc: ba lượt đã chạy trên `59c45b9`, kết quả không sạch (xem mục 4). Lỗi sản phẩm D1 và D2 đã xác định; lỗi hạ tầng I1 và I2 chưa xác nhận nguyên nhân gốc. v1 và đối chiếu 14 cặp **chưa chạy**. CI 6/6 là cổng riêng, không chạy Playwright, nên không thay thế kết quả live.

Việc còn lại trước khi coi là hoàn tất:
- Quyết định về I2: thêm timeout và thử lại cho `provisionB1` là thay đổi test, nên đổi SHA ứng viên và buộc chạy lại ba lượt.
- Stack v1 riêng để chạy 14 ca v1 và đối chiếu 14 cặp.

## 8. Bằng chứng và che bí mật

- Bằng chứng gốc (trace, json, log, timeline) nằm **ngoài Git** tại `C:\iprm-c1-t37-evidence\runs\`.
- Bản sao chia sẻ: `C:\iprm-c1-t37-evidence\share\` (286 MB, 178 tệp ZIP). Đã chạy `frontend/e2e/sanitize-traces.ps1` trên bản sao: 301 lượt thay, 936 mục, toàn vẹn CRC đạt, 0 tệp rời.
- Kiểm sau che: không còn giá trị `SECRET_KEY`, `POSTGRES_PASSWORD` hay `ADMIN_PASSWORD` trong tệp rời hoặc ZIP; không còn cookie `ipr_session` chưa che trong tệp rời.
- Không có bí mật nào được đưa vào tài liệu này.

## 9. Lịch sử: tái kiểm sau QA lần 1 (trước lượt 2026-12-10)

Các mục dưới đây là ghi chú của lượt trước, trên SHA `88cbfa7`. Không dùng làm verdict cho `59c45b9`.

- Ca đổi tài khoản ở thẻ trợ lý đăng nhập tài khoản A trước khi tạo danh mục. Ca phân quyền báo cáo đăng nhập cả hai tài khoản qua trợ giúp đăng nhập có hỗ trợ `Retry-After` từ edge. Restart edge **giữa các tệp**.
- Câu miễn trừ có hai bản trong DOM: tab Tóm tắt và tab Tin tức đang ẩn. Kiểm tra bản trong kết quả.
- Trạng thái `failed` của lịch sử sao kê hiện **Ghi thất bại** theo mô hình hiển thị và kiểm thử đơn vị.
- B4 đính kèm snapshot JSON và tệp xuất. Dùng `IPRM_E2E_OUTPUT_DIR` và `IPRM_E2E_HTML_REPORT` để đặt kết quả ngoài thư mục đã theo dõi.

## 10. Trace ca tỷ giá ngày 10/12/2026 (ghi của người dùng, giữ nguyên)

Chạy riêng trên head `a85b542be5b87f1c94f1df255b0ff3ae3b1dccea`, tree `1b30e24b5aee24eed38807cc583100674ca69f70`, nền `a11700992c5ff4b6f27853b01909318c2657f0b0`. Stack HTTPS v2 riêng dùng AI stub. RAM trước build 5.006 MB, trước up 4.297 MB. Seed demo và provision AAPL thành công. Không có worker chết hay 502 trong lượt.

| Bước | Request | Phản hồi và thời gian |
|---|---|---|
| Nạp tiền tạo dữ liệu trước khi đổi ngoại tệ | `POST /api/v1/portfolios/{id}/transactions` | HTTP 201, 20 ms |
| Nhập `abc` vào ô tỷ giá và bấm Lưu | 0 POST đổi ngoại tệ | Click 40 ms. Ảnh DOM trong trace ghi lỗi “Tỷ giá VND/USD phải là chuỗi số thập phân hợp lệ.” |
| Test cũ chờ HTTP 422 từ UI | Không có request nên không có HTTP response | Hết hạn 45.000 ms |

Ca tái kiểm tách hai bước trong cùng fixture. UI phải hiện lỗi ở trường và chặn POST. API nhận trực tiếp payload sai phải trả 422 với lỗi ở `fx_rate`. Sổ vẫn chỉ có giao dịch nạp tiền. Bằng chứng API đính kèm ghi đường dẫn đã thay ID, payload mẫu, status, chi tiết lỗi và độ trễ.

## 11. Giai đoạn 1 · C1 (chẩn đoán, sửa, tái kiểm hẹp)

### 11.1 Phiếu DO TV2 · C1-14 · tóm tắt AI có khoảng trống trùng và mã kỹ thuật

Phiếu này là lỗi backend. TV1 không sửa `backend/**`.

- **SHA:** mã backend tại `412c0b1` (không đổi so với `59c45b9`).
- **Endpoint:** `POST /api/v1/portfolios/{id}/assistant/summary`, `as_of` 2026-11-30, `kind: portfolio`. Mã danh mục, cookie và CSRF đã che.
- **Phản hồi thực tế:** HTTP 200, `output.data_gaps` có 17 phần tử với 12 nội dung khác nhau. Năm nội dung xuất hiện hai lần: NAV cuối kỳ, giá trị vị thế, lãi/lỗ đã thực hiện, lãi/lỗ chưa thực hiện, tiền mặt (thiếu tỷ giá). Có một nội dung chứa mã kỹ thuật: "Chưa có số liệu alloc_0_weight tại ngày chốt."
- **Phản hồi mong đợi:** mỗi khoảng trống hiện đúng một lần. Văn bản người dùng không chứa mã kỹ thuật.
- **Căn cứ mã:**
  - `backend/app/services/assistant.py:482`: `gaps = [{"text": gap} for gap in pack.data_gaps] + report.gaps_kept`. Phép ghép không khử trùng.
  - `backend/app/services/assistant.py:124-128` (`StubProvider`): tiếng vọng `payload["data_gaps"]` cắt theo `ai_guard.DATA_GAPS_MAX = 5` (`backend/app/services/ai_guard.py:23`). Đây là lý do có đúng năm bản trùng.
  - `backend/app/services/assistant.py:60-75` (`_LABELS`) không có khóa `alloc_*_weight`. Dòng 303 rơi về `fid` và đưa mã kỹ thuật vào văn bản.
- **Căn cứ hợp đồng và giao diện:** `docs/hop-dong/openapi.yaml` (`data_gaps` là mảng `{text}`, không nêu ràng buộc duy nhất). `docs/tv1/t37/inventory-va-mapping.md:84` yêu cầu UI hiện đúng câu. Frontend `frontend/src/v2/assistant/AssistantCard.tsx:64` hiển thị từng phần tử, không thêm và không bớt, nên lỗi không nằm ở frontend.
- **Tái hiện không cần Docker:** chạy `StubProvider`, `ai_guard.apply_guards` và đúng phép ghép ở dòng 482 với 12 khoảng trống. Kết quả: 17 phần tử, 12 nội dung khác nhau, 5 nội dung trùng, có `alloc_0_weight`. Số liệu khớp với phản hồi thật.
- **Hệ quả kiểm thử:** `frontend/e2e/v2-b4.e2e.ts` (ca C1-14) đỏ ở cả ba lượt với lỗi `strict mode violation`: locator khớp hai `<li>` cùng nội dung. Ca không bị nới lỏng.
- **Đề xuất cho DO TV2:** khử trùng khi ghép (hoặc không ghép lại những khoảng trống đã có trong `pack.data_gaps`), và thêm nhãn cho `alloc_*_weight` dựa trên mã hiển thị thay vì `fid`. Cả hai nên có ca hồi quy phía backend.

### 11.2 Phiếu DO TV2 · FX-4 · không mở phiếu

Kết luận: `rows_ok` là số dòng hợp lệ khi kiểm, không phải số dòng đã ghi, nên không có lỗi backend.

- `docs/hop-dong/openapi.yaml` (ImportBatch): ví dụ preview có `rows_ok: 25`, `rows_error: 5`.
- `docs/hop-dong/openapi.yaml` (ImportCommitResult): không có trường `rows_ok`. Số dòng đã ghi là `created`, bằng 0 khi `all_or_nothing` thất bại.
- `docs/tv3/v2/fixtures/fx4_import.json` (`expect.rows_ok: 25`) mô tả số dòng hợp lệ khi kiểm.
- `frontend/src/v2/imports/ImportView.tsx:339, 423`: nhãn "Dòng hợp lệ" và cột "Hợp lệ".
- `backend/app/services/imports.py:681` (preview) và `:789` (valid_only): `rows_ok` là dòng hợp lệ cộng số dòng đã tồn tại. Nhánh `all_or_nothing` thất bại (`:770`) không đặt lại `rows_ok`, nên giữ giá trị 25 của bước kiểm. Đây là cùng một định nghĩa, không phải lệch hợp đồng.
- Sổ không đổi: `backend/app/services/imports.py:770-772` trả về trước khi thêm giao dịch.

Ghi chú để DO TV2 xác nhận: hợp đồng nên nêu rõ `rows_ok` của lô `failed` là số dòng hợp lệ khi kiểm.

### 11.3 Nguyên nhân I1 và I2: máy ngủ, không phải Docker treo

Đối chiếu `Get-WinEvent` (System) cho ngày 2026-12-10, giờ địa phương UTC+7:

| Sự kiện | Giờ UTC | Ghi chú |
|---|---|---|
| Vào ngủ (sleep) | 01:24:09 | Trùng bắt đầu ca `v2-sao-ke-theo-doi` (01:24:08) |
| Thức dậy, đồng hồ hệ thống nhảy từ 01:24:11 sang 01:35:04 | 01:35:04 | Khoảng ngủ gần 11 phút, khớp `ETIMEDOUT` ở 01:35:08 |
| Vào ngủ | 01:39:08 | Trong ca `v2-da-tien-te-fx` (bắt đầu 01:38:02) |
| Thức dậy, đồng hồ nhảy từ 01:39:09 sang 02:43:53 | 02:43:53 | Khoảng ngủ gần 1 giờ 4 phút, khớp tệp chạy 1 giờ 6 phút |

Trong cùng khoảng, card Wi-Fi (`Netwtw14`) báo lỗi và `WLAN AutoConfig` báo "limited connectivity", nên `ERR_NETWORK_CHANGED` là hệ quả của đổi mạng khi ngủ và thức.

Kiểm tra bổ sung: đã thử riêng `execFileSync` với `timeout` khi một tiến trình con giữ pipe. Lệnh trả về đúng hạn (khoảng 2 giây). Giả thuyết "pipe bị giữ" bị loại.

Hệ quả cho Bước 4:
- Timeout không thiếu. Các lệnh `execFileSync` đã có `timeout` (`frontend/e2e/provision.ts:51, 70, 108`; `v2-da-tien-te-fx.e2e.ts:29`; `v2-da-tien-te.e2e.ts:29`; `v2-b4.e2e.ts:58, 73, 83`; `v2-b3-stack.ts:35`). Ghi chú trong `live-run-results-2026-12-10.md` nói ngược lại và cần đính chính.
- Không thêm retry cho lệnh provisioning, vì chưa xác nhận chạy lại an toàn (idempotent).
- Chỉ thêm retry cho `page.goto` gặp `net::ERR_NETWORK_CHANGED` trong `v2-da-tien-te-fx.e2e.ts` (hàm `gotoStable`, tối đa 3 lần, cách nhau 2 giây). Thao tác này là GET điều hướng, chạy lại an toàn.
- Biện pháp vận hành (chưa thực hiện, cần người dùng chấp thuận vì là thay đổi cài đặt hệ thống): giữ máy không ngủ trong lúc chạy Playwright live.

### 11.4 Thay đổi đã làm trong giai đoạn 1

- `frontend/e2e/v2-sao-ke-theo-doi.e2e.ts`: ca C1 "tất cả hoặc không gì". Sửa kỳ vọng `rows_ok` của lô `failed` từ 0 thành 25 (theo 11.2). Thêm so sánh sổ trước và sau khi xác nhận ghi, thay cho kiểm tuyệt đối bằng 0. Giữ nguyên `Ghi thất bại`, `Không ghi dòng nào.` và 5 dòng lỗi.
- `frontend/e2e/v2-da-tien-te-fx.e2e.ts`: thêm `gotoStable` (theo 11.3) và thay bốn `page.goto`.
- Không đổi backend, hợp đồng, deploy, frontend `src` hay ca C1-14 và ca `fx_rate`.
