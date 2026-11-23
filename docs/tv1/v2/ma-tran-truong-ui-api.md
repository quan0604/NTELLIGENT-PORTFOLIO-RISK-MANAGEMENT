# T22 · Ma trận trường UI ↔ API v2

**Task:** T22-IMP-1 · **Nền:** `main` @ `f72e384741c9ee42bb153a47376990457fc70141`
**Nguồn:** khung hợp đồng `Ke_hoach_v2/03`, đặc tả `Ke_hoach_v2/02`; ví dụ v1 trong `docs/hop-dong/mau/*.json`;
fixture T03/T18 trong `repo` (FX-0). OpenAPI 2.0.0 và JSON examples T23, fixture FX-1…FX-8 của T24 **chưa có**
→ mọi dòng phụ thuộc được gắn nhãn **chờ T23/T24** và sẽ chốt lại trước cổng V1 (`08` mục 3).

## 0. Quy ước

| Cột | Ý nghĩa |
| --- | --- |
| ID | `MT-<màn hình>-<số>`; dùng làm tham chiếu từ SRS, wireframe, Playwright |
| Endpoint | `METHOD /path` đúng như khung `03` (tiền tố `/api/v1` bỏ qua cho gọn) |
| JSON path | Đường dẫn trong phản hồi; `[]` là mảng, `{}` là đối tượng |
| Kiểu | `string`, `decimal`, `int`, `bool`, `enum`, `array`, `object`, `date`, `datetime` |
| Đơn vị | `VND`, `USD`, `%`, `ratio`, `session`, `lần`, `bytes`, `—` |
| Nullable | `Y` = API có thể trả `null` → UI hiện “—” + lý do; `N` = không |
| Hiển thị | Quy tắc format/label; `[DM]` = chip “Dữ liệu mô phỏng”; `[as_of]` = ngày chốt; `[nguồn]` = nguồn giá |
| Nguồn | Ví dụ/fixture đang dùng; nếu chưa có → **chờ T23/T24** |
| TT | `v1` = đã có trong v1.0; `mới` = v2; `chờ` = phụ thuộc T23/T24; `khớp sơ bộ` = truy được nguồn trên ứng viên, chưa chốt SHA; `đã khớp` = nguồn đã chốt (kèm SHA) |

**Quy ước hiển thị số:** VND 0 lẻ, chấm nghìn; USD 2 lẻ; % 2 lẻ; ratio 2 lẻ; `null` → `—`.

## 1. Danh mục endpoint dùng trong ma trận

| # | Endpoint | Nguồn khung | TT |
| --- | --- | --- | --- |
| E1 | `GET /portfolios` | v1 | v1 |
| E2 | `POST /portfolios` | `03` mục 1 | mới |
| E3 | `GET /portfolios/{id}/holdings` | `03` mục 1 | sửa |
| E4 | `POST /portfolios/{id}/transactions` | `03` mục 1 | sửa |
| E5 | `GET /portfolios/{id}/valuation` | `03` mục 1 | sửa |
| E6 | `GET /portfolios/{id}/performance` | `03` mục 1 | sửa |
| E7 | `GET /portfolios/{id}/allocation` | `03` mục 1 | sửa |
| E8 | `GET /portfolios/{id}/risk` | v1 | sửa |
| E9 | `GET /exchanges` | `03` 2.1 | mới |
| E10 | `GET /fee-schedules` | `03` 2.1 | mới |
| E11 | `GET /fx-rates` | `03` 2.1 | mới |
| E12 | `GET /import-templates` | `03` 2.2 | mới |
| E13 | `POST /portfolios/{id}/imports` | `03` 2.2 | mới |
| E14 | `POST /portfolios/{id}/imports/{batch_id}/commit` | `03` 2.2 | mới |
| E15 | `GET /portfolios/{id}/imports` | `03` 2.2 | mới |
| E16 | `GET /benchmarks` | `03` 2.3 | mới |
| E17 | `GET /portfolios/{id}/benchmark` | `03` 2.3 | mới |
| E18 | `GET /watchlists` · `POST /watchlists` | `03` 2.4 | mới |
| E19 | `POST /watchlists/{id}/items` · `DELETE` | `03` 2.4 | mới |
| E20 | `GET /watchlists/{id}/quotes` | `03` 2.4 | mới |
| E21 | `GET /screener` | `03` 2.4 | mới |
| E22 | `GET /alert-rules` · `POST /alert-rules` | `03` 2.5 | mới |
| E23 | `GET /alert-rules/{id}/events` | `03` 2.5 | mới |
| E24 | `GET /notifications` · `POST /notifications/{id}/read` | `03` 2.5 | mới |
| E25 | `POST /paper-groups` · `POST /paper-groups/join` | `03` 2.6 | mới |
| E26 | `POST /portfolios/{id}/paper-orders` · `GET` | `03` 2.6 | mới |
| E27 | `GET /paper-groups/{id}/leaderboard` | `03` 2.6 | mới |
| E28 | `POST /portfolios/{id}/reports` · `GET /portfolios/{id}/reports` | `03` 2.7 | mới |
| E29 | `GET /portfolios/{id}/reports/{job_id}` (+`/file`) | `03` 2.7 | mới |
| E30 | `POST /portfolios/{id}/assistant/summary` | `03` 2.8 | mới |
| E31 | `GET /portfolios/{id}/assistant/news` | `03` 2.8 | mới |
| E32 | `GET /assistant/usage` · `POST /assistant/feedback` | `03` 2.8 | mới |
| E33 | `PATCH /profile` (bật/tắt trợ lý) — **không có trong khung `03`**, đề nghị TV2 bổ sung ở T23 | `04` 3.5, 5 | chờ |

## 2. Ma trận theo màn hình

