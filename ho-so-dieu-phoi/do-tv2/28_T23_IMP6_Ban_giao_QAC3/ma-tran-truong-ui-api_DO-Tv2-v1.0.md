# T22 · Ma trận trường UI ↔ API v2

**Bản đối chiếu DO TV2 v1.0 · nền ma trận T22-IMP-10 92a3218776955553d184f27285340451e28d38f9 · hợp đồng T23-IMP-6 5b8a9ec683cc1ecda3b6d224071d90f5eecf2201.** Các mục lịch sử giữ số đếm tại thời điểm ban hành. Trạng thái hiện hành của 43 dòng xem ở bảng quyết định cuối. TV1 xác nhận và đồng bộ lên nhánh T22.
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
| MT-01-03 | E1 | `items[].base_currency` | enum | — | N | Nhãn `VND`/`USD` | T23 IMP-6 `5b8a9ec` · DO TV2 chốt có bằng chứng. listPortfolios · mau/danh-muc.json. items[].base_currency có trong PortfolioList và ví dụ listPortfolios thực tế, giá trị USD. | đã khớp |
| MT-01-04 | E1 | `items[].kind` | enum | — | N | `real` = “Thật”, `paper` = “Mô phỏng” tách nhóm | T23 IMP-6 `5b8a9ec` · Tiếp tục T23 · TV2. Portfolio.kind có schema tùy chọn, mẫu danh sách hiện không có kind. TV2 bổ sung mẫu real/paper và thống nhất UI khi thiếu kind. | chờ |
| MT-01-05 | E5 | `nav` (mới nhất) | decimal | `base_currency` | Y | `271.950.000 ₫` / `—` + lý do, kèm `[as_of]` | v1 `mau/dinh-gia.json` (sửa path) | sửa |
| MT-01-06 | E5 | `as_of` | date | — | N | `[as_of]` cạnh NAV | v1 | v1 |
| MT-01-07 | E5 | `price_source` + `is_simulated` | string+bool | — | N | `[nguồn]` + `[DM]` | v1 | v1 |

### 2.2 SCR-V2-02 · Tạo danh mục

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-02-01 | E2 | `name` | string | — | N | Ô nhập, lỗi tại trường | v1 | v1 |
| MT-02-02 | E2 | `base_currency` | enum | — | N | Chọn VND/USD, mặc định VND cho tài khoản mới | T23 796f4dc · createPortfolio.base_currency (ví dụ VND + client v1 mặc định USD) | đã khớp |
| MT-02-03 | E2 | `kind` | enum | — | N | `real`/`paper`; paper chỉ từ luồng lớp | T23 796f4dc · createPortfolio.kind (real/paper) | đã khớp |
| MT-02-04 | E2 (lỗi) | `error.code = base_currency_locked` | enum | — | N | “Không đổi được tiền cơ sở sau giao dịch đầu tiên” | T23 796f4dc · updatePortfolio 422 base_currency_locked (ví dụ) | đã khớp |

### 2.3 SCR-V2-03 · Chi tiết danh mục / nắm giữ

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-03-01 | E3 | `base_currency` | enum | — | N | Nhãn tiền cơ sở | T23 796f4dc · Holdings.base_currency | đã khớp |
| MT-03-02 | E3 | `cash` | decimal | `base_currency` | N | **Hợp đồng client v1**: chuỗi Decimal, giữ nguyên cho client v1; **không** dùng làm tổng quy đổi (tổng là `cash_total_base`). Ngữ nghĩa với danh mục đa tiền tệ chưa rõ — xem F4-02 | T23 796f4dc · Holdings.cash (mô tả: kế thừa v1, đa tiền tệ không phải tổng) | đã khớp |
| MT-03-03 | E3 | `cash_by_currency[].currency` | enum | — | N | Nhóm dòng tiền mặt theo loại | T23 796f4dc · CashByCurrency.currency | đã khớp |
| MT-03-04 | E3 | `cash_by_currency[].amount` | decimal | theo `currency` | N | Số dư từng loại tiền; **vẫn hiện khi thiếu FX** | T23 cacef6d · CashByCurrency.amount | đã khớp |
| MT-03-05 | E3 | `cash_amount` | decimal | USD | Y | **KHÔNG dùng để giữ tương thích**: client v1 đọc `cash`, không đọc trường này. Nếu TV2 chọn B/C (mảng/object) phải bump hợp đồng 2.0 | T23 796f4dc · không có cash_amount | đã khớp |
| MT-03-06 | E3 | `positions[].symbol` | string | — | N | Cột Mã | v1 | v1 |
| MT-03-07 | E3 | `positions[].exchange` | enum | — | N | Cột **Sàn** | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. getHoldings → positions[].exchange; mẫu đa tiền XNYS. Rà riêng sàn của mẫu FX-1 VND, hiện vẫn XNYS. | đã khớp |
| MT-03-08 | E3 | `positions[].currency` | enum | — | N | Cột **Tiền** | T23 796f4dc · Position.currency | đã khớp |
| MT-03-09 | E3 | `positions[].quantity` | decimal | cổ phần | N | 6 lẻ tối đa, bỏ 0 vô nghĩa | v1 | v1 |
| MT-03-10 | E3 | `positions[].average_cost` | decimal | tiền niêm yết | N | `100,40 USD` / `25.012,50 ₫` | v1 | v1 |
| MT-03-11 | E3 | `positions[].price` | decimal | tiền niêm yết | Y | `104,00` hoặc `—` + `price_date` | v1 | v1 |
| MT-03-12 | E3 | `positions[].price_date` | date | — | Y | `[as_of]` của giá | v1 | v1 |
| MT-03-13 | E3 | `positions[].fx_rate` | decimal | `base/mã` | Y | Cột **Tỷ giá** (12 lẻ khi tính, 2–4 lẻ khi hiện) | T23 796f4dc · Position.fx_rate (ví dụ đa tiền tệ 25400.00000000) | đã khớp |
| MT-03-14 | E3 | `positions[].market_value_base` | decimal | `base_currency` | Y | Cột **GT quy đổi**; `—` khi thiếu giá/FX | T23 cacef6d · Position.market_value_base (MoneyOrNull) | đã khớp |
| MT-03-15 | E3 | `positions[].unrealized_price_gain_base` | decimal | `base_currency` | Y | Cột **Lãi do giá** | T23 796f4dc · Position.unrealized_price_gain_base | đã khớp |
| MT-03-16 | E3 | `positions[].unrealized_fx_gain_base` | decimal | `base_currency` | Y | Cột **Lãi do tỷ giá** | T23 796f4dc · Position.unrealized_fx_gain_base | đã khớp |
| MT-03-17 | E3 | `positions[].cost_basis` | decimal | tiền niêm yết | N | Tổng giá vốn (tooltip) | v1 | v1 |
| MT-03-18 | E3 | `settlement_date` (T+2) | date | — | Y | Chỉ hiển thị, nhãn “T+2 (dự kiến)” | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. getHoldings → positions[].settlement_date; mẫu 2026-10-19. Ví dụ có trường, lịch tính thực tế cần kiểm theo phạm vi triển khai. | đã khớp |
| MT-03-19 | E3 | `data_status` · `missing_prices[]` | enum/array | — | N | Banner thiếu giá; “—” ở ô liên quan | v1 | v1 |
| MT-03-20 | E3 | `missing_fx[] {base,quote,date}` | array | — | Y | Banner thiếu tỷ giá + danh sách cặp/ngày | T23 796f4dc · Holdings.missing_fx | đã khớp |
| MT-03-21 | E3 | `cash_total_base` | decimal | `base_currency` | Y | Dòng “Tổng quy đổi”; **null khi `missing_fx` → hiện “—”** kèm cảnh báo (quyết định DO TV2) | T23 cacef6d · Holdings.cash_total_base (MoneyOrNull) | đã khớp |
| MT-03-22 | E3 | `cash_by_currency[].amount_base` | decimal | `base_currency` | Y | Giá trị quy đổi; **null khi thiếu FX → “—”** | T23 cacef6d · CashByCurrency.amount_base (MoneyOrNull) | đã khớp |

