"""Load T18 prices and transactions into PostgreSQL and write evidence.

Run with the backend virtualenv, and provide T18_T11_BACKEND, T18_EVIDENCE_DIR,
DATABASE_URL, SECRET_KEY, T18_QA_EMAIL, and T18_QA_PASSWORD in the environment.
T18_BACKEND_SHA and T18_LOADER_SHA are optional overrides. Otherwise the backend
build SHA is read from the VERSION configuration (packaged build) or git, and the
loader SHA from git. Evidence is written only under T18_EVIDENCE_DIR, never over
the pinned live-evidence.json. Credentials are read only from the environment and
are never written to evidence.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from csv import DictReader
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parents[2]
FIXTURES = ROOT / "fixtures"
EVIDENCE_FILENAME = "live-evidence.json"
PRICE_FIELDS = ("symbol", "session_date", "close", "source")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


class VerificationError(RuntimeError):
    """A precondition failed before T18 data was touched."""


def validate_sha(value: str, *, label: str) -> str:
    normalized = value.strip().lower()
    if not SHA_RE.fullmatch(normalized):
        raise VerificationError(f"{label} phải là SHA 40 ký tự hex; nhận được {value!r}.")
    return normalized


def configured_sha(name: str) -> tuple[str, str] | None:
    value = os.environ.get(name, "").strip()
    if not value:
        return None
    return validate_sha(value, label=name), name


def read_version_commit(path: Path) -> str | None:
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        key, _, raw = line.partition(":")
        if key.strip() == "commit":
            candidate = raw.strip().lower()
            if SHA_RE.fullmatch(candidate):
                return candidate
    return None


def git_head(path: Path) -> str | None:
    try:
        completed = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    value = completed.stdout.strip().lower()
    return value if SHA_RE.fullmatch(value) else None


def resolve_backend_sha(backend: Path) -> tuple[str, str]:
    configured = configured_sha("T18_BACKEND_SHA")
    if configured is not None:
        return configured
    for version_path in (backend / "VERSION", backend.parent / "VERSION"):
        commit = read_version_commit(version_path)
        if commit:
            return commit, "VERSION"
    commit = git_head(backend) or git_head(REPO_ROOT)
    if commit:
        return commit, "git"
    raise VerificationError(
        "Không đọc được backend_sha. Đặt T18_BACKEND_SHA, hoặc chạy từ bản dựng có VERSION/git."
    )


def resolve_loader_sha() -> tuple[str, str]:
    configured = configured_sha("T18_LOADER_SHA")
    if configured is not None:
        return configured
    commit = git_head(REPO_ROOT)
    if commit:
        return commit, "git"
    raise VerificationError(
        "Không đọc được loader_sha. Đặt T18_LOADER_SHA, hoặc chạy từ bản sao git của T18."
    )


def evidence_directory() -> Path:
    raw = os.environ.get("T18_EVIDENCE_DIR", "").strip()
    if not raw:
        raise VerificationError(
            "Thiếu T18_EVIDENCE_DIR. Đặt thư mục bằng chứng T18 trước khi chạy; "
            "script không ghi đè live-evidence.json đã ghim."
        )
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    if path.resolve() == ROOT:
        raise VerificationError(
            "T18_EVIDENCE_DIR không được trỏ vào docs/tv3/t18: đó là nơi giữ "
            "live-evidence.json đã ghim. Chọn thư mục bằng chứng mới."
        )
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_endpoint() -> str:
    match = re.search(r"@([^/]+)/", os.environ.get("DATABASE_URL", ""))
    return match.group(1) if match else "unknown"


def backend_alembic_head(backend: Path) -> str:
    try:
        from alembic.config import Config as AlembicConfig
        from alembic.script import ScriptDirectory
    except ImportError as exc:
        raise VerificationError(
            "Thiếu Alembic trong môi trường chạy; cài backend theo lockfile trước."
        ) from exc
    ini_path = backend / "alembic.ini"
    migrations = backend / "migrations"
    if not ini_path.is_file() or not migrations.is_dir():
        raise VerificationError(f"Backend {backend} thiếu alembic.ini hoặc migrations/.")
    config = AlembicConfig(str(ini_path))
    config.set_main_option("script_location", str(migrations.resolve()))
    try:
        head = ScriptDirectory.from_config(config).get_current_head()
    except Exception as exc:
        raise VerificationError(f"Không đọc được head Alembic của backend {backend}: {exc}") from exc
    if not head:
        raise VerificationError(f"Backend {backend} không có revision Alembic nào.")
    return head


def database_revision(db: Any) -> str:
    from sqlalchemy import text

    try:
        return db.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    except Exception as exc:
        raise VerificationError(
            "Không đọc được revision DB: bảng alembic_version thiếu hoặc có nhiều dòng. "
            "Chạy 'alembic upgrade head' trên database trước."
        ) from exc


def require_backend_head(db: Any, backend: Path) -> tuple[str, str]:
    """Refuse to load data unless the DB revision is the backend's Alembic head."""
    from sqlalchemy import text

    head = backend_alembic_head(backend)
    revision = database_revision(db)
    if revision != head:
        database = db.execute(text("SELECT current_database()")).scalar_one()
        raise VerificationError(
            f"Từ chối nạp dữ liệu vào database '{database}': revision DB '{revision}' "
            f"không khớp head Alembic '{head}' của backend đang chạy. "
            "Chạy 'alembic upgrade head' trên backend đó trước khi nạp."
        )
    return revision, head


