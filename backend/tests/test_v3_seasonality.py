from datetime import date
from decimal import Decimal as D

from app.analytics.bars import Bar
from app.analytics.seasonality import seasonality


def bar(day, close):
    return Bar(day, None, None, None, D(close), None)


def test_january_change_is_against_previous_year_close():
    result = seasonality([bar(date(2023, 12, 29), "100"), bar(date(2024, 1, 31), "110")], years=1)
    assert [y.year for y in result.years] == [2024]
    assert result.years[0].monthly[0] == D("10") and result.years[0].monthly[1] is None
    assert result.positive[0] == (1, 1) and len(result.positive) == 12


def test_first_year_uses_its_first_close():
    result = seasonality([bar(date(2024, 3, 1), "50"), bar(date(2024, 3, 29), "55")])
    assert result.years[0].points[0][1] == D("0.00") and result.years[0].monthly[2] == D("10.00")


def test_no_data_gives_empty_result():
    result = seasonality([])
    assert result.years == () and result.positive == ((0, 0),) * 12