### 2.4 SCR-V2-04 · Dashboard

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-04-01 | E5 | `as_of` | date | — | N | Dòng ngày chốt | v1 | v1 |
| MT-04-02 | E5 | `base_currency` | enum | — | N | Nhãn NAV | T23 796f4dc · Valuation.base_currency | đã khớp |
| MT-04-03 | E5 | `nav` | decimal | `base_currency` | N | Thẻ NAV chính + giá trị quy đổi thứ hai nếu khác tiền | v1 `mau/dinh-gia.json` | sửa |
| MT-04-04 | E5 | `cash_by_currency[].amount` | decimal | theo `currency` | N | “Tiền mặt theo loại tiền”; tổng quy đổi lấy từ `cash` | T23 cacef6d · Valuation.cash_by_currency | đã khớp |
| MT-04-05 | E5 | `cash_total_base` | decimal | `base_currency` | Y | Dòng tổng quy đổi; **null khi `missing_fx` → “—”** kèm cảnh báo | T23 cacef6d · Valuation.cash_total_base | đã khớp |
| MT-04-06 | E5 | `unrealized_price_gain_base` | decimal | `base_currency` | Y | Thẻ **Lãi do giá** | T23 796f4dc · Valuation.unrealized_price_gain_base | đã khớp |
| MT-04-07 | E5 | `unrealized_fx_gain_base` | decimal | `base_currency` | Y | Thẻ **Lãi do tỷ giá** | T23 796f4dc · Valuation.unrealized_fx_gain_base | đã khớp |
| MT-04-08 | E5 | `realized_pnl` | decimal | `base_currency` | N | “Lãi/lỗ đã thực hiện” | v1 | v1 |
| MT-04-09 | E6 | `twr.value` · `unit` · `status` · `reason` | decimal/enum | % | Y | `+1,80%` hoặc `—` + lý do | v1 `mau/hieu-suat` (T03) | v1 |
| MT-04-10 | E6 | `observations` | int | phiên | N | Tooltip “số quan sát” | v1 | v1 |
| MT-04-11 | E6 | `net_cash_flow_total` | decimal | `base_currency` | N | Thẻ nạp/rút ròng | v1 | v1 |
| MT-04-12 | E7 | `items[].key` · `weight.value` | string/decimal | % | N | Phân bổ theo mã | v1 | v1 |
| MT-04-13 | E7 | `items[]` theo `exchange` | array | % | N | Tab Sàn thuộc v2 planned; UI v1 chưa hiển thị. | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng planned. getAllocation · dimension exchange; tham_so.dimension=exchange. Draft v2 planned; v1 trả 422. Mẫu dùng items[].key=DEMO; TV2 cần xác nhận mã nhóm sàn trước khi dùng làm fixture. | planned |
| MT-04-14 | E7 | `items[]` theo `currency` | array | % | N | Tab Tiền thuộc v2 planned; UI v1 chưa hiển thị. | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng planned. getAllocation · dimension currency; tham_so.dimension=currency. Draft v2 planned; v1 trả 422. Mẫu có NAV 1097.00 USD và item 12827000 mang nhãn VND, weight 100% cùng cash 67.18%; TV2 cần mẫu nhất quán theo một đơn vị và tổng. | planned |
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
| MT-05-06 | E17 | `beta` | decimal | ratio | Y | Dòng “Beta so chỉ số” | T23 IMP-6 `5b8a9ec` · Mở · TV3/T24. Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. | chờ |
| MT-05-07 | E17 | `alpha` | decimal | % | Y | Dòng alpha | T23 IMP-6 `5b8a9ec` · Mở · TV3/T24. Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. | chờ |
| MT-05-08 | E8 | `missing_fx[]` | array | — | Y | Banner thiếu tỷ giá | T23 796f4dc · RiskAnalytics.missing_fx | đã khớp |

