# Biên bản QA · B3/T33 — giao dịch giấy, cảnh báo và thông báo (PR #84)

- Người kiểm: QA_TESTER độc lập (TV1).
- Biên bản trước (giữ nguyên): các lượt 1–5 trong [`..`](..) (`qa-l4-l6-bao-cao.md`, `luot-2/` … `luot-5-b2-t30/`).
- Hồ sơ tác giả: `docs/tv1/b3-wip.md` tại chính head được kiểm.
> **Cập nhật lượt kiểm lại (2026-12-08):** F-B3-1 đã được sửa trên head `81177ad462b9f9ab3e1faabd93f9b597aa6eb054`; verdict B3/T33 trên head này là **PASS** — chi tiết mục 0.1. Bảng verdict dưới đây giữ nguyên làm lịch sử cho head `673cd9b`.
- Môi trường: Docker 29.9.3 · Compose v5.7.0 · Node 24.14.0 · Playwright 1.65.0 (Chromium). Stack HTTPS `https://localhost:8443`, project `iprm-b3-qa`, seed demo; worker nền dừng để kiểm soát thời điểm khớp lệnh.

## 0. Verdict

| Hạng mục | SHA checkout | SHA nền | Tree | CI chuẩn | Kết quả | Verdict |
|---|---|---|---|---|---|---|
| B3/T33 · PR #84 | `673cd9bd709bf3215c3c4045af317e8d0272c389` | `f0fc70e9972fc8955db34ed23c06124f2649a79d` (`origin/main`, chứa B2; không đổi trong phiên) | `fa7da6dcbc760e4818fd2cb137ebdabd210b44ad` | **PASS 6/6** (run [47859805916](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47859805916)) | v2 hồi quy **32/32**; B3 official **4/5** (FX-7 ca 2 đỏ do fixture phụ thuộc ngày); với giá đúng ngày, B3 **5/5**; v1 **14/14**; cổng frontend 317/317 | **FAIL** — một ca chính thức đỏ; sản phẩm đạt, cần sửa fixture ngày của spec FX-7 |

- **Bảng tree trong hồ sơ:** dòng “Tree” `34076df8b252dd112a89d8bf0ee1adab3182b61a` khớp head mã kiểm thử `aa635f42894c5768f67f326274c8b1b323900bd4`. Head #84 hiện tại là commit tài liệu `673cd9b`, tree **`fa7da6d`**; `git diff aa635f4..673cd9b` **chỉ** đổi `docs/tv1/b3-wip.md` — mã và spec trùng.
- Head đã chứa `origin/main` (merge-base `f0fc70e`); không cần dựng cây ghép.

## 0.1 Kiểm lại F-B3-1 trên head `81177ad` — verdict B3/T33: PASS

| Hạng mục | SHA checkout | SHA nền | Tree | CI chuẩn | Kết quả | Verdict |
|---|---|---|---|---|---|---|
| B3/T33 · PR #84 (head sửa) | `81177ad462b9f9ab3e1faabd93f9b597aa6eb054` | `f0fc70e9972fc8955db34ed23c06124f2649a79d` (không đổi; head chứa nền) | `dff1b3e902bb316cef0a2a815f1d3783a96383ab` | **PASS 6/6** (run [47964303790](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47964303790)) | **B3 5/5 PASS, 0 SKIP**; FX-7 **2/2**; cổng frontend **317/317** | **PASS** |

