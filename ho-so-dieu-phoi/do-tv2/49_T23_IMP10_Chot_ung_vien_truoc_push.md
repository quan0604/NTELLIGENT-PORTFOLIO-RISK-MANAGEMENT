# 49 · DO TV2 · T23-IMP-10 · Chốt ứng viên trước push

**B0 · Duyệt kỹ thuật cục bộ, trình Chủ dự án ủy quyền push đúng SHA.**

- Commit f1daf561ff987cb8cc43936db178f6de023c937a, tree e99631e7954527d185c0389b828ca3f798043897, parent 0dcd9759de9c620f6a433aa67ebfcd7480843c1d. Diff 2 tệp, +29/−1, diff check sạch. PR #38 đang mở tại parent.
- DO tái chạy checker mẫu: 65/161/216/24, tự kiểm 54/54. Checker F-02 PASS. DO kiểm payload đầy đủ ở cả hai schema: VND 1500 đạt, 0.50 bị từ chối; USD 0.50 đạt, 0.5 bị từ chối tại fee. Bỏ fee vẫn hợp lệ. Buy v1 nhận fee 0.5. Log r4 ghi PostgreSQL 1108 passed.
- Manifest trên máy vẫn chứa SHA256SUMS.txt tự băm, trái với bàn giao. 18/18 log khớp; dòng tự băm là mục thứ 19 duy nhất không khớp. Loại dòng tự băm khỏi manifest bàn giao.
- Run 45546623930 của 0dcd9759 đã xác minh 3/3 PASS và hồ sơ 47 ghi FX-0 67/67. QAC-7 FAIL vẫn gắn với SHA cũ. Ứng viên f1daf561 chưa có CI.

## Task tiếp theo · IMPLEMENT TV2 · Push và lấy CI

Sau ủy quyền của Chủ dự án, kiểm PR #38 vẫn ở 0dcd9759de9c620f6a433aa67ebfcd7480843c1d rồi push fast-forward đúng f1daf561ff987cb8cc43936db178f6de023c937a lên tv2/t23-kien-truc-api-ci-v2. Báo DO nếu head đổi. Theo dõi run đúng SHA đến trạng thái cuối, bàn giao head/base, merge ref nếu có, URL run, CI 3/3 và log FX-0 67/67. Phạm vi kết thúc ở CI. DO ghim ứng viên để giao T23-QAC-8 cho QA_TESTER TV1. MT-06-09 tiếp tục chờ verdict tái kiểm.
