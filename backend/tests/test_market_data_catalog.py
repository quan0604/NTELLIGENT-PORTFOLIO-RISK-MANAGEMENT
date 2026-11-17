"""Danh mục demo: sector JSON null thành None (không phải chuỗi "None"), ngành của mã demo giữ nguyên (T06, F1)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.market_data.catalog import load_demo_catalog


def _write_catalog(tmp_path: Path, assets: list[dict[str, Any]]) -> Path:
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({"assets": assets}), encoding="utf-8")
    return path


def _asset(sector: Any) -> dict[str, Any]:
    return {
        "symbol": "NOSEC",
        "name": "Công ty không có ngành",
        "asset_type": "stock",
        "sector": sector,
        "currency": "USD",
        "exchange": "NASDAQ",
    }


def test_json_null_sector_loads_as_none_not_string(tmp_path: Path) -> None:
    catalog = load_demo_catalog(_write_catalog(tmp_path, [_asset(None)]))
    assert catalog["NOSEC"].sector is None


def test_blank_sector_string_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="sector"):
        load_demo_catalog(_write_catalog(tmp_path, [_asset("   ")]))


def test_demo_catalog_keeps_existing_sectors() -> None:
    catalog = load_demo_catalog()
    assert {symbol: asset.sector for symbol, asset in catalog.items()} == {
        "AAPL": "Information Technology",
        "MSFT": "Information Technology",
        "SPY": "Broad Market",
        "GLD": "Gold",
    }
