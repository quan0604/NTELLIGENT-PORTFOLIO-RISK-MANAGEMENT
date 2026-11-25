# 35 · T23-CI-2 · Chẩn đoán lỗi TwelveData trên Linux

**Giao agent IMPLEMENT TV2.** DO TV2 nhận báo cáo và trình Chủ dự án duyệt phạm vi sửa. QA_TESTER TV1 tái kiểm sau khi có SHA mới và CI.

Theo báo cáo T23-CI-1, PR #38 và run 45214411052 đã chạy trên head 9c0d3acfb5f0357f4011205ba794d740230fe4c6, base f72e384741c9ee42bb153a47376990457fc70141. T23-04 FAIL do backend đỏ cả hai lượt. T23-08 FAIL ở tiêu chí CI, job fx0-demo-flow SKIPPED nên chưa có kết quả demo-flow trên GitHub. Frontend PASS. Giữ verdict QAC-4 theo thời điểm của biên bản và dùng kết quả CI mới cho lần tái kiểm.

1. Dùng checkout riêng. Chạy đúng test tests/test_twelvedata_adapter.py::test_deeply_nested_http_200_json_is_invalid_and_not_retried trên Linux với phiên bản Python, lockfile và môi trường sát workflow. Dùng dữ liệu mô phỏng, che bí mật và giữ tj_postgres:5432 ngoài phạm vi.
2. So cùng phép đo trên base f72e384 và head 9c0d3ac. Ghi lệnh, phiên bản, exit code, log và nguyên nhân được bằng chứng xác nhận. Đối chiếu fixture, parser và kỳ vọng TwelveDataRequestError, đồng thời xác minh hành vi không retry. Báo rõ nếu môi trường local chưa tái hiện được lỗi.
3. Đề xuất thay đổi tối thiểu. Giữ tiêu chí kiểm thử dữ liệu lồng sâu và không retry. Sau khi Chủ dự án duyệt phạm vi sửa, tạo commit mới, giữ nguyên 9c0d3ac, chạy test đích và hồi quy liên quan. Bàn giao diff và SHA/tree mới để DO xác nhận phạm vi QA.
4. Sau khi được ủy quyền cập nhật PR #38 cho SHA mới, theo dõi cả ba job backend, frontend và fx0-demo-flow đến kết quả cuối. Bàn giao URL PR/run, head/base SHA, conclusion từng job, demo-flow 67/67 và manifest bằng chứng đã che bí mật. Việc merge thuộc lượt nghiệm thu.

Bằng chứng lượt trước nằm trong C:/workspace/iprm-t23-imp-handoff/T23-CI-1-RESULT.md và MANIFEST-T23-CI-1-RESULT.txt.
