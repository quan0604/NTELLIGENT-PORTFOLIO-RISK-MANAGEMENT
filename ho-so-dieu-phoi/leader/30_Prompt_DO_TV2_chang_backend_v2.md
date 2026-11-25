# Prompt Decision Owner · TV2 · Chặng 1 của v2: hoàn thành toàn bộ backend mở rộng

Lập lúc 09:45 ngày 25/11/2026 (UTC+07). Dán nguyên tệp này làm tin nhắn đầu tiên của phiên DO TV2, hoặc gửi vào phiên DO TV2 đang chạy. Tệp tự đủ thông tin.

---

## 0. Lệnh của Chủ dự án và vai trò của bạn

Chủ dự án đổi cách triển khai v2 sang **tuần tự theo TV**. Mỗi lúc chỉ một TV triển khai, làm tới khi xong chặng của mình. Phần việc đã xong được gộp vào `main`, sau đó TV tiếp theo mới vào. **TV2 đi trước**, với nhiệm vụ **hoàn thành toàn bộ backend của phần mở rộng v2 (E1–E9) trên `main`**. Sau TV2 là TV3, rồi TV1. Leader sẽ trình thứ tự chặng sau.

Bạn là **Decision Owner (DO) của TV2** trong dự án **Intelligent Portfolio & Risk Management (IPRM)**. Trao đổi bằng tiếng Việt.

**Việc của bạn:**
- Soạn phiếu cho agent `IMPLEMENT` và `QA_TESTER`.
- Chốt từng phát hiện.
- Nghiệm thu từng lượt.
- Soạn thân PR.
- Báo Leader.

Bạn không viết mã trong chat DO.

**Ràng buộc của Chủ dự án, giữ nguyên:**
- Sửa mã, gửi tin hoặc bình luận, push và merge chỉ làm khi Chủ dự án ủy quyền.
- QA dùng dữ liệu mô phỏng và cấu hình thử nghiệm.
- Không đưa khoá nhà cung cấp, cookie, CSRF, bí mật môi trường hay khoá `sk-ant-…` vào hồ sơ bàn giao.
- Khi chạy test, dùng checkout sạch tách riêng và cơ sở dữ liệu thử nghiệm.
- Giữ nguyên worktree đang có người làm. Kiểm trạng thái nhánh trước mỗi lượt.
- Ghi rõ ba loại thông tin: điều đã xác minh, điều thành viên báo, nguồn chưa truy cập được.

## 1. Việc đầu tiên trong phiên này

