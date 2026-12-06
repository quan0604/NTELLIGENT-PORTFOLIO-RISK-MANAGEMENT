# Nguồn quy tắc bước giá và biên độ, T31 (XSTC phiên thường)

Ngày đọc: 06/12/2026. Người đọc: nhánh `tv2/v2-t31`, theo yêu cầu DO TV2 giao. Đây là bước 0: nguồn phải đọc được từ văn bản gốc trước khi viết mã.

## Kết luận bước 0

- Đạt điều kiện đã đặt. Các điểm sau đọc được từ văn bản gốc (QĐ 22/QĐ-HĐTV và Phụ lục III đi kèm): ranh giới các vùng bước giá, đơn vị lô, biên độ ±7%, quy tắc làm tròn trần và sàn, quy tắc giá tham chiếu và ngày hiệu lực.
- Chưa đọc được (ngoài phạm vi, xem mục 6): HNX, UPCoM, phiên ngoại lệ, biên độ ±20% của Phụ lục III mục 1.4 (không áp dụng ở đợt này).

## 1. Văn bản đã đọc

| Ký hiệu | Nội dung | Ngày ký/hiệu lực | Nguồn đã mở | Mã băm SHA-256 của tệp đã đọc |
|---|---|---|---|---|
| QĐ 22/QĐ-HĐTV | Quy chế Niêm yết và giao dịch chứng khoán niêm yết (SGDCKVN) | Ký ngày 16/3/2026 (Hà Nội). Điều 2: "có hiệu lực kể từ ngày ký" và thay QĐ 22/QĐ-HĐTV ngày 18/4/2025 | https://stream.vnx.vn/VNX/Article/20260318144258312VNX.Quy-che-niem-yet_QD22.pdf (tải về 12.726.100 byte, 48 trang, đọc từ hình quét) | `5496ac3d8666c2fdce9180adec4b59235718bd27d9f654381b5d6ce27086353e` |
| Phụ lục III kèm QĐ 22 (Về tổ chức hoạt động giao dịch) | Đơn vị giao dịch, đơn vị yết giá, biên độ | "Kèm theo Quyết định số 22/QĐ-HĐTV ngày 16 tháng 3 năm 2026" | https://stream.vnx.vn/VNX//Legal/20260318161451415VNX.-PL-Quy-che-niem-yet_QD22.pdf (tải về 10.585.760 byte, 56 trang; Phụ lục III ở trang PDF 49–56, đánh số lại 1–8) | `0a6fe28c132674bd8d863f65a093646465c0be0d11957fc49d945f1074a565aa` |
| Hướng dẫn HOSE (đối chiếu, không phải văn bản quy chế) | Các quy định cần biết khi giao dịch trên HOSE, ấn bản T2.2026 | Không ghi ngày hiệu lực riêng; ghi là ấn bản T2.2026 | https://staticfile.hsx.vn/Uploads/UploadDocuments/2453338/HTGD_Quy%20dinh%20can%20biet%20khi%20GDCK%20tren%20HOSE_T2.2026.pdf (tải về 341.956 byte) | `7d08d232c9fa7b40a08c7fdfc32764fd55dba817ff7f6d1b7ffb730522db0015` |

Danh mục VNX đã mở để tìm đúng tệp: https://vnx.vn/vi/van-ban-phap-ly/6

Các tệp tải về được giữ trong thư mục tạm, không đưa vào repo.

## 2. Các số đã đọc, có điều và trang

### 2.1 Ranh giới vùng bước giá (Phụ lục III, mục 1.2, trang PDF 51, trang in 3)

Trích: "Cổ phiếu, chứng chỉ quỹ đóng" có ba mức: "<10.000" (10 đồng), "10.000-49.950" (50 đồng), "≥ 50.000" (100 đồng).

- Giá dưới 10.000: bước 10.
- Từ 10.000 đến 49.950: bước 50.
- Từ 50.000 trở lên: bước 100.
- Chứng chỉ quỹ ETF và chứng quyền có bảo đảm: bước 10 cho mọi mức giá. Đợt này không áp dụng cho các loại này (xem mục 6).
- Giao dịch thỏa thuận: bước 1 đồng. Không áp dụng cho lệnh giấy (lệnh giấy khớp theo giá đóng cửa).

