# T06 market data importer

`csv_importer.py` handles the four-column history CSV independently of FastAPI and a database. The caller supplies an asset catalog, an XNYS session calendar, an explicit `is_simulated` flag for the dataset, the expected `(symbol, session_date)` pairs, and a `PriceHistoryRepository` when it wants valid rows persisted.

The CSV header is exactly `symbol,session_date,close,source`. `source` is one of the T02 ERD values: `csv`, `twelvedata`, or `fixture`. Ticker symbols are normalized to uppercase. The `close` string is parsed directly as `Decimal` and must be finite and greater than zero. `fixture` rows require `is_simulated=True`.

The supplied `XNYSCalendar` is deliberately bounded to the demo schedule. It distinguishes an in-range non-session (`not_xnys_session`) from a date outside available calendar coverage (`calendar_out_of_coverage`); dates outside the supplied schedule are never guessed to be open. Production callers should supply an authoritative session schedule covering the requested import range.

When `expected_pairs` are supplied, absent or invalid `(symbol, session_date)` rows appear in `missing_prices`. Row issues include the source line, symbol and raw session date. A duplicate key inside one CSV is rejected; re-importing a later CSV uses the repository upsert boundary to insert, update, or leave unchanged each key.

`repository.py` defines only the storage protocol. The current T02 base has no `assets`/`price_history` SQLAlchemy models or migration, so this module does not persist to PostgreSQL or create a `price_sync_runs` row. The focused importer tests use a small in-memory repository to verify idempotency and corrections.
