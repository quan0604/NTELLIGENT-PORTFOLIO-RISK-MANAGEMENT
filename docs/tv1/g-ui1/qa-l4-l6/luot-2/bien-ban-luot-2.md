# Biên bản QA lượt 2 · G-UI1 L4–L6 (TV1)

- Người kiểm: QA_TESTER độc lập (TV1).
- Thời điểm bắt đầu lượt 2: 2026-12-07 (giờ máy QA), ngay sau khi Leader giao.
- Biên bản lượt 1: [`../qa-l4-l6-bao-cao.md`](../../qa-l4-l6-bao-cao.md) · nhánh `tv1/qa-l4-l6` · commit `c57242ef9bd9e2ca7d67a347fd3b94b2137794f9`.
- Môi trường: Docker 29.9.3 · Compose v5.7.0 · Node 24.14.0 · Playwright 1.65.0 (Chromium). Stack HTTPS `https://localhost:8443`, dữ liệu seed + `provision-portfolio.py` + `provision-risk.py` như lượt 1.
- Nguyên tắc: chỉ nghiệm thu trên **spec của chính head PR**; bản spec QA sửa cục bộ của lượt 1 chỉ dùng để chẩn đoán/đối chiếu, không dùng làm bằng chứng nghiệm thu.

## 0. Kết luận nhanh

**Chưa có head sửa lỗi nào trên origin tại thời điểm kiểm.** Cả ba PR còn ở head lượt 1, `main` không đổi. Vì vậy:

- #77, #78, #79: **CHỜ HEAD SỬA** — chưa thể nghiệm thu bản sửa; verdict lượt 1 cho chính các head này vẫn giữ nguyên.
- Cây ghép lượt 2: **CHƯA KIỂM** — điều kiện "cả ba head sửa đã qua kiểm riêng" chưa đạt; không dựng cây mới. Cây lượt 1 `f7b9b69` chỉ đúng cho ba head lượt 1, không áp dụng cho head sửa sau này.
- Fixture nghiệm thu đã chuẩn bị sẵn và đã chạy **đỏ có kiểm soát** trên head hiện tại: ca F4 hai tài khoản, script T07(a) mức API, mốc đếm test hợp đồng v1/v2.

## 1. Mốc kiểm

### 1.1 Fetch và head

- `git fetch origin --prune` lúc bắt đầu lượt 2 và lặp lại trước khi chốt biên bản.
- Kết quả (đối chiếu cột head lượt 1):

| PR | Head lượt 1 (đối chiếu) | Head origin tại lượt 2 | Thay đổi? |
|---|---|---|---|
| #77 · L4 | `8831d1df000eb6d14331b9f12604ae14d5c42578` | `8831d1df000eb6d14331b9f12604ae14d5c42578` | Không |
| #78 · L5 | `5351b4935c80fe91fac77d2d9ac516348106d135` | `5351b4935c80fe91fac77d2d9ac516348106d135` | Không |
| #79 · L6 | `fad04a9688aa1fe65609f6a42984a359573231bd` | `fad04a9688aa1fe65609f6a42984a359573231bd` | Không |
| `main` | `245b54f1c19312a587918915a6a88e1afb7afb5a` | `245b54f1c19312a587918915a6a88e1afb7afb5a` | Không |

Không có nhánh sửa lỗi mới trên origin (rà soát `git for-each-ref` — nhánh mới nhất vẫn là `tv1/qa-l4-l6` của QA). PR #77/#78 không có bình luận mới; #79 chỉ có bình luận bằng chứng CI cũ của tác giả.

### 1.2 Tree đã chạy (worktree QA, checkout đúng head)

| Ứng viên | Checkout | Tree | So với lượt 1 |
|---|---|---|---|
| #77 | `8831d1d` | `6c51d7d19655423c2d21c17304ee96f96185aae3` | Trùng cây lượt 1 (cùng tree hash) |
| #78 | `5351b49` | `57e4bf6014cb5f212882ce0372dc01ac83fe169c` | Trùng cây lượt 1 |
| #79 | `fad04a9` | `0538a8db2ac7f2b77c8b8c81961eae1ab46c3d70` | Trùng cây lượt 1 |

Vì tree trùng khớp từng byte với lượt 1, các kết quả nghiệm thu và lỗi F1–F4 của lượt 1 **vẫn đúng cho các head hiện tại**; bên dưới chỉ bổ sung xác nhận tĩnh và fixture mới.