def evidence_context(
    *, backend_sha: str, backend_sha_source: str, loader_sha: str,
    loader_sha_source: str, alembic_head: str,
) -> dict[str, Any]:
    return {
        "backend_sha": backend_sha,
        "backend_sha_source": backend_sha_source,
        "loader_sha": loader_sha,
        "loader_sha_source": loader_sha_source,
        "migration_expected": alembic_head,
        "database_host": database_endpoint(),
        "secret_values_logged": False,
    }


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def record_evidence(section: str, record: dict[str, Any], context: dict[str, Any]) -> None:
    path = evidence_directory() / EVIDENCE_FILENAME
    evidence = load_json(path) if path.exists() else {"csv": {}}
    evidence.update(context)
    evidence.setdefault("csv", {})
    if section == "csv":
        evidence["csv"] = record
    else:
        evidence[section] = record
    path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def t11_import(scenario: str) -> None:
    backend_value = os.environ.get("T18_T11_BACKEND", "").strip()
    if not backend_value:
        raise VerificationError("Thiếu T18_T11_BACKEND: trỏ tới thư mục backend đang chạy.")
    backend = Path(backend_value).resolve()
    backend_sha, backend_sha_source = resolve_backend_sha(backend)
    loader_sha, loader_sha_source = resolve_loader_sha()
    sys.path.insert(0, str(backend))

    from sqlalchemy import select, text
    from sqlalchemy.orm import Session

    from app.market_data.calendar import XNYSCalendar
    from app.market_data.catalog import Asset as CatalogAsset
    from app.market_data.service import run_csv_import
    from app.market_data.types import PriceKey
    from app.core.config import get_settings
    from app.db.models import Asset, PriceHistory, PriceSyncRun
    from app.db.session import session_factory_for

    demo = load_json(FIXTURES / "demo.json")
    calendar = XNYSCalendar(
        coverage_start=date.fromisoformat(demo["calendar"]["first"]),
        coverage_end=date.fromisoformat(demo["calendar"]["last"]),
        sessions=frozenset(date.fromisoformat(day) for day in demo["calendar"]["sessions"]),
    )
    exchanges = {"AAPL": "NASDAQ", "GLD": "NYSE Arca", "SPY": "NYSE Arca"}
    catalog = {
        item["symbol"]: CatalogAsset(
            symbol=item["symbol"],
            name={"AAPL": "Apple Inc.", "GLD": "SPDR Gold Shares", "SPY": "SPDR S&P 500 ETF Trust"}[item["symbol"]],
            asset_type=item["asset_type"],
            sector=item["sector"],
            currency="USD",
            exchange=exchanges[item["symbol"]],
        )
        for item in demo["assets"]
    }
    sessions = sorted(calendar.sessions)
    expected = [PriceKey(symbol, session) for symbol in sorted(catalog) for session in sessions]
    csv_name = "prices-full.csv" if scenario.startswith("full") else "prices-gap.csv"
    csv_text = (FIXTURES / csv_name).read_text(encoding="utf-8")
    url = get_settings().require_database_url()
    factory = session_factory_for(url)

    with factory() as db:
        database = db.execute(text("SELECT current_database()")).scalar_one()
        migration, alembic_head = require_backend_head(db, backend)
        before = read_prices(db, Asset, PriceHistory)
        if scenario != "gap-restore":
            report = run_csv_import(
                db,
                csv_text=csv_text,
                catalog=catalog,
                calendar=calendar,
                is_simulated=True,
                expected_pairs=expected,
                source="csv",
            )
            after = read_prices(db, Asset, PriceHistory)
            sync = db.scalar(select(PriceSyncRun).where(PriceSyncRun.id == report.run_id))
            stored_missing = sync.missing if sync else []
            counts = {
                "inserted": report.counts.inserted,
                "updated": report.counts.updated,
                "unchanged": report.counts.unchanged,
                "rejected_lines": report.rejected_lines,
                "missing": len(report.missing),
                "status": report.status,
            }
            assert len(after) == len(before) + report.counts.inserted
        else:
            after = before
            stored_missing = []
            counts = {}

        if scenario == "full-first":
            assert not before
            assert counts == {
                "inserted": 225, "updated": 0, "unchanged": 0,
                "rejected_lines": 0, "missing": 0, "status": "success",
            }
            assert len(after) == 225
        elif scenario == "full-repeat":
            assert len(before) == 225 and after == before
            assert counts == {
                "inserted": 0, "updated": 0, "unchanged": 225,
                "rejected_lines": 0, "missing": 0, "status": "success",
            }
        elif scenario == "gap-first":
            assert not before
            assert counts == {
                "inserted": 224, "updated": 0, "unchanged": 0,
                "rejected_lines": 0, "missing": 1, "status": "partial",
            }
            assert len(after) == 224
            assert stored_missing == [{"symbol": "AAPL", "date": "2026-10-05"}]
        elif scenario == "gap-restore":
            assert len(before) == 224
            restore_text = (FIXTURES / "prices-repair.csv").read_text(encoding="utf-8")
            report = run_csv_import(
                db,
                csv_text=restore_text,
                catalog=catalog,
                calendar=calendar,
                is_simulated=True,
                expected_pairs=[PriceKey("AAPL", date(2026, 10, 5))],
                source="csv",
            )
            after = read_prices(db, Asset, PriceHistory)
            restored = after["AAPL", "2026-10-05"]
            assert report.status == "success"
            assert (report.counts.inserted, report.counts.updated, report.counts.unchanged) == (1, 0, 0)
            assert len(after) == 225
            full_expected = read_csv_prices(FIXTURES / "prices-full.csv")
            assert after == full_expected
            assert restored == {"close": "120.33", "source": "fixture", "is_simulated": True}
            counts = {
                "inserted": report.counts.inserted,
                "updated": report.counts.updated,
                "unchanged": report.counts.unchanged,
                "rejected_lines": report.rejected_lines,
                "missing": len(report.missing),
                "status": report.status,
            }
        else:
            raise ValueError(f"Unknown CSV scenario: {scenario}")

        if scenario in {"full-first", "full-repeat", "gap-first"}:
            expected_prices = read_csv_prices(FIXTURES / csv_name)
            assert after == expected_prices, f"Stored {scenario} prices/keys differ from {csv_name}"

        unique_keys = len(after)
        by_source = dict(Counter(row["source"] for row in after.values()))
        simulated = all(row["is_simulated"] for row in after.values())
        assert unique_keys == (224 if scenario == "gap-first" else 225)
        assert by_source == {"fixture": unique_keys}
        assert simulated
        record = {
            "database": database,
            "migration": migration,
            "alembic_head": alembic_head,
            "scenario": scenario,
            "csv_file": "prices-repair.csv" if scenario == "gap-restore" else csv_name,
            "is_simulated": True,
            "price_source": "fixture",
            **counts,
            "unique_keys": unique_keys,
            "unique_key_count_matches_rows": unique_keys == len(after),
            "all_fixture_rows_simulated": simulated,
            "source_counts": by_source,
            "missing_pairs": stored_missing if scenario == "gap-first" else [],
            "restored_AAPL_2026_10_05": after.get(("AAPL", "2026-10-05")),
        }

    path = evidence_directory() / EVIDENCE_FILENAME
    evidence = load_json(path) if path.exists() else {"csv": {}}
    csv_evidence = evidence.get("csv", {})
    csv_evidence[scenario] = record
    record_evidence(
        "csv",
        csv_evidence,
        evidence_context(
            backend_sha=backend_sha,
            backend_sha_source=backend_sha_source,
            loader_sha=loader_sha,
            loader_sha_source=loader_sha_source,
            alembic_head=alembic_head,
        ),
    )
    print(json.dumps(record, ensure_ascii=False, sort_keys=True))


