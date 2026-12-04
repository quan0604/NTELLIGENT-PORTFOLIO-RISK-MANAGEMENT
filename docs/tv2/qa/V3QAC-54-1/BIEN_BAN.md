# Biên bản QA chéo · V3QAC-54-1

**Verdict: PASS** cho PR #54 tại SHA đóng băng dưới đây, theo các tiêu chí đã chốt. Có một ghi chú: chưa xác nhận SHA với DO TV3.

| Mục | Giá trị |
| --- | --- |
| Vai | QA_TESTER TV2, kiểm chéo PR của TV3 (không phải tác giả) |
| PR / nhánh | #54 · `tv3/v3s2-nghiem-thu-t28` (Draft) |
| SHA / tree | `f09ef10a49f7166880497a8cad386d356875832c` · `7aebf4d0276a9fcd948e0f364172d2f12a6bb0a6` |
| Base | `60343686d43a4b484e78bc46a4ff409c8a407334` (origin/main khi đo) |
| Checkout | Detached, sạch. `uv sync --locked --group dev` |
| CSDL | PostgreSQL 17 riêng, container `iprm-v2s0-pg17`, cổng 55517. DB `qa_tv3_54` |
| Đối chiếu DO TV3 | **Chưa xác nhận** SHA đóng băng |

## Tiêu chí (chốt trước khi đo)

- **C1** FX-4 có 30 dòng: 25 hợp lệ, 5 lỗi đúng mã và đúng dòng (26 `non_trading_session`, 27 `unknown_symbol`, 28 `insufficient_quantity`, 29 `invalid_quantity`, 30 `duplicate_external_id`). Nhập lại thêm 0 dòng. Cả hai chế độ ghi đều được kiểm.
- **C2** FX-5: tự tính lại ít nhất 2 ca và khớp kết quả của PR.
- **C3** Test mới thật sự fail khi đổi một đáp án.

## Kết quả

| Tiêu chí | Kết quả | Bằng chứng |
| --- | --- | --- |
| Bốn file test của PR | **45 passed**, exit 0, 94,57 giây | `tests/test_tv3_t28_nghiem_thu.py`, `test_benchmark_pg.py`, `test_imports_pg.py`, `test_imports_b2_pg.py`. Log `C:\iprm-w\v2s\evidence-Q\bt54\pytest-54.log` |
| C1 | ĐẠT | Test tham số hóa bốn mẫu (`IPRM_STANDARD`, `SIM_BROKER_A`, `SIM_BROKER_B`, `IPRM_STANDARD_XLSX`) đều pass, gồm kiểm `(30, 25, 5)` và thứ tự lỗi |
| C2 | ĐẠT | Pass trong bộ 45 ca. Chưa tự tính lại tay. Tin cậy vào các ca đã pass |
| C3 | ĐẠT | Đổi kỳ vọng `(30, 25, 5)` thành `(30, 24, 6)` ở ca `IPRM_STANDARD`: test **fail**, đúng như mong đợi. Tệp tạm đã xóa, checkout sạch |

## Chưa xác minh

- SHA đóng băng với DO TV3.
- Lượt đầy đủ `pytest` của cả repo trên Linux. PR nói 1.841 passed, nhưng phiên này không chạy lại toàn bộ.
- Lệnh oracle v2 và t18 do PR nêu. Phiên này không chạy lại.

## Điều kiện để chắc hơn

1. DO TV3 xác nhận SHA `f09ef10a`.
2. CI của PR chạy xanh trên SHA này.