### 2.1 SCR-V2-01 · Danh sách danh mục

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-01-01 | E1 | `items[].id` | string | — | N | Ẩn (dùng cho điều hướng) | ví dụ v1 `mau/danh-muc.json` | v1 |
| MT-01-02 | E1 | `items[].name` | string | — | N | Tiêu đề thẻ | v1 | v1 |
| MT-01-03 | E1 | `items[].base_currency` | enum | — | N | Nhãn `VND`/`USD` | chờ T23 · getPortfolios + mau/danh-muc.json | chờ |
| MT-01-04 | E1 | `items[].kind` | enum | — | N | `real` = “Thật”, `paper` = “Mô phỏng” tách nhóm | chờ T23 · getPortfolios + mau/danh-muc.json | chờ |
| MT-01-05 | E5 | `nav` (mới nhất) | decimal | `base_currency` | Y | `271.950.000 ₫` / `—` + lý do, kèm `[as_of]` | v1 `mau/dinh-gia.json` (sửa path) | sửa |
| MT-01-06 | E5 | `as_of` | date | — | N | `[as_of]` cạnh NAV | v1 | v1 |
| MT-01-07 | E5 | `price_source` + `is_simulated` | string+bool | — | N | `[nguồn]` + `[DM]` | v1 | v1 |

### 2.2 SCR-V2-02 · Tạo danh mục

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-02-01 | E2 | `name` | string | — | N | Ô nhập, lỗi tại trường | v1 | v1 |
| MT-02-02 | E2 | `base_currency` | enum | — | N | Chọn VND/USD, mặc định VND cho tài khoản mới | chờ T23 · createPortfolio + mau/danh-muc.json | chờ |
| MT-02-03 | E2 | `kind` | enum | — | N | `real`/`paper`; paper chỉ từ luồng lớp | chờ T23 · createPortfolio + mau/danh-muc.json | chờ |
| MT-02-04 | E2 (lỗi) | `error.code = base_currency_locked` | enum | — | N | “Không đổi được tiền cơ sở sau giao dịch đầu tiên” | chờ T23 · createPortfolio + mau/danh-muc.json | chờ |

### 2.3 SCR-V2-03 · Chi tiết danh mục / nắm giữ

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-03-01 | E3 | `base_currency` | enum | — | N | Nhãn tiền cơ sở | T23 485c160 · Holdings.base_currency — sơ bộ | khớp sơ bộ |
| MT-03-02 | E3 | `cash` | decimal | `base_currency` | N | **Hợp đồng client v1**: chuỗi Decimal, giữ nguyên cho client v1; **không** dùng làm tổng quy đổi (tổng là `cash_total_base`). Ngữ nghĩa với danh mục đa tiền tệ chưa rõ — xem F4-02 | T23 485c160 · Holdings.cash (Decimal, kế thừa) — sơ bộ | khớp sơ bộ |
| MT-03-03 | E3 | `cash_by_currency[].currency` | enum | — | N | Nhóm dòng tiền mặt theo loại | T23 485c160 · CashByCurrency.currency — sơ bộ | khớp sơ bộ |
| MT-03-04 | E3 | `cash_by_currency[].amount` | decimal | theo `currency` | N | Số dư từng loại tiền; **vẫn hiện khi thiếu FX** | T23 485c160 · CashByCurrency.amount — sơ bộ | khớp sơ bộ |
| MT-03-05 | E3 | `cash_amount` | decimal | USD | Y | **KHÔNG dùng để giữ tương thích**: client v1 đọc `cash`, không đọc trường này. Nếu TV2 chọn B/C (mảng/object) phải bump hợp đồng 2.0 | T23 485c160 · không có cash_amount — sơ bộ | khớp sơ bộ |
| MT-03-06 | E3 | `positions[].symbol` | string | — | N | Cột Mã | v1 | v1 |
| MT-03-07 | E3 | `positions[].exchange` | enum | — | N | Cột **Sàn** | chờ T23 · getHoldings + mau/holdings.json | chờ |
| MT-03-08 | E3 | `positions[].currency` | enum | — | N | Cột **Tiền** | chờ T23 · getHoldings + mau/holdings.json | chờ |
| MT-03-09 | E3 | `positions[].quantity` | decimal | cổ phần | N | 6 lẻ tối đa, bỏ 0 vô nghĩa | v1 | v1 |
| MT-03-10 | E3 | `positions[].average_cost` | decimal | tiền niêm yết | N | `100,40 USD` / `25.012,50 ₫` | v1 | v1 |
| MT-03-11 | E3 | `positions[].price` | decimal | tiền niêm yết | Y | `104,00` hoặc `—` + `price_date` | v1 | v1 |
| MT-03-12 | E3 | `positions[].price_date` | date | — | Y | `[as_of]` của giá | v1 | v1 |
| MT-03-13 | E3 | `positions[].fx_rate` | decimal | `base/mã` | Y | Cột **Tỷ giá** (12 lẻ khi tính, 2–4 lẻ khi hiện) | chờ T23 · getHoldings + mau/holdings.json | chờ |
| MT-03-14 | E3 | `positions[].market_value_base` | decimal | `base_currency` | Y | Cột **GT quy đổi**; `—` khi thiếu giá/FX | chờ T23 · getHoldings + mau/holdings.json | chờ |
| MT-03-15 | E3 | `positions[].unrealized_price_gain_base` | decimal | `base_currency` | Y | Cột **Lãi do giá** | chờ T23 · getHoldings + mau/holdings.json | chờ |
| MT-03-16 | E3 | `positions[].unrealized_fx_gain_base` | decimal | `base_currency` | Y | Cột **Lãi do tỷ giá** | chờ T23 · getHoldings + mau/holdings.json | chờ |
| MT-03-17 | E3 | `positions[].cost_basis` | decimal | tiền niêm yết | N | Tổng giá vốn (tooltip) | v1 | v1 |
| MT-03-18 | E3 | `settlement_date` (T+2) | date | — | Y | Chỉ hiển thị, nhãn “T+2 (dự kiến)” | chờ T23 · getHoldings + mau/holdings.json | chờ |
| MT-03-19 | E3 | `data_status` · `missing_prices[]` | enum/array | — | N | Banner thiếu giá; “—” ở ô liên quan | v1 | v1 |
| MT-03-20 | E3 | `missing_fx[] {base,quote,date}` | array | — | Y | Banner thiếu tỷ giá + danh sách cặp/ngày | T23 485c160 · Holdings.missing_fx — sơ bộ | khớp sơ bộ |
| MT-03-21 | E3 | `cash_total_base` | decimal | `base_currency` | Y | Dòng “Tổng quy đổi”; **null khi `missing_fx` → hiện “—”** kèm cảnh báo (quyết định DO TV2) | T23 485c160 · Holdings.cash_total_base — sơ bộ | khớp sơ bộ |
| MT-03-22 | E3 | `cash_by_currency[].amount_base` | decimal | `base_currency` | Y | Giá trị quy đổi; **null khi thiếu FX → “—”** | T23 485c160 · CashByCurrency.amount_base — sơ bộ | khớp sơ bộ |

