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

Trạng thái: **đã có kết quả live trên `da521b3`** (ngày chạy 2026-12-10, ba lượt đầy đủ 62 ca). Mỗi lượt: 60 PASS, 2 FAIL, và hai ca đỏ là đúng hai lỗi đã biết (C1-14 và FX-4 `rows_ok`). Chi tiết: [live-run-results-2026-12-10-c1-final.md](live-run-results-2026-12-10-c1-final.md). Lượt đầu bị chặn hai lần bởi ngưỡng RAM và một lần vì biến môi trường thiếu ở bước reset; các lần chặn này không chạy ca nào và được ghi trong báo cáo.

### 11.1 Phiếu DO TV2 · C1-14 · khoảng trống trùng và mã kỹ thuật trong tóm tắt AI

- **Trạng thái: ĐÃ ĐÓNG** bởi PR #93 (`c82d72bb469d3db498af972594cb6202d09ff743`, commit `e5fe1e6`): `data_gaps` khử trùng khi ghép, và nhãn `alloc_*_weight` không còn mã kỹ thuật. Hợp đồng `data_gaps` (`docs/hop-dong/openapi.yaml:9219-9221`) nêu rõ mỗi nội dung một lần, không chứa mã fact nội bộ. Xác nhận live nằm ở lượt kiểm ứng viên, ghi ở hồ sơ QA.
- **Loại:** lỗi backend. TV1 không sửa `backend/**`.
- **SHA:** mã backend tại `412c0b1` (không đổi so với `59c45b9`).
- **Endpoint:** `POST /api/v1/portfolios/{id}/assistant/summary`.
- **Request đã che (live, head `da521b3`, lượt tái hiện 2026-12-10):** `POST /api/v1/portfolios/{id}/assistant/summary`, header `Origin` và `X-CSRF-Token` (đã che), thân `{"as_of": "2026-11-30"}`. Thân request không có trường `kind`. `kind: "portfolio"` nằm trong phản hồi. Mã danh mục là ID danh mục VN đã seed (đã che). Trước đó bật trợ lý qua `PATCH /api/v1/profile` với `{"assistant_enabled": true}`.
- **Phản hồi live (đã che):** HTTP 200, `kind: "portfolio"`, `as_of: "2026-11-30"`, `guard_status: "ok"`, `cached: false`. `output.data_gaps`: 16 phần tử, 11 nội dung khác nhau, 5 nội dung lặp, có một phần tử chứa `alloc_0_weight` ("Chưa có số liệu alloc_0_weight tại ngày chốt."). Danh mục này là seed, không phải danh mục trong ca C1-14 nên số phần tử khác với DOM.
- **Ca C1-14 trong `v2-b4` (live, ba lượt):** đỏ ở cùng điểm. Trong ca, hiển thị 17 dòng, 12 nội dung khác nhau. Lỗi: "không dòng nào lặp trong khối Dữ liệu còn thiếu" (`Expected: 17`, `Received: 12`), `frontend/e2e/v2-b4.e2e.ts:1094`.
- **Phản hồi thực tế:** HTTP 200. `output.data_gaps` có 17 phần tử, 12 nội dung khác nhau (nguồn: DOM của ca lượt 1, `runs/run1/test-results/v2-b4/…/error-context.md` dòng 525-541). Năm nội dung lặp:
  - "Chưa có số liệu NAV cuối kỳ tại ngày chốt."
  - "Chưa có số liệu Giá trị vị thế tại ngày chốt."
  - "Chưa có số liệu Lãi/lỗ chưa thực hiện tại ngày chốt."
  - "Chưa có số liệu Tiền mặt tại ngày chốt: thiếu tỷ giá."
  - "Chưa có số liệu TWR từ đầu danh mục tại ngày chốt."

  Có một nội dung chứa mã kỹ thuật: "Chưa có số liệu alloc_0_weight tại ngày chốt." "Lãi/lỗ đã thực hiện" không có trong danh sách khoảng trống.
- **Phản hồi mong đợi:** mỗi khoảng trống hiện đúng một lần; văn bản người dùng không chứa mã kỹ thuật.
- **Căn cứ mã:**
  - `backend/app/services/assistant.py:482`: `gaps = [{"text": gap} for gap in pack.data_gaps] + report.gaps_kept`, không khử trùng.
  - `assistant.py:124-128` (`StubProvider`) trả lại `payload["data_gaps"]`, cắt theo `DATA_GAPS_MAX = 5` (`backend/app/services/ai_guard.py:23`). Đây là lý do có đúng năm bản lặp, khớp với năm khoảng trống đầu của pack.
  - `assistant.py:60-75` (`_LABELS`) thiếu khóa `alloc_*_weight`. Dòng 303 rơi về `fid` và đưa mã kỹ thuật vào văn bản.
