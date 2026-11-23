# Bàn giao T22-IMP-3 · Checker, trạng thái đối chiếu, đối chiếu sơ bộ T23/T24

**Task:** T22-IMP-3 (IPRM v2, đợt 1) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-2 (giữ nguyên, tái hiện được) | `bda9f2a6c480e63289448a73832c83f3014c3e92` · cây `2256e8016b0d1f678d9ac95da1c451abd19a726e` |
| Ứng viên nội dung IMP-3 | `2ce856f694402036f04065321186b1036dddc933` · cây `9c7ba8c5159c2f729770f80b719f13439868693c` |
| Commit bàn giao | commit chứa tệp này + `manifest-sha256.txt`; SHA 40 lấy bằng `git log -1 --format=%H` |
| T23 đã dùng để rà sơ bộ | `c4f1272293eb35c3e736629d8bfc3cea501b7ada` — **ứng viên đã được DO chủ task trả sửa, chưa chốt** |
| T24 đã dùng để rà sơ bộ | `8cc9604216812210e378fa55158b75eb9c20ece1` — **ứng viên đã được DO chủ task trả sửa, chưa chốt** |

## 1. `--case-file` đọc được tệp trong và ngoài checkout

| Ca | Lệnh | Mã thoát |
| --- | --- | --- |
| Mặc định (trong checkout) | `python docs/tv1/v2/kiem-tra/check_t22.py` | **0** |
| Trong checkout, đường dẫn tương đối | `--case-file docs/tv1/v2/kiem-tra/ca-thieu-du-lieu-risk.json` | **0** |
| **Ngoài checkout**, đường dẫn tuyệt đối | `--case-file C:\workspace\t22-fixtures\ca-hop-le.json` (bản sao cùng nội dung) | **0** |
| Ca sai: null nhưng `status=ok` | `--case-file docs/tv1/v2/kiem-tra/ca-sai-mau.json` | **1** (4 lỗi) |
| Ca sai: `cash_weight=null`, `missing_prices`, **thiếu reason** | `--case-file docs/tv1/v2/kiem-tra/ca-sai-thieu-reason.json` | **1** (đúng 1 lỗi reason) |

Sửa kỹ thuật: thông điệp `tệp ca tồn tại` không còn gọi `relative_to(ROOT)` vô điều kiện (trước đây ném
`ValueError` với tệp ngoài repo); `case_payload` nhận `input`, `response` (ví dụ T23) hoặc chính object.

## 2. Quy tắc `null` phải có trạng thái và lý do

- `max_drawdown.value = null` → bắt buộc `status` thuộc nhóm thiếu dữ liệu **và** `reason` là chuỗi có nội dung.
- `cash_weight.value = null` → cùng quy tắc (IMP-2 mới chỉ kiểm `status`).
- `cash_weight.value = "0.00"`, `status = "ok"` → **PASS** (0 hợp lệ vẫn là 0, không lẫn với thiếu).
- Hồi quy mới `ca-sai-thieu-reason.json`: `cash_weight=null`, `status=missing_prices`, `reason=null` → **FAIL** đúng
  một lỗi `tỷ trọng tiền mặt null phải kèm trạng thái thiếu và reason có nội dung`.

## 3. Thống nhất trạng thái đối chiếu

- Bộ trạng thái trong ma trận: `v1`, `mới`, `sửa`, `chờ`, **`đã khớp`** (đã truy được nguồn, kèm SHA).
- Checker nhận `đã khớp`; dòng `đã khớp` **bắt buộc** dẫn `T23`/`T24` và **không** còn chữ `chờ`.
- Tham chiếu **FX-8** đã sửa về **T34/V5** ở ma trận (mục 5, dòng AI) và trong helper `fill_t23_sources.py`.
- Đã chuyển **15 dòng** sang `đã khớp` (sơ bộ) nơi truy được đúng schema/ví dụ T23: cash (7 dòng), AI usage,
  report sha, import rows, 5 chỉ số benchmark. Còn **99 dòng `chờ`**.

## 4. Đối chiếu sơ bộ T23/T24 (chi tiết ở ma trận mục 8)

**Khớp:** `holdings.cash` giữ Decimal + `cash_by_currency[{currency, amount, amount_base}]` + `cash_total_base`
(đúng **phương án A**); `AiUsage` `limit=20`/`remaining=19`; `Report.file_sha256`; `ImportBatch.rows_*`;
`BenchmarkAnalytics` beta 1.20/alpha 0.02/TE 0.05/IR 0.40.

**Lệch hoặc thiếu (giữ `chờ`, ghi DO phụ trách):**

| Mã | Nội dung | DO |
| --- | --- | --- |
| F3-01 | `AiSummary.disclaimer` trong ví dụ T23 chỉ là “Chỉ mô tả, không phải khuyến nghị đầu tư.” — **không phải** câu nguyên văn `04` 3.5 | TV2 |
| F3-02 | 53 ví dụ T23 **không có ca thiếu dữ liệu** (`value=null` kèm lý do) → chưa chạy được ca T23, đang dùng fixture v1 làm kiểm tham chiếu | TV2 |
| F3-03 | Không có endpoint bật/tắt trợ lý AI (E33) | TV2 |
| F3-04 | Không thấy mã lỗi `base_currency_locked`, giới hạn watchlist, `email_failed` | TV2 |
| F3-05 | T24 FX-6 chưa có quy tắc giờ đóng cửa (có phiên/giá/phí/lô); FX-7 có `cooldown_hours=24` | TV3 |
| F3-06 | T24 chỉ có FX-1…FX-7; **FX-8 thuộc T34/V5** (đúng phạm vi, không chặn) | TV3 |

**Khi T23/T24 chốt:** chạy lại 99 dòng theo SHA đóng băng, chỉ đổi `chờ` → `đã khớp` khi truy được nguồn, cập nhật
mục 8, chạy `check_t22.py` trên **đúng ví dụ thiếu dữ liệu của T23** (hiện chưa có).

## 5. Kiểm tra

| Lệnh | Mã thoát | Kết quả |
| --- | --- | --- |
| `check_t22.py` (mặc định) | 0 | **50 mục PASS, 0 lỗi** |
| `check_t22.py --case-file …` (trong, ngoài checkout) | 0 | 50 mục PASS |
| `check_t22.py --case-file …ca-sai-mau.json` | 1 | 4 lỗi đúng kỳ vọng |
| `check_t22.py --case-file …ca-sai-thieu-reason.json` | 1 | 1 lỗi đúng kỳ vọng |
| `git diff --check bda9f2a..2ce856f` | 0 | sạch |
| `python docs/tv1/v2/kiem-tra/verify_manifest.py --mode both` | 0 | khớp **byte gốc Git**; worktree chỉ WARN EOL |

**Manifest:** `manifest-sha256.txt` liệt kê 10 tệp kỹ thuật (SRS, wireframe, ma trận, 4 script/hướng dẫn, 3 tệp ca);
**không** gồm biên bản `ban-giao-*.md` và chính manifest để tránh vòng lặp SHA. Hash tính bằng
`git cat-file -p <ref>:docs/tv1/v2/<tệp>` rồi SHA-256 — không dùng bản working tree (có thể khác EOL).

## 6. Phạm vi

Chỉ sửa hồ sơ và checker T22 trong `docs/tv1/v2/`; không đụng mã, compose, tracker, `tj_postgres` (5432),
worktree người khác. Không push — chờ DO TV1 rà; Leader giao TV3 chạy T22-QAC-1 sau khi đủ đầu vào.
