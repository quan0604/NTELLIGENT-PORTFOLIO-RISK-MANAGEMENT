# ERD và quy tắc quyền sở hữu (T02)

Mô hình dữ liệu PostgreSQL cho bản cốt lõi. Kiểu cột là đề xuất để viết migration ở T05. Kiến trúc nằm ở [architecture.md](./architecture.md), hợp đồng API ở [openapi.yaml](../hop-dong/openapi.yaml).

## 1. Sơ đồ

```mermaid
erDiagram
    users ||--o{ sessions : "có"
    users ||--o| risk_profiles : "có một"
    users ||--o{ portfolios : "sở hữu"
    users ||--o{ audit_logs : "thực hiện"
    users ||--o{ price_sync_runs : "kích hoạt"
    portfolios ||--o{ transactions : "ghi"
    assets ||--o{ transactions : "được giao dịch"
    assets ||--o{ price_history : "có giá"
    price_sync_runs ||--o{ price_history : "nạp"

    users {
        uuid id PK
        varchar254 email UK "duy nhất không phân biệt hoa thường"
        text password_hash "Argon2id"
        varchar100 display_name
        text role "user | admin"
        bool is_active
        int failed_login_count
        timestamptz locked_until
        timestamptz last_login_at
        timestamptz created_at
        timestamptz updated_at
    }
    sessions {
        uuid id PK
        uuid user_id FK
        char64 token_hash UK "SHA-256 của mã phiên"
        timestamptz created_at
        timestamptz last_seen_at
        timestamptz expires_at "hạn tuyệt đối"
        timestamptz revoked_at "đăng xuất"
        text user_agent
        inet ip_address
    }
    risk_profiles {
        uuid user_id PK, FK
        text goal
        smallint horizon_years
        text volatility_tolerance
        numeric loss_tolerance_pct
        text liquidity_need
        text investment_style
        text risk_category "conservative | balanced | aggressive, tham khảo"
        timestamptz updated_at
    }
    portfolios {
        uuid id PK
        uuid user_id FK
        text name
        text description
        char3 base_currency "USD"
        int last_sequence "thứ tự ghi giao dịch gần nhất"
        timestamptz created_at
        timestamptz updated_at
    }
    assets {
        bigint id PK
        text symbol UK
        text name
        text asset_type "stock | etf | gold_etf"
        text sector
        char3 currency "USD"
        text exchange
        bool is_active
    }
    transactions {
        uuid id PK
        uuid portfolio_id FK
        int sequence
        date trade_date
        text type "deposit | withdrawal | buy | sell | fee | dividend"
        bigint asset_id FK
        numeric quantity
        numeric price
        numeric amount
        numeric fee
        text note
        text idempotency_key "nullable, từ migration 0002"
        text request_fingerprint "nullable, từ migration 0002"
        uuid created_by FK
        timestamptz created_at
    }
    price_history {
        bigint id PK
        bigint asset_id FK
        date session_date
        numeric close
        text source "csv | twelvedata | fixture"
        bool is_simulated
        uuid sync_run_id FK
        timestamptz updated_at
    }
    price_sync_runs {
        uuid id PK
        text trigger "manual_csv | manual_api | scheduled"
        text source
        text status "running | success | partial | failed"
        timestamptz started_at
        timestamptz finished_at
        date requested_start "null với nạp CSV"
        date requested_end "null với nạp CSV"
        int symbols_requested
        int records_upserted
        int records_rejected
        jsonb missing "[{symbol, date}]"
        text last_error
        uuid triggered_by FK
    }
    audit_logs {
        bigint id PK
        timestamptz occurred_at
        uuid actor_user_id FK
        text action
        text entity_type
        text entity_id
        inet ip_address
        text request_id
        jsonb details
    }
    login_attempts {
        bytea32 key_hash PK "HMAC-SHA256(SECRET_KEY, email chuẩn hóa)"
        int failed_count
        timestamptz locked_until
        timestamptz updated_at
    }
```

## 2. Mô tả bảng

### `users`

| Cột | Kiểu | Ràng buộc và ý nghĩa |
|---|---|---|
| `id` | `uuid` | Khóa chính. |
| `email` | `varchar(254)` | `UNIQUE` trên `lower(email)`. Chuẩn hóa chữ thường khi lưu. |
| `password_hash` | `text` | Chuỗi Argon2id. Không bao giờ trả ra API. |
| `display_name` | `varchar(100)` | Tên hiển thị. |
| `role` | `varchar(16)` | `CHECK (role IN ('user','admin'))`, mặc định `user`. |
| `is_active` | `boolean` | Tài khoản bị vô hiệu không đăng nhập được. |
| `failed_login_count`, `locked_until` | `int`, `timestamptz` | Giới hạn đăng nhập sai của tài khoản có thật đang hoạt động. Đăng nhập đúng thì đặt lại về 0. Email chưa đăng ký và tài khoản bị vô hiệu hóa dùng bảng `login_attempts`. |

