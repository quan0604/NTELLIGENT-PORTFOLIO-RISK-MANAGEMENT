# Kiến trúc Modular Monolith (T02)

Tài liệu này mô tả cách backend được tổ chức và dữ liệu đi từ giao diện đến cơ sở dữ liệu. Phạm vi theo [kế hoạch tổng](../../Ke_hoach_phan_cong/00_Ke_hoach_tong.md). Hợp đồng API nằm ở [openapi.yaml](../hop-dong/openapi.yaml), mô hình dữ liệu ở [erd.md](./erd.md).

Trạng thái: **tài liệu mô tả hệ thống đã triển khai** (T05, T08, T11, T14 và bản đóng gói T17). Mục nào còn là thiết kế được ghi rõ ở đầu mục.

## 1. Bức tranh tổng thể

Hệ thống là một ứng dụng backend duy nhất (FastAPI) chia thành các module có ranh giới rõ, phía trước là giao diện React, phía sau là PostgreSQL. Không có microservice. Hai engine của TV3 là thư viện Python thuần, không biết đến FastAPI hay cơ sở dữ liệu.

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

## 2. Các lớp và quy tắc phụ thuộc

| Lớp | Vị trí | Trách nhiệm | Được phép gọi |
|---|---|---|---|
| API | `backend/app/api/v1/` | Định tuyến, ràng buộc kiểu qua Pydantic, đọc phiên, kiểm tra CSRF, ánh xạ lỗi sang mã lỗi ổn định | Lớp nghiệp vụ |
| Schema | `backend/app/schemas/` | Mô hình yêu cầu và phản hồi, khớp `openapi.yaml` | Không gọi lớp nào |
| Nghiệp vụ | `backend/app/services/` | Kiểm tra quyền sở hữu, mở giao dịch cơ sở dữ liệu, khóa danh mục, gọi engine, dựng phản hồi có trạng thái dữ liệu | Lưu trữ, engine, tích hợp giá |
| Engine | `backend/app/analytics/` | **TV3 sở hữu.** Kế toán, định giá, TWR, rủi ro. Nhận dữ liệu qua tham số, trả kết quả `Decimal` | Không gọi gì ngoài thư viện chuẩn |
| Lưu trữ | `backend/app/db/` và `backend/migrations/` | Mô hình SQLAlchemy, phiên cơ sở dữ liệu, migration Alembic | PostgreSQL |
| Tích hợp giá | `backend/app/market_data/` | Nạp CSV, adapter Twelve Data, ghi `price_history` và `price_sync_runs`. Adapter mạng nằm ở đây, tách khỏi `analytics/` | Lưu trữ, mạng |
| Lõi chung | `backend/app/core/` | Cấu hình từ biến môi trường, băm mật khẩu, tạo phiên, mô hình lỗi, `request_id` | Không gọi lớp nghiệp vụ |

**Sơ đồ phụ thuộc kỹ thuật.** Dùng sơ đồ luồng thay vì classDiagram vì các nút là gói module, không phải lớp; mũi tên là import có thật, đọc từ câu `import` trong từng gói.

```mermaid
flowchart TD
    EP["Điểm vào: main.py, maintenance.py, cli.py"]
    API["API: api/v1/ và api/deps.py, định tuyến và phiên"]
    SCH["Schema: schemas/, mô hình yêu cầu và phản hồi"]
    SVC["Nghiệp vụ: services/, quyền sở hữu và giao dịch"]
    ENG["Engine: analytics/, kế toán, định giá, rủi ro"]
    DB["Lưu trữ: db/, mô hình và phiên SQLAlchemy"]
    MKT["Tích hợp giá: market_data/, nạp CSV và Twelve Data"]
    CORE["Lõi chung: core/, cấu hình, lỗi, thời gian, bảo mật"]
    EP --> API
    EP --> SVC
    EP --> MKT
    EP --> DB
    EP --> CORE
    API --> SVC
    API --> SCH
    API --> DB
    API --> CORE
    SVC --> SCH
    SVC --> ENG
    SVC --> DB
    SVC --> MKT
    SVC --> CORE
    MKT --> DB
    MKT --> CORE
    DB --> CORE
```

Ngoại lệ của quy tắc "phụ thuộc chỉ đi xuống" đọc được từ mã, không giấu:

