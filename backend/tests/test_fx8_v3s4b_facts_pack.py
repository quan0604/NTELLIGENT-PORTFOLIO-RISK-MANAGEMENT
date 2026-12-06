"""Hồi quy hợp đồng gói dữ kiện nội bộ cho V3S4b."""

from datetime import date
import hashlib
import json
import uuid

import pytest

from app.db.models import Portfolio
from app.services.assistant import StubProvider, _attempt, build_pack
from tests.conftest import START
from tests.test_reports_pg import _api, owner, report_dir, vnd_portfolio, world


@pytest.mark.postgres
def test_fx8_v3s4b_pack_contains_fx3_source_and_missing_reasons(vnd_portfolio, world, owner):
    portfolio = world.get(Portfolio, uuid.UUID(vnd_portfolio))
    pack = build_pack(world, portfolio, date(2026, 11, 3), "ALL", START)
    payload = pack.payload()
    assert (payload["facts_version"], payload["portfolio_label"], payload["base_currency"]) == ("1", "Danh mục A", "VND")
    assert (payload["period"], payload["as_of"], payload["holdings_symbols"], payload["is_simulated"]) == (
        "ALL", "2026-11-03", ["XYZ"], True
    )
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert pack.digest("ALL") == hashlib.sha256(canonical).hexdigest()
    assert portfolio.name not in str(payload)
    assert str(portfolio.id) not in str(payload)
    facts = pack.facts_by_id()
    assert facts["cash"]["value"] == "129500000"
    assert facts["twr"]["value"] == "7.07"
    assert facts["top_weight"]["value"] == "52.38"
    assert facts["missing_prices"]["value"] == "0"
    client, _ = owner
    valuation = _api(client, vnd_portfolio, "valuation", as_of="2026-11-03")
    if valuation.get("cash_fx_gain_base") is None:
        assert facts["fx_gain"]["value"] is None
        assert facts["fx_gain"]["reason"] == "cash_fx_gain_unavailable"
    else:
        assert facts["fx_gain"]["value"] == "5000000"
    assert facts["volatility"]["value"] is None and facts["volatility"]["reason"]
    checked = _attempt(StubProvider(), pack, note=None)
    assert checked is not None
    _, report, _ = checked
    ids = {fact for statement in report.kept for fact in statement["fact_ids"]}
    assert {"nav", "twr", "top_weight"} <= ids
