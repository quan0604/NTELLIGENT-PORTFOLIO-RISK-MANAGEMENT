# Leader · T16-IMP-4 (bảo trì sau G4) · mốc push và PR · 09:00 ngày 21/11/2026

## Đã xác minh (worktree cục bộ `C:\iprm-t16-imp4`)

- Nhánh `tv1/t16-bao-tri` @ `303e48db6e408f1334d2b474b47300a3b0f12bef`. Cây làm việc sạch.
- Chuỗi commit: `8eee6c1` (main, nguồn G4) → `ad0a285` → `303e48d`. `main` lúc 09:00 vẫn ở `8eee6c1`, nên ghép vào main là fast-forward về nội dung và không có xung đột. Nhánh T18 chỉ sửa `docs/tv3/t18/`, không trùng tệp với nhánh này.
- Phạm vi: 4 tệp, +275/−19, đều thuộc TV1. Không đổi backend, deploy, hợp đồng hay tracker.
  - `frontend/e2e/sanitize-traces.ps1`
  - `frontend/e2e/sanitize-traces.test.ps1` (tệp mới)
  - `frontend/e2e/provision-risk.py`
  - `frontend/src/features/dashboard/DashboardPage.tsx` (dòng định dạng)
- DO TV1 nghiệm thu kỹ thuật ở hồ sơ 44:
  - sanitizer 86 PASS, 0 FAIL;
  - frontend 82/82 (theo báo cáo agent);
  - hai checksum G4 không đổi.
- Việc phân loại npm audit `T07T10-03` không có trong lượt này. Cần ghi kết quả vào hồ sơ TV1, hoặc mở lượt riêng.

## Đánh giá

- Nghiệm thu của DO TV1 ở hồ sơ 44 là **kiểm nội bộ**. Muốn merge cần QA chéo của TV3. Đề xuất **T16-QAC-3 rút gọn** trên `303e48d`:
  1. chạy `sanitize-traces.test.ps1`;
  2. chạy sanitizer trên một trace ZIP thật có header, quét lại phải 0 trúng;
  3. chạy `provision-risk.py` trên stack riêng, số liệu nạp không âm;
  4. frontend build và test đạt.
- Bản sửa này **không vào gói G4**. G4 vẫn là `8eee6c1`. Bản sửa sẽ có trong gói G5.

## Mốc đề xuất

1. **Push nhánh ngay (chưa mở PR).** Đẩy nhánh lên remote không đổi `main` và không đổi G4, nhưng giữ được SHA trên remote và cho TV3 checkout sạch để kiểm. Cần Chủ dự án cho phép và chọn người push (agent TV1 có quyền, hoặc agent TV2).
2. **T16-QAC-3** (TV3) chạy sau T16-QAC-2 và T18-IMP-5 lượt 2. Không chen vào các lượt G4.
3. **Mở PR sau khi G4 đóng** (T16-QAC-2 PASS, T18-QAC-1 giai đoạn 2 PASS). Thứ tự merge sau G4: T18 → PR chốt tracker G4 → **T16-IMP-4** → T21 → T19 → gói G5 kèm tag (QĐ‑10).

## Cập nhật 09:05 · đã push

Chủ dự án duyệt "Push ngay". Leader push từ `C:\iprm-t16-imp4`, chỉ đẩy đúng SHA lên nhánh mới:
- Đã push `303e48db6e408f1334d2b474b47300a3b0f12bef` lên `refs/heads/tv1/t16-bao-tri`. Đây là nhánh mới, không force.
- Không mở PR. `main` vẫn ở `8eee6c1`.
- Worktree của TV1 giữ nguyên, không sửa gì.

### Tin gửi DO TV1 (chủ máy dán)

```text
LEADER → DO TV1 · 09:05 +07 ngày 21/11 · Chủ dự án duyệt push T16-IMP-4. Đã push tv1/t16-bao-tri @ 303e48db6e408f1334d2b474b47300a3b0f12bef (nhánh mới, không force). Chưa mở PR; main vẫn 8eee6c1.
- Gửi DO TV3 yêu cầu T16-QAC-3 rút gọn trên 303e48d. Chạy sau T16-QAC-2 và T18-IMP-5 lượt 2. Nội dung:
  · sanitize-traces.test.ps1;
  · chạy sanitizer trên một trace ZIP thật, quét lại phải 0 trúng;
  · provision-risk.py trên stack riêng, không còn số âm;
  · frontend build và test.
- Ghi kết quả phân loại npm audit T07T10-03 vào hồ sơ, hoặc đề xuất lượt riêng.
- Không đẩy thêm commit lên nhánh trong lúc TV3 kiểm. PR mở sau khi G4 đóng, theo thứ tự T18 → tracker → T16-IMP-4 → T21 → T19.
```
