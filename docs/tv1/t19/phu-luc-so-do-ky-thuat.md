# T19 · Phụ lục sơ đồ kỹ thuật

**Đầu vào T19.** [Ứng viên G5 iprm-submission-71b66e0.zip](https://chatgpt.com/library?file_id=libfile_6ee07820881081918b7dc020e61a25d2&account_id=personal), `VERSION` commit `71b66e0f3cfff3e1599c7bd8665b5d219cc9d377`, SHA-256 `f835362e48e55fbd076a330325ffe58a779fe8a0331619c725e2377779eae3bd`. Manifest 355/355 tệp và 2/2 checksum khớp.
**Ứng viên G5.** Leader chấp nhận build sạch: exit 0 sau 88 giây, 5/5 dịch vụ healthy, migrate exit 0 tại `0005_login_attempts`. TV1 xác nhận HTTPS 200 trên máy dựng. **T19-QAC-1** chờ seed và diễn tập đủ ba vai.

Sơ đồ trích từ hồ sơ TV2 tại `docs/tv2/architecture.md` và `docs/tv2/erd.md` của **gói G4** (Leader xác nhận):
`iprm-submission-8eee6c1.zip` — SHA-256 `f73f1aefc0c4752457db8308de9d00e10d7024d5e9ba4734b80602ecda0a77ed`,
`VERSION` commit `8eee6c142d688fad0991d1be9f4cdbed46e45aee`, cây `d12c39ab41860f0514deef6c8bd95eb00f78a93a`.
Sơ đồ Use Case và Activity nằm ở [SRS T19](srs-va-so-do.md); mục 8 bổ sung luồng Rủi ro T13 của frontend; mục 10 ghi nguồn,
đồng bộ thuật ngữ với T21 và kết quả rà.

**T21 nguồn** `326265dac9c0e3f7a8587090cb8570a950cbce6c`. **T21-QAC-1 PASS kỹ thuật có ghi chú** trên SHA phát hành này theo [verdict DO TV2](https://chatgpt.com/library?file_id=libfile_b2a81574aa888191a950db23c9119dd3&account_id=personal). Lượt QA độc lập vòng 2 đạt tại `c53b20fda39c3604eff403772ff39a0bacc26f8b`.
T18 `tv3/t18-doi-chieu @ 804181421ff6d20d90cb88f35bedc5c3f9e61309` (đối chiếu bốn lớp, đã nghiệm thu).
Hợp đồng API dùng `docs/hop-dong/openapi.yaml` của đúng gói; Alembic `head` là `0005_login_attempts`.

Sơ đồ Mermaid trong tài liệu là nguồn duy nhất cho bản xuất; khi render PDF/Word phải dùng đúng khối này để tránh lệch hình.

## 1. Kiến trúc tổng thể

[Kiến trúc TV2, mục 1](../../tv2/architecture.md)

```mermaid
flowchart LR
    subgraph Client["Trình duyệt"]
        UI["React + TypeScript + Tailwind + Recharts"]
    end
    subgraph Edge["Bản demo"]
        NGINX["Nginx · HTTPS · phục vụ frontend build"]
    end
    subgraph Backend["FastAPI · một tiến trình"]
        API["Lớp API<br/>router, schema Pydantic, phiên, CSRF"]
        SVC["Lớp nghiệp vụ<br/>kiểm tra quyền sở hữu, giao dịch DB, điều phối"]
        ENG["Engine thuần của TV3<br/>app/analytics/"]
        REPO["Lớp lưu trữ<br/>SQLAlchemy, migration"]
        INT["Tích hợp dữ liệu giá<br/>CSV, Twelve Data"]
    end
    DB[("PostgreSQL")]
    EXT["Twelve Data API"]

    UI -->|"/api/v1 · cookie phiên + X-CSRF-Token"| NGINX --> API
    API --> SVC
    SVC --> ENG
    SVC --> REPO --> DB
    SVC --> INT
    INT --> EXT
    INT --> REPO
```

## 2. Sơ đồ lớp dữ liệu

[Kiến trúc TV2, mục 2](../../tv2/architecture.md)

```mermaid
classDiagram
    direction LR
    class User {
        +UUID id
        +String email
        +String role
        +Boolean is_active
        +Integer failed_login_count
        +DateTime locked_until
    }
    class UserSession {
        +String token_hash
        +DateTime last_seen_at
        +DateTime expires_at
        +DateTime revoked_at
    }
    class LoginAttempt {
        +String key_hash
        +Integer failed_count
        +DateTime locked_until
    }
    class RiskProfile
    class Portfolio
    class Transaction
    class Asset
    class PriceHistory
    class PriceSyncRun {
        +String status
        +DateTime started_at
        +DateTime finished_at
    }
    class AuditLog
    User "1" --> "0..*" UserSession : user_id
    User "1" --> "0..*" Portfolio : user_id
    User "1" --> "1" RiskProfile : user_id
    User "0..1" --> "0..*" AuditLog : actor_user_id
    User "0..1" --> "0..*" PriceSyncRun : người khởi chạy
    Portfolio "1" --> "0..*" Transaction : portfolio_id
    User "1" --> "0..*" Transaction : user_id
    Asset "1" --> "0..*" Transaction : asset_id
    Asset "1" --> "0..*" PriceHistory : asset_id
    PriceSyncRun "0..1" --> "0..*" PriceHistory : lượt đồng bộ
    note for LoginAttempt "Khóa theo HMAC của email, không có khóa ngoại"
```

## 3. Sơ đồ thực thể và quan hệ

[ERD TV2, mục 1](../../tv2/erd.md)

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

## 4. Sequence ghi giao dịch

[Kiến trúc TV2, mục 3.1](../../tv2/architecture.md)

```mermaid
sequenceDiagram
    autonumber
    participant UI as Giao diện
    participant API as Lớp API
    participant SVC as Nghiệp vụ
    participant DB as PostgreSQL
    participant ENG as Accounting Engine

    UI->>API: POST /portfolios/{id}/transactions (cookie + X-CSRF-Token)
    API->>API: Xác thực phiên, kiểm tra CSRF, kiểm tra schema
    API->>SVC: add_transaction(current_user, id, payload)
    SVC->>DB: BEGIN rồi SELECT portfolio WHERE id AND user_id FOR UPDATE
    DB-->>SVC: danh mục (hoặc không có → 404)
    SVC->>DB: Đọc toàn bộ sổ giao dịch theo (trade_date, sequence)
    SVC->>ENG: replay(sổ giao dịch + giao dịch mới)
    ENG-->>SVC: vị thế, tiền mặt, hoặc nguyên nhân số dư âm
    alt Lịch sử hợp lệ
        SVC->>DB: INSERT giao dịch với sequence = last_sequence + 1
        SVC->>DB: UPDATE portfolios.last_sequence rồi COMMIT
        SVC-->>API: giao dịch đã lưu
        API-->>UI: 201
    else Số dư tiền hoặc số lượng âm tại một ngày nào đó
        SVC->>DB: ROLLBACK
        API-->>UI: 409 insufficient_cash hoặc insufficient_quantity
    end
```

## 5. Sequence đọc hiệu suất và rủi ro

[Kiến trúc TV2, mục 3.2](../../tv2/architecture.md)

```mermaid
sequenceDiagram
    autonumber
    participant UI as Dashboard
    participant API as Lớp API
    participant SVC as Nghiệp vụ
    participant DB as PostgreSQL
    participant ENG as Engine định giá / rủi ro

    UI->>API: GET /portfolios/{id}/performance?period=3M
    API->>SVC: get_performance(current_user, id, period)
    SVC->>DB: Sổ giao dịch của danh mục (đã lọc theo user_id)
    SVC->>DB: Giá đóng cửa theo lịch XNYS cho các mã trong kỳ
    SVC->>ENG: value_and_twr(sổ giao dịch, giá, lịch phiên)
    ENG-->>SVC: chuỗi NAV, lợi suất ngày, TWR, phiên thiếu giá
    SVC->>SVC: Gắn ngày chốt, kỳ tính, đơn vị, nguồn giá, data_status, reason
    SVC-->>API: DTO
    API-->>UI: 200 (giá trị chưa tính được là null kèm lý do)
```

## 6. Sequence đồng bộ giá

[Kiến trúc TV2, mục 3.3](../../tv2/architecture.md)

```mermaid
sequenceDiagram
    autonumber
    actor A as Quản trị viên
    participant API as POST /admin/price-sync
    participant SVC as start_run
    participant DB as PostgreSQL
    participant BG as Tác vụ nền
    participant TD as Twelve Data
    A->>API: Yêu cầu đồng bộ giá
    API->>SVC: start_run
    SVC->>DB: pg_advisory_xact_lock
    SVC->>DB: Đánh dấu failed các lượt running đã quá hạn
    alt Còn lượt đang chạy
        SVC->>DB: Commit việc đánh dấu lượt quá hạn
        API-->>A: 409 sync_already_running
    else Chưa cấu hình nhà cung cấp giá
        SVC->>DB: Commit việc đánh dấu lượt quá hạn, không tạo lượt mới
        API-->>A: 503 price_provider_not_configured
    else Được phép chạy
        SVC->>DB: INSERT price_sync_runs với status running, rồi commit
        API-->>A: 202 Accepted
        API->>BG: Thêm tác vụ nền với session riêng
    end
    BG->>DB: Pha 1, lập kế hoạch khoảng ngày, commit để kết thúc giao dịch đọc
    BG->>TD: Pha 2, gọi nhà cung cấp, không giữ giao dịch hay khóa hàng
    BG->>DB: Pha 3, upsert price_history, ghi kết quả và audit, commit
    alt Lỗi ở bất kỳ pha nào
        BG->>DB: Rollback, đánh dấu failed, chỉ ghi tên loại lỗi
    end
    Note over BG,DB: Kết quả cuối: success nếu không thiếu mã, partial nếu thiếu mã nhưng có dòng hợp lệ, failed nếu thiếu mã và không có dòng hợp lệ
```

## 7. Sequence đăng nhập

[Kiến trúc TV2, mục 5](../../tv2/architecture.md)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant FE as Trình duyệt
    participant API as POST /auth/login
    participant Slot as Chỗ băm (LOGIN_HASH_CONCURRENCY)
    participant DB as PostgreSQL
    U->>FE: Nhập email và mật khẩu
    FE->>API: Gửi yêu cầu đăng nhập
    API->>API: Kiểm tra Origin
    API->>Slot: Xin chỗ băm
    Note over API,DB: Phiên DB chưa mở kết nối cho tới truy vấn đầu tiên
    alt Không có tài khoản, hoặc tài khoản bị vô hiệu hóa
        API->>API: burn_password_check, băm giả để cân thời gian
        API->>DB: INSERT login_attempts ON CONFLICT DO NOTHING, rồi SELECT FOR UPDATE
        alt Đang bị khóa
            API-->>FE: 429 too_many_attempts kèm retry_after_seconds
        else Chưa bị khóa
            API->>DB: Tăng failed_count, ghi auth.login_failed, khóa nếu đủ ngưỡng
            API-->>FE: 401 invalid_credentials
        end
    else Tài khoản đang hoạt động
        API->>DB: SELECT users FOR UPDATE
        alt Đang bị khóa
            API-->>FE: 429 too_many_attempts, không tăng bộ đếm
        else Sai mật khẩu (Argon2id)
            API->>DB: Tăng failed_login_count, ghi auth.login_failed, khóa nếu đủ ngưỡng
            API-->>FE: 401 invalid_credentials
        else Đúng mật khẩu
            API->>DB: Đặt lại bộ đếm, tạo phiên và lưu SHA-256 của mã
            API-->>FE: 200, Set-Cookie ipr_session, csrf_token trong thân
        end
    end
```
## 8. Luồng Rủi ro T13 trên frontend

Bổ sung theo T13 đã nghiệm thu `d4cefcb494063b396ffb9ed7c529f5a1c1a4df8f`; hành vi UI đối chiếu tại T16 `5cfc669`.
Sơ đồ dưới mô tả đúng thứ tự gọi của `RiskPage` → `getRisk` → phản hồi → `RiskContent`, kèm chế độ dữ liệu mẫu offline.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant P as RiskPage
    participant C as API client
    participant API as Route getRisk
    participant SVC as Dịch vụ rủi ro (T14)
    participant ENG as Engine T12/T15
    participant DB as PostgreSQL

    U->>P: Mở /portfolios/{id}/risk từ danh mục hoặc Dashboard
    P->>P: Đọc VITE_DASHBOARD_DATA_SOURCE
    alt Chế độ mẫu (sample)
        P->>P: Đọc bộ ví dụ offline, hiện nhãn "Dữ liệu mô phỏng"
    else Mặc định (API thật)
        P->>C: getRisk(id, kỳ, as_of)
        C->>API: GET ?period=...&as_of=...
        API->>API: Xác thực phiên, kiểm quyền sở hữu (404 trước 422)
        API->>SVC: risk(db, portfolio, period, as_of)
        SVC->>DB: Sổ giao dịch, giá đóng cửa theo lịch XNYS
        SVC->>ENG: performance + valuation + allocation + pearson
        ENG-->>SVC: chỉ số, tỷ trọng, ma trận, danh sách thiếu giá
        SVC-->>API: RiskAnalytics (số đã làm tròn hai chữ số)
        API-->>C: 200
        C-->>P: Dữ liệu
        P->>P: Kiểm portfolio_id và period khớp yêu cầu
        P->>U: Hiện thẻ chỉ số, tập trung vốn, heatmap, thiếu giá
    end
    U->>P: Đổi kỳ hoặc ngày chốt
    P->>C: Gọi lại với tham số mới
```

**Quy tắc hiển thị đi kèm** (đã kiểm bằng 26 test hợp đồng, 8 ca Playwright rủi ro trên G4 và bảng đối chiếu T18):

| Trường hợp | Hành vi UI |
|---|---|
| Giá trị `null` | Hiện **—** kèm câu lý do theo `reason`: `insufficient_observations`, `missing_prices`, `zero_variance`, `no_nav_baseline`, `no_positions`, `no_transactions`. |
| Ô tương quan chưa xác định | Nhãn ngắn **Thiếu mẫu** hoặc **Phương sai 0**; bấm ô để xem số cặp quan sát và giá thiếu của cặp. |
| Ngành `unclassified` | Hiện **Chưa phân loại** (không hiện khóa hợp đồng). |
| Quá 20 mã | Ma trận chỉ 20 mã lớn nhất, ghi *Hiển thị 20 / 21 mã đang nắm giữ*; bảng tỷ trọng vẫn đủ mã. |
| NAV bằng 0 | Hai bảng tỷ trọng rỗng, thông báo *NAV bằng 0 tại ngày chốt*, tương quan `no_data`. |
| Lỗi 404/422 | Khối lỗi API kèm thông điệp; không hiện nút thử lại cho lỗi không thể khắc phục. |

## 9. Danh mục hình và kiểm tra trước khi xuất bản

| Mã | Hình | Vị trí | Dùng ở |
|---|---|---|---|
| H-01 | Kiến trúc tổng thể | mục 1 | Chương thiết kế, slide 5 |
| H-02 | Sơ đồ lớp dữ liệu | mục 2 | Chương thiết kế, phụ lục |
| H-03 | ERD | mục 3 | Chương dữ liệu, phụ lục |
| H-04 | Sequence ghi giao dịch | mục 4 | Chương triển khai nghiệp vụ, slide 6 |
| H-05 | Sequence đọc hiệu suất và rủi ro | mục 5 | Chương triển khai, slide 7 |
| H-06 | Sequence đồng bộ giá | mục 6 | Chương tích hợp |
| H-07 | Sequence đăng nhập | mục 7 | Chương bảo mật |
| H-08 | Luồng Rủi ro T13 (frontend → getRisk) | mục 8 | Chương rủi ro, slide 4 và 7 |
| H-09 | Use Case toàn hệ thống | [SRS, mục 5](srs-va-so-do.md) | Chương yêu cầu, slide 2 |
| H-10 | Activity ghi giao dịch | [SRS, mục 6.1](srs-va-so-do.md) | Chương nghiệp vụ |
| H-11 | Activity xem rủi ro T13 | [SRS, mục 6.2](srs-va-so-do.md) | Chương rủi ro, slide 4 |

**Kiểm tra trước khi xuất bản (đã chạy ngày 21/11/2026).**

- [x] Rà 11 sơ đồ từ đúng khối Mermaid trong hai tệp; cấu trúc `alt/end`, nút và nhãn đều hợp lệ (script kiểm `check_mermaid_strict.py`).
- [x] Tên lớp, bảng, cột trong H-02, H-03 khớp `docs/tv2/architecture.md` mục 2 và `docs/tv2/erd.md` mục 1 của G4; Alembic `head` là `0005_login_attempts`.
- [x] Mã lỗi và mã trạng thái trong H-04…H-08 khớp `docs/hop-dong/openapi.yaml` của G4 (401/403/404/409/422; `insufficient_cash`, `insufficient_quantity`, `csrf_failed`, `sync_already_running`, `price_provider_not_configured`).
- [x] Mỗi hình có chú thích nguồn (mục, tệp) và số hiệu H-xx khi đưa vào báo cáo.
- [x] Không còn nhãn chờ trong bộ tài liệu T19; số liệu và ảnh đều dẫn nguồn G4/T18/T21.
## 10. Nguồn, đồng bộ thuật ngữ và kết quả rà

### 10.1. Bản đồ hình → nguồn → mục T21

| Hình | Nguồn trong G4 | Mục T21 tương ứng |
|---|---|---|
| H-01 Kiến trúc | `docs/tv2/architecture.md` mục 1 | mục 8 (nguồn dữ liệu) |
| H-02 Lớp dữ liệu | `docs/tv2/architecture.md` mục 2 | mục 1 (độ chính xác, quy tắc 6/4/2) |
| H-03 ERD | `docs/tv2/erd.md` mục 1 | mục 2, 7 (NAV, phiên XNYS) |
| H-04 Ghi giao dịch | `architecture.md` mục 3.1 | mục 3 (TWR, dòng tiền) |
| H-05 Đọc hiệu suất và rủi ro | `architecture.md` mục 3.2 | mục 3–6 |
| H-06 Đồng bộ giá | `architecture.md` mục 3.3 | mục 8 (CSV, adapter, stub) |
| H-07 Đăng nhập | `architecture.md` mục 5 | — |
| H-08 Luồng Rủi ro T13 | mã frontend của G4 (`RiskPage`, `risk-data.ts`) | mục 4–7 |
| H-09 Use Case | SRS T19 mục 5 | mục 10 (bộ ca) |
| H-10 Activity ghi giao dịch | SRS T19 mục 6.1 | mục 3 |
| H-11 Activity xem rủi ro | SRS T19 mục 6.2 | mục 4–7 |

### 10.2. Thuật ngữ dùng thống nhất trong hồ sơ

| Trong hồ sơ | Trong T21 | Trường API |
|---|---|---|
| Ngày chốt | `as_of` | `as_of` |
| Kỳ hiệu lực | kỳ tính sau hiệu lực | `period.type`, `period.start`, `period.end` |
| Chỉ số đã làm tròn | quy tắc 6/4/2 | `metrics.*.value` (chuỗi) |
| Chưa xác định | — kèm lý do | `value = null`, `reason` |
| Thiếu giá | missing_prices | `data_status`, `missing_prices`, `missing_prices_total` |
| Vị thế lớn nhất | tập trung vốn | `concentration.largest_position(_symbol)` |
| Tỷ trọng tiền mặt | tiền mặt riêng | `concentration.cash_weight` |
| Ngành chưa phân loại | `unclassified` | `concentration.by_sector[].sector` |
| Ca thiếu giá tại ngày chốt | GAP-CHOT | `as_of` trong khoảng thiếu |
| Ca có giá sau ngày chốt | GAP-SAU | `as_of` trước phiên có giá |
| Ca đủ dữ liệu | FULL | `data_status = ok` |
| Ca hồi phục | RESTORE | thiếu giá được bổ sung |

### 10.3. Số liệu đối chiếu đã dẫn trong hồ sơ

| Nhóm | Nội dung | Nguồn |
|---|---|---|
| Dashboard G4, 19/10/2026, kỳ `ALL` | NAV 1.018,00 USD; TWR +1,80%; AAPL 51,08%; tiền mặt 48,92% | Ảnh `g4-dashboard-1910.png`, `ui-api.json` (API 1018.00 / 1.80 / 51.08 / 48.92) |
| Dashboard G4, 15/10/2026, kỳ `ALL` | NAV 1.003,00; TWR 0,30%; AAPL 50,35%; tiền mặt 49,65% | `ui-api.json` lượt chụp T19 |
| Risk G4, chốt 15/10, kỳ `ALL` 13–19/10 | MDD 0,50%; Volatility/Sharpe — (2 quan sát) | Ảnh `g4-risk-1510.png` |
| Risk G4, 21 mã, chốt 13/10 | 20/21 mã; ngành Chưa phân loại 4,76% | Ảnh `g4-risk-21-ma.png` |
| T18 IMP | 104/104 phép (26/ca × 4 ca); 76/76 check engine/API; UI 4/4 ca | T18-IMP-5 lượt 2, `case4-comparison.json`, `api-engine.json` |
| T18 QA S2 | 219/219 engine; 219/219 API; 63/63 ô UI + 15/15 trở lại FULL | Hồ sơ 50 · Nghiệm thu T18; manifest `b7f93051…` |
| T18 QA S3 | GAP-CHOT `as_of=2026-10-05`: HTTP 200; 11/11 engine; 11/11 API; 18/18 ô Risk UI; kho 224 dòng (90 dòng sau 05/10) | biên bản S3, manifest `adcd7d7c…` |
| QĐ-9/T12-R1 | IMP: engine trung vị 7,158995 s, HTTP 18,586347 s. QA: engine 6,346352 s (≤ 20 s), HTTP 17,319476 s | T18 IMP mục 12, T18-QAC-1 mục 12 |
