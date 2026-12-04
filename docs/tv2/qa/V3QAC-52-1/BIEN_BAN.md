# Biên bản QA chéo · V3QAC-52-1

**Verdict: PASS** cho PR #52 tại SHA đóng băng dưới đây, theo các tiêu chí đã chốt. CA-T24-01 và CA-T24-02 vẫn mở, đúng như hồ sơ đã ghi.

| Mục | Giá trị |
| --- | --- |
| Vai | QA_TESTER TV2, kiểm chéo PR của TV3 (không phải tác giả) |
| PR / nhánh | #52 · `tv3/v3s0-tiep-nhan` (Draft) |
| SHA / tree | `634021f2d4a1f31a6d47d4fb136bc4ba10a02060` · `1b6706eb351895f619023e0e7157b4b03e4e93ce` |
| Base | `60343686d43a4b484e78bc46a4ff409c8a407334` (origin/main khi đo) |
| Checkout | Detached, sạch |
| Đối chiếu DO TV3 | **Chưa xác nhận** SHA đóng băng |

## Tiêu chí (chốt trước khi đo)

- **C1** Hồ sơ nghiệm thu khớp bằng chứng.
- **C2** Lệnh trong docstring của `docs/tv3/v2/qd9_bench.py` chạy được.
- **C3** CA-T24-01 và CA-T24-02 ghi trạng thái trung thực.

## Kết quả

| Tiêu chí | Kết quả | Bằng chứng |
| --- | --- | --- |
| C1 | ĐẠT (CA-T24-01) | Hồ sơ ghi `cash_fx_gain_base` vắng khỏi phản hồi API, trong khi đặc tả, OpenAPI và mẫu v2 đều có trường này. Đã kiểm trong repo ở SHA này: `cash_fx_gain_base` chỉ xuất hiện trong `Ke_hoach_v2/02`, `docs/hop-dong/openapi.yaml`, `docs/hop-dong/mau/v2.json`, `docs/hop-dong/fx-examples-map.md`. Không xuất hiện trong `backend/`. Khớp với hồ sơ |
| C1 | CHƯA KIỂM | CA-T24-02 (văn bản quy chế, phụ lục) cần truy cập nguồn bên ngoài. Phiên QA không kiểm lại nguồn |
| C2 | ĐẠT | `cd backend; PYTHONPATH=.; uv run --locked python ../docs/tv3/v2/qd9_bench.py --runs 3` exit 0. Các lượt: 11,56 s, 10,52 s, 10,22 s. Trung vị **10,52 s**, ngưỡng 20 s, pass. Warm-up 12,0 s. Lưu ý: docstring dùng `$env:PYTHONPATH` (PowerShell), phiên này dùng cú pháp bash tương đương |
| C3 | ĐẠT | Hồ sơ ghi CA-T24-01 "Lệch, báo Leader và DO TV2" và CA-T24-02 "Chưa xác minh toàn văn và phụ lục". Hai trạng thái này khớp với bằng chứng kiểm trong repo (C1 ở trên) |

Log benchmark: `C:\iprm-w\v2s\evidence-Q\bt52\qd9-bench.log`.

## Chưa xác minh

- SHA đóng băng với DO TV3.
- CA-T24-02: nguồn VNX bên ngoài không được kiểm lại.
- Pytest không chạy trên PR này (PR chỉ có tài liệu và một script).