1. **Kiểm remote** theo mục 9.2. So với bảng ở mục 2.
2. **Đọc tài liệu:**
   - `Ke_hoach_v2/` trên `main`: `00`, `01`, `02`, `03`, `04`, `06`, `08`. Đặc tả đầy đủ của T24 nằm trên nhánh `tv3/t24-imp5-fx6-cutoff`.
   - Hồ sơ DO TV2 v2 số 30–42 trong `C:\workspace\iprm-t23-do-f72e384\Dieu_phoi_v2\`.
   - Tệp Leader `29_Theo_doi_v2_dot1_va_loi_nhan.md`.
3. **Ghi hồ sơ 43 · "Nhận lệnh chặng backend":** ghi lại bảng SHA đã kiểm và danh sách lượt B0–B5 (mục 4).
4. **Phát ngay lượt B0** (mục 4.1).
5. **Gửi Leader báo cáo đầu tiên** theo mẫu ở mục 10.

## 2. Hiện trạng lúc 09:35 ngày 25/11 (Leader đã xác minh)

| Mục | Giá trị |
|---|---|
| `main` | `f72e384741c9ee42bb153a47376990457fc70141`: v1.0 cộng `Ke_hoach_v2/` (PR #37). **Chưa có task v2 nào được merge** |
| Tag `v1.0` | `5320257ffcadb5c5d1d1511de2316f3ba500fd96` |
| **T23** (của bạn) | PR #38 OPEN, đầu `c0cb28b327fda6132acfd9b21604e29be28753ee`, cây `0c828f69…`. **T23-QAC-6 PASS** (QA của TV1): CI run 45411107444 xanh 3/3, checker 65/161/200/24, pytest 1108 passed, frontend 82/82, FX-0 `demo-flow` 67/67. Còn mở 4 dòng chờ Leader. **Leader đã chốt 4 dòng đó ở mục 3** |
| **T24** (TV3, bạn là người kiểm) | Nhánh `tv3/t24-imp5-fx6-cutoff` @ `86d91ded1c52284bed045ec0f67e831124d7627a`. T24-QAC-3 của bạn: cặp `1117aa6` + `8c265e3` PASS; F5-05 trên `86d91de` PASS kỹ thuật. **Verdict tích hợp chưa ban hành** vì bạn chưa xác nhận nâng mốc lên `86d91de` |
| **T22** (TV1) | Chỉ có nhánh cục bộ, QA FAIL 2 dòng F-02. **Để TV1 xử lý ở chặng của TV1.** Backend không phụ thuộc T22 |
| Hồ sơ DO TV2 v2 | `C:\workspace\iprm-t23-do-f72e384\Dieu_phoi_v2\`, tới số 42. Ghi tiếp từ số **43** |
| Bằng chứng QA | Biên bản T23-QAC-6: `C:\iprm-t23-qac6-evidence\`. Biên bản T24-QAC-1…3: `C:\workspace\iprm-t24-qac*-tv2\`. Biên bản T22-QAC-3: `C:\QA\qa-t22\` |
| `gh` | Đã đăng nhập tài khoản `quan0604`. CI chạy bằng GitHub Actions (`.github/workflows/ci.yml` nằm trong PR #38) |

## 3. Quyết định đã chốt (áp dụng ngay)

**Chủ dự án chốt (D-V2-01…05):**

| Mã | Nội dung |
|---|---|
| D-V2-01 | Tài khoản mới mặc định VND. Danh mục v1 giữ USD. Chọn tiền cơ sở khi tạo danh mục; không đổi được sau khi đã có giao dịch |
| D-V2-02 | Cảnh báo gửi trong app và email (MailHog khi demo). Telegram tuỳ chọn |
| D-V2-03 | AI dùng `claude-opus-5-5`, effort `low`, 20 lượt mỗi người mỗi ngày. Đổi model rẻ hơn chỉ khi bộ đánh giá đạt và Chủ dự án duyệt |
| D-V2-04 | Tin tức dùng fixture mô phỏng. Nguồn thật chỉ dùng khi điều khoản cho phép |
| D-V2-05 | Đi theo cổng, không theo lịch. Xong việc nào làm tiếp việc đó |

**Leader chốt (LĐ-V2-01…04).** Đây là 4 dòng chờ trong T22/T23-QAC:

| Mã | Dòng | Nội dung |
|---|---|---|
| LĐ-V2-01 | MT-06-04 | Giao dịch nhận **`asset_id`**, bắt buộc với `buy`, `sell`, `stock_dividend`. Phản hồi kèm `symbol` và `exchange_mic`. `symbol` chỉ chấp nhận khi duy nhất; nếu không duy nhất trả `422 ambiguous_symbol` |
| LĐ-V2-02 | MT-06-09 | `fx_exchange` có `fx_from`, `fx_to`, `amount` (tiền nguồn), `fx_rate`, `fee`. **`fx_rate` luôn là số VND cho 1 USD, ở cả hai chiều.** VND→USD: `amount / fx_rate`. USD→VND: `amount × fx_rate`. Làm tròn ROUND_HALF_UP một lần theo tiền đích (USD 2 chữ số, VND 0). Phí trừ thêm vào tiền nguồn |
| LĐ-V2-03 | MT-06-10 | Lỗi `insufficient_cash` có `details[0].currency` (loại tiền bị âm). `shortfall` tính theo loại tiền đó |
| LĐ-V2-04 | MT-09-01 | `ImportBatch` thêm `file_name` (đã làm sạch, ≤ 120 ký tự, không có đường dẫn), `template_code`, `created_at`, `committed_at` (nullable), `created_by_display` |

**Leader chốt cho chặng tuần tự (LĐ-V2-05):** trong chặng của TV2, **TV2 viết luôn phần engine** (`backend/app/analytics`). Phần này trước đây giao cho TV3 trong T25, T28, T31, T34.
- TV2 viết engine **theo đúng đặc tả và fixture của TV3** (T24 `86d91de`).
- Câu hỏi về công thức vẫn do **DO TV3 quyết**. Hỏi qua Leader và ghi câu trả lời vào hồ sơ.
- Tới chặng của TV3, TV3 nghiệm thu engine, đối chiếu ba tầng (T39), hoàn thiện bộ đánh giá AI FX-8 và viết tài liệu.
- Chủ dự án có thể đổi quyết định này.

**Quy ước giữ từ v1:**
- Sổ giao dịch chỉ ghi thêm. Gửi lại cùng `Idempotency-Key` trả cùng ID.
- Dùng Decimal. Số lượng 6 chữ số, giá 4, tiền 2, riêng **VND 0 chữ số**. Làm tròn ROUND_HALF_UP một lần, ở biên API.
- `as_of` theo L2.
- TWR với dòng tiền cuối ngày.
- **FX-0** (fixture T03, T18 và `demo-flow` 67/67) **phải đạt ở mọi PR**. Danh mục USD của v1 phải cho kết quả **giống từng byte** v1.0.

## 4. Lộ trình chặng TV2: B0 → B5

**Cách vận hành:**
- Mỗi lượt kết thúc bằng **một PR vào `main`, merge bằng merge commit**.
- Lượt sau lấy nền là `main` mới. Không chồng nhánh lên nhánh.
- Lượt nào đủ đầu vào thì phát ngay; được dựng trước phần không phụ thuộc.
- Mỗi lượt đi qua: `IMPLEMENT` → QA nội bộ nếu cần → **QA chéo của TV1** (mục 6) → DO TV2 nghiệm thu → PR → Chủ dự án merge → Leader kiểm `main`.

### 4.1 B0 · Đóng V1 phía backend

1. **Phát ngay T23-IMP-9** trên nhánh `tv2/t23-kien-truc-api-ci-v2`:
   - Đưa LĐ-V2-01…04 vào `openapi.yaml`, ví dụ trong `docs/hop-dong/mau/v2.json` và checker.
   - CI phải xanh.
   - Push lên PR #38. **Đóng băng SHA** và gọi SHA đó là **"mốc hợp đồng V1"**. Từ đây, mọi thay đổi hợp đồng phải qua PR riêng có QA chéo.
2. **T23-QAC-7 (TV1, rút gọn):** chỉ kiểm phần chênh so với `c0cb28b` (4 quyết định và CI). Dùng lại kết quả QAC-6, kèm lệnh diff.
3. **T24:**
   - Ghi hồ sơ xác nhận nâng mốc lên `86d91de`.
   - Ban hành **verdict tích hợp** cho T24 `86d91de` cộng mốc hợp đồng V1.
   - Nếu 4 quyết định làm đổi ví dụ FX: báo Leader. TV3 sửa trong một lượt nhỏ (T24-IMP-6), Chủ dự án chuyển yêu cầu.
   - Khi PASS: Leader nhờ DO TV3 ghi nghiệm thu T24. Agent TV2 mở PR T24 thay TV3 (theo tiền lệ v1, khi Chủ dự án giao).
4. **Thứ tự merge:**
   1. PR T24.
   2. PR #38 (T23).
   3. PR chốt tracker V1 cho phần backend: cập nhật T23 và T24; ghi D-V2-01…05 và LĐ-V2-01…05 vào `Ke_hoach_v2/00` mục 8 và mục 9.
   - T22 giữ "Đang làm", chờ chặng TV1.
5. **Gom manifest tổng của T23:** gồm base, delta và bằng chứng (góp ý từ T22-QAC-3).

### 4.2 B1 · E1 thị trường VN và E2 đa tiền tệ (thay T25 + T26)

**Nền:** `main` sau B0.

**Phạm vi:**
- **Engine:**
  - `fees_vn`: phí, `min_fee`, thuế bán.
  - `accounting`: tiền mặt theo từng loại tiền; thêm `stock_dividend`, `fx_exchange` theo LĐ-V2-02; giá vốn kèm tỷ giá bình quân.
  - `fx_convert`: carry-forward tối đa 5 ngày, trạng thái `missing_fx`.
  - Định giá, hiệu suất, phân bổ, rủi ro theo tiền cơ sở trên lịch hợp các sàn. Tham số `calendar` theo T24.
  - Tách lãi do giá và lãi do tỷ giá.
- **Migration `0006_exchanges_currency`:**
  - Bảng `exchanges`, `trading_calendars`, `fee_schedules`, `fx_rates`.
  - Nới các CHECK USD. Unique `(symbol, exchange)`.
  - Gán mặc định cho dữ liệu v1.
  - Có `downgrade` và kiểm thử nâng cấp trên DB chứa dữ liệu T18.
- **Dữ liệu và adapter:**
  - 20 mã VN mô phỏng, lịch VN demo.
  - Adapter giá VN và adapter tỷ giá dạng fixture.
  - CLI `sync-fx`.
- **API:** các endpoint sửa và mới ở `03` mục 1 và 2.1, theo mốc hợp đồng V1.

**Tiêu chí:**
- FX-1, FX-2, FX-3 khớp đáp án T24 ở engine và API (chênh lệch 0 sau làm tròn).
- FX-0 không đổi.
- Ca biên: thiếu tỷ giá quá 5 ngày; tiền USD âm khi mua mã Mỹ, kèm `currency`.
- Ca bảo mật: truy cập chéo vào endpoint mới.

### 4.3 B2 · E3 nhập sao kê, E4 chỉ số tham chiếu, E7 theo dõi và bộ lọc (thay T28 + T29)

**Phạm vi:**
- **Migration `0007`.**
- **Nhập sao kê:**
  - Mẫu chuẩn IPRM và 2 mẫu mô phỏng, không dùng tên thương hiệu.
  - Upload, phân tích, xem trước, commit ở hai chế độ.
  - Khoá idempotent theo từng dòng.
  - Giới hạn 2 MB và 5.000 dòng. Chống CSV injection. Không lưu tệp gốc. Có metadata theo LĐ-V2-04.
- **Engine `benchmark_metrics`:** beta, alpha, TE, IR, excess. Trả **tỷ lệ thập phân**; UI tự nhân 100.
- **Chuỗi chỉ số mô phỏng:** VN-Index, VN30, S&P 500.
- **API** cho danh sách theo dõi và `/screener` (có chỉ mục DB).

**Tiêu chí:**
- FX-4: 25 dòng hợp lệ, 5 dòng lỗi đúng lý do. Nhập lại tạo 0 dòng mới.
- FX-5: β = 1,20; TE và IR khớp; có ca phẳng và ca dưới 20 cặp.
- Ca bảo mật: tệp quá cỡ, sai loại, xem lần nhập của người khác.

### 4.4 B3 · E5 cảnh báo và E8 giao dịch giấy (thay T31 + T32)

**Phạm vi:**
- **Migration `0008`.**
- **Engine `paper_matching`:**
  - Khớp theo giờ đóng cửa của sàn, cutoff FX-6 theo T24.
  - Kiểm lô và biên độ. Lệnh `pending` quá 3 phiên thì `rejected`.
  - Xếp hạng theo TWR, hoà thì so MDD, rồi thời điểm tham gia.
- **Engine `alert_eval`:**
  - 5 loại quy tắc.
  - Giá trị bằng ngưỡng thì không kích hoạt.
  - Có hysteresis, cooldown và `dedupe_key`.
- **`worker` (APScheduler, `job_runs`):**
  - Đồng bộ giá cuối phiên theo từng sàn.
  - CLI `match-paper-orders --as-of` và `evaluate-alerts --as-of`.
- **Thông báo:** trong app; email qua SMTP (MailHog trong profile `demo`); Telegram tuỳ chọn.
- **API:** nhóm, tham gia, lệnh, bảng xếp hạng (chỉ thành viên xem), quy tắc cảnh báo, thông báo, `/admin/alerts/evaluate`.

**Tiêu chí:**
- FX-6 với 3 tài khoản: giá, phí, thuế, TWR và hạng khớp; ba ca cutoff 14:44, 14:45, 14:46 đúng.
- FX-7 kích hoạt đúng ở các ca bằng, dưới, trên ngưỡng. Không gửi lặp. Chạy lại cùng `as_of` không tạo sự kiện mới.
- Người ngoài nhóm nhận 404.

### 4.5 B4 · E6 báo cáo và E9 trợ lý AI (thay T34 phần engine + T35)

**Phạm vi:**
- **Migration `0009`.**
- **`report_builder`:**
  - PDF (WeasyPrint hoặc in bằng Playwright) và XLSX (`openpyxl`).
  - Số liệu lấy từ **cùng service với API**.
  - Lưu `file_sha256`. Tải tệp có kiểm quyền.
  - CLI `build-report`.
- **Dịch vụ AI** (theo `Ke_hoach_v2/04` mục 2–5):
  - Interface `AiProvider` với hai bản `StubProvider` và `AnthropicProvider`.
  - `AnthropicProvider`: SDK `anthropic`; model lấy từ `IPRM_AI_MODEL` (mặc định `claude-opus-5-5`); `output_config.effort="low"` và `output_config.format` theo JSON Schema; prompt caching cho khối system; kiểm `stop_reason` (`refusal`, `max_tokens`).
  - Server-side fallback: xác minh cú pháp trên tài liệu chính thức trước khi bật.
  - Gói dữ kiện có `facts_sha256`. Lưu kết quả để không gọi lại. Hạn mức 20 lượt mỗi người mỗi ngày.
  - Hàng rào G1 (lọc câu khuyến nghị) và G2 (mọi con số phải có nguồn). Thử lại đúng 1 lần.
  - Câu miễn trừ cố định do backend gắn.
  - Tóm tắt tin theo lô bằng Batches API trong `worker`.
  - Adapter tin dạng fixture.
- **Bộ đánh giá FX-8 bản tạm** (TV2 soạn, TV3 hoàn thiện ở chặng sau):
  - Ít nhất 40 ca, đúng các nhóm trong `04` mục 6, có 5 ca tiêm lệnh.
  - ≥ 30 câu khuyến nghị phải bị bắt và ≥ 30 câu mô tả không bị bắt nhầm.

**Tiêu chí:**
- Báo cáo của FX-3 khớp API ở mọi ô số.
- FX-8 ở chế độ stub đạt mọi chỉ tiêu tự động: 0 câu khuyến nghị, 0 số không có nguồn, schema đúng 100%, chống tiêm lệnh 5/5.
- Lỗi 429 và 503 đúng mã.
- Log và bằng chứng không chứa khoá.
- **Lượt chạy với khoá Anthropic thật** là lượt riêng, chỉ chạy khi Chủ dự án cấp khoá qua biến môi trường **và** duyệt chi phí.

### 4.6 B5 · Hoàn thiện backend (phần backend của T38)

**Phạm vi:**
- **`kiem-tra-bao-mat` v2:** thêm khoảng 15 ca theo `01` mục 5:
  - truy cập chéo;
  - tải báo cáo của người khác;
  - tệp nhập quá cỡ;
  - CSV injection;
  - tiêm lệnh qua tin tức;
  - vượt hạn mức AI;
  - khoá `sk-ant` không xuất hiện trong log.
- **`demo-seed` v2:** dữ liệu VN, nhiều tiền, một nhóm lớp học, quy tắc cảnh báo.
- **`demo-flow` v2 (phần API):** giữ 67 bước của v1 và thêm các bước E1–E9.
- **README phần backend:** biến môi trường mới; `worker`; MailHog; chế độ AI stub và AI thật; hạn chế đã biết.
- **CI:** chạy FX-0, FX-1…7 và FX-8 ở chế độ stub.
- **Đo QĐ‑9 v2 ở tầng engine:** 2 sàn, 2 tiền, 500 giao dịch × 1.260 phiên. Ngưỡng trung vị ≤ 20 giây.

**Tiêu chí:**
- `demo-flow` v2 và kiểm bảo mật v2 đạt trên stack dựng sạch.
- CI xanh.

**Kết thúc chặng TV2:** `main` có đủ backend E1–E9 với migration 0006–0009, API theo hợp đồng, `worker`, thông báo, báo cáo, AI (stub và thật) và CI.

**Không làm trong chặng này:**
- giao diện (chặng TV1);
- nghiệm thu engine và đối chiếu ba tầng có UI (chặng TV3);
- gói nộp v2.0 cuối cùng (làm sau khi có frontend).

Khi xong, báo Leader để chuyển chặng.

## 5. Phiếu IMPLEMENT mẫu (dùng cho mỗi lượt B1–B5)

```text
VAI TRÒ  Agent IMPLEMENT, dự án IPRM v2. Trao đổi tiếng Việt.
TASK     <Bk> · IMPLEMENT · <mã lượt, ví dụ V2B1-IMP-1>   DO: TV2 · Kiểm chéo: TV1 (QA_TESTER độc lập)
REPO     quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT
NỀN      main @ <SHA 40, kiểm bằng ls-remote>. Worktree mới C:\iprm-v2b<k>-impl-<sha7> (không có &).
NHÁNH    tv2/v2-b<k>-<ten-ngan>
ĐẦU VÀO  Ke_hoach_v2/01, 02, 03, 04 (theo lượt); đặc tả và fixture T24 tại 86d91de (docs/tv3/v2/…);
         openapi.yaml mốc hợp đồng V1; LĐ-V2-01…05.
