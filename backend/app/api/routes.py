from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.schemas import (
    BotControlResponse,
    DashboardResponse,
    LogOut,
    StrategySettingsUpdate,
    TokenResponse,
)
from app.core.database import get_db
from app.core.security import authenticate_admin, create_access_token, get_current_admin
from app.engine.bot import bot
from app.models.entities import StrategySettings, TradeLog, utcnow

router = APIRouter()


def _ensure_settings(db: Session) -> StrategySettings:
    row = db.query(StrategySettings).filter(StrategySettings.id == 1).first()
    if not row:
        row = StrategySettings(id=1)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def _audit(db: Session, message: str, payload: dict | None = None) -> None:
    db.add(
        TradeLog(
            level="INFO",
            category="admin",
            message=message,
            payload_json=json.dumps(payload or {}),
        )
    )
    db.commit()


@router.post("/auth/login", response_model=TokenResponse)
def login(form_data: OAuth2PasswordRequestForm = Depends()) -> TokenResponse:
    if not authenticate_admin(form_data.username, form_data.password):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    token = create_access_token(form_data.username)
    return TokenResponse(access_token=token)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/settings")
def get_settings_api(
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
) -> dict[str, Any]:
    return _ensure_settings(db).to_dict(mask_secrets=True)


@router.put("/settings")
def update_settings(
    body: StrategySettingsUpdate,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
) -> dict[str, Any]:
    row = _ensure_settings(db)
    data = body.model_dump(exclude_unset=True)

    if "trading_mode" in data and data["trading_mode"] == "mainnet":
        if not data.get("mainnet_confirmed", row.mainnet_confirmed):
            raise HTTPException(
                status_code=400,
                detail="mainnet_confirmed must be true to switch to mainnet",
            )

    if "symbols" in data and data["symbols"] is not None:
        row.symbols = data.pop("symbols")
    if "avg_levels" in data and data["avg_levels"] is not None:
        levels = data.pop("avg_levels")
        row.avg_levels = [level if isinstance(level, dict) else level for level in levels]
        # normalize pydantic models
        row.avg_levels = [
            {
                "price_offset_pct": float(x["price_offset_pct"]),
                "size_pct": float(x["size_pct"]),
            }
            for x in row.avg_levels
        ]
        if "max_averages" not in data:
            row.max_averages = len(row.avg_levels)

    for key, value in data.items():
        if key in {"bybit_api_key", "bybit_api_secret"} and (value is None or value == "" or value == "****"):
            continue
        if value is not None and hasattr(row, key):
            setattr(row, key, value)

    if row.max_averages and row.avg_levels:
        row.avg_levels = row.avg_levels[: row.max_averages]

    row.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    _audit(db, "Settings updated", row.to_dict(mask_secrets=True))

    # Reschedule if bot running
    if bot.running:
        bot.stop()
        if row.bot_enabled:
            bot.start()

    return row.to_dict(mask_secrets=True)


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard(
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
) -> DashboardResponse:
    settings = _ensure_settings(db)
    return DashboardResponse(status=bot.status(), settings=settings.to_dict(mask_secrets=True))


@router.post("/bot/start", response_model=BotControlResponse)
def bot_start(
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
) -> BotControlResponse:
    row = _ensure_settings(db)
    row.bot_enabled = True
    db.commit()
    bot.start()
    _audit(db, "Bot started")
    return BotControlResponse(running=bot.running, message="Bot started")


@router.post("/bot/stop", response_model=BotControlResponse)
def bot_stop(
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
) -> BotControlResponse:
    row = _ensure_settings(db)
    row.bot_enabled = False
    db.commit()
    bot.stop()
    _audit(db, "Bot stopped")
    return BotControlResponse(running=bot.running, message="Bot stopped")


@router.post("/bot/emergency-close")
def emergency_close(_: str = Depends(get_current_admin)) -> dict[str, str]:
    bot.emergency_close_all()
    return {"message": "Emergency close executed"}


@router.post("/bot/open-session")
def open_session(_: str = Depends(get_current_admin)) -> dict[str, Any]:
    """Manual session open (useful on testnet / dry-run)."""
    return bot.open_session_now()


@router.post("/bot/close-session")
def close_session(_: str = Depends(get_current_admin)) -> dict[str, str]:
    bot.close_session_now()
    return {"message": "Session close triggered"}


@router.get("/logs", response_model=list[LogOut])
def list_logs(
    limit: int = Query(100, ge=1, le=500),
    category: str | None = None,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
) -> list[LogOut]:
    q = db.query(TradeLog).order_by(TradeLog.id.desc())
    if category:
        q = q.filter(TradeLog.category == category)
    rows = q.limit(limit).all()
    return [
        LogOut(
            id=r.id,
            level=r.level,
            category=r.category,
            message=r.message,
            symbol=r.symbol,
            created_at=r.created_at.isoformat() if r.created_at else None,
        )
        for r in rows
    ]
