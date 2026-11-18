# Bản sao fixture T03 cho kiểm tra hợp đồng T14

Đây là bản sao chỉ đọc của các fixture trong `backend/tests/fixtures/` tại `tv3/t03-quy-uoc-tinh` @ `4cd79cc95c047852becad2f81d4dfc88e9384fcb`. Tệp được chép nguyên văn (đã kiểm `cmp`), không sửa.

Dùng bởi [tinh_lai_rui_ro_t03.py](../tinh_lai_rui_ro_t03.py) và [kiem_tra_rui_ro_t14.py](../kiem_tra_rui_ro_t14.py). Khi TV3 đổi fixture gốc, chép lại từ commit mới và ghi SHA ở đây.

| Tệp | Dùng cho ví dụ trong `mau/rui-ro.json` |
|---|---|
| `risk_sharpe_nonzero_mean_20.json` | Volatility 12,22%, Sharpe 5,16, MDD 0,50% (đủ mẫu, chỉ số ok) |
| `risk_metrics_missing_gap_20_positive_variance.json` | Thiếu một giá, Volatility 16,29%, Sharpe 0,00 |
| `risk_metrics_missing_gap_20.json` | Phương sai bằng 0 với đủ 20 quan sát (Volatility 0,00 ok, Sharpe undefined) |
| `pearson_nonunit_correlation_20.json` | Hệ số 0,80 (20 cặp) |
| `pearson_missing_gap_19.json` | Cặp 19 quan sát, insufficient_observations |
| `pearson_missing_gap_20_stationary.json` | Cặp đứng yên đủ 20 quan sát, zero_variance |
| `pearson_missing_gap_20_positive_variance.json` | Cặp đủ 20 quan sát, hệ số 1,00 |
| `max_drawdown.json` | MDD 25,00% (100 → 120 → 90) |
| `period_boundary_recapitalization.json` | NAV bằng 0 sau khi rút hết; kỳ bắc qua cấp vốn lại (no_nav_baseline) |
| `twr_flat_price.json` | Giá đứng yên kèm nạp/rút, TWR 0,00% (tham chiếu T11) |
| `missing_close.json` | Thiếu giá mã đang nắm ngày 15/10, as_of giữ 15/10 (T14 F-02 trường hợp 4); missing_prices gồm DEMO 13/10 (ô tương quan) và 15/10 |
| `allocation_three_asset_types_missing_sector.json` | Nhiều mã thuộc nhiều ngành, 16/10, NAV 1.060; giá 13–15/10 là giả định (bằng giá mua), ghi trong ví dụ |
