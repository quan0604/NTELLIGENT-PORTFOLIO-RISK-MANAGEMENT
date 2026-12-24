-- SEC-02: tách quyền đọc/xuất audit vận hành khỏi quyền ghi của ứng dụng.
--
-- Chạy bằng role sở hữu bảng (trong bản demo là iprm) trên đúng database:
--     psql "$DATABASE_URL_ADMIN" -v ON_ERROR_STOP=1 -f deploy/sql/audit-roles.sql
--
-- Sau đó cấp đăng nhập cho role đọc bằng một bước riêng, KHÔNG ghi mật khẩu vào repo:
--     ALTER ROLE iprm_audit_reader LOGIN PASSWORD '<sinh-ngau-nhien>';
-- Đường xuất dùng DSN của iprm_audit_reader (IPRM_AUDIT_EXPORT_DATABASE_URL), không dùng DATABASE_URL.
--
-- iprm_audit_reader:
--   - chỉ SELECT trên audit_logs, không INSERT/UPDATE/DELETE/TRUNCATE;
--   - mặc định transaction read-only và statement_timeout;
--   - không có quyền trên các bảng nghiệp vụ khác.
-- Ứng dụng vẫn dùng role hiện hữu để ghi audit; role đọc không thể sửa nhật ký.

\set ON_ERROR_STOP on

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'iprm_audit_reader') THEN
        CREATE ROLE iprm_audit_reader NOLOGIN;
    END IF;
END
$$;

DO $$
BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO iprm_audit_reader', current_database());
END
$$;

GRANT USAGE ON SCHEMA public TO iprm_audit_reader;
GRANT SELECT ON TABLE public.audit_logs TO iprm_audit_reader;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER ON TABLE public.audit_logs FROM iprm_audit_reader;

ALTER ROLE iprm_audit_reader SET default_transaction_read_only = on;
ALTER ROLE iprm_audit_reader SET statement_timeout = '30s';
ALTER ROLE iprm_audit_reader SET idle_in_transaction_session_timeout = '60s';

-- Không kế thừa quyền của role khác (phòng khi role được thêm vào nhóm sau này).
ALTER ROLE iprm_audit_reader NOINHERIT;

\echo 'iprm_audit_reader: SELECT-only trên audit_logs, read-only mặc định.'
