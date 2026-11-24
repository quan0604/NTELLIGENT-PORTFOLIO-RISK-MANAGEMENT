# Bàn giao T22-IMP-18 · Sửa T22-QAC-4 (alpha 2 lẻ, nguồn MT-12-03, kiểm số học)

**Task:** T22-IMP-18 · **Vai:** IMPLEMENT TV1 · **Nhánh:** `tv1/t22-imp18-f02` (cục bộ)

| Mục | Giá trị |
| --- | --- |
| Nền IMP-17 (QAC-4 đã kiểm) | `397523b58d78252956f95f3176995f7cb95ed102` · cây `d2bd449d77f7d809c17fd6fa3e888b0442337eac` (tiền thân: `9913e59` · cây `572e43b0…`) |
| Ứng viên nội dung IMP-18 | `1cd23ae86700a98456d4bf2c0e9b63d7308150df` · cây `9356d9a8c1a148204e9ae2bd002017c9582592d8` |
| Commit bàn giao | commit chứa tệp này; SHA 40 lấy bằng `git log -1 --format=%H` |
| Đầu tham chiếu chính thức | **commit bàn giao này** (thay `9913e59`/`397523b`); hai SHA cũ giữ nguyên trong lịch sử |
| T23 dùng | `c0cb28b327fda6132acfd9b21604e29be28753ee` · cây `0c828f69eabc721f451eca674658c312d7c52d54` |
| T24 dùng | `86d91ded1c52284bed045ec0f67e831124d7627a` · cây `04d9a4948f7673713cb72555c98cb54dfc01ad2f` |
| Verdict QAC-3 trên `ccccb16` | giữ nguyên **FAIL** |
| Verdict QAC-4 trên `9913e59` | giữ nguyên **FAIL** (áp dụng cho cả `397523b`) |
| `origin/tv1/t22-imp18-f02` | **không có** — chưa push; DO TV1 xác nhận ref |

## 1. Kiểm chứng độc lập T22-QAC-4

| Kết luận QA | Kiểm chứng của TV1 | Kết quả |
| --- | --- | --- |
| Làm tròn phải 2 lẻ | T24 `oracle.py:66` `pct(x)=quantize(x*100, 2, ROUND_HALF_UP)`; B5 `docs/tv3/quy-uoc-tinh.md` quy định điểm phần trăm 2 chữ số; mọi % khác trong ma trận đều 2 lẻ | **Đúng** |
| `0.00504000` → `0,50%` | `0.00504000 × 100 = 0.50400000` → quantize 2 lẻ = `0.50`; `0` → `0.00` | **Đúng** |
| T23 phẳng: `status=ok`, `reason=null`, `alpha_status=undefined` | T23 `c0cb28b` `mau/v2.json` “FX-5 phẳng” đúng như vậy | **Đúng** |
| T24 flat: `status=partial`, `reason=zero_variance`; `partial` ngoài enum T23 | T24 `86d91de` `answers_v2.json` + `fx5_benchmark.json` (flat returns toàn `0`); enum T23 chỉ `ok/insufficient_data/undefined` | **Đúng** |
| MT-12-03 ghim `796f4dc` | Tồn tại commit `796f4dc`; schema `alpha` giống `c0cb28b`, nhưng cùng trường hai mốc nguồn | **Đúng — đã làm mới** |

Kết luận: lỗi của IMP-17 là **nội dung quy tắc** (2 lẻ nhưng ví dụ 3 lẻ) và **phụ thuộc `status`/`reason` tổng**
không có nguồn nhất quán. Phần cơ học của IMP-17 tái lập được, không phải lỗi công cụ.

## 2. Nội dung đã sửa

### 2.1 MT-05-07 · alpha

| Cột | Trước (`397523b`) | Sau (IMP-18) |
| --- | --- | --- |
| Hiển thị | “×100 đúng một lần → % (2 lẻ, kiểu Việt): 0,504%; `null` → “—” + lý do; `0` hợp lệ → 0,000%” | **“×100 đúng một lần → % (2 lẻ, kiểu Việt): 0,50%; `null` → “—” + nhãn `alpha_status`; `0` hợp lệ → 0,00%”** |
| Nguồn | T23 c0cb28b · alpha (chuỗi tỷ lệ năm/null; annualization 252) · T24 86d91de FX-5 | T23 c0cb28b · alpha (chuỗi tỷ lệ năm/null; annualization 252; **`alpha_status`**) · T24 86d91de FX-5 |
| TT | đã khớp | đã khớp (đối chiếu lại; chờ QAC-5) |

