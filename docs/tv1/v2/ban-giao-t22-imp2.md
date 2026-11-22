# Bàn giao T22-IMP-2 · Xử lý phát hiện IMP-1, đồng bộ T23/T24

**Task:** T22-IMP-2 (IPRM v2, đợt 1) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-1 (giữ nguyên, tái hiện được) | `789cd9070a8f4ae5581b7cefbd0a27c322f8fb50` · cây `28ca96a6550062752e0272a750cab86bbc852c51` |
| Ứng viên nội dung IMP-2 | `4f2fe4a9d0ccdd90ce08efe701321fcb5c4ebb17` · cây `48202bea008a577c9cf14a49215a834c810abe9d` |
| Commit bàn giao | commit kế tiếp chứa tệp này + `manifest-sha256.txt`; lấy SHA 40 bằng `git log -1 --format=%H` |
| T23 đầu vào | **chưa bàn giao** — chưa có `openapi.yaml` 2.0.0 / `mau/*.json`; chưa có SHA đóng băng |
| T24 đầu vào | **chưa bàn giao** — chưa có đặc tả chốt / fixture FX-1…FX-8; chưa có SHA đóng băng |

## 1. Việc 1 — sửa mô tả `holdings.cash`

**Phát hiện (đã sửa):** mô tả IMP-1 sai. Client v1 đọc `holdings.cash` **trực tiếp như số Decimal**; thêm
`cash_amount` riêng **không** giữ được tương thích nếu `cash` đổi thành mảng, vì client v1 vẫn đọc `cash`.

| Nơi sửa | Nội dung |
| --- | --- |
| `srs-luong-nguoi-dung-v2.md` mục 1.1 (mới) | Sự thật hợp đồng v1; ba phương án A (giữ `cash` Decimal + thêm `cash_by_currency[]` — khuyến nghị), B (`cash[]` mảng — breaking), C (`cash` object — breaking); ba ca đối chiếu |
| `wireframe-v2.md` SCR-V2-03 | UI v2 đọc `cash_by_currency[]`; `cash` là số quy đổi cho client v1; ba ca hiển thị (rỗng `0,00 USD`, có giao dịch `498,00 USD`, đa tiền tệ) |
| `ma-tran-truong-ui-api.md` | `MT-03-02` = `cash` Decimal (hợp đồng client v1); `MT-03-03/04` = `cash_by_currency[]`; `MT-03-05` = `cash_amount` **không dùng để giữ tương thích**; thêm `MT-03-21` = `cash_total_base`; `MT-04-04` đổi sang `cash_by_currency[].amount`; mục 6 = ba ca |

Trạng thái quyết định: **chờ T23** (TV2 chốt A/B/C + ví dụ `holdings.json`). TV1 đề xuất **A**.

## 2. Việc 2 — rà 112/144 dòng "chờ"

- Đã gắn nguồn cụ thể cho **112 dòng** (mỗi dòng ghi `chờ T23 · <operation> + <tệp ví dụ>` hoặc `chờ T24 · <fixture>`).
- Ma trận mục 5: bản đồ theo nhóm (danh mục/định giá, giao dịch, nhập sao kê, chỉ số, theo dõi, cảnh báo,
  giao dịch giấy, báo cáo, AI) + DO phụ trách (TV2/TV3).
- Ưu tiên đã xử lý: bật/tắt AI (`MT-07-01`, **E33 chưa có endpoint → chặn, đề nghị `PATCH /profile`**);
  dẫn nguồn từng câu (`MT-20-03/04`); hạn mức AI (`MT-20-08`, `MT-07-03`); mã lỗi khóa tiền cơ sở (`MT-02-04`);
  giới hạn watchlist (`MT-10-02`); lỗi email (`MT-14-03`); lịch và giờ đóng cửa sàn (`MT-06-*`, `MT-17-03`,
  T24 FX-6). **FX-8** giữ phạm vi T34/V5.
- Ma trận mục 7: **8 điểm chưa có căn cứ**, ghi rõ dòng, đầu vào còn thiếu và DO phụ trách.

