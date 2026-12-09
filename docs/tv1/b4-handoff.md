# TV1 B4 · T36 / G-UI5 — bàn giao QA độc lập

**Trạng thái:** Implementation đã hoàn tất trên nhánh `tv1/g-ui5-bao-cao-ai`; PR [#85](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/85) vẫn Draft. Chờ QA_TESTER độc lập nghiệm thu; chưa merge.

## Nền và phạm vi

- `origin/main` đã fetch tại `eb8b4bda717b9d9a524f617f81929b125f352fd5`, có PR #86. Merge commit cục bộ: `11c153baab3505f8895868ac48d586dce2a826c7`.
- SHA head và tree cuối được ghi trong mô tả PR #85 sau push.
- V1 vẫn mặc định; B4 chỉ hiện khi `VITE_UI_V2=true`. Thay đổi mã trong `frontend/**`; bằng chứng bàn giao ở `docs/tv1/**`.
- Stack báo cáo/trợ lý B4: HTTPS `https://localhost:28843`, `IPRM_AI_PROVIDER=stub`. Hồi quy v2 dùng stack `iprm-tv1-b3` tại `https://localhost:29443`, dựng backend/worker/frontend từ nhánh hiện tại. Hồi quy v1 dùng DB riêng `iprm-tv1-b3-v1clean` tại `https://localhost:29743`, `VITE_UI_V2=false`.
- Mật khẩu, cookie, CSRF, email thử nghiệm và dữ liệu cá nhân không được ghi vào evidence.

## Kết quả các cổng

| Cổng | Kết quả | Bằng chứng |
|---|---|---|
| `npm ci` | PASS | 75 gói cài; 0 lỗ hổng do npm báo. |
| `npm test` | PASS | 38 files, 345/345 tests. |
| `npm run build` | PASS | Build v1 mặc định. |
| `npm run build:v2` | PASS | Build v2. |
| `npm run check:offline` | PASS | 0 URL ngoài bị cấm trong HTML/CSS. |
| `npm run test:e2e:typecheck` | PASS | TypeScript E2E. |
| `playwright test --list` | PASS | V1: 14 tests/3 files; v2: 45 tests/12 files = 37 hồi quy + 8 B4. |
| V1 HTTPS | PASS | 14/14 trên DB v1 riêng; image v1 dựng lại từ nhánh này. |
| V2 hồi quy | PASS | 37/37 trên stack B3 HTTPS dựng từ nhánh này và provider stub. |
| B4 HTTPS stub | PASS | 8/8 trên stack B4; gồm FX-3 đủ/thiếu dữ liệu, FX-8, đổi danh mục/phiên, lỗi và polling. |
| CI #85 | Đang chờ head mới | Link và trạng thái CI được ghi trong PR sau push. |

Lệnh, nhóm ca, cấu hình stack đã lược bí mật và sự cố môi trường đã xử lý được ghi trong [final-run-log.md](b4-evidence/final-run-log.md).

## FX-3 · Báo cáo PDF/XLSX

- Hai ca tháng `2026-11-01`–`2026-11-30` được tạo qua UI; POST nhận `202`/`queued`, worker thật hoàn tất `done`, UI tải PDF và XLSX. SHA từng tệp tải trùng `file_sha256` từ API.
- Fixture FX-3 gốc được giữ nguyên. Khi thiếu giá XYZ và tỷ giá USD/VND ngày 30/11, API có `data_status=missing_fx`, NAV/TWR và các giá trị quy đổi liên quan là `null`; PDF/XLSX giữ trạng thái “chưa đủ dữ liệu”, không đổi thành 0.
- Bốn API allocation ngày 30/11 cũng trả `missing_fx`, NAV/value/weight `null` cùng ngày thiếu giá và FX. PDF/XLSX để trống các ô phân bổ null (không ghi 0); phần tổng quan có nhãn “chưa đủ dữ liệu”. Cách biểu diễn từng ô được ghi rõ trong reconciliation để QA kiểm tra.
- Fixture đủ dữ liệu là fixture riêng `XYZ/XNAS`, 20 phiên. Không sửa dữ liệu `XYZ/XNYS` hoặc hai tỷ giá B1 ngày 02–03/11. Với kỳ đủ dữ liệu, NAV cuối kỳ `284900000 VND`, TWR `12.17%`, giá trị vị thế `155400000 VND`, tiền quy đổi `129500000 VND`, lãi chưa thực hiện `30900000 VND`; cả bốn chiều phân bổ là `155400000 VND` / `54.55%`. Đủ 30 ô số PDF/XLSX đã đối chiếu với API.
- Quy tắc metadata sau #86 đã kiểm trên cả hai fixture: hợp `price_source` từ valuation đầu kỳ, valuation cuối kỳ và performance; nhiều nguồn thì `mixed`, một nguồn thì dùng nguồn đó, không nguồn thì `không có`. Nhãn mô phỏng là “Có” nếu bất kỳ snapshot nào trong ba snapshot có `is_simulated=true`. Vì vậy ca thiếu dữ liệu cuối kỳ vẫn có `fixture` / “Có (dữ liệu mô phỏng)” do performance tháng dùng dữ liệu fixture.
- Không còn blocker metadata. Tệp và bảng chi tiết: [FX-3 reconciliation](b4-evidence/fx3-full-month-reconciliation.md), [API ca thiếu](b4-evidence/fx3-month-api.json), [API ca đủ](b4-evidence/fx3-full-month-api.json), [PDF/XLSX ca thiếu](b4-evidence/fx3-month-pdf.pdf) · [XLSX](b4-evidence/fx3-month-xlsx.xlsx), [PDF/XLSX ca đủ](b4-evidence/fx3-full-month-pdf.pdf) · [XLSX](b4-evidence/fx3-full-month-xlsx.xlsx).

## FX-8 · Trợ lý theo tài khoản

- Hồ sơ đọc `GET /api/v1/profile` khi mở; status và lựa chọn radio lấy từ phản hồi server. GET bị hủy khi rời Hồ sơ, PATCH đang chờ bị hủy khi component rời phiên; `ProfilePage` và consent card được key theo user ID để không giữ trạng thái tài khoản cũ.
- Đối chiếu API/UI thực tế trên cùng trình duyệt: A ban đầu `false`; PATCH bật `true` → reload GET `true`, radio Bật được chọn; PATCH tắt `false` → reload GET `false`, radio Tắt được chọn; đăng xuất và đăng nhập B → GET `false`, radio Tắt được chọn.
- Ca đổi phiên riêng: khi GET `false` của A đang giữ lại, đăng nhập B, lưu B thành `true`, đăng xuất/đăng nhập lại B; GET của B trả `true` và UI Bật. Sau đó mới thả phản hồi GET cũ của A; phản hồi đó bị bỏ qua, UI B vẫn bật.
- FX-8 stub PASS: mặc định tắt/403 `assistant_disabled`, disclaimer nguyên văn, statements/facts, quota, feedback, tin nguồn `fixture` với link hợp lệ và nhãn mô phỏng. [fx8-api.json](b4-evidence/fx8-api.json) và [fx8-account-switch.json](b4-evidence/fx8-account-switch.json) chứa phản hồi đã lược danh tính cùng trạng thái UI đã xác nhận.
- Không còn blocker đọc lại consent. Chờ QA độc lập xác minh lại trên head PR.

## Lỗi, polling và giới hạn bằng chứng

| Ca | Nguồn | Kết quả |
|---|---|---|
| Job thật `queued → done` | API/worker thật qua UI | PASS ở cả hai báo cáo FX-3. |
| `queued → running → done`, `failed` | Phản hồi Playwright kiểm soát | PASS. |
| Báo cáo 422 gắn trường; 429 theo Retry-After | Phản hồi kiểm soát | PASS. |
| Trợ lý 429 `ai_quota_exceeded`, 503, 422 | Phản hồi kiểm soát | PASS; 429 trợ lý được thông báo hết lượt ngày, riêng với bộ đếm chờ báo cáo. |
| `assistant_disabled` | API thật khi B tắt trợ lý | PASS. |
| Đổi danh mục khi News đang tải; đổi tài khoản khi GET cũ còn chờ | News/API thật kết hợp giữ phản hồi bằng Playwright | PASS; phản hồi cũ không ghi đè UI mới. |

Không có điểm chặn hợp đồng chưa giải quyết. Verdict QA_TESTER độc lập và quyết định merge của Leader vẫn đang chờ; PR #85 giữ Draft.
