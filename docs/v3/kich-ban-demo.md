# Kịch bản demo màn hình Thị trường (khoảng 8 phút)

Áp dụng cho stack v3 `iprm-v3` trên `https://localhost:9443`. Mọi giá, chỉ số, lịch và tin trong bản demo là dữ liệu mô phỏng; nói rõ điều đó ở phút đầu.

Mọi lệnh dưới đây chạy trong `deploy/`, dùng cùng một bộ tệp compose (`compose.yaml`, `compose.mail.yaml`, `compose.v3.yaml`). Thay `<ngày-phiên>` và `<ngưỡng>` theo mục "Chuẩn bị đánh giá cảnh báo".

## Chuẩn bị, làm ngay trước giờ demo

1. Bảo đảm stack đang chạy đúng bản đã kiểm:

   ```text
   docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml up -d --build --wait
   ```

2. Nạp lịch sử giá. Chạy lại không đổi gì:

   ```text
   docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml exec -T backend python -m app.cli seed-market-history
   ```

3. Nạp lịch kinh tế **ngay trước khi bắt đầu** (giờ công bố tính từ lúc chạy lệnh):

   ```text
   docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml exec -T backend python -m app.cli seed-economic-events
   ```

   Sự kiện "Đơn xin trợ cấp thất nghiệp lần đầu" công bố sau 3 phút, nên đến phút 5–6 đã có số thực tế. Lúc đầu nhãn "Sắp công bố" nằm ở dòng này. Khi dòng này công bố, nhãn chuyển sang "PMI sản xuất Việt Nam" (sau 90 phút).

4. Mở `https://localhost:9443`, đăng nhập bằng tài khoản demo của chủ dự án (không ghi trong tài liệu này), rồi chọn danh mục **"Danh mục VN mẫu 2026"**.

## Chuẩn bị đánh giá cảnh báo

Đánh giá cảnh báo chỉ có kết quả khi `--as-of` trùng một phiên có giá MSA. Ngày hôm nay thường không có giá, nên **không** chạy `evaluate-alerts` không có `--as-of`.

1. Tìm id của MSA: mở `https://localhost:9443/api/v1/assets?q=MSA` trong trình duyệt đã đăng nhập.
2. Lấy phiên giá mới nhất của MSA: mở `https://localhost:9443/api/v1/assets/<id-MSA>/summary`, đọc `last_date`. Đây là `<ngày-phiên>`, định dạng `YYYY-MM-DD`.
3. Đọc RSI của phiên đó: mở `https://localhost:9443/api/v1/assets/<id-MSA>/technicals?interval=day`, tìm mục có `key` là `rsi14` (nhãn "RSI (14)"), đọc `value`.
4. Chọn ngưỡng cách RSI đủ xa để kết quả không phụ thuộc làm tròn. Ví dụ RSI là 58 thì đặt ngưỡng **50** cho "RSI vượt mức" để quy tắc kích hoạt. Ngưỡng 70 sẽ không kích hoạt ở phiên đó. Ghi lại `<ngưỡng>`.

Lệnh đánh giá, chạy sau khi đã tạo quy tắc RSI ở phút 7–8:

```text
docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml exec -T backend python -m app.cli evaluate-alerts --as-of <ngày-phiên>
```

Đánh giá có khóa theo quy tắc và phiên. Chạy lại cùng phiên sẽ không báo thêm. Nếu cần lặp lại trong buổi, tạo quy tắc mới hoặc dùng phiên khác có giá MSA.

## Kịch bản

| Phút | Làm | Nói |
|---|---|---|
| 0–1 | Thị trường → MSA | Một mã, một màn hình. Giá, chỉ số và lịch đều là dữ liệu mô phỏng. |
| 1–2 | Bấm `1T`, rồi `1N`; bật `MA20`; rê chuột trên nến | Mỗi nến cho biết mở, cao, thấp, đóng của phiên đó. |
| 2–3 | Chỉ dấu mua trên biểu đồ và đường `Giá vốn` nét đứt | Biểu đồ cho thấy đã mua ở đâu và giá vốn bình quân. Đây là điểm khác so với một biểu đồ xem giá thông thường. |
| 3–4 | Tab Kỹ thuật: `Ngày`, rồi `Tuần` | Ba đồng hồ và 14 chỉ báo bỏ phiếu. Hệ thống chỉ mô tả diễn biến giá, không khuyên mua hay bán. |
| 4–5 | Tab Mùa vụ: tắt bật từng năm | So ba năm gần nhất để xem tháng nào thường tăng. Bảng dưới cho thấy từng tháng T1–T12. |
| 5–6 | Tab Lịch KT | Dòng "Đơn xin trợ cấp" đã công bố: số thực tế 218 so với dự báo 225, hiện "▼ thấp hơn dự báo". Dòng vừa công bố được tô nổi trong 10 phút. Nhãn "Sắp công bố" nằm ở dòng chưa công bố đầu tiên. Số thực tế chỉ hiện sau giờ công bố. |
| 6–7 | Thử trước khi mua: 100 MSA, bấm `Xem thử` | Bảng cho thấy tỷ trọng mã, tỷ trọng ngành, tiền mặt và độ biến động trước và sau lệnh. Không có gì được ghi vào sổ. Có thể thử bán một mã chưa nắm để thấy thông báo không đủ số lượng. |
| 7–8 | Cảnh báo: tạo "RSI vượt mức", mã MSA, mức `<ngưỡng>`; bấm Lưu; rồi chạy `evaluate-alerts --as-of <ngày-phiên>` | Quy tắc hiện trong danh sách với mức RSI đã đặt. Khi đánh giá xong, chuông hiện thông báo tiếng Việt, nêu RSI của MSA và mức đã vượt. |

## Phương án dự phòng

- Nếu chuông không đổi: kiểm `--as-of` có trùng `<ngày-phiên>` không, và `<ngưỡng>` có thấp hơn RSI của phiên đó không. Chạy lại lệnh đánh giá đúng phiên.
- Nếu trang Thị trường không tải: bản v2 vẫn chạy ở `https://localhost:8443`. Bản này không có màn hình Thị trường.
- Nếu hết thời gian: bỏ phút 4–5 (Mùa vụ) trước, rồi đến phút 2–3. Giữ phút 5–6 và 7–8 vì đó là phần cho thấy dữ liệu theo giờ và cảnh báo.