### 2.4 SCR-V2-04 · Dashboard

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-04-01 | E5 | `as_of` | date | — | N | Dòng ngày chốt | v1 | v1 |
| MT-04-02 | E5 | `base_currency` | enum | — | N | Nhãn NAV | chờ T23 · getValuation + mau/dinh-gia.json | chờ |
| MT-04-03 | E5 | `nav` | decimal | `base_currency` | N | Thẻ NAV chính + giá trị quy đổi thứ hai nếu khác tiền | v1 `mau/dinh-gia.json` | sửa |
| MT-04-04 | E5 | `cash_by_currency[].amount` | decimal | theo `currency` | N | “Tiền mặt theo loại tiền”; tổng quy đổi lấy từ `cash` | T23 485c160 · Valuation.cash_by_currency (schema + ví dụ) — sơ bộ | khớp sơ bộ |
| MT-04-05 | E5 | `cash_total_base` | decimal | `base_currency` | Y | Dòng tổng quy đổi; **null khi `missing_fx` → “—”** kèm cảnh báo | T23 485c160 · Valuation.cash_total_base — sơ bộ | khớp sơ bộ |
| MT-04-06 | E5 | `unrealized_price_gain_base` | decimal | `base_currency` | Y | Thẻ **Lãi do giá** | chờ T23 · getValuation + mau/dinh-gia.json | chờ |
| MT-04-07 | E5 | `unrealized_fx_gain_base` | decimal | `base_currency` | Y | Thẻ **Lãi do tỷ giá** | chờ T23 · getValuation + mau/dinh-gia.json | chờ |
| MT-04-08 | E5 | `realized_pnl` | decimal | `base_currency` | N | “Lãi/lỗ đã thực hiện” | v1 | v1 |
| MT-04-09 | E6 | `twr.value` · `unit` · `status` · `reason` | decimal/enum | % | Y | `+1,80%` hoặc `—` + lý do | v1 `mau/hieu-suat` (T03) | v1 |
| MT-04-10 | E6 | `observations` | int | phiên | N | Tooltip “số quan sát” | v1 | v1 |
| MT-04-11 | E6 | `net_cash_flow_total` | decimal | `base_currency` | N | Thẻ nạp/rút ròng | v1 | v1 |
| MT-04-12 | E7 | `items[].key` · `weight.value` | string/decimal | % | N | Phân bổ theo mã | v1 | v1 |
| MT-04-13 | E7 | `items[]` theo `exchange` | array | % | N | Tab **Sàn** | chờ T23 · getAllocation + mau/phan-bo.json | chờ |
| MT-04-14 | E7 | `items[]` theo `currency` | array | % | N | Tab **Tiền** | chờ T23 · getAllocation + mau/phan-bo.json | chờ |
| MT-04-15 | E7 | `is_simulated` | bool | — | N | Chip `[DM]` cạnh nguồn giá | v1 | v1 |
| MT-04-16 | E8 | `metrics.max_drawdown.value` | decimal | % | Y | Thẻ MDD nhỏ trên Dashboard | v1 | v1 |

### 2.5 SCR-V2-05 · Rủi ro

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-05-01 | E8 | `metrics.volatility.*` | object | % | Y | “—” + `reason` + `observations` | v1 `mau/rui-ro.json` | v1 |
| MT-05-02 | E8 | `metrics.sharpe.*` | object | ratio | Y | “—” + lý do | v1 | v1 |
| MT-05-03 | E8 | `metrics.max_drawdown.*` | object | % | Y | `0,50%` hoặc “—” | v1 | v1 |
| MT-05-04 | E8 | `concentration.largest_position_symbol` · `value` | string/decimal | % | Y | “Vị thế lớn nhất” | v1 | v1 |
| MT-05-05 | E8 | `correlation.symbols_total` | int | mã | N | “Hiển thị 20 / N mã” | v1 | v1 |
| MT-05-06 | E17 | `beta` | decimal | ratio | Y | Dòng “Beta so chỉ số” | chờ T23 · getBenchmark + T24 FX-5 | chờ |
| MT-05-07 | E17 | `alpha` | decimal | % | Y | Dòng alpha | chờ T23 · getBenchmark + T24 FX-5 | chờ |
| MT-05-08 | E8 | `missing_fx[]` | array | — | Y | Banner thiếu tỷ giá | T23 485c160 · Risk.missing_fx — sơ bộ | khớp sơ bộ |

### 2.6 SCR-V2-06 · Form giao dịch

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-06-01 | E4 | `type` | enum | — | N | `deposit/withdrawal/buy/sell/dividend/stock_dividend/fx_exchange` | v1 + **chờ T23** | sửa |
| MT-06-02 | E4 | `trade_date` | date | — | N | Ngày giao dịch; lỗi `non_trading_session` | v1 | v1 |
| MT-06-03 | E4 | `currency` | enum | — | N | Ô **Tiền** (nạp/rút, mua/bán) | chờ T23 · postTransaction + mau/giao-dich.json | chờ |
| MT-06-04 | E4 | `exchange` (qua `asset_id`) | enum | — | N | Ô **Sàn** trước mã | chờ T23 · postTransaction + mau/giao-dich.json | chờ |
| MT-06-05 | E4 | `quantity` | decimal | cổ phần | N | Cảnh báo lô (chỉ cảnh báo với sổ thật) | v1 | v1 |
| MT-06-06 | E4 | `price` | decimal | tiền niêm yết | Y | Giá khớp; bắt buộc với buy/sell | v1 | v1 |
| MT-06-07 | E4 | `fee` · `tax` | decimal | tiền niêm yết | Y | “Phí dự kiến”, “Thuế dự kiến” | chờ T23 · postTransaction + mau/giao-dich.json | chờ |
| MT-06-08 | E10 | `fee_schedules[].rate` · `min_fee` | decimal/array | %/tiền | Y | Gợi ý phí khi chọn sàn | chờ T23 · getFeeSchedules + T24 FX-1 | chờ |
| MT-06-09 | E4 | `fx_from` · `fx_to` · `fx_rate` | enum/decimal | — | Y | Khối **Đổi tiền** | chờ T23 · postTransaction + mau/giao-dich.json | chờ |
| MT-06-10 | E4 (lỗi) | `insufficient_cash.shortfall` | decimal | tiền | Y | “Thiếu {shortfall} {currency}” | chờ T23 · postTransaction + mau/giao-dich.json | chờ |

