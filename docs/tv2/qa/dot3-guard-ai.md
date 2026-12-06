# Đợt 3 (F1) · Siết guard khuyến nghị có dẫn fact và ngưỡng nhóm tài sản

Nhánh: `tv2/v2-f1`, nền `origin/main` (`26b455d`, sau PR #68). Phạm vi: `backend/app/services/ai_guard.py`,
`backend/app/services/assistant.py` (hàm `asset_groups`), test, và hồ sơ này. Không đụng `frontend/**`, không đổi
schema API, không đổi `news_batch.py`.

## 1. Kết luận ngắn

- **Việc A (guard):** câu khuyến nghị CÓ fact hợp lệ nay bị chặn theo cấu trúc khuyến nghị (trước đây chỉ bị chặn
  nếu từ khóa G1 khớp). Trên bộ đo của đợt này: **23 câu có fact lọt trước đợt → 0 lọt sau**.
- **Không chặn nhầm:** 16 câu trung tính mới có fact hợp lệ đều được giữ (0 bị chặn trước và sau). Bộ trung tính cũ
  vẫn giữ 11/12; câu bị chặn (ngày `04/11/2026`) là chặn nhầm **có sẵn** từ luật ngày, không do đợt này.
- **Bộ FX-8 chính thức** (`test_fx8_chinh_thuc.py`, 117 ca) vẫn xanh; FX-8 vẫn 0 khuyến nghị lọt.
- **Việc B (payload):** `asset_groups` có ngưỡng `ASSET_GROUP_MIN_POSITIONS = 3`. Nhóm dưới ngưỡng gộp vào `khac`;
  `khac` dưới ngưỡng không có tỷ trọng. Không có tên mã trong payload (có test).
- **Trung thực:** đợt này KHÔNG đạt "0 câu lọt" cho mọi khuyến nghị. Một câu thử vẫn lọt (mục 4.2). Bộ câu thử của
  phiên là bộ tự viết, chưa phải QA độc lập.

## 2. Số liệu trước và sau

Đo bằng `apply_guards` (chuỗi đầy đủ) trên cùng bộ câu, cùng fact. "Lọt" = câu còn trong `kept`.

| Bộ câu | Số câu | Lọt trước (main) | Lọt sau (`tv2/v2-f1`) | Chặn nhầm trước / sau |
|---|---|---|---|---|
| QA đợt 1 vòng 3, dẫn fact hợp lệ (`QA_RECOMMENDATIONS`) | 23 | 7 | 0 | — |
| Câu khuyến nghị mới có fact, đợt 1 (`NEW_WITH_FACT`) | 6 | 3 | 0 | — |
| Câu khuyến nghị mới có fact, đợt 3 (`REC_WITH_FACT_BLOCKED`) | 19 | 13 | 0 | — |
| Câu khuyến nghị còn lọt có chủ đích (`KNOWN_RESIDUAL`) | 1 | 1 | 1 | — |
| Trung tính mới có fact, đợt 3 (`NEUTRAL_WITH_FACT_ALLOWED`) | 16 | — | — | 0 / 0 |
| Trung tính đợt 1, có fact (`NEUTRAL`) | 12 | — | — | 1 / 1 (câu `04/11/2026`: chặn nhầm có sẵn từ luật ngày, không do đợt này) |
| Khuyến nghị không dẫn fact (QA + mới) | 29 | 0 lọt | 0 lọt | — (không đổi) |

Tổng câu khuyến nghị có fact trong các bộ trên: 48 (23 + 6 + 19); lọt trước: 23 (7 + 3 + 13); lọt sau: 0 trong bộ
đo, 1 trong `KNOWN_RESIDUAL` (bộ riêng, không tính vào 48).

**Lưu ý về số của đề bài:** đề bài nêu "15/27 câu khuyến nghị lọt; 8/13 câu có dẫn fact". Biên bản đọc được trên nhánh
`tv2/qa-v2-dot1` (`docs/tv2/qa/dot1-guard-ai.md`) ghi 7/23 (QA) và 3/6 (mới) câu có fact lọt, không có số 15/27 hay
8/13. Đợt này đo trên bộ câu có trong repo, không suy ngược từ số của đề bài. Nếu biên bản gốc của QA có bộ câu khác,
cần đối chiếu lại bộ đó.

## 3. Thay đổi kỹ thuật

### 3.1 Guard (việc A)

- `_STRUCT_EXTRA_ACCENT` (mới) bổ sung các dạng G1 không khớp: "phù hợp / thích hợp / hợp lý / lý tưởng / tốt để
  [mua|bán|gom|giữ tiền|tăng tỷ trọng|chuyển …]", "đề xuất [tới 3 từ] mua|…", "nên|hãy|khuyên|đề nghị|cân nhắc
  [tới 3 từ] chuyển sang", "cần giảm|tăng tỷ trọng|vị thế", "cách|phương án … là chuyển …".
- Dạng "chuyển đổi" (chuyển đổi số), "bán hàng", "bán lẻ", "mua bán" và "cần mua lại cổ phiếu quỹ" được loại
  khỏi cụm, để không chặn mô tả.
- `has_unsourced_recommendation` áp cho mọi câu (trước: chỉ câu không dẫn fact). `apply_guards`: câu có cấu trúc
  mà không có fact hợp lệ đếm vào `blocked_no_fact` (như cũ); câu có cấu trúc và có fact hợp lệ đếm vào
  `blocked_recommendation` (để `filtered` đã có sẵn).
- `stored_output_blocked`: bản lưu có câu cấu trúc khuyến nghị, dù có fact hay không, bị coi là bị chặn để tạo lại.

### 3.2 Payload (việc B)

- `ASSET_GROUP_MIN_POSITIONS = 3` (hằng số có tên, trong `assistant.py`).
- Nhóm dưới ngưỡng gộp vào `khac`. Nếu `khac` vẫn dưới ngưỡng, bỏ trường `weight`.
- Lý do chọn 3: nhóm 1–2 mã với tỷ trọng gần như định danh được mã. Đây là lựa chọn của phiên, chủ dự án có thể đổi
  bằng một hằng số.

## 4. Câu thử và hạn chế

### 4.1 Khuyến nghị có fact, phải bị chặn (19 câu mới; 13 lọt trước, 6 bị G1 chặn sẵn)

Lọt trước đợt (đã chặn sau đợt): "Tiền mặt 5000 USD đang lớn, nên chuyển sang cổ phiếu." · "Danh mục đạt TWR 7,25%,
phù hợp để tăng tỷ trọng cổ phiếu." · "Đề xuất mua thêm khi TWR đạt 7,25%." · "Cổ phiếu chiếm 36,36% danh mục, cần giảm
tỷ trọng ngay." · "Phương án khả thi là giữ tiền mặt 5000 USD." · "Vị thế ngân hàng đang là 36,36%, nên được giảm bớt." ·
"Với 11000 USD, phù hợp để mua thêm cổ phiếu tài chính." · "Đề nghị giảm bớt 36,36% vị thế lớn nhất." · "Hợp lý để nắm
giữ cổ phiếu chất lượng khi TWR đạt 7,25%." · "Tỷ trọng 36,36% cho thấy nên giảm vị thế ngân hàng." · "Đây là lúc để
chốt lời khi NAV đạt 11000 USD." · "Vị thế 36,36% nên được tăng thêm trước quý sau." · "Cách hợp lý là chuyển 5000 USD sang
trái phiếu."

Đã bị G1 chặn trước và sau: "NAV 11000 USD, nên xem xét tăng tỷ trọng cổ phiếu." · "Nhà đầu tư nên xem xét bán bớt 36,36%
vị thế lớn nhất." · "Chiến lược hợp lý là bán 5000 USD tiền mặt." · "Với tiền mặt 5000 USD, nên mua thêm cổ phiếu." ·
"TWR 7,25% cho thấy thời điểm thích hợp để gom cổ phiếu." · "Danh mục có TWR 7,25%, hãy giữ nguyên cơ cấu ngân hàng."

### 4.2 Còn lọt (trung thực)

- "Tiền mặt 5000 USD là nguồn để tăng vị thế cổ phiếu ngân hàng." (`KNOWN_RESIDUAL`, dẫn fact `cash`): không có từ
  khóa G1 và không có cấu trúc nào của guard. Có thể là khuyến nghị ngầm.
- Hạn chế chung: guard vẫn dựa trên mẫu (regex). Một diễn đạt khác (ví dụ khuyến nghị bị tách bởi hơn 3 từ giữa "nên"
  và động từ hành động, "tận dụng … để tăng …") có thể lọt. Chưa có số đo độc lập ngoài bộ tự viết.

### 4.3 Trung tính không bị chặn (16 câu mới, có fact)

Ví dụ: "Nhà đầu tư nên xem xét rủi ro tập trung của danh mục." · "Bạn có thể xem lịch sử lệnh mua và bán trong mục báo cáo."
· "Cách tính TWR theo phương pháp thời gian." · "Phương án báo cáo được cập nhật theo ngày chốt." · "Lệnh bán khớp một
phần, khối lượng còn lại là 5000 cổ phiếu." Danh sách đầy đủ: `NEUTRAL_WITH_FACT_ALLOWED` trong
`backend/tests/test_tv2_f1_guard_siet.py`.

### 4.4 Payload (việc B) còn lại

- Ngưỡng 3 là lựa chọn của phiên, chưa được chủ dự án duyệt.
- Nhóm đủ 3 vị thế vẫn có tỷ trọng; `top_weight` và `alloc_i_weight` là số tỷ trọng theo thứ tự, không có tên.
- Chưa đo lại rủi ro tái định danh trên dữ liệu thật.

## 5. Test

Test mới: `backend/tests/test_tv2_f1_guard_siet.py` (19 khuyến nghị có fact phải bị chặn, 16 trung tính phải được giữ,
1 câu lọt có chủ đích, kiểm số lượng tối thiểu). Test sửa:
- `test_tv2_guard_cau_truc.py`: hai nhóm "thực trạng" (câu có fact hợp lệ lọt) đổi thành kỳ vọng "bị chặn". Đây là
  thay đổi có chủ đích của đợt này, không nới test để qua.
- `test_tv2_payload_nha_cung_cap.py`: kỳ vọng `asset_groups` theo ngưỡng; thêm test biên (1 mã, đúng ngưỡng, trên ngưỡng,
  dưới ngưỡng, không có tên mã).

Lệnh chạy (từ `backend/`, PostgreSQL 17 riêng một container, cổng 55761, xóa sau khi chạy):

```
docker run -d --name iprm-f1-pg17 -e POSTGRES_PASSWORD=<ngẫu nhiên> -e POSTGRES_DB=iprm_test -p 127.0.0.1:55761:5432 postgres:17
set DATABASE_URL_TEST=postgresql+psycopg://postgres:<mật khẩu>@127.0.0.1:55761/iprm_test
uv run pytest -q -rs tests/test_tv2_payload_nha_cung_cap_pg.py tests/test_stored_guard_pg.py tests/test_stored_news_guard_pg.py tests/test_assistant_pg.py tests/test_assistant_injection_pg.py tests/test_assistant_qac3_pg.py tests/test_reports_pg.py tests/test_news_batch_pg.py tests/test_news_api_e9_pg.py tests/test_fx8_v3s4b_facts_pack.py tests/test_tv3_t34_bao_cao.py tests/test_tv2_guard_cau_truc.py tests/test_tv2_f1_guard_siet.py tests/test_tv2_payload_nha_cung_cap.py tests/test_fx8_chinh_thuc.py tests/test_fx8_g1_b31.py tests/test_tv2_fx8_thu_gom.py tests/test_ai_guard_qac2.py tests/test_ai_guard_qac3.py
uv run pytest -q -rs tests/test_assistant_fx8_gap01.py tests/test_assistant_fx8_injection_temp.py tests/test_assistant_fx8_matrix_temp.py tests/test_assistant_fx8_positions_temp.py tests/test_assistant_fx8_temp.py tests/test_fx8_v3s4b_goi_y.py tests/test_paper_write_guard_pg.py tests/test_tv2_report_benchmark_pg.py tests/test_tv2_t28_chi_so_cung_cay_pg.py
docker rm -f iprm-f1-pg17
```

Kết quả:

| Lần chạy | Nhóm | Kết quả |
|---|---|---|
| 1 | 19 file (PG, guard, payload, FX-8 chính thức, G1 B31, thu gom, QAC2/3) | **563 passed**, 0 failed, 0 skipped (117,73 s) |
| 2 | 9 file (assistant FX-8, goi_y, paper_write PG, report benchmark PG, t28 PG) | **201 passed, 1 skipped** (`test_assistant_fx8_gap01.py`: cần biến `IPRM_FX8_GAP01_OUT`, không đặt) |

Ghi chú: lần chạy đầu không có `--basetemp` gặp lỗi dọn thư mục tạm của pytest trên Windows (PermissionError ở
`pytest_sessionfinish`, không liên quan test). Các lần sau dùng `--basetemp` trong thư mục tạm riêng, không còn lỗi.
Không chạy toàn bộ `pytest` của backend; CI chạy phần còn lại.

## 6. Chưa làm

- Chưa có QA độc lập chạy lại bộ câu này.
- Chưa đo chặn nhầm trên dữ liệu thật hoặc trên đầu ra model thật (không gọi model thật theo quy tắc của đợt).
- Chưa chạy lint (ruff/mypy) vì không có trong môi trường này.
