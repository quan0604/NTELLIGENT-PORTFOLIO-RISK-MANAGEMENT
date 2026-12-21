# Chuẩn bị nghiệm thu EURUSD (OANDA) & Lịch USD task riêng — T0 và staging

> Trạng thái tài liệu: chuẩn bị trước lượt staging riêng. Mọi kết quả hiện có là **fixture/mock**
> trên các ứng viên đã QA trong nhánh `v3/thi-truong`; **không** phải nghiệm thu live.
> Hai cờ `IPRM_EURUSD_LIVE` / `IPRM_USD_CALENDAR_LIVE` mặc định `false`.
> Tài liệu này không đánh dấu đạt mục nào chưa có bằng chứng thật.
>
> Thứ tự thực hiện bắt buộc (mục 1.4): **điều kiện thu mẫu → bước thu mẫu có kiểm soát →
> cổng đối chiếu hợp đồng → cổng trước nghiệm thu thật → cổng dừng/rollback**. Payload thật
> được thu *ở bước thu mẫu*, không phải điều kiện tiên quyết để bắt đầu chính bước đó;
> quyền thu mẫu không tự động thành quyền nghiệm thu. Hai nguồn tiến riêng theo các cổng này.

## 1. Rà soát T0 theo từng nguồn

### 1.1 OANDA v20 — EUR_USD

Hiện trạng mã: pricing stream HTTP (PRICE/HEARTBEAT) + REST M1 `mid`, giá giữa
`(bid+ask)/2`, nến tick là tạm (`is_final=false`), REST `complete=True` là nguồn chuẩn
(`backend/app/feed/oanda.py`, `runner.py`); cờ `IPRM_EURUSD_LIVE` mặc định tắt.

| Hạng mục T0 | Cần xác nhận trước cổng tương ứng (mục 1.4) | Trạng thái |
|---|---|---|
| Quyền truy cập | Tài khoản **Practice** được chọn: `accountId` + personal access token thuộc đúng tài khoản đó, có quyền đọc pricing stream và candles cho `EUR_USD`; môi trường Practice (`api-fxpractice`/`stream-fxpractice` là mặc định trong cấu hình) | **CHƯA KIỂM LIVE** — chưa có tài khoản/token thật trong môi trường chuẩn bị |
| Gói dữ liệu được duyệt | Phạm vi dùng cho rehearsal nội bộ: stream giá + nến M1 `price=M` của EUR_USD; không dùng dữ liệu live account cho lượt này | **CHƯA XÁC NHẬN** — cần ghi nhận gói/quyền của tài khoản được chọn |
| Quyền lưu/hiển thị | Lưu nến/quote phái sinh trong DB ứng dụng và hiển thị cho người dùng đăng nhập; không phát lại dữ liệu thô ra bên thứ ba | **CHƯA XÁC NHẬN** theo điều khoản của tài khoản được chọn |
| Hợp đồng streaming | Dòng `PRICE` (`instrument/time/bids/asks`), `HEARTBEAT`, sai số thời gian RFC3339 nano-giây; REST `/candles` trả `complete`, `volume`, `mid{o,h,l,c}` | Đã khớp tài liệu OANDA v20; **payload thật chưa đối chiếu** |
| Mẫu payload cần thu thập | Ít nhất: 3 dòng PRICE liên tiếp + 1 HEARTBEAT; 1 phản hồi REST M1 gồm nến `complete=false` mới nhất và nến đã hoàn tất; 1 phản hồi lỗi (sai token) để bảo đảm log không lộ token | **Chưa có** — thu ở **Pha B** (mục 1.4) sau khi đạt cổng A; chưa thực hiện |

**Điều kiện xác nhận lịch phiên/DST/nghỉ lễ (bắt buộc trước khi coi phiên là đúng):**
`backend/app/feed/fx_session.py` hiện dùng lịch công khai OANDA US: mở Chủ nhật 17:05 →
Thứ sáu 16:59 `America/New_York` (tự xử lý EST/EDT), nghỉ bảo trì روزانه 16:59–17:05,
mặc định đóng cửa 25/12 và 01/01; `services/stream.py` dùng nhãn này để phân biệt
"Đóng cửa thị trường" với mất kết nối. Trước cổng đối chiếu hợp đồng (pha C, mục 1.4)
phải đối chiếu với tài khoản Practice được chọn:

