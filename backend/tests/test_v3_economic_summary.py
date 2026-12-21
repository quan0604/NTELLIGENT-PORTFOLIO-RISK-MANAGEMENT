"""T3: Tóm tắt tiếng Việt xác định cho sự kiện kinh tế USD."""

from __future__ import annotations

from datetime import UTC, datetime

from app.schemas.economic import EconomicEventOut


def _ev(**overrides: object) -> EconomicEventOut:
    data: dict[str, object] = {
        "id": "1",
        "release_at": datetime(2026, 12, 21, 13, 30, tzinfo=UTC),
        "country": "US",
        "title": "CPI Mỹ (so tháng trước)",
        "importance": 3,
        "unit": "%",
        "previous": "0.2",
        "forecast": "0.1",
        "actual": "0.3",
        "released": True,
        "surprise": "above",
        "is_simulated": False,
        "status": "released",
        "period": "11/2026",
        "revised_actual": None,
        "source_url": "https://www.bls.gov/cpi/",
        "source_updated_at": datetime(2026, 12, 21, 13, 30, tzinfo=UTC),
        "summary_vi": None,
    }
    data.update(overrides)
    return EconomicEventOut(**data)  # type: ignore[arg-type]


def test_percent_difference_uses_percentage_points() -> None:
    from app.services.economic_summary import summarize_economic_release

    text = summarize_economic_release(_ev(actual="0.3", forecast="0.1", unit="%", surprise="above"))
    assert text is not None
    assert "0,2 điểm phần trăm" in text
    assert "CPI Mỹ (so tháng trước)" in text
    assert "11/2026" in text


def test_zero_actual_is_preserved_and_compared() -> None:
    from app.services.economic_summary import summarize_economic_release

    text = summarize_economic_release(_ev(actual="0", forecast="0.1", unit="%", surprise="below"))
    assert text is not None
    assert "0%" in text
    assert "thấp hơn dự báo 0,1 điểm phần trăm" in text


def test_missing_forecast_and_revision_are_reported_factually() -> None:
    from app.services.economic_summary import summarize_economic_release

    no_fc = summarize_economic_release(_ev(actual="218", forecast=None, unit="nghìn", surprise=None))
    assert no_fc is not None
    assert "218 nghìn" in no_fc
    assert "dự báo" not in no_fc

    revised = summarize_economic_release(
        _ev(actual="0.3", forecast="0.3", unit="%", surprise="inline", revised_actual="0.4")
    )
    assert revised is not None
    assert "khớp dự báo" in revised
    assert "kỳ trước điều chỉnh thành 0,4%" in revised


def test_non_released_cancelled_and_qualitative_events() -> None:
    from app.services.economic_summary import summarize_economic_release

    assert summarize_economic_release(_ev(released=False, status="scheduled", actual=None)) is None
    assert summarize_economic_release(_ev(released=False, status="awaiting_release", actual=None)) is None
    assert summarize_economic_release(_ev(released=False, status="cancelled", actual=None)) is None

    speech = summarize_economic_release(
        _ev(
            title="Họp báo Chủ tịch Fed",
            unit="",
            previous=None,
            forecast=None,
            actual=None,
            released=True,
            status="released",
            surprise=None,
            source_url="https://www.federalreserve.gov/",
        )
    )
    assert speech is not None
    assert "Họp báo Chủ tịch Fed" in speech
    assert "dự báo" not in speech
