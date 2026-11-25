# 34 · T23-CI-1 · Lấy CI/FX-0 đúng SHA T23

**Giao agent IMPLEMENT TV2.** DO TV2 tiếp nhận. QA_TESTER TV1 tái kiểm T23-04/08 trên bằng chứng CI. Theo cập nhật QA gần nhất, T22-IMP-13 tại 4d5b8ed PASS kỹ thuật local, nhưng T22-QAC-1 vẫn BLOCKED vì thiếu ref origin và CI T23. Việc công bố ref T22 thuộc DO TV1.

- Nhánh T23 là `tv2/t23-kien-truc-api-ci-v2`. Head đóng băng `9c0d3acfb5f0357f4011205ba794d740230fe4c6`, tree `28013869b25beb679700e67247e870a0282803cd`.
- Kiểm SHA/tree, checkout sạch, origin/main, nhánh remote và PR hiện có bằng thao tác đọc. Chuẩn bị thân PR từ `C:/workspace/iprm-t23-imp-handoff/PR-BODY-T23-IMP-7.md`. Ghi base SHA thực tế và báo DO TV2 nếu main thay đổi hoặc ref remote trỏ sang head khác.
- Khi Chủ dự án đã ủy quyền, đưa đúng head đã đóng băng lên nhánh origin và dùng PR hiện có hoặc mở PR vào main. Giữ nguyên commit ứng viên, tránh force-push, rebase và merge trong lượt này. Nếu cần sửa nội dung hoặc workflow, báo DO TV2 để chốt SHA mới và phạm vi tái kiểm.
- Theo dõi run tới trạng thái cuối. Bàn giao ref origin, URL PR, URL run, head SHA, base SHA và kết quả từng job bắt buộc gồm backend, frontend, worker smoke và FX-0 (T03, T18, demo-flow 67/67). Nếu CI chạy trên merge ref, cung cấp bằng chứng liên kết run với head PR và base.
- Nếu còn thiếu ủy quyền hoặc chưa có run hoàn tất đúng ứng viên, ghi BLOCKED và nêu cụ thể điều kiện còn thiếu. Nếu CI báo lỗi, ghi job, bước lỗi và log đã che bí mật. DO TV2 bàn giao bằng chứng cho QA_TESTER TV1 tái kiểm T23-04/08 rồi cập nhật Leader. Cổng V1 chờ đủ CI và các điều kiện liên task.