- API import trực tiếp lưu trữ: `api/deps.py:23-24`, `api/v1/admin.py:23`, `api/v1/analytics.py:20`, `api/v1/assets.py:11`, `api/v1/auth.py:25`, `api/v1/portfolios.py:14-15`, `api/v1/profile.py:16-17`, `api/v1/risk.py:19`, `api/v1/transactions.py:19-20`. Cột "Được phép gọi" của API chỉ ghi lớp nghiệp vụ.
- Điểm vào gọi thẳng các tầng bên dưới: `cli.py:34-41` gọi lưu trữ, tích hợp giá và nghiệp vụ; `maintenance.py:25-26` gọi lưu trữ.
- Lưu trữ đọc cấu hình từ lõi chung: `db/session.py:17`. Cột "Được phép gọi" của lưu trữ chỉ ghi PostgreSQL.
- API, nghiệp vụ và tích hợp giá dùng lõi chung, còn nghiệp vụ dùng schema làm mô hình dữ liệu. Hai kiểu này không có trong cột "Được phép gọi"; được ghi nhận là hạ tầng và mô hình dùng chung.

Quy tắc:

1. Phụ thuộc chỉ đi xuống: API → nghiệp vụ → (engine, lưu trữ, tích hợp). Engine không được import `fastapi`, `sqlalchemy` hay `app.db`.
2. Quyền sở hữu được kiểm tra **trong lớp nghiệp vụ** bằng một hàm dùng chung, không rải rác trong router. Router chỉ truyền `current_user`.
3. Mọi truy vấn danh mục lọc theo `user_id` ngay trong câu truy vấn. Danh mục của người khác trả `404 not_found`, không phải `403`, để không lộ sự tồn tại của danh mục.
4. Số tiền và số lượng đi qua toàn bộ hệ thống là `Decimal`, lưu `NUMERIC`, trả JSON dạng chuỗi. Không dùng `float` ở bất kỳ lớp nào.

**Sơ đồ lớp dữ liệu.** Các mô hình SQLAlchemy trong `backend/app/db/models.py`. Sơ đồ chỉ thể hiện khóa ngoại và vài trường liên quan đến đăng nhập và đồng bộ giá. Bảng `login_attempts` không có khóa ngoại.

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

## 3. Luồng dữ liệu chính

### 3.1 Ghi giao dịch (T08)

Đây là luồng cần chặt nhất vì phải giữ số dư tiền và số lượng không âm kể cả khi hai yêu cầu đến cùng lúc hoặc khi nhập lùi ngày.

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

Điểm thiết kế:

- Khóa hàng `portfolios` bằng `FOR UPDATE` làm các yêu cầu cùng danh mục chạy tuần tự. Yêu cầu thứ hai thấy sổ đã có giao dịch của yêu cầu thứ nhất, nên hai lệnh chi vượt số dư cùng lúc không cùng thành công.
- Kiểm tra là **phát lại toàn bộ lịch sử** qua engine. Cách này xử lý cả nhập lùi ngày, vì một giao dịch chèn vào quá khứ có thể làm số dư âm ở một ngày sau đó.
- `sequence` tăng theo từng danh mục, thứ tự tính toán là `(trade_date, sequence)`.
- Chi phí phát lại chấp nhận được với quy mô đồ án. Tối ưu (chỉ phát lại từ ngày bị ảnh hưởng) để sau nếu cần.

#### 3.1.1 Kiểm tra ngày giao dịch

Ngày giao dịch được kiểm tra **trước** khi khóa danh mục, ở lớp nghiệp vụ, để yêu cầu chắc chắn sai không chiếm khóa hàng:

1. Mọi loại: ngày không được sau ngày hiện tại theo giờ New York (`in_future`), không được trước `2015-01-01` (`out_of_range`). Lỗi trả 422 `validation_error` với chi tiết tương ứng. Ngày hôm nay được nhận nếu là phiên.
2. Chỉ `buy` và `sell`: ngày phải là phiên giao dịch của lịch XNYS (NYSE), dựng bằng thư viện `exchange_calendars`. Cuối tuần, ngày nghỉ của sàn (ví dụ Ngày Lao động 2026-09-07) trả 422 `validation_error` với chi tiết `non_trading_session`.

Các loại khác (`deposit`, `withdrawal`, `fee`, `dividend`) nhận mọi ngày hợp lệ và giữ ngày gốc. Theo quy ước T03 mục 3.1 (`docs/tv3/quy-uoc-tinh.md`):

