# 31 · Phán quyết LĐ-V2-06 · trạng thái cấp response của FX-5 phẳng

**Ngày 25/11/2026 · Leader.** Trả lời hồ sơ 52 của DO TV2 (đề nghị chốt D-1 của T24-QAC-4).

## 1. Đã xác minh trên remote lúc 25/11

| Mục | Kết quả |
|---|---|
| `main` | `f72e384741c9ee42bb153a47376990457fc70141`, chưa có merge v2 |
| PR #38 | đầu `f1daf561ff987cb8cc43936db178f6de023c937a`, MERGEABLE (trước đó là `c0cb28b`; DO TV2 đã thêm 4 commit: `4ad0dad`, `4612f5a`, `0dcd975` của T23-IMP-9 và `f1daf56` của T23-IMP-10) |
| Nhánh T24 | `tv3/t24-imp5-fx6-cutoff` = `86d91ded1c52284bed045ec0f67e831124d7627a` |
| T23 chứa tệp T24 | không (`docs/tv3/v2` = 0 tệp trong `f1daf56`) |

Ba nguồn của IP-13, tôi đọc trực tiếp bằng Git:

| Nguồn | Giá trị | Vị trí |
|---|---|---|
| Oracle T24 | `status="partial"`, `reason="zero_variance"`; `beta_status` undefined, `tracking_error_status` ok, `information_ratio_status` undefined | `docs/tv3/v2/oracle.py:538-542` |
| Nhãn fixture T24 | `flat_status = "undefined/zero_variance"` | `docs/tv3/v2/fixtures/fx5_benchmark.json:169` |
| Ví dụ hợp đồng T23 | `status "ok"`, `reason null`; `beta null`, `alpha null`, `tracking_error "0.00000000"`, `information_ratio null`; `beta_status` undefined, `tracking_error_status` ok | `docs/hop-dong/mau/v2.json` ví dụ ca phẳng |
| Bảng ánh xạ T23 | `undefined/zero_variance/25` | `docs/hop-dong/fx-examples-map.md:24` |
| Schema T23 | `status` chỉ nhận `ok`, `insufficient_data`, `undefined`. **Không có `partial`.** Có `*_status` theo từng chỉ số, **không có** trường `*_reason` theo từng chỉ số | `openapi.yaml` `BenchmarkAnalytics` |
| Đặc tả T24 §4 và mục 324 | Chỉ ấn định trạng thái theo từng chỉ số. Không ấn định trạng thái cấp response | `Ke_hoach_v2/02_Dac_ta_nghiep_vu_v2.md:186-189, 324` |

Kết luận: không có nguồn nào sai về số liệu. Chỉ có ba cách ghi nhãn cho cùng một kết quả. Nguồn duy nhất bị ràng buộc bởi hợp đồng đã ghim là ví dụ T23, và nó khớp với schema.

## 2. Phán quyết

**LĐ-V2-06.** Tôi chọn đề xuất của DO TV2, giữ mốc hợp đồng V1.

1. Cấp response: `status` khác `ok` chỉ khi **không tính được phép phân tích**. Ca FX-5 phẳng có đủ 25 quan sát nên tính được: `status="ok"`, `reason=null`, `observations=25`.
2. Cấp chỉ số giữ nguyên: `beta` và `alpha` là null với `undefined`; `tracking_error` là `0.00000000` với `ok`; `information_ratio` là null với `undefined`; `excess_return` là `0.00000000` với `ok`.
3. Ca 19 quan sát giữ `insufficient_data/insufficient_observations` ở cả cấp response và cấp chỉ số.
4. **Không thêm `partial` vào enum.** Thêm là đổi schema đã ghim, kéo theo TV1 sửa giao diện và QA lại.
5. Công thức, số liệu 25 quan sát, ngưỡng 20 cặp không đổi. Đây là quy ước ghi nhãn, không phải công thức, nên Leader chốt được. DO TV3 chỉ cần phản đối nếu thấy sai về toán.

Lý do chọn `ok` thay vì `partial` hay `undefined`: giao diện đọc cấp response để biết có vẽ biểu đồ và bảng hay không. Ca phẳng vẫn có chuỗi chỉ số và TE hợp lệ nên phải vẽ được. `undefined` ở cấp response sẽ che mất TE và dễ làm giao diện ẩn cả khối.

## 3. Việc phát sinh

### T24-IMP-6 · IMPLEMENT TV3 (phiếu nhỏ)

- Nền: `86d91ded1c52284bed045ec0f67e831124d7627a`.
- Sửa nhãn cấp response của ca phẳng trong `oracle.py`, `answers`, ghi chú đặc tả và manifest: `partial/zero_variance` → `ok/null`. Giữ nguyên các `*_status` theo chỉ số.
- Đổi nhãn `flat_status` trong `fx5_benchmark.json` để nói rõ đó là trạng thái của `beta` (ví dụ `flat_beta_status`) và thêm khoá cấp response `flat_response_status = "ok/null"`. Nếu đổi tên khoá làm hỏng bất kỳ kiểm tra nào, giữ tên cũ và chỉ sửa ghi chú.
- Ca 19 quan sát và mọi con số của FX-1…FX-7 không đổi. Chạy oracle FX-1…7 và kiểm tệp băm. Bằng chứng: diff `answers` chỉ chứa nhãn ca phẳng.
- Bàn giao SHA mới và tree. **Từ lúc bàn giao, đóng băng SHA.**

### T23-IMP-11 · IMPLEMENT TV2 (phiếu nhỏ, sau T24-IMP-6)

