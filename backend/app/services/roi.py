"""ROI trailing take-profit / stop-loss / re-entry helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


def compute_roi_pct(unrealized_pnl: float, position_margin: float) -> float:
    """Margin-based ROI percentage. Returns 0 when margin is non-positive."""
    if position_margin <= 0:
        return 0.0
    return (unrealized_pnl / position_margin) * 100.0


def trailing_exit_threshold(peak_roi: float, drawdown_pct: float) -> float:
    """Exit when ROI falls to peak * (1 - drawdown/100).

    Example: peak=22, drawdown=50 -> 11
             peak=50, drawdown=40 -> 30
    """
    if peak_roi <= 0:
        return 0.0
    return peak_roi * (1.0 - abs(drawdown_pct) / 100.0)


def should_arm_trailing(current_roi: float, activate_roi_pct: float) -> bool:
    return current_roi >= activate_roi_pct


def should_trailing_take_profit(
    current_roi: float,
    peak_roi: float,
    activate_roi_pct: float,
    drawdown_pct: float,
) -> bool:
    if peak_roi < activate_roi_pct:
        return False
    threshold = trailing_exit_threshold(peak_roi, drawdown_pct)
    return current_roi <= threshold


def should_stop_loss(
    current_roi: float,
    avg_fills: int,
    max_averages: int,
    sl_roi_pct: float,
) -> bool:
    """Stop-loss only after all averaging fills are done."""
    if avg_fills < max_averages:
        return False
    return current_roi <= -abs(sl_roi_pct)


def reentry_trigger_price(side: str, exit_price: float, reentry_pct: float) -> float:
    """Long re-enters below exit; short re-enters above exit."""
    pct = abs(reentry_pct) / 100.0
    side_norm = side.lower()
    if side_norm in {"buy", "long"}:
        return exit_price * (1.0 - pct)
    return exit_price * (1.0 + pct)


def should_reenter(
    side: str,
    mark_price: float,
    exit_price: float,
    reentry_pct: float,
) -> bool:
    trigger = reentry_trigger_price(side, exit_price, reentry_pct)
    side_norm = side.lower()
    if side_norm in {"buy", "long"}:
        return mark_price <= trigger
    return mark_price >= trigger


def reentry_cutoff_at(session_ends_at: datetime, cutoff_hours: float) -> datetime:
    return session_ends_at - timedelta(hours=cutoff_hours)


def is_reentry_allowed(now: datetime, session_ends_at: datetime, cutoff_hours: float) -> bool:
    return now < reentry_cutoff_at(session_ends_at, cutoff_hours)


def average_limit_price(side: str, entry_price: float, price_offset_pct: float) -> float:
    """Long places buys below entry; short places sells above entry."""
    offset = abs(price_offset_pct) / 100.0
    side_norm = side.lower()
    if side_norm in {"buy", "long"}:
        return entry_price * (1.0 - offset)
    return entry_price * (1.0 + offset)


def position_qty_from_betting(
    betting_amount_usdt: float,
    size_pct: float,
    mark_price: float,
) -> float:
    if mark_price <= 0 or betting_amount_usdt <= 0 or size_pct <= 0:
        return 0.0
    notional = betting_amount_usdt * (size_pct / 100.0)
    return notional / mark_price


@dataclass
class InstrumentFilters:
    qty_step: float = 0.001
    min_qty: float = 0.001
    min_notional: float = 5.0
    tick_size: float = 0.01


def round_down_to_step(value: float, step: float) -> float:
    if step <= 0:
        return value
    precision = max(0, len(str(step).rstrip("0").split(".")[-1]) if "." in str(step) else 0)
    units = int(value / step)
    return round(units * step, precision)


def normalize_qty(qty: float, mark_price: float, filters: InstrumentFilters) -> float:
    qty = round_down_to_step(qty, filters.qty_step)
    if qty < filters.min_qty:
        return 0.0
    if qty * mark_price < filters.min_notional:
        return 0.0
    return qty


def normalize_price(price: float, filters: InstrumentFilters) -> float:
    return round_down_to_step(price, filters.tick_size)


def assign_sides(symbols: list[str], rng_choice=None) -> list[tuple[str, str]]:
    """Assign exactly 2 long and 2 short when possible.

    Extra symbols beyond 4 are skipped. With fewer than 2 symbols, assign
    as many balanced pairs as possible.
    """
    import random

    symbols = list(symbols)
    if rng_choice is None:
        random.shuffle(symbols)
    else:
        symbols = rng_choice(symbols)

    take = symbols[:4]
    result: list[tuple[str, str]] = []
    longs = len(take) // 2
    for i, sym in enumerate(take):
        side = "Buy" if i < longs else "Sell"
        # Ensure exactly 2/2 when 4 symbols
        if len(take) == 4:
            side = "Buy" if i < 2 else "Sell"
        result.append((sym, side))
    return result
