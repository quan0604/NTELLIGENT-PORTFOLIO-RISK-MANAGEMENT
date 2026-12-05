# V3S2B · Chuỗi giá chỉ số mô phỏng

Nền kiểm `60343686d43a4b484e78bc46a4ff409c8a407334`, PostgreSQL 17, migration `0009_reports_ai`.

## Tái hiện trên bản gốc

Trên DB rỗng, `seed-markets` tạo 3 chỉ số với 0 dòng giá. Đường chạy gói demo nạp danh mục mã và CSV giá v1 trước bước `seed-demo-v2`. Nếu bỏ qua danh mục mã, `seed-demo-v2` dừng với lỗi thiếu AAPL. Đã chạy đủ các bước trên DB sạch và đăng nhập qua FastAPI. Tại ngày 23/10/2026, hai danh mục v2 hiện có trả HTTP 200 với `status=insufficient_data` và 0 cặp cho mỗi chỉ số.

## Dữ liệu và cách trình diễn

- `seed-markets` nạp từ 24/10/2024 đến 23/10/2026. Mỗi mã VNINDEX, VN30 và SPX có 501 giá. Nguồn `fixture`, cờ `is_simulated=true`. VNINDEX và VN30 dùng lịch XSTC mô phỏng. SPX dùng lịch XNYS từ bộ lịch backend đang ghim. Lịch nhập CSV v1 và các mốc giá FX-0 giữ nguyên. Seed chỉ điền ô giá chưa có.
- `seed-demo-v2` thêm **Danh mục so sánh chỉ số mẫu 2026** và dữ liệu MSA, USD/VND trong kỳ minh họa. Hai danh mục mẫu cũ được giữ nguyên sổ giao dịch.
- TV1 mở danh mục so sánh mới, ngày chốt **23/10/2026**, kỳ **1M**. API `/api/v1/portfolios/{id}/benchmark` trả HTTP 200, `status=ok`, 24 cặp ngày cho từng chỉ số. SPX có `converted_currency=USD`.
- Sau hai lượt seed trên cùng DB, JSON đối chiếu API giống từng byte. Lượt hai thêm 0 giá chỉ số, 0 danh mục so sánh. Ba mã chỉ số xuất hiện ở danh sách benchmark và vắng trong danh sách mã giao dịch.

## Kiểm tra lặp lại

Dùng luồng seed của gói demo và chạy `uv run --locked pytest -q tests/test_tv3_v3s2b_benchmark_demo.py` từ thư mục backend. Ca kiểm so toàn bộ 20 giá FX-0 trước và sau seed, mốc giá mặc định của dữ liệu demo, khóa danh mục và số giao dịch, nhãn mô phỏng, số phiên và kết quả API.
