"""Bybit V5 USDT perpetual client with testnet default and dry-run mode."""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.core.config import get_settings
from app.services.roi import InstrumentFilters, normalize_price, normalize_qty

logger = logging.getLogger(__name__)


@dataclass
class SimulatedPosition:
    symbol: str
    side: str
    size: float
    entry_price: float
    leverage: int = 5
    unrealised_pnl: float = 0.0
    position_margin: float = 0.0


@dataclass
class BybitClient:
    api_key: str = ""
    api_secret: str = ""
    testnet: bool = True
    dry_run: bool = True
    _session: Any = field(default=None, init=False, repr=False)
    _sim_positions: dict[str, SimulatedPosition] = field(default_factory=dict, init=False)
    _sim_orders: dict[str, dict[str, Any]] = field(default_factory=dict, init=False)
    _sim_marks: dict[str, float] = field(default_factory=dict, init=False)
    _instrument_cache: dict[str, InstrumentFilters] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        settings = get_settings()
        if not self.api_key:
            self.api_key = settings.bybit_api_key
        if not self.api_secret:
            self.api_secret = settings.bybit_api_secret
        if self.dry_run is True and settings.dry_run is False and self.api_key:
            # Respect explicit constructor; env only used as default when constructing fresh
            pass
        self._connect()

    def _connect(self) -> None:
        if self.dry_run:
            logger.info("BybitClient dry_run=True — orders simulated locally")
            return
        if not self.api_key or not self.api_secret:
            logger.warning("Missing Bybit API credentials; forcing dry_run")
            self.dry_run = True
            return
        try:
            from pybit.unified_trading import HTTP

            self._session = HTTP(
                testnet=self.testnet,
                api_key=self.api_key,
                api_secret=self.api_secret,
            )
            logger.info("Connected to Bybit (%s)", "testnet" if self.testnet else "mainnet")
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to init Bybit session: %s — falling back to dry_run", exc)
            self.dry_run = True
            self._session = None

    def reconfigure(
        self,
        *,
        api_key: str | None = None,
        api_secret: str | None = None,
        testnet: bool | None = None,
        dry_run: bool | None = None,
    ) -> None:
        if api_key is not None:
            self.api_key = api_key
        if api_secret is not None:
            self.api_secret = api_secret
        if testnet is not None:
            self.testnet = testnet
        if dry_run is not None:
            self.dry_run = dry_run
        self._connect()

    # ---- market data ----

    def set_sim_mark(self, symbol: str, price: float) -> None:
        self._sim_marks[symbol] = price
        pos = self._sim_positions.get(symbol)
        if pos and pos.size > 0 and pos.position_margin > 0:
            direction = 1 if pos.side == "Buy" else -1
            pos.unrealised_pnl = (price - pos.entry_price) * pos.size * direction

    def get_mark_price(self, symbol: str) -> float:
        if self.dry_run:
            if symbol in self._sim_marks:
                return self._sim_marks[symbol]
            defaults = {
                "ETHUSDT": 3500.0,
                "XRPUSDT": 0.6,
                "SOLUSDT": 150.0,
                "DOGEUSDT": 0.15,
            }
            return defaults.get(symbol, 100.0)
        resp = self._session.get_tickers(category="linear", symbol=symbol)
        return float(resp["result"]["list"][0]["markPrice"])

    def get_instrument_filters(self, symbol: str) -> InstrumentFilters:
        if symbol in self._instrument_cache:
            return self._instrument_cache[symbol]
        if self.dry_run:
            # Relaxed filters for local simulation; live mode uses exchange filters.
            if "ETH" in symbol or "SOL" in symbol:
                filters = InstrumentFilters(
                    qty_step=0.001, min_qty=0.001, min_notional=1.0, tick_size=0.01
                )
            elif "XRP" in symbol or "DOGE" in symbol:
                filters = InstrumentFilters(
                    qty_step=1.0, min_qty=1.0, min_notional=1.0, tick_size=0.0001
                )
            else:
                filters = InstrumentFilters(
                    qty_step=0.001, min_qty=0.001, min_notional=1.0, tick_size=0.01
                )
            self._instrument_cache[symbol] = filters
            return filters
        resp = self._session.get_instruments_info(category="linear", symbol=symbol)
        lot = resp["result"]["list"][0]["lotSizeFilter"]
        price = resp["result"]["list"][0]["priceFilter"]
        filters = InstrumentFilters(
            qty_step=float(lot["qtyStep"]),
            min_qty=float(lot["minOrderQty"]),
            min_notional=float(lot.get("minNotionalValue", 5)),
            tick_size=float(price["tickSize"]),
        )
        self._instrument_cache[symbol] = filters
        return filters

    # ---- account / position ----

    def set_leverage(self, symbol: str, leverage: int) -> None:
        if self.dry_run:
            logger.info("[dry] set_leverage %s -> %s", symbol, leverage)
            return
        try:
            self._session.set_leverage(
                category="linear",
                symbol=symbol,
                buyLeverage=str(leverage),
                sellLeverage=str(leverage),
            )
        except Exception as exc:  # noqa: BLE001
            # Bybit returns error if leverage already set
            if "110043" not in str(exc) and "leverage not modified" not in str(exc).lower():
                logger.warning("set_leverage %s: %s", symbol, exc)

    def set_margin_mode(self, symbol: str, mode: str) -> None:
        if self.dry_run:
            logger.info("[dry] set_margin_mode %s -> %s", symbol, mode)
            return
        trade_mode = 1 if mode.lower() == "isolated" else 0
        try:
            self._session.switch_margin_mode(
                category="linear",
                symbol=symbol,
                tradeMode=trade_mode,
                buyLeverage="5",
                sellLeverage="5",
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("set_margin_mode %s: %s", symbol, exc)

    def get_position(self, symbol: str) -> dict[str, Any] | None:
        if self.dry_run:
            pos = self._sim_positions.get(symbol)
            if not pos or pos.size <= 0:
                return None
            return {
                "symbol": pos.symbol,
                "side": pos.side,
                "size": pos.size,
                "avgPrice": pos.entry_price,
                "unrealisedPnl": pos.unrealised_pnl,
                "positionIM": pos.position_margin,
                "leverage": pos.leverage,
            }
        resp = self._session.get_positions(category="linear", symbol=symbol)
        for item in resp["result"]["list"]:
            if float(item.get("size") or 0) > 0:
                return {
                    "symbol": item["symbol"],
                    "side": item["side"],
                    "size": float(item["size"]),
                    "avgPrice": float(item["avgPrice"] or 0),
                    "unrealisedPnl": float(item.get("unrealisedPnl") or 0),
                    "positionIM": float(item.get("positionIM") or item.get("positionBalance") or 0),
                    "leverage": int(float(item.get("leverage") or 1)),
                }
        return None

    def get_wallet_balance_usdt(self) -> float:
        if self.dry_run:
            return 10_000.0
        resp = self._session.get_wallet_balance(accountType="UNIFIED")
        for coin in resp["result"]["list"][0]["coin"]:
            if coin["coin"] == "USDT":
                return float(coin.get("walletBalance") or 0)
        return 0.0

    # ---- orders ----

    def _client_id(self, prefix: str = "ab") -> str:
        return f"{prefix}_{uuid.uuid4().hex[:16]}"

    def place_market_order(
        self,
        symbol: str,
        side: str,
        qty: float,
        *,
        reduce_only: bool = False,
        purpose: str = "entry",
        client_order_id: str | None = None,
    ) -> dict[str, Any]:
        filters = self.get_instrument_filters(symbol)
        mark = self.get_mark_price(symbol)
        qty = normalize_qty(qty, mark, filters)
        if qty <= 0:
            raise ValueError(f"Qty too small for {symbol} at mark={mark}")
        coid = client_order_id or self._client_id(purpose[:4])
        if self.dry_run:
            return self._sim_market(symbol, side, qty, reduce_only, coid, mark)
        resp = self._session.place_order(
            category="linear",
            symbol=symbol,
            side=side,
            orderType="Market",
            qty=str(qty),
            reduceOnly=reduce_only,
            orderLinkId=coid,
        )
        return {
            "orderId": resp["result"]["orderId"],
            "clientOrderId": coid,
            "symbol": symbol,
            "side": side,
            "qty": qty,
            "price": mark,
            "status": "Filled",
            "reduceOnly": reduce_only,
        }

    def place_limit_order(
        self,
        symbol: str,
        side: str,
        qty: float,
        price: float,
        *,
        purpose: str = "average",
        client_order_id: str | None = None,
    ) -> dict[str, Any]:
        filters = self.get_instrument_filters(symbol)
        mark = self.get_mark_price(symbol)
        qty = normalize_qty(qty, mark if mark > 0 else price, filters)
        price = normalize_price(price, filters)
        if qty <= 0:
            raise ValueError(f"Limit qty too small for {symbol}")
        coid = client_order_id or self._client_id(purpose[:4])
        if self.dry_run:
            order = {
                "orderId": f"sim_{uuid.uuid4().hex[:12]}",
                "clientOrderId": coid,
                "symbol": symbol,
                "side": side,
                "qty": qty,
                "price": price,
                "status": "New",
                "orderType": "Limit",
                "purpose": purpose,
            }
            self._sim_orders[order["orderId"]] = order
            logger.info("[dry] limit %s %s qty=%s @ %s", side, symbol, qty, price)
            return order
        resp = self._session.place_order(
            category="linear",
            symbol=symbol,
            side=side,
            orderType="Limit",
            qty=str(qty),
            price=str(price),
            orderLinkId=coid,
            timeInForce="GTC",
        )
        return {
            "orderId": resp["result"]["orderId"],
            "clientOrderId": coid,
            "symbol": symbol,
            "side": side,
            "qty": qty,
            "price": price,
            "status": "New",
            "orderType": "Limit",
        }

    def cancel_order(self, symbol: str, order_id: str) -> None:
        if self.dry_run:
            if order_id in self._sim_orders:
                self._sim_orders[order_id]["status"] = "Cancelled"
            return
        self._session.cancel_order(category="linear", symbol=symbol, orderId=order_id)

    def cancel_all(self, symbol: str) -> None:
        if self.dry_run:
            for oid, order in list(self._sim_orders.items()):
                if order["symbol"] == symbol and order["status"] == "New":
                    order["status"] = "Cancelled"
            return
        self._session.cancel_all_orders(category="linear", symbol=symbol)

    def close_position_market(self, symbol: str) -> dict[str, Any] | None:
        pos = self.get_position(symbol)
        if not pos:
            return None
        close_side = "Sell" if pos["side"] == "Buy" else "Buy"
        return self.place_market_order(
            symbol, close_side, pos["size"], reduce_only=True, purpose="exit"
        )

    def open_orders(self, symbol: str | None = None) -> list[dict[str, Any]]:
        if self.dry_run:
            orders = [o for o in self._sim_orders.values() if o["status"] == "New"]
            if symbol:
                orders = [o for o in orders if o["symbol"] == symbol]
            return orders
        kwargs: dict[str, Any] = {"category": "linear"}
        if symbol:
            kwargs["symbol"] = symbol
        resp = self._session.get_open_orders(**kwargs)
        return resp["result"]["list"]

    def process_sim_limit_fills(self) -> list[dict[str, Any]]:
        """Fill simulated limit orders that are crossed by mark price."""
        filled: list[dict[str, Any]] = []
        for order in list(self._sim_orders.values()):
            if order["status"] != "New":
                continue
            mark = self.get_mark_price(order["symbol"])
            side = order["side"]
            price = order["price"]
            crossed = (side == "Buy" and mark <= price) or (side == "Sell" and mark >= price)
            if not crossed:
                continue
            order["status"] = "Filled"
            self._apply_sim_fill(order["symbol"], side, order["qty"], price)
            filled.append(order)
        return filled

    def _sim_market(
        self,
        symbol: str,
        side: str,
        qty: float,
        reduce_only: bool,
        coid: str,
        mark: float,
    ) -> dict[str, Any]:
        if reduce_only:
            pos = self._sim_positions.get(symbol)
            if pos:
                pos.size = max(0.0, pos.size - qty)
                if pos.size == 0:
                    self._sim_positions.pop(symbol, None)
        else:
            self._apply_sim_fill(symbol, side, qty, mark)
        logger.info("[dry] market %s %s qty=%s reduce=%s @ %s", side, symbol, qty, reduce_only, mark)
        return {
            "orderId": f"sim_{uuid.uuid4().hex[:12]}",
            "clientOrderId": coid,
            "symbol": symbol,
            "side": side,
            "qty": qty,
            "price": mark,
            "status": "Filled",
            "reduceOnly": reduce_only,
        }

    def _apply_sim_fill(self, symbol: str, side: str, qty: float, price: float) -> None:
        pos = self._sim_positions.get(symbol)
        if not pos or pos.size <= 0:
            margin = (qty * price) / 5.0
            self._sim_positions[symbol] = SimulatedPosition(
                symbol=symbol,
                side=side,
                size=qty,
                entry_price=price,
                leverage=5,
                position_margin=margin,
            )
            return
        if pos.side != side:
            # reducing / flipping simplified: reduce size
            pos.size = max(0.0, pos.size - qty)
            if pos.size == 0:
                self._sim_positions.pop(symbol, None)
            return
        total_cost = pos.entry_price * pos.size + price * qty
        pos.size += qty
        pos.entry_price = total_cost / pos.size
        pos.position_margin = (pos.size * pos.entry_price) / max(pos.leverage, 1)