Theo Điều 30 khoản 1–2 QĐ 22 (trang PDF 26, trang in 23), đơn vị yết giá theo phương thức khớp lệnh "được thực hiện theo quy định tại khoản 4 Điều 14". Điều 14 khoản 4 (trang PDF 17, trang in 14) dẫn sang Phụ lục III. Vì vậy bảng bước giá nằm trong Phụ lục III, không nằm trong thân QĐ 22.

### 2.2 Đơn vị giao dịch, lô (Phụ lục III, mục 1.1, trang PDF 50, trang in 2)

Trích: "Đơn vị giao dịch lô chẵn" bằng "100", "khối lượng tối đa là 500.000". Lô lẻ: "1, khối lượng tối đa là 99". Lô lớn: "1, khối lượng tối thiểu là 20.000".

- Đơn vị lô chẵn của cổ phiếu, chứng chỉ quỹ đóng, ETF và chứng quyền có bảo đảm là 100.
- Điều 34 khoản 3 (trang PDF 30, trang in 27): "Đơn vị giao dịch lô lẻ là 01 cổ phiếu". Lô lẻ không thuộc phạm vi đợt này (lệnh giấy chặn sai lô, xem mã hiện có `invalid_lot_size`).

### 2.3 Biên độ dao động giá (Phụ lục III, mục 1.3, trang PDF 51)

Trích: "±7% so với giá tham chiếu" cho biên độ dao động giá thông thường của cổ phiếu, chứng chỉ quỹ đóng và ETF. Điều 31 khoản 2 (trang PDF 27, trang in 24): biên độ "được thực hiện theo quy định tại khoản 4 Điều 14", tức Phụ lục III.

Biên độ ±20% (Phụ lục III mục 1.4) áp dụng cho ngày giao dịch đầu tiên, sau khi tạm ngừng và các trường hợp không hưởng quyền. Đợt này không áp dụng mục 1.4 (xem mục 6).

### 2.4 Trần, sàn và làm tròn (Điều 32, trang PDF 27–28, trang in 24–25)

Điều 32 khoản 1: "làm tròn xuống đối với giá trần, làm tròn lên đối với giá sàn theo đơn vị yết giá quy định tại Điều 30".

Điều 32 khoản 2a: "Giá trần = Giá tham chiếu + (Giá tham chiếu × Biên độ dao động giá)"; "Giá sàn = Giá tham chiếu – (Giá tham chiếu × Biên độ dao động giá)".

Điều 32 khoản 3: nếu giá trần hoặc giá sàn bằng đúng giá tham chiếu thì "Giá trần điều chỉnh = Giá tham chiếu + 01 đơn vị yết giá", "Giá sàn điều chỉnh = Giá tham chiếu – 01 đơn vị yết giá".

Điều 32 khoản 4: nếu giá sàn điều chỉnh nhỏ hơn hoặc bằng 0 thì giá sàn bằng giá tham chiếu.

Điều 32 khoản 5: nếu giá tham chiếu bằng một đơn vị yết giá thì "Giá trần điều chỉnh = Giá tham chiếu + 01 đơn vị yết giá", "Giá sàn điều chỉnh = Giá tham chiếu".

Hướng dẫn HOSE (mục 7, "Giá trần, giá sàn") nêu cùng công thức và không nêu quy tắc làm tròn. Quy tắc làm tròn chỉ đọc được trong Điều 32 khoản 1.

### 2.5 Giá tham chiếu (Điều 33, trang PDF 28–30, trang in 25–27)

Điều 33 khoản 2 (trang PDF 29, trang in 26): "Giá tham chiếu của cổ phiếu, chứng chỉ quỹ đóng, chứng chỉ quỹ ETF, chứng quyền có bảo đảm trong ngày giao dịch là giá đóng cửa của ngày giao dịch gần nhất trước đó."

Điều 33 khoản 8 (trang PDF 30, trang in 27): giá tham chiếu được làm tròn theo đơn vị yết giá của khoản 1 Điều 30.

Các ngoại lệ tại Điều 33 khoản 4–7 (tách doanh nghiệp, không hưởng quyền, tạm ngừng) không áp dụng cho lệnh giấy trong đợt này. Đợt này chỉ dùng giá đóng cửa của phiên giao dịch liền trước.

### 2.6 Ngày hiệu lực (Điều 2, trang PDF 2, trang in 2)

