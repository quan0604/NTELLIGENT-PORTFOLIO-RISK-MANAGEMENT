# 32 · Task cho DO TV2 · đóng B0 và mở B1 (E1 thị trường VN, E2 đa tiền tệ)

**Từ:** Leader · **Ngày:** 25/11/2026 · **Căn cứ:** hồ sơ 30 (lệnh chặng), hồ sơ 31 (LĐ-V2-06), hồ sơ 55 của DO TV2.
Dán nguyên văn làm tin nhắn tiếp theo cho DO TV2. Hồ sơ của DO ghi tiếp từ **số 56**.

## 1. Hiện trạng Leader đã xác minh (25/11, trên remote)

| Mục | Giá trị |
|---|---|
| PR #39 (T24) | merged, merge commit `65949496b528482400bf0d3ff9c7ef647104e0a7`; tree `4f2d761cc1de52a849f8c09cc5abf99482afc2a0` = tree của `8c83e27` |
| PR #38 (T23) | merged, merge commit `d512f528922ffebb7a85f17ed7b1df6cecba622f`; cha `6594949` và `0d79bd8` |
| `main` | `d512f528922ffebb7a85f17ed7b1df6cecba622f`, tree `cc5cdeef0ba784e486be902a4af6f6d80d429e97` (khớp tree mô phỏng trước merge) |
| CI trên `main` | run **45561735836** (push) lúc Leader xem: Frontend SUCCESS, Backend còn `in_progress`. **Chưa có kết luận.** |
| Mốc hợp đồng V1 | schema và ví dụ giữ nguyên tree của `f1daf56`; chỉ `fx-examples-map.md` đổi ở T23-IMP-11 (`0d79bd8`) |
| LĐ-V2 đã có | LĐ-V2-01…05 (hồ sơ 29, 30) và **LĐ-V2-06** (hồ sơ 31: FX-5 phẳng cấp response `ok/null`) |

PR đang mở: chỉ #7 (cũ, ngoài chặng này). Chưa có mã backend v2 nào trên `main`.

## 2. Quyết định mới của Leader

**LĐ-V2-07 · Mở B1 song song với việc chốt tracker.** PR tracker B0 chỉ sửa tài liệu (`Ke_hoach_v2/00`), không trùng tệp với B1. Vì vậy B1 bắt đầu ngay khi CI trên `main` xanh, không chờ PR tracker merge. Nếu CI trên `main` đỏ thì **dừng B1** và sửa CI trước, báo Leader.

**LĐ-V2-08 · Hồ sơ nghiệm thu T24.** Hồ sơ chính thức của DO TV3 tại `8c83e27` chưa thấy trên đĩa. Leader chấp nhận căn cứ: T24-QAC-5 PASS, hồ sơ 55, oracle FX-1…7 và hash PASS trên bản xuất sạch của đúng `8c83e27`. DO TV2 ghi dòng này vào PR tracker. Hồ sơ DO TV3 là việc nợ, không chặn B1.

## 3. Việc 1 · Đóng B0 (làm trước, ngắn)

1. **Theo dõi CI `main` run 45561735836.** Ghi kết quả từng job. Nếu Backend đỏ, mở phiếu sửa, không bắt đầu B1.
2. **Soạn PR tracker B0** (nhánh riêng, cắt từ `main` `d512f52`, chỉ sửa tài liệu):
   - Cập nhật trạng thái T23 và T24 trong `Ke_hoach_v2/09` (tracker) theo hồ sơ 55 và các merge ở bảng mục 1.
   - Ghi D-V2-01…05 và LĐ-V2-01…06 vào `Ke_hoach_v2/00` mục 8 và mục 9.
   - Ghi LĐ-V2-07, LĐ-V2-08 ở trên.
   - Gom manifest tổng T23 (base, delta, bằng chứng; góp ý từ T22-QAC-3).
   - T22 giữ "Đang làm", chờ chặng TV1. Không đổi trạng thái hay nội dung T22.
3. **QĐ-7:** nếu xung đột tracker, giữ bản của `main`.
4. Khi PR sẵn sàng, trình Leader: URL, head/base, tree, diff stat, danh sách tệp. **Chỉ merge khi Chủ dự án ra lệnh.** Merge bằng merge commit.
5. **Ghi chú không chặn:** N-1, N-2, N-3 (hồ sơ 52) giữ ngoài phạm vi. N-4 (trường `*_reason` theo chỉ số của benchmark) chuyển vào B2.
6. **Leader còn nợ:** MT-06-04, MT-06-09, MT-06-10, MT-09-01. Leader sẽ trả lời riêng, không chặn B1.

## 4. Việc 2 · B1 · E1 thị trường VN và E2 đa tiền tệ

Dùng phiếu mẫu ở hồ sơ 30 mục 5. Giao cho agent IMPLEMENT (phiên Claude). Mã lượt gợi ý: `V2B1-IMP-1`.