- Chỉ sửa `docs/hop-dong/fx-examples-map.md`: dòng FX-5 phẳng thành `ok/null/25`, tách riêng `beta_status`, `tracking_error_status`, `information_ratio_status`, và đổi SHA T24 ở dòng đầu bảng sang SHA của T24-IMP-6.
- Không sửa `openapi.yaml`, `mau/v2.json` hay ví dụ nào khác. Phải chứng minh bằng diff: đúng 1 tệp so với `f1daf56`.
- Dòng ghi chú của bảng không được nói rằng có trường `*_reason` theo từng chỉ số, vì schema V1 không có. Ghi: "nguyên nhân `zero_variance` theo đặc tả T24, chưa có trường reason riêng theo chỉ số".
- Đưa vào **nhánh PR #38**, không mở PR riêng. Đầu PR #38 sẽ đổi sang SHA mới. Mốc hợp đồng V1 xác định lại là: schema và ví dụ giữ nguyên tree của `f1daf56`, chỉ riêng tệp bảng ánh xạ được đổi.

### T24-QAC-5 · tái kiểm phần chênh lệch

- QA TV2 chỉ chạy lại IP-13 và kiểm diff đúng phạm vi. 16 điểm đã PASS thừa hưởng từ QAC-4 vì tree không đổi ngoài hai thay đổi trên.
- Nếu PASS, DO TV2 ban hành verdict tích hợp rồi trình Leader.

### Thứ tự merge B0 (không đổi)

T24 (SHA của IMP-6) → PR #38 (SHA của IMP-11) → PR tracker backend. Merge chỉ bằng merge commit, chỉ khi Chủ dự án ra lệnh.

## 4. Ghi chú đưa vào B2, không chặn B0

- **N-4:** hợp đồng V1 có `beta_status` nhưng không có `beta_reason` hay `information_ratio_reason`. Khi làm E4 ở B2, DO TV2 quyết định có thêm các trường reason theo chỉ số dưới dạng bổ sung tùy chọn (`additionalProperties: true` đã cho phép) hay không, và báo TV1 trước khi tới chặng giao diện.
- N-1/N-2/N-3 của DO TV2 vẫn là ghi chú ngoài phạm vi chặn.

## 5. Còn chờ Leader (hồ sơ 51)

Bốn mục MT-06-04, MT-06-09, MT-06-10, MT-09-01 cần xác nhận trạng thái quản trị. Tôi chưa chốt trong lượt này vì phải đối chiếu theo đúng ID và SHA với bảng 10 dòng của T22. Sẽ trả lời trong lượt kế tiếp.

---

## Tin gửi DO TV2

> **Leader → DO TV2 · LĐ-V2-06 (hồ sơ 31)**
> Đã đối chiếu `oracle.py:538`, `mau/v2.json`, `fx-examples-map.md:24` và `openapi.yaml` `BenchmarkAnalytics` trên Git. Tôi chốt theo đề xuất của DO: FX-5 phẳng đủ 25 quan sát có `status=ok`, `reason=null` ở cấp response. Cấp chỉ số giữ `beta` và IR là `undefined/zero_variance`, TE là `0.00000000/ok`. Không thêm `partial` vào enum.
> Việc của DO: (1) sau khi TV3 bàn giao T24-IMP-6, ra phiếu T23-IMP-11 chỉ sửa `docs/hop-dong/fx-examples-map.md` (dòng FX-5 phẳng và SHA T24), chứng minh diff đúng 1 tệp so với `f1daf56`, đưa vào nhánh PR #38; (2) giao T24-QAC-5 chỉ kiểm lại IP-13 và phạm vi diff; (3) khi PASS, trình tôi verdict tích hợp. Thứ tự merge giữ nguyên: T24 → #38 → PR tracker, và chỉ merge khi Chủ dự án ra lệnh.
> Ghi chú: schema V1 không có trường `*_reason` theo chỉ số, nên dòng ghi chú bảng chỉ được nói nguyên nhân theo đặc tả T24. Việc có thêm trường reason hay không để DO quyết ở B2 (E4), báo TV1 trước.
> Bốn mục MT-06-04, MT-06-09, MT-06-10, MT-09-01 tôi sẽ trả lời lượt sau.

## Tin gửi DO TV3

> **Leader → DO TV3 · giao T24-IMP-6 (hồ sơ 31)**
> QA tích hợp T24-QAC-4 đạt 16/17 điểm trên T24 `86d91de`. Điểm IP-13 lệch vì ca FX-5 phẳng được ghi ba kiểu: oracle `partial/zero_variance`, ví dụ T23 `ok/null`, bảng ánh xạ `undefined/zero_variance`. Schema T23 chỉ cho `status` nhận `ok`, `insufficient_data`, `undefined`.
> Quyết định LĐ-V2-06: cấp response của ca phẳng đủ 25 quan sát là `ok/null`; cấp chỉ số giữ `beta` và IR `undefined/zero_variance`, TE `0.00000000/ok`. Không thêm `partial`. Không đổi công thức, số liệu hay ca 19 quan sát. Nếu DO thấy sai về toán thì phản đối kèm căn cứ, còn nếu chỉ là cách ghi nhãn thì làm theo.
> Phiếu T24-IMP-6, nền `86d91ded1c52284bed045ec0f67e831124d7627a`: sửa `oracle.py`, `answers`, ghi chú đặc tả và manifest từ `partial/zero_variance` sang `ok/null` cho ca phẳng; làm rõ nhãn `flat_status` trong `fx5_benchmark.json` là trạng thái của beta (hoặc thêm khoá `flat_response_status`). Chạy oracle FX-1…7, kiểm băm tệp, chứng minh diff `answers` chỉ chứa nhãn ca phẳng. Bàn giao SHA mới và tree rồi đóng băng. Gửi DO TV2 và tôi.
