# 37 · T23-QAC-5 · Tái kiểm CI trên head mới của PR #38

**Giao QA_TESTER TV1.** DO TV2 tiếp nhận verdict và trình Leader quyết định phạm vi bổ sung.

Theo báo cáo IMPLEMENT, PR #38 có head 0507b795dd2947d26c980c3372feb3697c4df530. Run 45396477635 success với backend 1108 passed, frontend PASS, FX-0 demo-flow 67/67. Hồ sơ tại C:/workspace/iprm-ci2-evidence/T23-CI-2-QA-HANDOFF.md.

1. Xác minh head/tree của PR, base SHA thực tế, liên kết run với head PR và base nếu workflow dùng merge ref. Kiểm conclusion và log của ba job 138453507490, 138453507174, 138456474396. Ghi verdict T23-04/08 riêng và giữ lịch sử theo từng SHA.
2. Rà diff từ 9c0d3ac qua cb99715 đến 0507b79. Với TwelveData, kiểm biên độ sâu, dấu ngoặc trong chuỗi có escape và invalid_json không retry. Với deploy/demo-flow.ps1, xác minh điều kiện bật bỏ kiểm chứng chỉ, đích HTTPS thực tế và dữ liệu gửi đi. Xác định liệu cấu hình có giới hạn vào đích thử nghiệm dùng chứng chỉ tự ký hay có thể áp dụng cho URL khác. Ghi phát hiện từ diff và kiểm thử.
3. Commit deploy/demo-flow.ps1 nằm ngoài phạm vi một tệp của đề nghị duyệt ở hồ sơ 36. DO TV2 cần xác nhận có phê duyệt bổ sung trước khi nghiệm thu. QA có thể tái kiểm CI ngay và ghi riêng phát hiện về phạm vi.
4. Ghi rõ bằng chứng QAC-4 nào có thể dùng lại trên head mới theo diff. Đối chiếu bộ SHA T22/T23/T24 với DO liên quan. Bàn giao URL PR/run, SHA/tree, kết quả từng mục, phát hiện và manifest chứng cứ. Cổng V1 chờ xử lý phạm vi và các điều kiện liên task. Giữ PR #38 mở trong lượt QA.