1. Giờ giao dịch EUR_USD của chính tài khoản/môi trường đó (giờ mở cửa Chủ nhật và
   đóng cửa Thứ sáu theo giờ New York, cả EST lẫn EDT) — nếu lệch với mặc định trong mã
   thì cập nhật `fx_session.py` kèm test trước khi chạy.
2. Danh sách ngày nghỉ lễ/đóng cửa sớm của năm chạy (không chỉ 25/12, 01/01).
3. Thời điểm chuyển DST (tháng 3/tháng 11): giả định mở phiên Chủ nhật 17:05
   `America/New_York` tương đương **22:05 UTC khi EST (UTC−5)** và **21:05 UTC khi EDT
   (UTC−4)** — đây chỉ là phép đổi giờ của giả định trên, vẫn phải đối chiếu với tài
   khoản Practice được chọn (giờ mở cửa thực tế của tài khoản có thể khác).
Ghi lại nguồn đối chiếu + ngày đối chiếu vào hồ sơ lượt chạy; không tự suy từ lịch công khai.

### 1.2 Trading Economics — Lịch kinh tế USD

Hiện trạng mã: snapshot REST `calendar/country/united%20states` + WebSocket
`wss://stream.tradingeconomics.com/?client=...`, chỉ US `importance >= 2`, lưu UTC,
hiển thị `Asia/Ho_Chi_Minh`; frame WS thiếu `LastUpdate` (nếu có) bị cách ly và đối soát bằng
snapshot (`backend/app/market_data/economic_provider.py`, `services/economic_sync.py`).

| Hạng mục T0 | Cần xác nhận trước cổng tương ứng (mục 1.4) | Trạng thái |
|---|---|---|
| Quyền truy cập | API key (và secret nếu gói yêu cầu dạng `key:secret` cho WS) thuộc gói có calendar snapshot **và** streaming; số lần gọi/quota của gói | **CHƯA KIỂM LIVE** — chưa có key thật |
| Gói dữ liệu được duyệt | Lịch US importance ≥ 2 + actual/forecast/previous/revised; không cào nguồn khác (không Forex Factory) | **CHƯA XÁC NHẬN** phạm vi gói |
| Quyền lưu/hiển thị | Lưu trữ sự kiện đã chuẩn hóa và hiển thị số liệu kèm `source_url`/nguồn; tóm tắt chỉ suy từ số đã công bố | **CHƯA XÁC NHẬN** theo điều khoản gói |
| Hợp đồng snapshot | Trường `CalendarId, Date, Country, Event, Reference, Importance, Previous, Forecast, Actual, LastUpdate, SourceURL`; `actual=0` là hợp lệ | Đã khớp tài liệu/API công khai; **payload thật chưa đối chiếu** |
| Hợp đồng streaming | Đăng ký bằng `{"topic":"subscribe","to":"calendar"}`; danh sách trường công bố trong tài liệu streaming **không liệt kê** `LastUpdate` — payload thật có thể khác, thiết kế hiện tại xử lý cả hai: có mốc thì xét thứ tự theo mốc, thiếu mốc thì cách ly + đối soát snapshot | **Payload thật chưa đối chiếu** (thứ tự trường, `topic=keepalive`, frame rỗng, frame có/không có `LastUpdate`) |
| Mẫu payload cần thu thập | **Bắt buộc:** snapshot thật trước và sau một kỳ công bố US importance 3; frame WS mang `actual` của kỳ đó. **Tùy chọn, chỉ ghi nhận nếu xảy ra tự nhiên** trong phạm vi đã duyệt: frame `actual=0`, sửa số (`revised`), phản hồi lỗi/quota — không chủ động gây lỗi/quota | **Chưa có** — thu ở **Pha B** (mục 1.4) sau khi đạt cổng A; chưa thực hiện. Chưa gặp mẫu tùy chọn không chặn cổng C/D, chỉ ghi "chưa quan sát" (hành vi khi lỗi vẫn là giới hạn chưa có bằng chứng) |

### 1.3 Quyết định T0 dùng chung (đã có trong mã, không đổi ở lượt chuẩn bị này)

- Hai cờ live mặc định `false`; khi tắt, toàn bộ dữ liệu demo/simulated và hợp đồng cũ giữ nguyên.
- Khi bật, cấm trộn dữ liệu simulated vào chuỗi live (`write_quote` bảo vệ nguồn `oanda`).
- `price_alerts` chưa hỗ trợ nguồn `oanda` (hoãn theo T0) — không coi là lỗi của lượt staging FX.
- Token/key chỉ đọc phía server qua biến môi trường; tuyệt đối không ghi vào log/API/Git/fixture.