## 2. Trạng thái F1–F4 tại head hiện tại (xác nhận tĩnh, cùng tree lượt 1)

| Mã | Head | Xác nhận | Kết luận |
|---|---|---|---|
| F1 | #77 `8831d1d` | `frontend/e2e/v2-giao-dich-l4.e2e.ts:141` vẫn kỳ vọng `100,00 USD` cho dòng AAPL (thực tế sản phẩm và v1 là `100,40 USD`, giá vốn bình quân) | **Còn mở** |
| F2 | #77 `8831d1d` | `:190`, `:193`, `:241`, `:262` vẫn dùng `page.getByRole("alert")` trần (≥2 alert khi có lỗi trường) | **Còn mở** |
| F3 | #78 `5351b49` | `frontend/tests/risk-contract.test.tsx` vẫn **không** import/kiểm `RiskContent` v1; chạy lại: v2 contract = **34 test**, bộ v1 khôi phục (fixture) = **26 test**, không có suite v1 trên head | **Còn mở** |
| F4 | #79 `fad04a9` | `frontend/src/v2/App.tsx:293` `handleSignOut` không đặt lại hash; `:256`/`:259` đọc `window.location.hash` và khởi tạo `chosenId` từ hash khi lớp vỏ đăng nhập gắn lại | **Còn mở** |

## 3. Fixture nghiệm thu đã chuẩn bị (chạy được ngay khi có head sửa)

### 3.1 F4 — ca hai tài khoản (QA sở hữu)

- Tệp: [`spec/v2-qa-doi-tai-khoan.e2e.ts`](spec/v2-qa-doi-tai-khoan.e2e.ts).
- Luồng: đăng ký A và B → phiên API riêng của B tạo danh mục Y → A đăng nhập form v2, tạo X, chọn X trên thanh trên, đi tới `#/ho-so-rui-ro?p=X` → đăng xuất A (204) → B đăng nhập form v2 trong **cùng trình duyệt**.
- Assertions: B về `#/khung` (heading "Khung và trạng thái dùng chung"); URL không còn `p=` và không chứa `X`; không có request nào chạm `X` sau khi B đăng nhập; select `#v2-portfolio` = Y (danh mục của B), không chứa tên X.
- **Chạy đỏ có kiểm soát trên head hiện tại `fad04a9`** (stack `iprm-l6-qa`, v2 build): ca đỏ đúng tại assertion URL — `URL sau khi B đăng nhập: https://localhost:8443/#/ho-so-rui-ro?p=bda7b12a-…`. Lặp lại lần 2 sau khi rebuild: vẫn đỏ đúng dấu hiệu (`…?p=91f71401-…`). Log: [`bang-chung/f4-red-baseline-fad04a9.log`](bang-chung/f4-red-baseline-fad04a9.log), [`bang-chung/f4-red-baseline-fad04a9-lan2.log`](bang-chung/f4-red-baseline-fad04a9-lan2.log).
- **Hiệu chuẩn ca (probe QA, không thuộc PR):** áp một bản vá tối thiểu cục bộ trong worktree `#79` (`handleSignOut` đặt `window.location.hash = "#/khung"` sau khi đăng xuất), build lại và chạy ca F4 → **1/1 PASS**, URL `#/khung`, select = danh mục B, 0 request chạm X. Bản vá đã được hoàn nguyên (`git checkout --`) và build lại từ mã gốc; ca F4 đỏ lại đúng như trên. Log: [`bang-chung/f4-probe-fixed.log`](bang-chung/f4-probe-fixed.log). Kết luận: ca đỏ là do lỗi F4, không do ca quá chặt.

### 3.2 T07(a) — kiểm mức API (dùng cho #77 và cây ghép)

- Tệp: [`spec/qa-t07a-check.sh`](spec/qa-t07a-check.sh).
- Đã chạy thử trên stack HTTPS đang sống: `first_id = replay_id`, `Idempotent-Replayed: true`, `cash = 1000.00`, `history_total = 1` → PASS. Đây là kiểm **thiết bị/đường API**, không thay thế ca Playwright T07(a) của head #77.
- Khi có head #77 sửa, chạy script này trên stack v2 của head mới cùng lượt với 8 ca Playwright.

### 3.3 F3 — mốc đếm test hợp đồng

