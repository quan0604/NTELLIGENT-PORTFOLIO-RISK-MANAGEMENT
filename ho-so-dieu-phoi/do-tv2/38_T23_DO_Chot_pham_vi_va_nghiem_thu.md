# 38 · T23-DO · Chốt phạm vi và chuẩn bị nghiệm thu T23

Giao DO TV2. Đầu vào gồm PR #38 head 0507b795dd2947d26c980c3372feb3697c4df530, CI run 45396477635 và phiếu T23-QAC-5 của TV1. Theo bàn giao IMPLEMENT, CI xanh 3/3. Verdict QA trên head mới còn chờ.

1. Trình Leader/Chủ dự án phạm vi bổ sung của commit 0507b79 trong deploy/demo-flow.ps1. Dùng kết quả rà QA để ghi điều kiện bật bỏ kiểm chứng chỉ, đích HTTPS được phép và hành vi mặc định. Xin xác nhận chấp thuận trên đúng SHA nếu ngoại lệ được giới hạn trong môi trường demo/CI. Nếu phạm vi rộng hơn, lập phiếu IMPLEMENT thu hẹp và lấy lại CI/QA trên SHA mới sau khi được ủy quyền.
2. Nhận verdict độc lập T23-04/08 từ TV1, xác nhận head/tree, base, run 3/3 và demo-flow 67/67. Rà T23-02/07 với ma trận T22 chính thức, chốt bộ SHA T22/T23/T24 với các DO liên quan. Ghi từng phát hiện hoặc quyết định còn mở và ảnh hưởng tới V1.
3. Soạn thân PR và biên bản nghiệm thu cho đúng head, kèm verdict, manifest, quyết định phạm vi và trạng thái phụ thuộc. Báo Leader ở dạng nháp. Nếu thiếu verdict, phê duyệt hoặc đầu vào bắt buộc thì ghi rõ điều kiện còn thiếu. Giữ PR #38 mở trong lượt này. Merge commit thuộc người được ủy quyền sau khi đủ điều kiện.
