# TV1-B3 · T33 / G-UI4 — bàn giao QA

**Trạng thái:** FX-6 và FX-7 có bằng chứng trên stack thật; hồi quy v1/v2 sạch trên head cuối; cổng frontend và CI của head kế thừa đều đạt. PR #84 giữ Draft/WIP. Leader quyết định tích hợp.

## 1. Mốc mã nguồn

| Mục | Giá trị |
|---|---|
| Nền `origin/main` | `f0fc70e9972fc8955db34ed23c06124f2649a79d` (đã có B2/T30) |
| Head mã kiểm thử | `266613b0e6bcf74a1b6ebe3b712a18d9cd14788f` |
| Tree | `50f0ac7ae7ddf244eaa51bce722ab7660e91e624` |
| Nhánh / PR | `tv1/g-ui4-giay-canh-bao` · #84 |
| CI head kế thừa `8580715` | Run [47848416563](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47848416563): 6/6 job success, gồm FX-0 67/67 |

Commit bàn giao chỉ sửa `frontend/**` và `docs/tv1/**`; backend, deploy và v1 `App.tsx` không đổi.

## 2. Stack và cách tái hiện

- **v2:** project `iprm-tv1-b3`, HTTPS `https://localhost:29443`, `VITE_UI_V2=true`, image `iprm-tv1-b3-{backend,frontend,edge}:local` dựng từ head.
- **v1:** project `iprm-tv1-b3-v1clean`, HTTPS `https://localhost:29743`, `VITE_UI_V2=false`, database giữ fixture T17 (AAPL 104 cho 20–23/10, `max(session_date)=2026-10-23`). Image frontend v1 dựng lại từ head.
- Seed v2: `seed-markets`, `seed-assets` (asset_catalog), `import-prices` (price_history_demo), `create-admin`, `seed-demo-v2`.
- Biến chạy Playwright: `IPRM_E2E_BASE_URL`, `IPRM_E2E_V2=on` (v2), `IPRM_E2E_PROVISION_VIA=host`, `IPRM_E2E_COMPOSE_PROJECT`, `IPRM_E2E_COMPOSE_FILE=deploy/compose.yaml`, `IPRM_E2E_ADMIN_EMAIL/PASSWORD`.
- **Tách fixture:** FX-6/FX-7 chạy trên database B3, **không** dùng chung database hồi quy. Trước mỗi lượt hồi quy, database được dựng lại (`down -v`, `up`, seed). Lượt đầu chạy lẫn đã làm nhiễu fixture B1 (NAV lệch); tách database thì 32/32 v2 đạt.

### Điều khiển đồng hồ (chỉ môi trường kiểm thử)

`create_order` dùng giờ thật của máy chủ, nên spec FX-6 đặt lệnh qua UI/API thật rồi chỉnh `paper_orders.order_date/order_time` về mốc fixture bằng SQL, sau đó chạy worker thật `match-paper-orders --as-of 2026-11-13`. Không sửa mã ứng dụng. Dịch vụ worker nền được dừng để kiểm soát thời điểm; lệnh một lượt chạy đúng module `app.worker` trong container backend (cùng biến môi trường, cùng `DATABASE_URL`).

- Spec FX-6: `frontend/e2e/v2-b3-fx6.e2e.ts` (helper `frontend/e2e/v2-b3-stack.ts`).
- Spec FX-7: `frontend/e2e/v2-b3-fx7.e2e.ts`.
- Worker FX-7: `python -m app.worker --once --job evaluate-alerts --as-of <D> --observations /tmp/fx7_observations.json`, tệp quan sát ánh xạ id quy tắc thật.

## 3. FX-6 · Giao dịch giấy ba tài khoản và bảng xếp hạng

Fixture `docs/tv3/v2/fixtures/fx6_paper.json`, đáp án `answers_v2.json` (`cases.FX-6`). Ngày chốt **2026-11-13**; phiên dữ liệu 02–13/11/2026; ABC/XSTC, lô 100, phí 0,15%/chiều, thuế bán 0,1%.

