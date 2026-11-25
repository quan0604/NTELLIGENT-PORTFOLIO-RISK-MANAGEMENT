# 25 · Quyết định DO TV2 · T23-QAC-2 và trạng thái IMP-6

**Giữ FAIL T23-QAC-2** trên `8c265e39303672bf3914a25c0daa829ae0053fe8`, tree `06b0f945790692b889f2a769a3a5f9dc21db7dd0`. T23-02 FAIL, T23-04 BLOCKED, T23-01/03/05/06 PASS. Giữ verdict T23-QAC-1 FAIL trên `cacef6d`. T23 chưa nghiệm thu.

Biên bản `C:\iprm-t23-qac2-evidence\BAO-CAO-T23-QAC-2.md`, SHA-256 `ef33752e047f616c06fe4a583e09052e6c5765e345afd1bbf6d7ad36b2cc6238`. DO đối chiếu SHA/tree Git và băm lại 25/25 tệp bằng chứng, tất cả khớp. Kết quả runtime của TV1 dùng theo biên bản, gồm FX-3 và client v1 đạt, demo-flow 67/67. Nhánh/run CI chưa có cho head đã đo theo TV1.

**IMP-6 tiếp tục theo phiếu 23.** Đầu nhánh local `5b8a9ec683cc1ecda3b6d224071d90f5eecf2201`, tree `bf4adc90007561a8cac1d573559b9f0d20ba1cec`, cha trực tiếp `8c265e3`. Diff 5 tệp thuộc hợp đồng, ví dụ, checker và tài liệu ánh xạ. Diff check exit 0. DO chạy lại checker exit 0, 65/161/192/24. Log IMP-6 có hai ca query đúng và một ca sai enum, cùng demo-flow 67/67 do IMPLEMENT chạy. Phần tracked của checkout khớp HEAD, checkout có thư mục bằng chứng/tạm chưa theo dõi.

**Bàn giao IMP-6 còn thiếu chứng cứ theo SHA.** Manifest Git đang dùng trong thư mục handoff lệch 5/15 blob khi đối chiếu `5b8a9ec`; manifest log 16/16 hiện trỏ tệp IMP-5. IMPLEMENT cần nộp biên bản IMP-6, manifest raw Git blobs và manifest log theo SHA cuối. Gắn bảng expected/actual cho QAC2-01…10 và danh sách 43 dòng có căn cứ/owner/mốc. Với F7-03 kiểm OpenAPI, `tham_so` và checker, ghi rõ hai dimension là v2 planned và runtime v1 vẫn có ba dimension. Xác nhận nguồn và mức triển khai cho Position, ReportJob và AI. Sau khi DO rà gói, trình Leader giao TV1 lượt T23-QAC-3 trên SHA mới. CI trước nghiệm thu phải truy được đúng SHA ứng viên sau khi được ủy quyền.

T24-QAC-3 của TV2 là lượt đối chiếu riêng. Giữ cặp `8c265e3` / `1117aa6` cho 17 mục đã giao. T24 `86d91de` có thể kiểm delta cutoff FX-6 theo phiếu DO TV3, kết luận tích hợp ghi trên cặp SHA được xác nhận.
