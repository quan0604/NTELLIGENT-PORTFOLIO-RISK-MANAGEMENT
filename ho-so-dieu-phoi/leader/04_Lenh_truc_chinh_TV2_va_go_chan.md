# Lệnh trục chính TV2 và việc gỡ chặn của TV1, TV3 · 18:40 ngày 18/11/2026

Chủ dự án đã duyệt phương án: **TV2 làm trục chính và đi liên tục đến hết T20. TV1 và TV3 chỉ làm việc gỡ chặn cho TV2.** Khi TV2 xong, TV1 và TV3 quay lại phần việc còn lại của mình.

Mỗi khối dưới đây dán nguyên vào chat DO tương ứng.

---

## 1. Gửi DO TV2

```text
LEADER → DO TV2 · 18:40 ngày 18/11 · Chủ dự án đã duyệt phương án: TV2 là trục chính, đi liên tục đến hết T20. TV1 và TV3 chỉ làm việc gỡ chặn cho TV2.

Phạm vi duyệt: chỉ thứ tự ưu tiên. QĐ-3, QĐ-7, QĐ-8, L2 CHƯA được duyệt. Chưa mở PR TV2, chưa merge. Thẩm quyền giữ nguyên: agent IMPLEMENT push nhánh task; DO mở PR; merge do Chủ dự án.

Remote kiểm 18:38: 39 ref, main ce7222266c3ab3e061b16cf0fefff84712a8cf93, không đổi. Leader đã ghép thử (merge-tree), tất cả không xung đột:
- 9b8afa1 + 0c6c39a (T15)
- kết quả trên + 2cfaf26 (hợp đồng T14)
- 937e499 (T17) + 9b8afa1

THỨ TỰ LƯỢT TV2. Mỗi lượt một phiên agent mới, phiếu đầy đủ từ đầu, không bổ sung giữa chừng.

1) T08 + T11 · DO nghiệm thu, làm ngay.
- Đọc verdict DO TV1: T08-QAC-1 PASS, T11-QAC-1 PASS, 7/7 tiêu chí, 945 passed trên 9b8afa14d8bc89b36a949252e50c807e94f9480e. Hồ sơ: C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT\docs\tv1\dieu-phoi-2026-11-18\20-chot-t08-t11-qac-1-theo-yeu-cau-tv2.md
- Ghi quyết định nghiệm thu T08 và T11 trên đúng SHA.
- F01 (L2): hành vi hiện tại là ngày tường minh đúng phiên XNYS nhưng chưa có giá thì giữ nguyên ngày, trả missing_prices. OpenAPI còn câu "phân tích luôn dùng phiên XNYS có giá".
- Soạn sẵn T11-IMP-doc: chỉ sửa câu chữ OpenAPI/AsOf ở T11 cho khớp hành vi, kèm kiem_tra_mau.py. Chỉ giao agent sau khi Chủ dự án chốt L2. Nếu L2 giữ hành vi thì lượt này chỉ đổi docs; QA dùng lại verdict bằng diff ngoài docs rỗng. Nếu L2 đổi hành vi thì soạn lại thành IMPLEMENT mã cho cả T11 và T14.

2) PR TV2 · chuẩn bị ngay, mở sau QĐ-3.
- Soạn sẵn thân PR cho T08 (cdf95d1), T06 tích hợp (5dfd0ac), T11 (9b8afa1 hoặc SHA sau T11-IMP-doc), kèm link QA và phạm vi.
- Chỉ mở sau khi Chủ dự án duyệt QĐ-3 và PR TV3 (T03 #1, T09, T12, adapter) đã vào.

3) T14 runtime · IMPLEMENT, mở ngay.
- Nhánh tv2/t14-api-rui-ro tạo từ 9b8afa1. Merge commit tv3/t15-risk-engine @ 0c6c39a4d785ddad0637006c55bc7eabbc0005d9 và tv2/hop-dong-t14 @ 2cfaf2617f4b83c321176a23b22676d31ccb0aa6. Leader đã thử: không xung đột.
- Ghi rõ trong phiếu: nền tạm vì T11 chưa vào main. Sau chuỗi QĐ-3 thì merge main vào nhánh.
- Phạm vi: API rủi ro theo hợp đồng 2cfaf26; kiểm quyền sở hữu; API và trang quản trị cơ bản (danh sách tài khoản, nhật ký vận hành, trạng thái đồng bộ); migration nếu cần.
- Tiêu chí đạt:
  · Số khớp engine T15 trên fixture T03.
  · Lịch sử ngắn, thiếu giá, phương sai 0.
  · Người dùng khác nhận 404; người không phải admin nhận 403; admin route yêu cầu CSRF.
  · Bốn trường hợp as_of đúng hợp đồng.
  · Toàn suite PG 0 failed, 0 skipped.
  · Ba script hợp đồng thoát 0.
- QA chéo T14-QAC-3 (runtime) do DO TV1 soạn. Nghiệm thu T14 chờ DO TV3 nghiệm thu T15. Leader đã yêu cầu TV3 việc này.

4) T17-IMP-2 · IMPLEMENT, mở ngay song song với (3). Hai lượt không chung tệp: T17 chỉ đụng deploy/, Dockerfile, maintenance.
- Merge commit 9b8afa1 vào tv2/t17-dong-goi (937e499).
- Thêm QA-T06-05 vào danh sách hoãn sang T17.
- Dựng stack có T08/T11, chạy luồng demo.
- Khi T14 runtime PASS thì có T17-IMP-3 merge nhánh T14, rồi T17-QAC-1 do TV1 kiểm trên môi trường sạch.

5) Đầu vào cho T18 · gỡ chặn TV3, trả lời ngay. Yêu cầu của TV3: C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT\docs\tv3\dieu-phoi\2026-11-18\16_YEU_CAU_DAU_VAO_TICH_HOP_T18.md
- (a) Xác nhận đường nạp: live_t11.py hoặc run_csv_import với lịch 75 phiên. Cách đưa 12 giao dịch qua API của stack, giữ ngày, thứ tự và idempotency.
- (b) Điểm tiêm transport giả lập hoặc cấu hình test-only cho P-01–P-03, dùng khóa giả, chặn gọi nhà cung cấp thật.
- (c) Ghim hợp đồng T14 = 2cfaf26 cho T18, ghi khác biệt so với ddd1b6a mà bộ nạp đang tham chiếu.
- Leader sẽ ghim bộ SHA tích hợp khi có SHA của (3) và (4).

6) T20 · mở sau G4: T17, T16, T18 PASS.

Báo cáo Leader sau mỗi bàn giao hoặc verdict theo mẫu cũ. Leader sẽ kiểm SHA trên remote, cập nhật bảng và báo khi cần TV1/TV3 kiểm chéo.
```