### Bảng bằng chứng T0 (đối chiếu lượt chuẩn bị này)

Căn cứ: biên bản T0 ngoài Git `C:\iprm-w\evidence-fx-usd\T0-QUYET-DINH-2026-12-21.md`
(Decision Owner đã duyệt phạm vi demo/nội bộ phi thương mại, gắn nhãn attribution,
hai cờ tắt mặc định, hoãn `price_alerts` cho `oanda`; cả hai nguồn ghi **BLOCKER chưa có key**),
tài liệu nhà cung cấp tra cứu tại thời điểm chuẩn bị, và mã/test trong repo. Ba mức dưới đây
phải đọc riêng — "đã đối chiếu tài liệu công khai" không đồng nghĩa "đã xác nhận cho tài khoản":

| Hạng mục | OANDA EUR_USD | Trading Economics USD |
|---|---|---|
| Hợp đồng công khai | **Đã đối chiếu**: giờ FX OANDA US (trang Hours of Operation chính thức): Chủ nhật 17:05 → Thứ sáu 16:59 giờ New York, nghỉ 6 phút 16:59–17:05 hằng ngày, thay đổi theo DST/ngày lễ — khớp `fx_session.py`. v20 pricing/candles theo tài liệu developer | **Đã đối chiếu**: docs streaming (đăng ký `{"topic":"subscribe","to":"calendar"}`; danh sách trường công bố không liệt kê `LastUpdate` — không khẳng định mọi payload thật đều thiếu trường này) và calendar snapshot |
| Mã + fixture | **Đã kiểm bằng mock**: parser PRICE/REST, nến tạm vs REST hoàn tất, stop/backoff/finalizer, preflight chỉ chấp nhận endpoint Practice | **Đã kiểm bằng mock**: snapshot/WS adapter, cách ly thiếu `LastUpdate`, snapshot rỗng/0/cũ, commit-before-clear-pending, ranh giới `release_at` |
| Quyền truy cập + gói | **BLOCKED**: cần chủ dự án cấp tài khoản Practice (đúng khu vực/division) + token; xác nhận giờ giao dịch và danh sách nghỉ lễ **của tài khoản đó** (trang public theo division có thể khác, ví dụ UK hiển thị theo GMT) | **BLOCKED**: cần chủ dự án mua/chọn gói có calendar snapshot + streaming; xác nhận quota và định dạng `client=key[:secret]` của gói |
| Quyền lưu/hiển thị | **BLOCKED chờ xác nhận điều khoản tài khoản đã chọn** trong phạm vi đã duyệt T0 (nội bộ phi thương mại + attribution) | **BLOCKED chờ xác nhận điều khoản gói đã chọn** trong phạm vi đã duyệt T0 |
| Payload thật | **BLOCKED**: chưa có mẫu PRICE/HEARTBEAT/REST/error thật | **BLOCKED**: chưa có snapshot/frame WS thật trước-sau công bố |
| Quyết định chủ dự án còn thiếu | Chọn tài khoản Practice + phê duyệt dùng token thật cho lượt staging; phê duyệt nếu lịch phiên tài khoản khác mặc định trong mã | Chọn gói TE (hoặc nguồn chính thức thay thế được duyệt riêng); phê duyệt chi phí/quota |

### 1.4 Thứ tự thu payload và các cổng dừng (riêng từng nguồn)

Áp dụng độc lập cho OANDA và Trading Economics: một nguồn có thể qua cổng thu mẫu khi nguồn
kia vẫn **BLOCKED**. Không bước nào dưới đây tự động cấp quyền cho bước sau.