### 2.7 SCR-V2-07 · Hồ sơ và trợ lý AI

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-07-01 | E33 (**chờ T23**) | `assistant_enabled` | bool | — | N | Công tắc, mặc định `false` | T23 485c160 · PATCH /profile assistant_enabled — sơ bộ | khớp sơ bộ |
| MT-07-02 | E33 (**chờ T23**) | `assistant_enabled_at` | datetime | — | Y | Tooltip “đã bật lúc …” | T23 485c160 · Profile.assistant_enabled_at — sơ bộ | khớp sơ bộ |
| MT-07-03 | E32 | `usage.used` · `usage.limit` | int | lượt | N | “Lượt dùng hôm nay: used/limit” | chờ T23 · getAssistantUsage + mau/ai-usage.json | chờ |

### 2.8 SCR-V2-08 · Nhập sao kê (4 bước)

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-08-01 | E12 | `templates[].id` · `.name` | string | — | N | Ô chọn mẫu | chờ T23 · getImportTemplates | chờ |
| MT-08-02 | E13 | `batch_id` | string | — | N | Ẩn, dùng cho commit | chờ T23 · createImport + mau/import-preview.json + T24 FX-4 | chờ |
| MT-08-03 | E13 | `status` | enum | — | N | `preview` → nút xác nhận | chờ T23 · createImport + mau/import-preview.json + T24 FX-4 | chờ |
| MT-08-04 | E13 | `rows_total` · `rows_ok` · `rows_error` | int | dòng | N | Dòng tổng kết | T23 485c160 · ImportBatch.rows_* — sơ bộ | khớp sơ bộ |
| MT-08-05 | E13 | `errors[].row` · `field` · `code` · `message` | int/string/enum | — | N | Bảng lỗi từng dòng | chờ T23 · createImport + mau/import-preview.json + T24 FX-4 | chờ |
| MT-08-06 | E13 | `sample[]` | array | — | Y | Bảng 20 dòng chuẩn hoá | chờ T23 · createImport + mau/import-preview.json + T24 FX-4 | chờ |
| MT-08-07 | E14 | `mode` | enum | — | N | `all_or_nothing`/`valid_only` | chờ T23 · commitImport + mau/import-commit.json + T24 FX-4 | chờ |
| MT-08-08 | E14 | `created` · `already_exists` | int | dòng | N | Kết quả bước 4 | chờ T23 · commitImport + mau/import-commit.json + T24 FX-4 | chờ |

### 2.9 SCR-V2-09 · Lịch sử nhập

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-09-01 | E15 | `items[].created_at` · `.file_name` | datetime/string | — | N | Cột thời điểm, tệp | chờ T23 · listImports | chờ |
| MT-09-02 | E15 | `items[].status` | enum | — | N | `preview/committed/failed` | chờ T23 · listImports | chờ |
| MT-09-03 | E15 | `items[].rows_ok` · `.rows_error` | int | dòng | N | Cột kết quả | chờ T23 · listImports | chờ |

### 2.10 SCR-V2-10 · Danh sách theo dõi

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-10-01 | E18 | `items[].id` · `.name` | string | — | N | Danh sách trái | chờ T23 · createWatchlist | chờ |
| MT-10-02 | E18 | `items[].symbols_count` | int | mã | N | `n/100` | chờ T23 · createWatchlist | chờ |
| MT-10-03 | E20 | `quotes[].symbol` · `.exchange` | string/enum | — | N | Bảng giá | T23 485c160 · QuoteList.symbol/exchange — sơ bộ | khớp sơ bộ |
| MT-10-04 | E20 | `quotes[].close` | decimal | tiền niêm yết | Y | Giá đóng cửa, `—` nếu thiếu | T23 485c160 · QuoteList.close — sơ bộ | khớp sơ bộ |
| MT-10-05 | E20 | `quotes[].change_percent` | decimal | % | Y | Màu xanh/đỏ, dấu +/- | T23 485c160 · QuoteList.change_percent — sơ bộ | khớp sơ bộ |
| MT-10-06 | E20 | `as_of` · `price_source` · `is_simulated` | date/string/bool | — | N | `[as_of]` `[nguồn]` `[DM]` | T23 485c160 · QuoteList.as_of/price_source/is_simulated — sơ bộ | khớp sơ bộ |

### 2.11 SCR-V2-11 · Bộ lọc mã

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-11-01 | E21 | `items[].symbol` · `.name` | string | — | N | Bảng kết quả | chờ T23 · screenAssets | chờ |
| MT-11-02 | E21 | `items[].exchange` · `.asset_type` · `.sector` | enum | — | Y | Cột lọc; `—` cho “Chưa phân loại” | chờ T23 · screenAssets | chờ |
| MT-11-03 | E21 | `items[].price` · `.change_percent` | decimal | tiền/% | Y | Giá và thay đổi, `—` nếu thiếu | chờ T23 · screenAssets | chờ |
| MT-11-04 | E21 | `page` · `page_size` · `total` | int | — | N | Phân trang | chờ T23 · screenAssets | chờ |