- **Delta so với head lượt 1 `673cd9b`:** chỉ `frontend/e2e/v2-b3-fx6.e2e.ts`, `frontend/e2e/v2-b3-fx7.e2e.ts`, `docs/tv1/b3-wip.md` — **không** đổi mã ứng dụng hay spec hồi quy. Căn cứ kế thừa 32/32 v2 và 14/14 v1 từ lượt đầu (các log ở mục 6, head `673cd9b`).
- **Logic sửa (F-B3-1):** `ensureAdminCasePrices` lấy ngày theo **múi giờ sàn XSTC** (`exchanges.timezone = Asia/Ho_Chi_Minh`), chọn **hai phiên XSTC cuối không sau ngày đó** từ `trading_calendars`, nạp ABC/XSTC **phiên liền trước = 10.000**, **phiên đánh giá = 10.200**; ca admin khẳng định `as_of` trả về **đúng phiên đã nạp** và thêm probe chọn phiên khi ngày đầu vào là cuối tuần/nghỉ.
- **Số liệu môi trường (QA đo trên stack sạch):** ngày backend theo `Asia/Ho_Chi_Minh` = **2026-12-08**; **phiên đánh giá 2026-12-08**, **phiên liền trước 2026-12-07**; giá ABC đã nạp **12-07=10.000 → 12-08=10.200**; khoảng trống gần nhất trên lịch **12-05** (cuối tuần 12-05/06) và `sessionsUpTo(12-05)` chọn về **12-04** — đúng assertion của spec. Log: [`bang-chung/b3b-calendar-facts.txt`](bang-chung/b3b-calendar-facts.txt).
- **FX-7 (2/2 PASS):** [`bang-chung/b3b-fx7.log`](bang-chung/b3b-fx7.log). Ca endpoint admin: `202`, `as_of = 2026-12-08` (bằng phiên đã nạp); tài khoản A nhận **2** thông báo; đánh dấu một → **2 → 1** chưa đọc (DB: 2 tổng/1 chưa đọc; sự kiện trên phiên 12-08 = 2 — [`bang-chung/b3b-fx7-postrun.txt`](bang-chung/b3b-fx7-postrun.txt)); phản hồi **thật** của A tới muộn vẫn giữ chuông B ở **0** (mức UI + độ trễ tiêm).
- **Toàn bộ B3 (5/5, 0 SKIP):** paper 1/1, chuông mock 1/1 (phạm vi UI cô lập), FX-6 1/1 (chạy lại vì fixture đổi), FX-7 2/2 — [`b3b-paper.log`](bang-chung/b3b-paper.log), [`b3b-bell.log`](bang-chung/b3b-bell.log), [`b3b-fx6.log`](bang-chung/b3b-fx6.log), [`b3b-fx7-full.log`](bang-chung/b3b-fx7-full.log).
- **FX-6 chạy lại:** sổ giấy **3/3/4** dòng `source='paper'` trên ba danh mục (DB: 3, 4, 3 — [`bang-chung/b3b-fx6-ledger.txt`](bang-chung/b3b-fx6-ledger.txt)); 8 lệnh mua khớp, 4 lệnh bán khớp, 2 lệnh bị từ chối (`insufficient_cash`, `invalid_lot_size`); xếp hạng **B → C → A** và TWR/MDD khớp đáp án theo assertion của spec.
- **Cổng/CI:** `npm test` **317/317** (29 tệp), build v1/v2, offline, typecheck exit 0 — [`bang-chung/b3b-static.log`](bang-chung/b3b-static.log); `--list` v2 **37** ca — [`bang-chung/b3b-list-v2.log`](bang-chung/b3b-list-v2.log). CI 6/6 run 47964303790 đúng head.
- **Trạng thái F-B3-1: ĐÓNG.** Verdict B3/T33 trên head `81177ad`/tree `dff1b3e`: **PASS**. Theo chỉ đạo, khi QA xác nhận bộ B3 chính thức xanh trên tree này, Leader trình duyệt merge #84; quyết định merge thuộc Leader.

## 1. Lỗi chặn (F-B3-1): ca FX-7 “endpoint admin” phụ thuộc ngày chạy

- **Vị trí:** `frontend/e2e/v2-b3-fx7.e2e.ts:154` — ca thứ hai; `ensureAdminCasePrices` chỉ chèn ABC `2026-12-04=10000` và `2026-12-07=10200`, trong khi `POST /admin/alerts/evaluate` chạy với **ngày backend hiện tại**.
- **Kết quả mong đợi:** `202`, `fired ≥ 2` (2 quy tắc `price_change` của tài khoản A, ngưỡng 1, ABC +2%).
- **Kết quả thực tế trên head ngày QA (2026-12-08):**
  ```
  POST /api/v1/admin/alerts/evaluate → 202
  {"as_of":"2026-12-08","evaluated":6,"fired":0,"suppressed":0,"skipped":13,"is_simulated":false}
  ```
  ABC có giá mới nhất `2026-12-07` (không có close 12-08) → mọi quy tắc theo giá bị `skipped`; chuông A không có 2 thông báo nên ca đỏ ngay assertion `fired ≥ 2`.
