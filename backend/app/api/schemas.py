from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class AvgLevelIn(BaseModel):
    price_offset_pct: float = Field(gt=0)
    size_pct: float = Field(gt=0)


class StrategySettingsUpdate(BaseModel):
    symbols: list[str] | None = None
    betting_amount_usdt: float | None = Field(default=None, gt=0)
    entry_size_pct: float | None = Field(default=None, gt=0)
    max_averages: int | None = Field(default=None, ge=0, le=10)
    avg_levels: list[AvgLevelIn] | None = None
    tp_activate_roi_pct: float | None = Field(default=None, gt=0)
    tp_peak_drawdown_pct: float | None = Field(default=None, gt=0, le=100)
    sl_roi_pct: float | None = Field(default=None, gt=0)
    reentry_pct: float | None = Field(default=None, gt=0)
    session_entry_time: str | None = None
    session_exit_time: str | None = None
    reentry_cutoff_hours: float | None = Field(default=None, ge=0)
    leverage: int | None = Field(default=None, ge=1, le=100)
    margin_mode: str | None = None
    trading_mode: str | None = None
    bot_enabled: bool | None = None
    mainnet_confirmed: bool | None = None
    bybit_api_key: str | None = None
    bybit_api_secret: str | None = None

    @field_validator("symbols")
    @classmethod
    def validate_symbols(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        cleaned = [s.strip().upper() for s in v if s.strip()]
        if not cleaned:
            raise ValueError("symbols must not be empty")
        return cleaned

    @field_validator("margin_mode")
    @classmethod
    def validate_margin(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.lower()
        if v not in {"isolated", "cross"}:
            raise ValueError("margin_mode must be isolated or cross")
        return v

    @field_validator("trading_mode")
    @classmethod
    def validate_mode(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.lower()
        if v not in {"testnet", "mainnet"}:
            raise ValueError("trading_mode must be testnet or mainnet")
        return v

    @field_validator("session_entry_time", "session_exit_time")
    @classmethod
    def validate_time(cls, v: str | None) -> str | None:
        if v is None:
            return v
        parts = v.split(":")
        if len(parts) != 3:
            raise ValueError("time must be HH:MM:SS")
        h, m, s = (int(p) for p in parts)
        if not (0 <= h < 24 and 0 <= m < 60 and 0 <= s < 60):
            raise ValueError("invalid time")
        return f"{h:02d}:{m:02d}:{s:02d}"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class BotControlResponse(BaseModel):
    running: bool
    message: str


class DashboardResponse(BaseModel):
    status: dict[str, Any]
    settings: dict[str, Any]


class LogOut(BaseModel):
    id: int
    level: str
    category: str
    message: str
    symbol: str | None
    created_at: str | None