## 3. Việc 3 — ca thiếu dữ liệu T22-MD-01

- `check_t22.py` thêm `--case-file`: đọc **đúng tệp JSON trong lệnh** (mặc định ca T22-MD-01).
- Kiểm: `null` phải kèm `status` thiếu dữ liệu **và** `reason`; `0.00` hợp lệ phải giữ `status=ok` và hiển thị
  là 0; `missing_prices_total` khớp số phần tử; `data_status` đúng khi có thiếu giá.
- **Chưa có ví dụ T23** → ca v1 (`docs/hop-dong/mau/rui-ro.json`, case *“Thiếu một giá…”*) là **kiểm tham chiếu**;
  khi T23 giao, chạy `--case-file` trỏ tệp T23 tương ứng.
- Chứng minh checker không "pass rỗng": `ca-sai-mau.json` (null nhưng `status=ok`) → **exit 1** với 4 lỗi.

## 4. Kiểm tra

| Lệnh | Mã thoát | Kết quả |
| --- | --- | --- |
| `python docs/tv1/v2/kiem-tra/check_t22.py` | `0` | **48 mục PASS, 0 lỗi** |
| `python docs/tv1/v2/kiem-tra/check_t22.py --case-file docs/tv1/v2/kiem-tra/ca-sai-mau.json` | `1` | **FAIL đúng 4 lỗi** (MDD null/status ok, data_status sai, tổng lệch, cash_weight null/status ok) |
| `git diff --check 789cd90..4f2fe4a` | `0` | không lỗi khoảng trắng |
| `python docs/tv1/v2/kiem-tra/verify_manifest.py --mode both` | `0` | manifest khớp **byte gốc Git**; worktree chỉ lệch EOL |

**Hash trên byte gốc Git (tránh LF/CRLF):** `verify_manifest.py` đọc blob bằng
`git cat-file -p <ref>:docs/tv1/v2/<tệp>` rồi băm SHA-256, so với `manifest-sha256.txt`. Bản working tree có thể
khác do `.gitattributes` chuyển EOL — script chỉ cảnh báo `WARN` cho chế độ worktree, không dùng để chấp nhận.

## 5. Tệp thay đổi trong IMP-2

| Tệp | Thay đổi |
| --- | --- |
| `srs-luong-nguoi-dung-v2.md` | thêm mục 1.1 + ba ca cash |
| `wireframe-v2.md` | hợp đồng cash ở SCR-V2-03 |
| `ma-tran-truong-ui-api.md` | sửa 5 dòng cash, thêm 1 dòng, 112 nguồn, mục 5/6/7 |
| `kiem-tra/check_t22.py` | `--case-file`, kiểm null/0, kiểm dòng "chờ" có nguồn artifact |
| `kiem-tra/ca-sai-mau.json` | ca sai chứng minh checker FAIL |
| `kiem-tra/fill_t23_sources.py` | ghi nguồn T23/T24 cho dòng "chờ" (tái lập được) |
| `kiem-tra/verify_manifest.py` | kiểm SHA-256 trên blob Git |
| `kiem-tra/ghi-chu-ca-thieu-du-lieu.md` | cách chạy `--case-file` |

## 6. Phát hiện còn mở

| Mã | Nội dung | DO | Trạng thái |
| --- | --- | --- | --- |
| F2-01 | Thiếu endpoint bật/tắt trợ lý AI (E33) | TV2 | **chặn** — cần bổ sung ở T23 |
| F2-02 | Phương án `cash` A/B/C chưa chốt | TV2 | chờ T23, TV1 đề xuất A |
| F2-03 | 8 điểm chưa có căn cứ (mã lỗi, email, phí, chỉ số, lệnh giấy) | TV2 · TV3 | chờ T23/T24 |
| F2-04 | 112 dòng đã gắn nguồn nhưng chưa có ví dụ thật | TV2 · TV3 | chờ bàn giao SHA |
| F2-05 | FX-8 (gói dữ kiện + 40 ca) thuộc T34/V5 | TV3 | ngoài phạm vi T22 |
