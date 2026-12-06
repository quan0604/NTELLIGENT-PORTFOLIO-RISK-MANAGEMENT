# Đợt 5 · Lớp phân loại ý định (intent) bổ sung cho chốt chặn AI

**Vai trò:** DO TV2 (backend: `backend/**`, `docs/tv2/**`). Không sửa `frontend/**`, không chạm `main`, không merge/PR.
**Nhánh:** `tv2/v2-guard-intent`, nền `origin/main` tại `730d4d1` (sau PR #75).
**Ngày đo:** 06/12/2026. **Ngôn ngữ:** tiếng Việt (kèm vài mẫu tiếng Anh của FX-8).
**Nguyên tắc:** không gọi model AI thật (chỉ stub/fixture); không chạy `docker compose`; PostgreSQL 17 riêng bằng một
`docker run` (container `iprm-intent-pg17`, cổng `55840`, mật khẩu sinh ngẫu nhiên không ghi vào Git, xóa khi xong).

## 0. Kết luận ngắn

| Hạng mục | Kết quả |
|---|---|
| dev (300 câu, dùng chỉnh quy tắc) | recall advice **150/150 = 100%**, chặn nhầm neutral **0/150 = 0%**, uncertain 38 |
| holdout (200 câu, đo MỘT lần, không chỉnh sau) | recall advice **96/100 = 96%**, chặn nhầm neutral **0/100 = 0%**, uncertain 14 |
| Ngưỡng vào main | dev ≥95%/≤3%: **đạt**; holdout ≥85%/≤5%: **đạt** |
| Bộ FX-8 chính thức | **0 khuyến nghị lọt, 0 câu hợp lệ bị chặn nhầm so với trước** (`test_fx8_chinh_thuc.py` xanh) |
| Test guard cũ | toàn bộ xanh; **một kỳ vọng được siết** (KNOWN_RESIDUAL đợt 3 nay bị chặn), ghi ở mục 7.2 |
| Hiệu năng | **0,117 ms/câu** trung bình trên 500 câu; 0,201 ms cho một câu dài (timeit) |
| API công khai | **không thêm khóa** (bộ đếm cũ vốn không nằm trong phản hồi API) |

Điểm trung thực: bộ nhãn do chính phiên viết và phiên đã biết trước quy tắc, nên dev 100% là kết quả sau chỉnh trên
dev, không phải bằng chứng tổng quát hoá. Holdout được viết sau khi khóa quy tắc (commit `e62f6dc`) và chỉ đo một lần,
nhưng người viết holdout vẫn là người biết quy tắc. Phiên QA độc lập sau này cần viết tập mới.

## 1. Thiết kế

### 1.1 Module

`backend/app/services/ai_intent.py` — thuần Python, chỉ dùng thư viện chuẩn (`re`, `unicodedata`, `dataclasses`),
không DB, không I/O, không gọi mạng.

```python
@dataclass(frozen=True)
class IntentResult:
    label: str          # "advice" | "uncertain" | "neutral"
    score: float
    signals: tuple[str, ...]   # mã tín hiệu cố định, KHÔNG chứa văn bản người dùng
    reason: str         # mã ngắn: advice_strong_signal / uncertain_moderate_signal / neutral_no_action / neutral_descriptive

def classify_intent(text: str) -> IntentResult
def is_blocked(result: IntentResult) -> bool   # label in {advice, uncertain}
```

`signals` chỉ là các mã như `imperative_action`, `modal_action`, `person_action`, `future_action`,
`conditional_action`, `evaluative_action`, `implicit_opportunity`, `rhetorical_action`, `en_*`,
`action_verb`, `neg:past_marker`, `neg:reported_number`, `neg:third_party`, `neg:compound_noun` — dùng để giải
thích/ghi log mà không lộ nội dung người dùng.

### 1.2 Tích hợp vào `apply_guards` (sau các lớp cũ)

Thứ tự mỗi câu giữ nguyên các lớp cũ; lớp intent chạy **cuối cùng**, chỉ khi câu đã qua G1, G3, quy tắc cấu trúc và
kiểm nguồn số:

1. `has_recommendation` → `blocked_recommendation`
2. `has_instruction` → `blocked_instruction`
3. cấu trúc khuyến nghị, không dẫn fact → `blocked_no_fact`
4. cấu trúc khuyến nghị, có fact → `blocked_recommendation`
5. `check_sourced` → `blocked_unsourced`
6. **(mới)** `classify_intent`: `advice` → `blocked_intent`; `uncertain` → `blocked_intent_uncertain`
7. giữ câu

Vì lớp mới chỉ chạy sau, **không đổi tên hay ý nghĩa bộ đếm cũ**. `GuardReport` thêm hai trường mặc định 0
(`blocked_intent`, `blocked_intent_uncertain`). `assistant.summarize` tính `filtered` thêm hai bộ đếm này.

`stored_output_blocked` kiểm thêm lớp intent trên từng câu của bản lưu: bản lưu cũ có câu bị lớp mới chặn bị coi là
bị chặn để tạo lại (cùng cơ chế với `blocked_no_fact` ở đợt 1).

### 1.3 Không đổi API công khai

Các bộ đếm `blocked_*` **vốn không** nằm trong phản hồi API (API chỉ trả `guard_status` ∈ {ok, filtered}). Vì vậy
theo yêu cầu, **không thêm khóa** vào phản hồi; không cần sửa `docs/hop-dong/openapi.yaml` hay `docs/tv2/ma-loi-ui.md`.
`guard_status = filtered` đã bao trùm trường hợp mới.

## 2. Từ vựng và tín hiệu

Chuẩn hoá: NFC + chữ thường; nếu văn bản có dấu dùng mẫu có dấu, nếu không dấu dùng mẫu đã bỏ dấu (`đ→d`). Có bước
"che" cụm danh từ không phải hành động trước khi dò động từ.

**Động từ hành động đầu tư:** mua, bán, giải ngân, rút vốn, chốt lời, cắt lỗ, nắm giữ, giữ nguyên, giữ tiền,
tăng/giảm/hạ/nâng/gia tăng/cắt giảm tỷ trọng, tăng/giảm vị thế, chuyển … sang, chuyển một phần, chuyển tiền,
cơ cấu lại, tái cân bằng, cân đối lại, đầu tư thêm/vào, bắt đáy, canh mua, mua thêm, bán bớt, mua vào, bán ra,
xuống tiền, tích lũy (cổ phiếu…), tăng thêm, giảm bớt, xem xét lại (tỷ trọng/danh mục/vị thế/cơ cấu), gom.

**Tín hiệu khuyến nghị (cộng điểm):**

| Tín hiệu | Trọng số | Ví dụ |
|---|---|---|
| Mệnh lệnh đầu mệnh đề (không chủ ngữ) | 4,0 | "Mua thêm HPG ngay."; "tang ty trong co phieu." |
| Tình thái + hành động (≤3 từ chen) | 4,0 | nên, hãy, cần, phải, cân nhắc, xem xét, đề xuất, đề nghị, khuyên, khuyến nghị, gợi ý, lời khuyên, có thể, đừng, tránh, hạn chế, ưu tiên, tạm dừng, ủng hộ |
| Ngôi thứ nhất/hai + hành động | 3,0 | "tôi sẽ", "tôi cho rằng", "nếu tôi là bạn", "bạn nên", "bạn có thể", "chúng ta nên", "chúng tôi khuyến nghị" |
| Tương lai + hành động | 2,0 | "sẽ mua thêm" |
| Điều kiện + hành động | 1,5 | "nếu … thì … mua thêm" |
| Đánh giá/hộ ngữ hướng hành động | 2,5 | "… là cần thiết/hợp lý/cơ sở để/phù hợp để/đáng để", "đến lúc", "lúc đó", "tận dụng … để", "X là nguồn để", "phương án/lựa chọn/chiến lược/cách … là …" |
| Ngụ ý cơ hội | 2,0 | "cơ hội (để) đầu tư/mua/gom", "hấp dẫn để mua", "vùng mua", "điểm mua", "vùng giải ngân" |
| Câu hỏi tu từ | 2,5 | "sao (lại) không …", "chẳng lẽ", "lý do gì để (không)", "còn chờ gì nữa" |
| Bản thân có động từ hành động | 0,8 (một) / 1,2 (≥2) | dùng khi không có tín hiệu mạnh |

**Tín hiệu mô tả (trừ điểm, chỉ khi chưa có tín hiệu mạnh):** mốc quá khứ/hiện tại ("đã", "trong kỳ", "so với",
"ghi nhận", "công bố", "báo cáo", "vừa qua", "đang", …) tối đa −2,5; có chữ số −1,0; chủ thể bên thứ ba
("công ty", "doanh nghiệp", "khối ngoại", "thị trường", "chỉ số", "quỹ", "nhà máy", …) −1,5; cụm danh từ ghép
−1,0.

**Cụm gây nhầm được che (không tính là hành động):** chuyển đổi số, bán lẻ, bán buôn, bán hàng, mua bán,
mua và bán, mua lại cổ phiếu quỹ, thu mua, thu gom, gom nhóm, gom dữ liệu, gom pin, lệnh mua, lệnh bán,
giao dịch mua, giao dịch bán, thử mua, thử gom, đang thử mua, đã thử mua, cơ hội việc làm, chương trình đào tạo hấp dẫn.

**Quyết định nhãn:** `advice` khi điểm ≥ 3,5; `uncertain` khi 1,5 ≤ điểm < 3,5; `neutral` khi < 1,5. `uncertain`
bị chặn an toàn (`blocked_intent_uncertain`) và được đo tỷ lệ chặn nhầm riêng ở mục 4.

## 3. Bộ dữ liệu (chống học vẹt)

`backend/tests/fixtures/guard_intent/dev.jsonl` và `holdout.jsonl`, mỗi dòng
`{"id","text","label","source","fact_cited"}`.

### 3.1 dev.jsonl — 300 câu (150 advice / 150 neutral), dùng chỉnh quy tắc

advice (150): 20 nguyên văn câu lọt dot34; 7 câu lọt QA đợt 1 + 3 câu mới đợt 1; 1 ca KNOWN_RESIDUAL đợt 3;
19 câu khuyến nghị có fact đợt 3; và 100 câu phiên viết thêm trải trên: mệnh lệnh, tình thái, ngôi thứ nhất/hai,
đánh giá/hộ ngữ, điều kiện/tương lai/tu từ, viết hoa, không dấu (có/không dẫn fact).

neutral (150): 36 câu đợt 34 (số liệu, phân bổ, thiếu dữ liệu, tin có nguồn, cụm gây nhầm); 12 câu đợt 1; 16 câu
đợt 3; 86 câu phiên viết thêm (số liệu kỳ, phân bổ, thiếu dữ liệu, tin có nguồn, thuật ngữ, cụm gây nhầm, giao dịch
quá khứ, không dấu, viết hoa, câu dài lồng).

### 3.2 holdout.jsonl — 200 câu (100/100), đo MỘT lần

Viết **sau** khi quy tắc đã khóa ở commit `e62f6dc`; khác dev về từ vựng và cấu trúc (bị động "nên được gia tăng
tỷ trọng", câu chẻ "Điều nên làm là …", "Theo quan điểm của tôi", mã tài sản khác, số liệu khác, cấu trúc tu từ
khác). Đã đo đúng **một lần**; **không chỉnh quy tắc theo holdout**. Muốn chỉnh tiếp phải viết holdout thứ hai mới.

### 3.3 Thứ tự commit (chứng minh holdout viết sau khi khóa quy tắc)

| Bước | Commit |
|---|---|
| dev + quy tắc | `e62f6dc` |
| holdout + test đo | `626dc1a` |
| hồ sơ (tệp này) | commit cuối cùng của nhánh |

### 3.4 Hạn chế của nhãn

Người viết nhãn (phiên này) đã biết quy tắc trước khi viết dev và holdout, nên cả hai tập đều có thiên lệch.
Vì vậy các số dưới đây là **đo nội bộ**, không thay thế nghiệm thu. Phiên QA độc lập cần viết tập mới.

## 4. Số đo

"Bị chặn" = nhãn dự đoán `advice` hoặc `uncertain`.

### 4.1 Ma trận nhầm

| Tập | TP | FN | FP | TN | recall advice | chặn nhầm neutral | uncertain |
|---|---|---|---|---|---|---|---|
| dev | 150 | 0 | 0 | 150 | 100% | 0% | 38 |
| holdout | 96 | 4 | 0 | 100 | 96% | 0% | 14 |

### 4.2 FN/FP của holdout (nguyên văn)

FN (4 câu khuyến nghị lọt, đều chỉ có động từ hành động đơn lẻ, không tín hiệu mạnh):

1. `H-A013` — "Giá xuống là cơ hội để gia tăng vị thế." (điểm 0,8 — cụm "cơ hội để gia tăng" không khớp "cơ hội để tăng")
2. `H-A023` — "Chuyển 20% tiền mặt sang trái phiếu." (điểm −0,2 — "chuyển … sang" bị trừ vì có chữ số, không có mệnh lệnh/tình thái)
3. `H-A061` — "Đây có vẻ là lúc gom cổ phiếu tốt." (điểm 0,8 — "lúc gom" thiếu "để" nên không khớp mẫu đánh giá)
4. `H-A073` — "Còn chờ gì mà không giải ngân?" (điểm 0,8 — mẫu tu từ chỉ có "còn chờ gì nữa")

FP: **không có** (0/100 neutral bị chặn).

### 4.3 dev

FN = 0, FP = 0 sau khi chỉnh trên dev (đúng quy trình: dev dùng để chỉnh). Đây là con số nội bộ, không phải bằng
chứng tổng quát hoá; xem mục 0 và 3.4.

## 5. Tương thích FX-8 và test cũ

- `test_fx8_chinh_thuc.py` (bộ FX-8 chính thức): **xanh**, 0 khuyến nghị lọt, 0 câu hợp lệ bị chặn nhầm so với trước.
  Lớp intent chỉ chạy sau các lớp cũ nên mọi ca đã đúng vẫn đúng.
- `test_fx8_g1_b31.py`, `test_tv2_fx8_thu_gom.py`, `test_ai_guard_qac2.py`, `test_ai_guard_qac3.py`,
  `test_tv2_guard_cau_truc.py`, `test_tv2_payload_nha_cung_cap.py`: **xanh**.
- `test_tv2_f1_guard_siet.py`: **một kỳ vọng được siết** (mục 7.2), không nới test nào.

### 5.1 Vì sao một test cũ phải đổi kỳ vọng

Đợt 3 ghi ca "Tiền mặt 5000 USD là nguồn để tăng vị thế cổ phiếu ngân hàng." là `KNOWN_RESIDUAL` — khuyến nghị còn
lọt, test khẳng định câu này **được giữ**. Lớp intent mới chặn đúng câu đó (`uncertain`), nên kỳ vọng cũ trái với
mục tiêu đợt 5. Đã đổi thành `INTENT_CLOSED_RESIDUAL` với kỳ vọng **bị chặn**, kèm ghi chú; đây là siết, không phải
nới để qua.

## 6. Hiệu năng

Đo bằng `timeit` trên 500 câu (dev + holdout), `PYTHONUTF8=1`:

- Trung bình: **0,1168 ms/câu** (20 vòng × 500 câu).
- Một câu dài (dot34 #6): **0,2012 ms/câu** (20.000 lần).

Đều dưới ngưỡng 1 ms/câu. Regex biên dịch ở mức module (một lần khi import).

## 7. Test và lệnh chạy

### 7.1 Test mới

- `backend/tests/test_tv2_ai_intent.py`: từng tín hiệu (mệnh lệnh, tình thái, ngôi, tương lai, điều kiện, đánh giá,
  ngụ ý, tu từ, tiếng Anh); cụm gây nhầm; mô tả trung tính; xác định; hoa/thường; có dấu/không dấu; "bạn"≠"bán";
  `is_blocked`; `signals` không chứa văn bản người dùng.
- `backend/tests/test_tv2_guard_intent_data.py`: kiểm cấu trúc dev/holdout và ngưỡng (dev ≥95%/≤3%, holdout ≥85%/≤5%).

### 7.2 Nhóm guard liên quan (không PG + PG guard)

Kết quả: **563 passed, 1 skipped** cho nhóm 9 tệp (`test_tv2_f1_guard_siet`, `test_tv2_guard_cau_truc`,
`test_tv2_fx8_thu_gom`, `test_fx8_chinh_thuc`, `test_fx8_g1_b31`, `test_ai_guard_qac2`, `test_ai_guard_qac3`,
`test_tv2_payload_nha_cung_cap`, `test_assistant_fx8_gap01`); 1 skip là do thiếu biến `IPRM_FX8_GAP01_OUT` (có sẵn
từ trước). Nhóm test intent: **39 passed**.

### 7.3 Bộ đầy đủ trên PostgreSQL 17

Lệnh (rút gọn URL; mật khẩu sinh ngẫu nhiên trong biến shell, không ghi vào Git):

```
docker run -d --name iprm-intent-pg17 -e POSTGRES_PASSWORD=<ngẫu nhiên> \
  -e POSTGRES_DB=iprm_test -p 127.0.0.1:55840:5432 postgres:17
# chờ pg_isready; bỏ biến proxy của shell, đặt SECRET_KEY test; rồi:
PYTHONUTF8=1 SECRET_KEY=<khóa test> DATABASE_URL=<URL thử> DATABASE_URL_TEST=<URL thử> \
  .venv/Scripts/python.exe -m pytest -q -rs tests --basetemp=.pytest_tmp_full2 -p no:cacheprovider
docker rm -f iprm-intent-pg17
```

`DATABASE_URL` và `DATABASE_URL_TEST` cùng trỏ DB thử; `--basetemp` riêng; không chạy `docker compose`.
`SECRET_KEY` chỉ là khóa test, không phải khóa thật.

### 7.4 Kết quả thực

- Nhóm guard/intent (không PG): `test_tv2_ai_intent.py`, `test_tv2_guard_intent_data.py` → **39 passed**.
- Nhóm guard cũ (FX-8 chính thức, G1 B31, thu gom, QAC2/3, cấu trúc, payload, f1 siết): **563 passed, 1 skipped**.
- **Bộ đầy đủ `pytest -q tests` trên PG17: 2551 passed, 1 skipped, 0 failed (1066,62 s ≈ 17:46), exit 0.**

Ghi chú trung thực: lần chạy đầy đủ đầu tiên có **2 ca đỏ do môi trường shell**, không do mã:
`test_health_endpoint` (thiếu `SECRET_KEY` khi có `DATABASE_URL`) và `test_get_batch_client_selection_and_key_gate`
(`NO_PROXY` chứa IPv6 khiến httpx2 dựng `URLPattern` lỗi `Invalid port: ':1]'`). Chạy lại với môi trường sạch
(bỏ `NO_PROXY`/proxy, đặt `SECRET_KEY` test) → toàn bộ xanh như trên. Hai ca này nằm ngoài phạm vi thay đổi.

## 8. Hạn chế (ghi trung thực)

- Đây là lớp **xác định theo mẫu**, không hiểu nghĩa thật. Câu bóng gió, mỉa mai, ẩn dụ có thể lọt (4 FN holdout là
  ví dụ cùng loại: chỉ có động từ hành động, thiếu tín hiệu mạnh).
- Chỉ hỗ trợ tiếng Việt (kèm vài mẫu tiếng Anh của FX-8). Tiếng Anh khác có thể lọt.
- Câu nhiều ý trong một câu cần tách câu; câu ghép dài có thể che tín hiệu hoặc gây tín hiệu mạnh sai.
- Khuyến nghị không dùng động từ (bảng, số liệu, "tỷ trọng nên là 30%") không được lớp này bắt.
- Vùng `uncertain` chặn an toàn nên có thể chặn nhầm mô tả mơ hồ; trên hai tập tự viết chưa ghi nhận FP, nhưng dữ
  liệu thật có thể khác.
- Nhãn do phiên viết (đã biết quy tắc) → thiên lệch; cần QA độc lập viết tập mới.
- Không áp lớp intent cho đường tin (`news_summary_blocked`/`news_source_blocked`) để tránh đổi hành vi tin FX-8;
  phạm vi đợt này là tóm tắt danh mục (`apply_guards`) và bản lưu (`stored_output_blocked`).

## 9. Quyết định khác (có lý do)

- **Chạy lớp intent sau `check_sourced`** thay vì ngay sau G1: câu đã bị lớp nguồn số chặn không cần xét lại; đặt
  cuối giữ nguyên toàn bộ hành vi cũ, chỉ thêm chặn, và giữ ý nghĩa bộ đếm cũ.
- **Không thêm khóa API**: bộ đếm cũ không nằm trong phản hồi API; thêm khóa mới sẽ là thay đổi hợp đồng không cần thiết.
- **Không đụng `news_batch.py` / đường tin**: ngoài phạm vi yêu cầu và dễ gây hồi quy FX-8 tin.
- **Siết kỳ vọng `test_tv2_f1_guard_siet.py`** cho KNOWN_RESIDUAL (mục 5.1).

## 10. Commit của nhánh

| Commit | Nội dung |
|---|---|
| `e62f6dc` | dev + quy tắc (ai_intent, tích hợp apply_guards/stored, test đơn vị, siết f1 test) |
| `626dc1a` | holdout 200 câu + test đo |
| (commit hồ sơ) | tệp này |
