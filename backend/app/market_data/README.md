# T06 market data importer

`csv_importer.py` handles the four-column history CSV independently of FastAPI and a database. The caller supplies an asset catalog, an XNYS session calendar, an explicit `is_simulated` flag for the dataset, the expected `(symbol, session_date)` pairs, and a `PriceHistoryRepository` when it wants valid rows persisted.

The CSV header is exactly `symbol,session_date,close,source`. `source` is one of the T02 ERD values: `csv`, `twelvedata`, or `fixture`. Ticker symbols are normalized to uppercase. The `close` string is parsed directly as `Decimal` and must be finite, greater than zero, and have at most eight decimal places. `fixture` rows require `is_simulated=True`.

The supplied `XNYSCalendar` is deliberately bounded to the demo schedule. It distinguishes an in-range non-session (`not_xnys_session`) from a date outside available calendar coverage (`calendar_out_of_coverage`); dates outside the supplied schedule are never guessed to be open. Production callers should supply an authoritative session schedule covering the requested import range.

When `expected_pairs` are supplied, absent or invalid `(symbol, session_date)` rows appear in `missing_prices`. Row issues include the source line, symbol and raw session date. A duplicate key inside one CSV is rejected; re-importing a later CSV uses the repository upsert boundary to insert, update, or leave unchanged each key.

`repository.py` defines the storage protocol. The PostgreSQL implementation is `app/market_data/sql_repository.py` (T06, on the T08 `assets` table and migrations `0002`–`0004`). The focused importer tests in this package use a small in-memory repository to verify idempotency and corrections; PostgreSQL behaviour is covered by `tests/test_market_data_pg.py`.

The F1 rule (at most eight decimal places) is enforced in `parse_price_csv`, so a nine-place close becomes a per-row `too_many_decimals` issue. The batch stays `partial` when valid rows exist, and the bad key keeps its stored price.

The database wiring for `POST /api/v1/admin/price-sync` and `GET /api/v1/admin/price-sync-runs` (T11-2) lives in `app/services/price_sync.py`, not in this package. That module owns the run row, the 409/503 checks, the default per-symbol window, and the XNYS calendar built from `app/services/calendar.py`.

## Twelve Data adapter

`twelvedata.py` fetches `/time_series` once per symbol with `interval=1day`, `adjust=none`, the requested dates, the catalog exchange, and ascending order. It authenticates with the server-only `TWELVE_DATA_API_KEY` environment variable in the `Authorization: apikey …` header; the key is not added to the URL or returned outcome. The daily response date is treated as the exchange-local date and matched to the supplied XNYS calendar. Twelve Data documents that daily timestamps use exchange-local time and ignore the `timezone` parameter.

`fetch_twelvedata_prices` returns parsed `PriceRecord` rows without writing. `sync_twelvedata_prices` validates one or more catalog symbols, parses the response through the T06 `parse_price_csv` contract, then calls `PriceHistoryRepository.upsert_by_symbol_and_session_date`. Records use `source="twelvedata"`, `is_simulated=False`, and exact `Decimal` closes. Repeated rows for the same key are rejected; absent or invalid XNYS session prices are listed in `missing_prices`.

The adapter retries timeouts and transient provider responses (429 and 5xx) up to the configured maximum, honors numeric `Retry-After` within the configured delay cap, and returns a typed `TwelveDataRequestError` after the final failure. A provider failure prevents writes for that symbol and marks its expected session pairs missing. The batch can still persist valid rows for other symbols and reports a `partial` run. `TwelveDataSyncOutcome.to_t11_fields()` maps adapter results to the T11 fields; the TV2 layer still owns the `price_sync_runs` row, timestamps, transaction boundary, and endpoint response.

The adapter deliberately requires explicit XNYS-session `start_date` and `end_date`. TV2 should resolve T11 defaults first; if each symbol has a different default start, call the adapter per symbol and combine the result fields into one sync run. The adapter is exercised against PostgreSQL through the API in `tests/test_price_sync_pg.py`, using a simulated Twelve Data transport. Those tests do not call the real provider.