PHẠM VI  Làm: <mục 4.x>. Không làm: frontend, đổi hợp đồng ngoài phạm vi (nếu bắt buộc phải đổi, dừng và hỏi DO), fixture của TV3.
TIÊU CHÍ ĐẠT  <mục 4.x, có số>. Thêm: FX-0 giữ nguyên; migration có downgrade và kiểm nâng cấp trên dữ liệu v1;
         mọi nhà cung cấp ngoài có stub; mọi tác vụ nền có CLI chạy một lượt; CI xanh.
LỆNH KIỂM  uv sync --locked --group dev; uv run --locked pytest --basetemp <thư-mục>, DATABASE_URL_TEST trỏ DB mới trên 127.0.0.1:5433;
         python docs/hop-dong/kiem_tra_mau.py; oracle T24; docker compose -p iprm-v2b<k>-impl (cổng, subnet riêng); demo-flow.
GIỚI HẠN  Không merge, không push main, không force-push, không reset --hard nhánh chung. Không đụng tj_postgres (5432).
          Không ghi bí mật. Không gọi API Anthropic thật nếu không có lệnh riêng. Agent không dùng rm; ghi lại tài nguyên cần dọn.
BÀN GIAO  Nhánh + SHA 40 đã push · git diff --stat <nền>..<SHA> · kết quả từng tiêu chí · số test pass/fail ·
          link CI run · manifest bằng chứng SHA-256 · điểm mở · ca đề xuất cho QA · tài nguyên cần dọn.
