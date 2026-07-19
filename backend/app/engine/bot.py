"""Trading engine: session schedule + position state machine."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.exchange.bybit import BybitClient
from app.models.entities import OrderRecord, PositionRecord, StrategySettings, TradeLog, TradingSession, utcnow
from app.services.roi import (
    assign_sides,
    average_limit_price,
    compute_roi_pct,
    is_reentry_allowed,
    position_qty_from_betting,
    should_arm_trailing,
    should_reenter,
    should_stop_loss,
    should_trailing_take_profit,
)

logger = logging.getLogger(__name__)
KST = ZoneInfo("Asia/Seoul")


class TradingBot:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._scheduler = BackgroundScheduler(timezone=KST)
        self._monitor_thread: threading.Thread | None = None
        self._stop_monitor = threading.Event()
        self._client: BybitClient | None = None
        self._running = False
        settings = get_settings()
        self._dry_run = settings.dry_run

    @property
    def running(self) -> bool:
        return self._running

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._refresh_client()
            self._schedule_jobs()
            if not self._scheduler.running:
                self._scheduler.start()
            self._stop_monitor.clear()
            self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self._monitor_thread.start()
            self._running = True
            self._log("INFO", "system", "Bot started")

    def stop(self) -> None:
        with self._lock:
            self._stop_monitor.set()
            if self._scheduler.running:
                self._scheduler.remove_all_jobs()
                self._scheduler.shutdown(wait=False)
                self._scheduler = BackgroundScheduler(timezone=KST)
            self._running = False
            self._log("INFO", "system", "Bot stopped")

    def status(self) -> dict[str, Any]:
        db = SessionLocal()
        try:
            settings = self._get_settings(db)
            session = (
                db.query(TradingSession)
                .filter(TradingSession.status.in_(["OPEN", "PENDING"]))
                .order_by(TradingSession.id.desc())
                .first()
            )
            positions = []
            if session:
                positions = (
                    db.query(PositionRecord)
                    .filter(PositionRecord.session_id == session.id)
                    .all()
                )
            return {
                "running": self._running,
                "dry_run": self._dry_run,
                "trading_mode": settings.trading_mode,
                "bot_enabled": settings.bot_enabled,
                "session": {
                    "id": session.id if session else None,
                    "status": session.status if session else None,
                    "started_at": session.started_at.isoformat() if session and session.started_at else None,
                    "ends_at": session.ends_at.isoformat() if session and session.ends_at else None,
                },
                "positions": [
                    {
                        "id": p.id,
                        "symbol": p.symbol,
                        "side": p.side,
                        "status": p.status,
                        "entry_price": p.entry_price,
                        "qty": p.qty,
                        "avg_fills": p.avg_fills,
                        "peak_roi": p.peak_roi,
                        "current_roi": p.current_roi,
                        "last_exit_price": p.last_exit_price,
                        "reentry_armed": p.reentry_armed,
                    }
                    for p in positions
                ],
                "now_kst": datetime.now(KST).isoformat(),
            }
        finally:
            db.close()

    def emergency_close_all(self) -> None:
        with self._lock:
            db = SessionLocal()
            try:
                client = self._ensure_client(db)
                settings = self._get_settings(db)
                for symbol in settings.symbols:
                    try:
                        client.cancel_all(symbol)
                        client.close_position_market(symbol)
                    except Exception as exc:  # noqa: BLE001
                        self._log("ERROR", "exit", f"Emergency close failed {symbol}: {exc}", symbol)
                session = (
                    db.query(TradingSession)
                    .filter(TradingSession.status == "OPEN")
                    .order_by(TradingSession.id.desc())
                    .first()
                )
                if session:
                    for pos in db.query(PositionRecord).filter(PositionRecord.session_id == session.id).all():
                        if pos.status in {"OPEN", "TP_ARMED", "WAITING_REENTRY"}:
                            pos.status = "CLOSED_EOD"
                            pos.updated_at = utcnow()
                    session.status = "CLOSED"
                    session.closed_at = utcnow()
                    db.commit()
                self._log("WARN", "exit", "Emergency close all executed")
            finally:
                db.close()

    def open_session_now(self) -> dict[str, Any]:
        """Manual/test trigger for session open."""
        with self._lock:
            return self._open_session()

    def close_session_now(self) -> None:
        with self._lock:
            self._close_session_eod()

    def tick_once(self) -> None:
        """Single monitor iteration (for tests)."""
        self._monitor_tick()

    # ---- internals ----

    def _refresh_client(self) -> None:
        db = SessionLocal()
        try:
            self._ensure_client(db)
        finally:
            db.close()

    def _ensure_client(self, db: Session) -> BybitClient:
        settings = self._get_settings(db)
        env = get_settings()
        api_key = settings.bybit_api_key or env.bybit_api_key
        api_secret = settings.bybit_api_secret or env.bybit_api_secret
        testnet = settings.trading_mode != "mainnet"
        # Force dry_run if mainnet without confirmation or env dry_run
        dry = env.dry_run
        if settings.trading_mode == "mainnet" and not settings.mainnet_confirmed:
            dry = True
        if not api_key or not api_secret:
            dry = True
        self._dry_run = dry
        if self._client is None:
            self._client = BybitClient(
                api_key=api_key,
                api_secret=api_secret,
                testnet=testnet,
                dry_run=dry,
            )
        else:
            self._client.reconfigure(
                api_key=api_key,
                api_secret=api_secret,
                testnet=testnet,
                dry_run=dry,
            )
        return self._client

    def _get_settings(self, db: Session) -> StrategySettings:
        row = db.query(StrategySettings).filter(StrategySettings.id == 1).first()
        if not row:
            row = StrategySettings(id=1)
            db.add(row)
            db.commit()
            db.refresh(row)
        return row

    def _schedule_jobs(self) -> None:
        db = SessionLocal()
        try:
            settings = self._get_settings(db)
            entry_h, entry_m, entry_s = [int(x) for x in settings.session_entry_time.split(":")]
            exit_h, exit_m, exit_s = [int(x) for x in settings.session_exit_time.split(":")]
        finally:
            db.close()

        self._scheduler.remove_all_jobs()
        self._scheduler.add_job(
            self._scheduled_open,
            "cron",
            hour=entry_h,
            minute=entry_m,
            second=entry_s,
            id="session_open",
            replace_existing=True,
        )
        self._scheduler.add_job(
            self._scheduled_close,
            "cron",
            hour=exit_h,
            minute=exit_m,
            second=exit_s,
            id="session_close",
            replace_existing=True,
        )

    def _scheduled_open(self) -> None:
        db = SessionLocal()
        try:
            settings = self._get_settings(db)
            if not settings.bot_enabled:
                self._log("INFO", "session", "Skip open: bot_enabled=false")
                return
        finally:
            db.close()
        with self._lock:
            self._open_session()

    def _scheduled_close(self) -> None:
        with self._lock:
            self._close_session_eod()

    def _open_session(self) -> dict[str, Any]:
        db = SessionLocal()
        try:
            settings = self._get_settings(db)
            client = self._ensure_client(db)

            existing = (
                db.query(TradingSession)
                .filter(TradingSession.status == "OPEN")
                .order_by(TradingSession.id.desc())
                .first()
            )
            if existing:
                self._log("WARN", "session", f"Session {existing.id} already OPEN")
                return {"session_id": existing.id, "status": "already_open"}

            now = datetime.now(KST)
            ends_at = self._compute_session_end(now, settings.session_exit_time)
            session = TradingSession(
                status="OPEN",
                started_at=now.astimezone(ZoneInfo("UTC")),
                ends_at=ends_at.astimezone(ZoneInfo("UTC")),
            )
            db.add(session)
            db.commit()
            db.refresh(session)

            assignments = assign_sides(settings.symbols)
            opened = []
            for symbol, side in assignments:
                try:
                    pos = self._enter_position(db, client, settings, session, symbol, side)
                    opened.append({"symbol": symbol, "side": side, "position_id": pos.id})
                except Exception as exc:  # noqa: BLE001
                    self._log("ERROR", "entry", f"Entry failed {symbol}: {exc}", symbol)

            self._log(
                "INFO",
                "session",
                f"Session {session.id} opened with {len(opened)} positions",
                payload={"assignments": opened},
            )
            return {"session_id": session.id, "positions": opened}
        finally:
            db.close()

    def _compute_session_end(self, now_kst: datetime, exit_time: str) -> datetime:
        h, m, s = [int(x) for x in exit_time.split(":")]
        candidate = now_kst.replace(hour=h, minute=m, second=s, microsecond=0)
        # Exit is next calendar occurrence after entry (typically next morning)
        if candidate <= now_kst:
            candidate += timedelta(days=1)
        return candidate

    def _enter_position(
        self,
        db: Session,
        client: BybitClient,
        settings: StrategySettings,
        session: TradingSession,
        symbol: str,
        side: str,
        *,
        purpose: str = "entry",
    ) -> PositionRecord:
        client.set_leverage(symbol, settings.leverage)
        client.set_margin_mode(symbol, settings.margin_mode)
        mark = client.get_mark_price(symbol)
        qty = position_qty_from_betting(settings.betting_amount_usdt, settings.entry_size_pct, mark)
        order = client.place_market_order(symbol, side, qty, purpose=purpose)
        fill_price = float(order.get("price") or mark)
        fill_qty = float(order.get("qty") or qty)

        pos = PositionRecord(
            session_id=session.id,
            symbol=symbol,
            side=side,
            status="OPEN",
            entry_price=fill_price,
            qty=fill_qty,
            avg_fills=0,
            peak_roi=0.0,
            current_roi=0.0,
            reentry_armed=False,
            updated_at=utcnow(),
        )
        db.add(pos)
        db.commit()
        db.refresh(pos)

        db.add(
            OrderRecord(
                session_id=session.id,
                position_id=pos.id,
                symbol=symbol,
                side=side,
                order_type="Market",
                purpose=purpose,
                qty=fill_qty,
                price=fill_price,
                exchange_order_id=str(order.get("orderId", "")),
                client_order_id=str(order.get("clientOrderId", "")),
                status="Filled",
            )
        )
        db.commit()

        self._place_average_orders(db, client, settings, session, pos)
        self._log(
            "INFO",
            purpose,
            f"{purpose} {side} {symbol} qty={fill_qty} @ {fill_price}",
            symbol,
            {"order": order},
        )
        return pos

    def _place_average_orders(
        self,
        db: Session,
        client: BybitClient,
        settings: StrategySettings,
        session: TradingSession,
        pos: PositionRecord,
    ) -> None:
        levels = settings.avg_levels[: settings.max_averages]
        for level in levels:
            offset = float(level["price_offset_pct"])
            size_pct = float(level["size_pct"])
            limit_price = average_limit_price(pos.side, pos.entry_price, offset)
            qty = position_qty_from_betting(settings.betting_amount_usdt, size_pct, limit_price)
            try:
                order = client.place_limit_order(
                    pos.symbol, pos.side, qty, limit_price, purpose="average"
                )
                db.add(
                    OrderRecord(
                        session_id=session.id,
                        position_id=pos.id,
                        symbol=pos.symbol,
                        side=pos.side,
                        order_type="Limit",
                        purpose="average",
                        qty=float(order["qty"]),
                        price=float(order["price"]),
                        exchange_order_id=str(order.get("orderId", "")),
                        client_order_id=str(order.get("clientOrderId", "")),
                        status="New",
                    )
                )
                db.commit()
            except Exception as exc:  # noqa: BLE001
                self._log(
                    "WARN",
                    "average",
                    f"Skip average level {offset}% for {pos.symbol}: {exc}",
                    pos.symbol,
                )

    def _close_session_eod(self) -> None:
        db = SessionLocal()
        try:
            client = self._ensure_client(db)
            session = (
                db.query(TradingSession)
                .filter(TradingSession.status == "OPEN")
                .order_by(TradingSession.id.desc())
                .first()
            )
            if not session:
                self._log("INFO", "session", "No OPEN session to close")
                return
            positions = db.query(PositionRecord).filter(PositionRecord.session_id == session.id).all()
            for pos in positions:
                try:
                    client.cancel_all(pos.symbol)
                    if pos.status in {"OPEN", "TP_ARMED"}:
                        client.close_position_market(pos.symbol)
                        pos.status = "CLOSED_EOD"
                        pos.updated_at = utcnow()
                    elif pos.status == "WAITING_REENTRY":
                        pos.status = "CLOSED_EOD"
                        pos.updated_at = utcnow()
                    self._cancel_local_orders(db, pos)
                except Exception as exc:  # noqa: BLE001
                    self._log("ERROR", "exit", f"EOD close failed {pos.symbol}: {exc}", pos.symbol)
            session.status = "CLOSED"
            session.closed_at = utcnow()
            db.commit()
            self._log("INFO", "session", f"Session {session.id} closed (EOD)")
        finally:
            db.close()

    def _cancel_local_orders(self, db: Session, pos: PositionRecord) -> None:
        orders = (
            db.query(OrderRecord)
            .filter(OrderRecord.position_id == pos.id, OrderRecord.status == "New")
            .all()
        )
        for order in orders:
            order.status = "Cancelled"
            order.updated_at = utcnow()
        db.commit()

    def _monitor_loop(self) -> None:
        while not self._stop_monitor.is_set():
            try:
                db = SessionLocal()
                try:
                    settings = self._get_settings(db)
                    if settings.bot_enabled or self._has_open_session(db):
                        self._monitor_tick()
                finally:
                    db.close()
            except Exception as exc:  # noqa: BLE001
                logger.exception("Monitor loop error: %s", exc)
            self._stop_monitor.wait(1.5)

    def _has_open_session(self, db: Session) -> bool:
        return (
            db.query(TradingSession)
            .filter(TradingSession.status == "OPEN")
            .first()
            is not None
        )

    def _monitor_tick(self) -> None:
        db = SessionLocal()
        try:
            settings = self._get_settings(db)
            client = self._ensure_client(db)
            session = (
                db.query(TradingSession)
                .filter(TradingSession.status == "OPEN")
                .order_by(TradingSession.id.desc())
                .first()
            )
            if not session:
                return

            if client.dry_run:
                for filled in client.process_sim_limit_fills():
                    self._on_average_fill(db, session, settings, filled)

            positions = (
                db.query(PositionRecord)
                .filter(PositionRecord.session_id == session.id)
                .all()
            )
            now = datetime.now(KST)
            ends_at = session.ends_at
            if ends_at and ends_at.tzinfo is None:
                ends_at = ends_at.replace(tzinfo=ZoneInfo("UTC"))
            ends_kst = ends_at.astimezone(KST) if ends_at else None

            for pos in positions:
                if pos.status in {"OPEN", "TP_ARMED"}:
                    self._sync_average_fills(db, client, pos)
                    self._evaluate_open_position(db, client, settings, session, pos)
                elif pos.status == "WAITING_REENTRY" and ends_kst:
                    self._evaluate_reentry(db, client, settings, session, pos, now, ends_kst)
            db.commit()
        finally:
            db.close()

    def _sync_average_fills(self, db: Session, client: BybitClient, pos: PositionRecord) -> None:
        """Update avg_fills from local New->Filled transitions and live position size."""
        local_new = (
            db.query(OrderRecord)
            .filter(
                OrderRecord.position_id == pos.id,
                OrderRecord.purpose == "average",
                OrderRecord.status == "New",
            )
            .all()
        )
        if client.dry_run:
            open_ids = {o["orderId"] for o in client.open_orders(pos.symbol)}
            for order in local_new:
                if order.exchange_order_id and order.exchange_order_id not in open_ids:
                    # may be filled or cancelled — check sim orders
                    sim = client._sim_orders.get(order.exchange_order_id)
                    if sim and sim.get("status") == "Filled":
                        order.status = "Filled"
                        order.updated_at = utcnow()
                        pos.avg_fills += 1
            return

        # Live: compare position size growth vs entry qty roughly via filled avg orders count
        live = client.get_position(pos.symbol)
        if not live:
            return
        # Count filled average orders already marked
        filled_count = (
            db.query(OrderRecord)
            .filter(
                OrderRecord.position_id == pos.id,
                OrderRecord.purpose == "average",
                OrderRecord.status == "Filled",
            )
            .count()
        )
        pos.avg_fills = filled_count

    def _on_average_fill(
        self,
        db: Session,
        session: TradingSession,
        settings: StrategySettings,
        filled: dict[str, Any],
    ) -> None:
        order = (
            db.query(OrderRecord)
            .filter(OrderRecord.exchange_order_id == filled["orderId"])
            .first()
        )
        if order and order.status != "Filled":
            order.status = "Filled"
            order.updated_at = utcnow()
        pos = None
        if order and order.position_id:
            pos = db.query(PositionRecord).filter(PositionRecord.id == order.position_id).first()
        if not pos:
            pos = (
                db.query(PositionRecord)
                .filter(
                    PositionRecord.session_id == session.id,
                    PositionRecord.symbol == filled["symbol"],
                    PositionRecord.status.in_(["OPEN", "TP_ARMED"]),
                )
                .first()
            )
        if pos:
            pos.avg_fills = min(pos.avg_fills + 1, settings.max_averages)
            live = None
            # update qty/entry from sim client if available
            if self._client:
                live = self._client.get_position(pos.symbol)
            if live:
                pos.qty = float(live["size"])
                pos.entry_price = float(live["avgPrice"])
            pos.updated_at = utcnow()
            self._log(
                "INFO",
                "average",
                f"Average fill #{pos.avg_fills} {pos.symbol}",
                pos.symbol,
                filled,
            )
        db.commit()

    def _evaluate_open_position(
        self,
        db: Session,
        client: BybitClient,
        settings: StrategySettings,
        session: TradingSession,
        pos: PositionRecord,
    ) -> None:
        live = client.get_position(pos.symbol)
        if not live:
            return
        margin = float(live.get("positionIM") or 0)
        pnl = float(live.get("unrealisedPnl") or 0)
        roi = compute_roi_pct(pnl, margin)
        pos.current_roi = roi
        pos.qty = float(live["size"])
        if float(live.get("avgPrice") or 0) > 0:
            pos.entry_price = float(live["avgPrice"])

        if pos.status != "TP_ARMED" and should_arm_trailing(roi, settings.tp_activate_roi_pct):
            pos.status = "TP_ARMED"
            client.cancel_all(pos.symbol)
            self._cancel_local_orders(db, pos)
            self._log(
                "INFO",
                "tp",
                f"TP armed {pos.symbol} ROI={roi:.2f}% — cancel averages",
                pos.symbol,
            )

        if pos.status == "TP_ARMED":
            if roi > pos.peak_roi:
                pos.peak_roi = roi
            if should_trailing_take_profit(
                roi,
                pos.peak_roi,
                settings.tp_activate_roi_pct,
                settings.tp_peak_drawdown_pct,
            ):
                self._exit_position(db, client, session, pos, reason="CLOSED_TP")
                return

        if should_stop_loss(roi, pos.avg_fills, settings.max_averages, settings.sl_roi_pct):
            self._exit_position(db, client, session, pos, reason="CLOSED_SL")
            return

        pos.updated_at = utcnow()

    def _exit_position(
        self,
        db: Session,
        client: BybitClient,
        session: TradingSession,
        pos: PositionRecord,
        *,
        reason: str,
    ) -> None:
        mark = client.get_mark_price(pos.symbol)
        client.cancel_all(pos.symbol)
        self._cancel_local_orders(db, pos)
        client.close_position_market(pos.symbol)
        pos.last_exit_price = mark
        pos.status = reason
        pos.updated_at = utcnow()
        if reason == "CLOSED_TP":
            pos.status = "WAITING_REENTRY"
            pos.reentry_armed = True
            # Keep last_exit and side for re-entry; mark logically closed on exchange
            self._log(
                "INFO",
                "tp",
                f"Take-profit exit {pos.symbol} peak={pos.peak_roi:.2f}% roi={pos.current_roi:.2f}%",
                pos.symbol,
            )
        else:
            pos.reentry_armed = False
            self._log(
                "INFO",
                "sl",
                f"Stop-loss exit {pos.symbol} roi={pos.current_roi:.2f}% avg_fills={pos.avg_fills}",
                pos.symbol,
            )
        db.add(
            OrderRecord(
                session_id=session.id,
                position_id=pos.id,
                symbol=pos.symbol,
                side="Sell" if pos.side == "Buy" else "Buy",
                order_type="Market",
                purpose="exit",
                qty=pos.qty,
                price=mark,
                status="Filled",
            )
        )
        db.commit()

    def _evaluate_reentry(
        self,
        db: Session,
        client: BybitClient,
        settings: StrategySettings,
        session: TradingSession,
        pos: PositionRecord,
        now: datetime,
        ends_kst: datetime,
    ) -> None:
        if not pos.reentry_armed or pos.last_exit_price is None:
            return
        if not is_reentry_allowed(now, ends_kst, settings.reentry_cutoff_hours):
            pos.status = "CLOSED_TP"
            pos.reentry_armed = False
            pos.updated_at = utcnow()
            self._log("INFO", "reentry", f"Reentry window closed for {pos.symbol}", pos.symbol)
            return
        mark = client.get_mark_price(pos.symbol)
        if should_reenter(pos.side, mark, pos.last_exit_price, settings.reentry_pct):
            side = pos.side
            symbol = pos.symbol
            pos.reentry_armed = False
            pos.status = "CLOSED_TP"
            pos.updated_at = utcnow()
            db.commit()
            try:
                new_pos = self._enter_position(
                    db, client, settings, session, symbol, side, purpose="reentry"
                )
                self._log(
                    "INFO",
                    "reentry",
                    f"Re-entered {side} {symbol} from exit={pos.last_exit_price} mark={mark}",
                    symbol,
                    {"new_position_id": new_pos.id},
                )
            except Exception as exc:  # noqa: BLE001
                self._log("ERROR", "reentry", f"Reentry failed {symbol}: {exc}", symbol)

    def _log(
        self,
        level: str,
        category: str,
        message: str,
        symbol: str | None = None,
        payload: dict | None = None,
    ) -> None:
        import json

        logger.log(getattr(logging, level, logging.INFO), "[%s] %s", category, message)
        db = SessionLocal()
        try:
            db.add(
                TradeLog(
                    level=level,
                    category=category,
                    message=message,
                    symbol=symbol,
                    payload_json=json.dumps(payload or {}),
                )
            )
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
        finally:
            db.close()


# Singleton used by API
bot = TradingBot()