### 2.12 SCR-V2-12 · So sánh chỉ số

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-12-01 | E16 | `items[].code` · `.name` · `.currency` | string/enum | — | N | Ô chọn chỉ số | chờ T23 · getBenchmarks | chờ |
| MT-12-02 | E17 | `beta` | decimal | ratio | Y | Thẻ Beta, `—` + lý do | T23 485c160 · BenchmarkAnalytics.beta — sơ bộ | khớp sơ bộ |
| MT-12-03 | E17 | `alpha` | decimal | % | Y | Thẻ Alpha | T23 485c160 · BenchmarkAnalytics.alpha — sơ bộ | khớp sơ bộ |
| MT-12-04 | E17 | `tracking_error` | decimal | % | Y | Thẻ TE | T23 485c160 · BenchmarkAnalytics.tracking_error — sơ bộ | khớp sơ bộ |
| MT-12-05 | E17 | `information_ratio` | decimal | ratio | Y | Thẻ IR | T23 485c160 · BenchmarkAnalytics.information_ratio — sơ bộ | khớp sơ bộ |
| MT-12-06 | E17 | `excess_return` | decimal | % | Y | Thẻ “Lợi suất vượt” | T23 485c160 · BenchmarkAnalytics.excess_return — sơ bộ | khớp sơ bộ |
| MT-12-07 | E17 | `series[].date` · `.portfolio_index` · `.benchmark_index` | date/decimal | điểm | N | Hai chuỗi biểu đồ | T23 485c160 · BenchmarkAnalytics.series — sơ bộ | khớp sơ bộ |
| MT-12-08 | E17 | `converted_currency` | enum | — | Y | Ghi chú quy đổi tiền | T23 485c160 · BenchmarkAnalytics.converted_currency — sơ bộ | khớp sơ bộ |

### 2.13 SCR-V2-13 · Quy tắc cảnh báo

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-13-01 | E22 | `items[].kind` | enum | — | N | `weight_above`…`sync_failed` | chờ T23 · createAlertRule + T24 FX-7 | chờ |
| MT-13-02 | E22 | `items[].threshold` | decimal | %/tiền | N | Ngưỡng + đơn vị | chờ T23 · createAlertRule + T24 FX-7 | chờ |
| MT-13-03 | E22 | `items[].channels[]` | array | — | N | Chip kênh in-app/email/telegram | chờ T23 · createAlertRule + T24 FX-7 | chờ |
| MT-13-04 | E22 | `items[].enabled` | bool | — | N | Công tắc bật/tắt | T23 485c160 · AlertRule.enabled — sơ bộ | khớp sơ bộ |
| MT-13-05 | E23 | `events[].fired_at` · `.value` | datetime/decimal | %/tiền | N | Lần kích hoạt gần nhất | chờ T23 · listAlertEvents + mau/alert-events.json | chờ |

### 2.14 SCR-V2-14 · Lịch sử kích hoạt

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-14-01 | E23 | `events[].fired_at` | datetime | — | N | Thời điểm | T23 485c160 · AlertEvent.fired_at — sơ bộ | khớp sơ bộ |
| MT-14-02 | E23 | `events[].value` · `.threshold` | decimal | %/tiền | N | “Thực tế / Ngưỡng” | T23 485c160 · AlertEvent.value/threshold — sơ bộ | khớp sơ bộ |
| MT-14-03 | E23 | `events[].delivery` | enum | — | Y | `in_app`/`email`/`email_failed` | T23 485c160 · AlertEvent.delivery (email_failed) — sơ bộ | khớp sơ bộ |

### 2.15 SCR-V2-15 · Thông báo

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-15-01 | E24 | `unread_count` | int | thông báo | N | Badge chuông | chờ T23 · listNotifications | chờ |
| MT-15-02 | E24 | `items[].title` · `.created_at` | string/datetime | — | N | Dòng thông báo | chờ T23 · listNotifications | chờ |
| MT-15-03 | E24 | `items[].read` | bool | — | N | Trạng thái đã đọc | chờ T23 · listNotifications | chờ |

### 2.16 SCR-V2-16 · Nhóm giao dịch giấy

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-16-01 | E25 | `name` · `start_cash` · `currency` | string/decimal/enum | tiền | N | Form tạo nhóm | chờ T23 · createPaperGroup + T24 FX-6 | chờ |
| MT-16-02 | E25 | `start_date` · `end_date` | date | — | N | Kỳ nhóm | chờ T23 · createPaperGroup + T24 FX-6 | chờ |
| MT-16-03 | E25 | `join_code` | string | — | N | Hiện, nút sao chép | chờ T23 · createPaperGroup + T24 FX-6 | chờ |
| MT-16-04 | E25 | `portfolio_id` (sau join) | string | — | N | Điều hướng danh mục giấy | chờ T23 · createPaperGroup + T24 FX-6 | chờ |

### 2.17 SCR-V2-17 · Đặt lệnh giấy

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-17-01 | E26 | `side` · `quantity` | enum/decimal | cổ phần | N | Form lệnh | chờ T23 · createPaperOrder + T24 FX-6 | chờ |
| MT-17-02 | E26 | `status` | enum | — | N | `pending/filled/rejected` | chờ T23 · createPaperOrder + T24 FX-6 | chờ |
| MT-17-03 | E26 | `match_session` · `filled_price` | date/decimal | tiền | Y | “Phiên khớp”, giá khớp | chờ T23 · createPaperOrder + T24 FX-6 | chờ |
| MT-17-04 | E26 | `reason` | enum | — | Y | Lý do rejected (`invalid_lot_size`, `missing_prices`…) | chờ T23 · createPaperOrder + T24 FX-6 | chờ |
| MT-17-05 | E26 (lỗi) | `invalid_lot_size` | enum | — | N | Chặn gửi, gợi ý lô | chờ T23 · createPaperOrder + T24 FX-6 | chờ |

### 2.18 SCR-V2-18 · Bảng xếp hạng

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-18-01 | E27 | `items[].rank` · `.display_name` | int/string | — | N | Cột hạng, tên | T23 485c160 · Leaderboard.items[].rank/display_name — sơ bộ | khớp sơ bộ |
| MT-18-02 | E27 | `items[].twr` | decimal | % | Y | `+2,40%` hoặc `—` | T23 485c160 · Leaderboard.items[].twr — sơ bộ | khớp sơ bộ |
| MT-18-03 | E27 | `items[].mdd` | decimal | % | Y | `0,50%` | T23 485c160 · Leaderboard.items[].mdd — sơ bộ | khớp sơ bộ |
| MT-18-04 | E27 | `items[].trades` | int | lệnh | N | Số lệnh | T23 485c160 · Leaderboard.items[].trades — sơ bộ | khớp sơ bộ |