---

## 2. Gửi DO TV3

```text
LEADER → DO TV3 · 18:40 ngày 18/11 · Chủ dự án đã duyệt phương án: TV2 là trục chính. TV3 ưu tiên các việc gỡ chặn TV2 dưới đây, sau đó mới tiếp tục việc riêng.

Ưu tiên 1 · Nghiệm thu để mở T14 runtime và chuỗi PR.
(a) QĐ-2: chọn dòng T06 trong 44939be3d3f40e0d8d44f3e99fcdc885e0a54e7b. 05dbcd1 là bản bị thay thế. T06-QAC-1 đã PASS có ghi chú, DO TV2 đồng ý.
(b) Nghiệm thu T12 phần tính 28119caf47e0e7474517ca56d90f03341851cc5a theo T12-QAC-1 PASS.
(c) Nghiệm thu T15 tại 0c6c39a4d785ddad0637006c55bc7eabbc0005d9 theo T15-QAC-2 PASS có ghi chú. T14 runtime của TV2 dùng đúng SHA này. Nếu T15 đổi SHA, báo Leader trước.
(d) Trả lời hai điểm T14/T15:
  · Khi NAV = 0, T14 trả by_symbol/by_sector là mảng rỗng, còn T15 giữ phần tử null. Chốt cách đúng.
  · Ô tương quan chỉ xét các phiên đến as_of.
(e) QA-T12-01: làm rõ đặc tả TWR khi NAV về 0 rồi không phục hồi.
(f) QĐ-9: ngưỡng T18 tối đa 20 giây cho 500 giao dịch × 1260 phiên. Agent đo trung vị 8,0 giây trên Core Ultra 5 125H; TV3 từng báo 19 giây.

Ưu tiên 2 · Chuẩn bị PR, mở sau khi Chủ dự án duyệt QĐ-3.
- PR T09 (21705bc), T12 (28119ca), adapter (44939be). Nội dung đã có ở 04_NOI_DUNG_PR_T09_T12.md.
- Cập nhật SHA ghi trong tài liệu T09, T12, T15 theo F6, F9 của T15-QAC-2.
- Xác nhận dòng vừa sửa trong PR #1 (fce1c14) không cần sửa thêm.

Ưu tiên 3 · T18.
- Bộ nạp 33eb739 giữ nguyên.
- Chờ TV2 trả đầu vào tích hợp (đã giao TV2: đường nạp, transport giả lập, ghim hợp đồng T14 = 2cfaf2617f4b83c321176a23b22676d31ccb0aa6) và Leader ghim bộ SHA tích hợp.
- Không chạy đối chiếu trên stack trước khi có bộ SHA được ghim.

Kiểm chéo TV1: T13-QAC-1 khi TV1 bàn giao T13. Không làm việc mới khác ngoài danh sách này. Báo Leader theo mẫu cũ sau mỗi quyết định.
```