- **Căn cứ hợp đồng:** `docs/hop-dong/openapi.yaml` (`AiSummaryOutput.data_gaps`, khoảng dòng 9215-9223) chỉ quy định mảng `{text}`, không nêu tính duy nhất hay ngôn ngữ người dùng. Yêu cầu "không trùng" và "không mã kỹ thuật" là kỳ vọng của TV1 (`docs/tv1/t37/inventory-va-mapping.md:84` và tiêu chí kiểm), **chưa có trong hợp đồng**. DO TV2 cần xác nhận.
- **Frontend:** `frontend/src/v2/assistant/AssistantCard.tsx:64` render từng phần tử, không thêm và không bớt. Lỗi không nằm ở frontend.
- **Tái hiện (không phải request live):** dùng pack tổng hợp gồm đúng 12 khoảng trống như DOM, chạy `StubProvider` và `ai_guard` thật, ghép đúng dòng 482. Kết quả: 17 phần tử, 12 nội dung khác nhau, 5 nội dung lặp (đúng năm nội dung trên), có `alloc_0_weight`. Script ở scratchpad, không vào Git.
- **Hệ quả kiểm thử:** `frontend/e2e/v2-b4.e2e.ts` (ca C1-14) đỏ. Lỗi live là `strict mode violation`: locator khớp hai `<li>` cùng nội dung. Sau sửa test, ca kiểm toàn bộ dòng đang hiển thị: thứ tự và số lượng khớp API, không dòng nào lặp, không mã kỹ thuật. Ca sẽ đỏ cho đến khi backend sửa.
- **Đề xuất:** khử trùng khi ghép (hoặc không thêm lại khoảng trống đã có trong `pack.data_gaps`); thêm nhãn cho `alloc_*_weight` theo mã hiển thị; thêm ca hồi quy phía backend.

### 11.2 Phiếu DO TV2 · FX-4 · chốt nghĩa `rows_ok` của lô `failed`

- **Trạng thái: ĐÃ ĐÓNG** bởi PR #93 (`c82d72bb469d3db498af972594cb6202d09ff743`), **quyết định (a)**: `rows_ok` là số dòng hợp lệ theo lần kiểm gần nhất, không phải số dòng đã ghi. Lô `failed` giữ `rows_ok` 25 (`docs/hop-dong/openapi.yaml:7687-7692`, ví dụ `rows_ok: 25` ở dòng 7740). Phần đếm lại nằm ở `backend/app/services/imports.py:773-776` (`rows_ok = len(validation.accepted) + existing`, khi `all_or_nothing` thất bại). Ca `v2-sao-ke-theo-doi` đổi kỳ vọng thành `rows_ok` 25 bằng `expect` thường, và kiểm `created` = 0 trong phản hồi commit.
- **Loại:** câu hỏi về hợp đồng. Chưa kết luận lỗi backend.
- **SHA:** mã backend tại `412c0b1`. Kết quả live tại `59c45b9` (lượt 1 và lượt 3).
- **Endpoint:** `GET /api/v1/portfolios/{id}/imports` (mục `items`), sau `POST /api/v1/portfolios/{id}/imports/{batch_id}/commit` với `mode: all_or_nothing`.
- **Request đã che:** tệp `fx4_import.csv` (30 dòng, 25 hợp lệ, 5 lỗi). Thân commit `{"mode":"all_or_nothing"}`. Cookie, CSRF và `Idempotency-Key` đã che.
- **Phản hồi thực tế:** commit trả 200 với `status: failed`, `created: 0`, 5 lỗi. Lịch sử: `{"status":"failed","rows_total":30,"rows_ok":25,"rows_error":5}`. Sổ không thêm giao dịch.
- **Đo live trên `da521b3` (2026-12-10, ba lượt):** lô `all_or_nothing` thất bại có `status: failed`, `rows_total: 30`, `rows_ok: 25`, `rows_error: 5`, và nhãn "Ghi thất bại" hiện đúng. Sổ giao dịch trước và sau batch đều bằng 0 (hai kiểm bằng nhau đều PASS). Ca `v2-sao-ke-theo-doi` đỏ đúng ở kỳ vọng mềm `rows_ok` 0 (nhận 25), và chỉ kỳ vọng này đỏ. Kiểm hai bất biến chạy trước và đều PASS.
- **Phản hồi mong đợi (đã chốt theo hợp đồng, quyết định (a)):** `rows_ok` là 25 (số dòng hợp lệ theo lần kiểm gần nhất).
- **Căn cứ:**
  - Hợp đồng **không định nghĩa** `rows_ok` cho lô `failed`. `openapi.yaml:7687-7689` (`ImportBatch.rows_ok`) không có mô tả. Số 25 chỉ xuất hiện trong ví dụ có `status: preview` (`openapi.yaml:7737-7738`).
  - `ImportCommitResult` (`openapi.yaml:7790-7829`) không có `rows_ok`. Số dòng đã ghi là `created`.
  - `docs/hop-dong/fx-map.md:16` và `docs/tv2/demo-flow-v2-ky-vong.md:53` đều là kịch bản preview hoặc valid_only.
  - Code: `backend/app/services/imports.py:681` đặt `rows_ok` ở preview. Nhánh `all_or_nothing` thất bại (`:770-775`) trả về trước khi ghi nên giữ 25. Nhánh thành công (`:789`) đặt `rows_ok = created + existing` cho cả hai chế độ.
