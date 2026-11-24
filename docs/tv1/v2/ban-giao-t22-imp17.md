# Bàn giao T22-IMP-17 · Sửa F-02 MT-05-07 / MT-08-06 sau T22-QAC-3

> **Cập nhật IMP-18 sau T22-QAC-4:** QAC-4 FAIL trên `9913e59`/`397523b` vì quy tắc ghi “2 lẻ” nhưng ví dụ 3 lẻ.
> Bản này giữ lịch sử; các ví dụ đã sửa về **2 lẻ** (`0,50%`, `0,00%`) và nhãn `alpha_status`. Xem
> [`ban-giao-t22-imp18.md`](ban-giao-t22-imp18.md).

**Task:** T22-IMP-17 (IPRM v2) · **Vai:** IMPLEMENT TV1 · **Nhánh:** `tv1/t22-imp17-f02` (cục bộ)

| Mục | Giá trị |
| --- | --- |
| Nền sửa (T22-IMP-16) | `ccccb16cd64edce406242ff1546585640c4d41ca` · cây `a11ee36b4edb25f7304e1ce5be062d9f3b0f1bf7` |
| Ứng viên nội dung IMP-17 | `ccba5bbfb76628a72ee27fea78e3f6ac3db13dcb` · cây `b7b44a7f0f79c807edc4fac1ec1f06320c04398f` |
| Commit bàn giao | commit chứa tệp này; lấy SHA 40 bằng `git log -1 --format=%H` |
| T23 dùng | `c0cb28b327fda6132acfd9b21604e29be28753ee` · cây `0c828f69eabc721f451eca674658c312d7c52d54` |
| T24 dùng | `86d91ded1c52284bed045ec0f67e831124d7627a` · cây `04d9a4948f7673713cb72555c98cb54dfc01ad2f` |
| Checkout làm việc | `C:/iprm-t22-imp17-f02` (worktree mới); không sửa checkout của người khác |
| `origin/tv1/t22-imp17-f02` | **không có** — chưa push; DO TV1 xác nhận ref theo quyền hiện hành |
| Verdict QAC-3 trên `ccccb16` | **giữ nguyên FAIL**; QAC-4 là lượt tái kiểm độc lập trên SHA mới |

Nền `ccccb16` đã có trong object DB sau khi `git fetch` **chỉ đọc** từ bản clone cục bộ
`C:/workspace/iprm-t22-imp15-9103d73` (HEAD `ccccb16`, cây khớp `a11ee36`); worktree riêng, không checkout,
reset hay sửa bất kỳ worktree nào khác.

## 1. Bảng trước/sau hai dòng F-02

### MT-05-07 · `getBenchmarkAnalytics.alpha`

| Cột | Trước (`ccccb16`) | Sau (IMP-17) |
| --- | --- | --- |
| Kiểu | `decimal` | `decimal` (không đổi) |
| Đơn vị | `%` | **`ratio`** |
| Nullable | `Y` | `Y` (không đổi — T23 trả `string \| null`) |
| Hiển thị | “Dòng alpha” (không có quy tắc quy đổi) | **“×100 đúng một lần → % (2 lẻ, kiểu Việt): 0,50%; `null` → “—” + nhãn `alpha_status`; `0` hợp lệ → 0,00%”** |
| Nguồn | `T23 c0cb28b · getBenchmarkAnalytics.alpha · FX-5; QAC-6 PASS` | **`T23 c0cb28b · getBenchmarkAnalytics.alpha (chuỗi tỷ lệ năm hoặc null; annualization 252) · T24 86d91de FX-5`** |
| TT | `đã khớp` | `đã khớp` (đối chiếu lại trên ứng viên; chờ QAC-4) |

Neo hợp đồng: T23 `BenchmarkAnalytics.alpha` là `string | null`, ví dụ `'0.00504000'`, `annualization_days=252`;
T24 FX-5 `alpha_annualized='0.00504000'`, hand-calc ghi `0,00002 × 252 = 0,00504` (tỷ lệ thô 0,504%/năm; hiển thị 2 lẻ = **0,50%**); flat và 19 cặp
trả `null`. Quy tắc ghi tại SRS UC-V2-03 và wireframe SCR-V2-05/SCR-V2-12: nhân 100 **đúng một lần** trước khi
làm tròn 2 lẻ, hiển thị dấu phẩy thập phân.

### MT-08-06 · `uploadImport.sample[]`