### 2.6 SCR-V2-06 · Form giao dịch

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-06-01 | E4 | `type` | enum | — | N | `deposit/withdrawal/buy/sell/dividend/stock_dividend/fx_exchange` | v1 + **chờ T23** | sửa |
| MT-06-02 | E4 | `trade_date` | date | — | N | Ngày giao dịch; lỗi `non_trading_session` | v1 | v1 |
| MT-06-03 | E4 | `currency` | enum | — | N | Ô **Tiền** (nạp/rút, mua/bán) | T23 796f4dc · Transaction.currency (ví dụ tiền tệ và thuế) | đã khớp |
| MT-06-04 | E4 | `exchange` (qua `asset_id`) | enum | — | N | Ô **Sàn** trước mã | T23 IMP-6 `5b8a9ec` · Tiếp tục T23 · TV2. T23 listAssets có exchange và MIC. TV2/TV1 chốt nguồn ô chọn sàn và ánh xạ asset_id/symbol vào request tạo giao dịch trước khi đóng. | chờ |
| MT-06-05 | E4 | `quantity` | decimal | cổ phần | N | Cảnh báo lô (chỉ cảnh báo với sổ thật) | v1 | v1 |
| MT-06-06 | E4 | `price` | decimal | tiền niêm yết | Y | Giá khớp; bắt buộc với buy/sell | v1 | v1 |
| MT-06-07 | E4 | `fee` · `tax` | decimal | tiền niêm yết | Y | “Phí dự kiến”, “Thuế dự kiến” | T23 796f4dc · Transaction.fee/tax (ví dụ fee 2.00, tax 0.00) | đã khớp |
| MT-06-08 | E10 | `items[].buy_fee_rate` · `.sell_fee_rate` · `.min_fee` · `.sell_tax_rate` | decimal/array | %/tiền | Y | Gợi ý phí khi chọn sàn | T23 796f4dc · FeeSchedule.buy_fee_rate/sell_fee_rate/min_fee/sell_tax_rate | đã khớp |
| MT-06-09 | E4 | `fx_from` · `fx_to` · `fx_rate` | enum/decimal | — | Y | Khối **Đổi tiền** | T23 IMP-6 `5b8a9ec` · Tiếp tục T23 · TV2. TransactionCreate có fx_rate nhưng thiếu bộ fx_from/fx_to. TV2 trình Leader chốt cấu trúc đổi tiền cùng TV3 trước khi sửa schema. | chờ |
| MT-06-10 | E4 (lỗi) | `insufficient_cash.shortfall` | decimal | tiền | Y | “Thiếu {shortfall} {currency}” | T23 IMP-6 `5b8a9ec` · Tiếp tục T23 · TV2. Chưa có mẫu chứng minh shortfall và currency trong lỗi insufficient_cash. TV2 chốt chi tiết lỗi cùng TV1. | chờ |

### 2.7 SCR-V2-07 · Hồ sơ và trợ lý AI

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-07-01 | E33 (**chờ T23**) | `assistant_enabled` | bool | — | N | Công tắc, mặc định `false` | T23 796f4dc · PATCH /profile assistant_enabled | đã khớp |
| MT-07-02 | E33 (**chờ T23**) | `assistant_enabled_at` | datetime | — | Y | Tooltip “đã bật lúc …” | T23 796f4dc · Profile.assistant_enabled_at | đã khớp |
| MT-07-03 | E32 | `usage.used` · `usage.limit` | int | lượt | N | “Lượt dùng hôm nay: used/limit” | T23 796f4dc · AiUsage.used/limit (20/19) | đã khớp |

### 2.8 SCR-V2-08 · Nhập sao kê (4 bước)

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-08-01 | E12 | `templates[].id` · `.name` | string | — | N | Ô chọn mẫu | T23 796f4dc · ImportTemplate.id/name | đã khớp |
| MT-08-02 | E13 | `batch_id` | string | — | N | Ẩn, dùng cho commit | T23 IMP-6 `5b8a9ec` · Mở · TV3/T24. Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. | chờ |
| MT-08-03 | E13 | `status` | enum | — | N | `preview` → nút xác nhận | T23 IMP-6 `5b8a9ec` · Mở · TV3/T24. Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. | chờ |
| MT-08-04 | E13 | `rows_total` · `rows_ok` · `rows_error` | int | dòng | N | Dòng tổng kết | T23 796f4dc · ImportBatch.rows_total/ok/error | đã khớp |
| MT-08-05 | E13 | `errors[].row` · `.external_id` · `.code` | int/string/enum | — | N | Bảng lỗi từng dòng | T23 796f4dc · ImportBatch.errors (FX-4: row/external_id/code) | đã khớp |
| MT-08-06 | E13 | `sample[]` | array | — | Y | Bảng 20 dòng chuẩn hoá | T23 IMP-6 `5b8a9ec` · Mở · TV3/T24. Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. | chờ |
| MT-08-07 | E14 | `mode` | enum | — | N | `all_or_nothing`/`valid_only` | T23 796f4dc · commitImport request mode (all_or_nothing/valid_only) | đã khớp |
| MT-08-08 | E14 | `created` · `existing` | int | dòng | N | Kết quả bước 4 | T23 796f4dc · commitImport.created/existing (FX-4 nhập lại 0 dòng) | đã khớp |

### 2.9 SCR-V2-09 · Lịch sử nhập

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-09-01 | E15 | `items[].created_at` · `.file_name` | datetime/string | — | N | Cột thời điểm, tệp | T23 IMP-6 `5b8a9ec` · Tiếp tục T23 · TV2. ImportBatch thiếu created_at/file_name. TV2 chốt bổ sung metadata hoặc xin Leader duyệt đổi trường hiển thị. | chờ |
| MT-09-02 | E15 | `items[].status` | enum | — | N | `preview/committed/failed` | T23 IMP-6 `5b8a9ec` · DO TV2 chốt có bằng chứng. listImports · mau/v2.json. ImportBatchList → ImportBatch.status; mẫu preview có status. | đã khớp |
| MT-09-03 | E15 | `items[].rows_ok` · `.rows_error` | int | dòng | N | Cột kết quả | T23 IMP-6 `5b8a9ec` · DO TV2 chốt có bằng chứng. listImports · mau/v2.json. ImportBatch có rows_ok/rows_error; mẫu lần lượt 25/5. | đã khớp |

