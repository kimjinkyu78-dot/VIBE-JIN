from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


DEFAULT_SYMBOLS = ["ETHUSDT", "XRPUSDT", "SOLUSDT", "DOGEUSDT"]
DEFAULT_AVG_LEVELS = [
    {"price_offset_pct": 1.5, "size_pct": 1.0},
    {"price_offset_pct": 3.5, "size_pct": 1.5},
    {"price_offset_pct": 5.5, "size_pct": 3.0},
]


class StrategySettings(Base):
    __tablename__ = "strategy_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    symbols_json: Mapped[str] = mapped_column(
        Text, default=lambda: json.dumps(DEFAULT_SYMBOLS)
    )
    betting_amount_usdt: Mapped[float] = mapped_column(Float, default=10000.0)
    entry_size_pct: Mapped[float] = mapped_column(Float, default=0.5)
    max_averages: Mapped[int] = mapped_column(Integer, default=3)
    avg_levels_json: Mapped[str] = mapped_column(
        Text, default=lambda: json.dumps(DEFAULT_AVG_LEVELS)
    )
    tp_activate_roi_pct: Mapped[float] = mapped_column(Float, default=20.0)
    tp_peak_drawdown_pct: Mapped[float] = mapped_column(Float, default=50.0)
    sl_roi_pct: Mapped[float] = mapped_column(Float, default=30.0)
    reentry_pct: Mapped[float] = mapped_column(Float, default=2.0)
    session_entry_time: Mapped[str] = mapped_column(String(16), default="09:00:00")
    session_exit_time: Mapped[str] = mapped_column(String(16), default="08:59:50")
    reentry_cutoff_hours: Mapped[float] = mapped_column(Float, default=2.0)
    leverage: Mapped[int] = mapped_column(Integer, default=5)
    margin_mode: Mapped[str] = mapped_column(String(16), default="isolated")
    trading_mode: Mapped[str] = mapped_column(String(16), default="testnet")
    bot_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    mainnet_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    bybit_api_key: Mapped[str] = mapped_column(String(128), default="")
    bybit_api_secret: Mapped[str] = mapped_column(String(256), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    @property
    def symbols(self) -> list[str]:
        return json.loads(self.symbols_json)

    @symbols.setter
    def symbols(self, value: list[str]) -> None:
        self.symbols_json = json.dumps(value)

    @property
    def avg_levels(self) -> list[dict[str, float]]:
        return json.loads(self.avg_levels_json)

    @avg_levels.setter
    def avg_levels(self, value: list[dict[str, float]]) -> None:
        self.avg_levels_json = json.dumps(value)

    def to_dict(self, mask_secrets: bool = True) -> dict[str, Any]:
        key = self.bybit_api_key
        secret = self.bybit_api_secret
        if mask_secrets:
            key = (key[:4] + "****") if key else ""
            secret = "****" if secret else ""
        return {
            "symbols": self.symbols,
            "betting_amount_usdt": self.betting_amount_usdt,
            "entry_size_pct": self.entry_size_pct,
            "max_averages": self.max_averages,
            "avg_levels": self.avg_levels,
            "tp_activate_roi_pct": self.tp_activate_roi_pct,
            "tp_peak_drawdown_pct": self.tp_peak_drawdown_pct,
            "sl_roi_pct": self.sl_roi_pct,
            "reentry_pct": self.reentry_pct,
            "session_entry_time": self.session_entry_time,
            "session_exit_time": self.session_exit_time,
            "reentry_cutoff_hours": self.reentry_cutoff_hours,
            "leverage": self.leverage,
            "margin_mode": self.margin_mode,
            "trading_mode": self.trading_mode,
            "bot_enabled": self.bot_enabled,
            "mainnet_confirmed": self.mainnet_confirmed,
            "bybit_api_key": key,
            "bybit_api_secret": secret,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class TradingSession(Base):
    __tablename__ = "trading_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PositionRecord(Base):
    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(Integer, index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8))  # Buy / Sell
    status: Mapped[str] = mapped_column(String(32), default="OPEN")
    entry_price: Mapped[float] = mapped_column(Float, default=0.0)
    qty: Mapped[float] = mapped_column(Float, default=0.0)
    avg_fills: Mapped[int] = mapped_column(Integer, default=0)
    peak_roi: Mapped[float] = mapped_column(Float, default=0.0)
    current_roi: Mapped[float] = mapped_column(Float, default=0.0)
    last_exit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    reentry_armed: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OrderRecord(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(Integer, index=True)
    position_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8))
    order_type: Mapped[str] = mapped_column(String(16))
    purpose: Mapped[str] = mapped_column(String(32))  # entry / average / exit / reentry
    qty: Mapped[float] = mapped_column(Float, default=0.0)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    exchange_order_id: Mapped[str] = mapped_column(String(64), default="")
    client_order_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    status: Mapped[str] = mapped_column(String(32), default="NEW")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TradeLog(Base):
    __tablename__ = "trade_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    level: Mapped[str] = mapped_column(String(16), default="INFO")
    category: Mapped[str] = mapped_column(String(32), default="system")
    message: Mapped[str] = mapped_column(Text)
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


# Type alias used in schemas
AvgLevel = dict[str, float]