- **Câu hỏi cho DO TV2:** `rows_ok` của lô `failed` là (a) số dòng hợp lệ khi kiểm (25) hay (b) số dòng đã ghi (0)? Cần ghi vào `openapi.yaml` (`ImportBatch`). Đồng thời: lô `failed` đang hiện "Hợp lệ 25" (`frontend/src/v2/imports/ImportView.tsx:436`) cùng nhãn "Ghi thất bại". PO/DO cần xác nhận cách hiển thị này.
- **Sau khi có quyết định:** nếu (a), đổi kỳ vọng sang 25 và dẫn dòng hợp đồng mới. Nếu (b), backend đặt lại `rows_ok` khi `failed` (`imports.py:770`), và test giữ 0.
- **Trạng thái test hiện tại:** ca kỳ vọng `rows_ok` 25 bằng `expect` thường (bỏ `expect.soft`), sau hai kiểm bất biến (nhãn "Ghi thất bại" và sổ không đổi), để hai kiểm này luôn chạy.

### 11.3 I1 và I2: khớp thời gian với các khoảng ngủ, nguyên nhân chưa tái hiện

Đối chiếu `Get-WinEvent` (System) theo UTC, ngày 2026-12-10:

- **I1** (lượt 2, `v2-sao-ke-theo-doi`): sleep (ID 42) lúc 01:24:09Z; resume (ID 107) lúc 01:24:11Z; đồng hồ hệ thống đổi từ 01:24:11 sang 01:35:04 (Kernel-General ID 1); Modern Standby vào và ra (506/507) lúc 01:35:04-06; `ETIMEDOUT` lúc 01:35:08. Khớp về thời gian với một khoảng ngủ gần 11 phút.
- **I2** (lượt 3, `v2-da-tien-te-fx`): sleep lúc 01:39:08Z; resume 01:39:09Z; đồng hồ đổi tới 02:43:53Z; tệp kết thúc 02:43:57Z.
- **Không khớp hoặc chưa giải thích:**
  - I1: không có sự kiện WLAN trong khoảng. Chỉ có `Netwtw14` ID 7021 mức Information lúc 01:35:28. Tài liệu này không nêu Wi-Fi lỗi trong I1.
  - I2: WLAN 4003 (Warning) và Kernel-Power 172 "Disconnected, NIC compliance" xuất hiện lúc 02:44:29, sau khi thức, không phải trong lúc ngủ.
  - `ERR_NETWORK_CHANGED` của FX-1 (lượt 3, tệp bắt đầu 01:38:02Z, lỗi trong 390 ms) xảy ra **trước** lần ngủ 01:39:08Z. Không có cách nào chắc chắn về thời điểm tuyệt đối của FX-1, nên mâu thuẫn này cần được kiểm thêm.
- **Giả thuyết chưa kiểm:** timeout 120 s của `execFileSync` hết hạn khi máy đang ngủ và được báo khi thức (I1 báo `ETIMEDOUT` khoảng 4 s sau khi thức; C1 trong lượt 3 báo `ETIMEDOUT` tức thì). Chưa có tái hiện nào cho thấy sleep gây `ETIMEDOUT`.
- **Thử nghiệm đã làm:** `execFileSync` với timeout khi tiến trình con giữ pipe trả về đúng hạn (khoảng 2 s). Thử nghiệm chỉ loại được giả thuyết pipe, không kiểm được giả thuyết ngủ.
- **Thuật ngữ:** ID 42 là vào ngủ; 506/507 là vào và ra Modern Standby. Không dùng lẫn.
- **Kết luận được phép nêu:** thời gian các lần treo khớp với các khoảng ngủ của máy. Nguyên nhân nhân quả chưa tái hiện. `live-run-results-2026-12-10.md` vẫn ghi "nguyên nhân gốc chưa xác nhận".
- **Nhãn của phần Windows sleep:** đây là **giả thuyết môi trường**, không phải nguyên nhân đã xác định. Sáu lượt v2 sau đó (ba lượt triển khai, ba lượt QA độc lập, mục 11.7) không có `ETIMEDOUT`, `ERR_NETWORK_CHANGED`, `Child process … died` hay retry `goto`. Nhưng các lượt đó không đối chiếu System log, nên không biết máy có ngủ trong các khoảng chạy hay không. Vì vậy sáu lượt này không bác bỏ giả thuyết ngủ, và quan hệ nhân quả vẫn chưa được xác nhận.