- Nạp và rút ngoài lịch XNYS là dòng vốn ngoài. Chúng giữ ngày gốc và được ghi nhận vào NAV ở phiên XNYS kế tiếp, nên `F_t` của phiên đó đã gồm chúng.
- Phí và cổ tức là nội bộ, không phải dòng vốn (`F_t = 0`). Tác động tiền mặt của chúng cũng được tính vào NAV ở phiên XNYS kế tiếp.

Thư viện `exchange_calendars` cung cấp lịch phiên, nên backend không tự giữ danh sách ngày nghỉ. `backend/pyproject.toml` ghim `exchange-calendars==4.13.3`. Tài liệu này chỉ ghi tên.

Kiểm tra này không thay thế việc phát lại. Một ngày hợp lệ vẫn có thể làm số dư âm ở mốc sự kiện sau đó, và khi đó trả 409 như trên. Kiểm tra số dư được thực hiện ở mỗi mốc sự kiện theo `(trade_date, sequence)`, và `details[].trade_date` của 409 là ngày gốc của sự kiện gây âm.

#### 3.1.2 Khóa gửi lại và trường hợp biên

- **Phạm vi và tuần tự.** Khóa theo danh mục. Hai yêu cầu cùng khóa chạy tuần tự dưới khóa hàng `portfolios`. Nếu vẫn vi phạm UNIQUE `(portfolio_id, idempotency_key)`, server đọc lại khóa rồi trả replay hoặc `idempotency_key_reused`, không bao giờ 500.
- **Khóa không bị tiêu thụ.** Yêu cầu bị từ chối (422, 404, hoặc 409 do số dư) không lưu khóa. Chỉ giao dịch đã ghi mới lưu `idempotency_key` và `request_fingerprint`.
- **Chuẩn hóa nội dung.** `request_fingerprint` là SHA-256 của JSON chuẩn hóa: khóa sắp thứ tự, không khoảng trắng; trường vắng và `null` coi như nhau; giá trị chuỗi giữ nguyên từng ký tự, nên `"5"` và `"5.00"` là hai nội dung khác nhau.
- **Giá thiếu.** Giá thiếu không chặn việc ghi giao dịch. Phần đó được xử lý ở định giá (T11), theo `missing_prices`.

#### 3.1.3 Giới hạn giá trị lệnh

Với `buy` và `sell`, tích `quantity × price` phải từ 0,01 đến 1.000.000.000.000 USD, cả hai biên đều hợp lệ. Ngoài khoảng, server trả 422 `validation_error` với chi tiết `field: quantity`, `code: out_of_range`.

Đây là kiểm tra của server. Schema JSON không kiểm được tích của hai trường, nên `TransactionCreate` chỉ kiểm từng trường (định dạng và số chữ số thập phân).

Chỉ đầu vào (`quantity`, `price`) được lưu, và chúng nằm trong `NUMERIC(24,8)`. Tích, tiền mặt và giá vốn không được lưu; engine giữ bằng `Decimal`, không dùng `float`.

#### 3.1.4 Trường nhận lỗi 409

Engine trả giao dịch đầu tiên làm số dư âm, có thể là một dòng cũ khi chèn lùi ngày. API không dùng dòng đó để chọn `field`. `details[0].field` luôn là một trường có trong thân yêu cầu vừa gửi, chọn theo loại giao dịch đang gửi: `amount` cho `withdrawal` và `fee`; `quantity` cho `buy` (thiếu tiền) và `sell` (thiếu số lượng); `fee` cho `sell` khi phí lớn hơn tiền thu về và tiền mặt không đủ. Thông tin dòng bị ảnh hưởng đi riêng trong `trade_date`, `sequence`, `transaction_id` và `shortfall` để giao diện hiện bên ngoài ô nhập.

#### 3.1.5 Ngày chốt của bảng nắm giữ

`GET /holdings` chỉ cần sổ, không cần giá. `as_of` là ngày dương lịch bất kỳ, mặc định là ngày hiện tại theo giờ New York. Server phát lại mọi giao dịch có `trade_date` nhỏ hơn hoặc bằng `as_of` theo ngày gốc, nên giao dịch vừa ghi, kể cả nạp, rút, phí, cổ tức ngày nghỉ, luôn có mặt. Danh mục trống trả tiền mặt 0 và `positions` rỗng. Khác với `/valuation`, nơi `as_of` là phiên XNYS (xem `AsOf`) và tiền ngày nghỉ được tính vào phiên XNYS kế tiếp.

### 3.2 Đọc hiệu suất và rủi ro (T11, T14)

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

