# Bàn giao T22-IMP-1 · SRS v2, wireframe v2, ma trận trường UI ↔ API

**Task:** T22-IMP-1 (IPRM v2, đợt 1) · **Vai:** TV1 · **Mốc:** cuối tuần 2 (06/12/2026 +07)
**Nhánh:** `tv1/t22-luong-wireframe-v2` · **Nền:** `main` @ `f72e384741c9ee42bb153a47376990457fc70141`
(đã kiểm `origin/main` trước khi tạo nhánh; SHA không đổi so với phiếu task)

| Mục | Giá trị |
| --- | --- |
| Commit tài liệu (A) | `caa59d029d6a8ad7cd02e684ddd4ed0bb3c5cc4c` |
| Cây Git của A | `bc16325fc89179c1c644b7e17ba4a0260a9f6e78` |
| Commit bàn giao (B) | xem `git log -1` — chỉ thêm tệp bàn giao + manifest |
| T23/T24 đầu vào | **chưa bàn giao**: chưa có OpenAPI 2.0.0, JSON examples hay fixture FX-1…FX-8 → ghi nhãn `chờ T23/T24` |

## 1. Tệp bàn giao

| Tệp | Nội dung | Số dòng |
| --- | --- | --- |
| `docs/tv1/v2/srs-luong-nguoi-dung-v2.md` | SRS v2: 8 use case UC-V2-01…08 | 381 |
| `docs/tv1/v2/wireframe-v2.md` | Wireframe: 21 màn hình (14 mới, 7 sửa), trạng thái, miễn trừ, hạn mức AI | 326 |
| `docs/tv1/v2/ma-tran-truong-ui-api.md` | Ma trận trường: 143 dòng, 33 endpoint | 329 |
| `docs/tv1/v2/kiem-tra/check_t22.py` | Script kiểm hồ sơ (44 mục) | 211 |
| `docs/tv1/v2/kiem-tra/ca-thieu-du-lieu-risk.json` | Ca thiếu dữ liệu T22-MD-01 | 96 |
| `docs/tv1/v2/kiem-tra/ghi-chu-ca-thieu-du-lieu.md` | Giải thích ca + ánh xạ wireframe | 36 |

## 2. Kết quả kiểm

| Lệnh | Kết quả |
| --- | --- |
| `python docs/tv1/v2/kiem-tra/check_t22.py` | **44 mục PASS, 0 lỗi**, exit `0` |
| `git diff --check` (commit A) | exit `0` |
| FX-0 tham chiếu: `demo-flow.ps1` trên stack G5 `5320257` (`https://localhost:8444`) | **67/67 bước PASS**, exit `0` |

**Về FX-0:** `git diff 5320257..f72e384` chỉ có `docs/` và `Ke_hoach_v2/` (0 tệp mã), nên mã trên nhánh này
trùng mã G5 đã nghiệm thu; lượt `demo-flow` ở trên là kiểm tham chiếu tại chỗ. FX-0 bắt buộc vẫn do CI chạy
trên PR theo `08` mục 1.

## 3. Nội dung đã thể hiện theo phiếu T22

- **SRS:** đủ 8 nhóm luồng, mỗi luồng có tác nhân, tiền điều kiện, luồng chính, bảng lỗi, hậu điều kiện,
  màn hình/API, tiêu chí nghiệm thu và điểm `chờ T23/T24`.
- **Wireframe:** Dashboard có tiền mặt **theo loại tiền**, NAV theo **tiền cơ sở**, tách **lãi do giá** và
  **lãi do tỷ giá**; chi tiết danh mục có cột **Sàn** và **Tiền**, thêm tỷ giá/GT quy đổi/T+2 (chỉ hiển thị).
  Mỗi màn hình ghi trạng thái đang tải/rỗng/lỗi/thiếu dữ liệu, phân biệt `0` với `—`, ghi `as_of`, nguồn giá
  và nhãn **“Dữ liệu mô phỏng”** theo `is_simulated`; hạn mức **20 lượt/người/ngày** và lỗi 429/422/503;
  câu miễn trừ **nguyên văn** tại 4 vị trí (SCR-V2-07/19/20/21) và phần tóm tắt AI trong PDF.
- **Ma trận:** 143 dòng trường, 33 endpoint (E1–E33), mỗi dòng có ID `MT-xx-nn`, endpoint, JSON path, kiểu,
  đơn vị, nullable, cách hiển thị, nguồn ví dụ/fixture và trạng thái `v1/mới/sửa/chờ`.
  111 dòng mang nhãn `chờ T23/T24` (chưa có ví dụ v2). Bốn điểm ưu tiên đã rà:
  1. `Holdings.cash` → mảng theo loại tiền, giữ `cash_amount` deprecated cho client v1 (`MT-03-02…05`);
  2. thao tác **bật trợ lý AI** (`MT-07-01`) — endpoint chưa có trong khung `03`;
  3. **dữ kiện dẫn nguồn** (`MT-20-03/04`);
  4. **số lượt AI còn lại** (`MT-20-08`, `MT-07-03`).
- **Ca thiếu dữ liệu:** MDD `null` + `missing_prices` hiện “—” kèm lý do, trong khi tỷ trọng tiền mặt `0,00%`
  (status `ok`) vẫn là số thật; nhãn mô phỏng và `as_of` hiện đúng. Đầu vào lấy từ ví dụ hợp đồng v1 tương
  đương, sẽ thay bằng ví dụ T23 khi bàn giao (ghi rõ trong `ghi-chu-ca-thieu-du-lieu.md`).

## 4. Phát hiện còn mở

| Mã | Nội dung | Đề xuất |
| --- | --- | --- |
| F-T22-01 | Khung `03` **thiếu endpoint bật/tắt trợ lý AI**; UI cần hành động này (UC-V2-08, SCR-V2-07) | TV2 bổ sung ở T23 (ví dụ `PATCH /profile` có `assistant_enabled`) |
| F-T22-02 | `Holdings.cash` đổi cấu trúc là **breaking** với client v1 | Chốt ví dụ `cash[]` + `cash_amount` deprecated + test tương thích ở T23/T26 |
| F-T22-03 | 111/143 dòng chưa có ví dụ/fixture v2 | Cập nhật ma trận ngay khi T23/T24 bàn giao; `check_t22.py` chặn nếu dòng `chờ` thiếu nhãn |
| F-T22-04 | Mã lỗi `base_currency_locked`, giới hạn watchlist, lỗi email chưa có trong khung | Chốt mã lỗi ở T23 (Q-T22-01, Q-T22-04) |
| F-T22-05 | Chưa chốt `calendar=union|primary` và giờ đóng cửa sàn (T24) | TV3 chốt ở T24 (Q-T22-05, Q-T22-06) |

## 5. Giới hạn phạm vi

Chỉ thêm tài liệu dưới `docs/tv1/v2/`; **không** sửa mã, compose, dữ liệu, tracker; không đụng `tj_postgres`
(5432) hay stack của người khác. Không push — chờ DO TV1 rà bàn giao và Leader giao TV3 QA chéo trên SHA
đóng băng.