def read_prices(db: Session, asset_model: Any, history_model: Any) -> dict[tuple[str, str], dict[str, Any]]:
    from sqlalchemy import select

    rows = db.execute(
        select(asset_model.symbol, history_model.session_date, history_model.close, history_model.source,
               history_model.is_simulated)
        .join(asset_model, asset_model.id == history_model.asset_id)
        .order_by(asset_model.symbol, history_model.session_date)
    )
    return {
        (symbol, session.isoformat()): {
            "close": f"{close:.2f}", "source": source, "is_simulated": simulated,
        }
        for symbol, session, close, source, simulated in rows
    }


def read_csv_prices(path: Path) -> dict[tuple[str, str], dict[str, Any]]:
    with path.open(encoding="utf-8", newline="") as stream:
        rows = DictReader(stream)
        assert tuple(rows.fieldnames or ()) == PRICE_FIELDS
        return {
            (row["symbol"], row["session_date"]): {
                "close": f"{Decimal(row['close']):.2f}", "source": row["source"], "is_simulated": True,
            }
            for row in rows
        }


def t11_api() -> None:
    backend_value = os.environ.get("T18_T11_BACKEND", "").strip()
    if not backend_value:
        raise VerificationError("Thiếu T18_T11_BACKEND: trỏ tới thư mục backend đang chạy.")
    backend = Path(backend_value).resolve()
    backend_sha, backend_sha_source = resolve_backend_sha(backend)
    loader_sha, loader_sha_source = resolve_loader_sha()
    sys.path.insert(0, str(backend))

    from fastapi.testclient import TestClient
    from sqlalchemy import text
    from app.core.config import get_settings
    from app.db.session import session_factory_for
    from app.main import create_app

    required = ("T18_QA_EMAIL", "T18_QA_PASSWORD", "SECRET_KEY", "DATABASE_URL")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError("Missing required environment variables: " + ", ".join(missing))

    get_settings.cache_clear()
    settings = get_settings()
    with session_factory_for(settings.require_database_url())() as db:
        database = db.execute(text("SELECT current_database()")).scalar_one()
        migration, alembic_head = require_backend_head(db, backend)
    email = os.environ["T18_QA_EMAIL"]
    password = os.environ["T18_QA_PASSWORD"]
    origin = "http://127.0.0.1:5173"
    headers_origin = {"Origin": origin}
    evidence: dict[str, Any] = {
        "database": database,
        "migration": migration,
        "alembic_head": alembic_head,
        "backend_sha": backend_sha,
        "loader_sha": loader_sha,
        "credential_values_logged": False,
    }

    with TestClient(create_app(settings)) as client:
        login = client.post(
            "/api/v1/auth/login", json={"email": email, "password": password}, headers=headers_origin,
        )
        if login.status_code != 200:
            registration = client.post(
                "/api/v1/auth/register",
                json={"email": email, "password": password, "display_name": "T18 QA"},
                headers=headers_origin,
            )
            if registration.status_code != 201:
                raise RuntimeError(f"QA account setup failed with HTTP {registration.status_code}")
            login = client.post(
                "/api/v1/auth/login", json={"email": email, "password": password}, headers=headers_origin,
            )
        if login.status_code != 200:
            raise RuntimeError(f"QA login failed with HTTP {login.status_code}")
        csrf = login.json()["csrf_token"]
        csrf_headers = {"X-CSRF-Token": csrf}

        portfolios = client.get("/api/v1/portfolios")
        if portfolios.status_code != 200:
            raise RuntimeError(f"Portfolio list failed with HTTP {portfolios.status_code}")
        target_name = "T18 deterministic QA"
        existing = next((item for item in portfolios.json()["items"] if item["name"] == target_name), None)
        if existing is None:
            created = client.post(
                "/api/v1/portfolios", json={"name": target_name}, headers=csrf_headers,
            )
            if created.status_code != 201:
                raise RuntimeError(f"Portfolio create failed with HTTP {created.status_code}")
            portfolio = created.json()
        else:
            portfolio = existing
        portfolio_id = portfolio["id"]

        demo = load_json(FIXTURES / "demo.json")
        event_results = []
        for replay_index in range(2):
            responses = []
            for event in demo["events"]:
                body = event_body(event)
                key = f"t18-event-{event['sequence']:04d}"
                response = client.post(
                    f"/api/v1/portfolios/{portfolio_id}/transactions",
                    json=body,
                    headers={**csrf_headers, "Idempotency-Key": key},
                )
                if response.status_code != 201:
                    code = response.json().get("error", {}).get("code")
                    raise RuntimeError(f"Transaction {event['sequence']} failed: HTTP {response.status_code}, code={code}")
                responses.append({
                    "sequence": response.json()["sequence"],
                    "trade_date": response.json()["trade_date"],
                    "type": response.json()["type"],
                    "replayed": response.headers.get("Idempotent-Replayed") == "true",
                })
            readback = read_api_state(client, portfolio_id)
            if readback["transaction_total"] != 12:
                raise RuntimeError(f"Expected 12 stored transactions, got {readback['transaction_total']}")
            assert readback["sequence_order"] == list(range(1, 13))
            if replay_index == 0:
                assert not any(row["replayed"] for row in responses)
            else:
                assert all(row["replayed"] for row in responses)
            event_results.append({"post_results": responses, "readback": readback})

        final = event_results[-1]["readback"]
        expected_quantities = {"AAPL": "30", "GLD": "9", "SPY": "14"}
        assert final["holdings_quantities"] == expected_quantities
        assert final["cash"] == "8148.60"
        evidence.update({
            "account": "QA account from T18_QA_EMAIL; password read from T18_QA_PASSWORD",
            "portfolio_id": portfolio_id,
            "portfolio_name": target_name,
            "first_pass_transactions": 12,
            "second_pass_transactions": 12,
            "second_pass_all_idempotency_replays": True,
            "event_order": [event["sequence"] for event in demo["events"]],
            "event_types": dict(Counter(event["type"] for event in demo["events"])),
            "passes": event_results,
            "final_readback": final,
        })

    record_evidence(
        "transactions_api",
        evidence,
        evidence_context(
            backend_sha=backend_sha,
            backend_sha_source=backend_sha_source,
            loader_sha=loader_sha,
            loader_sha_source=loader_sha_source,
            alembic_head=alembic_head,
        ),
    )
    print(json.dumps({
        "portfolio_id": portfolio_id,
        "transactions": final["transaction_total"],
        "same_day_order": final["sequence_order"],
        "event_types": evidence["event_types"],
        "holdings_quantities": final["holdings_quantities"],
        "cash": final["cash"],
        "second_pass_replays": evidence["second_pass_all_idempotency_replays"],
    }, ensure_ascii=False, sort_keys=True))