Phản hồi phân tích luôn mang đủ: **giá trị, đơn vị, ngày chốt, kỳ tính, nguồn giá, trạng thái dữ liệu và lý do** khi chưa tính được. Khi thiếu giá, `missing_prices` liệt kê từng cặp mã và ngày bị ảnh hưởng. Quy ước đầy đủ nằm ở [openapi.yaml](../hop-dong/openapi.yaml).

Luồng đọc không gọi nhà cung cấp giá: mọi giá lấy từ `price_history` đã lưu.

**Ngày chốt và kỳ tính.** `as_of` không phải phiên XNYS thì lùi về phiên gần nhất trước đó, và phản hồi ghi phiên đã dùng. Ngày sau hôm nay theo giờ New York bị từ chối (422 `in_future`). Kỳ tính kết thúc tại `as_of`. `start` theo lịch: `1M`, `3M`, `6M`, `1Y` lùi 1, 3, 6, 12 tháng dương lịch (kẹp về cuối tháng nếu tháng đích ngắn hơn), `YTD` là 01/01 của năm `as_of`, `ALL` là giao dịch đầu tiên. `start` hiệu lực = max(`start` theo lịch, giao dịch đầu tiên), trả trong `period.start`. Mẫu số lợi suất đầu kỳ là NAV của phiên XNYS ngay trước `start` hiệu lực, trả trong `baseline`; `baseline` là `null` khi không có phiên nào như vậy. Với `as_of = 2026-10-15` và danh mục mở từ 13/10, `1M`, `3M`, `6M`, `1Y`, `YTD` và `ALL` đều có `start` hiệu lực 13/10, và `baseline` là phiên 12/10 với NAV 0,00. Các mốc theo lịch 15/09 (1M) và 15/07 (3M) không xuất hiện trong phản hồi.

**Rủi ro (T14).** `GET /portfolios/{id}/risk` dùng cùng sổ giao dịch và giá như mục 3.2, đưa vào engine rủi ro để tính Volatility, Sharpe, Max Drawdown, tập trung vốn và ma trận tương quan. Mỗi chỉ số có ngưỡng 20 quan sát riêng. Thiếu mẫu hay phương sai bằng 0 nằm ở trạng thái từng chỉ số, không làm `data_status` cấp phản hồi thành lỗi. `data_status` có ba giá trị `no_data`, `missing_prices`, `ok`, theo thứ tự ưu tiên ghi trong `openapi.yaml`.

**Quản trị (T14).** `GET /admin/users` và `GET /admin/audit-logs` chỉ dành cho `role: admin`; người dùng thường nhận 403. Không có endpoint quản trị nào đọc danh mục hay giao dịch của người dùng. Phản hồi không bao giờ chứa `password_hash`, `ip_address` hay `details`. `actor_email` lấy từ `users.email` qua `actor_user_id`.

### 3.3 Đồng bộ giá (T11)

```mermaid
flowchart LR
    ADMIN["Quản trị viên<br/>POST /admin/price-sync"] --> SVC["Dịch vụ đồng bộ"]
    CLI["Nhà vận hành<br/>lệnh nạp CSV (CLI, không có route)"] --> SVC
    SVC --> RUN["Tạo price_sync_runs<br/>status = running"]
    SVC --> ADP{"Nguồn"}
    ADP -->|"csv"| CSV["Bộ nhập CSV<br/>offline"]
    ADP -->|"twelvedata"| TD["Adapter Twelve Data<br/>timeout, giới hạn yêu cầu"]
    CSV --> UPS["UPSERT price_history<br/>khóa (asset_id, session_date)"]
    TD --> UPS
    UPS --> FIN["Cập nhật price_sync_runs<br/>success / partial / failed<br/>số bản ghi, mã/ngày thiếu, lỗi gần nhất"]
```

Nạp lại cùng bộ giá không tăng số bản ghi vì khóa duy nhất theo mã và ngày phiên. Giá sửa lại được cập nhật. Lỗi nguồn giá làm `status = failed` hoặc `partial`, có thể chạy lại.

Thân yêu cầu có thể là `{}`. Khi bỏ cả `start` và `end`, khoảng đồng bộ là mặc định theo từng mã: `end` là `expected_session_date`, `start` là ngày sau phiên đã có giá mới nhất của mã (hoặc một năm trước `end` nếu mã chưa có giá), nên `requested_start` và `requested_end` của lần chạy là `null`. Chỉ cho một trong hai thì trả 422.

