"""Proceso principal 24/7: datos de mercado, grabadora, estrategias en papel y panel."""

from __future__ import annotations

import asyncio
import logging
import signal
import time
from datetime import datetime, timedelta, timezone

from .config import Settings
from .dashboard import build_state, write_state
from .feed import run_rest, run_ws
from .ledger import Ledger
from .market import MarketState
from .notify import Notifier
from .okx import OkxError, OkxRest
from .recorder import MarketRecorder
from .strategies.night_hour import NightHourStrategy
from .strategies.trend import TrendStrategy

log = logging.getLogger("edge_lab")

FUNDING_INSTS = ("BTC-USDT-SWAP", "ETH-USDT-SWAP", "SOL-USDT-SWAP")
TREND_RUN_UTC = (0, 15)  # 00:15 UTC, con la vela diaria ya cerrada


def seconds_until(hour: int, minute: int, now: float) -> float:
    d = datetime.fromtimestamp(now, timezone.utc)
    target = d.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= d:
        target += timedelta(days=1)
    return (target - d).total_seconds()


class App:
    def __init__(self, settings: Settings):
        self.s = settings
        self.started = time.time()
        self.market = MarketState()
        self.ledger = Ledger(settings.data_dir / "ledger.sqlite")
        self.rest = OkxRest()
        self.notifier = Notifier(settings.telegram_token, settings.telegram_chat_id)
        self.recorder = MarketRecorder(
            self.market, settings.data_dir / "market", settings.night_instruments, settings.retention_days
        )
        self.night = NightHourStrategy(
            self.ledger, self.market, settings.night_instruments, settings.paper_capital,
            settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier,
        )
        self.trend = TrendStrategy(
            self.ledger, self.rest, settings.trend_universe, settings.paper_capital, settings.spot_fee,
            notify=self.notifier,
        )
        self.strategies = {"night_hour": self.night, "trend": self.trend}

    # --- bucles ----------------------------------------------------------
    async def feed_loop(self) -> None:
        if self.s.feed_mode == "rest":
            await run_rest(self.market, self.rest, self.s.night_instruments, FUNDING_INSTS)
        else:
            await run_ws(self.market, self.s.night_instruments, FUNDING_INSTS)

    async def second_loop(self) -> None:
        n = 0
        while True:
            now = time.time()
            try:
                self.recorder.sample_quotes(now)
                self.night.tick(now)
                if n % 5 == 0:
                    self.recorder.flush(now)
                if n % 300 == 0:
                    self.snapshot_equity(now)
            except Exception:  # noqa: BLE001 — un fallo no debe parar el laboratorio
                log.exception("error en el bucle de 1 s")
            n += 1
            await asyncio.sleep(max(0.0, 1.0 - (time.time() - now)))

    def snapshot_equity(self, now: float) -> None:
        for name, strat in self.strategies.items():
            prices = strat.prices()
            if strat.account.positions and not prices:
                continue
            self.ledger.record_equity(
                name, now, strat.account.equity(prices), strat.account.cash, strat.account.exposure(prices)
            )

    async def trend_loop(self) -> None:
        if self.ledger.kv_get("trend.last_run") is None:
            await self._run_trend(force=True)
        while True:
            await asyncio.sleep(seconds_until(*TREND_RUN_UTC, time.time()))
            await self._run_trend()

    async def _run_trend(self, force: bool = False) -> None:
        for attempt in range(5):
            try:
                snap = await self.trend.run_daily(force=force)
                log.info("tendencia: %s", snap)
                return
            except (OkxError, KeyError, ValueError) as e:
                log.warning("tendencia: intento %d fallido: %s", attempt + 1, e)
                await asyncio.sleep(60)
        self.ledger.event("error", "trend", "no se pudo ejecutar el cálculo diario")
        self.notifier("⚠️ tendencia: no se pudo ejecutar el cálculo diario")

    async def trend_prices_loop(self) -> None:
        """Refresca cada 10 min el precio de lo que tiene la cartera de tendencia (para su equity)."""
        while True:
            await asyncio.sleep(600)
            try:
                for inst in list(self.trend.account.positions):
                    q = await self.rest.quote(inst)
                    self.trend.last_prices[inst] = q.mid
            except OkxError as e:
                log.warning("precios de tendencia: %s", e)

    async def dashboard_loop(self) -> None:
        path = self.s.public_dir / "state.json"
        while True:
            try:
                write_state(path, build_state(self.ledger, self.market, self.recorder, self.strategies,
                                              self.s.feed_mode, self.started))
            except Exception:  # noqa: BLE001
                log.exception("error generando el panel")
            await asyncio.sleep(15)

    async def maintenance_loop(self) -> None:
        while True:
            removed = self.recorder.purge_old()
            if removed:
                log.info("retención: borrados %s", removed)
            age = time.time() - self.market.last_message_ts if self.market.last_message_ts else None
            if age is not None and age > 300:
                msg = f"sin datos de mercado desde hace {age / 60:.0f} min"
                self.ledger.event("error", "feed", msg)
                self.notifier(f"⚠️ {msg}")
            await asyncio.sleep(3600)

    async def run(self, duration: float | None = None) -> None:
        self.ledger.event("info", "app", f"laboratorio iniciado (datos: {self.s.feed_mode})")
        self.notifier("🧪 edge-lab iniciado")
        tasks = [
            asyncio.create_task(c())
            for c in (self.feed_loop, self.second_loop, self.trend_loop, self.trend_prices_loop,
                      self.dashboard_loop, self.maintenance_loop, self.notifier.run)
        ]
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            try:
                loop.add_signal_handler(sig, stop.set)
            except NotImplementedError:
                pass
        if duration:
            loop.call_later(duration, stop.set)
        await stop.wait()
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self.recorder.close()
        write_state(self.s.public_dir / "state.json",
                    build_state(self.ledger, self.market, self.recorder, self.strategies, self.s.feed_mode, self.started))
        await self.rest.close()
        self.ledger.close()
        log.info("laboratorio detenido")