### 2.10 SCR-V2-10 · Danh sách theo dõi

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-10-01 | E18 | `items[].id` · `.name` | string | — | N | Danh sách trái | T23 IMP-6 `5b8a9ec` · DO TV2 chốt có bằng chứng. GET /watchlists · listWatchlists · mau/v2.json. WatchlistList.items[] có id/name. Dùng GET cho danh sách, POST cho thao tác tạo. | đã khớp |
| MT-10-02 | E18 | `items[].symbols_count` | int | mã | N | `n/100` | T23 796f4dc · 422 watchlist_limit_reached / watchlist_symbol_limit_reached | đã khớp |
| MT-10-03 | E20 | `quotes[].symbol` · `.exchange` | string/enum | — | N | Bảng giá | T23 796f4dc · QuoteList.quotes[].symbol/exchange | đã khớp |
| MT-10-04 | E20 | `quotes[].close` | decimal | tiền niêm yết | Y | Giá đóng cửa, `—` nếu thiếu | T23 796f4dc · QuoteList.quotes[].close | đã khớp |
| MT-10-05 | E20 | `quotes[].change_percent` | decimal | % | Y | Màu xanh/đỏ, dấu +/- | T23 796f4dc · QuoteList.quotes[].change_percent | đã khớp |
| MT-10-06 | E20 | `as_of` · `price_source` · `is_simulated` | date/string/bool | — | N | `[as_of]` `[nguồn]` `[DM]` | T23 796f4dc · QuoteList.quotes[].as_of/price_source/is_simulated | đã khớp |

### 2.11 SCR-V2-11 · Bộ lọc mã

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-11-01 | E21 | `items[].symbol` · `.name` | string | — | N | Bảng kết quả | T23 IMP-6 `5b8a9ec` · Tiếp tục T23 · TV2. Mẫu screener có symbol, thiếu name; schema items là object chung. TV2 bổ sung schema item và mẫu có name. | chờ |
| MT-11-02 | E21 | `items[].exchange` · `.asset_type` · `.sector` | enum | — | Y | Cột lọc; `—` cho “Chưa phân loại” | T23 IMP-6 `5b8a9ec` · Tiếp tục T23 · TV2. Mẫu screener có exchange/asset_type/sector nhưng schema item chưa khai báo kiểu/nullable. TV2 bổ sung schema tương ứng. | chờ |
| MT-11-03 | E21 | `items[].price` · `.change_percent` | decimal | tiền/% | Y | Giá và thay đổi, `—` nếu thiếu | T23 IMP-6 `5b8a9ec` · Tiếp tục T23 · TV2. Mẫu screener dùng close/change_pct. TV2/TV1 thống nhất tên trường và mapping trước khi đóng. | chờ |
| MT-11-04 | E21 | `page` · `page_size` · `total` | int | — | N | Phân trang | T23 IMP-6 `5b8a9ec` · DO TV2 chốt có bằng chứng. screenAssets · mau/v2.json. ScreenerResult bắt buộc page/page_size/total; mẫu 1/20/1. | đã khớp |

### 2.12 SCR-V2-12 · So sánh chỉ số

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-12-01 | E16 | `items[].code` · `.name` · `.currency` | string/enum | — | N | Ô chọn chỉ số | T23 796f4dc · Benchmark.code/name/currency | đã khớp |
| MT-12-02 | E17 | `beta` | decimal | ratio | Y | Thẻ Beta, `—` + lý do | T23 796f4dc · BenchmarkAnalytics.beta | đã khớp |
| MT-12-03 | E17 | `alpha` | decimal | % | Y | Thẻ Alpha | T23 796f4dc · BenchmarkAnalytics.alpha | đã khớp |
| MT-12-04 | E17 | `tracking_error` | decimal | % | Y | Thẻ TE | T23 796f4dc · BenchmarkAnalytics.tracking_error | đã khớp |
| MT-12-05 | E17 | `information_ratio` | decimal | ratio | Y | Thẻ IR | T23 796f4dc · BenchmarkAnalytics.information_ratio | đã khớp |
| MT-12-06 | E17 | `excess_return` | decimal | % | Y | Thẻ “Lợi suất vượt” | T23 796f4dc · BenchmarkAnalytics.excess_return | đã khớp |
| MT-12-07 | E17 | `series[].date` · `.portfolio_index` · `.benchmark_index` | date/decimal | điểm | N | Hai chuỗi biểu đồ | T23 796f4dc · BenchmarkAnalytics.series | đã khớp |
| MT-12-08 | E17 | `converted_currency` | enum | — | Y | Ghi chú quy đổi tiền | T23 796f4dc · BenchmarkAnalytics.converted_currency | đã khớp |

### 2.13 SCR-V2-13 · Quy tắc cảnh báo

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-13-01 | E22 | `items[].kind` | enum | — | N | `weight_above`…`sync_failed` | T23 796f4dc · AlertRule.kind | đã khớp |
| MT-13-02 | E22 | `items[].threshold` | decimal | %/tiền | N | Ngưỡng + đơn vị | T23 796f4dc · AlertRule.threshold | đã khớp |
| MT-13-03 | E22 | `items[].channels[]` | array | — | N | Chip kênh in-app/email/telegram | T23 796f4dc · AlertRule.channels[] | đã khớp |
| MT-13-04 | E22 | `items[].enabled` | bool | — | N | Công tắc bật/tắt | T23 796f4dc · AlertRule.enabled | đã khớp |
| MT-13-05 | E23 | `events[].fired_at` · `.value` | datetime/decimal | %/tiền | N | Lần kích hoạt gần nhất | T23 796f4dc · AlertEvent.fired_at/value (FX-7) | đã khớp |

### 2.14 SCR-V2-14 · Lịch sử kích hoạt

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-14-01 | E23 | `events[].fired_at` | datetime | — | N | Thời điểm | T23 796f4dc · AlertEvent.fired_at | đã khớp |
| MT-14-02 | E23 | `events[].value` · `.threshold` | decimal | %/tiền | N | “Thực tế / Ngưỡng” | T23 796f4dc · AlertEvent.value/threshold | đã khớp |
| MT-14-03 | E23 | `events[].delivery` | enum | — | Y | `in_app`/`email`/`email_failed` | T23 796f4dc · AlertEvent.delivery (email_failed) | đã khớp |