```text
VAI TRÒ  Agent IMPLEMENT, dự án IPRM v2. Trao đổi tiếng Việt.
TASK     B1 · IMPLEMENT · V2B1-IMP-1   DO: TV2 · Kiểm chéo: TV1 (QA_TESTER độc lập)
REPO     quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT
NỀN      main @ d512f528922ffebb7a85f17ed7b1df6cecba622f (kiểm lại bằng ls-remote trước khi cắt nhánh).
         Worktree mới C:\iprm-v2b1-impl-d512f52 (đường dẫn không có &).
NHÁNH    tv2/v2-b1-thi-truong-vn-da-tien-te
ĐẦU VÀO  Ke_hoach_v2/01, 02, 03; đặc tả và fixture T24 trên main (docs/tv3/v2/…, oracle.py, answers_v2.json);
         docs/hop-dong/openapi.yaml và mau/v2.json (mốc hợp đồng V1); LĐ-V2-01…06.
PHẠM VI  Làm:
         - Engine: fees_vn (phí, min_fee, thuế bán); accounting (tiền mặt theo từng loại tiền; stock_dividend;
           fx_exchange theo LĐ-V2-02, fx_rate luôn là VND trên 1 USD, làm tròn một lần theo tiền đích, phí tính theo tiền nguồn);
           fx_convert (carry-forward tối đa 5 ngày, missing_fx); định giá, hiệu suất, phân bổ, rủi ro theo tiền cơ sở
           trên lịch hợp các sàn (tham số calendar theo T24); tách lãi giá và lãi tỷ giá.
         - Migration 0006_exchanges_currency: exchanges, trading_calendars, fee_schedules, fx_rates; nới các CHECK USD;
           unique (symbol, exchange); gán mặc định cho dữ liệu v1; có downgrade; kiểm nâng cấp trên DB chứa dữ liệu T18.
         - Dữ liệu và adapter: 20 mã VN mô phỏng, lịch VN demo, adapter giá VN và adapter tỷ giá dạng fixture, CLI sync-fx.
         - API: các endpoint sửa và mới ở Ke_hoach_v2/03 mục 1 và 2.1, theo mốc hợp đồng V1.
         Không làm: frontend, đổi hợp đồng ngoài phạm vi (nếu bắt buộc phải đổi, dừng và hỏi DO), sửa fixture hay đáp án của TV3.
TIÊU CHÍ ĐẠT  FX-1, FX-2, FX-3 khớp đáp án T24 ở engine và API (chênh 0 sau làm tròn). FX-0 (demo-flow 67/67) không đổi.
         Ca biên: thiếu tỷ giá quá 5 ngày; USD âm khi mua mã Mỹ, kèm details[0].currency (LĐ-V2-03); mã trùng giữa sàn trả
         422 ambiguous_symbol (LĐ-V2-01). Ca bảo mật: truy cập chéo vào endpoint mới. Migration có downgrade và kiểm nâng cấp
         trên dữ liệu v1. Mọi nhà cung cấp ngoài có stub. Mọi tác vụ nền có CLI chạy một lượt. CI xanh.
LỆNH KIỂM  uv sync --locked --group dev; uv run --locked pytest --basetemp <thư mục>, DATABASE_URL_TEST trỏ DB mới trên 127.0.0.1:5433;
         python docs/hop-dong/kiem_tra_mau.py; python docs/tv3/v2/oracle.py (PYTHONUTF8=1); docker compose -p iprm-v2b1-impl
         (cổng, subnet riêng); demo-flow.
GIỚI HẠN  Không merge, không push main, không force-push, không reset --hard nhánh chung. Không đụng tj_postgres (5432).
         Không ghi bí mật. Không gọi API nhà cung cấp thật. Agent không dùng rm; ghi lại tài nguyên cần dọn.
BÀN GIAO  Nhánh + SHA 40 đã push · git diff --stat <nền>..<SHA> · kết quả từng tiêu chí · số test pass/fail ·
         link CI run · manifest bằng chứng SHA-256 · điểm mở · ca đề xuất cho QA · tài nguyên cần dọn.
```

**Yêu cầu bổ sung của Leader cho B1:**
- Lượt này là phần tính tiền và đổi tiền. **Agent IMPLEMENT nên chạy model mạnh** (Opus hoặc tương đương, reasoning cao). Phiên agent TV2 hiện chạy Haiku 5.5, không phù hợp cho `accounting`, `fx_convert` và migration. Chủ dự án quyết model; DO nhắc nếu chưa đổi.
- Mỗi khoản làm tròn phải qua một hàm duy nhất ở biên API (ROUND_HALF_UP một lần; VND 0 lẻ, USD 2 lẻ, giá 4, số lượng 6). Không làm tròn ở bước trung gian.
- Câu hỏi về công thức (FX-1…3, carry-forward, lãi tỷ giá): gửi Leader để chuyển DO TV3. Không tự đổi đáp án T24.
- Giao QA TV1 chỉ khi ứng viên đã có trên remote và SHA đã đóng băng.

## 5. Cổng và nhịp

- **B0 xong** khi CI `main` xanh và PR tracker B0 đã vào `main` theo lệnh Chủ dự án.
- **Cổng "Backend E1–E4 xong"** cần B1 và B2 vào `main` với FX-0…5 đạt.
- Cổng theo hoàn thành, không theo lịch. Việc nào xong trước thì đi tiếp, không chờ ngày.

## 6. Quy tắc nhắc lại

Đóng băng SHA khi đã giao QA. Chỉ giao QA ứng viên đã có trên remote. Merge chỉ bằng merge commit và chỉ theo lệnh Chủ dự án. Không đổi mốc hợp đồng V1 nếu chưa có PR riêng và QA chéo. Che cookie, CSRF, mật khẩu, khóa nhà cung cấp trong bằng chứng. Báo cáo gửi Leader theo mẫu hồ sơ 30 mục 10: đã xác minh, thành viên báo, chưa truy cập được.
