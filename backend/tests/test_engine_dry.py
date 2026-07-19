import os

# Ensure dry-run before app imports bind settings
os.environ.setdefault("DRY_RUN", "true")
os.environ.setdefault("DATABASE_URL", "sqlite:///./data/test_autobot.db")
os.environ.setdefault("JWT_SECRET", "test-secret")

from app.core.database import Base, SessionLocal, engine
from app.engine.bot import TradingBot
from app.models.entities import PositionRecord, StrategySettings, TradingSession


def setup_module(_module):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        db.add(
            StrategySettings(
                id=1,
                betting_amount_usdt=10_000,
                entry_size_pct=0.5,
                max_averages=3,
                tp_activate_roi_pct=20,
                tp_peak_drawdown_pct=50,
                sl_roi_pct=30,
                reentry_pct=2,
                bot_enabled=True,
                trading_mode="testnet",
            )
        )
        db.commit()
    finally:
        db.close()


def test_open_session_assigns_positions():
    bot = TradingBot()
    result = bot.open_session_now()
    assert "session_id" in result
    assert len(result["positions"]) == 4
    db = SessionLocal()
    try:
        longs = db.query(PositionRecord).filter(PositionRecord.side == "Buy").count()
        shorts = db.query(PositionRecord).filter(PositionRecord.side == "Sell").count()
        assert longs == 2
        assert shorts == 2
        session = db.query(TradingSession).filter(TradingSession.id == result["session_id"]).one()
        assert session.status == "OPEN"
    finally:
        db.close()
    bot.close_session_now()


def test_trailing_tp_and_reentry_flow():
    bot = TradingBot()
    # clean previous
    bot.close_session_now()
    db = SessionLocal()
    try:
        for row in db.query(TradingSession).all():
            row.status = "CLOSED"
        db.commit()
    finally:
        db.close()

    opened = bot.open_session_now()
    client = bot._client
    assert client is not None

    db = SessionLocal()
    try:
        pos = (
            db.query(PositionRecord)
            .filter(PositionRecord.session_id == opened["session_id"], PositionRecord.side == "Buy")
            .first()
        )
        assert pos is not None
        symbol = pos.symbol
        entry = pos.entry_price
    finally:
        db.close()

    # Drive ROI above 20% then down to trailing exit
    # ROI ~ pnl/margin; margin = notional/leverage
    live = client.get_position(symbol)
    assert live
    margin = live["positionIM"]
    # set mark so unrealised pnl / margin = 22%
    # long: pnl = (mark - entry) * size
    size = live["size"]
    mark_peak = entry + (0.22 * margin) / size
    client.set_sim_mark(symbol, mark_peak)
    bot.tick_once()

    db = SessionLocal()
    try:
        pos = db.query(PositionRecord).filter(PositionRecord.symbol == symbol).order_by(PositionRecord.id.desc()).first()
        assert pos.status == "TP_ARMED"
        assert pos.peak_roi >= 20
    finally:
        db.close()

    # Drop clearly through trailing threshold (~11% for peak 22 / dd 50)
    mark_exit = entry + (0.10 * margin) / size
    client.set_sim_mark(symbol, mark_exit)
    bot.tick_once()

    db = SessionLocal()
    try:
        pos = db.query(PositionRecord).filter(PositionRecord.id == pos.id).one()
        assert pos.status == "WAITING_REENTRY"
        assert pos.reentry_armed is True
        exit_price = pos.last_exit_price
    finally:
        db.close()

    # Reentry when price drops 2%
    client.set_sim_mark(symbol, exit_price * 0.97)
    bot.tick_once()

    db = SessionLocal()
    try:
        positions = (
            db.query(PositionRecord)
            .filter(PositionRecord.session_id == opened["session_id"], PositionRecord.symbol == symbol)
            .all()
        )
        statuses = {p.status for p in positions}
        assert "OPEN" in statuses or "TP_ARMED" in statuses
    finally:
        db.close()

    bot.close_session_now()
