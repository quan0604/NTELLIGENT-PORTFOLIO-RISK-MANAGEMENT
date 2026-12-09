"""Separate full-coverage FX-3 fixture for the November 2026 B4 report UI case.

Run inside the isolated B4 backend container. The asset is XYZ/XNAS so the
original missing-data FX-3 case and B1's XYZ/XNYS answers remain independent.
Set B4_FX3_FULL_CLEANUP=1 to remove only this fixture's November prices and
the extra USD/VND rates after 2026-11-03; the shared 11-02 and 11-03 B1 rates
are verified and never changed or deleted.
"""

from __future__ import annotations

import os
from datetime import date
from decimal import Decimal

from sqlalchemy import delete, select

from app.core.config import get_settings
from app.db.models import Asset, FxRate, PriceHistory
from app.db.session import session_factory_for


# NYSE/XNAS sessions. Thanksgiving (2026-11-26) is excluded; 2026-11-27 is open.
# Keep this explicit list as the reproducible fixture manifest used by the UI test.
SESSIONS = (
    ("2026-11-02", "100", "25400"),
    ("2026-11-03", "110", "25900"),
    ("2026-11-04", "110", "25900"),
    ("2026-11-05", "110", "25900"),
    ("2026-11-06", "110", "25900"),
    ("2026-11-09", "110", "25900"),
    ("2026-11-10", "110", "25900"),
    ("2026-11-11", "120", "25900"),
    ("2026-11-12", "120", "25900"),
    ("2026-11-13", "120", "25900"),
    ("2026-11-16", "120", "25900"),
    ("2026-11-17", "120", "25900"),
    ("2026-11-18", "120", "25900"),
    ("2026-11-19", "120", "25900"),
    ("2026-11-20", "120", "25900"),
    ("2026-11-23", "120", "25900"),
    ("2026-11-24", "120", "25900"),
    ("2026-11-25", "120", "25900"),
    ("2026-11-27", "120", "25900"),
    ("2026-11-30", "120", "25900"),
)


def main() -> None:
    factory = session_factory_for(get_settings().require_database_url())
    cleanup = os.environ.get("B4_FX3_FULL_CLEANUP") == "1"
    with factory() as db:
        asset = db.scalar(select(Asset).where(Asset.symbol == "XYZ", Asset.exchange == "XNAS"))

        if cleanup:
            if asset is not None and asset.name == "B4 FX-3 full-month XYZ":
                db.execute(
                    delete(PriceHistory).where(
                        PriceHistory.asset_id == asset.id,
                        PriceHistory.session_date.in_([date.fromisoformat(day) for day, _, _ in SESSIONS]),
                        PriceHistory.source == "fixture",
                        PriceHistory.is_simulated.is_(True),
                    )
                )
            # Preserve B1's shared rates on 11-02 and 11-03.
            db.execute(
                delete(FxRate).where(
                    FxRate.base == "USD",
                    FxRate.quote == "VND",
                    FxRate.rate_date.in_([date.fromisoformat(day) for day, _, _ in SESSIONS[2:]]),
                    FxRate.rate.in_([Decimal(rate) for _, _, rate in SESSIONS[2:]]),
                    FxRate.source == "fixture",
                    FxRate.is_simulated.is_(True),
                )
            )
            db.commit()
            print("B4 FX-3 full-month fixture cleaned; shared B1 USD/VND rates on 11-02 and 11-03 were kept.")
            return

        if asset is None:
            asset = Asset(
                symbol="XYZ",
                name="B4 FX-3 full-month XYZ",
                asset_type="stock",
                currency="USD",
                exchange="XNAS",
                is_active=True,
                lot_size=1,
                sector="Technology",
            )
            db.add(asset)
            db.flush()
        elif asset.name != "B4 FX-3 full-month XYZ":
            raise RuntimeError("Refusing to change an existing XYZ/XNAS asset outside the B4 full-month fixture.")

        for day, close, _ in SESSIONS:
            session_day = date.fromisoformat(day)
            row = db.scalar(
                select(PriceHistory).where(
                    PriceHistory.asset_id == asset.id,
                    PriceHistory.session_date == session_day,
                )
            )
            if row is not None:
                raise RuntimeError(f"Refusing to overwrite a pre-existing XYZ/XNAS price on {day}; clean up a prior interrupted B4 run first.")
            db.add(PriceHistory(
                asset_id=asset.id,
                session_date=session_day,
                close=Decimal(close),
                source="fixture",
                is_simulated=True,
                currency="USD",
            ))

        for index, (day, _, rate) in enumerate(SESSIONS):
            rate_day = date.fromisoformat(day)
            row = db.get(FxRate, ("USD", "VND", rate_day))
            if index < 2:
                # These shared rows are already part of B1's FX-3 expected answers.
                if row is not None and row.rate != Decimal(rate):
                    raise RuntimeError(f"Refusing to change shared B1 USD/VND rate on {day}.")
                if row is None:
                    db.add(FxRate(
                        base="USD", quote="VND", rate_date=rate_day,
                        rate=Decimal(rate), source="fixture", is_simulated=True,
                    ))
                continue

            if row is not None:
                raise RuntimeError(f"Refusing to overwrite a pre-existing shared USD/VND rate on {day}.")
            if row is None:
                row = FxRate(
                    base="USD",
                    quote="VND",
                    rate_date=rate_day,
                    rate=Decimal(rate),
                    source="fixture",
                    is_simulated=True,
                )
                db.add(row)

        db.commit()

    print("B4 FX-3 full-month fixture ready: XYZ/XNAS; 20 prices; 20 USD/VND rates; fixture; simulated=true.")


if __name__ == "__main__":
    main()
