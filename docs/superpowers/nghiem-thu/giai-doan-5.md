# Biên bản nghiệm thu Giai đoạn 5 · Dữ liệu trực tiếp (Task 20–22)

Ngày 12/12/2026. Nhánh `v3/thi-truong`. Phạm vi gồm Task 20–22. Dừng trước Task 23.

**Quyết định của Chủ dự án: chốt nghiệm thu Giai đoạn 5 tại commit cục bộ `b565f14a210b87488a696e09ab8517b8e50463e8`.** CI trên commit này chưa chạy. Hai ca kiểm trên trình duyệt với bản sửa SSE cuối được ghi ở mục 4.

## 1. Mã và commit

| Commit | Cha | Nội dung |
|---|---|---|
| `eb479eb39f9f26d126a19dcc1f28ff0ee93baff0` | `5a994191b4921a12c90055c3e81102bdf1e24427` | Task 20 · Feed Binance và bộ giả lập |
| `5f719e89578af4f17f5273d3af2d266f21dd9715` | `eb479eb…` | Sửa Task 20 · Giữ thứ tự nến và nhãn nguồn quote |
| `8c64db6a16258032a9c398cd1cce8e61c698bf5d` | `5f719e89578af4f17f5273d3af2d266f21dd9715` | `feat(v3): luồng SSE và dịch vụ feed` (11 tệp) |
| `9d60cb3db4c7a8b4746dffd8ebe6e903b5bfd1ab` | `8c64db6a…` | `feat(v3): nến và watchlist cập nhật trực tiếp` (8 tệp) |
| `b565f14a210b87488a696e09ab8517b8e50463e8` | `9d60cb3db4c7a8b4746dffd8ebe6e903b5bfd1ab` | Sửa Task 22 · Dừng nối lại SSE khi phiên hết hạn (3 tệp) |

Task 21: `backend/app/services/stream.py`, `backend/app/api/v1/stream.py`, `backend/app/api/v1/router.py`, `backend/app/services/instruments.py`, `backend/tests/test_v3_stream_pg.py`, `backend/tests/test_v3_instruments_api_pg.py`, `docs/hop-dong/openapi.yaml`, `docs/hop-dong/mau/v3.json`, `deploy/compose.v3.yaml`, `deploy/nginx/default.conf.template`, `deploy/qa/v3-stream-smoke.ps1`.

Task 22 (trong `frontend/src/v2/workspace/`): `useLiveStream.ts`, `live-model.ts`, `StatusBadge.tsx`, `live-model.test.ts`, `LiveChart.tsx`, `WatchlistPanel.tsx`, `WorkspacePage.tsx`, `workspace.css`.

Chưa push. Kiểm trực tiếp remote khi chốt: `origin/v3/thi-truong` ở `2a4f6a3`, `origin/main` ở `d093ed1`. CI trên mốc chốt chưa chạy.

## 2. Kiểm tra tự động

| Phần | RED | GREEN |
|---|---|---|
| SSE backend | `test_v3_stream_pg.py` lỗi import khi chưa có mã | 25 pass |
| Chọn nến mô phỏng | test mới đỏ: nhận `binance_spot`, cần `simulated` | pass |
| Hạ tầng | `config --services` v3 không có `feed` | có `feed`; cấu hình không override không có `feed`; `nginx -t` đạt |
| Frontend | thiếu module `live-model`; sau đó 1 đỏ / 41 xanh (ưu tiên "Đang nối lại…") | 42 pass. Test `withFlash` viết sau hàm, không có bước đỏ |

Main agent chạy lại:

- `pytest` bốn tệp (`test_v3_stream_pg`, `test_v3_feed_runner`, `test_v3_feed_store_pg`, `test_v3_instruments_api_pg`): **83 pass, 0 fail, 0 skip**.
- `kiem_tra_mau.py`: exit 0 (79 endpoint implemented).
- `npm test -- live-model` exit 0 (42 pass); `npm test` exit 0 (487 pass); `build`, `build:v2`, `check:offline`, `test:e2e:typecheck`: exit 0.
- Toàn bộ pytest backend (chạy thêm trên `9d60cb3`): **2866 pass, 0 fail, 12 skip, 1 xfail** (34 phút 40 giây). 12 skip: 11 do máy không có `sh` (`test_deploy_config.py`), 1 do không đặt `IPRM_FX8_GAP01_OUT`. Không tệp nào của Giai đoạn 5 bị skip.

Lỗi tích hợp đã gặp và đã sửa: container `feed` thoát liên tục, log `Từ chối khởi động: thiếu SECRET_KEY…`. `up --wait` vẫn báo đạt vì healthcheck bị tắt. Sửa: truyền `SECRET_KEY` cho `feed` và thêm healthcheck kiểm tiến trình.

Điều phối chạy lại độc lập trên `9d60cb3`: 83 test backend đạt, 0 skip, hợp đồng có 79 endpoint đã cài và 57/57 ca tự kiểm đạt. Trên bản sửa `b565f14`: `useLiveStream` 14/14, `live-model` 42/42, toàn bộ frontend 501/501 trong 49 tệp. `build`, `build:v2`, `check:offline`, `test:e2e:typecheck` và `git diff --check` đều đạt.

## 3. Nghiệm thu trên stack thật (`iprm-v3`, `https://localhost:9443`, phiên do Chủ dự án đăng nhập)

Main agent ghi nhận các phép thử dưới đây trên `9d60cb3`, trước bản sửa retry SSE cuối.

| Mục | Kết quả | Bằng chứng (giờ UTC) |
|---|---|---|
| SSE qua Nginx | Đạt | `status` và `quote` đầu tiên sau 44 ms, rồi các đợt cách nhau khoảng 1 giây (1,0; 2,0; 3,0; 4,25 … 10,25 s). Header: `text/event-stream`, `no-cache`, `X-Accel-Buffering: no`, `nosniff`, `DENY`. Không cookie: 401 |
| BTCUSDT, XAUUSD live | Đạt | Nến đổi trong cửa sổ 10 s (BTC 47693,48 → 47707,50; XAU 3732,88 → 3732,89). So với ticker Binance Spot/Futures, 3 lượt lúc ~09:16–09:17: sai lệch 0,0000%–0,0081% (< 0,1%) |
| Sáu khung, đổi nhanh | Đạt | 1m, 5m, 15m, 1h, 4h, 1d: mỗi lần đúng một luồng mở, sự kiện `bar` đúng mã, khung, nguồn. Đổi nhanh 1h→1d→1h và XAUUSD→EURUSD→BTCUSDT→XAUUSD: còn một luồng `5:1h`, không lẫn tick |
| Giữ vùng xem và zoom | Đạt (quan sát bằng ảnh chụp) | Zoom, kéo về quá khứ, chờ 20 s có tick và qua một lần đồng bộ lịch sử: khung nhìn không đổi |
| Nến, Đường, khối lượng | Đạt (quan sát bằng ảnh chụp) | Cả hai chế độ vẽ và cập nhật |
| Watchlist và nguồn | Đạt | 106 lần đổi giá nháy đúng chiều (45 lên, 61 xuống), 0 sai. Cờ EURUSD giữ khi giá chạy, đã trả về trạng thái cũ. EURUSD "Mô phỏng"; XAUUSD có "Hợp đồng Binance XAUUSDT" |
| Mất và phục hồi feed | Đạt | Kill `feed` 09:20:39: "Trễ" 09:20:50, "Mất kết nối" 09:20:55. Start 09:21:02: tự về "Trực tiếp", lịch sử tải lại 1 lần. Nến 1m BTC, XAU 30 phút gần nhất: 0 chỗ hổng |
| Backend khởi động lại | Đạt | "Đang nối lại…" 09:23:58 → "Trực tiếp" 09:24:08 |
| Mô phỏng không cần Binance | Đạt | `IPRM_FEED_MODE=simulated`, chặn 4 tên miền Binance bằng `extra_hosts` (override tạm ngoài repo): 16/16 mã `simulated`, giá đổi, REST candles nguồn `simulated`, `feed` chỉ có socket tới PostgreSQL |
| Hồi quy | Đạt | Trang Thị trường (`#/ma`) mở được; health v2 8443 `ok`, container v2 không bị tạo lại, không có dịch vụ `feed`; `main` không đổi |

