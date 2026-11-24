# T22 · Danh sách dòng trường còn chờ (IMP-16)

**Nguồn:** T23 c0cb28b, T24 86d91de.

**Số dòng chờ: 16** — khớp ma trận mục 9.

| ID | Màn hình | Endpoint / operation | JSON path | Kiểu · đơn vị · nullable | Nguồn cần | Ảnh hưởng UI | DO | Điều kiện chặn |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-01-04 | SCR-V2-01 | E1 · `GET /portfolios` | `items[].kind` | enum · — · N | chờ T23 5b8a9ec · listPortfolios.kind (bản vá IMP-7; mặc định real cho dữ liệu v1 thiếu trường) | `real` = “Thật”, `paper` = “Mô phỏng” tách nhóm | TV2 | Thiếu schema/ví dụ T23 cho operation này |
| MT-04-13 | SCR-V2-04 | E7 · `GET /portfolios/{id}/allocation` | `items[]` theo `exchange` | array · % · N | chờ T23 5b8a9ec · getAllocation query dimension planned v2 (F7-03); ẩn tab ở runtime v1 | Tab **Sàn** — planned v2, ẩn ở runtime v1 | TV2 | Thiếu schema/ví dụ T23 cho operation này |
| MT-04-14 | SCR-V2-04 | E7 · `GET /portfolios/{id}/allocation` | `items[]` theo `currency` | array · % · N | chờ T23 5b8a9ec · getAllocation query dimension planned v2 (F7-03); ẩn tab ở runtime v1 | Tab **Tiền** — planned v2, ẩn ở runtime v1 | TV2 | Thiếu schema/ví dụ T23 cho operation này |
| MT-06-04 | SCR-V2-06 | E4 · `POST /portfolios/{id}/transactions` | `exchange` (qua `asset_id`) | enum · — · N | chờ T23 · postTransaction + mau/giao-dich.json | Ô **Sàn** trước mã | TV2 | Thiếu schema/ví dụ T23 cho operation này |
| MT-06-09 | SCR-V2-06 | E4 · `POST /portfolios/{id}/transactions` | `fx_from` · `fx_to` · `fx_rate` | enum/decimal · — · Y | chờ T23 · postTransaction + mau/giao-dich.json | Khối **Đổi tiền** | TV2 | Thiếu schema/ví dụ T23 cho operation này |
| MT-06-10 | SCR-V2-06 | E4 · `POST /portfolios/{id}/transactions` | `insufficient_cash.shortfall` | decimal · tiền · Y | chờ T23 · postTransaction + mau/giao-dich.json | “Thiếu {shortfall} {currency}” | TV2 | Thiếu schema/ví dụ T23 cho operation này |
| MT-09-01 | SCR-V2-09 | E15 · `GET /portfolios/{id}/imports` | `items[].created_at` · `.file_name` | datetime/string · — · N | chờ T23 · listImports metadata (cần Leader chốt file_name/created_at — mục 10) | Cột thời điểm, tệp | TV2 | Thiếu schema/ví dụ T23 cho operation này |
| MT-11-01 | SCR-V2-11 | E21 · `GET /screener` | `items[].symbol` · `.name` | string · — · N | chờ T23 5b8a9ec · screenAssets.ScreenerItem.symbol/name (bản vá IMP-7) | Bảng kết quả | TV2 | Thiếu schema/ví dụ T23 cho operation này |
| MT-11-02 | SCR-V2-11 | E21 · `GET /screener` | `items[].exchange` · `.asset_type` · `.sector` | enum · — · Y | chờ T23 5b8a9ec · screenAssets.ScreenerItem.exchange/asset_type/sector (bản vá IMP-7) | Cột lọc; `—` cho “Chưa phân loại” | TV2 | Thiếu schema/ví dụ T23 cho operation này |
| MT-11-03 | SCR-V2-11 | E21 · `GET /screener` | `items[].close` · `.change_pct` | decimal · tiền/% · Y | chờ T23 5b8a9ec · screenAssets.ScreenerItem.close/change_pct (bản vá IMP-7; map price→close, change_percent→change_pct) | Giá đóng cửa và thay đổi %, `—` nếu thiếu | TV2 | Thiếu schema/ví dụ T23 cho operation này |
| MT-17-06 | SCR-V2-17 | E26 · `POST /portfolios/{id}/paper-orders` · `GET` | `order_time` | datetime · — · N | chờ T23 5b8a9ec · createPaperOrder.order_time (bản vá IMP-7) | Thời điểm máy chủ chấp nhận lệnh, ISO 8601 có offset (`2026-11-03T14:4 | TV2 · TV3 | Thiếu schema/ví dụ T23 cho operation này |
| MT-17-07 | SCR-V2-17 | E26 · `POST /portfolios/{id}/paper-orders` · `GET` | `timezone` · `close_time` | string · — · N | chờ T23 5b8a9ec · createPaperOrder.timezone/close_time (bản vá IMP-7) + T24 86d91de | Múi giờ IANA và cutoff HH:MM theo lịch sàn (XSTC mô phỏng: `Asia/Ho_Ch | TV2 · TV3 | Thiếu fixture T24 tương ứng |
| MT-17-08 | SCR-V2-17 | E26 · `POST /portfolios/{id}/paper-orders` · `GET` | `cutoff_rule` | enum · — · N | chờ T23 5b8a9ec · createPaperOrder.cutoff_rule (bản vá IMP-7) + T24 86d91de | `current_session` trước cutoff; `next_session` bằng/sau cutoff. Ba ca  | TV2 · TV3 | Thiếu fixture T24 tương ứng |
| MT-21-02 | SCR-V2-21 | E31 · `GET /portfolios/{id}/assistant/news` | `items[].symbols[]` | array · — · N | chờ T23 · getAssistantNews + mau/ai-news.json + T34/V5 FX-8 | Chip mã | TV2 · TV3 | Thiếu facts pack/đánh giá FX-8 thuộc T34/V5 |
| MT-21-03 | SCR-V2-21 | E31 · `GET /portfolios/{id}/assistant/news` | `items[].source` · `.source_url` · `.published_at` | string/date · — · Y | chờ T23 · getAssistantNews + mau/ai-news.json + T34/V5 FX-8 | Nguồn, link `rel="noopener noreferrer"`, ngày | TV2 · TV3 | Thiếu facts pack/đánh giá FX-8 thuộc T34/V5 |
| MT-21-04 | SCR-V2-21 | E31 · `GET /portfolios/{id}/assistant/news` | `items[].is_simulated` | bool · — · N | chờ T23 · getAssistantNews + mau/ai-news.json + T34/V5 FX-8 | Chip `[DM]` | TV2 · TV3 | Thiếu facts pack/đánh giá FX-8 thuộc T34/V5 |