Chỉ một lần đồng bộ chạy tại một thời điểm. Khi đang có lần `running`, `POST /admin/price-sync` trả 409 `sync_already_running` và không tạo lần mới. Thiếu khóa `TWELVE_DATA_API_KEY` thì trả 503 `price_provider_not_configured` và không ghi gì vào `price_sync_runs`. Nạp CSV là lệnh CLI, không có route HTTP, nhưng vẫn ghi một dòng `price_sync_runs` với `trigger = manual_csv`. `GET /prices/status` cho biết `latest_session_date`, phiên kỳ vọng và `is_stale`.

**Sơ đồ đồng bộ giá.** Khớp `backend/app/api/v1/admin.py` (`start_price_sync`) và `backend/app/services/price_sync.py` (`start_run`, `execute_run`, `_finish_fields`).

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

## 4. TV2 cung cấp gì, nhận gì

| Hướng | Nội dung | Khi nào | Nơi nhận |
|---|---|---|---|
| TV2 → TV1 | `openapi.yaml`, JSON mẫu tài khoản và danh mục, mẫu phản hồi lỗi | Cuối tuần 2 | [docs/hop-dong/](../hop-dong/) |
| TV2 → TV1 | API tài khoản, hồ sơ rủi ro, danh mục chạy thật (T05) | Cuối tuần 4 | Cách thử trong [ban-giao-t02.md](./ban-giao-t02.md) khi T05 sẵn sàng |
| TV2 → TV1 | API giao dịch và nắm giữ (T08), định giá/TWR/phân bổ (T11), rủi ro và quản trị (T14) | Tuần 6, 8, 10 | `docs/hop-dong/` và phản hồi mẫu cập nhật |
| TV3 → TV2 | Quy ước tính, ca tính tay, quy tắc làm tròn (T03) | Cuối tuần 2 | `docs/tv3/` (theo TV3) |
| TV3 → TV2 | Danh mục mã tài sản, bộ nhập CSV, bộ giá lịch sử (T06) | Cuối tuần 4 | Bảng `assets`, `price_history` |
| TV3 → TV2 | Accounting Engine với đầu vào/đầu ra và kiểm thử (T09) | Cuối tuần 6 | `backend/app/analytics/` |
| TV3 → TV2 | Module định giá/TWR và adapter giá (T12), Risk Engine (T15) | Tuần 8, 10 | `backend/app/analytics/`, adapter giá |
| TV2 → TV3 | Môi trường chạy dựng sạch để nghiệm thu (T17) | Cuối tuần 12 | README và Docker Compose |

Giao diện giữa TV2 và engine được chốt khi TV3 bàn giao T03 và T09. Đề xuất để bắt đầu: engine nhận danh sách sự kiện giao dịch (cùng cấu trúc với `tests/fixtures/accounting_basic.json`, gồm `sequence`, `date`, `type`, `symbol`, `quantity`, `price`, `fee`, `amount`) và bảng giá, trả vị thế, tiền mặt, lãi lỗ và nguyên nhân từ chối. TV2 chỉ làm lớp ánh xạ giữa bản ghi cơ sở dữ liệu và cấu trúc đó.

## 5. Xác thực, phiên và bảo mật

| Chủ đề | Quyết định |
|---|---|
| Băm mật khẩu | Argon2id, tham số lấy từ cấu hình. |
| Phiên | Mã phiên ngẫu nhiên 256 bit. Cơ sở dữ liệu chỉ lưu **băm SHA-256** của mã. Có hạn tuyệt đối và hạn không hoạt động, cấu hình được. Đăng xuất đặt `revoked_at`, phiên bị vô hiệu ngay. |
| Cookie phiên | Tên `ipr_session`. `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`. Trên localhost không có HTTPS thì bật `Secure` bằng cấu hình `COOKIE_SECURE=false` chỉ cho môi trường phát triển. |
| CSRF | Mỗi phiên có một `csrf_token` do server suy ra bằng HMAC-SHA256 từ `SECRET_KEY` và mã phiên (không lưu trong cơ sở dữ liệu), trả trong thân phản hồi đăng nhập và `GET /auth/me`. Đăng ký không tạo phiên. Mọi yêu cầu ghi có phiên (`POST`, `PUT`, `PATCH`, `DELETE`) phải gửi header `X-CSRF-Token`. Server tính lại và so sánh bằng `hmac.compare_digest`. Đăng ký và đăng nhập chưa có phiên nên dựa vào kiểm tra `Origin` và `SameSite`. |
| Giới hạn đăng nhập sai | Đếm lần sai theo tài khoản. Vượt ngưỡng (mặc định 5) thì khóa tạm (mặc định 15 phút), trả `429 too_many_attempts` kèm `retry_after_seconds`. Sai email và sai mật khẩu trả cùng một lỗi `invalid_credentials`. |
| Phân quyền | `users.role` gồm `user` và `admin`. Endpoint `/admin/*` yêu cầu `admin`. Quản trị viên **không mặc định xem hoặc sửa danh mục tài chính riêng tư**, đúng bản tóm tắt đồ án, nên không có endpoint admin đọc danh mục hay giao dịch của người dùng. |
| Bí mật | Chỉ qua biến môi trường. `.env` đã nằm trong `.gitignore`, repo chỉ có `.env.example`. |
| Nhật ký | Đăng nhập thành công/thất bại, đăng xuất, tạo/sửa danh mục, ghi giao dịch, đồng bộ giá được ghi vào `audit_logs`, không chứa mật khẩu, mã phiên hay token. |