- Trên head `5351b49`: chạy chung tệp hiện tại + fixture khôi phục → **60 test**: v2 hiện tại **34**, v1 khôi phục **26** (mốc 26/26 của lượt 1).
- Điều kiện nghiệm thu head sửa: có import/kiểm `RiskContent` v1; **v1 = 26/26 xanh**; **v2 ≥ 34/34 xanh**; toàn bộ `npm test` xanh.

### 3.4 F1/F2 — tiêu chí nghiệm thu

- F1: assertion dòng AAPL khớp `100,40 USD` (hoặc bám đúng nhãn cột "Giá vốn bình quân"); phải khớp fixture, API `holdings.average_cost` và hành vi v1.
- F2: mọi `getByRole("alert")` trong spec L4 phải trỏ đúng một phần tử (thông báo form hoặc lỗi trường) khi nhiều alert cùng xuất hiện; các ca 422/409 phải chạy hết tới assertion cuối.
- Cổng quyết định: official `v2-giao-dich-l4.e2e.ts` **4/4** + `v2-danh-muc-giu-lua-chon` **4/4** = **8/8**.

## 4. Verdict lượt 2

| Hạng mục | Head hoặc tree đã kiểm | CI chuẩn | E2E v1 | E2E v2 | Verdict và bằng chứng |
|---|---|---|---|---|---|
| L4 · #77 | `8831d1d` · tree `6c51d7d` (không đổi) | PASS 6/6 (run [47746481041](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47746481041), head lượt 1) | 14/14 (lượt 1, cùng tree) | 5/8 (lượt 1, cùng tree; F1/F2 còn mở) | **CHỜ HEAD SỬA** · chưa nghiệm thu bản sửa; fixture F1/F2 sẵn sàng |
| L5 · #78 | `5351b49` · tree `57e4bf6` (không đổi) | PASS 6/6 (run [47748033035](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47748033035)) | 14/14 (lượt 1, cùng tree) | 12/12 (lượt 1, cùng tree; F3 còn mở) | **CHỜ HEAD SỬA** · mốc v1 26/26 + v2 34/34 đã chốt |
| L6 · #79 | `fad04a9` · tree `0538a8d` (không đổi) | PASS 6/6 (run [47749310330](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47749310330)) | 14/14 (lượt 1, cùng tree) | 6/6 (lượt 1, cùng tree; F4 còn mở) | **CHỜ HEAD SỬA** · ca F4 mới đã chạy đỏ có kiểm soát |
| Cây ghép L4–L6 | Chưa dựng cây lượt 2 | — | — | — | **CHƯA KIỂM** · điều kiện "cả ba head sửa đã qua kiểm riêng" chưa đạt; cây lượt 1 `f7b9b69`/tree `92022059` chỉ áp dụng cho ba head lượt 1 |

Không có PASS/FAIL/SKIP mới cho head sửa vì head sửa chưa tồn tại; các con số 14/14, 12/12, 6/6, 5/8 ở trên là bằng chứng lượt 1 gắn đúng tree hiện tại (trùng tree hash).

## 5. Kế hoạch chạy khi có head sửa (không thay đổi thứ tự)

Khi mỗi head cập nhật, fetch lại, tạo lại checkout trong worktree QA và ghi SHA nền/head/tree; sau đó:

1. **#77** (`tv1/g-ui1-giao-dich-l4`): cổng tĩnh (`npm test`, build v1/v2, `check:offline`, `test:e2e:typecheck`) → stack v2 `VITE_UI_V2=true` + `IPRM_E2E_V2=on` → official **8/8** (L3 4 + L4 4) → `qa-t07a-check.sh` → build v1 → hồi quy **14/14** → CI 6/6 trên head mới.
2. **#78** (`tv1/g-ui1-rui-ro-l5`): cổng tĩnh → xác nhận suite v1 khôi phục **26/26** và v2 **≥34/34** trong `npm test` → stack v2 **12/12** (L3 4 + L5 8) → kiểm lại ca thiếu giá (MDD `—` + lý do + đúng mã/phiên) → luồng lưu hồ sơ thành công và lưu lỗi giữ bản nháp (component/contract) → v1 **14/14** → CI 6/6.
3. **#79** (`tv1/g-ui1-quan-tri-l6`): cổng tĩnh → stack v2: **6/6** (L3 4 + L6 2) + ca F4 mới/đã mở rộng + **ca F4 QA** ([`spec/v2-qa-doi-tai-khoan.e2e.ts`](spec/v2-qa-doi-tai-khoan.e2e.ts)) → kiểm tải lại HTTPS trong phiên admin giữ `#/quan-tri`; người dùng thường mở thẳng tuyến bị chặn và trình duyệt không gọi `/api/v1/admin/*` → v1 **14/14** → CI 6/6.
4. **Cây ghép** (khi cả ba head sửa đã qua mục 1–3): dựng từ `origin/main` hiện tại, merge #77 → #78 → #79, ghi nền/ba head/merge/tree, xử lý xung đột (dự kiến `frontend/src/v2/App.tsx`) → trên cùng cây: **18/18** bộ gốc + ca F4 + **14/14** v1 + liên tuyến A→B (đăng xuất A, đăng nhập B, xác nhận F4 hết) → ghi CI cây ghép (CHƯA KIỂM TRÊN CI nếu chỉ chạy cục bộ) → cập nhật bảng đối chiếu 14 kịch bản v1↔v2 của biên bản lượt 1.

