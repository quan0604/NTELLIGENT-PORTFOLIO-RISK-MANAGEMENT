# 53 · DO TV2 · Tiếp nhận LĐ-V2-06 và chuẩn bị lượt khép D-1

**Nguồn quyết định:** Leader → DO TV2, hồ sơ Leader 31, LĐ-V2-06.

FX-5 phẳng đủ 25 quan sát có status=ok, reason=null ở cấp response. Beta và IR giữ undefined/zero_variance theo đặc tả T24, TE giữ 0.00000000/ok. Enum V1 giữ các giá trị hiện có. V1 chưa khai báo *_reason cấp chỉ số. Bảng ánh xạ chỉ ghi zero_variance như nguyên nhân theo đặc tả T24, không mô tả thành trường API. Việc có bổ sung reason cấp chỉ số chuyển B2/E4, DO TV2 báo TV1 trước. MT-06-04, MT-06-09, MT-06-10, MT-09-01 chờ Leader ở lượt riêng.

**Trạng thái lúc chuẩn bị:** GitHub xác nhận PR #38 vẫn mở tại f1daf561ff987cb8cc43936db178f6de023c937a. Ref tv3/t24-imp5-fx6-cutoff vẫn ở 86d91ded1c52284bed045ec0f67e831124d7627a và chưa có bàn giao IMP-6 trong phiên này. D-1 chờ bàn giao của TV3.

## Gửi DO TV3 · T24-IMP-6

Áp dụng LĐ-V2-06 cho FX-5 phẳng ở cấp response trong oracle, answers và đặc tả/manifest liên quan. Cấp chỉ số và số liệu giữ theo quyết định đã chốt. Kiểm oracle FX-1…7, hash fixture và diff answers. Bàn giao SHA/tree, ref nếu đã công bố và log. DO TV2 dùng chính SHA bàn giao để điền bước sau.

## Phiếu sẵn để phát sau bàn giao · T23-IMP-11 · IMPLEMENT TV2

Nền f1daf561ff987cb8cc43936db178f6de023c937a. Chỉ sửa docs/hop-dong/fx-examples-map.md ở hai vị trí: cập nhật mốc nguồn T24 IMP-6 bằng SHA thực tế; sửa dòng FX-5 phẳng thành status/reason/observations = ok/null/25. Nếu ghi zero_variance, ghi là lý do của beta/IR theo đặc tả T24; cột JSON Path chỉ chứa trường có trong hợp đồng V1. Giữ OpenAPI và mẫu v2 tại nội dung đã ghim. Bàn giao SHA/tree, git diff --name-status f1daf561..<SHA> và git diff --check chứng minh đúng một tệp. Cập nhật nhánh PR #38 fast-forward theo quyền push hiện hành, rồi xác minh head.

## Phiếu sẵn để phát sau IMP-11 · T24-QAC-5 · QA_TESTER TV2

Ghim hai SHA bàn giao T24-IMP-6 và T23-IMP-11. Chỉ tái kiểm IP-13 và phạm vi diff: đối chiếu oracle/answers T24, ví dụ T23 và dòng ánh xạ, đủ 25 quan sát và đúng tầng response/chỉ số. Kiểm 1 tệp T23 được phép, xác nhận diff T24 thuộc D-1. Trả PASS/FAIL/BLOCKED kèm SHA/tree, expected/actual và bằng chứng. Giữ kết quả 16 điểm đã PASS theo hồ sơ QAC-4 nếu delta không ảnh hưởng. DO TV2 trình Leader verdict tích hợp khi PASS.

Thứ tự merge giữ T24 → PR #38 → PR tracker. Merge chỉ thực hiện khi Chủ dự án ra lệnh.