**Sơ đồ đăng nhập.** Thứ tự kiểm tra và các nhánh lỗi khớp `backend/app/api/v1/auth.py` (`login_user`) và `backend/app/services/auth.py` (`login`, `_tracked_login_attempt`).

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

## 6. Mô hình lỗi ổn định

Mọi lỗi dùng một hình dạng, kể cả lỗi kiểm tra dữ liệu của FastAPI (cần bộ xử lý ngoại lệ riêng thay cho `{"detail": [...]}` mặc định):

```json
{
  "error": {
    "code": "validation_error",
    "message": "Dữ liệu không hợp lệ.",
    "details": [{"field": "name", "code": "required", "message": "Tên danh mục là bắt buộc."}],
    "request_id": "req_01JABCDEF"
  }
}
```

`code` là chuỗi ổn định để giao diện rẽ nhánh. `message` là câu hiển thị được. Danh sách mã lỗi và mã HTTP nằm trong `openapi.yaml`.

## 7. Cấu hình và môi trường

| Môi trường | Thành phần | Ghi chú |
|---|---|---|
| Phát triển | Vite (cổng 5173) chuyển `/api` sang Uvicorn (cổng 8000), PostgreSQL chạy riêng | Xem [huong-dan-chay-dev.md](./huong-dan-chay-dev.md). |
| Kiểm thử | Pytest với PostgreSQL thật cho ca khóa đồng thời và ràng buộc | Ca không cần cơ sở dữ liệu vẫn chạy được trên sườn hiện tại. |
| Demo (T17) | Docker Compose: Nginx, backend, frontend build, PostgreSQL, HTTPS | Đã triển khai; xem [trien-khai.md](./trien-khai.md). |

Biến cấu hình: `SECRET_KEY`, `DATABASE_URL`, `SESSION_IDLE_MINUTES`, `SESSION_ABSOLUTE_HOURS`, `COOKIE_SECURE`, `LOGIN_MAX_ATTEMPTS`, `LOGIN_LOCK_MINUTES`, `ALLOWED_ORIGINS`, `TWELVE_DATA_API_KEY`. Mẫu ở `backend/.env.example`. Bản đóng gói (Compose) thêm: `WEB_CONCURRENCY` (mặc định 2), `LOGIN_HASH_CONCURRENCY` (mặc định 1), `FORWARDED_ALLOW_IPS` (mặc định bằng `IPRM_API_SUBNET`), `IPRM_API_SUBNET` (mặc định `10.88.0.0/24`), `EDGE_HTTP_PORT` (mặc định 8080), `EDGE_HTTPS_PORT` (mặc định 8443), `EDGE_HSTS_MAX_AGE` (mặc định 0, tắt). Mẫu ở `deploy/.env.example`; giá trị mặc định ở `deploy/compose.yaml`.

## 8. Việc để sau T02

- Cài đặt Alembic và migration đầu tiên ở T05.
- Chọn thư viện: SQLAlchemy 2.x, Alembic, Argon2 (`argon2-cffi`), driver PostgreSQL. Thêm vào `pyproject.toml` ở T05, không thêm ở T02 để không đổi `uv.lock` của nhóm.
- Hạn mức tốc độ cho API ngoài đăng nhập chưa nằm trong bản cốt lõi.
