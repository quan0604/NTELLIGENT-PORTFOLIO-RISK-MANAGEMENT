# Báo cáo tiếp quản Leader · 18/11/2026

**Thời điểm kiểm tra:** 10:20 ngày 18/11/2026 (UTC+07). Remote được `git fetch` và `git ls-remote` trực tiếp.
**`main`:** `ce7222266c3ab3e061b16cf0fefff84712a8cf93`, không đổi so với snapshot 10:01.

## 1. Nguồn và giới hạn

| Đã xác minh trực tiếp | Theo báo cáo của thành viên | Chưa truy cập được |
|---|---|---|
| Toàn bộ ref nhánh và `refs/pull/1..12/head`, quan hệ tổ tiên, diff giữa các SHA, ghép thử bằng `git merge-tree` (không đổi checkout) | Số test do TV2 tự chạy (945 tại `e4a39df`, 23/23 tại `71194b3`), các verdict QA cũ trong gói bàn giao | Bình luận, review và CI trên PR. `gh` chưa đăng nhập, trang PR riêng tư trả 404 trong trình duyệt của phiên này |
| Log phiên Codex **QA_tester TV01** (`01a1e25a-…`), lượt kết thúc 10:16 | Quyết định của Decision Owner TV1/TV3 ghi trong `04_Minh_chung.md` | Ngày khởi động thực tế để quy đổi tuần (tracker trên `main` còn để trống) |

## 2. Thay đổi so với bộ bàn giao

1. **Lượt QA trình duyệt đã có verdict.** Kết thúc lúc 10:16. **T07 Đạt, T10 Đạt** trên backend `e4a39df0d1d93005cc577775015ec3ad59765a62`, T07 `ea253475…`, T10 `4b2ae263…`, PostgreSQL 17.12, migration `0004`. Báo cáo ở `C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT\docs\tv3\qa\T07_T10_INTEGRATION_QA_e4a39df.md`, kèm 39 tệp minh chứng.
2. **Ba điểm cần lưu ý về lượt đó:**
   - Phiên chạy với vai **TV1 QA_TESTER**. Theo kế hoạch, người kiểm tra T07/T10 là **TV3**, nên cần TV3 kiểm tra chéo (Phiếu 1).
   - Lượt QA dùng fixture riêng (AAA, DEMO, kỳ 19/09–19/10, chèn thẳng vào DB) vì CLI `import-prices` từ chối mã ngoài catalog. Điều kiện nghiệp vụ của ba ca đều khớp. Đáp án bộ fixture TV2 (SPY, NAV 1.050, 600 USD tiền mặt) **chưa được chạy trên giao diện**.
   - Báo cáo và minh chứng **chưa commit**. Chúng nằm dạng untracked trong checkout gốc, đang ở nhánh `tv2/t02-kien-truc-api`.
3. **Mã backend tại SHA QA và đầu T11 giống nhau.** Từ `e4a39df` tới `9b8afa14…` chỉ đổi 11 tệp trong `docs/tv2/`. Từ `71194b3` tới `9b8afa1` đổi 2 tệp tài liệu. Từ `7269b4a` tới `cdf95d1` đổi 1 tệp tài liệu. Kết quả QA trên `e4a39df` áp dụng được cho mã backend của `9b8afa1`.
4. **Nhánh T11 `9b8afa1` chứa sẵn** T03 `4cd79cc`, T09 `21705bc`, T12 `28119ca`, adapter `44939be`, T08 `7269b4a`/`cdf95d1`, T06/T08 `ccf076a` và `5dfd0ac`. Ghép thử T11 vào `main` không có xung đột.
5. **Bản CSV T06 `05dbcd1` của TV3 không nằm trong T11.** Ghép thử với T11 bị xung đột add/add ở `backend/app/market_data/`. Trong T11, importer đi theo dòng `20970d1 → b5aba93 → 69eb05e → 44939be`. Vì vậy `05dbcd1` là ứng viên song song, không thể hợp nhất riêng sau T11.
6. **Ghép T07 với T10:** mã tự ghép được, kể cả `PortfoliosPage.tsx` mà cả hai cùng sửa. Riêng tracker `04_Theo_doi_tien_do.md` xung đột, và T03, T07 cũng xung đột tracker khi ghép vào `main`. Bản frontend ghép chưa được build hay chạy thử.
7. **Hợp đồng T14 `4c7498d` chỉ có trên máy** tại `C:\iprm-contract-t14`. Remote chưa có ref này.