### 2.19 SCR-V2-19 · Báo cáo

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-19-01 | E28 | `period_kind` · `period_start` · `period_end` | enum/date | — | N | Chọn kỳ | chờ T23 · createReport + mau/report-job.json | chờ |
| MT-19-02 | E28 | `format` | enum | — | N | PDF/XLSX | chờ T23 · createReport + mau/report-job.json | chờ |
| MT-19-03 | E28 | `include_ai_summary` | bool | — | N | Checkbox, mặc định false | chờ T23 · createReport + mau/report-job.json | chờ |
| MT-19-04 | E29 | `status` | enum | — | N | `queued/running/ready/failed` | chờ T23 · getReport + mau/report-job.json | chờ |
| MT-19-05 | E29 | `file_sha256` | string | — | Y | Hiện rút gọn `3f9a…` | T23 485c160 · Report.file_sha256 — sơ bộ | khớp sơ bộ |
| MT-19-06 | E29 | `file_size` | int | bytes | Y | `1,2 MB` | chờ T23 · getReport + mau/report-job.json | chờ |
| MT-19-07 | E29 | `failure_reason` | string | — | Y | “Không tạo được báo cáo” + lý do | chờ T23 · getReport + mau/report-job.json | chờ |

### 2.20 SCR-V2-20 · Thẻ “Tóm tắt AI”

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-20-01 | E30 | `headline` | string | — | N | Tiêu đề thẻ | chờ T23 · createAiSummary + mau/ai-summary.json + T34/V5 FX-8 | chờ |
| MT-20-02 | E30 | `statements[].text` | string | — | N | Gạch đầu dòng | chờ T23 · createAiSummary + mau/ai-summary.json + T34/V5 FX-8 | chờ |
| MT-20-03 | E30 | `statements[].fact_ids[]` | array | — | N | Tooltip **dữ kiện dẫn** | chờ T23 · createAiSummary + mau/ai-summary.json + T34/V5 FX-8 | chờ |
| MT-20-04 | E30 | `facts[].id` · `.value` · `.unit` · `.source` · `.as_of` | object | — | N | Nội dung tooltip | chờ T23 · createAiSummary + mau/ai-summary.json + T34/V5 FX-8 | chờ |
| MT-20-05 | E30 | `data_gaps[].text` | string | — | Y | Mục “Dữ liệu còn thiếu” | chờ T23 · createAiSummary + mau/ai-summary.json + T34/V5 FX-8 | chờ |
| MT-20-06 | E30 | `disclaimer` | string | — | N | Hiện **nguyên văn** `04` 3.5 (không rút gọn) | chờ T23 · createAiSummary + mau/ai-summary.json + T34/V5 FX-8 | chờ |
| MT-20-07 | E30 | `cached` | bool | — | N | Ghi chú “đã có cho dữ liệu này” | chờ T23 · createAiSummary + mau/ai-summary.json + T34/V5 FX-8 | chờ |
| MT-20-08 | E32 | `usage.used` · `usage.limit` · `usage.remaining` | int | lượt | N | “còn N/20 lượt hôm nay” | T23 485c160 · AiUsage.remaining/limit — sơ bộ | khớp sơ bộ |
| MT-20-09 | E30 | `is_simulated` | bool | — | N | Chip `[DM]` | chờ T23 · createAiSummary + mau/ai-summary.json + T34/V5 FX-8 | chờ |
| MT-20-10 | E30 (lỗi) | `429 ai_quota_exceeded` / `503 ai_unavailable` / `422 ai_output_rejected` | enum | — | N | 3 thông báo trung tính khác nhau | chờ T23 · createAiSummary + mau/ai-summary.json + T34/V5 FX-8 | chờ |
| MT-20-11 | E32 | `rating` · `reason` | enum/string | — | Y | Nút 👍/👎 | chờ T23 · getAssistantUsage + mau/ai-usage.json | chờ |

### 2.21 SCR-V2-21 · Tab “Tin tức”

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-21-01 | E31 | `items[].title` · `.summary` | string | — | N | Tiêu đề, tóm tắt | chờ T23 · getAssistantNews + mau/ai-news.json + T34/V5 FX-8 | chờ |
| MT-21-02 | E31 | `items[].symbols[]` | array | — | N | Chip mã | chờ T23 · getAssistantNews + mau/ai-news.json + T34/V5 FX-8 | chờ |
| MT-21-03 | E31 | `items[].source` · `.source_url` · `.published_at` | string/date | — | Y | Nguồn, link `rel="noopener noreferrer"`, ngày | chờ T23 · getAssistantNews + mau/ai-news.json + T34/V5 FX-8 | chờ |
| MT-21-04 | E31 | `items[].is_simulated` | bool | — | N | Chip `[DM]` | chờ T23 · getAssistantNews + mau/ai-news.json + T34/V5 FX-8 | chờ |

## 3. Hàng ưu tiên rà (đã yêu cầu)

| Ưu tiên | Dòng | Điểm cần chốt với T23/T24 | Trạng thái |
| --- | --- | --- | --- |
| P1 | MT-03-02…05, MT-03-21 | Hình dạng `cash`: client v1 đọc `cash` là **Decimal**; thêm `cash_amount` **không** đủ tương thích nếu `cash` thành mảng. Chốt phương án A/B/C + ví dụ `holdings.json` | **chờ T23** (SRS 1.1) |
| P1 | MT-07-01 (hành động bật AI) | Endpoint **bật/tắt trợ lý** chưa có trong khung `03` → đề nghị TV2 bổ sung (ví dụ `PATCH /profile` hoặc `POST /profile/assistant`) | **chờ T23** |
| P1 | MT-20-03/04 | Dữ kiện dẫn nguồn: cấu trúc `facts[]` + `fact_ids[]` (schema `04` 3.3, gói dữ kiện T34) | **chờ T23/T24** |
| P1 | MT-20-08 | Số lượt AI còn lại: `remaining`/`limit` và đơn vị ngày | **chờ T23** |
| P2 | MT-12-02…08 | Beta/alpha/TE/IR + `converted_currency` | **chờ T23/T24** |
| P2 | MT-08-05 | Mã lỗi dòng sao kê | **chờ T23/T24** |