- **Tái hiện:** chạy đúng như mục 3 trên head, ngày backend ≠ 2026-12-07. Log: [`bang-chung/b3-fx7.log`](bang-chung/b3-fx7.log).
- **Đã tách sản phẩm khỏi fixture:** QA chèn thêm giá ABC cho **đúng ngày evaluate** (`2026-12-08 = 10404`, +2,00% so với 12-07), chạy lại **spec chính thức**: **2/2 PASS** — log [`bang-chung/b3-fx7-rerun-datefix.log`](bang-chung/b3-fx7-rerun-datefix.log). Vậy sản phẩm đúng; lỗi nằm ở fixture ngày của spec.
- **Hướng sửa (1 chỗ):** trong `ensureAdminCasePrices`, chèn thêm close cho ngày evaluate động (ví dụ `CURRENT_DATE` của backend hoặc ngày lấy từ phản hồi `as_of`), không chỉ 12-07. Người phụ trách: tác giả TV1-B3 (#84).

## 2. Mốc và phạm vi

| Thành phần | Giá trị |
|---|---|
| SHA nền | `f0fc70e9972fc8955db34ed23c06124f2649a79d` |
| Head / checkout | `673cd9bd709bf3215c3c4045af317e8d0272c389` (branch `tv1/g-ui4-giay-canh-bao`) |
| Tree checkout | `fa7da6dcbc760e4818fd2cb137ebdabd210b44ad` |
| Tree mã kiểm thử trong hồ sơ | `34076df…` tại `aa635f4` (khác checkout chỉ ở tài liệu) |
| Viewport | Desktop Chrome **1280×720** cho paper/FX-6/FX-7/chuông (mặc định Playwright); không có ca mobile riêng cho B3. |
| Danh sách chốt | `--list`: v2 **37** (32 hồi quy + 5 B3) / 11 tệp; v1 **14** / 3 tệp — [`b3-list-v2.log`](bang-chung/b3-list-v2.log), [`b3-list-v1.log`](bang-chung/b3-list-v1.log) |

## 3. Cách chạy (đủ biến để spec không tự SKIP)

- v2 B3: `IPRM_E2E_BASE_URL`, `IPRM_E2E_V2=on`, `IPRM_E2E_PROVISION_VIA=host`, `IPRM_E2E_COMPOSE_PROJECT=iprm-b3-qa`, `IPRM_E2E_REPO_ROOT`, `IPRM_E2E_COMPOSE_FILE=deploy/compose.yaml`, `IPRM_E2E_ADMIN_EMAIL/PASSWORD`. Không ca nào bị SKIP.
- Thứ tự: dừng worker nền (`compose stop worker`); chạy `v2-b3-paper` → `v2-b3-bell-mock` → `v2-b3-fx6` → `v2-b3-fx7`, restart `edge` giữa các tệp. FX-6 chỉnh `paper_orders.order_date/order_time` bằng SQL **trong DB thử nghiệm** sau khi đặt lệnh qua UI/API thật, rồi chạy worker thật `match-paper-orders --as-of 2026-11-13`; không sửa mã ứng dụng.
- Hồi quy: `down -v`, dựng lại DB, seed demo (tách khỏi dữ liệu B3). v1: build v1, xóa giá fixture B1/B2 (91 dòng giá + 2 tỷ giá), `max(session_date)=2026-10-23`, chạy lại `provision-portfolio.py` + `provision-risk.py`.

## 4. FX-6 · giao dịch giấy — kỳ vọng → API → UI

Dữ liệu fixture `fx6_paper.json`, đáp án `answers_v2.json`; ngày chốt 2026-11-13; ABC/XSTC, lô 100, phí 0,15%/chiều, thuế bán 0,1%.

| Hạng mục | Kỳ vọng | API/DB (QA đo) | UI (ca chính thức) | Kết quả |
|---|---|---|---|---|
| A1 mua 100 @ 10.000 (02/11) | filled, phiên 02/11, phí 1.500 | `filled`, fill 02/11 @10000, transaction buy fee **1.500** | “Đã khớp”, phiên/giá hiển thị | PASS |
| A2 mua 200.000 (05/11) | rejected `insufficient_cash`, không giao dịch | `rejected`, reason `insufficient_cash`, `transaction_id=null` | “Không đủ tiền (insufficient_cash)” | PASS |
| A3 bán 100 @ 10.400 (06/11) | filled, phí 1.560, thuế 1.040 | `filled`, sell fee **1.560**, tax **1.040** | “Đã khớp” | PASS |
| A4 mua 100 15:01 (09/11) | filled phiên 10/11 @10.600, phí 1.590 | `filled`, fill session **11-10** @10600, fee **1.590** | “Đã khớp” | PASS |
| B1 mua 200 @10.100 (03/11) | filled, phí 3.030 | `filled`, buy fee **3.030** | “Đã khớp” | PASS |
| B2 mua 150 (04/11) | rejected `invalid_lot_size`, `transaction_id=null` | `rejected`, không rút tiền | Lý do cạnh lệnh | PASS |
| B3/B4 bán 100 @10.600 / 10.900 | filled, phí+thuế 1.590+1.060 / 1.635+1.090 | khớp | “Đã khớp” | PASS |
| C1–C4 | filled 04/11 @10.200 (1.530); 10/11 @10.600 (1.590); 11/11 @10.700 (1.605/1.070); 13/11 @10.900 (1.635/1.090) | khớp | “Đã khớp” | PASS |
| Sổ trước/sau | 0/0/0 → **3/3/4** dòng `source='paper'`, mỗi lệnh khớp đúng một giao dịch | DB: 3 / 3 / 4 dòng | — | PASS |
| Chạy lại worker cùng as_of | không thêm dòng | `again === after` (spec) | — | PASS |
| Xếp hạng @13/11 | B 0,12% / C 0,07% / A 0,07%; MDD 0,00%; giao dịch 3/4/3; hạng 1/2/3 | API leaderboard khớp đáp án; bảng không có cột nắm giữ/NAV | Bảng Hạng–Tên–TWR–MDD–Giao dịch | PASS |
| Người ngoài nhóm | 404 `not_found` | thu hồi membership phía máy chủ → API 404 | UI “Không tìm thấy nhóm.” | PASS |
| Tham gia lặp (nhiều danh mục) | trả **cùng** `portfolio_id` danh mục giấy | join lặp trả cùng portfolio | Mở “danh mục mô phỏng” đúng | PASS |

- Bằng chứng DB độc lập từ stack QA (không dùng JSON trên máy tác giả): [`bang-chung/b3-fx6-paper-tx.txt`](bang-chung/b3-fx6-paper-tx.txt) (từng giao dịch paper: loại, ngày, giá, phí, thuế) + đối chiếu lệnh trong mục 4 đáp án; log spec [`bang-chung/b3-fx6.log`](bang-chung/b3-fx6.log).
- **Ba ca biên cutoff** (14:44/14:45/14:46) kiểm ở **mức backend**: `backend/tests/test_paper_fx6_pg.py::test_boundary_cases_fill_by_cutoff_in_their_own_group_outside_the_ranking`; chạy trong job Backend của CI head (run 47859805916). Không chạy lại qua UI (đúng hồ sơ mục 6).
- **Chỉnh thời điểm đặt lệnh** chỉ là thao tác SQL trên DB thử nghiệm, không có trong mã sản phẩm.

## 5. FX-7 · cảnh báo và thông báo — kỳ vọng → API → UI

| Hạng mục | Kỳ vọng | API/DB (QA đo) | UI | Kết quả |
|---|---|---|---|---|
| Ba phiên worker | D1 fired 8/suppressed 1 (`duplicate_dedupe_key`); D2 fired 0/suppressed 1 (`cooldown`); D3 fired 1 | `[8,0,1]`; DB: **9 sự kiện, 9 `dedupe_key`** duy nhất; delivery `sent/in_app` + 2 `email_failed` (M-YES, S-FAIL) | — | PASS |
| Lịch sử W-OVER | 2 dòng (02/11, 04/11) | `/alert-rules/{id}/events` 2 dòng | “Lịch sử” hiện Phiên 02/11 và 04/11; sự kiện bị chặn không hiện | PASS |
| Thông báo | 9 chưa đọc; đánh dấu 1 → 8; reload giữ 8 | DB: owner 9 tổng / **8 chưa đọc** sau đánh dấu | Chuông “9 chưa đọc” → “8 chưa đọc” | PASS |
| Chạy lặp ba phiên | không thêm sự kiện/thông báo | 9 sự kiện giữ nguyên | 8 giữ nguyên | PASS |
| `/admin/alerts/evaluate` | 202; tài khoản A nhận **2** thông báo | **Xem F-B3-1**: trên ngày 12-08 trả `fired=0, skipped=13` vì thiếu giá hôm nay; sau khi chèn giá 12-08 → fired đủ 2, A nhận 2 | chuông A “2 chưa đọc”; đánh dấu 1 → “1 chưa đọc”, `unread_count=1` | **FAIL official (F-B3-1)** · PASS sau fixture ngày |
| Đổi tài khoản A→B với phản hồi A tới muộn | B giữ 0, không bị A (1) ghi đè | Phản hồi `/notifications` **thật** của A bị giữ ở lớp trình duyệt; thả sau khi B đăng nhập | Chuông B “0 chưa đọc”; mở thấy “Chưa có thông báo.” | PASS (mức UI + độ trễ tiêm; không phải race máy chủ) |

- Bằng chứng DB (đã che tài khoản): [`bang-chung/b3-fx7-db-masked.txt`](bang-chung/b3-fx7-db-masked.txt) — mỗi lượt owner 9 sự kiện/9 dedupe, 9 tổng/8 chưa đọc; A của ca admin 2 thông báo. Logs: [`b3-fx7.log`](bang-chung/b3-fx7.log) (đỏ ngày), [`b3-fx7-rerun-datefix.log`](bang-chung/b3-fx7-rerun-datefix.log) (2/2 sau fixture ngày).
- **Ca chuông dùng phản hồi giả lập:** `v2-b3-bell-mock.e2e.ts` là kiểm **cô lập UI** (mock `/api/v1/**`), không phải bằng chứng FX-7 trên API thật — đã ghi rõ trong tệp và tại đây.

## 6. Hồi quy và cổng

| Bộ | Kết quả | Log |
|---|---|---|
| v2 hồi quy (B1 7, L3/T10 5, L4 4, L5 8, B2 5, L6 3) | **32/32 PASS** | [`b3-reg-a.log`](bang-chung/b3-reg-a.log), [`b3-reg-b.log`](bang-chung/b3-reg-b.log), [`b3-reg-c.log`](bang-chung/b3-reg-c.log) |
| B3 official — paper, chuông mock, FX-6, FX-7 | **4/5 PASS**, 1 FAIL (F-B3-1) | [`b3-paper.log`](bang-chung/b3-paper.log), [`b3-bell-mock.log`](bang-chung/b3-bell-mock.log), [`b3-fx6.log`](bang-chung/b3-fx6.log), [`b3-fx7.log`](bang-chung/b3-fx7.log) |
| B3 official sau fixture ngày (spec FX-7 chạy lại) | **2/2 PASS** cho FX-7 → toàn B3 5/5 trong cấu hình này | [`b3-fx7-rerun-datefix.log`](bang-chung/b3-fx7-rerun-datefix.log) |
| v1 `access` / `portfolio` / `risk` | **2/2 · 4/4 · 8/8 = 14/14 PASS** | [`b3-v1-lan1-f5.log`](bang-chung/b3-v1-lan1-f5.log), [`b3-v1-portfolio-lan4.log`](bang-chung/b3-v1-portfolio-lan4.log) |
| Cổng frontend | `npm test` **317/317** (29 tệp); build v1/v2, offline, typecheck E2E: exit 0 | [`b3-static.log`](bang-chung/b3-static.log) |
| CI 6/6 | run [47859805916](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47859805916) — đúng head `673cd9b` | — |

- **F5 tái xuất (v1, có sẵn — không do #84):** `portfolio.e2e.ts:64` đọc `response.json()` sau khi điều hướng; đỏ 2 lượt liên tiếp (`b3-v1-lan1-f5.log`, `b3-v1-portfolio-rerun.log`), chạy riêng T17-13a xanh (`b3-v1-t17-lan3.log`), chạy lại cả tệp **4/4** (`b3-v1-portfolio-lan4.log`). Tệp v1 không bị #84 sửa (`git diff` rỗng). Giữ nguyên mục theo dõi F5 ngoài phạm vi B3.
- Giới hạn đăng nhập 5r/m: chạy theo tệp + restart edge; không gặp 429 ở các lượt cuối.

## 7. Quyết định đã chốt và mục chưa kiểm

- **Giữ quyết định reload:** sau tải lại, người dùng **tham gia lại bằng mã mời**; API **chưa có** `GET /paper-groups` liệt kê nhóm đang theo dõi (yêu cầu hợp đồng để DO TV2 tại `docs/tv1/b3-yeu-cau-hop-dong-nhom-giay.md`). Không coi đây là lỗi B3 trong phạm vi đã chốt.
- Chưa kiểm: mobile cho B3; race phía máy chủ cho A→B (chỉ kiểm UI + độ trễ tiêm); ba ca cutoff chỉ ở mức backend (theo hồ sơ, đã chạy trong CI); `GET /assets` trả `id` — dùng được trên head (ABC=32).
- Trace/ảnh không bật. Log đã che tài khoản; không có mật khẩu/cookie/CSRF trong bằng chứng.

## 8. Phụ lục bằng chứng

| Tệp | Nội dung |
|---|---|
| [`bang-chung/b3-static.log`](bang-chung/b3-static.log) | Cổng frontend 317/317, build/offline/typecheck |
| [`bang-chung/b3-list-v2.log`](bang-chung/b3-list-v2.log), [`b3-list-v1.log`](bang-chung/b3-list-v1.log) | Danh sách chốt 37 v2 / 14 v1 |
| [`bang-chung/b3-paper.log`](bang-chung/b3-paper.log) | B3 paper (API thật) |
| [`bang-chung/b3-bell-mock.log`](bang-chung/b3-bell-mock.log) | Chuông — mock UI (phạm vi cô lập) |
| [`bang-chung/b3-fx6.log`](bang-chung/b3-fx6.log) | FX-6 đầy đủ |
| [`bang-chung/b3-fx6-paper-tx.txt`](bang-chung/b3-fx6-paper-tx.txt) | Giao dịch paper từ DB QA (loại/ngày/giá/phí/thuế) |
| [`bang-chung/b3-fx7.log`](bang-chung/b3-fx7.log) | FX-7 lượt đỏ (F-B3-1) |
| [`bang-chung/b3-fx7-rerun-datefix.log`](bang-chung/b3-fx7-rerun-datefix.log) | FX-7 2/2 sau khi chèn giá đúng ngày |
| [`bang-chung/b3-fx7-db-masked.txt`](bang-chung/b3-fx7-db-masked.txt) | Sự kiện/thông báo từ DB QA (đã che tài khoản) |
| [`bang-chung/b3-reg-a.log`](bang-chung/b3-reg-a.log), [`b3-reg-b.log`](bang-chung/b3-reg-b.log), [`b3-reg-c.log`](bang-chung/b3-reg-c.log) | 32 ca hồi quy |
| [`bang-chung/b3-v1-lan1-f5.log`](bang-chung/b3-v1-lan1-f5.log), [`b3-v1-portfolio-rerun.log`](bang-chung/b3-v1-portfolio-rerun.log), [`b3-v1-t17-lan3.log`](bang-chung/b3-v1-t17-lan3.log), [`b3-v1-portfolio-lan4.log`](bang-chung/b3-v1-portfolio-lan4.log) | v1 14/14 + chuỗi F5 |
| [`bang-chung/b3b-static.log`](bang-chung/b3b-static.log), [`b3b-list-v2.log`](bang-chung/b3b-list-v2.log) | Head `81177ad`: cổng 317/317; danh sách 37 v2 |
| [`bang-chung/b3b-calendar-facts.txt`](bang-chung/b3b-calendar-facts.txt), [`b3b-fx7.log`](bang-chung/b3b-fx7.log), [`b3b-fx7-postrun.txt`](bang-chung/b3b-fx7-postrun.txt) | Lượt kiểm lại F-B3-1: phiên đánh giá/liền trước, giá 10.000→10.200, FX-7 2/2 |
| [`bang-chung/b3b-paper.log`](bang-chung/b3b-paper.log), [`b3b-bell.log`](bang-chung/b3b-bell.log), [`b3b-fx6.log`](bang-chung/b3b-fx6.log), [`b3b-fx6-ledger.txt`](bang-chung/b3b-fx6-ledger.txt), [`b3b-fx7-full.log`](bang-chung/b3b-fx7-full.log) | B3 5/5 trên head `81177ad` |

## 9. Điều kiện áp dụng

- Kết quả gắn với head `673cd9b`/tree `fa7da6d` và nền `f0fc70e`. Nếu head hoặc `origin/main` đổi, phải chạy lại `--list` và các bộ ca tương ứng; F-B3-1 cần được sửa và chạy lại FX-7 trên head mới.
- Verdict theo head: `673cd9b` = **FAIL** (F-B3-1, lịch sử); `81177ad` = **PASS** sau khi F-B3-1 đóng (mục 0.1). Quyết định merge thuộc Leader.