Hệ quả cho hạ tầng:

- Timeout đã có ở mọi lệnh docker/wsl do TV1 gọi: `frontend/e2e/provision.ts:51, 69, 130`; `frontend/e2e/v2-da-tien-te-fx.e2e.ts:61`; `frontend/e2e/v2-da-tien-te.e2e.ts:29`; `frontend/e2e/v2-b4.e2e.ts:58, 73, 83`; `frontend/e2e/v2-b3-stack.ts:34`. Ghi chú cũ nói các lệnh này không có timeout; ghi chú đó sai.
- Không thêm retry cho lệnh provisioning, vì chưa xác nhận chạy lại an toàn (idempotent).
- Chỉ thêm retry cho `page.goto` gặp `net::ERR_NETWORK_CHANGED` (`v2-da-tien-te-fx.e2e.ts`, hàm `gotoStable`). Thao tác là GET điều hướng nên chạy lại an toàn. Mỗi lần thử lại được ghi vào `annotations` của ca (type `goto-retry`). Cửa sổ thực tế tối đa 26 s (2+4+8+12 s, tức 4 lần thử lại và 5 lần goto). Ngân sách chờ là timeout ca 45 s trừ 10 s dự trữ, bằng 35 s. Lũy kế các lần chờ là 2, 6, 14, 26, 40 s, nên lần chờ 14 s không bao giờ vừa. Thời gian của chính các lần goto cũng tính vào ngân sách, nên cửa sổ có thể ngắn hơn 26 s (xem mục 11.6).
- Khuyến nghị vận hành (chưa thực hiện, cần người dùng chấp thuận vì là thay đổi cài đặt hệ thống): giữ máy không ngủ khi chạy live.

### 11.4 Thay đổi trong giai đoạn 1 (sau vòng review 1)

- `frontend/e2e/v2-sao-ke-theo-doi.e2e.ts` (C1 tất cả hoặc không gì): kiểm nhãn "Ghi thất bại" và sổ không đổi trước; `ledgerTotal` kiểm response ok và `total` kiểu số; `rows_ok` giữ 0 như cũ, đặt trong `expect.soft`, chờ DO TV2 (mục 11.2).
- `frontend/e2e/v2-da-tien-te-fx.e2e.ts`: `gotoStable` (mục 11.3).
- `frontend/e2e/v2-b4.e2e.ts` (C1-14): kiểm toàn bộ dòng hiển thị, thứ tự khớp API, không lặp, không mã kỹ thuật.
- Không đổi backend, hợp đồng, deploy, `frontend/src`, ca `fx_rate`.

### 11.5 Trạng thái kiểm

- Typecheck E2E: PASS sau thay đổi.
- `git diff --check`: PASS.
- Live (ngày 2026-12-10, head `da521b3`): ba lượt đủ 62 ca, mỗi lượt 60 PASS và 2 FAIL (C1-14 trong `v2-b4`, FX-4 `rows_ok` trong `v2-sao-ke-theo-doi`). Ca `fx_rate` không phải số PASS ở cả ba lượt. Không có HTTP 502 và không có "Child process … died" trong log của cả ba lượt. Chi tiết và số đo RAM: [live-run-results-2026-12-10-c1-final.md](live-run-results-2026-12-10-c1-final.md).
- Chưa chạy: v1 (14 ca) và đối chiếu 14 cặp, vì QA độc lập làm sau.

### 11.6 Hai điểm treo nhỏ (đã sửa trong commit sau `bbb0ed8`)

