-- FX-6 (V2B4-IMP-2 / B4-Q07): giá mô phỏng cho MSA (XSTC) ở ba phiên sau 2026-11-29.
-- Chỉ dùng cho stack QA/mô phỏng: source = 'fixture', is_simulated = true. Không ghi đè giá đã có (ON CONFLICT).
-- Đáp án: mọi lệnh mua chờ ngày 2026-11-30 khớp ở giá đóng cửa 25000 của phiên 2026-11-30.
INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency)
SELECT a.id, d.session_date, 25000.00000000, 'fixture', true, 'VND'
FROM assets a
CROSS JOIN (VALUES (DATE '2026-11-30'), (DATE '2026-12-01'), (DATE '2026-12-02')) AS d(session_date)
WHERE a.symbol = 'MSA' AND a.exchange = 'XSTC'
ON CONFLICT (asset_id, session_date) DO NOTHING;