Quy tắc thi hành duy nhất: `alpha` là tỷ lệ năm thô (chuỗi/null) → **×100 đúng một lần** → **2 lẻ HALF_UP** →
kiểu Việt: `0.00504000` → **`0,50%`**; `0` → **`0,00%`**.

`alpha = null` → “—” + nhãn theo **`alpha_status`** (`insufficient_data` → “Cần ≥ 20 phiên…”; `undefined` →
“Chỉ số không biến động trong kỳ”; `missing_prices` → “Thiếu giá…”). T22 **không** dùng `status`/`reason` tổng —
đây là điểm T23/T24 lệch nhau, ghi ở F7-11 (TV2).

### 2.2 MT-12-03 · thẻ Alpha

| Cột | Trước (`397523b`) | Sau (IMP-18) |
| --- | --- | --- |
| Hiển thị | “Thẻ Alpha: ×100 đúng một lần → % (2 lẻ): 0,504%; `null` → “—” + lý do” | **“Thẻ Alpha: ×100 đúng một lần → % (2 lẻ): 0,50%; `null` → “—” + nhãn `alpha_status`”** |
| Nguồn | `T23 796f4dc` | **`T23 c0cb28b`** (cùng mốc với MT-05-07) |

### 2.3 MT-08-06 · sample[]

| Cột | Trước (`397523b`) | Sau (IMP-18) |
| --- | --- | --- |
| Hiển thị | “Bảng tối đa 20 dòng chuẩn hoá; `[]` = rỗng hợp lệ…; `null`/thiếu = sai hợp đồng” | **“UI vẽ tối đa 20 dòng đầu của `sample[]`; `[]` = rỗng hợp lệ…; `null`/thiếu = sai hợp đồng”** |
| Nullable | N | N (không đổi) |
| TT | đã khớp | đã khớp — **QAC-4 PASS mức schema/đặc tả** |

### 2.4 Các vị trí đồng bộ

- SRS UC-V2-03: quy tắc 2 lẻ, ví dụ `0,50%`/`0,00%`; `null` theo `alpha_status`; AC cập nhật; mục chờ nêu
  fixture `alpha=0` + hợp nhất `status`/`reason` (F7-11).
- SRS UC-V2-02: không đổi nội dung sample (đã đúng từ IMP-17).
- Wireframe SCR-V2-05: “×100 đúng một lần → 2 lẻ (`0,50%`), không làm tròn lại”.
- Wireframe SCR-V2-08: giữ quy tắc `sample[]`; SCR-V2-12: mock dùng số FX-5 2 lẻ (`α 0,50%`, `TE 3,55%`,
  `Vượt −0,00%`) và nhãn `alpha_status`.
- Ma trận §7: thêm **F7-11** (alpha reason/enum T23–T24 + fixture `alpha=0`) và **F7-12** (`sample[]` rỗng/>20
  + runtime planned) — DO TV2/TV3.
- Ma trận §10: thêm mục **Quy tắc alpha 2 lẻ** để Leader phê duyệt trước nghiệm thu.
- `kiem-tra/t24-10-doi-chieu.md`: ghi QAC-4 FAIL, kết quả IMP-18 chờ QAC-5; MT-08-06 PASS QAC-4 (schema).
- `ban-giao-t22-imp17.md`: sửa mọi ví dụ 3 lẻ, ghi rõ bị IMP-18 thay thế.
- `kiem-tra/check_t22.py`: thêm **kiểm số học thật** (không chỉ grep), xem §4.

## 3. Trạng thái và hồi quy