| Cổng | Điều kiện / việc phải làm | OANDA EUR_USD | Trading Economics USD |
|---|---|---|---|
| **A. Trước thu mẫu** | Quyền truy cập, gói và quyền lưu/hiển thị đã xác nhận (bảng 1.1–1.2); chủ dự án cho phép phạm vi + môi trường Practice/gói + người thực hiện; secret chỉ trong env ngoài Git của lượt chạy, payload chỉ lưu sau khi đã che: xóa Authorization/token, `client=` key trong URL WS, và account id (che từng phần) | Tài khoản Practice đã chọn + token thuộc tài khoản đó; đối chiếu giờ giao dịch/nghỉ lễ của tài khoản ở mức cần cho việc thu mẫu | Gói có snapshot + streaming; xác nhận quota đủ cho lần thu (kể cả chờ một kỳ công bố) |
| **B. Thu mẫu có kiểm soát** | Đây là **bước chuẩn bị riêng** (hoặc pha 1 có kiểm soát của một lượt staging nếu chủ dự án phê duyệt rõ như vậy) — không phải nghiệm thu. Thu đúng danh sách mẫu ở 1.1/1.2, không mở rộng phạm vi. **Sau thu mẫu phải dừng** theo cổng E. Mẫu lỗi/quota của TE là tùy chọn: chỉ ghi nhận nếu xảy ra tự nhiên trong phạm vi đã duyệt, không chủ động gây lỗi/quota ngoài phạm vi được cho phép | 3×PRICE + HEARTBEAT, REST M1 complete/incomplete, 1 lỗi sai token | Snapshot trước/sau một kỳ importance 3 đã chọn + frame WS của kỳ đó (bắt buộc); lỗi/quota/`actual=0` chỉ nếu xảy ra tự nhiên (tùy chọn) |
| **C. Đối chiếu hợp đồng** | Người chuẩn bị cấu hình đối chiếu payload với adapter + tài liệu nhà cung cấp; QA/tester độc lập xem lại kết quả đối chiếu. Thiếu trường/khác định dạng/thiếu bằng chứng **bắt buộc**: ghi sai khác, giữ **BLOCKED**, không ép khớp. Mẫu tùy chọn chưa gặp: ghi "chưa quan sát", không chặn cổng C/D nhưng ghi nhận là giới hạn chưa có bằng chứng. Cần sửa mã/cấu hình: tạo SHA mới + chạy kiểm thử + chuyển QA độc lập **trước khi** đi tiếp | Đối chiếu PRICE/REST với `oanda.py` (gồm nano-giây, `complete`, `volume`); lịch phiên tài khoản với `fx_session.py` | Đối chiếu snapshot/WS với `economic_provider.py` (gồm frame có/không có `LastUpdate`, `actual=0`, đơn vị) |
| **D. Trước nghiệm thu thật** | CI xanh trên **đúng SHA** sẽ chạy; image theo digest; `compose config` + preflight đạt với env của lượt; chủ dự án cho phép riêng lượt staging nghiệm thu. Quyền thu mẫu (pha B) **không** thay thế cổng này | Áp dụng khi cổng A–C của OANDA đạt | Áp dụng khi cổng A–C của TE đạt |
| **E. Dừng / rollback** | Ba loại dừng phải phân biệt: **(i) dừng có kế hoạch một nguồn** (đạt mục tiêu pha, kết thúc bước thu mẫu/kịch bản của nguồn đó); **(ii) dừng toàn bộ** theo kế hoạch (cả hai nguồn về `false`); **(iii) dừng khẩn cấp** do nghi lộ secret, sự cố bảo mật hoặc yêu cầu chủ dự án. Loại (iii) **giữ nguyên trạng thái dừng**: không mặc nhiên `up`/`recreate` hay khởi động lại để "xác minh" — chỉ khởi động lại khi sự cố đã khắc phục (secret đã thu hồi/xoay, env mới), đủ điều kiện của lượt chạy tương ứng và có sự cho phép phù hợp. **Dừng một nguồn không đồng nghĩa dừng toàn bộ stack** — cấu hình hợp lệ cho từng trường hợp ở đoạn dưới bảng. Bằng chứng đã che được giữ nguyên; ghi trạng thái **BLOCKED** (thiếu quyền/dữ kiện) hoặc **FAIL** (đã chạy và sai yêu cầu) cho từng nguồn | EURUSD về simulated, dữ liệu OANDA đã thu giữ nguyên trong DB staging | Lịch về demo mặc định (`is_simulated`), sự kiện thật đã thu giữ nguyên trong DB staging |

**Dừng một nguồn, nguồn còn lại tiếp tục** (cả ba cấu hình đã kiểm bằng render + preflight với giá trị giả):