### 2.15 SCR-V2-15 · Thông báo

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-15-01 | E24 | `unread_count` | int | thông báo | N | Badge chuông | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. listNotifications → unread_count=1 trong mẫu. | đã khớp |
| MT-15-02 | E24 | `items[].title` · `.created_at` | string/datetime | — | N | Dòng thông báo | T23 796f4dc · Notification.title/created_at | đã khớp |
| MT-15-03 | E24 | `items[].read_at` | bool | — | N | Trạng thái đã đọc | T23 796f4dc · Notification.read_at (không phải `read`) | đã khớp |

### 2.16 SCR-V2-16 · Nhóm giao dịch giấy

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-16-01 | E25 | `name` · `start_cash` · `currency` | string/decimal/enum | tiền | N | Form tạo nhóm | T23 IMP-6 `5b8a9ec` · Mở · TV3/T24. Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. | chờ |
| MT-16-02 | E25 | `start_date` · `end_date` | date | — | N | Kỳ nhóm | T23 IMP-6 `5b8a9ec` · Mở · TV3/T24. Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. | chờ |
| MT-16-03 | E25 | `join_code` | string | — | N | Hiện, nút sao chép | T23 IMP-6 `5b8a9ec` · Mở · TV3/T24. Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. | chờ |
| MT-16-04 | E25 | `portfolio_id` (sau join) | string | — | N | Điều hướng danh mục giấy | T23 IMP-6 `5b8a9ec` · Mở · TV3/T24. Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. | chờ |

### 2.17 SCR-V2-17 · Đặt lệnh giấy

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-17-01 | E26 | `side` · `quantity` | enum/decimal | cổ phần | N | Form lệnh | T23 796f4dc · PaperOrder.side/quantity | đã khớp |
| MT-17-02 | E26 | `status` | enum | — | N | `pending/filled/rejected` | T23 796f4dc · PaperOrder.status | đã khớp |
| MT-17-03 | E26 | `fill_session` · `fill_price` | date/decimal | tiền | Y | “Phiên khớp”, giá khớp | T23 796f4dc · PaperOrder.fill_session/fill_price | đã khớp |
| MT-17-04 | E26 | `reject_reason` | enum | — | Y | Lý do rejected (`invalid_lot_size`, `missing_prices`…) | T23 796f4dc · PaperOrder.reject_reason | đã khớp |
| MT-17-05 | E26 (lỗi) | `invalid_lot_size` | enum | — | N | Chặn gửi, gợi ý lô | T23 IMP-6 `5b8a9ec` · Mở · TV3/T24. Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. | chờ |

### 2.18 SCR-V2-18 · Bảng xếp hạng

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-18-01 | E27 | `items[].rank` · `.display_name` | int/string | — | N | Cột hạng, tên | T23 796f4dc · Leaderboard.items[].rank/display_name | đã khớp |
| MT-18-02 | E27 | `items[].twr` | decimal | % | Y | `+2,40%` hoặc `—` | T23 796f4dc · Leaderboard.items[].twr | đã khớp |
| MT-18-03 | E27 | `items[].mdd` | decimal | % | Y | `0,50%` | T23 796f4dc · Leaderboard.items[].mdd | đã khớp |
| MT-18-04 | E27 | `items[].trades` | int | lệnh | N | Số lệnh | T23 796f4dc · Leaderboard.items[].trades | đã khớp |

### 2.19 SCR-V2-19 · Báo cáo

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-19-01 | E28 | `period_kind` · `period_start` · `period_end` | enum/date | — | N | Chọn kỳ | T23 796f4dc · ReportJob.period_kind/period_start/period_end | đã khớp |
| MT-19-02 | E28 | `format` | enum | — | N | PDF/XLSX | T23 796f4dc · ReportJob.format | đã khớp |
| MT-19-03 | E28 | `include_ai_summary` | bool | — | N | Checkbox, mặc định false | T23 IMP-6 `5b8a9ec` · DO TV2 chốt có bằng chứng. createReport · mau/v2.json. Request ReportCreate.include_ai_summary có mặc định false và mẫu false. | đã khớp |
| MT-19-04 | E29 | `status` | enum | — | N | `queued/running/done/failed` | T23 796f4dc · ReportJob.status | đã khớp |
| MT-19-05 | E29 | `file_sha256` | string | — | Y | Hiện rút gọn `3f9a…`; null khi chưa có tệp | T23 796f4dc · ReportJob.file_sha256 (string hoặc null, tùy chọn; ví dụ null) | đã khớp |
| MT-19-06 | E29 | `file_size` | int | bytes | Y | `1,2 MB` | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. getReport → file_size nullable; mẫu queued là null. Ca tệp đã tạo còn cần số byte cụ thể khi kiểm UI. | đã khớp |
| MT-19-07 | E29 | `failure_reason` | string | — | Y | “Không tạo được báo cáo” + lý do | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. getReport → failure_reason nullable; mẫu queued là null. Ca failed còn cần lý do cụ thể khi kiểm UI. | đã khớp |

