# 52 · DO TV2 · T24-QAC-4 · D-1 cần Leader và DO TV3 chốt

**Verdict giữ FAIL trên cặp T24 86d91ded1c52284bed045ec0f67e831124d7627a / T23 f1daf561ff987cb8cc43936db178f6de023c937a.** Báo cáo QA ghi 16/17 PASS. DO đối chiếu trực tiếp Git xác nhận ba biểu diễn của IP-13: oracle/answers T24 partial/zero_variance, ví dụ hợp đồng T23 ok/null, bảng fx-examples-map.md undefined/zero_variance. OpenAPI BenchmarkAnalytics.status hiện cho ok, insufficient_data, undefined. PR #38 vẫn mở tại T23 đã ghim. T23-QAC-8 PASS trong phạm vi sửa phí FX giữ nguyên.

## Gửi Leader và DO TV3 · quyết định D-1

Đề xuất giữ mốc hợp đồng V1. Với riêng FX-5 flat đủ 25 quan sát, dùng status/reason cấp response là ok/null, thể hiện phép phân tích có kết quả trả về. Giữ trạng thái và nguyên nhân ở từng chỉ số: beta null/undefined/zero_variance; TE 0.00000000/ok; IR null/undefined/zero_variance. Giữ giá trị, công thức và ca 19 cặp insufficient_data/insufficient_observations. Đặc tả T24 hiện quy định zero_variance ở từng chỉ số và chưa ấn định trạng thái cấp response tại bảng FX-5. Đề nghị Leader và DO TV3 xác nhận cách tổng hợp trước khi giao TV3 sửa.

## Phiếu kế tiếp sau khi thống nhất · T24-IMP-6 · IMPLEMENT TV3

- Nền T24 86d91ded1c52284bed045ec0f67e831124d7627a. Đồng bộ trạng thái cấp response của ca flat trong oracle, answers, ghi chú đặc tả và manifest; giữ toàn bộ số liệu và lý do cấp chỉ số. Rà nhãn flat_status trong fixture để diễn đạt đúng cấp chỉ số hoặc cấp response. Chỉ áp dụng quyết định đã được xác nhận.
- Chạy oracle FX-1…7, kiểm file hashes và đối chiếu diff answers để chứng minh chỉ thay đổi nhãn/trạng thái thuộc phạm vi D-1. Bàn giao SHA/tree và bằng chứng.
- TV2 chuẩn bị cập nhật duy nhất dòng FX-5 flat trong docs/hop-dong/fx-examples-map.md: response ok/null/25; beta, TE, IR trình bày riêng theo kết quả hiện có. Trình Leader chọn cách đưa bản sửa tài liệu vào theo thứ tự merge B0, giữ schema và ví dụ T23 đã ghim.
- Tái kiểm IP-13 trên cặp SHA mới và bảng ánh xạ đã đồng bộ. N-1/N-2/N-3 tiếp tục là ghi chú ngoài phạm vi chặn của verdict này.

Nguồn: báo cáo docs/tv2/qa/T24-QAC-4_kiem-tich-hop-v1.md; đặc tả T24 mục FX-5 và oracle; BenchmarkAnalytics và mẫu FX-5 tại T23; hồ sơ 51.
