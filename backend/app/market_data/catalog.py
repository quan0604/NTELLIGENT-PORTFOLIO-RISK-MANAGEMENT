import json
from dataclasses import dataclass
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent / "data"
ASSET_TYPES = frozenset({"stock", "etf", "gold_etf"})
# Danh mục demo v1 ghi sàn bằng tên hiển thị; v2 dùng MIC (khoá ngoại tới exchanges.mic).
EXCHANGE_ALIASES = {"NYSE Arca": "ARCX"}


@dataclass(frozen=True, slots=True)
class Asset:
    symbol: str
    name: str
    asset_type: str
    sector: str | None
    currency: str
    exchange: str


def load_demo_catalog(path: Path | None = None) -> dict[str, Asset]:
    """Load the versioned demo asset catalog keyed by normalized ticker."""
    catalog_path = path or DATA_DIR / "asset_catalog.json"
    payload = json.loads(catalog_path.read_text(encoding="utf-8"))
    assets: dict[str, Asset] = {}

    for raw_asset in payload["assets"]:
        symbol = str(raw_asset["symbol"]).strip().upper()
        if "sector" not in raw_asset:
            raise ValueError(f"Catalog sector is required for {symbol}; use null when unclassified.")
        raw_sector = raw_asset["sector"]
        if raw_sector is None:
            sector = None
        elif isinstance(raw_sector, str):
            sector = raw_sector.strip()
            if not sector:
                raise ValueError(f"Catalog sector must be a nonblank string or null for {symbol}.")
        else:
            raise ValueError(f"Catalog sector must be a string or null for {symbol}.")
        asset = Asset(
            symbol=symbol,
            name=str(raw_asset["name"]).strip(),
            asset_type=str(raw_asset["asset_type"]).strip(),
            sector=sector,
            currency=str(raw_asset["currency"]).strip().upper(),
            exchange=EXCHANGE_ALIASES.get(str(raw_asset["exchange"]).strip(), str(raw_asset["exchange"]).strip()),
        )
        if not asset.symbol or asset.symbol in assets:
            raise ValueError(f"Catalog has a blank or duplicate symbol: {asset.symbol!r}")
        if asset.asset_type not in ASSET_TYPES:
            raise ValueError(f"Unsupported asset_type for {asset.symbol}: {asset.asset_type}")
        if not all((asset.name, asset.currency, asset.exchange)):
            raise ValueError(f"Catalog metadata is incomplete for {asset.symbol}")
        assets[asset.symbol] = asset

    if not assets:
        raise ValueError("Asset catalog must contain at least one asset")
    return assets