- **Chỉ dừng EURUSD, giữ lịch USD:** đặt `IPRM_STAGING_EURUSD_LIVE=false` (anchor chung nên backend và feed cùng đổi), giữ `IPRM_STAGING_USD_CALENDAR_LIVE=true` + khóa TE. `IPRM_FEED_MODE` có thể là `simulated` (worker lịch vẫn chạy) hoặc giữ `live` vì còn cờ lịch bật — preflight chấp nhận cả hai. Không cần gỡ token OANDA khỏi env của lượt chạy.
- **Chỉ dừng lịch USD, giữ EURUSD:** đặt `IPRM_STAGING_USD_CALENDAR_LIVE=false`, giữ `IPRM_STAGING_EURUSD_LIVE=true` + token/account + endpoint Practice. Bắt buộc `IPRM_FEED_MODE=live` (giữ overlay `staging-live`) vì OANDA chỉ chạy ở live.
- **Cả hai nguồn về `false`:** đặt cả hai cờ `IPRM_STAGING_*` là `false` **và bỏ overlay `staging-live`** để `IPRM_FEED_MODE=simulated` như base staging. Lưu ý: giữ overlay (mode `live`) khi cả hai cờ `false` sẽ bị preflight từ chối — không dùng tổ hợp đó làm cấu hình rollback.

**Các bước xác minh sau khi đổi cấu hình dừng có kế hoạch (áp dụng cho cả dừng một nguồn và dừng toàn bộ):**

1. Render `docker compose config` của lượt chạy và chỉ đọc các field cờ/`IPRM_FEED_MODE` của backend+feed (không in env đã nội suy/secret): backend và feed phải khớp từng cờ; mode đúng như trường hợp đã chọn ở trên.
2. Chạy `staging_preflight.py` với config đã render — phải đạt trước khi recreate.
3. Tạo lại backend+feed (`docker compose up -d backend feed` với đúng file/project của lượt) — biến môi trường chỉ có hiệu lực khi container được tạo lại, không dùng `restart`. *Bước này chỉ thực hiện trong dừng có kế hoạch đã được phê duyệt; dừng khẩn cấp (loại iii ở cổng E) giữ nguyên trạng thái dừng, không recreate.*
4. Kiểm trạng thái từng nguồn theo kênh quan sát thực tế của hệ thống hiện tại:
   - EURUSD/Binance: `feed_status.detail` (chỉ gồm spot/futures và `oanda` khi EURUSD live) và nguồn quote trên API/UI.
   - Lịch USD: **không có mục `calendar` trong `feed_status.detail`** (calendar worker không nằm trong bảng health của feed) — xác minh qua API/UI sự kiện (`status`, `released`, `actual`, `source_updated_at`), nhãn trạng thái trên UI, và log của `economic_sync` (thiếu khóa, lỗi snapshot/WS, ứng viên chờ chưa đối soát, commit lỗi). Đây là giới hạn quan sát còn lại: không có tín hiệu health riêng cho worker lịch ngoài các log này.
   - Nguồn đã dừng không còn ở trạng thái live; nguồn còn tiếp tục vẫn live.
5. Giữ nguyên bằng chứng đã che secret trong thư mục hồ sơ của lượt và DB staging; không `down -v` hay xóa volume khi chưa có phê duyệt riêng.

Chưa thực hiện ở lượt chuẩn bị này: cả hai nguồn đang dừng ở **trước cổng A** (chưa có
quyền truy cập/gói được xác nhận) nên trạng thái là **BLOCKED**, không phải FAIL.

## 2. Rà soát khả năng chạy staging riêng

