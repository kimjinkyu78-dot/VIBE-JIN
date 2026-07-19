from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.services.roi import (
    assign_sides,
    average_limit_price,
    compute_roi_pct,
    is_reentry_allowed,
    normalize_qty,
    position_qty_from_betting,
    reentry_trigger_price,
    should_reenter,
    should_stop_loss,
    should_trailing_take_profit,
    trailing_exit_threshold,
    InstrumentFilters,
)


def test_compute_roi():
    assert compute_roi_pct(20, 100) == 20.0
    assert compute_roi_pct(10, 0) == 0.0


def test_trailing_threshold_examples():
    # peak 22%, drawdown 50% -> exit at 11%
    assert trailing_exit_threshold(22, 50) == 11.0
    # peak 50%, drawdown 40% -> exit at 30%
    assert trailing_exit_threshold(50, 40) == 30.0


def test_should_trailing_take_profit():
    assert should_trailing_take_profit(11, 22, 20, 50) is True
    assert should_trailing_take_profit(12, 22, 20, 50) is False
    assert should_trailing_take_profit(30, 50, 20, 40) is True
    assert should_trailing_take_profit(31, 50, 20, 40) is False
    # not armed until peak reached activate threshold conceptually via peak < activate
    assert should_trailing_take_profit(5, 10, 20, 50) is False


def test_should_stop_loss_requires_max_averages():
    assert should_stop_loss(-35, avg_fills=2, max_averages=3, sl_roi_pct=30) is False
    assert should_stop_loss(-35, avg_fills=3, max_averages=3, sl_roi_pct=30) is True
    assert should_stop_loss(-20, avg_fills=3, max_averages=3, sl_roi_pct=30) is False


def test_reentry_long_short():
    assert reentry_trigger_price("Buy", 100, 2) == 98.0
    assert reentry_trigger_price("Sell", 100, 2) == 102.0
    assert should_reenter("Buy", 97.5, 100, 2) is True
    assert should_reenter("Buy", 99, 100, 2) is False
    assert should_reenter("Sell", 103, 100, 2) is True
    assert should_reenter("Sell", 101, 100, 2) is False


def test_reentry_cutoff():
    ends = datetime(2026, 7, 20, 8, 59, 50, tzinfo=ZoneInfo("Asia/Seoul"))
    ok = ends - timedelta(hours=3)
    late = ends - timedelta(hours=1)
    assert is_reentry_allowed(ok, ends, 2) is True
    assert is_reentry_allowed(late, ends, 2) is False


def test_average_limit_price_sides():
    assert average_limit_price("Buy", 100, 1.5) == 98.5
    assert abs(average_limit_price("Sell", 100, 1.5) - 101.5) < 1e-9


def test_position_qty_and_normalize():
    qty = position_qty_from_betting(1000, 0.5, 100)  # 5 USDT / 100 = 0.05
    assert abs(qty - 0.05) < 1e-9
    filters = InstrumentFilters(qty_step=0.01, min_qty=0.01, min_notional=5)
    assert normalize_qty(0.05, 100, filters) == 0.05
    assert normalize_qty(0.001, 100, filters) == 0.0


def test_assign_sides_two_long_two_short():
    symbols = ["ETHUSDT", "XRPUSDT", "SOLUSDT", "DOGEUSDT"]
    result = assign_sides(symbols, rng_choice=lambda s: s)
    sides = [side for _, side in result]
    assert sides.count("Buy") == 2
    assert sides.count("Sell") == 2
    assert len(result) == 4