### `sessions`

Mỗi dòng là một phiên đăng nhập. Chỉ lưu băm của mã phiên, nên lộ bảng này không lộ phiên dùng được. CSRF token không lưu: server suy ra bằng HMAC-SHA256 từ `SECRET_KEY` và `sessions.id`, nên `GET /auth/me` trả lại được token mà không cần cột riêng.

| Cột | Ghi chú |
|---|---|
| `user_id` | `ON DELETE CASCADE`. |
| `token_hash` | `UNIQUE`. Tra cứu bằng băm của cookie `ipr_session`. |
| `expires_at` | Hạn tuyệt đối. Hạn không hoạt động tính từ `last_seen_at` theo cấu hình. |
| `revoked_at` | Khác `NULL` nghĩa là đã đăng xuất. Phiên bị thu hồi hoặc quá hạn đều trả `401 session_expired`. |

Chỉ mục: `(user_id)` và `(expires_at)` để dọn phiên cũ.

### `risk_profiles`

Quan hệ một–một với `users` (`user_id` vừa là khóa chính vừa là khóa ngoại). Các trường theo bản tóm tắt đồ án: mục tiêu, thời hạn đầu tư, khả năng chấp nhận biến động và tổn thất, nhu cầu thanh khoản, phong cách đầu tư.

| Cột | Giá trị | Ghi chú |
|---|---|---|
| `goal` | `capital_preservation`, `income`, `balanced_growth`, `growth` | Mục tiêu đầu tư. |
| `horizon_years` | `1..50` | Thời hạn đầu tư. |
| `volatility_tolerance` | `low`, `medium`, `high` | Khả năng chấp nhận biến động. |
| `loss_tolerance_pct` | `0..100`, `numeric(5,2)` | Mức tổn thất tối đa chấp nhận, đơn vị phần trăm. |
| `liquidity_need` | `low`, `medium`, `high` | Nhu cầu thanh khoản. |
| `investment_style` | `passive`, `mixed`, `active` | Phong cách đầu tư. |
| `risk_category` | `conservative`, `balanced`, `aggressive` | **Server tính**, chỉ để tham khảo, không phải khuyến nghị đầu tư. |

Quy tắc phân nhóm đề xuất, **cần TV1 và TV3 xác nhận**: cộng điểm `volatility_tolerance` (low 0, medium 1, high 2), `loss_tolerance_pct` (dưới 10 là 0, từ 10 đến dưới 25 là 1, từ 25 là 2) và `horizon_years` (dưới 3 là 0, từ 3 đến dưới 10 là 1, từ 10 là 2). Tổng 0–2 là `conservative`, 3–4 là `balanced`, 5–6 là `aggressive`.

### `portfolios`

| Cột | Ràng buộc |
|---|---|
| `user_id` | `NOT NULL`, khóa ngoại `ON DELETE RESTRICT`. **Đây là chủ sở hữu duy nhất.** |
| `name` | `varchar(100)`, `NOT NULL`. `UNIQUE (user_id, lower(name))`: một người không có hai danh mục trùng tên. |
| `base_currency` | `CHECK (base_currency = 'USD')` trong bản cốt lõi. |
| `last_sequence` | Tăng khi ghi giao dịch, được cập nhật dưới khóa `FOR UPDATE` của hàng này. |

Danh mục chưa có thao tác xóa trong bản cốt lõi, phù hợp yêu cầu "tạo và sửa".

### `assets`

Danh mục mã tài sản dùng chung, **không thuộc người dùng nào**, do TV3 chuẩn bị ở T06. Tiền mặt không phải tài sản trong bảng này mà là số dư của danh mục.

| Cột | Ghi chú |
|---|---|
| `symbol` | `UNIQUE`, viết hoa, API dùng `symbol` để tham chiếu. |
| `asset_type` | `stock`, `etf`, `gold_etf`. Dùng cho phân bổ theo loại. |
| `sector` | Dùng cho phân bổ theo ngành. Cho phép `NULL` với tài sản không có ngành. |
| `currency` | `CHECK (currency = 'USD')`. |
| `exchange` | Sàn niêm yết. Lịch phiên dùng chung XNYS theo kế hoạch. |

### `transactions`

Sổ giao dịch, **chỉ thêm**, không sửa tại chỗ trong bản cốt lõi. Thứ tự tính toán là `(trade_date, sequence)`.

