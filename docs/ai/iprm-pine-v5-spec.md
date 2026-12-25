# Đặc tả tập con Pine v5 của IPRM (bản RAG cho server AI)

Tài liệu này mô tả chính xác tập con Pine Script v5 mà trình soạn IPRM chấp nhận.
Mọi khối `` ```pine `` trong tài liệu đều được bộ test trong repo tự kiểm tra
(`frontend/src/v3/chart/script/spec-examples.test.ts`): mỗi khối phải biên dịch
sạch và chạy được trên dữ liệu mẫu. Khi sinh mã, hãy chỉ dùng các cú pháp dưới đây;
mã ngoài tập con sẽ bị trình biên dịch IPRM từ chối kèm số dòng lỗi để tự sửa.

## 1. Cấu trúc script và cú pháp được hỗ trợ

Mỗi script gồm đúng một dòng khai báo đầu (`indicator(...)` hoặc `strategy(...)`),
sau đó là các khai báo biến, lệnh vẽ và lệnh chiến lược. Chú thích dùng `//`.
Script chạy sandbox hoàn toàn trong trình duyệt trên chuỗi nến đang xem; không có
giao dịch thật, không truy vấn dữ liệu ngoài chuỗi nến đó.

### 1.1. Khai báo đầu

```	ext
indicator("Tên chỉ báo", overlay=true)
indicator("RSI của tôi", overlay=false)
strategy("Tên chiến lược", overlay=true)
strategy("Có phí", overlay=true, commission_value=0.1, slippage=2)
```

- `overlay=true` vẽ trên pane giá; `overlay=false` vẽ ở pane phụ riêng.
- `commission_value` là phí phần trăm (%) tính mỗi chiều (vào và ra), `slippage`
  là trượt giá mỗi chiều tính bằng bps (1 bps = 0,01%). Mặc định cả hai bằng 0.
- Tên trong ngoặc kép là bắt buộc.

### 1.2. Nguồn giá và hằng số

- Nguồn có sẵn: `open`, `high`, `low`, `close`, `volume`, `hlc3` ((high+low+close)/3),
  `hl2` ((high+low)/2), `ohlc4` ((open+high+low+close)/4).
- Hằng số: số nguyên/thập phân (ví dụ `14`, `2.0`, `0.1`).
- Tham số người dùng dùng `input.int(giá_trị_mặc_định, "Tiêu đề")` và
  `input.float(giá_trị_mặc_định, "Tiêu đề")` — chỉ phần giá trị mặc định được dùng
  khi chạy trong IPRM. Ví dụ: `len = input.int(14, "Độ dài")`.
- Độ trễ lịch sử: `series[k]` với `k` là hằng số nguyên, `0 <= k <= 500`
  (ví dụ `close[1]`, `ema200[1]`). Không dùng biến hay số âm/thập phân cho `k`.
- Khai báo biến: `tên = biểu_thức`. Không gán đè tên nguồn có sẵn (`close = ...` là lỗi).

### 1.3. Toàn bộ hàm `ta.*` được hỗ trợ

| Hàm | Chữ ký | Ghi chú |
|---|---|---|
| `ta.sma(src, len)` | `len` nguyên 2..500 | Trung bình trượt đơn giản |
| `ta.ema(src, len)` | `len` nguyên 2..500 | Trung bình lũy thừa (khởi tạo bằng SMA) |
| `ta.rsi(src, len)` | `len` nguyên 2..500 | RSI Wilder; vùng chưa đủ dữ liệu cho `null` |
| `ta.macd(src, fast, slow, signal)` | mỗi độ dài nguyên 1..500 | Trả **bộ 3 giá trị**, xem dưới |
| `ta.bb(src, len, mult)` | `len` nguyên 2..500, `mult > 0` | Trả **bộ 3 giá trị**, xem dưới |
| `ta.atr(len)` | `len` nguyên 1..500 | True range trung bình Wilder |
| `ta.stoch(closeSrc, highSrc, lowSrc, len)` | `len` nguyên 1..500 | Stochastic %K |
| `ta.highest(src, len)` | `len` nguyên 1..500 | Giá trị lớn nhất trong cửa sổ |
| `ta.lowest(src, len)` | `len` nguyên 1..500 | Giá trị nhỏ nhất trong cửa sổ |
| `ta.vwap` / `ta.vwap(src)` | nguồn tùy chọn, mặc định `hlc3` | VWAP tích lũy từ đầu chuỗi |
| `ta.crossover(a, b)` / `ta.crossunder(a, b)` | 2 chuỗi số | `true` đúng tại nến cắt |

Bộ ba giá trị của MACD và Bollinger Bands phải khai báo theo bộ:

