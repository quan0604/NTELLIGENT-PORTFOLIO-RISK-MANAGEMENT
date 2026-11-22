# Ca thiếu dữ liệu T22-MD-01 · đối chiếu wireframe

**Mục đích.** Chứng minh quy ước “—” (chưa có số liệu) khác `0` (giá trị thật) và nhãn “Dữ liệu mô phỏng”
được mô tả nhất quán giữa hợp đồng API, ma trận trường và wireframe.

**Đầu vào.** `ca-thieu-du-lieu-risk.json` (trường `input`) — trích từ bộ ví dụ hợp đồng v1
`docs/hop-dong/mau/rui-ro.json`, ca *“Thiếu một giá làm data_status là missing_prices”*.
Ví dụ JSON v2 của T23 **chưa bàn giao**, nên ca này tạm dùng bản v1 tương đương; khi T23 giao sẽ thay `input`
bằng ví dụ v2 cùng tình huống, giữ nguyên `expected_ui`.

**Trạng thái mong đợi trên wireframe SCR-V2-05 (Rủi ro).**

| Ô | Dữ liệu API | Hiển thị |
| --- | --- | --- |
| MDD | `value=null`, `status=missing_prices`, `reason=missing_prices` | **“—”** + “Thiếu giá đóng cửa để tính kết quả” |
| Volatility | `16.29`, `status=ok`, `observations=20` | `16,29%`, phụ chú 20 quan sát |
| Tỷ trọng tiền mặt | `0.00`, `status=ok` | `0,00%` — **không** phải “—” |
| Banner thiếu giá | `missing_prices[{symbol:AAA,date:2026-11-02}]`, total 1 | “Thiếu giá đóng cửa tại 1 cặp mã và phiên”, mở rộng thấy `AAA · 2026-11-02` |
| Ngày chốt | `as_of=2026-11-12` | Ghi cạnh mọi số liệu |
| Nhãn mô phỏng | `is_simulated=true` | Chip **“Dữ liệu mô phỏng”** |
| Nguồn giá | `price_source=fixture` | “Bộ dữ liệu mẫu” |

**Ánh xạ ma trận trường.** `MT-05-03` (MDD), `MT-05-01` (Volatility), `MT-05-04` (tập trung vốn),
`MT-05-08` (thiếu tỷ giá — ca này chưa có), `MT-03-19` (danh sách thiếu giá), `MT-04-15` (nhãn mô phỏng).

**Cách tái hiện (khi có API).**

```powershell
# 1) Lấy phản hồi risk của danh mục có giá thiếu
curl.exe -sk "https://localhost:8444/api/v1/portfolios/<id>/risk?period=1M&as_of=2026-11-12" -o risk.json
# 2) So khớp các khẳng định trong ca
python docs/tv1/v2/kiem-tra/check_t22.py --case-json-only
```

`check_t22.py` kiểm cấu trúc ca (JSON hợp lệ, `data_status=missing_prices`, `max_drawdown.value=null`,
`missing_prices_total ≥ 1`, `cash_weight.status=ok`) và sự có mặt của các nhãn tương ứng trong wireframe.