| Cột | Ghi chú |
|---|---|
| `portfolio_id` | Khóa ngoại `ON DELETE RESTRICT`. Chủ sở hữu suy ra từ `portfolios.user_id`. |
| `sequence` | `UNIQUE (portfolio_id, sequence)`. Cấp phát dưới khóa danh mục. Giữ thứ tự ghi cho các giao dịch cùng ngày. |
| `type` | `deposit`, `withdrawal`, `buy`, `sell`, `fee`, `dividend`. |
| `asset_id` | Khóa ngoại tới `assets`. |
| `quantity`, `price`, `amount`, `fee` | `NUMERIC(24,8)`. Không dùng `float`. API giới hạn chặt hơn cột: `quantity` tối đa 6 chữ số thập phân, `price` 4, `amount` 2, `fee` 2, phần nguyên tối đa 12 chữ số. Cột giữ được cả hai. Cột `NUMERIC(24,8)` rộng hơn giới hạn API để chừa chỗ cho thay đổi sau; API chặt hơn cột là chủ đích. |
| `idempotency_key` | **Nullable, có từ migration 0002.** Khóa do header `Idempotency-Key` gửi lên, 8–64 ký tự `[A-Za-z0-9_-]`. `UNIQUE (portfolio_id, idempotency_key)` dạng chỉ mục từng phần với `WHERE idempotency_key IS NOT NULL`, nên giao dịch không gửi khóa không bị ràng buộc. |
| `request_fingerprint` | **Nullable, có từ migration 0002.** Băm của nội dung yêu cầu đã chuẩn hóa, lưu cùng `idempotency_key`. Cùng khóa, cùng băm: trả kết quả cũ (201, `Idempotent-Replayed: true`). Cùng khóa, khác băm: 409 `idempotency_key_reused`. |

Hai cột `idempotency_key` và `request_fingerprint` và chỉ mục trên đã có trong migration `0002` (T08), khớp mô hình `Transaction` trong `backend/app/db/models.py`.

Ràng buộc `CHECK` theo loại, để cơ sở dữ liệu tự chặn dữ liệu sai dù API có lỗi:

| `type` | Bắt buộc | Phải rỗng | Ghi chú tính tiền (theo kế hoạch tổng) |
|---|---|---|---|
| `deposit` | `amount > 0` | `asset_id`, `quantity`, `price`; `fee = 0` | Tăng tiền mặt, là dòng tiền ngoài. |
| `withdrawal` | `amount > 0` | `asset_id`, `quantity`, `price`; `fee = 0` | Giảm tiền mặt, là dòng tiền ngoài. |
| `buy` | `asset_id`, `quantity > 0`, `price > 0`, `fee >= 0` | `amount` | Phí cộng vào giá vốn. |
| `sell` | `asset_id`, `quantity > 0`, `price > 0`, `fee >= 0` | `amount` | Phí trừ vào tiền thu. |
| `fee` | `amount > 0` | `asset_id`, `quantity`, `price`; `fee = 0` | Phí riêng, giảm tiền mặt. |
| `dividend` | `amount > 0` | `quantity`, `price`; `fee = 0` | Cổ tức tiền mặt nhập tay, tăng tiền mặt. `asset_id` tùy chọn để ghi mã chi trả. |

Chỉ mục: `(portfolio_id, trade_date, sequence)` cho đọc theo thứ tự tính toán.

Không có cột "số dư" hay "số lượng nắm giữ" trong bảng này. Số dư và vị thế luôn được **tính lại từ sổ** bằng Accounting Engine để có một nguồn sự thật duy nhất.

### `price_history`

| Cột | Ghi chú |
|---|---|
| `(asset_id, session_date)` | `UNIQUE`. Nạp lại cùng bộ giá cập nhật dòng cũ, không thêm dòng. |
| `close` | `NUMERIC(24,8)`, `CHECK (close > 0)`. Giá đóng cửa gốc, theo ngày phiên XNYS. |
| `source`, `is_simulated` | Ghi nguồn. Dữ liệu mô phỏng phải được đánh dấu `is_simulated = true`. |
| `sync_run_id` | Lần đồng bộ gần nhất đã ghi dòng này, cho phép `NULL`. |

### `price_sync_runs`

Một dòng cho mỗi lần đồng bộ hoặc nạp CSV: nguồn, số bản ghi cập nhật, số bản ghi bị từ chối, danh sách mã/ngày thiếu (`missing`) và lỗi gần nhất. Cho phép chạy lại khi `failed` hoặc `partial`.