| Cột | Trước (`ccccb16`) | Sau (IMP-17) |
| --- | --- | --- |
| Kiểu | `array` | `array` (không đổi) |
| Đơn vị | `—` | `—` (không đổi) |
| Nullable | **`Y`** | **`N`** |
| Hiển thị | “Bảng 20 dòng chuẩn hoá” | **“Bảng tối đa 20 dòng chuẩn hoá; `[]` = rỗng hợp lệ (“Không có dòng mẫu”); `null`/thiếu = sai hợp đồng”** |
| Nguồn | `T23 c0cb28b · uploadImport.sample · FX-4; QAC-6 PASS` | **`T23 c0cb28b · ImportBatch.sample required (array, không nullable) · T24 86d91de FX-4`** |
| TT | `đã khớp` | `đã khớp` (đối chiếu lại trên ứng viên; chờ QAC-4) |

Neo hợp đồng: `ImportBatch.required` của T23 `c0cb28b` có `sample`; `sample` là `type: array`, **không** có
`nullable`/`null` và **không** có `minItems` → `[]` hợp lệ. T24 FX-4: 30 dòng, 25 hợp lệ/5 lỗi. Giới hạn 20 dòng
là quy tắc **hiển thị của UI**, không phải `maxItems` của hợp đồng.

### Vị trí đồng bộ khác

- SRS UC-V2-02: thêm “Hợp đồng `sample[]`”; bỏ “nội dung `sample[]`” khỏi mục chờ T23/T24.
- SRS UC-V2-03: thêm “Hợp đồng `alpha`”; tiêu chí nghiệm thu nêu 0,50%, `null` → “—” theo `alpha_status`, `0` → 0,00%.
- Wireframe SCR-V2-08: thêm quy tắc `sample[]` bắt buộc/không nullable/`[]` hợp lệ/20 dòng.
- Wireframe SCR-V2-05 và SCR-V2-12: thêm quy tắc alpha ×100 một lần; mock SCR-V2-12 đổi sang số FX-5.
- Ma trận `MT-12-03` (thẻ Alpha, cùng trường `alpha`): đơn vị `%` → `ratio`, bổ sung quy tắc hiển thị; giữ TT
  `đã khớp` và nguồn T23 cũ. Đây là đồng bộ vị trí liên quan, không phải dòng F-02 mới.
- `kiem-tra/t24-10-doi-chieu.md`: ghi QAC-3 FAIL trên `ccccb16`, kết quả IMP-17 chờ QAC-4.
- `kiem-tra/danh-sach-dong-cho.md`: tiêu đề IMP-17; 16 dòng chờ không đổi.
- `kiem-tra/check_t22.py`: thêm 6 phép kiểm chống hồi quy cho đúng hai lỗi (SRS, wireframe, hai dòng ma trận).

## 2. Rà 8 dòng F-02 đã đạt (chống hồi quy)

So sánh ma trận `ccccb16` → ứng viên: 8 dòng dưới đây **không đổi byte nào** (0 cột thay đổi).

| ID | Nguồn đối chiếu | TT | Kết quả rà |
| --- | --- | --- | --- |
| MT-05-06 | T23 c0cb28b `BenchmarkAnalytics.beta`; T24 FX-5 1.20000000, flat null | đã khớp | không đổi |
| MT-08-02 | T23 c0cb28b `ImportBatch.id` required; `batch-1`; FX-4 | đã khớp | không đổi |
| MT-08-03 | T23 c0cb28b `ImportBatch.status` required; FX-4 | đã khớp | không đổi |
| MT-16-01 | T23 c0cb28b `PaperGroup` required; FX-6 100000000 VND | đã khớp | không đổi |
| MT-16-02 | T23 c0cb28b `PaperGroup.start_date/end_date`; FX-6 10 phiên | đã khớp | không đổi |
| MT-16-03 | T23 c0cb28b `PaperGroup.join_code`; FX-6 3 tài khoản | đã khớp | không đổi |
| MT-16-04 | T23 c0cb28b `joinPaperGroup.portfolio_id`; FX-6 A/B/lặp A | đã khớp | không đổi |
| MT-17-05 | T23 c0cb28b `PaperOrder` 201 rejected `invalid_lot_size`; FX-6 B2 150/lô 100 | đã khớp | không đổi |

Ma trận vẫn **148 dòng**: `đã khớp` 101, `chờ` 16, `v1` 28, `sửa` 3 (không đổi số đếm; hai dòng sửa vốn đã ở
trạng thái `đã khớp` sai và nay đúng nội dung).

## 3. Lệnh kiểm và exit code

