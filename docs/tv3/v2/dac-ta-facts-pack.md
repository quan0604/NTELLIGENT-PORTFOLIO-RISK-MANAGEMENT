# T34 · Gói dữ kiện cho trợ lý AI

Backend dựng gói trên đúng danh mục và cùng `as_of`, `period` với API. Gói công bố `facts_version`, nhãn danh mục trung tính, tiền cơ sở, kỳ, ngày chốt, cờ mô phỏng, tối đa 60 dữ kiện và 30 mã xếp theo tỷ trọng. Sắp thứ tự dữ kiện ổn định theo mã dữ kiện, chuẩn hóa JSON UTF-8 và băm SHA-256. Giới hạn số mã phải thể hiện rõ số mã được giữ nếu danh mục dài hơn.

Dữ kiện mang `id`, nhãn, giá trị, đơn vị và trạng thái. Giá trị thiếu đi với null và lý do từ API. Nguồn tin chỉ bổ sung tình trạng và ngày công bố của tin được dẫn. Dữ kiện số phải giữ chính xác chuỗi đã làm tròn của API. Gói và văn bản gửi nhà cung cấp chỉ chứa nhãn trung tính, mã niêm yết và dữ kiện được duyệt.

## Mẫu FX-3, D2

```json
{
  "facts_version": "1",
  "portfolio_label": "Danh mục A",
  "base_currency": "VND",
  "as_of": "2026-11-03",
  "period": "ALL",
  "facts": [
    {"id": "benchmark_excess", "label": "Chênh lệch chỉ số", "value": null, "unit": "percent_point", "status": "insufficient_data", "reason": "insufficient_observations"},
    {"id": "cash_total_base", "label": "Tiền mặt quy đổi", "value": "129500000", "unit": "VND", "status": "ok"},
    {"id": "fx_gain", "label": "Lãi tỷ giá chưa thực hiện", "value": "5000000", "unit": "VND", "status": "ok"},
    {"id": "missing_prices", "label": "Phiên thiếu giá", "value": "0", "unit": "count", "status": "ok", "detail": []},
    {"id": "nav", "label": "Giá trị tài sản ròng", "value": "271950000", "unit": "VND", "status": "ok"},
    {"id": "top_weight", "label": "Tỷ trọng lớn nhất", "value": "52.38", "unit": "percent", "symbol": "XYZ", "status": "ok"},
    {"id": "twr_period", "label": "TWR của kỳ", "value": "7.07", "unit": "percent", "status": "ok"}
  ],
  "holdings_symbols": ["XYZ"],
  "is_simulated": true
}
```

Định giá thật trên fixture D2 xác nhận NAV 271.950.000, tiền mặt quy đổi 129.500.000, TWR 7,07%, lãi giá 12.950.000 và lãi FX vị thế 2.500.000. Gói mẫu dùng 5.000.000 lãi FX từ hai khoản 2.500.000 trong phép tính độc lập FX-3. Runtime thiếu `cash_fx_gain_base`, nên cần giải quyết CA-T24-01 trước khi coi dữ kiện tổng FX là khớp API. Gói runtime đang đẩy số thiếu vào `data_gaps`, thiếu các khóa phiên bản/nhãn/tiền/kỳ và thiếu dữ kiện benchmark, lãi FX, giá thiếu, danh sách mã nắm giữ. Phần phân bổ lấy ba mục đầu. Đây là các mục cần tái kiểm tại V3S4b.

## Kiểm lại facts pack V3S4a · 05/12/2026

Trên FX-3 D2, `test_tv3_t34_current_fx3_facts_match_shared_api` đạt các trường NAV `271.950.000`, unrealized P&L `17.950.000` và TWR `7,07%`. Facts pack runtime có 10 fact và data gaps cho volatility/Sharpe. Giá trị `cash` hiện là `0 VND`; pack chưa có `cash_total_base` hoặc `cash_fx_gain_base`, trong khi đối chiếu tiền quy đổi là `129.500.000 VND` và lãi FX tiền mặt là `2.500.000 VND`.

PR #57 V2S-C (head `603bd68ddf87b40f6fccc3c9ac27766a000721bc`) chứa thay đổi `cash_fx_gain_base` nhưng vẫn open và chưa vào `main`. Cần Leader chốt phụ thuộc; TV2 rà `backend/app/services/assistant.py` cùng service/schema valuation để facts pack bám contract đã chốt. Dữ kiện runtime: [fx3-facts-runtime.json](nghiem-thu/v3s4a-2026-12-05/fx3-facts-runtime.json). Kết quả PASS ba trường không đồng nghĩa toàn bộ facts pack đã nghiệm thu.