- 8 dòng F-02 còn lại (MT-05-06, MT-08-02, MT-08-03, MT-16-01…04, MT-17-05): **không đổi byte nào**.
- Ma trận: **148 dòng** — `đã khớp` 101, `chờ` 16, `v1` 28, `sửa` 3; danh sách chờ 16 dòng không đổi.
- MT-08-06: PASS QAC-4 (schema/đặc tả); thiếu fixture `[]`/>20 và runtime (F7-12).
- MT-05-07/MT-12-03: PASS ở mức **quy tắc hiển thị + `alpha_status`**; nợ hợp đồng T23/T24 và fixture `alpha=0`
  ghi F7-11. Nếu QA yêu cầu bằng chứng fixture-level, hai dòng này phải giữ pending — TV1 không tự tạo fixture
  của T23/T24.

## 4. Kiểm tra và exit code

| # | Lệnh (tại `C:/iprm-t22-imp17-f02`) | Exit | Kết quả |
| --- | --- | --- | --- |
| 1 | `python docs/tv1/v2/kiem-tra/check_t22.py` | 0 | **76/76 PASS** |
| 2 | `python docs/tv1/v2/kiem-tra/check_fx6_cutoff.py --t24-fixture … --t23-examples …` | 0 | **33/33 PASS** |
| 3 | `python docs/tv1/v2/kiem-tra/verify_manifest.py` | 0 | **21/21** khớp byte gốc Git |
| 4 | `git diff --check ccccb16..HEAD` | 0 | sạch |
| 5 | Ca đột biến: checker IMP-18 trên bản sao 3 tệp của `397523b` | 1 (kỳ vọng) | **6 FAIL**: 3 phép kiểm 3 lẻ/0,50%, MT-05-07, MT-12-03, MT-08-06 |

Kiểm số học mới (không grep chuỗi):
`format_percent_2("0.00504000") == "0,50%"`; `("0") == "0,00%"`; `(None) is None`;
TE `("0.03549648") == "3,55%"`; excess `("-0.00003996") == "-0,00%"`;
`ui_sample_rows([]) == []`, mảng 25 phần tử còn **20** dòng, `null` → sai hợp đồng.
Ngoài ra checker chặn mọi chuỗi 3 lẻ `0,504`/`0,000%` trong SRS/wireframe/ma trận.

**Log:** `C:/iprm-t22-imp17-evidence` — `imp18-check-t22.log`, `imp18-cutoff.log`, `imp18-manifest.log`,
`mut18-qac4-rows.log`.

## 5. Phép kiểm còn thiếu bằng chứng

| # | Điều kiện | Trạng thái sau IMP-18 |
| --- | --- | --- |
| 1 | **Leader phê duyệt alpha 2 lẻ** | IMP-18 áp dụng 2 lẻ theo B5/T24 oracle; ma trận §10 ghi mục chờ Leader |
| 2 | **Hợp nhất `status`/`reason` alpha giữa T23 và T24** | Còn lệch (`ok/null` vs `partial/zero_variance`; `partial` ngoài enum T23). T22 không phụ thuộc; F7-11 → DO TV2 |
| 3 | **Fixture `alpha=0`** | T24 chưa có; quy tắc 0 → `0,00%` mới kiểm bằng số học, chưa fixture |
| 4 | **Fixture `sample=[]` và >20** | T23/T24 chưa có; UI `[]`/cắt 20 dòng mới kiểm bằng logic; F7-12 → TV3 |
| 5 | **UI runtime** | `getBenchmarkAnalytics`/`uploadImport` vẫn `x-status: planned` (T29); chưa có ảnh màn hình |
| 6 | **QAC-5** | Chưa chạy; QAC-3/QAC-4 giữ nguyên FAIL |
| 7 | **Ref/push/PR** | Chưa push; cần DO TV1 xác nhận ref và ủy quyền riêng |
| 8 | **Manifest tổng T23** | Vẫn không có; CI `45411107444` kế thừa, không chạy lại |

## 6. Việc tiếp theo

1. **DO TV1:** xác nhận ref T22 cho commit bàn giao mới (nhánh `tv1/t22-imp18-f02` đang cục bộ).
2. **Leader/DO TV2:** phê duyệt 2 lẻ; hợp nhất `status`/`reason` alpha và bổ sung fixture `alpha=0`.
3. **TV3:** bổ sung fixture `sample=[]`/>20; chạy **T22-QAC-5** trên commit bàn giao mới, giữ FAIL cho QAC-3/QAC-4.
4. **Push/PR/merge:** không thực hiện trong lượt này; cần ủy quyền riêng.
