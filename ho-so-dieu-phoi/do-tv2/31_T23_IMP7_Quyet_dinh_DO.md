# 31 · Quyết định DO TV2 về ứng viên T23-IMP-7

DO TV2 đóng băng T23 để TV1 tái kiểm tích hợp V1. Đây là mốc QA local. Nghiệm thu V1 chờ verdict QA, ma trận T22 thống nhất và CI đúng head.

| Mốc | Commit | Tree |
|---|---|---|
| T23-IMP-7 | `9c0d3acfb5f0357f4011205ba794d740230fe4c6` | `28013869b25beb679700e67247e870a0282803cd` |
| T22-IMP-12 | `7cb36678ef94cd73b98d4706aea11f3199171f41` | `bba408134b9a4d78780032094bd650b76b628452` |
| T24-IMP-5 | `86d91ded1c52284bed045ec0f67e831124d7627a` | `04d9a4948f7673713cb72555c98cb54dfc01ad2f` |

T23 dùng nhánh `tv2/t23-kien-truc-api-ci-v2`, parent `5b8a9ec683cc1ecda3b6d224071d90f5eecf2201`. Diff so với parent gồm 5 tệp, +226/−15, diff check exit 0. DO đã đối chiếu manifest 15/15 Git blob và 21/21 bằng chứng. Checker exit 0, đếm 65/161/196/24. Manifest và thân PR nháp nằm trong `C:\workspace\iprm-t23-imp-handoff`.

F7-03 giữ Sàn/Tiền ở trạng thái v2 planned. Cutoff FX-6 đưa vào hợp đồng planned cho T32. TV1 tái kiểm trên commit IMP-7, ghi kết quả vào phiếu 32. TV3 đối chiếu fixture với hợp đồng đúng cặp SHA. Bốn dòng MT-06-04/09/10 và MT-09-01 chờ Leader quyết định. T23-02 chờ đối chiếu chính thức. T23-04/08 giữ BLOCKED khi thiếu CI đúng head. QAC-1 FAIL, QAC-2 FAIL và QAC-3 BLOCKED được giữ theo các SHA cũ.
