# 34 · Phán quyết Leader cho V2B1-IMP-1 (LĐ-V2-09, 10, 11)

**Ngày 25/11/2026.** Trả lời báo cáo giữa chừng của agent IMPLEMENT TV2 (commit `43207460a86a3cdc337d12d1fa265196521400ba` trên `tv2/v2-b1-thi-truong-vn-da-tien-te`, nền `d512f52`). Leader chưa kiểm commit này trên remote; số liệu pytest 1133 passed và baseline 1108 passed là số agent báo.

**Kết luận chung: tiếp tục ngay phần dữ liệu VN, adapter, CLI `sync-fx` và API. Không chờ.**

## 1. Điểm 2 · `amount` của `fx_exchange` (LĐ-V2-09)

Đã đối chiếu trên `main` `d512f52`. Agent đúng: có lệch **cách ghi**, không lệch kinh tế.

| Nguồn | Nội dung |
|---|---|
| Hợp đồng (LĐ-V2-02, `openapi.yaml`) | `amount` và `fee` là **tiền nguồn** theo `fx_from`; `fx_rate` là VND trên 1 USD |
| Fixture FX-3 | sự kiện `from_currency VND`, `to_currency USD`, `amount "10000"`, `rate "25400"`. Hồ sơ tay: "đổi **10.000 USD** tại 25.400". Nạp trước 254.000.000 VND và mua 50 XYZ giá 100 USD, nên tiền đích phải là 10.000 USD |

Nếu hiểu `amount=10000` là VND thì chỉ được 0,39 USD và lệnh mua 50 XYZ sẽ thiếu tiền. Vậy trong fixture, `amount` là **số tiền đích**.

**Phán quyết:** giữ hợp đồng V1 (đã ghim, QA qua) và **không sửa fixture, không sửa đáp án**.
- Engine và API theo hợp đồng: `amount` là tiền nguồn.
- Bài kiểm FX-3 ở mức API/engine **dịch** sự kiện fixture sang yêu cầu hợp đồng bằng một hàm nhỏ trong test: `amount_source = amount_target × rate` (254.000.000 VND, `fx_from=VND`, `fx_to=USD`, `fx_rate=25400`). Kết quả kinh tế giống hệt: VND 0, USD 10.000,00.
- Ghi quy tắc dịch này vào `docs/hop-dong/fx-examples-map.md` hoặc tài liệu kiểm của B1 (một dòng), và vào báo cáo bàn giao.
- Leader sẽ nhờ DO TV3 thêm một dòng ghi chú trong `hand-calculations.md` ở chặng của TV3. Không chặn B1.

## 2. Điểm 1 · `x-status` các endpoint mới (LĐ-V2-10)

Checker `kiem_tra_mau.py` buộc endpoint `x-status: implemented` phải khớp route đang chạy (dòng 559). Nên khi B1 bật route, phải đổi `planned` thành `implemented`. Đó là **siêu dữ liệu, không phải đổi hợp đồng**.

**Phán quyết:** được phép, trong chính PR B1, với các ràng buộc:
- Chỉ các endpoint B1 thực sự làm: `/exchanges`, `/exchanges/{mic}/sessions`, `/fee-schedules`, `/fx-rates`, `/admin/fx-sync`. Không bật endpoint của B2–B5.
- `git diff` của `openapi.yaml` và `mau/v2.json` chỉ chứa dòng `x-status` và ghi chú "Runtime v1 chưa…" cần cập nhật. **Không đổi schema, tên trường, mã lỗi hay ví dụ.**
- Nếu bắt buộc phải đổi schema thì **dừng và hỏi DO**, kèm lý do.
- QA TV1 kiểm diff này như một tiêu chí riêng.

## 3. Điểm 4 · Mã trùng giữa nhiều sàn (LĐ-V2-11)

`transactions.py:176` dùng `scalar()` theo `symbol`. Sau 0006 cùng một mã có thể ở nhiều sàn, đó là lỗi chắc chắn nếu không xử lý.

**Phán quyết:** thuộc phạm vi B1, là tiêu chí bắt buộc.
- Khi yêu cầu chỉ có `symbol` mà khớp nhiều hơn một sàn: trả **422 `ambiguous_symbol`** theo LĐ-V2-01, `details` liệt kê các `exchange` ứng viên. Khi có `asset_id` hoặc `exchange` thì phân giải đúng.
- Rà **mọi** chỗ tìm asset theo `symbol` bằng `scalar()`/`first()` trong `backend/app` (giao dịch, giá, định giá, danh mục theo dõi nếu có). Liệt kê trong báo cáo và có test cho từng chỗ.
- Đường v1 (một sàn cho mỗi mã) giữ nguyên kết quả. FX-0 demo-flow 67/67 phải PASS.

## 4. Điểm 3 và các điểm khác

- **Cổng 5434:** chấp nhận. Không đụng `iprm-t23-pg` (5433) và `tj_postgres` (5432).
- **Ba test đổi `NYSE` → `XNYS`:** chấp nhận vì FK tới `exchanges.mic`. Ghi vào danh sách "ca đề xuất cho QA". Nếu API v1 từng nhận `NYSE` thì ghi rõ cách xử lý tương thích (ánh xạ hay lỗi 422 có thông báo) và có test.
- **Chưa chạy demo-flow 67/67 và F-02:** phải chạy trước khi bàn giao QA.
- **Đóng băng SHA:** `43207460…` là ứng viên dở dang, **chưa giao QA**, nên được tiếp tục commit. Chỉ khi bàn giao đủ thì SHA mới đóng băng.
- **Tài nguyên cần dọn** (container `iprm-v2b1-impl-pg`, hai worktree `C:\iprm-v2b1-*`): giữ cho tới khi B1 merge. Agent dọn dẹp đã được dặn không đụng các stack `iprm-v2b1-impl-*`.

## 5. Còn phải làm để bàn giao B1

Dữ liệu 20 mã VN mô phỏng và lịch VN demo; adapter giá VN và adapter tỷ giá dạng fixture; CLI `sync-fx`; endpoint ở mục 2; tiêu chí mục 3; chạy `oracle.py` FX-1…7, `kiem_tra_mau.py`, pytest, demo-flow 67/67, F-02; kiểm nâng cấp/downgrade 0006 trên DB chứa dữ liệu T18; push và báo CI run, SHA 40, manifest SHA-256.
