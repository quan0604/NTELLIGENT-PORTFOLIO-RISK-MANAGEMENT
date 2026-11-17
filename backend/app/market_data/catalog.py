import json
from dataclasses import dataclass
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent / "data"
ASSET_TYPES = frozenset({"stock", "etf", "gold_etf"})


@dataclass(frozen=True, slots=True)
class Asset:
    symbol: str
    name: str
    asset_type: str
    sector: str
    currency: str
    exchange: str


def load_demo_catalog(path: Path | None = None) -> dict[str, Asset]:
    """Load the versioned demo asset catalog keyed by normalized ticker."""
    catalog_path = path or DATA_DIR / "asset_catalog.json"
    payload = json.loads(catalog_path.read_text(encoding="utf-8"))
    assets: dict[str, Asset] = {}

    for raw_asset in payload["assets"]:
        asset = Asset(
            symbol=str(raw_asset["symbol"]).strip().upper(),
            name=str(raw_asset["name"]).strip(),
            asset_type=str(raw_asset["asset_type"]).strip(),
            sector=str(raw_asset["sector"]).strip(),
            currency=str(raw_asset["currency"]).strip().upper(),
            exchange=str(raw_asset["exchange"]).strip(),
        )
        if not asset.symbol or asset.symbol in assets:
            raise ValueError(f"Catalog has a blank or duplicate symbol: {asset.symbol!r}")
        if asset.asset_type not in ASSET_TYPES:
            raise ValueError(f"Unsupported asset_type for {asset.symbol}: {asset.asset_type}")
        if not all((asset.name, asset.sector, asset.currency, asset.exchange)):
            raise ValueError(f"Catalog metadata is incomplete for {asset.symbol}")
        assets[asset.symbol] = asset

    if not assets:
        raise ValueError("Asset catalog must contain at least one asset")
    return assets