| Khía cạnh | Hiện trạng sau rà soát |
|---|---|
| Truyền cờ | `compose.v3.yaml`: backend và feed cùng nhận `IPRM_EURUSD_LIVE`/`IPRM_USD_CALENDAR_LIVE` (mặc định `false`). `compose.v3.staging.yaml`: anchor `x-staging-fxusd` dùng chung cho backend+feed từ `IPRM_STAGING_*`; biến OS/env của bản demo không rò vào staging (đã kiểm bằng `docker compose config` giá trị giả) |
| Truyền secret | Chỉ feed nhận `IPRM_OANDA_API_TOKEN` / `IPRM_TRADING_ECONOMICS_API_KEY` (staging: qua `IPRM_STAGING_*`); backend không nhận secret provider. Không có secret literal trong tệp Compose |
| `IPRM_FEED_MODE` | Base staging: `simulated` (giữ nguyên). Lượt FX riêng: nạp thêm `compose.v3.staging-live.yaml` (chỉ đặt `IPRM_FEED_MODE=live` cho feed). Preflight chấp nhận `live` **chỉ khi** có ít nhất một cờ FX bật kèm đủ cấu hình provider và backend/feed khớp cờ; `live` không cờ hoặc cờ lệch vẫn bị từ chối |
| Đường chạy worker | `live`: spot/futures/watchdog/simulator/mailer + OANDA (khi đủ cờ+token+account) + calendar worker (khi đủ cờ+key). `simulated`: simulator/mailer + calendar worker khi bật cờ lịch (OANDA không chạy ở simulated — đúng thiết kế, preflight chặn tổ hợp lệch này) |
| Health | Feed: healthcheck tiến trình `python -m app.feed`; backend: kiểm PostgreSQL qua image; `feed_status.detail` công bố trạng thái spot/futures và `oanda` (khi EURUSD live) — **không có mục riêng cho calendar worker** (xác minh lịch qua API/UI sự kiện và log `economic_sync`, xem cổng E) |
| Dừng | Calendar worker thoát ngay khi `stop` đặt (kể cả lúc WS im lặng/backoff/polling). Vòng OANDA nay cũng đua từng lần chờ dòng với `stop` và hủy finalizer (kiểm thử mock stream im lặng). Luồng Binance còn dựa vào ping của websocket + backoff tối đa 30 giây + thời gian ân hạn của container khi dừng |
| Phục hồi | Binance/OANDA: backoff 1→30 giây, REST bù khoảng thiếu khi nối lại; OANDA có finalizer REST mỗi 60 giây đối soát nến đã qua phút; calendar: snapshot polling 300 giây + thử lại ứng viên chờ mỗi vòng |
| Giới hạn đã biết | `sync_once` chạy trong thread nên không hủy ngang được (kiểm tra `stop` ngay sau khi xong); ứng viên WS xung đột chỉ nằm trong bộ nhớ tiến trình (bản tạm của sự kiện mới được lưu bền trong DB) |

**Cấu hình mẫu an toàn:** `deploy/staging-live.env.example` (mọi giá trị trống/placeholder,
hai cờ `false`). Thứ tự nạp một lượt staging FX:

```bash
docker compose --env-file <env lượt chạy> -p <project-staging> \
  -f deploy/compose.yaml -f deploy/compose.v3.yaml \
  -f deploy/compose.v3.staging.yaml -f deploy/compose.v3.staging-live.yaml \
  config --format json | python3 deploy/staging_preflight.py --project <project-staging>
```

Mỗi lần `up` phải thuộc một pha đã qua cổng tương ứng ở mục 1.4 (pha B thu mẫu hoặc lượt
nghiệm thu sau cổng D) — preflight đạt là điều kiện cần, không thay thế các cổng đó.
Rollback/dừng theo cổng E và các trường hợp ở đoạn "Dừng một nguồn" trong mục 1.4: khi chỉ
dừng lịch USD mà EURUSD tiếp tục thì **giữ overlay `staging-live`** (feed ở `live`); chỉ khi
cả hai nguồn về `false` mới bỏ overlay để feed về `simulated` như base staging. Sau dừng
khẩn cấp (secret/sự cố/yêu cầu chủ dự án) không mặc nhiên `up`/recreate — xem cổng E loại (iii).

## 3. Kịch bản bằng chứng EURUSD (thực hiện ở lượt staging nghiệm thu, sau cổng D)

Tiền điều kiện: cổng A–C của OANDA (mục 1.4) đã đạt — gồm payload thu ở pha B đã đối chiếu
hợp đồng. Chuẩn bị: tài khoản Practice đã đối chiếu mục 1.1; đặt
`IPRM_STAGING_EURUSD_LIVE=true` + token/account thật trong env của lượt chạy; ghi hồ sơ
gồm thời điểm (UTC + Asia/Ho_Chi_Minh), image digest, project name. Không ghi token vào hồ sơ.

1. **Khởi động và nhận giá:** mở workspace EURUSD; ghi nhận quote live đầu tiên và thời gian
   của nó; xác nhận nguồn hiển thị là OANDA (không phải simulated).
2. **Qua ít nhất một ranh giới phút:** ghi lại các tick trước/sau mốc phút; kiểm tra nến
   phút đang mở là tạm (`is_final=false` qua API) và nến phút vừa qua vẫn tạm cho tới khi
   REST đối soát — không được hiển thị nến tạm như đã khớp REST.