| Kỳ vọng (fixture) | API thực tế | UI thực tế |
|---|---|---|
| A tạo nhóm | POST 201, `id`, `portfolio_id`, `join_code` | Hiện tên nhóm và mã mời |
| Người ngoài xem bảng | GET leaderboard 404 `not_found` | Thu hồi thành viên phía máy chủ: UI nhận 404 và hiện “Không tìm thấy nhóm.” |
| B, C tham gia; tham gia lặp khi có nhiều danh mục | 200, cùng `id` nhóm, `portfolio_id` riêng của người gọi; join lặp trả cùng portfolio giấy | Mở “danh mục mô phỏng” đúng, không mở danh mục thật mới |
| A1 mua 100 @ 10.000 (02/11) | filled, phiên 02/11, giá 10.000, phí 1.500, thuế 0 | “Đã khớp”, phiên/giá hiển thị |
| A2 mua 200.000 (05/11) | matched → rejected `insufficient_cash`, không giao dịch | Hiện “Không đủ tiền (insufficient_cash)” |
| A3 bán 100 @ 10.400 (06/11) | filled, phí 1.560, thuế 1.040 | “Đã khớp” |
| A4 mua 100 15:01 (09/11) | filled phiên 10/11, giá 10.600, phí 1.590 | “Đã khớp” |
| B1 mua 200 @ 10.100 (03/11) | filled, phí 3.030 | “Đã khớp” |
| B2 mua 150 (04/11) | 201 rejected `invalid_lot_size`, `transaction_id=null` | Hiện lý do cạnh lệnh |
| B3 bán 100 @ 10.600 (10/11) | filled, phí 1.590, thuế 1.060 | “Đã khớp” |
| B4 bán 100 @ 10.900 (13/11) | filled, phí 1.635, thuế 1.090 | “Đã khớp” |
| C1–C4 | filled: 04/11 @10.200 (1.530); 10/11 @10.600 (1.590); 11/11 @10.700 (1.605/1.070); 13/11 @10.900 (1.635/1.090) | “Đã khớp” |
| Sổ trước/sau | 0/0/0 → **3/3/4** dòng `source='paper'`; mỗi lệnh khớp đúng một giao dịch; lệnh bị từ chối không thêm dòng | — |
| Chạy lại cùng `as_of` | Không thêm giao dịch (3/3/4 giữ nguyên) | — |
| Xếp hạng @ 13/11 | B 0,12% / C 0,07% / A 0,07%; MDD 0,00%; giao dịch 3/4/3; hạng 1/2/3 | Bảng Hạng–Tên–TWR–MDD–Giao dịch, **không** có cột nắm giữ/NAV |

Bằng chứng DB chi tiết (id nhóm, ba danh mục, từng lệnh, phí/thuế) ở `C:/tmp/b3/b3-evidence.json` trên máy chạy; không chứa mật khẩu/cookie/CSRF/email.

Ba ca biên cutoff (14:44 / 14:45 / 14:46) đã có trong `backend/tests/test_paper_fx6_pg.py` và `hand-calculations.md`; lượt này **không** chạy lại ba ca đó trên UI.

## 4. FX-7 · Cảnh báo và chuông thông báo

Fixture `fx7_alerts.json`, đáp án `answers_v2.json` (`cases.FX-7`). 15 quy tắc ánh xạ id thật; `sync_failed` do tài khoản admin sở hữu (API chỉ cho admin đặt). Ba lượt worker lịch sử 02–04/11/2026.

| Kỳ vọng (đáp án) | API thực tế | UI thực tế |
|---|---|---|
| D1: 8 kích hoạt, 1 chặn trùng | `fired=8`, `suppressed=1` (`duplicate_dedupe_key`) | — |
| D2: 0 kích hoạt, 1 chặn cooldown | `fired=0`, `suppressed=1` (`cooldown`); 19,00 không kích hoạt | — |
| D3: 1 kích hoạt | `fired=1` | — |
| Tổng sự kiện | 9 `dedupe_key` duy nhất: W-OVER 02/11 & 04/11, DD-EQ, DD-OVER, P-EQ, P-OVER, M-YES, S-PART, S-FAIL 02/11; M-YES/S-FAIL `email_failed`, còn lại `sent`/`in_app` | — |
| Lịch sử W-OVER | `/alert-rules/{id}/events`: 2 dòng (02/11, 04/11) | “Lịch sử” hiện **Phiên 2026-11-02** và **Phiên 2026-11-04**; sự kiện bị chặn không lưu nên không hiện |
| Thông báo | `/notifications`: 9 chưa đọc | Chuông “9 chưa đọc”, mở thấy 9 mục; đánh dấu 1 → **8**; tải lại vẫn 8 |
| Chạy lại ba phiên | Không thêm sự kiện/thông báo | Số chưa đọc giữ 8 |

### Endpoint admin (theo phiên đánh giá thực tế của backend)