## 4. Độ phủ

- **21 màn hình** (SCR-V2-01…21) đều có ít nhất một dòng trong ma trận.
- **33 nhóm endpoint** (E1–E33) được tham chiếu; E33 (bật/tắt trợ lý) **chưa có trong khung `03`** → ghi phát hiện mở.
- Dòng **đã chốt từ v1** (`TT=v1`): dùng được ngay cho T27–T36.
- **144 dòng trường**, trong đó **112 dòng `chờ`** đã được gắn nguồn cụ thể ở cột Nguồn (mục 5) và **chưa có** ví dụ/fixture thật.
- Dòng **chờ T23/T24**: khi các DO bàn giao, đối chiếu rồi đổi `chờ` → `đã khớp`; `kiem-tra/check_t22.py` chặn dòng
  `chờ` thiếu nguồn dạng `chờ T23/T24 · <artifact>`.

## 5. Đối chiếu nguồn T23/T24 (rà 112 dòng "chờ")

Mỗi dòng `chờ` ở mục 2 đã gắn nguồn cụ thể dạng `chờ T23 · <operation> + <tệp ví dụ>` hoặc
`chờ T24 · <fixture>`. Bảng dưới tổng hợp theo nhóm; trạng thái chung: **chưa nhận** (T23/T24 chưa bàn giao
SHA đóng băng tại thời điểm IMP-2).

| Nhóm trường | Nguồn cần nhận (T23) | Nguồn cần nhận (T24) | DO | Trạng thái |
| --- | --- | --- | --- | --- |
| Danh mục, nắm giữ, định giá, hiệu suất, phân bổ (MT-01…MT-05, MT-03-21) | `openapi.yaml` 2.0.0: `getPortfolios`, `getHoldings`, `getValuation`, `getPerformance`, `getAllocation`, `getRisk`; `mau/danh-muc.json`, `mau/holdings.json`, `mau/dinh-gia.json`, `mau/hieu-suat.json`, `mau/phan-bo.json` | FX-1, FX-3 (tiền mặt theo loại, tách lãi giá/FX) | TV2 · TV3 | chưa nhận |
| Giao dịch, biểu phí, sàn, tỷ giá (MT-06, MT-03-13) | `postTransaction`, `getFeeSchedules`, `getExchanges`, `getFxRates`; `mau/giao-dich.json` | FX-1 (phí/thuế), FX-3 (tỷ giá) | TV2 · TV3 | chưa nhận |
| Nhập sao kê (MT-08, MT-09) | `createImport`, `commitImport`, `listImports`, `getImportTemplates`; `mau/import-preview.json`, `mau/import-commit.json` | FX-4 (30 dòng, 5 lỗi) | TV2 · TV3 | chưa nhận |
| Chỉ số tham chiếu (MT-12, MT-05-06/07) | `getBenchmarks`, `getBenchmark` | FX-5 (β = 1,20; phương sai 0; < 20 cặp) | TV2 · TV3 | chưa nhận |
| Theo dõi, bộ lọc (MT-10, MT-11) | `createWatchlist`, `addWatchlistItem`, `getWatchlistQuotes`, `screenAssets`; `mau/watchlist-quotes.json` | — | TV2 | chưa nhận |
| Cảnh báo, thông báo (MT-13, MT-14, MT-15) | `createAlertRule`, `listAlertEvents`, `listNotifications`; `mau/alert-events.json` | FX-7 (bằng/dưới/trên ngưỡng + cooldown) | TV2 · TV3 | chưa nhận |
| Giao dịch giấy (MT-16, MT-17, MT-18) | `createPaperGroup`, `createPaperOrder`, `getLeaderboard` | FX-6 (3 người, giờ đóng cửa, lô) | TV2 · TV3 | chưa nhận |
| Báo cáo (MT-19) | `createReport`, `getReport`; `mau/report-job.json` | Đặc tả nội dung báo cáo (T34) | TV2 · TV3 | chưa nhận |
| Trợ lý AI (MT-20, MT-21, MT-07-03) | `createAiSummary`, `getAssistantNews`, `getAssistantUsage`; `mau/ai-summary.json`, `mau/ai-news.json`, `mau/ai-usage.json` | FX-8 (gói dữ kiện + 40 ca) **thuộc T34/V5**, không có trong T24 | TV2 · TV3 | chưa nhận |
| Bật/tắt trợ lý (MT-07-01/02) | **thiếu endpoint** — đề nghị `PATCH /profile` có `assistant_enabled` | — | TV2 | **chặn** |

## 6. Bốn ca đối chiếu `holdings.cash` (theo T23 485c160)

| Ca | Đầu vào (ví dụ `mau/v2.json`) | Client v1 phải đọc | UI v2 phải hiện | Trạng thái |
| --- | --- | --- | --- | --- |
| 1 · USD v1 rỗng | `cash="0.00"`, `cash_by_currency=[]`, `cash_total_base="0.00"`, `data_status="ok"` | `0.00` (Decimal) | `0,00 USD` (không “—”); tổng `0,00 USD` | khớp sơ bộ |
| 2 · USD v1 có giao dịch | `cash="498.00"`, `cash_by_currency=[{USD,498,498}]`, `cash_total_base="498.00"` | `498.00` | `498,00 USD`; tổng `498,00 USD` | khớp sơ bộ |
| 3 · Đa tiền tệ | `cash="0.00"`, `cash_by_currency=[{USD,500,12700000},{VND,25000000,25000000}]`, `cash_total_base="37700000.00"` | `0.00` — **không phải tổng** | Từng loại tiền + tổng `37.700.000 ₫`; **không** lấy `cash` làm tổng | khớp sơ bộ (ngữ nghĩa `cash` chờ F4-02) |
| 4 · Thiếu FX | `cash="0.00"`, `cash_by_currency=[{USD,500,amount_base=null}]`, `cash_total_base=null`, `data_status="missing_fx"`, `missing_fx=[{USD,VND,2026-10-15}]` | Đọc được số dư USD `500.00`; quy đổi `null` | USD `500,00` vẫn hiện; ô quy đổi “—”; **tổng “—”** kèm cảnh báo thiếu tỷ giá (quyết định DO TV2) | đã chốt cách hiển thị; chờ T23-IMP-3 cho hình dạng cuối |

