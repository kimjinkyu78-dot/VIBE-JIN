from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.engine.bot import bot
from app.models.entities import StrategySettings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("autobot")


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if not db.query(StrategySettings).filter(StrategySettings.id == 1).first():
            db.add(StrategySettings(id=1))
            db.commit()
            logger.info("Initialized default strategy settings")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    settings = get_settings()
    db = SessionLocal()
    try:
        row = db.query(StrategySettings).filter(StrategySettings.id == 1).first()
        if row and row.bot_enabled:
            bot.start()
            logger.info("Restored bot from bot_enabled=true")
    finally:
        db.close()
    logger.info(
        "Autobot API ready (dry_run=%s, timezone=%s)",
        settings.dry_run,
        settings.timezone,
    )
    yield
    if bot.running:
        bot.stop()


app = FastAPI(title="Bybit Futures Autobot", version="1.0.0", lifespan=lifespan)
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router, prefix="/api")


@app.get("/")
def root() -> dict[str, str]:
    return {"service": "bybit-futures-autobot", "docs": "/docs"}