### 2.20 SCR-V2-20 · Thẻ “Tóm tắt AI”

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-20-01 | E30 | `headline` | string | — | N | Tiêu đề thẻ | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. createAiSummary → output.headline, mẫu 200. | đã khớp |
| MT-20-02 | E30 | `statements[].text` | string | — | N | Gạch đầu dòng | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. createAiSummary → output.statements[].text, mẫu 200. | đã khớp |
| MT-20-03 | E30 | `statements[].fact_ids[]` | array | — | N | Tooltip **dữ kiện dẫn** | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. createAiSummary → output.statements[].fact_ids[] trỏ nav, mẫu 200. | đã khớp |
| MT-20-04 | E30 | `facts[].id` · `.value` · `.unit` · `.source` · `.as_of` | object | — | N | Nội dung tooltip | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. createAiSummary → output.facts[] có id/value/unit/source/as_of, mẫu 200. | đã khớp |
| MT-20-05 | E30 | `data_gaps[].text` | string | — | Y | Mục “Dữ liệu còn thiếu” | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. createAiSummary → output.data_gaps[] có schema, mẫu 200 dùng mảng rỗng. Ca có nội dung chờ T34/V5. | đã khớp |
| MT-20-06 | E30 | `disclaimer` | string | — | N | Hiện **nguyên văn** `04` 3.5 (không rút gọn) | T23 796f4dc · AiSummary.disclaimer nguyên văn 04 3.5 | đã khớp |
| MT-20-07 | E30 | `cached` | bool | — | N | Ghi chú “đã có cho dữ liệu này” | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. createAiSummary → cached, schema và mẫu phản hồi ở mức hợp đồng. | đã khớp |
| MT-20-08 | E32 | `usage.used` · `usage.limit` · `usage.remaining` | int | lượt | N | “còn N/20 lượt hôm nay” | T23 796f4dc · AiUsage.remaining/limit | đã khớp |
| MT-20-09 | E30 | `is_simulated` | bool | — | N | Chip `[DM]` | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. createAiSummary → is_simulated, schema và mẫu phản hồi ở mức hợp đồng. | đã khớp |
| MT-20-10 | E30 (lỗi) | `429 ai_quota_exceeded` / `503 ai_unavailable` / `422 ai_output_rejected` | enum | — | N | 3 thông báo trung tính khác nhau | T23 796f4dc · error.code 422 ai_output_rejected, 429, 503, 403 assistant_disabled | đã khớp |
| MT-20-11 | E32 (POST feedback) | `rating` · `reason` | enum/string | — | Y | Nút 👍/👎 | T23 IMP-6 `5b8a9ec` · DO TV2 chốt có bằng chứng. POST /assistant/feedback · sendAiFeedback · mau/v2.json. Request AiFeedbackRequest có rating up/down và reason tùy chọn/null; mẫu up + lý do. E32 dùng nhánh POST cho phản hồi người dùng. | đã khớp |

### 2.21 SCR-V2-21 · Tab “Tin tức”

| ID | Endpoint | JSON path | Kiểu | Đơn vị | Nullable | Hiển thị | Nguồn | TT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MT-21-01 | E31 | `items[].title` · `.summary` | string | — | N | Tiêu đề, tóm tắt | T23 IMP-6 `5b8a9ec` · DO TV2 duyệt nguồn hợp đồng. getAiNews → items[].title/summary, mẫu 200. | đã khớp |
| MT-21-02 | E31 | `items[].symbols[]` | array | — | N | Chip mã | T23 IMP-6 `5b8a9ec` · Mở · TV3/T34-V5. T23 có mẫu getAiNews; TV3 xác nhận đặc tả/fixture T34-V5, TV1 rà lại dữ liệu hiển thị. | chờ |
| MT-21-03 | E31 | `items[].source` · `.source_url` · `.published_at` | string/date | — | Y | Nguồn, link `rel="noopener noreferrer"`, ngày | T23 IMP-6 `5b8a9ec` · Mở · TV3/T34-V5. T23 có mẫu getAiNews; TV3 xác nhận đặc tả/fixture T34-V5, TV1 rà lại dữ liệu hiển thị. | chờ |
| MT-21-04 | E31 | `items[].is_simulated` | bool | — | N | Chip `[DM]` | T23 IMP-6 `5b8a9ec` · Mở · TV3/T34-V5. T23 có mẫu getAiNews; TV3 xác nhận đặc tả/fixture T34-V5, TV1 rà lại dữ liệu hiển thị. | chờ |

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

| Mã | Dòng | Thiếu gì | Ảnh hưởng UI | DO phụ trách |
| --- | --- | --- | --- | --- |
| F7-01 | MT-03-07 | `Position` không có `exchange` | Cột **Sàn** ở chi tiết danh mục không có nguồn | TV2 |
| F7-02 | MT-03-18 | `Position` không có `settlement_date` (T+2) | Không hiển thị được ngày tiền/chứng khoán về | TV2 |
| F7-03 | MT-04-13/14 | **Method/path:** `GET /portfolios/{id}/allocation`; **query:** `dimension` enum chỉ `symbol/asset_type/sector` (thiếu `exchange`, `currency`); **JSON path:** `items[].key/label/value/weight`; **SHA:** `cacef6d` — ví dụ `getAllocation · dimension exchange` có nhưng query không gọi được | Không có tab phân bổ theo **sàn** và **tiền** | TV2 |
| F7-04 | MT-19-06/07 | `ReportJob` **không có** `file_size`, `failure_reason` (đã có `file_sha256` string|null) | Hiện dung lượng và lý do thất bại | TV2 |
| F7-05 | MT-20-01…07 | `AiSummary.output` ví dụ chỉ có `headline`; chưa có `statements/facts/data_gaps` | Thẻ tóm tắt có dẫn nguồn từng câu | TV2 · TV3 (T34/V5) |
| F7-06 | MT-21-01 | `AiNews.items[]` không có `summary` | Tab tin tức thiếu tóm tắt từng tin | TV2 |
| F7-07 | MT-16-* | T24 FX-6 thêm `paper_order_lot` nhưng vẫn **không có `timezone`/`close_time`** | Quy tắc “sau giờ đóng cửa”, phiên khớp | TV3 |
| F7-09 | MT-20-*, MT-21-* | FX-8 (facts pack + 40 ca) thuộc T34/V5 | Đánh giá AI | TV3 |
| F7-10 | MT-02-04 | `base_currency_locked` mới ở hợp đồng; runtime v1 chưa chặn | Hành vi thực tế khác hợp đồng | TV2 |

## 8. Đối chiếu theo T23-IMP-3 / T24-IMP-3 (IMP-6)

| Nguồn | SHA | Trạng thái | Nội dung đã xem |
| --- | --- | --- | --- |
| T23-IMP-3 | `afa70aabdd80c3c0b4309c508d3b8e14a5274a75` | bản T23-IMP-3 dùng để chốt | `openapi.yaml` 2.0.0 (68 ví dụ), `mau/v2.json`, `fx-map.md` |
| T24-IMP-3 | `52f90f02b0f536a9b25aac1990217f2888685570` | bản T24-IMP-3 dùng để chốt | fixture FX-1…FX-7, `answers_v2.json`, `fx3_nav_fx.json`, `calendar_primary_cases` |