- **JSDoc retry của `gotoStable` (`frontend/e2e/v2-da-tien-te-fx.e2e.ts`, chú thích phía trên `GOTO_RETRY_DELAYS_MS`) ghi tổng 40 s, sai.** Đã sửa chú thích để khớp mã. Ngân sách chờ là 35 s (timeout 45 s trừ dự trữ 10 s). Lũy kế các lần chờ là 2, 6, 14, 26, 40 s. Lần chờ 14 s không bao giờ được dùng, dù mảng có 5 mục. Cửa sổ thật là 26 s với 4 lần thử lại, và có thể ngắn hơn vì thời gian goto cũng tính vào ngân sách. Hằng số và hành vi không đổi, chỉ chú thích thay đổi.
- **Ca C1-14 (`frontend/e2e/v2-b4.e2e.ts`, ngay trước `allTextContents()`):** đã thêm `expect(dataGaps.locator("li")).toHaveCount(summary.output.data_gaps.length)` để chờ đủ số dòng render trước khi đọc nội dung. Không đổi assert nào khác. Lỗi thật của C1-14 vẫn còn: dòng lặp và mã kỹ thuật do backend, chưa sửa (mục 11.1).
- Hai thay đổi này nằm trong `frontend/**`, nên head mới khác `da521b3` và chưa được chạy live. Bằng chứng ở mục 11.7 không áp cho head mới.

### 11.7 Bằng chứng thuộc SHA nào

| Bằng chứng | Mã được kiểm | Tree | Lượt | Kết quả (62 ca) | Lỗi hạ tầng | RAM trước dựng (MB) |
|---|---|---|---|---|---|---|
| Triển khai v2 | `da521b3d164f8f145cdae675621ebd0250af403c` | `bf02c45d7670f4b32eb8e77848ab87dae74edb96` | 1 | 60 PASS, 2 FAIL | 0 skip, 0 Child died, 0 HTTP 502, 0 ETIMEDOUT, 0 ERR_NETWORK_CHANGED, 0 goto-retry | 3269 |
| Triển khai v2 | như trên | như trên | 2 | 60 PASS, 2 FAIL | như trên | 3208 |
| Triển khai v2 | như trên | như trên | 3 | 60 PASS, 2 FAIL | như trên | 3880 (sau drop_caches) |
| QA độc lập v1 (14 ca) | `bbb0ed88eda7cee1d37da0640a48bacee2fa11e4` | `4e601e9ec86bfd1a496ea92c9d37f47bd0b15a09` | 1, 2, 3 | 14/14 mỗi lượt | 0 skip, 0 Child died, 0 HTTP 502 | 3648; 3773 (sau drop_caches); 3399 |
| QA độc lập v2 (62 ca) | như trên | như trên | 1, 2, 3 | 60 PASS, 2 FAIL mỗi lượt | 0 skip, 0 Child died, 0 HTTP 502 | 3203; 3820 (sau drop_caches); 3390 |

- **Hai lỗi đỏ ở mọi lượt v2:** C1-14 (`v2-b4`) và FX-4 `rows_ok` (`v2-sao-ke-theo-doi`). Các lượt triển khai và QA đều thấy đúng hai ca này.
- **Nguồn từng con số:** số ca đếm từ dòng `N passed` và `N failed` trong `out.log` của từng tệp. Trạng thái thoát từ `summary.txt`. Lỗi tìm trong `out.log`, `edge.log`, `backend.log`, `up.log`. Bằng chứng gốc nằm ngoài Git, không đưa đường dẫn vào tài liệu này.
- **Nguồn commit của lượt triển khai:** script dựng đọc từ worktree cục bộ của lượt triển khai, nhưng log không ghi SHA lúc dựng. Mã `da521b3` được lấy từ báo cáo triển khai và mục 1 của `live-run-results-2026-12-10-c1-final.md`. Đây là nguồn gián tiếp, không phải log tự ghi.
- **Chênh lệch giữa `da521b3` và `bbb0ed8`:** chỉ hai tệp tài liệu (`git diff --stat`). Không có khác biệt trong `frontend/` hay `backend/`.
- **Phạm vi áp dụng:** bằng chứng trên áp cho `da521b3` và `bbb0ed8`. Không áp cho head mới của commit này, vì commit đổi `frontend/**`. Phải chạy lại trên ứng viên cuối.
- **Cổng RAM (ngưỡng 3072 MB):** lượt v1-3 và v2-3 bị chặn ở lần đầu bởi `up-qa.sh`, khi đo lại được 3069 MB (v1) và 3066 MB (v2). Biên bản QA độc lập (ngoài Git) ghi 3099 MB là sai: 3099 MB là số của bước đo trước đó (`pass-qa.sh`), số đó đã vượt cổng, không phải số chặn. Số đo trước của v1 là 3082 MB, cũng vượt cổng. Cả hai lượt chạy lại tuần tự đều đạt (v1 3399 MB, v2 3390 MB).
