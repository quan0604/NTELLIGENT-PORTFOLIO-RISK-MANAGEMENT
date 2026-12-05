# Hồ sơ nghiệm thu T24 của DO TV3

| Mốc | Căn cứ |
| --- | --- |
| Quyết định | LĐ-V2-08 tại [kế hoạch v2](../../Ke_hoach_v2/00_Tong_quan_v2.md). Leader chấp nhận căn cứ nghiệm thu T24 và để mở việc hoàn tất hồ sơ DO TV3. |
| T24-IMP-6 | SHA `8c83e275ad7271bc10da5ac00c3a24786eaf2888`, tree `4f2d761cc1de52a849f8c09cc5abf99482afc2a0`. |
| Hợp vào main | [PR #39](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/39), merge `65949496b528482400bf0d3ff9c7ef647104e0a7`. SHA T24-IMP-6 là tổ tiên của main tại nền V3S0. |
| QA độc lập kế thừa | [Hồ sơ 55 của DO TV2](../do-tv2/55_T24_QAC5_Verdict_PASS_trinh_Leader.md) ghi T24-QAC-5 PASS, tái kiểm IP-13, và 16 điểm kế thừa từ QAC-4. Hồ sơ 55 là nguồn cho verdict độc lập. Biên bản gốc được dẫn trong hồ sơ 55 chưa có ở nền main đã kiểm. |
| Tái hiện của DO TV3 | Xuất đặc tả và bộ oracle bằng `git archive` từ đúng SHA T24-IMP-6. Oracle PASS FX-1…7 và PASS toàn bộ hash trong manifest. Cùng kết quả khi chạy oracle trên nền V3S0. |

## Nền kiểm V3S0

- Nền `60343686d43a4b484e78bc46a4ff409c8a407334`. [CI main run 47331966552](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47331966552) xanh 3/3, gồm FX-0 demo-flow 67/67.
- PostgreSQL 17 riêng cho lượt kiểm. Alembic một head `0009_reports_ai`.
- `python docs/tv3/v2/oracle.py` PASS FX-1…7 và hash. `python docs/tv3/t18/oracle.py` PASS 75 phiên, 12 sự kiện, bốn kịch bản và các điểm đối chiếu.
- `uv sync --locked --group dev` thành công. `uv run --locked python ../docs/hop-dong/kiem_tra_mau.py` PASS 57/57 ca tự kiểm, đối chiếu 65 thao tác, 165 ví dụ nhúng và 221 ví dụ JSON.
- Pytest trên nền nguyên trạng ghi **1.822 passed, 12 skipped, 0 failed** trong 1.834 ca. Phần đầu hoàn tất 1.341 ca (1.329 đạt, 12 skip) trước khi tiến trình bị ngắt. Lượt nối tiếp chạy 493 ca còn lại theo cùng thứ tự thu thập, 493 dấu đạt. Lượt nối tiếp tới 100% rồi trả 1 khi Windows từ chối dọn liên kết thư mục tạm dùng chung của pytest. Tổng thời gian hai phần là 1.885,38 giây. CI trên SHA của PR sẽ là kiểm lại trọn lượt với trạng thái thoát chuẩn.
- N-04 đã chạy lệnh ở docstring với `PYTHONPATH=.` từ thư mục backend. Một lượt làm nóng và ba lượt đo hoàn thành, trung vị 13,385771 giây, exit 0. Đây là kiểm cú pháp và đường chạy của N-04, sử dụng tải hiện có của script.

## Bảng CA

| Việc | Trạng thái | Bằng chứng |
| --- | --- | --- |
| CA-T24-01 | **Lệch, báo Leader và DO TV2** | [Đặc tả 02 §2.3, §12–13](../../Ke_hoach_v2/02_Dac_ta_nghiep_vu_v2.md), [OpenAPI](../../docs/hop-dong/openapi.yaml) và [mẫu v2](../../docs/hop-dong/mau/v2.json) thống nhất tách lãi tỷ giá vị thế và tiền mặt. Đã gọi API trên PostgreSQL, qua hai ca FX-3 D2 và D8 của `backend/tests/test_analytics_v2_pg.py`. D2 HTTP 200, `unrealized_fx_gain_base="2500000"`, `data_status=ok`, `data_reason=null`. D8 HTTP 200, `unrealized_fx_gain_base=null`, `data_status=data_reason=missing_fx`, có cặp USD/VND ngày 11/11/2026. Khóa `cash_fx_gain_base` vắng ở cả hai phản hồi, dù mẫu công bố giá trị `"2500000"` ở D2 và khóa với giá trị `null` khi thiếu FX. VND trả chuỗi tiền với 0 chữ số thập phân ở D2. Cần Leader và TV2 xử lý phần phản hồi sau khi thống nhất với TV1. |
| CA-T24-02 | **Chưa xác minh toàn văn và phụ lục** | [Danh mục chính thức VNX](https://vnx.vn/vi/van-ban-phap-ly/6) xác nhận QĐ 22/QĐ-HĐTV có hiệu lực 16/03/2026 và QĐ 23/QĐ-HĐTV có hiệu lực 18/03/2026, đúng tên quy chế. Ba tệp đính kèm VNX trả HTTP 200 khi kết nối trực tiếp, nhưng quá thời gian tải và chỉ nhận được tệp từng phần. Chưa xác minh được riêng lô, bước giá và biên độ theo đúng Điều 29–31 và 17–19 của hai bản 2026. Quy tắc tham chiếu hiện có ở [hồ sơ 16](../../docs/tv3/v2/ho-so-16-nguon-quy-che.md). |

DO TV3 ghi nhận căn cứ nghiệm thu T24 theo LĐ-V2-08. CA-T24-01 và CA-T24-02 có trạng thái riêng theo bảng trên.