**Đã chốt bằng nguồn T23-IMP-3 (62 dòng `đã khớp`, 1 dòng `khớp sơ bộ`):**

| Hạng mục | Bằng chứng trên `afa70aa` |
| --- | --- |
| `holdings.cash` | Schema mô tả: kế thừa v1, luôn chuỗi Decimal; **đa tiền tệ không phải tổng**; số dư 0 vẫn `"0.00"`. 4 ví dụ: USD rỗng, USD có giao dịch, đa tiền tệ, thiếu FX |
| Thiếu FX | `getHoldings · thiếu FX`: `cash_total_base=null`, `amount_base=null`, `data_status=missing_fx`, `missing_fx[]`; khớp quyết định DO TV2 (“—”) |
| Dashboard | `Valuation` có `cash_by_currency`, `cash_total_base`, `missing_fx`, `unrealized_*_gain_base` (MT-04-04/05 giữ E5) |
| Khóa tiền cơ sở | `updatePortfolio` 422 `base_currency_locked` trong hợp đồng (runtime v1 mới sửa tên/mô tả) |
| Watchlist | 422 `watchlist_limit_reached` (10 danh sách), `watchlist_symbol_limit_reached` (100 mã) |
| AI | `AiSummary.disclaimer` **nguyên văn** 04 §3.5; `AiUsage` 20/19; 422 `ai_output_rejected`, 429, 503, 403 `assistant_disabled`; `PATCH /profile` bật/tắt |
| Chỉ số, cảnh báo, xếp hạng | `BenchmarkAnalytics` (beta/alpha/TE/IR/excess/twr/series/converted_currency); `AlertRule.enabled`, `AlertEvent.delivery`; `Leaderboard.items[]` |
| Risk thiếu dữ liệu | `getRisk · thiếu dữ liệu`: `data_status=no_data`, `no_transactions`; MDD/cash_weight null kèm lý do |

**Còn mở:** xem mục 7 (F7-01…F7-10). IMP-7 đã chốt thêm các dòng có nguồn T23-IMP-3 cho ví dụ VND
(`createPortfolio` VND, `getValuation`/`getHoldings` đa tiền tệ), ví dụ FX (`listFxRates`, `listFeeSchedules`),
position (`currency`, `fx_rate`, `market_value_base`, `unrealized_*_gain_base`), alert rule, notification,
benchmark, report job; leaderboard đã khớp từ IMP-6.

**Số dòng sau IMP-8:** 145 dòng — `đã khớp` **63**, `khớp sơ bộ` **0**, `chờ` **50**, `v1` 28, `sửa` 3.
Đối chiếu dùng SHA tham chiếu T23 `afa70aa`; danh sách 51 dòng chờ ở mục 9 và tệp `kiem-tra/danh-sach-dong-cho.md`.

## 9. Danh sách dòng chờ

Danh sách đầy đủ 50 dòng còn `chờ` (ID, màn hình, operation, JSON path, kiểu/đơn vị/nullable, nguồn cần,
ảnh hưởng UI, DO, điều kiện chặn): [`kiem-tra/danh-sach-dong-cho.md`](kiem-tra/danh-sach-dong-cho.md).

Ưu tiên đã rà ở IMP-7: ví dụ VND (`createPortfolio`, `getValuation/getHoldings` đa tiền tệ), ví dụ FX
(`listFxRates`, `listFeeSchedules`), leaderboard (đã khớp ở IMP-6). Còn chặn: FX-6 giờ/múi giờ (F7-07),
`Position.exchange` (F7-01), allocation theo sàn/tiền (F7-03), `ReportJob` thiếu trường (F7-04),
`AiSummary.output` (F7-05).

## 10. Quyết định phạm vi hiện hành · DO TV2 v1.0

F7-03 đạt cách biểu diễn planned trong hợp đồng. Runtime v1 trả 422 validation_error/invalid_choice cho hai dimension. Hai ví dụ còn điểm dữ liệu cần sửa hoặc xác nhận trước khi coi là fixture chuẩn. 15 dòng nguồn mới được duyệt ở mức hợp đồng. 7/15 dòng T23 còn chờ trước đây có đủ bằng chứng để chốt nguồn. 8 dòng tiếp tục xử lý ở T23. 10 dòng T24 và 3 dòng T34/V5 giữ mở. Chưa thay đổi commit ứng viên.