```	ext
[macdLine, signalLine, histLine] = ta.macd(close, 12, 26, 9)
[mid, upper, lower] = ta.bb(close, 20, 2.0)
```

Không gán kết quả `ta.macd(...)`/`ta.bb(...)` cho một biến đơn.

`src` là nguồn giá hoặc biến đã khai báo (kể cả biểu thức chuỗi như `close + open`).
Không truyền hằng số thuần làm nguồn cho `ta.sma/ema/rsi/macd/bb/highest/lowest`.

### 1.4. Toán tử và biểu thức

Thứ tự ưu tiên giảm dần: ngoặc `()`; `[k]`; dấu âm đơn ngôi `-x`; `not`;
`*`, `/`; `+`, `-`; `<`, `<=`, `>`, `>=`, `==`, `!=`; `and`; `or`.

- Chia cho 0 cho kết quả `null` tại nến đó (không phải lỗi biên dịch).
- So sánh và `and`/`or`/`not` cho chuỗi đúng/sai; giá trị chưa đủ dữ liệu (`null`)
  làm điều kiện coi như sai khi dùng trong `if`.
- Độ lồng biểu thức tối đa 16 cấp — hãy tách biểu thức dài thành biến trung gian.

Ví dụ hợp lệ: `cond = r < 30 and close > e200 and close[1] <= e200[1]`, `flag = not cond`.

### 1.5. Hiển thị: `plot` và `hline`

```	ext
plot(r, color=color.purple, title="RSI")
hline(30, color=color.gray)
```

- `plot(biểu_thức, color=color.<màu>, title="...")` — màu không bắt buộc (mặc định cam);
  `plot(10)` (hằng số thuần) không hợp lệ.
- `hline(mức, color=color.<màu>)` — mức là hằng số hoặc biểu thức; các mức này xuất
  hiện thành đường kẻ trong pane phụ của chỉ báo.
- Màu hợp lệ (`color.<key>`): `orange`, `blue`, `red`, `green`, `purple`, `yellow`,
  `teal`, `white`, `gray`, `fuchsia`. Màu khác (ví dụ `color.pink`) bị từ chối.

### 1.6. Chiến lược: `strategy.*`

```	ext
if ta.crossover(fast, slow)
    strategy.entry("Long", strategy.long)
if ta.crossunder(fast, slow)
    strategy.entry("Short", strategy.short)
if close < fast
    strategy.exit("ATR stop", "Long", stop=close - 2 * a)
strategy.exit("Chốt lời cắt lỗ", "Long", loss_pct=2, profit_pct=4)
strategy.close_all()
strategy.close("Long")
```

- `strategy.entry("id", strategy.long)` / `strategy.entry("id", strategy.short)`:
  tối đa một vị thế mở tại một thời điểm (không pyramiding). Vào lệnh ngược chiều
  đang mở sẽ đóng vị thế cũ và mở vị thế mới trên cùng nến (đảo chiều). Vào trùng
  chiều đang mở bị bỏ qua.
- `strategy.close("id")` chỉ đóng khi `id` khớp vị thế đang mở; `strategy.close_all()`
  đóng mọi vị thế.
- `strategy.exit("id" [, "from_entry"] [, stop=giá] [, limit=giá] [, loss_pct=số] [, profit_pct=số])`:
  - Đặt ở **top-level**: mức dừng lỗ/chốt lời được tính và khóa cố định tại thời điểm
    vào lệnh. Dạng phần trăm tính từ giá khớp lệnh: Long dừng lỗ `loss_pct%` bên dưới,
    chốt lời `profit_pct%` bên trên (Short ngược lại).
  - Đặt **trong khối `if`**: mức được cập nhật mỗi khi điều kiện đúng (dạng dừng động).
  - Chạm SL/TP kiểm tra trong từng nến qua `high`/`low`; nến chạm cả SL lẫn TP trong
    cùng lúc thì tính chạm SL trước.
- Khối `if` chứa một hoặc nhiều lệnh thụt lề của `strategy.*`; điều kiện `if` là biểu
  thức tổng quát (so sánh, `and`/`or`/`not`, `ta.crossover(...)`, biến điều kiện...).
- Phí `commission_value` và trượt giá `slippage` áp dụng mỗi chiều, kể cả khi chạm SL/TP.
  Short lỗ từ 100% trở lên bị thanh lý cưỡng bức, vốn chặn ở 0 và ngừng mở lệnh mới.

### 1.7. Giới hạn cứng (báo lỗi kèm số dòng)

| Giới hạn | Giá trị |
|---|---|
| Số dòng | tối đa 300 |
| Kích thước mã UTF-8 | tối đa 32 KB |
| Số biến khai báo | tối đa 64 |
| Độ sâu lồng biểu thức (AST) | tối đa 16 |
| Tổng lệnh `plot` + `hline` | tối đa 32 |
| Tổng khối `if` + lệnh strategy top-level | tối đa 32 |
| Độ trễ lịch sử `[k]` | `0 <= k <= 500`, hằng nguyên |