3. **Đối chiếu OHLC với REST:** trong lúc vài phút, lấy cùng các phút qua REST M1 của
   OANDA (endpoint tester dùng độc lập) và đối chiếu open/high/low/close/volume với
   nến đã chốt trong hệ thống; chênh lệch của nến tạm được ghi nhận, nến REST là chuẩn.
4. **Mất feed:** dừng riêng tiến trình feed (`docker compose stop feed`) giữa một phút;
   quan sát trạng thái chuyển stale/down, quote không nhảy về giá cũ quá hạn một cách âm thầm;
   ghi thời điểm dừng.
5. **Kết nối lại và bù khoảng thiếu:** khởi động lại feed; kiểm tra REST bù các phút thiếu
   thành nến hoàn tất (`is_final=true`), không trùng lặp nến, EURUSD vẫn chỉ nguồn `oanda`
   (không xen nến simulated).
6. **Trở về mô phỏng (kết thúc lượt đã phê duyệt):** tắt `IPRM_STAGING_EURUSD_LIVE` qua biến
   staging chung (backend+feed cùng đổi); nếu lịch USD cũng đã tắt thì bỏ overlay live để
   feed về `simulated`, nếu lịch còn chạy thì giữ nguyên cấu hình hợp lệ của nó theo cổng E.
   Chỉ recreate để xác minh trong phạm vi lượt đã được phê duyệt; xác nhận EURUSD quay về
   quote/nến simulated và nhãn mô phỏng, dữ liệu OANDA cũ không bị ghi đè. Dừng khẩn cấp
   thì giữ nguyên trạng thái dừng, không tự khởi động lại (cổng E loại iii).

## 4. Kịch bản bằng chứng lịch USD (thực hiện ở lượt staging nghiệm thu, sau cổng D)

Tiền điều kiện: cổng A–C của Trading Economics (mục 1.4) đã đạt — gồm payload thu ở pha B
đã đối chiếu hợp đồng. Chuẩn bị: chọn trước một kỳ công bố US importance 3 sắp tới; đặt
`IPRM_STAGING_USD_CALENDAR_LIVE=true` + key thật trong env lượt chạy. Ghi hồ sơ gồm
`CalendarId`, kỳ dữ liệu (`Reference`), `release_at` (UTC và giờ VN), nguồn (`source_url`).

1. **Đếm ngược:** trước giờ công bố, sự kiện ở `scheduled` kèm đếm ngược; API ẩn `actual`,
   không có tóm tắt — kể cả khi frame WS thiếu `LastUpdate` đã mang actual tạm.
2. **Chờ số:** từ đúng `release_at`, trạng thái chuyển `awaiting_release` nếu snapshot chưa
   xác nhận; actual vẫn ẩn.
3. **Actual đã xác nhận:** ghi nhận khoảnh khắc chuyển `released`: actual hiển thị, surprise
   so forecast, tóm tắt tiếng Việt sinh từ số đã công bố; đối chiếu với snapshot REST
   (cùng `CalendarId`, `LastUpdate` mới hơn) và giá trị tại nguồn.
4. **Đối soát snapshot/WebSocket:** ghi log nghiệp vụ (không chứa key) cho các trường hợp
   thực tế xảy ra trong lúc chạy: frame WS khớp snapshot; nếu frame thiếu `LastUpdate` thì
   ghi nhận việc vào diện chờ rồi được snapshot xác nhận/thay thế; snapshot rỗng (sự kiện
   chưa có actual) không làm mất số đã công bố.
5. **Ca biên tùy chọn — chỉ ghi nhận khi xảy ra tự nhiên** trong phạm vi đã duyệt: actual
   bằng 0 (nếu kỳ được chọn có, không bịa số), sửa số/sửa kỳ trước (`revised`) nếu nguồn
   phát hành, thông điệp trùng/đến muộn, phản hồi lỗi/quota. Nếu không gặp trong lúc chạy:
   ghi **"chưa quan sát"** kèm giới hạn bằng chứng tương ứng (ví dụ hành vi khi lỗi chưa
   được xác nhận) — các ca này không phải điều kiện ngầm để đạt kịch bản, thống nhất với
   cổng B/C và mục 5C.