| Mã | Quyết định | Căn cứ và điều kiện đóng |
|---|---|---|
| MT-01-03 | DO TV2 chốt có bằng chứng | listPortfolios · mau/danh-muc.json. items[].base_currency có trong PortfolioList và ví dụ listPortfolios thực tế, giá trị USD. |
| MT-01-04 | Tiếp tục T23 · TV2 | Portfolio.kind có schema tùy chọn, mẫu danh sách hiện không có kind. TV2 bổ sung mẫu real/paper và thống nhất UI khi thiếu kind. |
| MT-03-07 | DO TV2 duyệt nguồn hợp đồng | getHoldings → positions[].exchange; mẫu đa tiền XNYS. Rà riêng sàn của mẫu FX-1 VND, hiện vẫn XNYS. |
| MT-03-18 | DO TV2 duyệt nguồn hợp đồng | getHoldings → positions[].settlement_date; mẫu 2026-10-19. Ví dụ có trường, lịch tính thực tế cần kiểm theo phạm vi triển khai. |
| MT-04-13 | DO TV2 duyệt nguồn hợp đồng planned | getAllocation · dimension exchange; tham_so.dimension=exchange. Draft v2 planned; v1 trả 422. Mẫu dùng items[].key=DEMO; TV2 cần xác nhận mã nhóm sàn trước khi dùng làm fixture. |
| MT-04-14 | DO TV2 duyệt nguồn hợp đồng planned | getAllocation · dimension currency; tham_so.dimension=currency. Draft v2 planned; v1 trả 422. Mẫu có NAV 1097.00 USD và item 12827000 mang nhãn VND, weight 100% cùng cash 67.18%; TV2 cần mẫu nhất quán theo một đơn vị và tổng. |
| MT-05-06 | Mở · TV3/T24 | Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. |
| MT-05-07 | Mở · TV3/T24 | Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. |
| MT-06-04 | Tiếp tục T23 · TV2 | T23 listAssets có exchange và MIC. TV2/TV1 chốt nguồn ô chọn sàn và ánh xạ asset_id/symbol vào request tạo giao dịch trước khi đóng. |
| MT-06-09 | Tiếp tục T23 · TV2 | TransactionCreate có fx_rate nhưng thiếu bộ fx_from/fx_to. TV2 trình Leader chốt cấu trúc đổi tiền cùng TV3 trước khi sửa schema. |
| MT-06-10 | Tiếp tục T23 · TV2 | Chưa có mẫu chứng minh shortfall và currency trong lỗi insufficient_cash. TV2 chốt chi tiết lỗi cùng TV1. |
| MT-08-02 | Mở · TV3/T24 | Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. |
| MT-08-03 | Mở · TV3/T24 | Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. |
| MT-08-06 | Mở · TV3/T24 | Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. |
| MT-09-01 | Tiếp tục T23 · TV2 | ImportBatch thiếu created_at/file_name. TV2 chốt bổ sung metadata hoặc xin Leader duyệt đổi trường hiển thị. |
| MT-09-02 | DO TV2 chốt có bằng chứng | listImports · mau/v2.json. ImportBatchList → ImportBatch.status; mẫu preview có status. |
| MT-09-03 | DO TV2 chốt có bằng chứng | listImports · mau/v2.json. ImportBatch có rows_ok/rows_error; mẫu lần lượt 25/5. |
| MT-10-01 | DO TV2 chốt có bằng chứng | GET /watchlists · listWatchlists · mau/v2.json. WatchlistList.items[] có id/name. Dùng GET cho danh sách, POST cho thao tác tạo. |
| MT-11-01 | Tiếp tục T23 · TV2 | Mẫu screener có symbol, thiếu name; schema items là object chung. TV2 bổ sung schema item và mẫu có name. |
| MT-11-02 | Tiếp tục T23 · TV2 | Mẫu screener có exchange/asset_type/sector nhưng schema item chưa khai báo kiểu/nullable. TV2 bổ sung schema tương ứng. |
| MT-11-03 | Tiếp tục T23 · TV2 | Mẫu screener dùng close/change_pct. TV2/TV1 thống nhất tên trường và mapping trước khi đóng. |
| MT-11-04 | DO TV2 chốt có bằng chứng | screenAssets · mau/v2.json. ScreenerResult bắt buộc page/page_size/total; mẫu 1/20/1. |
| MT-15-01 | DO TV2 duyệt nguồn hợp đồng | listNotifications → unread_count=1 trong mẫu. |
| MT-16-01 | Mở · TV3/T24 | Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. |
| MT-16-02 | Mở · TV3/T24 | Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. |
| MT-16-03 | Mở · TV3/T24 | Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. |
| MT-16-04 | Mở · TV3/T24 | Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. |
| MT-17-05 | Mở · TV3/T24 | Đối chiếu fixture T24 IMP-4 1117aa6 đã ghim; FX-6 rà delta cutoff ở IMP-5 86d91de. TV3 xác nhận ngữ nghĩa; TV1 cập nhật nguồn UI sau đối chiếu. |
| MT-19-03 | DO TV2 chốt có bằng chứng | createReport · mau/v2.json. Request ReportCreate.include_ai_summary có mặc định false và mẫu false. |
| MT-19-06 | DO TV2 duyệt nguồn hợp đồng | getReport → file_size nullable; mẫu queued là null. Ca tệp đã tạo còn cần số byte cụ thể khi kiểm UI. |
| MT-19-07 | DO TV2 duyệt nguồn hợp đồng | getReport → failure_reason nullable; mẫu queued là null. Ca failed còn cần lý do cụ thể khi kiểm UI. |
| MT-20-01 | DO TV2 duyệt nguồn hợp đồng | createAiSummary → output.headline, mẫu 200. |
| MT-20-02 | DO TV2 duyệt nguồn hợp đồng | createAiSummary → output.statements[].text, mẫu 200. |
| MT-20-03 | DO TV2 duyệt nguồn hợp đồng | createAiSummary → output.statements[].fact_ids[] trỏ nav, mẫu 200. |
| MT-20-04 | DO TV2 duyệt nguồn hợp đồng | createAiSummary → output.facts[] có id/value/unit/source/as_of, mẫu 200. |
| MT-20-05 | DO TV2 duyệt nguồn hợp đồng | createAiSummary → output.data_gaps[] có schema, mẫu 200 dùng mảng rỗng. Ca có nội dung chờ T34/V5. |
| MT-20-07 | DO TV2 duyệt nguồn hợp đồng | createAiSummary → cached, schema và mẫu phản hồi ở mức hợp đồng. |
| MT-20-09 | DO TV2 duyệt nguồn hợp đồng | createAiSummary → is_simulated, schema và mẫu phản hồi ở mức hợp đồng. |
| MT-20-11 | DO TV2 chốt có bằng chứng | POST /assistant/feedback · sendAiFeedback · mau/v2.json. Request AiFeedbackRequest có rating up/down và reason tùy chọn/null; mẫu up + lý do. E32 dùng nhánh POST cho phản hồi người dùng. |
| MT-21-01 | DO TV2 duyệt nguồn hợp đồng | getAiNews → items[].title/summary, mẫu 200. |
| MT-21-02 | Mở · TV3/T34-V5 | T23 có mẫu getAiNews; TV3 xác nhận đặc tả/fixture T34-V5, TV1 rà lại dữ liệu hiển thị. |
| MT-21-03 | Mở · TV3/T34-V5 | T23 có mẫu getAiNews; TV3 xác nhận đặc tả/fixture T34-V5, TV1 rà lại dữ liệu hiển thị. |
| MT-21-04 | Mở · TV3/T34-V5 | T23 có mẫu getAiNews; TV3 xác nhận đặc tả/fixture T34-V5, TV1 rà lại dữ liệu hiển thị. |