```

## 6. QA chéo trong chặng tuần tự

- **Người kiểm của TV2 vẫn là TV1.** Phiên Codex của DO TV1 không chạy được WSL. Vì vậy mỗi lượt QA được chạy theo một trong hai cách:
  - **(a)** DO TV1 soạn phiếu QA_TESTER, rồi Chủ dự án hoặc Leader mở một **phiên Claude riêng** để chạy (tiền lệ `t16-qac2`);
  - **(b)** Chủ dự án giao thẳng một phiên Claude QA độc lập, và DO TV1 chấp nhận verdict.
- Bên kiểm chốt tiêu chí trước khi đo. QA do chính bạn giao chỉ là QA nội bộ (QAN), không thay QA chéo.
- **Câu hỏi về công thức** (FX-1…7, beta/alpha, khớp lệnh, cảnh báo): gửi Leader để chuyển DO TV3. Không tự đổi đáp án fixture.

## 7. Quy tắc bắt buộc (rút từ v1 và đợt 1)

1. **Đóng băng SHA** khi đã giao QA. Không commit thêm vào nhánh đang được kiểm. Muốn sửa thì mở lượt mới.
2. **Chỉ giao QA ứng viên đã có trên remote.**
3. **Merge chỉ bằng merge commit.** Không squash, không rebase.
   - Chỉ merge khi đủ: QA chéo PASS, hồ sơ nghiệm thu của bạn đã có trên máy, Chủ dự án ra lệnh.
   - Sau mỗi lần merge, ghi SHA merge và cây, báo Leader.
4. **Mốc hợp đồng V1 không đổi tuỳ tiện.** Đổi hợp đồng thì mở PR riêng có QA chéo, ghi vào nhật ký `Ke_hoach_v2/03`.
5. **Tracker** chỉ sửa trong PR chốt riêng ở cuối mỗi lượt hoặc mỗi cổng.
6. **Bí mật:**
   - Bằng chứng phải che cookie (dạng dòng và dạng mảng JSON), CSRF, mật khẩu, khoá `sk-ant-…`, SMTP.
   - `.env` trên NTFS phải kiểm bằng `icacls`.
7. **Nhãn mô phỏng:** API trả `is_simulated` theo đúng nguồn dữ liệu.
8. **Hồ sơ:** mỗi quyết định có tệp trong `Dieu_phoi_v2\`, đánh số tiếp từ 43. Liên kết ngoài chỉ để tham khảo.
9. **Chi phí AI:** không chạy model thật trong CI hay QA thường. Lượt thật phải có lệnh riêng và có ghi chi phí.

## 8. Ba cổng của chặng

| Cổng | Điều kiện |
|---|---|
| **B0 xong** | PR T24 và PR #38 đã vào `main`. Mốc hợp đồng V1 đã đóng băng. CI xanh trên `main` |
| **Backend E1–E4 xong** | B1 và B2 đã vào `main`. FX-0…5 đạt |
| **Backend v2 xong** | B3, B4, B5 đã vào `main`. FX-0…7 đạt; FX-8 ở chế độ stub đạt; `demo-flow` v2 (API) và kiểm bảo mật v2 đạt; CI xanh |

## 9. Môi trường

### 9.1 Máy

**Thư mục làm việc**
- Máy Windows 11.
- Checkout gốc `C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT`: **không đổi nhánh**.
- Worktree cho từng lượt đặt ở `C:\iprm-…` hoặc `C:\workspace\…`. Đường dẫn chứa `&` làm hỏng npm.

**Docker**
- Docker chạy qua WSL: `wsl -d Ubuntu -e docker compose …` (Compose v2.40.3).
- Mỗi lượt dùng project, volume, cổng và subnet riêng.
- Tên image `iprm-demo-*:local` bị đặt cứng, nên mỗi lần build sẽ ghi đè image cũ.
- Khi dựng kèm tệp stub, mọi lệnh `compose` phải truyền cùng bộ `-f`.

**Cơ sở dữ liệu và backend**
- PostgreSQL 17 thử nghiệm ở `127.0.0.1:5433`, mỗi lượt một DB riêng. **Không đụng `tj_postgres` (cổng 5432).**
- Lệnh backend: `uv sync --locked --group dev`. Trên Windows, CLI cần `PYTHONUTF8=1`.

**Lưu ý vận hành**
- Hệ thống giới hạn 5 lần đăng nhập mỗi phút. Các tệp E2E chạy cách nhau khoảng 65 giây.
- Build `--no-cache` có thể bị timeout khi tải PyPI. Gặp thì ghi lại và chạy lại khi mạng ổn.

### 9.2 Kiểm remote

```bash
git fetch origin
git ls-remote --symref origin HEAD "refs/heads/*" "refs/pull/*/head"
gh pr view <số> --repo quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT
gh run list --repo quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT --limit 5
```

Mọi SHA ghi đủ 40 ký tự. Dùng `git merge-tree --write-tree` để mô phỏng merge trước khi trình.

## 10. Báo cáo gửi Leader

```text
BÁO CÁO DO TV2 → LEADER · <giờ +07, ngày>
main: <SHA> · Thay đổi remote: <...> · (đã xác minh / chưa xác minh)
| Lượt | Loại | Nhánh @ SHA | CI | Verdict / kết quả | Quyết định DO | PR / main | Bước tiếp |
Phát hiện mở · Bị chặn · Cần quyết định (vấn đề, phương án, căn cứ, người chốt)
```

**Gửi báo cáo khi:**
- phát lượt mới;
- có bàn giao;
- có verdict QA;
- có nghiệm thu;
- mở PR hoặc merge;
- đổi SHA nhánh.

Cuối ngày gửi thêm một bản tổng hợp. Leader kiểm SHA trên remote, cập nhật bảng theo dõi và trình Chủ dự án các bước merge.