def event_body(event: dict[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {"type": event["type"], "trade_date": event["date"]}
    for field in ("symbol", "quantity", "price", "amount", "fee"):
        if field in event:
            body[field] = event[field]
    return body


def read_api_state(client: Any, portfolio_id: str) -> dict[str, Any]:
    transactions_response = client.get(
        f"/api/v1/portfolios/{portfolio_id}/transactions?limit=500&offset=0",
    )
    holdings_response = client.get(
        f"/api/v1/portfolios/{portfolio_id}/holdings?as_of=2026-11-16",
    )
    for response in (transactions_response, holdings_response):
        if response.status_code != 200:
            raise RuntimeError(f"API readback failed with HTTP {response.status_code}")
    transactions = transactions_response.json()
    holdings = holdings_response.json()
    items = transactions["items"]
    assert [item["sequence"] for item in items] == list(range(1, len(items) + 1))
    quantities = {item["symbol"]: item["quantity"] for item in holdings["positions"]}
    return {
        "transaction_total": transactions["total"],
        "sequence_order": [item["sequence"] for item in items],
        "chronology": [
            {"sequence": item["sequence"], "trade_date": item["trade_date"], "type": item["type"]}
            for item in items
        ],
        "cash": holdings["cash"],
        "holdings_quantities": dict(sorted(quantities.items())),
        "average_cost": {item["symbol"]: item["average_cost"] for item in holdings["positions"]},
        "cost_basis": {item["symbol"]: item["cost_basis"] for item in holdings["positions"]},
        "as_of": holdings["as_of"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("import", "api"))
    parser.add_argument(
        "--scenario", choices=("full-first", "full-repeat", "gap-first", "gap-restore"),
        help="Required for mode=import.",
    )
    args = parser.parse_args()
    try:
        evidence_directory()
        if args.mode == "import":
            if args.scenario is None:
                parser.error("mode=import requires --scenario")
            t11_import(args.scenario)
        else:
            t11_api()
    except VerificationError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
