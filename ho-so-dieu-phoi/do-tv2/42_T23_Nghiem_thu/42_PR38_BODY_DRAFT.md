# PR #38 · T23 · Hợp đồng v2, F-02 và TLS

> **DRAFT — DO NOT MERGE.** Head hiện tại `c0cb28b`; PR giữ OPEN chờ Leader quyết định 4 dòng `MT-06-04/09/10`, `MT-09-01` và phạm vi test/CI. Không merge trong lượt DO TV2.

## Thông tin

| Trường | Giá trị |
|---|---|
| PR | #38 · https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/38 |
| Head | `c0cb28b327fda6132acfd9b21604e29be28753ee` |
| Tree | `0c828f69eabc721f451eca674658c312d7c52d54` |
| Base | `main` @ `f72e384741c9ee42bb153a47376990457fc70141` |
| Parent | `0507b795dd2947d26c980c3372feb3697c4df530` |
| CI | Run #45411107444 — **success 3/3**, merge ref `559ef142668390beac0609a05349d86c6b48190d` |

## Nội dung

- **TLS:** bỏ toàn bộ bypass xác thực chứng chỉ trong `deploy/demo-flow.ps1` (`ServerCertificateValidationCallback`, `SkipCertificateCheck`). CI trust chứng chỉ edge qua `SSL_CERT_FILE`/`SSL_CERT_DIR`, tiến trình demo được giới hạn và dọn sau bước.
- **F-02 / MT-16-04:** `joinPaperGroup` trả `portfolio_id` đúng nhóm/người gọi; join lặp A giữ nguyên; người ngoài nhóm 404, không lộ portfolio.
- **MT-16-03:** `join_code` có trong response tạo/tham gia nhóm.
- **MT-08-02:** `uploadImport.response.id` khớp `commitImport.batch_id`, cùng danh mục.
- **MT-17-05:** FX-6 B2 150/lô 100 trả **201 rejected/invalid_lot_size**, không fill; `fill_price`/`transaction_id` null.
- **Hợp đồng/ví dụ:** cập nhật `openapi.yaml`, `mau/v2.json`, `fx-examples-map.md`, `Ke_hoach_v2/03_Hop_dong_API_v2.md`; thêm `kiem_tra_f02_mt1604.py`.
- **Planned:** `createPaperOrder`, `listPaperOrders`, `getPaperLeaderboard` giữ `x-status: planned`, `x-task: T32`; F-02 kiểm ở mức hợp đồng/ví dụ, không phải runtime.

## Kiểm chứng

| Hạng mục | Kết quả |
|---|---|
| Backend, hợp đồng, FX-0 tĩnh | **success** — checker 65/161/200/24; pytest **1108 passed**; T18 oracle; worker smoke success/fail/SQL |
| Frontend | **success** — 82 tests / 10 files |
| FX-0 demo-flow 67/67 | **success** — **67/67 PASS**, exit 0; trusted cert; untrusted + wrong-host rejected |
| TLS probes | **PASS** — `Untrusted certificate rejected`, `Hostname mismatch rejected` |
| T23-QAC-6 (TV1) | **PASS** cho TLS/F-02/CI; T23-04 PASS, T23-08 PASS |
| F-02 checker | **PASS**; cutoff 33/33; T24 oracle PASS |
| Manifest | T23 18/18; T22 21/21; T24 16/16 |

**Lịch sử:** T23-QAC-5 `FAIL` trên `0507b79` do bypass TLS diện rộng — đã được thay bằng `c0cb28b`. Không dùng QAC-5 FAIL cho head hiện tại.

## Điều kiện còn mở

1. Leader chốt `MT-06-04` (asset_id vs symbol+exchange), `MT-06-09` (`fx_from/fx_to/fx_rate`, phí), `MT-06-10` (`shortfall`/`currency`), `MT-09-01` (`file_name`/`created_at`) hoặc chấp thuận defer.
2. Leader ghi nhận phạm vi `deploy/demo-flow.ps1` là test/CI, không mở rộng runtime.
3. 12 dòng ngoài F-02 tiếp tục theo owner (T24/T34/V5/planned); Sàn/Tiền v2 và giao dịch giấy T32 vẫn planned.
4. Merge do người được ủy quyền thực hiện sau quyết định; nếu head đổi, chạy lại CI và rà QAC-6/F-02.

## Checklist

- [x] Head/tree/base khớp PR
- [x] CI 3/3 success đúng head
- [x] TLS bypass đã gỡ; CA test được giới hạn
- [x] F-02 10 dòng PASS; 4 dòng Leader mở
- [x] Manifest T22/T23/T24 đã kiểm
- [ ] Leader chốt 4 dòng / defer
- [ ] Người được ủy quyền merge

*Không merge trong lượt này. Biên bản đầy đủ: `42_T23_BIEN_BAN_NGHIEM_THU.md`.*