Nếu F5 (flake `response.json()` sau điều hướng ở `portfolio.e2e.ts:64`) tái xuất hiện: giữ cả log lượt đỏ và lượt chạy lại cùng dấu hiệu; F5 theo dõi ngoài phạm vi sửa lượt này.

## 6. Bằng chứng đính kèm lượt 2

| Tệp | Nội dung |
|---|---|
| [`spec/v2-qa-doi-tai-khoan.e2e.ts`](spec/v2-qa-doi-tai-khoan.e2e.ts) | Ca F4 hai tài khoản, sẵn sàng chạy trên head #79 sửa và cây ghép |
| [`spec/qa-t07a-check.sh`](spec/qa-t07a-check.sh) | Kiểm T07(a) mức API (cùng khóa/payload, `Idempotent-Replayed`, cash, total) |
| [`bang-chung/f4-red-baseline-fad04a9.log`](bang-chung/f4-red-baseline-fad04a9.log) | Lượt đỏ có kiểm soát của ca F4 trên head hiện tại `fad04a9` |
| [`bang-chung/f4-red-baseline-fad04a9-lan2.log`](bang-chung/f4-red-baseline-fad04a9-lan2.log) | Lặp lại lượt đỏ sau khi hoàn nguyên probe — cùng dấu hiệu |
| [`bang-chung/f4-probe-fixed.log`](bang-chung/f4-probe-fixed.log) | Hiệu chuẩn: ca F4 xanh với bản vá tối thiểu cục bộ (không thuộc PR, đã hoàn nguyên) |
| Biên bản và log lượt 1 | Giữ nguyên tại [`../qa-l4-l6-bao-cao.md`](../../qa-l4-l6-bao-cao.md) và [`../bang-chung/`](../bang-chung/) |

## 7. Trạng thái theo mục F

| Mục | PR | Trạng thái lượt 2 | Ghi chú |
|---|---|---|---|
| F1 | #77 | **CÒN MỞ · CHỜ SỬA** | Dòng 141 vẫn `100,00 USD`; fixture/API/v1 xác nhận `100,40 USD` |
| F2 | #77 | **CÒN MỞ · CHỜ SỬA** | Locator alert trần ở 4 vị trí |
| F3 | #78 | **CÒN MỞ · CHỜ SỬA** | Thiếu suite v1; mốc khôi phục 26/26 đã kiểm |
| F4 | #79 | **CÒN MỞ · CHỜ SỬA** | Ca F4 mới chạy đỏ đúng lỗi; chờ head sửa + ca hồi quy của tác giả |

## 8. Điều kiện áp dụng bằng chứng

- Mọi kết quả trong biên bản này gắn với các SHA/tree ở mục 1.2. Nếu bất kỳ head hoặc `main` đổi, bằng chứng cũ **không** áp dụng cho tree mới; phải chạy lại đúng kế hoạch mục 5 và ghi SHA mới.
- Cây ghép lượt 1 (`f7b9b69`, tree `92022059…`) không đại diện cho head sửa; khi có đủ ba head sửa, cây mới phải được dựng lại từ `origin/main` hiện tại.
- CI 6/6 nêu ở mục 4 là của các head lượt 1 (run ID ghi kèm); chưa có run CI nào cho head sửa vì head sửa chưa tồn tại.