Trích: "Quyết định này có hiệu lực kể từ ngày ký và thay thế Quyết định số 22/QĐ-HĐTV ngày 18/4/2025". Ngày ký trên trang PDF 1: "Hà Nội, ngày 16 tháng 3 năm 2026".

Ngày hiệu lực của quy tắc trong hệ thống: 16/03/2026. Các phiên trước ngày này dùng quy tắc của QĐ 22/QĐ-HĐTV 18/4/2025, chưa được nạp vào đợt này.

## 3. Hướng dẫn HOSE đối chiếu

Hướng dẫn HOSE (T2.2026) khớp với Phụ lục III: lô chẵn 100, bước 10/50/100 với các ngưỡng 10.000 và 50.000, biên độ ±7%, và công thức trần, sàn. Đây là tài liệu hướng dẫn, không phải văn bản quy chế. Nguồn ràng buộc là QĐ 22 và Phụ lục III.

Bảng dưới là đối chiếu giữa hai nguồn:

| Điểm | QĐ 22 + Phụ lục III | Hướng dẫn HOSE T2.2026 |
|---|---|---|
| Lô chẵn | 100 | 100 |
| Bước giá | <10.000: 10; 10.000–49.950: 50; ≥50.000: 100 | Cùng ngưỡng và cùng bước |
| Biên độ thông thường | ±7% | ±7% |
| Trần và sàn | Điều 32 khoản 2a, 3, 4 | Cùng công thức; không có quy tắc làm tròn |

## 4. Diễn giải cần TV2/Leader xác nhận

Các điểm dưới đây văn bản chưa nói rõ. Đợt này chọn diễn giải và ghi rõ để xác nhận sau.

1. **Bước dùng khi làm tròn trần, sàn.** Điều 32 khoản 1 ghi "làm tròn xuống … theo đơn vị yết giá". Không nói rõ dùng bước của mức giá gốc (giá tham chiếu) hay của mức giá kết quả. Đợt này dùng bước của mức giá kết quả (giá trị trước khi làm tròn), vì giá trần và sàn phải là một giá hợp lệ ở mức giá đó. Ví dụ: tham chiếu 9.990, trần thô 10.689,3, bước 50 ⇒ trần 10.650. Nếu dùng bước của giá tham chiếu (10) thì trần là 10.689. Hai cách cho kết quả khác nhau khi tham chiếu nằm sát 10.000.
2. **Giá tham chiếu khi thiếu giá phiên trước.** Điều 33 khoản 2 không quy định trường hợp thiếu. Đợt này từ chối lệnh với lý do `missing_reference_price`, không đoán (theo yêu cầu DO TV2).
3. **Phạm vi phiên thường.** Lệnh giấy khớp theo giá đóng cửa của phiên mục tiêu. Đợt này coi giá đó là giá phiên thường (ATC) của XSTC. Phiên ngoại lệ và thỏa thuận không được xét.

## 5. Hàng rào đối chiếu với hồ sơ t31

- Hai ca lệch trong `t31.md` đối chiếu theo đây: giá tham chiếu 10.000 với giá 10.101 (không đúng bước 50 của vùng 10.000–49.950) và giá 11.000 (ngoài dải 9.300–10.700). Cả hai bị chặn theo Phụ lục III và Điều 32.
- Ngày hiệu lực 16/03/2026 và công thức trần, sàn đã đọc được, nên đủ điều kiện làm bước 1.

## 6. Chưa đọc được hoặc chưa kiểm

- HNX, UPCoM và biên độ của chúng (không trong phạm vi).
- Biên độ ±20% (Phụ lục III mục 1.4) và các ngoại lệ tại Điều 31 khoản 3 và Điều 33 khoản 4–7.
- Chứng quyền có bảo đảm và ETF (bước 10 cho mọi mức giá, theo Phụ lục III mục 1.2). Đợt này chỉ áp dụng cho cổ phiếu, chứng chỉ quỹ đóng.
- Các sửa đổi QĐ 22 sau 16/03/2026. Trên danh mục VNX chỉ thấy tệp "Quy chế CBTT sửa đổi QĐ31" (công bố thông tin), không thấy tệp sửa đổi QĐ 22. Chưa đối chiếu trang chính thức của SGDCKVN, nên cần kiểm lại trước khi nghiệm thu.
- Bản HOSE 2025 (static2.vietstock.vn) không dùng làm nguồn. Đợt này không đối chiếu với bản đó.