- Endpoint lấy ngày theo múi giờ XSTC rồi chọn phiên gần nhất không sau ngày đó. Spec lấy **cặp phiên từ `trading_calendars`** (xử lý cuối tuần/nghỉ), không dùng ngày cố định và không dựa vào đồng hồ máy chạy Playwright.
- Lượt xanh trên stack sạch: phiên đánh giá **2026-12-08**, phiên liền trước **2026-12-07**; nạp ABC/XSTC **10.000** (12-07) và **10.200** (12-08). `POST /admin/alerts/evaluate` → **202**, `as_of=2026-12-08`, `fired=2`; A nhận **2** thông báo, đánh dấu 1 → còn **1** chưa đọc.
- F-B3-1 (đỏ → xanh): với giá cố định 04/12 và 07/12, ngày 08/12 phiên đánh giá là 08/12 (không có giá) nên phản hồi `fired=0` — ca đỏ. Bản sửa nạp đúng cặp phiên, ca xanh 2/2. Ca cũng tự kiểm chọn phiên cho ngày không giao dịch: ngày ngay sau phiên trước một khoảng cuối tuần/nghỉ phải chọn về đúng phiên trước khoảng trống đó.

### Đổi tài khoản A → B với phản hồi tới muộn

A có 1 chưa đọc; giữ phản hồi GET `/notifications` **thật** của A ở lớp trình duyệt, đăng xuất A, đăng nhập B (0 thông báo), rồi thả phản hồi A. UI B vẫn “0 chưa đọc” và mở chuông thấy “Chưa có thông báo.” **Mức kiểm:** UI + API thật, độ trễ được tiêm ở lớp mạng trình duyệt (không phải kiểm race phía máy chủ).

## 5. Kết quả PASS/FAIL/SKIP

| Bộ | Kết quả | Ghi chú |
|---|---|---|
| v1 `access` / `portfolio` / `risk` | **2/2 · 4/4 · 8/8 = 14/14 PASS** | Stack v1 head, T17 `2026-10-23` |
| v2 hồi quy (32) | **32/32 PASS** | B1 FX 4, B1 đa tiền 3, giữ lựa chọn 5, giao dịch L4 4, rủi ro L5 8, sao kê B2 5, truy cập L6 3 |
| B3 (5 ca) | **5/5 PASS** | `v2-b3-bell-mock` (mock UI) 1, `v2-b3-fx6` 1, `v2-b3-fx7` **2/2 sau sửa F-B3-1**, `v2-b3-paper` 1 |
| SKIP | 0 | Hai spec FX-6/FX-7 tự skip nếu thiếu biến stack (theo thiết kế) |

- Giới hạn đăng nhập Nginx 5r/m burst 5 theo IP: chạy theo lô, cách 55–60 giây. Một lượt gộp 5 ca B3 từng gặp 429 ở bước đăng nhập; chạy lại theo hai lô thì đạt. Không còn ca đỏ ở lượt cuối.
- `playwright test --list`: v1 **14**, v2 **37** (32 hồi quy + 5 B3).
- Bằng chứng F-B3-1 trên máy chạy: `C:/tmp/b3/fx7-red.log` (đỏ, `fired=0` ngày 08/12), `C:/tmp/b3/fx7-green-clean.log` (xanh 2/2 trên stack sạch), `C:/tmp/b3/b3-specs-fix.log` (B3 5/5). `npm run test:e2e:typecheck` sau sửa: mã thoát 0.

### Cổng frontend

`npm ci` · `npm test` **317/317** · `npm run build` · `npm run build:v2` · `npm run check:offline` · `npm run test:e2e:typecheck` — tất cả đạt (mã thoát 0).

### CI

Head kế thừa `8580715` đạt 6/6 (run 47848416563). Run của head bàn giao được liên kết trong báo cáo gửi QA/Leader sau khi push; commit bàn giao chỉ thêm tài liệu và spec v2 sau head đó.

## 6. Giới hạn và điểm cần theo dõi

- `GET /api/v1/paper-groups` vẫn chưa có; khôi phục nhóm sau tải lại tiếp tục bằng tham gia lại mã (Leader đã chấp nhận trong phạm vi B3). Yêu cầu hợp đồng giữ ở `docs/tv1/b3-yeu-cau-hop-dong-nhom-giay.md` cho DO TV2.
- `GET /assets` trên head này **có** trả `id` (ABC=24, MSA=1), khác ghi chú cũ trong `FX6-REPRO.md`; UI dùng id này làm `asset_id`.
- Ba ca biên cutoff FX-6 mới kiểm ở mức backend test, chưa chạy UI.
- Sự kiện cảnh báo bị chặn không lưu (thiết kế); lịch sử UI chỉ có kích hoạt/đã gửi.
- Đổi tài khoản A→B mới kiểm ở UI với độ trễ tiêm; chưa kiểm race phía máy chủ.
- Chỉnh thời gian đặt lệnh bằng SQL là thao tác của môi trường kiểm thử, không có trong mã ứng dụng.
- Không lưu mật khẩu, cookie, CSRF hay dữ liệu cá nhân trong hồ sơ này.