`requested_start` và `requested_end` là khoảng ngày phiên yêu cầu của lần gọi API, cho phép `NULL`, và luôn `NULL` với nạp CSV. Hai cột này được thêm bởi migration `0004_price_sync_window` (T11), sau migration 0002.

### `audit_logs`

Nhật ký vận hành, chỉ thêm. `actor_user_id` dùng `ON DELETE SET NULL` để nhật ký còn lại khi tài khoản bị xóa. Cột `details` không chứa mật khẩu, mã phiên hay token.

### `login_attempts`

Bộ đếm đăng nhập sai cho email chưa đăng ký và tài khoản bị vô hiệu hóa (migration `0005`). Tài khoản có thật đang hoạt động vẫn dùng `users.failed_login_count` và `users.locked_until`.

| Cột | Kiểu | Ràng buộc và ý nghĩa |
|---|---|---|
| `key_hash` | `bytea` | Khóa chính, 32 byte = HMAC-SHA256(`SECRET_KEY`, email chuẩn hóa). Không lưu email dạng rõ; đổi `SECRET_KEY` làm khóa cũ vô hiệu. |
| `failed_count` | `int` | `CHECK (failed_count >= 0)`. Đạt `LOGIN_MAX_ATTEMPTS` thì đặt `locked_until`. |
| `locked_until` | `timestamptz` | `NULL` khi không khóa. Hết thời gian khóa thì bộ đếm về 0. |
| `updated_at` | `timestamptz` | Lần ghi gần nhất; chỉ mục `ix_login_attempts_updated_at` cho lệnh dọn. |

Lệnh `python -m app.maintenance purge-login-attempts` xóa dòng đã hết khóa, hoặc không khóa và `updated_at` cũ hơn `LOGIN_LOCK_MINUTES`.

## 3. Quy tắc quyền sở hữu

Chủ sở hữu duy nhất của dữ liệu tài chính là `portfolios.user_id`. Quyền suy ra theo chuỗi khóa ngoại:

| Dữ liệu | Chủ sở hữu | Ai đọc | Ai ghi |
|---|---|---|---|
| `users`, `sessions`, `risk_profiles` | Chính `users.id` | Chủ tài khoản. Quản trị viên chỉ xem danh sách tài khoản, không xem hồ sơ rủi ro. | Chủ tài khoản |
| `portfolios` | `portfolios.user_id` | Chủ danh mục | Chủ danh mục |
| `transactions` | Qua `portfolio_id` → `portfolios.user_id` | Chủ danh mục | Chủ danh mục, qua API giao dịch |
| Dữ liệu phân tích (NAV, TWR, phân bổ, rủi ro) | Không lưu. Tính từ `transactions` và `price_history` của danh mục | Chủ danh mục | Không ghi |
| `assets`, `price_history` | Dùng chung, không thuộc người dùng | Mọi người dùng đã đăng nhập | Chỉ quản trị viên hoặc tác vụ đồng bộ |
| `price_sync_runs`, `audit_logs` | Hệ thống | Chỉ quản trị viên | Chỉ hệ thống |
| `login_attempts` | Hệ thống (khóa HMAC của email, không lưu email) | Chỉ hệ thống | Chỉ hệ thống |

Quy tắc áp dụng ở mọi endpoint có `portfolio_id`:

1. Truy vấn luôn kèm `portfolios.user_id = current_user.id`. Không lấy danh mục theo `id` rồi mới so sánh chủ.
2. Không tồn tại hoặc không phải chủ đều trả `404 not_found`, không phân biệt, để không lộ sự tồn tại.
3. Giao dịch chỉ được tạo qua `POST /portfolios/{id}/transactions`, không nhận `portfolio_id` từ thân yêu cầu.
4. Quản trị viên **không** có đường đọc `portfolios` hay `transactions` của người khác. Việc này khớp bản tóm tắt đồ án.

## 4. Câu hỏi còn mở cho dữ liệu

| # | Câu hỏi | Cần ai |
|---|---|---|
| 1 | Độ chính xác và quy tắc làm tròn tiền (đề xuất lưu `NUMERIC(24,8)`, làm tròn hiển thị 2 chữ số thập phân) | TV3 (T03) |
| 2 | Ngày giao dịch mua/bán có bắt buộc là phiên XNYS không? Nạp/rút ngoài phiên đã được kế hoạch tính vào phiên kế tiếp | TV3 (T03) |
| 3 | Có cần sửa hoặc xóa giao dịch sau khi ghi không? Đề xuất bản cốt lõi chỉ thêm, nhưng người dùng nhập nhầm sẽ cần cách sửa | TV1 (wireframe T01) |
| 4 | Bộ mã và `sector` cho demo, quy tắc `sector` với ETF và ETF vàng | TV3 (T06) |