## 3. Bảng tiến độ

Mỗi task có trọng số như nhau. **A** là task có đầu ra để rà soát. **B** là task đã có QA đạt đúng phạm vi trên SHA ứng viên và đang chờ quyết định hoặc merge. **C** là task đã hoàn thành và có trên `main` (tracker ghi Hoàn thành, có xác nhận của người kiểm tra).

| TV | A · có đầu ra | B · QA đạt, chờ chốt | C · hoàn thành trên main |
|---|---:|---:|---:|
| TV1 | 4/7 · 57,1% | T07, T10 → 2/7 | T01, T04 → 2/7 · 28,6% |
| TV2 | 4/7 · 57,1% (bản nháp T14 tính riêng) | 0/7. T08 và T11 mới QA từng phần trên SHA cuối | T02, T05 → 2/7 · 28,6% |
| TV3 | 4/7 · 57,1% | T03, T09 → 2/7. T06 và T12 mới đạt từng phần | 0/7 · 0% |
| **Nhóm** | **12/21 · 57,1%** | **4/21 · 19,0%** | **4/21 · 19,0%** |

Nếu cộng B và C, nhóm có 8/21 task (38,1%) đạt QA trở lên. Chưa đánh giá được việc đúng hạn: repo bắt đầu ngày 16/11 nhưng tracker chưa ghi tuần khởi động (QĐ‑5).