## 7. Điểm chưa có căn cứ (chặn đối chiếu)

| Dòng | Thiếu gì | DO phụ trách | Ghi chú |
| --- | --- | --- | --- |
| MT-02-04 | Mã lỗi `base_currency_locked` | TV2 | Không thấy trong openapi 485c160 |
| MT-10-02 | Mã lỗi giới hạn 10 danh sách / 100 mã | TV2 | Không thấy trong openapi 485c160 |
| MT-17-03 | Giờ đóng cửa và múi giờ ca FX-6 | TV3 | T24 399fd28 chỉ có `calendar: VN`, không có `timezone`/`close_time` |
| MT-20-06 | Câu miễn trừ nguyên văn | TV2 | `AiSummary.disclaimer` ví dụ vẫn là “Chỉ mô tả, không phải khuyến nghị đầu tư.” |
| MT-20-10 | `422 ai_output_rejected` | TV2 | Có 429/503/403; 422 cần xác nhận trong ví dụ |
| MT-21-01 | `summary` của tin | TV2 | `AiNews.items[]` ví dụ chỉ có title/source/url/published_at/symbols |
| MT-06-07, MT-06-08 | Phí/thuế dự kiến, `fee_schedules` | TV3 | Cần FX-1 và biểu phí cấu hình |

## 8. Đối chiếu sơ bộ T23/T24 (IMP-5)

| Nguồn | SHA | Trạng thái | Nội dung đã xem |
| --- | --- | --- | --- |
| T23 | `485c16079609b4c32ccffe027975fd0245eba070` | **T23-IMP-3 chưa bàn giao** — dùng bản đã được DO TV2 trả sửa | `openapi.yaml` 2.0.0 (60 ví dụ), `mau/v2.json`, `fx-map.md` |
| T24 | `52f90f02b0f536a9b25aac1990217f2888685570` | T24-IMP-3 | fixture FX-1…FX-7, `answers_v2.json`, `fx3_nav_fx.json` (D8 `nav=null`, `missing_fx`), `calendar_primary_cases` |

**Quyết định của DO TV2 (áp dụng ở IMP-5):** khi thiếu FX, số dư từng loại tiền còn đọc được vẫn hiển thị;
ô quy đổi thiếu và **tổng tiền mặt quy đổi hiển thị “—”**, kèm cảnh báo thiếu tỷ giá; không thay bằng 0.
Ca số dư thực bằng 0 (`data_status=ok`, `cash_total_base="0.00"`) vẫn hiển thị `0,00`.

**Kết quả rà 34 dòng `khớp sơ bộ` + 80 dòng `chờ`:**

- Giữ 34 dòng `khớp sơ bộ` theo `T23 485c160` (cash, bật/tắt AI, quote, benchmark, alert, leaderboard,
  usage, report, import); thêm **MT-04-05** (`Valuation.cash_total_base`) → **35 dòng**.
- **MT-04-04** giữ `GET /valuation` (E5): `Valuation` schema + ví dụ đa tiền tệ có `cash_by_currency`.
- T24 `52f90f0` xác nhận FX-3 D8: `nav_d8=null`, `d8_status=missing_fx` — khớp quyết định “—” cho tổng.
- 79 dòng còn `chờ`; các điểm vướng ghi ở mục 7 và bảng dưới.

**Còn vướng:**

| Mã | Nội dung | Bằng chứng | Ảnh hưởng | DO |
| --- | --- | --- | --- | --- |
| F5-01 | T23-IMP-3 **chưa bàn giao** (nhánh T23 vẫn ở `485c160`) | `git log tv2/t23-…` | Hình dạng cuối của `cash` và ca Holdings nguyên bản chưa chốt | TV2 |
| F5-02 | `cash` đa tiền tệ = `"0.00"` dù `cash_total_base=37.700.000` | ví dụ `getHoldings · đa tiền tệ` | Ngữ nghĩa `cash` cho client v1 | TV2 |
| F5-03 | `AiSummary.disclaimer` vẫn là câu ngắn, không phải nguyên văn `04` 3.5 | ví dụ `createAiSummary` | Câu miễn trừ hiển thị/PDF | TV2 |
| F5-04 | Thiếu mã lỗi `base_currency_locked`, giới hạn watchlist, `422 ai_output_rejected` | openapi 485c160 | Thông báo lỗi UI | TV2 |
| F5-05 | FX-6 thiếu `timezone`/`close_time` (T24 52f90f0 vẫn chỉ có `calendar: VN`) | `fx6_paper.json` | Quy tắc “sau giờ đóng cửa” | TV3 |
| F5-06 | T23 không có **Risk** missing-data example | 60 ví dụ | Ca Risk vẫn dùng fixture v1 làm tham chiếu | TV2 |
| F5-07 | FX-8 thuộc T34/V5, không có trong T24 | T24 | Đánh giá AI (không chặn T22) | TV3 |

**Ca kiểm Holdings (fixture trong `kiem-tra/`):**

| Ca | Tệp | Kỳ vọng | Mã thoát |
| --- | --- | --- | --- |
| Thiếu FX, tổng null (hợp đồng đã chốt) | `ca-v2-holdings-thieu-fx-dung.json` | PASS | 0 |
| Số dư thực bằng 0 | `ca-v2-holdings-so-du-0.json` | PASS, hiện `0,00` | 0 |
| Thiếu FX nhưng tổng `0.00` (trái quyết định) | `ca-v2-holdings-thieu-fx-sai-tong.json` | FAIL đúng 1 lỗi | 1 |
| Null quy đổi nhưng `missing_fx` rỗng | `ca-sai-holdings.json` | FAIL 2 lỗi | 1 |

`ca-v2-holdings-thieu-fx-dung.json` dựng từ response `getHoldings · thiếu FX` của `485c160`, đổi
`cash_total_base` thành `null` theo quyết định; sẽ thay bằng response nguyên bản của T23-IMP-3 khi bàn giao.