**Trạng thái sau kiểm:** `feed` v3 ở chế độ `live`, không còn `extra_hosts`; 5 mã Binance `live`, 11 mã `simulated`; Alembic `0015_live_quotes`. Không xóa volume, không reset DB, không nạp lại seed.

Khi chốt biên bản, điều phối kiểm lại health v3 `9443` và v2 `8443`: cả hai trả `ok`. Container `iprm-v3-feed-1` báo `healthy`.

## 4. Chưa xác minh và lỗi còn lại

- **SSE trên bản sửa `b565f14`:** test tự động xác nhận `401` dừng retry qua nhiều chu kỳ, chỉ thông báo hết phiên một lần. Test `502` xác nhận tự nối lại sau khi backend mô phỏng phục hồi và đồng bộ lịch sử đúng một lần. Chưa chạy lại hai ca này trên trình duyệt với phiên thật và backend v3 khởi động lại.
- **CI:** chưa chạy trên `b565f14`, do nhánh chưa push. Quyết định chốt của Chủ dự án được ghi với trạng thái này.
- **Task 20 chỉ bảo vệ thứ tự gói trong một tiến trình.** Việc bảo vệ nến đang mở qua lần khởi động lại chưa được xác minh; đợt này không mở migration mới.
- Phần trăm trong ngày của 5 mã Binance hiện "—", nên tab Tăng/Giảm thiếu chúng: lịch sử 1m bù 1.000 nến (~16,7 giờ), chưa đủ 24 giờ. Tự hết sau khi feed chạy liên tục đủ lâu.
- Trục thời gian ở khung trong ngày chỉ hiện ngày, không hiện giờ (có từ Task 17).
- Sau khi `feed` khởi động lại, spot mất khoảng 36 giây mới `live` lại vì bù toàn bộ lịch sử REST trước khi đọc tin (Task 20).
- Healthcheck của `feed` chỉ kiểm tiến trình, không phát hiện vòng lặp treo.
- Lỗi khác `401` vẫn thử lại mỗi 3 giây. Bản sửa cuối giữ nhịp này để phục hồi sau gián đoạn tạm thời.
- Route stream kiểm tham số (422) trước khi kiểm phiên còn hiệu lực; `watch` chứa mã không tồn tại thì bị bỏ qua; chưa giới hạn số luồng mỗi người dùng.

## 5. Khác với plan

- `feed` khai trong `compose.v3.yaml`, không phải `compose.yaml` (theo brief Task 21).
- Nến 1h/4h lấy từ 1h, 1d từ 1d (theo Task 16), không gộp tất cả từ 1m.
- SSE dùng async generator, đọc DB trong thread pool, thay cho generator đồng bộ.
- Sự kiện `bar` gửi cả ô liền trước để không mất giá đóng cuối.
- Sửa thêm `app/services/instruments.py` và test của nó (ngoài danh sách tệp Task 21, Chủ dự án đã duyệt ngày 12/12/2026): chế độ `simulated` thì nến và giá danh mục dùng nguồn mô phỏng.

## 6. Tài liệu còn ngoài commit

`docs/superpowers/nghiem-thu/giai-doan-1…5.md`, `docs/superpowers/plans/` (chi tiết giai đoạn 2–3, plan và rà soát realtime), `docs/superpowers/specs/2026-12-12-ban-bieu-do-realtime-design.md`, thay đổi chưa commit ở `docs/superpowers/plans/2026-12-11-man-hinh-thi-truong.md`.
