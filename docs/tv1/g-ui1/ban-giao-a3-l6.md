# Bàn giao TV1-A3 · L6 Đăng nhập, phiên và quản trị

- Vai trò: agent IMPLEMENT của TV1 (G-UI1).
- Nhánh: `tv1/g-ui1-quan-tri-l6`, worktree tách từ `origin/main`.
- SHA nền: `245b54f1c19312a587918915a6a88e1afb7afb5a` (merge PR #50).
- SHA head đã push: xem mục "Trạng thái bàn giao" ở cuối tài liệu và Draft PR.
- Phạm vi sửa: chỉ `frontend/**` và `docs/tv1/**`. v1 vẫn là mặc định (`VITE_UI_V2` không bật).

## 1. Kết quả

Đã hoàn thiện đăng ký/đăng nhập, duy trì phiên, đăng xuất và màn Quản trị trên v2:

- `frontend/src/v2/session.tsx` (thay `session.ts`): `SessionProvider` giữ vòng đời phiên
  `checking → signed-in | signed-out | error`. Lỗi tải phiên có nút thử lại; 401 của `/auth/me` là
  "chưa đăng nhập"; lỗi mạng/5xx là "lỗi tải phiên" có thể thử lại. Giữ nguyên dạng dữ liệu dùng chung
  `CurrentSession { role, csrfToken, userId }` và hai hook `useCurrentSession`, `useSessionRole` để L3–L5
  không phải đổi trường. Đăng nhập nhận `AuthSession` từ `/auth/login`; đăng xuất dùng CSRF hiện có rồi xóa
  toàn bộ trạng thái phiên.
- `frontend/src/v2/pages/LoginPage.tsx` + `login.css`: form đăng nhập/đăng ký thật bằng token v2, nhãn
  `Email`, `Mật khẩu`, nút `Đăng nhập`, thông báo lỗi trường và lỗi API (429 `too_many_attempts`,
  `email_already_registered`), không lưu mật khẩu trong DOM sau khi gửi.
- `frontend/src/v2/pages/AdminPage.tsx` + `admin.css`: tài khoản, nhật ký vận hành, trạng thái + lịch sử
  đồng bộ giá, thao tác đồng bộ giá (`POST /admin/price-sync`), tỷ giá (`GET /fx-rates`) và thao tác đồng bộ
  tỷ giá (`POST /admin/fx-sync`) theo hợp đồng hiện hành. Có trạng thái đang tải/rỗng/lỗi API/phản hồi sau
  thao tác. Chỉ gắn màn và gọi API quản trị sau khi vai trò đã là `admin`; 403 giữa phiên chuyển sang
  "Không có quyền truy cập".
- `frontend/src/v2/App.tsx`: chỉ sửa phần xác thực, vòng đời phiên và tuyến `#/quan-tri`. Cổng phiên
  phân biệt đang kiểm phiên / chưa đăng nhập / lỗi tải phiên có thử lại. Sau đăng xuất, lớp vỏ đã đăng nhập
  được tháo nên trạng thái chọn danh mục và dữ liệu tài khoản cũ mất; điều hướng yêu cầu đăng nhập ẩn.
  Người dùng thường mở thẳng `#/quan-tri` thấy "Không có quyền truy cập" thay vì rơi về trang khung.
- `frontend/src/api/{types,resources}.ts`: thêm `FxRate`, `FxRateList`, `FxSyncResult`, `getFxRates`,
  `startPriceSync`, `syncFxRates`. Không đổi hành vi các API v1.

### Ghi chú tích hợp cho A1/A2

`session.ts` được đổi tên thành `session.tsx` vì provider chứa JSX; đường dẫn import `./session` không đổi.
`useCurrentSession()` nay đọc từ `SessionProvider` nên component dùng nó phải nằm trong `V2App`
(hoặc trong test phải bọc `SessionProvider` / truyền `session` cho `SignedInShell`). Kiểu `CurrentSession`
không đổi (`role`, `csrfToken`, `userId`).

## 2. Kiểm thử tự động

Lệnh chạy tại `frontend/` trên SHA head:

| Lệnh | Kết quả |
| --- | --- |
| `npm ci` | exit 0 |
| `npm test` | 19 tệp, 206 test đạt |
| `npm run build` | exit 0 (v1) |
| `npm run build:v2` | exit 0 |
| `npm run check:offline` | 0 URL ngoài tải lúc chạy |
| `npm run test:e2e:typecheck` | exit 0 |

Test mới:

- `src/v2/App.test.tsx`: cập nhật cho cổng phiên + điều hướng theo vai trò, giữ các kiểm tra L1.
- `src/v2/pages/AdminPage.test.tsx`: nội dung bốn vùng, dữ liệu rỗng, trạng thái tải, màn 403 cho vai trò
  thường (không gọi API quản trị), và thao tác đồng bộ với phản hồi kiểm soát (202, 409, 403, kết quả tỷ giá).
- `src/v2/pages/LoginPage.test.tsx`: form v2 thật, không lộ CSRF/mật khẩu trong markup máy chủ.

## 3. Kiểm thử Playwright trên HTTPS

### 3.1 Bản v2 (spec mới)

Spec: `frontend/e2e/v2-truy-cap-l6.e2e.ts`

- T17-13b/d/e: đăng nhập bằng form v2 thật, mở `#/quan-tri` từ điều hướng; xác nhận `/admin/users`,
  `/admin/audit-logs`, `/prices/status`, `/admin/price-sync-runs`, `/fx-rates` trả 200; ba vùng Tài khoản,
  Nhật ký vận hành, Trạng thái đồng bộ hiện bảng; tải lại vẫn ở `#/quan-tri`, các API vẫn 200 và ba vùng
  vẫn hiện; không có lỗi trang sau đăng nhập.
- T17-13c: người dùng thường thấy thiếu mục Quản trị, mở thẳng `#/quan-tri` thấy "Không có quyền truy cập",
  không phát sinh yêu cầu `/api/v1/admin/*`; đăng xuất trả 204, `/auth/me` trả 401 sau tải lại, vẫn ở màn
  đăng nhập và không còn điều hướng.

Kết quả cục bộ (stack `iprm-l6`, HTTPS `https://localhost:8443`, `VITE_UI_V2=true`, `IPRM_E2E_V2=on`):

```
npx playwright test                 → 6 passed
npx playwright test e2e/v2-truy-cap-l6.e2e.ts → 2 passed
```

### 3.2 Hồi quy v1 (14 ca) trên bản v1

Đã build lại frontend với `VITE_UI_V2=false`, seed demo, chạy `provision-risk.py` và
`provision-portfolio.py` theo tài liệu G-UI1. Vì Nginx giới hạn 5 yêu cầu đăng nhập/phút theo IP, chạy
tách ba tệp (mỗi tệp khởi động lại edge để xóa bộ đếm):

```
npx playwright test e2e/access.e2e.ts    → 2 passed
npx playwright test e2e/portfolio.e2e.ts → 4 passed
npx playwright test e2e/risk.e2e.ts      → 8 passed (có IPRM_E2E_COMPOSE_PROJECT + IPRM_E2E_PROVISION_VIA=host)
```

Tổng: 14/14 ca v1 đạt trên cùng mã nguồn đã push.

Ghi chú môi trường: do dải `10.88.0.0/24` của compose đã bị project khác chiếm trên máy này, lượt chạy cục bộ
dùng `IPRM_API_SUBNET=10.99.0.0/24`; không thay đổi tệp compose. Stack đã được `down -v` sau khi chạy.

## 4. Mục chưa kiểm / cần Leader xử lý

1. CI hiện tại (`.github/workflows/ci.yml`) chỉ chạy các cổng tĩnh của frontend, chưa có job Playwright.
   Nhánh này không sửa `.github/**` (ngoài phạm vi `frontend/**`, `docs/tv1/**`). Cần bổ sung job để chạy
   spec mới qua HTTPS với `VITE_UI_V2=true`, `IPRM_E2E_V2=on`, và job hồi quy v1 14/14; đây là điều kiện
   "CI 6/6" trước khi Leader merge.
2. Chưa chạy lại toàn bộ 58 ca v2 của các lát L1–L5 (chỉ chạy bộ `v2-*.e2e.ts` hiện có: 6 ca). Các thay đổi
   ở `App.tsx` chỉ nằm trong vòng đời phiên/tuyến quản trị; bộ L3 hiện có vẫn đạt.
3. Chưa kiểm bố cục Quản trị/đăng nhập trên viewport mobile trong Playwright (spec L6 chạy desktop mặc định;
   CSS có nhánh ≤767px/≤860px). Cần QA xác nhận nếu nghiệm thu yêu cầu mobile cho L6.
4. Chưa chạy `IPRM_E2E_CAPTURE=1` (ảnh đính kèm) và `IPRM_E2E_TRACE=on`; nếu bật phải chạy
   `e2e/sanitize-traces.ps1`. Ảnh hưởng không đến kết quả ca.
5. `useCurrentSession()` nay cần `SessionProvider`; A1/A2 khi rebase phải giữ component trong `V2App`
   hoặc cập nhật test tương ứng.

## 5. Bàn giao

- Chuyển QA_TESTER độc lập chạy lại trên đúng SHA head của nhánh này (stack HTTPS riêng, `VITE_UI_V2=true`,
  `IPRM_E2E_V2=on`, tài khoản thử nghiệm do CI/QA cấp).
- QA xác nhận: spec mới 2/2, bộ v2 hiện có 4/4, v1 14/14, và các cổng tĩnh ở mục 2.
- Leader merge sau QA và CI 6/6; agent A3 dừng ở bàn giao này.

## 6. Trạng thái bàn giao

- SHA nền: `245b54f1c19312a587918915a6a88e1afb7afb5a`
- SHA head mã nguồn đã push: `ee29feb6e20c8f9a3717196b3c9dc98c894015e6`
  (`feat(tv1): L6 v2 đăng nhập, phiên, đăng xuất và trang quản trị`). Commit cập nhật tài liệu này nằm
  ngay sau đó trên cùng nhánh; head nhánh khi mở Draft PR là commit tài liệu.
- Draft PR: xem liên kết trong thông báo bàn giao.
- QA_TESTER chạy trên head nhánh (`git rev-parse HEAD`); mã nguồn cần kiểm là `ee29feb` trở lên, chỉ khác
  tài liệu ở commit sau.


## 7. Sửa F4 theo QA lượt 1–2

- Nguyên nhân: sau đăng xuất, hash và `?p=` của tài khoản A còn nguyên; `SignedInShell` của tài khoản B
  khởi tạo `chosenId` từ hash cũ nên B thừa hưởng tuyến `#/ho-so-rui-ro?p=<X>` của A.
- Sửa trong `frontend/src/v2/App.tsx`:
  - `resetToDefaultRoute()` dùng `history.replaceState` đưa hash về `#/khung`, bỏ `?p=`.
  - Gọi sau khi `session.signOut()` thành công, khi `userId` đổi từ tài khoản này sang tài khoản khác, và khi
    đăng nhập mới; tải lại trong cùng phiên admin không đi qua các nhánh này nên vẫn giữ `#/quan-tri`.
- Ca hồi quy mới trong `frontend/e2e/v2-truy-cap-l6.e2e.ts` (F4): A chọn danh mục X, mở
  `#/ho-so-rui-ro?p=X`, đăng xuất; B đăng nhập trong cùng trình duyệt. Kiểm: URL không còn X và `p=`,
  B về "Khung và trạng thái dùng chung", ô chọn là danh mục Y của B, không chứa tên X, và không có request
  nào chạm X sau khi B đăng nhập.

Bằng chứng đỏ → xanh trên stack HTTPS `VITE_UI_V2=true`, `IPRM_E2E_V2=on`:

| Lượt | Head | Lệnh | Kết quả |
| --- | --- | --- | --- |
| Đỏ (trước sửa) | `fad04a9688aa1fe65609f6a42984a359573231bd` | `npx playwright test e2e/v2-truy-cap-l6.e2e.ts -g "F4"` | **1 FAIL** tại assertion URL: B vẫn ở `#/ho-so-rui-ro?p=<X>` |
| Xanh (sau sửa) | `955e7d6c6cba58a19f93f74fce2f0ade27257048` | `npx playwright test e2e/v2-truy-cap-l6.e2e.ts` | **3/3 PASS**: admin reload `#/quan-tri`, người dùng thường bị chặn, F4 |
| Hồi quy L3 | `955e7d6…` | `npx playwright test e2e/v2-danh-muc-giu-lua-chon.e2e.ts` | **4/4 PASS** |

Cổng tĩnh trên head sửa: `npm test` **206/206 PASS** (19 tệp), `npm run build` exit 0, `npm run build:v2`
exit 0, `npm run check:offline` 0 URL ngoài, `npm run test:e2e:typecheck` exit 0.

Head mã nguồn: `955e7d6c6cba58a19f93f74fce2f0ade27257048`; commit cập nhật tài liệu này nằm ngay sau đó.