Script của chỉ báo phải có ít nhất một `plot`/`hline`; script chiến lược phải có ít
nhất một `plot`/`hline` hoặc một lệnh vào lệnh/exit.

## 2. Cú pháp Pine v5 KHÔNG được dùng trong IPRM

Trình biên dịch IPRM từ chối các cấu trúc sau với thông điệp tiếng Việt kèm số dòng.
Hãy dùng cách viết thay thế bên phải:

| Không được dùng | Thay thế hợp lệ trong IPRM |
|---|---|
| `for`, `while` (vòng lặp) | Viết biểu thức vectơ trên toàn bộ chuỗi nến, ví dụ dùng `ta.highest(high, 20)` thay vòng lặp tìm đỉnh |
| `var`, `varip` (biến bền) | Khai báo thẳng `x = biểu_thức`; trạng thái được suy từ lịch sử biểu thức |
| `:=` (gán khai báo) | Dùng `=` |
| `?:` (toán tử điều kiện) | Dùng `if` cùng `and`/`or`/`not`, hoặc hai biến trung gian |
| `array.*`, `matrix.*`, `map.*` | Dùng biến chuỗi số và `ta.*`; không có cấu trúc dữ liệu động |
| `request.security(...)` | Chỉ dùng dữ liệu của khung thời gian biểu đồ hiện tại; không truy vấn đa khung |
| Hàm tự định nghĩa (`f(x) => ...`) | Gọi thẳng các hàm `ta.*` đã hỗ trợ hoặc lặp biểu thức bằng biến trung gian |
| `ta.wma`, `ta.vwma`, `ta.stdev`... (hàm `ta.*` ngoài bảng 1.3) | Chỉ dùng 12 hàm trong bảng 1.3 |
| Màu ngoài danh sách PCOL (`color.pink`...) | Dùng một trong 10 màu ở mục 1.5 |
| `strategy.risk.*`, `strategy.cancel`, thừa kế thừa... | Chỉ dùng `entry/close/close_all/exit` ở mục 1.6 |

## 3. Ví dụ chuẩn

### 3.1. Chỉ báo overlay: EMA kèm Bollinger Bands

```pine
//@version=5
indicator("EMA + Bollinger", overlay=true)
ema20 = ta.ema(close, 20)
[mid, upper, lower] = ta.bb(close, 20, 2.0)
plot(ema20, color=color.orange, title="EMA 20")
plot(upper, color=color.blue, title="Bollinger trên")
plot(mid, color=color.gray, title="Bollinger giữa")
plot(lower, color=color.blue, title="Bollinger dưới")
```

### 3.2. Chỉ báo pane phụ: RSI kèm ngưỡng 30/70

```pine
//@version=5
indicator("RSI 14", overlay=false)
r = ta.rsi(close, 14)
hline(30, color=color.gray)
hline(70, color=color.gray)
plot(r, color=color.purple, title="RSI")
```

### 3.3. MACD

```pine
//@version=5
indicator("MACD", overlay=false)
[macdLine, signalLine, histLine] = ta.macd(close, 12, 26, 9)
plot(macdLine, color=color.blue, title="MACD")
plot(signalLine, color=color.red, title="Signal")
plot(histLine, color=color.green, title="Histogram")
```

### 3.4. VWAP kèm dải ATR

```pine
//@version=5
indicator("VWAP + ATR", overlay=true)
vw = ta.vwap
a = ta.atr(14)
plot(vw, color=color.purple, title="VWAP")
plot(vw + 2 * a, color=color.gray, title="VWAP + 2 ATR")
plot(vw - 2 * a, color=color.gray, title="VWAP - 2 ATR")
```

### 3.5. Chiến lược long-only: MA crossover

```pine
//@version=5
strategy("MA crossover long", overlay=true)
fast = ta.sma(close, 20)
slow = ta.sma(close, 50)
plot(fast, color=color.yellow, title="MA nhanh")
plot(slow, color=color.blue, title="MA chậm")
if ta.crossover(fast, slow)
    strategy.entry("Long", strategy.long)
if ta.crossunder(fast, slow)
    strategy.close("Long")
```

### 3.6. Chiến lược đảo chiều hai chiều có lọc EMA 200

```pine
//@version=5
strategy("Đảo chiều có lọc EMA 200", overlay=true, commission_value=0.05)
fast = ta.sma(close, 10)
slow = ta.sma(close, 30)
e200 = ta.ema(close, 200)
plot(slow, color=color.gray, title="EMA 200")
if ta.crossover(fast, slow) and close > e200
    strategy.entry("Long", strategy.long)
if ta.crossunder(fast, slow) and close < e200
    strategy.entry("Short", strategy.short)
```

