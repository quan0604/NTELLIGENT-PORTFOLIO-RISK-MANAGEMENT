"""Portfolio allocation by symbol, asset type and sector."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from ._portfolio import decimal_context, materialize_prices, materialize_transactions, normalize_sessions
from .accounting import AccountingInputError, MissingPrice
from .valuation import PortfolioValuation, calculate_valuation

ZERO = Decimal("0")
ALLOWED_ASSET_TYPES = {"stock", "etf", "gold_etf"}


@dataclass(frozen=True, slots=True)
class AssetMetadata:
    symbol: str
    asset_type: str
    sector: str | None


@dataclass(frozen=True, slots=True)
class AllocationItem:
    key: str
    label: str
    value: Decimal | None
    weight: Decimal | None


@dataclass(frozen=True, slots=True)
class PositionAllocation:
    symbol: str
    asset_type: str
    sector: str | None
    value: Decimal | None
    weight: Decimal | None


@dataclass(frozen=True, slots=True)
class PortfolioAllocation:
    as_of: date
    nav: Decimal | None
    cash: Decimal
    cash_weight: Decimal | None
    by_symbol: Mapping[str, PositionAllocation]
    by_asset_type: Mapping[str, AllocationItem]
    by_sector: Mapping[str, AllocationItem]
    missing_prices: tuple[MissingPrice, ...]
    data_status: str
    data_reason: str | None


def _normalize_assets(
    assets: Mapping[str, Mapping[str, Any] | AssetMetadata] | Iterable[Mapping[str, Any] | AssetMetadata],
) -> dict[str, AssetMetadata]:
    records: dict[str, AssetMetadata] = {}
    source = assets.items() if isinstance(assets, Mapping) else ((None, row) for row in assets)
    for key, raw in source:
        if isinstance(raw, AssetMetadata):
            symbol = raw.symbol if key is None else str(key)
            asset_type = raw.asset_type
            sector = raw.sector
        elif isinstance(raw, Mapping):
            symbol = str(raw.get("symbol", key if key is not None else ""))
            asset_type = str(raw.get("asset_type", raw.get("type", "")))
            sector_value = raw.get("sector")
            sector = None if sector_value is None or str(sector_value).strip() == "" else str(sector_value)
        else:
            raise AccountingInputError("assets", "invalid_format", "Asset metadata must be mapping rows.")
        if not symbol:
            raise AccountingInputError("symbol", "required", "Each asset metadata row requires a symbol.")
        if asset_type not in ALLOWED_ASSET_TYPES:
            raise AccountingInputError(
                "asset_type", "invalid_value", f"Asset {symbol} must use stock, etf, or gold_etf metadata."
            )
        if symbol in records:
            raise AccountingInputError("symbol", "duplicate", f"Asset metadata contains duplicate symbol {symbol}.")
        records[symbol] = AssetMetadata(symbol=symbol, asset_type=asset_type, sector=sector)
    return records


def _weight(value: Decimal | None, nav: Decimal | None) -> Decimal | None:
    if nav is None or nav == ZERO or value is None:
        return None
    return value / nav


def _group_item(key: str, label: str, values: list[Decimal | None], nav: Decimal | None) -> AllocationItem:
    group_value = None if any(value is None for value in values) else sum((value for value in values if value is not None), ZERO)
    return AllocationItem(key=key, label=label, value=group_value, weight=_weight(group_value, nav))


@decimal_context
def calculate_allocation(
    transactions: Iterable[Mapping[str, Any]],
    *,
    xnys_sessions: Iterable[date | str],
    prices: Mapping[Any, Any] | Iterable[Mapping[str, Any]] | None,
    assets: Mapping[str, Mapping[str, Any] | AssetMetadata] | Iterable[Mapping[str, Any] | AssetMetadata],
    as_of: date | str,
) -> PortfolioAllocation:
    """Calculate unrounded Decimal weights; each weight is a fraction of NAV."""

    session_dates = normalize_sessions(xnys_sessions)
    event_rows = materialize_transactions(transactions)
    price_rows = materialize_prices(prices)
    asset_rows = _normalize_assets(assets)
    valuation: PortfolioValuation = calculate_valuation(
        event_rows,
        xnys_sessions=session_dates,
        prices=price_rows,
        as_of=as_of,
    )

    by_symbol: dict[str, PositionAllocation] = {}
    type_groups: dict[str, list[Decimal | None]] = defaultdict(list)
    sector_groups: dict[str, list[Decimal | None]] = defaultdict(list)
    for symbol, position in sorted(valuation.positions.items()):
        if position.quantity == ZERO:
            continue
        metadata = asset_rows.get(symbol)
        if metadata is None:
            raise AccountingInputError("symbol", "unknown", f"Asset metadata is required for held symbol {symbol}.")
        value = position.market_value
        by_symbol[symbol] = PositionAllocation(
            symbol=symbol,
            asset_type=metadata.asset_type,
            sector=metadata.sector,
            value=value,
            weight=_weight(value, valuation.nav),
        )
        type_groups[metadata.asset_type].append(value)
        sector_groups[metadata.sector or "unclassified"].append(value)

    by_asset_type = {
        key: _group_item(key, key, values, valuation.nav)
        for key, values in sorted(type_groups.items())
    }
    by_sector = {
        key: _group_item(key, "Unclassified" if key == "unclassified" else key, values, valuation.nav)
        for key, values in sorted(sector_groups.items())
    }

    # T03 explicitly keeps a fully known zero-NAV allocation in data_status=ok;
    # all weights remain null because NAV cannot be a denominator.
    status, reason = valuation.data_status, valuation.data_reason
    if valuation.data_status == "no_data" and valuation.data_reason == "no_nav_baseline" and valuation.nav == ZERO:
        status, reason = "ok", None

    return PortfolioAllocation(
        as_of=valuation.as_of,
        nav=valuation.nav,
        cash=valuation.cash,
        cash_weight=_weight(valuation.cash, valuation.nav),
        by_symbol=by_symbol,
        by_asset_type=by_asset_type,
        by_sector=by_sector,
        missing_prices=valuation.missing_prices,
        data_status=status,
        data_reason=reason,
    )