---

## 3. Gửi DO TV1

```text
LEADER → DO TV1 · 18:40 ngày 18/11 · Chủ dự án đã duyệt phương án: TV2 là trục chính. TV1 ưu tiên kiểm chéo cho TV2, sau đó mới tiếp tục việc riêng.

Leader đã ghi nhận:
- T07/T10 nghiệm thu trên bản ghép 6329d612d65153dccf13546cd061bd5cf75e9bd8 với backend 9b8afa1.
- T08/T11-QAC-1 PASS 7/7.
- T14-QAC-2 PASS 4/4 trên hợp đồng 2cfaf26.
- F01 (as_of tường minh không có giá) đã đưa lên Chủ dự án ở L2.

Ưu tiên 1 · Kiểm chéo TV2, phản hồi trong ngày khi TV2 gửi yêu cầu.
- T14-QAC-3: QA runtime T14 và trang quản trị trên nhánh tv2/t14-api-rui-ro, khi TV2 bàn giao.
  Kiểm: số khớp engine T15 0c6c39a; lịch sử ngắn, thiếu giá, phương sai 0; người khác 404; không phải admin 403; admin route cần CSRF; bốn trường hợp as_of; toàn suite PG 0 failed/0 skipped.
- T17-QAC-1: dựng sạch theo README sau T17-IMP-3.
- Nếu T11-IMP-doc chỉ sửa câu chữ OpenAPI: xác nhận diff ngoài docs rỗng và kiem_tra_mau.py thoát 0, thay cho chạy lại toàn bộ.

Ưu tiên 2 · T13-IMP-1 (mock) tiếp tục theo phiếu 22-task-implement-tv1-t13-imp-1.md, trên nền 6329d61 và hợp đồng 2cfaf26. Nối API thật (T13-IMP-2) sau khi T14-QAC-3 PASS.

Ưu tiên 3 · T16 (Playwright và hướng dẫn) mở khi có stack T17-IMP-2 chứa T08/T11. T18 của TV3 và T20 của TV2 đều cần T16.

Chuyển minh chứng QA T07/T10 và T08/T11 vào Git theo QĐ-4 khi Chủ dự án duyệt. Báo Leader theo mẫu cũ.
```

---

## 4. Quyết định Chủ dự án cần chốt để mở merge

| Mã | Nội dung | Đề xuất |
|---|---|---|
| QĐ‑3 | Thứ tự merge | #1 T03 → T09 → T12 → adapter → T08 → T06 tích hợp → T11 → PR bản ghép T07/T10, dùng merge commit |
| QĐ‑7 | Xung đột tracker | Giữ bản `main`, cập nhật tracker bằng PR chốt sau mỗi cổng |
| QĐ‑8 | Hợp nhất T07/T10 | Mở một PR từ `tv1/t07-t10-ghep` @ `6329d61` thay cho #7 và #12 |
| L2 | Cách lùi `as_of` | Giữ hành vi T11, sửa câu chữ OpenAPI cho khớp (T11-IMP-doc) |
