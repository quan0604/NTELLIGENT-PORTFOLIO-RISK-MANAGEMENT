# TV1-B3 · bản nháp chưa sẵn sàng QA

- Nền `origin/main`: `f0fc70e9972fc8955db34ed23c06124f2649a79d`.
- Mới nối chuông thông báo: danh sách, số chưa đọc và đánh dấu đã đọc qua API, dùng phiên và CSRF của shell. Chưa có kiểm thử hành vi riêng hoặc bằng chứng trình duyệt cho phần này.
- Chưa triển khai nhóm giấy, lệnh giấy, bảng xếp hạng, quy tắc cảnh báo và lịch sử. Chưa có bằng chứng FX-6 hoặc FX-7, chưa sẵn sàng QA độc lập hay merge.
- `npm ci`, `npm test` (315/315 test hiện có), `npm run build`, `npm run build:v2`, `npm run check:offline`, `npm run test:e2e:typecheck` đã chạy đạt. Danh sách Playwright có 14 ca v1 và 32 ca v2; **chưa chạy** các ca này trên stack B3. Chưa có ca B3.
- FX-6: hồ sơ T39 yêu cầu nạp giá ABC/XSTC 10.000 cho phiên trước 02/11/2026; thiếu giá này A1 trả `missing_reference_price` và A3 có thể trả `insufficient_quantity`. Chưa nạp hay chạy fixture ở nhánh này.
- Cần stack HTTPS riêng, tài khoản thử nghiệm riêng và chứng cứ UI/API đối chiếu fixture; không dùng kết quả test thành phần làm bằng chứng stack thật.