6. **Sau công bố:** snapshot polling vẫn giữ nguyên actual đã xác nhận; kết thúc lượt bằng
   dừng có kế hoạch theo cổng E (tắt cờ lịch qua biến staging chung; nếu EURUSD còn chạy
   thì giữ overlay `staging-live`/mode `live`, nếu cả hai cùng về `false` thì bỏ overlay về
   `simulated`) và chỉ recreate để xác minh trong phạm vi đã phê duyệt. Dừng khẩn cấp giữ
   nguyên trạng thái dừng, không tự khởi động lại.

## 5. Điều kiện phải hoàn tất trước lượt staging nghiệm thu (sau các cổng A–C)

Mục này áp dụng **sau** khi pha thu mẫu (B) và đối chiếu hợp đồng (C) của nguồn tương ứng
đã đạt; payload thật do đó không còn là điều kiện để *bắt đầu* lượt chạy (xem mục 1.4).
Checklist tách ba phần: điều kiện chung áp dụng cho mọi lượt, điều kiện riêng EURUSD và
điều kiện riêng lịch USD. Hai luồng được xét và tiến hành độc lập: một luồng đủ điều kiện
riêng của nó có thể nghiệm thu khi luồng kia vẫn BLOCKED.

### 5A. Điều kiện chung (mọi lượt nghiệm thu)

- [ ] Cổng A–C của nguồn tương ứng đạt và được ghi hồ sơ (quyền/gói/quyền dữ liệu đã xác nhận; payload bắt buộc đã đối chiếu; mẫu tùy chọn chưa gặp được ghi "chưa quan sát"; sai khác — nếu có — đã xử lý bằng SHA mới + kiểm thử + QA độc lập).
- [ ] CI xanh trên **đúng SHA** ứng viên của lượt chạy và image backend/frontend/edge/PostgreSQL được build theo digest cho project staging riêng (không dùng image `local` của bản demo).
- [ ] `docker compose config` + `staging_preflight.py` đạt với env của lượt chạy (không in env đã nội suy vào hồ sơ).
- [ ] Chủ dự án cho phép riêng lượt staging nghiệm thu này (quyền thu mẫu ở pha B không thay thế).
- [ ] Kế hoạch dừng/rollback sẵn sàng theo cổng E, kể cả trường hợp dừng một nguồn khi nguồn còn lại tiếp tục; bằng chứng đã che được giữ.
- [ ] Người thực hiện kịch bản là tester độc lập với người chuẩn bị cấu hình; hồ sơ bằng chứng không chứa secret.

### 5B. Điều kiện riêng EURUSD (chỉ chặn luồng EURUSD)

- [ ] Tài khoản Practice OANDA đã chọn + token thuộc tài khoản đó; endpoint REST/stream là Practice (preflight kiểm).
- [ ] Lịch phiên/DST/ngày nghỉ của tài khoản Practice được chọn đã đối chiếu và ghi nguồn (mục 1.1); nếu lệch mặc định trong mã thì sửa `fx_session.py` + test trước. Mục này **không** chặn luồng lịch USD.
- [ ] Payload mẫu bắt buộc của OANDA (mục 1.1) đã thu ở pha B và đối chiếu ở cổng C.

### 5C. Điều kiện riêng lịch USD (chỉ chặn luồng lịch)

- [ ] Khóa Trading Economics thuộc gói có snapshot + streaming đã xác nhận quota trong phạm vi lượt chạy.
- [ ] Đã chọn trước một kỳ công bố US importance 3 cho kịch bản mục 4; payload bắt buộc (snapshot trước/sau kỳ + frame WS của kỳ) đã thu ở pha B và đối chiếu ở cổng C. Mẫu lỗi/quota/`actual=0` chỉ ghi nhận nếu xảy ra tự nhiên — chưa gặp không chặn lượt này, chỉ ghi "chưa quan sát".

## 6. Kiểm chứng trong lượt chuẩn bị này (mock/config, không gọi API thật)

- `pytest tests/test_v3_fx_usd_regressions_pg.py` — gồm ca dừng OANDA khi stream im lặng.
- `pytest tests/test_deploy_config.py` — gồm preflight chấp nhận cấu hình live đầy đủ,
  từ chối `live` không cờ FX, và hợp đồng của `compose.v3.staging-live.yaml`.
- `docker compose config` với giá trị giả cho bản base và staging-live (chỉ kiểm tra trường
  đã nội suy, không khởi động stack).