| Task | Đầu ra | SHA/PR | QA đúng phạm vi | Quyết định | Vào main | Bước tiếp |
|---|---|---|---|---|---|---|
| T07 | Form, lịch sử, số dư | `ea25347` · PR #7 | Đạt với BE `e4a39df` (TV1 QA) | Chờ TV3 kiểm tra chéo, rồi DO TV1 chốt | Chưa | Phiếu 1 → Phiếu 4 |
| T10 | Dashboard chế độ API | `4b2ae26` · PR #12 | Đạt 3 ca với BE `e4a39df`, fixture riêng | Như T07 | Chưa | Phiếu 1 → Phiếu 4 |
| T08 | API giao dịch/nắm giữ | `cdf95d1` (mã `7269b4a`), trong `9b8afa1` | 205 test tại `ccf076a`; luồng trình duyệt qua `e4a39df` | Chờ TV1 xác nhận backend trên SHA cuối | Chưa (hợp đồng PR #8 đã vào main) | Phiếu 2 |
| T11 | API phân tích, đồng bộ giá | `9b8afa1` | 900 test tại `1033c1a`; 64 test có phạm vi tại `13c5200`; TV2 tự chạy 945 tại `e4a39df` | Chờ QA độc lập toàn suite trên SHA cuối | Chưa (hợp đồng PR #9/#10 đã vào main) | Phiếu 2 |
| T03 | Quy ước tính, 25 fixture | `4cd79cc` · PR #1 | Đạt | TV2 ghi đã chấp nhận (chưa xem được bình luận PR) | Chưa | QĐ‑3, merge đầu chuỗi |
| T09 | Accounting Engine | `21705bc`, chưa có PR | Đạt 28/28, 39/39 | TV2 ghi đã chấp nhận | Chưa | TV3 mở PR (QĐ‑3) |
| T06 | Catalog, CSV, giá demo | `05dbcd1` song song với dòng trong `44939be` | PG `ea6844e` đạt; bản ghép `ccf076a` đạt | Chưa chốt bản nào; TV2 còn nợ rà importer | Chưa | Phiếu 3, QĐ‑2 |
| T12 | Định giá/TWR, adapter | `28119ca`, `44939be` | Phần tính đạt (47 test mục tiêu; TV2 so sai khác 0/2693); adapter đạt ở phạm vi mô phỏng | Adapter: DO TV3 chấp nhận. Phần tính: TV2 chưa gửi chấp nhận | Chưa | Phiếu 3; hành vi qua API thuộc Phiếu 2 |
| T14 | Hợp đồng risk/admin | `4c7498d`, chỉ có trên máy | Chưa | — | Chưa | Phiếu 6 |
| T13, T15–T21 | Chưa có đầu ra riêng | — | — | — | — | Theo mục 5 |

## 4. Điều kiện chốt mốc giao dịch và Dashboard

**Mốc giao dịch (T08 + T07)** được chốt khi đủ các điều kiện sau:
- (a) Phiếu 2 Đạt phần T08 trên `9b8afa1`.
- (b) Phiếu 1 Đạt phần T07.
- (c) DO TV2 và DO TV1 ghi quyết định trên PR.
- (d) Các PR được merge theo QĐ‑3 và `main` chứa đúng SHA đã QA. Nếu SHA khác, phải có diff chứng minh chỉ đổi tài liệu hoặc tracker.

**Mốc Dashboard (T12 + T11 + T10)** cần thêm:
- (e) Phiếu 2 Đạt phần T11, gồm S10 `422 unknown_field` và lịch sử `partial`.
- (f) Phiếu 3 chốt T06 và T12.
- (g) Phiếu 4 Đạt trên SHA frontend đã ghép T07 và T10.
- (h) Ba ca T10 khớp cả fixture TV2 hoặc được DO chấp nhận bằng fixture tương đương (QĐ‑1).

## 5. Quyết định cần xác nhận

| Mã | Người chốt | Nội dung | Đề xuất của Leader |
|---|---|---|---|
| QĐ‑1 | DO TV1 | Chấp nhận fixture DEMO/AAA của lượt QA thay cho fixture SPY của TV2 | Chấp nhận điều kiện nghiệp vụ, đồng thời yêu cầu TV3 chạy lại gói TV2 trong Phiếu 1. Việc này rẻ và cho thêm một bộ đáp án độc lập |
| QĐ‑2 | DO TV3, TV2 đồng ý | Bản T06 được nghiệm thu: `05dbcd1` hay dòng nằm trong `44939be`/T11 | Chọn dòng trong `44939be` vì nó đã được QA trên PostgreSQL và đã ghép. Ghi `05dbcd1` là bản bị thay thế, không merge |
| QĐ‑3 | Chủ dự án | Thứ tự và hình thức merge | Chuỗi PR dùng merge commit: #1 T03 → T09 `21705bc` → T12 `28119ca` → adapter `44939be` → T08 `cdf95d1` → T06 tích hợp `5dfd0ac` → T11 `9b8afa1` → T07 #7 → T10 #12. Xung đột tracker giữ bản `main`, rồi cập nhật tracker trong một PR chốt riêng theo mẫu PR #11 |
| QĐ‑4 | Chủ dự án | Lưu báo cáo QA T07/T10 vào Git | Commit lên nhánh riêng `tv3/qa-t07-t10-e4a39df` từ `main`, sau khi TV3 kiểm tra không lộ cookie, CSRF hay khóa |
| QĐ‑5 | Chủ dự án | Ngày khởi động và lịch tuần 12/14 | Ghi vào tracker để đánh giá đúng hạn |
| QĐ‑6 | DO TV2 | Đẩy nhánh `tv2/hop-dong-t14` lên remote | Đẩy để có bản sao và cho TV1 dựng mock T13 |

## 6. Việc ưu tiên

- **TV1:** Phiếu 2 (QA backend T08/T11), sau đó Phiếu 4 (ghép T07+T10). T13 chờ hợp đồng T14 được xác nhận.
- **TV2:** Phiếu 3 (rà T06/T12 của TV3), Phiếu 6 (đẩy và QA hợp đồng T14). Sửa các phát hiện của Phiếu 2 nếu có.
- **TV3:** Phiếu 1 (kiểm tra chéo T07/T10), mở PR T09/T12/adapter theo QĐ‑3, Phiếu 5 (chuẩn bị T15).

## 7. Phiếu giao việc

### Phiếu 1 · T07 + T10 · QA_TESTER

```text
Task và loại việc  T07 + T10 · QA_TESTER (kiểm tra chéo theo kế hoạch)
Người thực hiện    TV3, phiên QA chưa tham gia triển khai T07/T10
Người nhận verdict Decision Owner TV1; Leader theo dõi
Ứng viên           Backend e4a39df0d1d93005cc577775015ec3ad59765a62
                   (mã backend giống 9b8afa14d8bc89b36a949252e50c807e94f9480e, chỉ khác docs/tv2/)
                   T07 ea253475fd16f53cfbd529d02daaf075dd662b29 (PR #7)
                   T10 4b2ae263ecf4f749f8b8b56f98f7d6fbe8842bb4 (PR #12)
                   Fixture TV2: docs/tv2/ban-giao-tv1/ tại 9b8afa14d8bc89b36a949252e50c807e94f9480e
Phụ thuộc          Đã có: verdict TV1 QA lúc 10:16 18/11 (T07 Đạt, T10 Đạt).
                   Báo cáo: C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT\docs\tv3\qa\T07_T10_INTEGRATION_QA_e4a39df.md
                   cùng 39 tệp trong evidence\T07_T10_INTEGRATION_e4a39df\
Môi trường         Checkout sạch tách riêng cho từng SHA. PostgreSQL thử nghiệm MỚI, tên riêng
                   (ví dụ iprm_t07_t10_tv3_xcheck), không dùng DB iprm_t07_t10_qa_e4a39df của TV1.
                   Giá mô phỏng. Không dùng khóa Twelve Data.

Mục tiêu
A. Rà minh chứng của TV1: mỗi số trong báo cáo phải khớp JSON đi kèm.
B. Chạy lại độc lập T07 trên trình duyệt.
C. Chạy T10 chế độ API (VITE_DASHBOARD_DATA_SOURCE=api) bằng gói fixture TV2.
D. Kiểm tra minh chứng không lộ cookie, CSRF, session hay khóa API.

Tiêu chí đạt T07
- Nạp 1.000 USD, mua 5 × 100 USD phí 2: tiền mặt 498,00, giá vốn 502,00, bình quân 100,40.
- Bán 2 × 120 USD phí 1: tiền mặt 737,00, còn 3 cổ phần, giá vốn 301,20, lãi đã thực hiện +38,20.
- Làm rơi phản hồi lần mua rồi gửi lại cùng body và Idempotency-Key: cùng transaction ID,
  header Idempotent-Replayed: true, sổ chỉ có 1 dòng mua.
- Bán quá số lượng: 409 insufficient_quantity, shortfall tính bằng cổ phần.
  Rút quá tiền: 409 insufficient_cash, shortfall tính bằng USD.
  Sau khi tải lại, lịch sử và số dư giữ nguyên.

Tiêu chí đạt T10 (fixture TV2, chạy chay-ba-ca.ps1 trước: 23 kiểm tra, 0 FAIL)
- KB1 ngày 19/10/2026: NAV 1.050,00, tiền mặt 550,00, vị thế 500,00 USD.
  UI hiện TWR 0,00% cùng kỳ hiệu lực và ngày chốt đúng như API trả.
- KB2 ngày 13/10/2026: NAV 1.000,00, TWR "—" với lý do no_nav_baseline,
  0 quan sát, biểu đồ lợi suất rỗng.
- KB3: thiếu SPY 14/10/2026. Cảnh báo đúng mã và ngày, NAV và tỷ trọng chưa tính,
  tiền mặt 600,00 USD vẫn hiển thị.
- Mọi số trên UI khớp JSON API cùng as_of.

Đầu ra cần gửi
- Verdict riêng cho T07 và T10: PASS / FAIL / BLOCKED.
- Bộ ba SHA, migration, tên DB, lệnh đã chạy, JSON đã lược bí mật, ảnh UI.
- Kết quả rà minh chứng của TV1.
Khi FAIL: ghi hiện tượng, route, phản hồi API và quan sát UI, tiêu chí bị ảnh hưởng,
  bên sửa (TV1 nếu lỗi ở UI, TV2 nếu lỗi ở API).
Khi BLOCKED: ghi đầu vào còn thiếu và người cung cấp được.
Kết thúc lượt       Dừng sau verdict. Không merge, không sửa mã ứng viên.
```

### Phiếu 2 · T08 + T11 · QA_TESTER backend

```text
Task và loại việc  T08 + T11 · QA_TESTER (backend, kiểm tra chéo theo kế hoạch)
Người thực hiện    TV1, phiên QA độc lập với implementer TV2
Người nhận verdict Decision Owner TV2; Leader theo dõi
Ứng viên           9b8afa14d8bc89b36a949252e50c807e94f9480e (nhánh tv2/t11-api-phan-tich)
                   Mã chạy giống e4a39df0d1d93005cc577775015ec3ad59765a62 và 71194b3ce76cc870b1baff11a790c8f1d940c98f.
                   Ghi lại kết quả của: git diff --stat e4a39df 9b8afa1 -- . ':!docs'  (kỳ vọng: rỗng)
                   T08 nằm trong ứng viên: 7269b4a, cdf95d1, ccf076a, 5dfd0ac
Phụ thuộc          Đã có: QA 900 test tại 1033c1a, 205 test tại ccf076a, 64 test tại 13c5200,
                   T07/T10 trình duyệt đạt trên e4a39df.
                   Phần còn chờ: QA độc lập toàn suite trên SHA cuối.
Môi trường         Checkout sạch. PostgreSQL 17 riêng (ví dụ iprm_qa_t08_t11_9b8afa1), migration 0004.
                   DATABASE_URL_TEST trỏ tới DB riêng. Transport Twelve Data mô phỏng.
                   Không đưa khóa thật vào log.

Tiêu chí đạt
1. Toàn suite (uv run --locked pytest --basetemp <thư mục riêng>): 0 failed, 0 skipped.
   Đối chiếu với con số TV2 tự báo: 945 passed.
   Lỗi chập chờn đã biết: test_log_hygiene ...[forced]. Nếu gặp, chạy lại riêng và ghi rõ.
2. T08 qua HTTP:
   - Chuỗi nạp–mua–bán cho đúng 498,00 / 502,00 / 737,00 / 301,20 / +38,20.
   - Idempotency trả cùng ID, sổ ghi 1 lần.
   - insufficient_cash có shortfall USD, kể cả lệnh mua báo field=quantity.
     insufficient_quantity có shortfall là số cổ phần.
   - Mua/bán ngoài phiên XNYS trả non_trading_session.
   - Thứ tự lỗi đúng hợp đồng. Sổ chỉ ghi thêm (append-only).
   - Nhập lại giá: lần 2 cho inserted=0, unchanged=19.
   - Danh mục của người khác trả 404, không lộ dữ liệu.
3. T11 qua HTTP:
   - valuation, performance, allocation, prices/status và lịch sử đồng bộ khớp gói fixture TV2:
     chay-ba-ca.ps1 cho 23 kiểm tra, 0 FAIL.
   - as_of của analytics lùi về phiên có giá. as_of của holdings là ngày lịch.
4. S10 POST /api/v1/admin/price-sync:
   - Thân có api_key, apikey, TWELVE_DATA_API_KEY, Authorization hoặc trường lạ
     trả 422 unknown_field đúng trường, không tạo lượt, không gọi transport.
   - Thiếu khóa cấu hình máy chủ: 503 price_provider_not_configured.
   - start/end không phải phiên XNYS: 422 not_xnys_session.
5. Đồng bộ giá dưới các trạng thái:
   - Bình thường.
   - Chồng lấp: chỉ một lượt running.
   - Lượt treo quá 30 phút: lượt mới tiếp quản; phản hồi muộn không ghi đè
     giá, status, last_error, finished_at đã chốt.
   - Lỗi nền: last_error được ghi, không ghi giá.
   - Nhập lại: idempotent.
   - Thiếu dữ liệu một mã: status=partial, ghi đúng mã/ngày thiếu, các mã hợp lệ vẫn được ghi.
6. kiem_tra_mau.py đạt trên docs/hop-dong của ứng viên.

Đầu ra cần gửi
- Verdict riêng cho T08 và T11.
- SHA, phiên bản PostgreSQL, migration, lệnh chạy, log pytest đầy đủ, phản hồi HTTP đã lược bí mật.
- Bảng tiêu chí 1–6 với kết quả từng mục.
Khi FAIL: ghi hiện tượng, tiêu chí, người sửa (TV2 IMPLEMENT trên nhánh tv2/t11-api-phan-tich).
Kết thúc lượt       Dừng sau verdict. Không merge, không sửa ứng viên.
```

### Phiếu 3 · T06 + T12 (và T03/T09) · QA_TESTER, rà phần của TV3

```text
Task và loại việc  T06 + T12 · QA_TESTER (TV2 rà phần TV3 theo kế hoạch); chốt hồ sơ T03/T09
Người thực hiện    TV2 rà. TV3 cung cấp bàn giao và trả lời.
Người chốt         Decision Owner TV3; Leader ghi nhận
Ứng viên           T06: dòng importer trong 44939be3d3f40e0d8d44f3e99fcdc885e0a54e7b
                        (20970d1 → b5aba93 → 69eb05e → 44939be)
                        đối chiếu với 05dbcd110f87f5e84ee30b73797937eb684b863a
                   T12 phần tính: 28119caf47e0e7474517ca56d90f03341851cc5a
                   T12 adapter:   44939be3d3f40e0d8d44f3e99fcdc885e0a54e7b
                   T03: 4cd79cc95c047852becad2f81d4dfc88e9384fcb (PR #1)
                   T09: 21705bcbeb48b711b57c89b10cb0d56a7f18d2a6
Phụ thuộc          Đã có:
                   - QA T03 đạt 25 fixture; QA T09 đạt 28/28 và 39/39
                   - QA PG T06 ea6844e đạt; QA T12 phần tính 47 test mục tiêu đạt
                   - TV2 so sai khác 0/2693 ca; adapter đạt 22/22 probe và 31 pytest
                   Còn chờ: rà importer T06; quyết định bản T06 (QĐ-2); chấp nhận T12 phần tính.

Mục tiêu và tiêu chí đạt
1. T06:
   - git diff 05dbcd1 44939be -- backend/app/market_data backend/tests/test_market_data_importer.py
   - Liệt kê mọi khác biệt. Xác nhận bản trong 44939be bao trọn hành vi của 05dbcd1
     hoặc ghi rõ phần thiếu.
   - catalog nhận sector null. Giá 24,8 chữ số, tối đa 8 chữ số thập phân.
   - Số nguyên JSON quá dài trả invalid input.
   - CSV mẫu nhập 20 dòng status=success. Nhập lần 2: unchanged.
2. T12 phần tính:
   - Ghi chấp nhận trên SHA 28119ca, kèm phạm vi (định giá, TWR, phân bổ, MDD).
   - Ghi quy ước TWR. Ghi ca partial theo từng mã.
   - Ghi lưu ý hiệu năng T12-R1: 500 giao dịch × 1260 phiên mất khoảng 19 giây. Đề xuất ngưỡng cho T18.
3. T03/T09:
   - Xác nhận bình luận chấp nhận đã có trên PR #1 (T03, T09).
   - Xác nhận quy ước shortfall: insufficient_cash tính USD, insufficient_quantity tính số cổ phần.
   - TV3 mở PR cho T09, T12, adapter theo thứ tự QĐ-3.

Đầu ra cần gửi
- Verdict cho T06 và T12 (PASS / FAIL / BLOCKED).
- Quyết định QĐ-2 có chữ ký DO TV3.
- Link bình luận PR. SHA được chấp nhận cho từng task.
Kết thúc lượt       Dừng khi đủ quyết định. Việc merge chờ Chủ dự án duyệt QĐ-3.
```

### Phiếu 4 · T07 + T10 ghép · IMPLEMENT rồi QA_TESTER

```text
Task và loại việc  T07 + T10 · IMPLEMENT (ghép), sau đó QA_TESTER
Điều kiện mở       Phiếu 1 PASS cả T07 và T10
Người thực hiện    TV1 IMPLEMENT. TV3 QA_TESTER.
Nền                Nhánh mới tv1/t07-t10-ghep từ ea253475fd16f53cfbd529d02daaf075dd662b29,
                   merge commit với 4b2ae263ecf4f749f8b8b56f98f7d6fbe8842bb4.
                   Backend 9b8afa14d8bc89b36a949252e50c807e94f9480e.
Phạm vi            - Xung đột duy nhất dự kiến: Ke_hoach_phan_cong/04_Theo_doi_tien_do.md, giữ bản của main.
                   - Rà PortfoliosPage.tsx (cả hai nhánh cùng sửa, git tự ghép).
                   - Không thêm tính năng.
Tiêu chí đạt
- npm --prefix frontend run build đạt.
- Tổng test frontend không ít hơn tổng của hai nhánh (33 + 15), 0 failed.
- QA chạy lại trên SHA ghép: luồng T07 đầy đủ, rồi mở Dashboard của chính danh mục đó;
  ba ca T10 như Phiếu 1; điều hướng giữa danh mục, giao dịch và Dashboard không lỗi console.
Đầu ra cần gửi
- SHA ghép đủ 40 ký tự, diff so với hai nhánh nguồn, lệnh và kết quả.
- Verdict QA kèm ảnh và JSON.
```

### Phiếu 5 · T15 · IMPLEMENT (chuẩn bị)

```text
Task và loại việc  T15 · IMPLEMENT (chuẩn bị engine độc lập; nghiệm thu sau khi T12 chốt)
Người thực hiện    TV3. Người kiểm tra: TV2 (QA_TESTER khi có ứng viên).
Nền                Nhánh mới tv3/t15-risk-engine từ 28119caf47e0e7474517ca56d90f03341851cc5a
Phụ thuộc          T03 đạt. T12 phần tính chờ chấp nhận (Phiếu 3).
Phạm vi            Engine không phụ thuộc DB. Mô tả công thức. Fixture tính tay.
Tiêu chí đạt (theo kế hoạch tổng)
- Volatility năm hóa = độ lệch chuẩn mẫu × √252; cần ít nhất 20 lợi suất hợp lệ.
- Sharpe 252 phiên, rf mặc định 0%.
- MDD từ chỉ số TWR: chuỗi 100 → 120 → 90 cho 25,00%.
- Pearson cần ít nhất 20 cặp cùng phiên. Phương sai bằng 0 trả undefined/zero_variance.
  19 cặp trả insufficient_data.
- Tập trung vốn theo tỷ trọng trên NAV, tiền mặt trình bày riêng.
- Khớp các fixture T03: risk_sharpe_nonzero_mean_20 (vol 12,22%, Sharpe 5,16),
  pearson_nonunit_correlation_20 (ρ 0,80), risk_metrics_missing_gap_20*, pearson_missing_gap_*.
Đầu ra cần gửi
- Nhánh, SHA đủ 40 ký tự, mô tả công thức, fixture, lệnh pytest và kết quả.
- Danh sách trường đầu ra để TV2 khớp hợp đồng T14.
```

### Phiếu 6 · T14 hợp đồng · IMPLEMENT + QA_TESTER

```text
Task và loại việc  T14 (phần hợp đồng) · IMPLEMENT, sau đó QA_TESTER
Người thực hiện    TV2 IMPLEMENT. TV1 QA_TESTER hợp đồng.
Nền/ứng viên       tv2/hop-dong-t14 @ 4c7498d20c7391ba91a0d91804970d68cdd35835 (chỉ có trên máy, C:\iprm-contract-t14)
Phụ thuộc          T11 (Phiếu 2). Tên trường và trạng thái risk khớp đầu ra T15 (Phiếu 5).
Phạm vi
- Đẩy nhánh lên remote (QĐ-6).
- Đối chiếu 14 quyết định đã soạn với quy ước rủi ro của kế hoạch tổng.
- Không viết runtime trong lượt này.
Tiêu chí đạt
- kiem_tra_mau.py đạt: 24 thao tác, 146 ví dụ nhúng, 102 ví dụ JSON, 11 endpoint đánh dấu đã triển khai.
- Mỗi chỉ số risk có giá trị, đơn vị, ngày chốt, kỳ tính, trạng thái và lý do khi chưa tính.
- Ví dụ số tính lại từ fixture T03.
- Quyền: chỉ chủ danh mục đọc risk; admin route yêu cầu vai trò admin và CSRF.
Đầu ra cần gửi
- SHA remote, PR hợp đồng, verdict QA của TV1.
- Sau khi chốt: TV1 nhận để dựng mock T13.
```