| # | Lệnh (chạy tại `C:/iprm-t22-imp17-f02`) | Exit | Kết quả |
| --- | --- | --- | --- |
| 1 | `python docs/tv1/v2/kiem-tra/check_t22.py` | 0 | **67 mục PASS** (61 cũ + 6 mới) |
| 2 | `python docs/tv1/v2/kiem-tra/check_fx6_cutoff.py --t24-fixture <fx6_paper-T24-86d91de.json> --t23-examples <v2-T23-c0cb28b.json>` | 0 | **33 mục PASS** |
| 3 | `python docs/tv1/v2/kiem-tra/verify_manifest.py --mode both` | 0 | **21/21** khớp byte gốc Git (worktree WARN EOL do `core.autocrlf=true`) |
| 4 | `git diff --check ccccb16..HEAD` | 0 | sạch |
| 5 | Ca đột biến: chạy checker mới trên bản sao khôi phục 3 tệp về `ccccb16` | 1 (đúng kỳ vọng) | **6 FAIL đúng 6 phép kiểm mới**, 61 mục còn lại PASS |

Đầu vào cutoff lấy đúng blob ghim: `git show 86d91de:docs/tv3/v2/fixtures/fx6_paper.json` (blob `595efe2e…`) và
`git show c0cb28b:docs/hop-dong/mau/v2.json` (blob `bc19d802…`).

## 4. Manifest và SHA-256

- Manifest T22: 21 tệp kỹ thuật (không gồm `ban-giao-*.md` và chính manifest); cập nhật 6 dòng thay đổi.
- `manifest-sha256.txt` trên ứng viên: **`ffc613235a51dc9289d774aefaf8615791d2bc94f639f4447910c0c54df166a0`**.
- Thư mục bằng chứng: `C:/iprm-t22-imp17-evidence`.

| Tệp bằng chứng | SHA-256 |
| --- | --- |
| `after-check-t22.log` | `ccaf2135d1a3c5e80be10870528632d420fa8af75346202dad1cb3642761426a` |
| `after-cutoff.log` | `6aa682f67496250f79127ae9772d0f08fa142aea01e221d0a462b13779fc4a75` |
| `after-manifest.log` | `8b0e68731110940d9df3fcee873214591f5048085b10506f20cc7f810c164e79` |
| `mutation-old-rows.log` | `fbfc7de053367e4cf884ee924fbdec5972e905c0ee56f4cd2dda07e3563631da` |
| `before-check-t22.log` | `9a5eb9db1fb902728269314bbc69a1bfc4db1e14a6bc6989d91645498f80a2b2` |
| `before-cutoff.log` | `6aa682f67496250f79127ae9772d0f08fa142aea01e221d0a462b13779fc4a75` |
| `fx6_paper-T24-86d91de.json` | `050667fd86c9088e6811eb20ac89652b32d29290b6c9a41768566612d960e3fe` |
| `v2-T23-c0cb28b.json` | `89bb662b121c7057a4dff0dfc80d7ebec5b18921f7f14c4eecfb235db0e4a714` |

## 5. Phép kiểm còn thiếu bằng chứng

1. **UI runtime:** chưa chạy trình duyệt/Playwright. `getBenchmarkAnalytics` và `uploadImport` còn `x-status: planned`
   (T29) nên chưa có màn hình thật để chụp 0,50%. Quy tắc ×100/định dạng mới được kiểm ở mức hồ sơ + số học,
   chưa kiểm pixel/chuỗi render thực tế.
2. **alpha = 0:** T24 không có fixture alpha bằng 0; chỉ có `0.00504000` (main) và `null` (flat, 19 cặp). Quy tắc
   “0 là giá trị hợp lệ → 0,00%” dựa trên kiểu `string` thập phân của T23, **chưa có fixture/oracle**.
3. **alpha null:** có bằng chứng T24 `answers_v2.json` (flat `zero_variance`, short `insufficient_observations`).
4. **sample `[]`:** T23 không có ví dụ `[]`; suy ra từ `required` + `type: array` không `minItems`. Chưa có ca
   fixture 0 dòng mẫu.
5. **QAC-4 chưa chạy:** verdict QAC-3 trên `ccccb16` giữ nguyên; mọi kết luận “đã khớp” ở đây là tự đối chiếu của
   IMPLEMENT, chờ QA_TESTER TV3 xác minh độc lập.
6. **T23/T24:** không chạy lại CI T23 (`45411107444`) hay oracle T24; dùng đúng blob ghim theo QAC-3. T23 vẫn chưa
   có manifest tổng duy nhất.
7. **Ref/push/PR:** nhánh cục bộ, chưa push, chưa mở PR/merge; cần ủy quyền riêng.

## 6. Việc tiếp theo

- **DO TV1:** rà và xác nhận ref T22 cho ứng viên mới theo quyền hiện hành (QAC-3 từng ghi thiếu ref
  `tv1/t22-luong-wireframe-v2`).
- **QA_TESTER TV3:** chạy **T22-QAC-4** trên SHA bàn giao (không phải `ccccb16`), kiểm lại 10 dòng F-02 và
  manifest 21/21; giữ nguyên verdict QAC-3 trên `ccccb16`.
- **Push/PR/merge:** chỉ thực hiện khi có ủy quyền riêng.