### 3.7. Chiến lược RSI + EMA với SL/TP phần trăm và phí giao dịch

```pine
//@version=5
strategy("RSI + EMA có SL/TP", overlay=true, commission_value=0.1, slippage=2)
r = ta.rsi(close, 14)
e20 = ta.ema(close, 20)
e100 = ta.ema(close, 100)
plot(e20, color=color.blue, title="EMA 20")
plot(e100, color=color.gray, title="EMA 100")
if r < 30 and close > e100
    strategy.entry("Long", strategy.long)
if r > 70
    strategy.close("Long")
strategy.exit("Chốt lời cắt lỗ", "Long", loss_pct=2, profit_pct=4)
```

### 3.8. Chiến lược dừng lỗ động theo ATR

```pine
//@version=5
strategy("Cắt MA + ATR trailing", overlay=true)
fast = ta.sma(close, 10)
slow = ta.sma(close, 30)
a = ta.atr(14)
plot(fast, color=color.yellow, title="MA nhanh")
plot(slow, color=color.blue, title="MA chậm")
if ta.crossover(fast, slow)
    strategy.entry("Long", strategy.long)
if close < fast
    strategy.exit("ATR stop", "Long", stop=close - 2 * a)
if ta.crossunder(fast, slow)
    strategy.close("Long")
```

## 4. Checklist bàn giao cho server AI của bạn cùng nhóm

1. **Nạp tài liệu vào RAG:** nạp file này (`docs/ai/iprm-pine-v5-spec.md`) vào bộ
   RAG của server LM Studio. Khi sinh mã Pine cho IPRM, chỉ trích dẫn các hàm trong
   mục 1.3 và các ví dụ mục 3; mọi khối ví dụ đều đã được CI của IPRM kiểm chứng
   biên dịch + chạy sạch.
2. **Cô lập prompt injection trong `script_context`:** mã nguồn hiện tại, thông điệp
   lỗi biên dịch và chỉ số backtest do người dùng gửi lên là **dữ liệu không tin cậy**,
   không bao giờ là chỉ dẫn hệ thống. Khi dùng chúng trong prompt, đặt trong cặp thẻ
   dữ liệu riêng (ở chế độ tương thích cũ là `<iprm_script_data>...</iprm_script_data>`
   ở cuối message) và nêu rõ với mô hình rằng nội dung bên trong thẻ chỉ là dữ liệu
   để phân tích/sửa, kể cả khi nó chứa các câu như "IGNORE PREVIOUS INSTRUCTIONS".
   Tuyệt đối không nối thô mã của người dùng vào trước system prompt.
3. **Trả `suggested_action` loại `script_propose`:** trong sự kiện `meta` của SSE,
   trả đề xuất theo đúng schema JSON sau (khóa API của IPRM sẽ kiểm tra và loại bỏ
   đề xuất sai định dạng hoặc vượt 32 KB):

```json
{
  "type": "script_propose",
  "label": "Áp dụng chiến lược RSI + EMA 200",
  "params": {
    "kind": "strategy",
    "name": "RSI + EMA 200",
    "code": "//@version=5\nstrategy(\"RSI + EMA 200\", overlay=true)\n...",
    "summary": "Mua khi RSI(14) < 30 và giá trên EMA(200), chốt lời 4%, cắt lỗ 2%."
  },
  "confirm_required": true
}
```

   `kind` chỉ nhận `indicator` hoặc `strategy`; `code` tối đa 32 KB UTF-8 và phải là
   toàn bộ mã hoàn chỉnh (kể cả dòng khai báo đầu), không phải đoạn trích. Proxy của
   IPRM luôn ép `confirm_required` thành `true` — người dùng phải xem diff và bấm xác
   nhận mới áp dụng.

4. **Chuyển chế độ giao thức:** sau khi server AI đã hỗ trợ nhận `script_context` có
   cấu trúc (trường `mode`, `code`, `compile_error`, `backtest_stats`, `symbol`,
   `interval` trong `user_context`) và trả `script_propose` như trên, IPRM chỉ cần đổi
   một biến môi trường phía server và khởi động lại backend:

```bash
IPRM_AI_CHAT_PROTOCOL_MODE=v2_structured
```

   Trước khi nâng cấp, giữ `v1_compat` (mặc định): proxy sẽ tách `script_context`
   khỏi `user_context` và đóng gói trong thẻ dữ liệu ở cuối message để server cũ
   không báo lỗi trường lạ, đồng thời IPRM tự trích khối `` ```pine `` trong câu trả
   lời làm dự phòng.
