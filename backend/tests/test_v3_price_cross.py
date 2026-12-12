"""Phép cắt giá thuần cho cảnh báo giá (v3 Task 23). Không cơ sở dữ liệu, không mạng."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.analytics.price_cross import crossed, direction_for
from app.core.errors import ApiError

D = Decimal


# --- Hướng suy từ giá cuối và giá đích ---------------------------------------------------------


def test_target_above_the_last_price_is_cross_up() -> None:
    assert direction_for(D("100"), D("110")) == "cross_up"


def test_target_below_the_last_price_is_cross_down() -> None:
    assert direction_for(D("100"), D("90")) == "cross_down"


def test_target_equal_to_the_last_price_is_422_target_equals_price() -> None:
    with pytest.raises(ApiError) as caught:
        direction_for(D("100"), D("100.00000000"))

    assert caught.value.status_code == 422
    assert caught.value.code == "target_equals_price"


# --- Cắt lên: prev < target <= price -----------------------------------------------------------


def test_cross_up_through_the_target_triggers() -> None:
    assert crossed(D("99"), D("101"), D("100"), "cross_up") is True


def test_cross_up_that_jumps_over_the_target_still_triggers() -> None:
    assert crossed(D("95"), D("105"), D("100"), "cross_up") is True


def test_cross_up_landing_exactly_on_the_target_triggers() -> None:
    assert crossed(D("99"), D("100"), D("100"), "cross_up") is True


def test_cross_up_that_has_not_reached_the_target_does_not_trigger() -> None:
    assert crossed(D("90"), D("95"), D("100"), "cross_up") is False


def test_cross_up_when_price_was_already_at_the_target_does_not_trigger() -> None:
    assert crossed(D("100"), D("100"), D("100"), "cross_up") is False


def test_cross_up_moving_down_does_not_trigger() -> None:
    assert crossed(D("101"), D("99"), D("100"), "cross_up") is False


# --- Cắt xuống: prev > target >= price ---------------------------------------------------------


def test_cross_down_through_the_target_triggers() -> None:
    assert crossed(D("101"), D("99"), D("100"), "cross_down") is True


def test_cross_down_that_jumps_under_the_target_still_triggers() -> None:
    assert crossed(D("105"), D("95"), D("100"), "cross_down") is True


def test_cross_down_landing_exactly_on_the_target_triggers() -> None:
    assert crossed(D("101"), D("100"), D("100"), "cross_down") is True


def test_cross_down_that_has_not_reached_the_target_does_not_trigger() -> None:
    assert crossed(D("110"), D("105"), D("100"), "cross_down") is False


def test_cross_down_moving_up_does_not_trigger() -> None:
    assert crossed(D("99"), D("101"), D("100"), "cross_down") is False


# --- Không có giá trước -------------------------------------------------------------------------


@pytest.mark.parametrize("direction", ["cross_up", "cross_down"])
def test_no_previous_price_never_triggers(direction: str) -> None:
    assert crossed(None, D("1000"), D("100"), direction) is False
    assert crossed(None, D("1"), D("100"), direction) is False
