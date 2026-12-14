"""Proceso principal 24/7: datos de mercado, grabadora, estrategias en papel y panel."""

from __future__ import annotations

import asyncio
import logging
import signal
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from .config import Settings
from .dashboard import build_state, write_state
from .feed import run_rest, run_ws
from .ledger import Ledger
from .market import MarketState
from .notify import Notifier
from .okx import OkxError, OkxRest
from .recorder import MarketRecorder
from .summary import build_summary, next_run
from . import venues
from .strategies.arbitrage import ArbitrageMonitor
from .strategies.breakout import BreakoutStrategy
from .strategies.grid import GridStrategy
from .chain import ChainError, UniV3PoolReader
from .strategies.liquidity import VARIANTS, LiquidityStrategy
from .strategies.market_maker import MarketMakerStrategy
from .strategies.market_maker_v2 import MarketMakerV2, SpreadScanner
from .strategies.overnight import OvernightStrategy
from .yahoo import YahooClient
from .strategies.night_hour import NightHourStrategy
from .strategies.trend import TrendStrategy

log = logging.getLogger("edge_lab")

FUNDING_INSTS = ("BTC-USDT-SWAP", "ETH-USDT-SWAP", "SOL-USDT-SWAP")
BREAKOUT_PLAN_UTC = (0, 1)  # 00:01 UTC, con la vela de ayer ya cerrada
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
        external = tuple(f"KRAKEN:{p}" for p in settings.arb_pairs) + tuple(
            f"BITVAVO:{p}" for p in settings.arb_pairs if p.endswith("-EUR"))
        self.recorder = MarketRecorder(
            self.market, settings.data_dir / "market", settings.live_instruments + external, settings.retention_days
        )
        self.funding_insts = tuple(dict.fromkeys(FUNDING_INSTS + tuple(
            i for i in settings.live_instruments if i.endswith("-SWAP"))))  # el contado no tiene funding
        self.night = NightHourStrategy(
            self.ledger, self.market, settings.night_instruments, settings.paper_capital,
            settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier,
        )
        self.trend = TrendStrategy(
            self.ledger, self.rest, settings.trend_universe, settings.paper_capital, settings.spot_fee,
            notify=self.notifier,
        )
        self.breakout = BreakoutStrategy(
            self.ledger, self.market, settings.breakout_instruments, settings.paper_capital,
            settings.perp_taker_fee, notify=self.notifier,
        )
        self.mm = MarketMakerStrategy(
            self.ledger, self.market, settings.mm_instruments, settings.paper_capital,
            settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier,
        )
        self.scanner = SpreadScanner(self.ledger)
        self.mm2 = MarketMakerV2(
            self.ledger, self.market, self.scanner, settings.paper_capital,
            settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier,
        )
        self.yahoo = YahooClient()
        self.overnight = OvernightStrategy(self.ledger, self.yahoo, settings.paper_capital, notify=self.notifier)
        self.pool = UniV3PoolReader(settings.lp_rpc_url, settings.lp_pool)
        self.lps = [
            LiquidityStrategy(self.ledger, self.market, settings.paper_capital,
                              replace(cfg, gas_usd=settings.lp_gas_usd), settings.perp_taker_fee, notify=self.notifier)
            for cfg in VARIANTS
        ]
        self.grid = GridStrategy(self.ledger, self.market, settings.paper_capital, settings.spot_maker_fee,
                                 settings.spot_fee, notify=self.notifier)
        eur = tuple(p for p in settings.arb_pairs if p.endswith("-EUR"))
        self.kraken_pairs = settings.arb_pairs
        self.bitvavo_markets = eur  # Bitvavo solo cotiza en euros
        self.arb = ArbitrageMonitor(
            self.ledger, self.market,
            {p: ("OKX", "KRAKEN", "BITVAVO") if p in eur else ("OKX", "KRAKEN") for p in settings.arb_pairs},
            {"OKX": settings.spot_fee, "KRAKEN": settings.kraken_taker_fee, "BITVAVO": settings.bitvavo_taker_fee},
            settings.paper_capital, notify=self.notifier,
        )
        self.strategies = {"night_hour": self.night, "trend": self.trend, "breakout": self.breakout,
                           "market_maker": self.mm, "market_maker_v2": self.mm2, **{lp.name: lp for lp in self.lps}, "grid": self.grid,
                           "arbitrage": self.arb, "overnight": self.overnight}
        self.ticking = (self.night, self.breakout, self.mm, self.mm2, self.grid, self.arb)

    # --- bucles ----------------------------------------------------------
    async def feed_loop(self) -> None:
        if self.s.feed_mode == "rest":
            await run_rest(self.market, self.rest, self.s.live_instruments, self.funding_insts, extra=self.mm2.wanted)
        else:
            await run_ws(self.market, self.s.live_instruments, self.funding_insts, extra=self.mm2.wanted)

    async def overnight_loop(self) -> None:
        """Deriva nocturna (CME): cada 5 min mira si ya se publicó la vela del cierre o de la apertura de NY."""
        while True:
            try:
                await self.overnight.step(time.time())
            except Exception:  # noqa: BLE001
                log.exception("error en la deriva nocturna")
            await asyncio.sleep(300)

    async def scanner_loop(self) -> None:
        """Cada minuto: qué perpetuos cumplen la regla de la v2 (spread ≥ 0,12 % y volumen ≥ 5 M$)."""
        last = None
        while True:
            try:
                sel = await self.scanner.scan(self.rest, time.time())
                if sel != last:
                    log.info("[market_maker_v2] escáner: %s", ", ".join(sel) if sel else "ninguna moneda cumple la regla")
                    last = sel
            except Exception:  # noqa: BLE001
                log.exception("error en el escáner de spreads")
            await asyncio.sleep(60)

    async def second_loop(self) -> None:
        n = 0
        while True:
            now = time.time()
            try:
                self.recorder.sample_quotes(now)
                for strat in self.ticking:
                    try:
                        strat.tick(now)
                    except Exception:  # noqa: BLE001 — el fallo de una estrategia no para las demás
                        log.exception("error en %s", type(strat).__name__)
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
            if any(inst not in prices for inst in strat.account.positions):
                continue  # falta algún precio: mejor no guardar un punto de equity falso
            equity = strat.total_equity() if hasattr(strat, "total_equity") else strat.account.equity(prices)
            self.ledger.record_equity(name, now, equity, strat.account.cash, strat.account.exposure(prices))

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

    async def breakout_loop(self) -> None:
        """Prepara el nivel de entrada de cada día (y al arrancar, si falta el de hoy)."""
        while True:
            now = time.time()
            if self.breakout.needs_plan(now):
                try:
                    await self.breakout.prepare_day(self.rest, now)
                except (OkxError, KeyError, ValueError) as e:
                    log.warning("ruptura: no se pudo preparar el día: %s", e)
                if self.breakout.needs_plan(time.time()):
                    await asyncio.sleep(60)
                    continue
            await asyncio.sleep(seconds_until(*BREAKOUT_PLAN_UTC, time.time()))

    async def venues_loop(self) -> None:
        """Precios de Kraken y Bitvavo (arbitraje)."""
        if self.s.feed_mode == "rest":
            await venues.run_rest(self.market, self.kraken_pairs, self.bitvavo_markets)
        else:
            await asyncio.gather(venues.run_kraken_ws(self.market, self.kraken_pairs),
                                 venues.run_bitvavo_ws(self.market, self.bitvavo_markets))

    async def pool_loop(self) -> None:
        """Lee el fondo de Uniswap cada 30 s y actualiza las posiciones de liquidez simuladas."""
        failing_since = None
        while True:
            try:
                ps = await self.pool.read()
                failing_since = None
                for lp in self.lps:
                    try:
                        lp.on_pool(ps, time.time())
                    except Exception:  # noqa: BLE001
                        log.exception("error en %s", lp.name)
            except ChainError as e:
                log.warning("fondo de liquidez: %s", e)
                if failing_since is None:
                    failing_since = time.time()
                elif time.time() - failing_since > 600:
                    self.ledger.event("error", "liquidez", f"sin datos del fondo desde hace 10 min: {e}")
                    failing_since = time.time()
            await asyncio.sleep(30)

    async def contract_values_loop(self) -> None:
        """Tamaño de contrato de los perpetuos (lo necesita el modelo de cola del market making)."""
        while True:
            try:
                ct = await self.rest.contract_values()
                self.mm.ct_val = {i: ct[i] for i in self.s.mm_instruments if i in ct}
                await asyncio.sleep(86400)
            except OkxError as e:
                log.warning("tamaños de contrato: %s", e)
                await asyncio.sleep(300)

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

    async def summary_loop(self) -> None:
        """Resumen diario por Telegram (y el semanal, el día elegido), a la hora local configurada."""
        from datetime import datetime
        from zoneinfo import ZoneInfo

        while True:
            at = next_run(time.time(), self.s.summary_hour, self.s.timezone)
            await asyncio.sleep(max(1.0, at - time.time()))
            now = time.time()
            day = datetime.fromtimestamp(now, ZoneInfo(self.s.timezone))
            if self.ledger.kv_get("summary.last_day") == day.strftime("%Y-%m-%d"):
                continue  # ya enviado (p. ej. tras reiniciar)
            try:
                state = build_state(self.ledger, self.market, self.recorder, self.strategies, self.s.feed_mode,
                                    self.started)
                self.notifier(build_summary(state, self.ledger, now, tz=self.s.timezone))
                if day.weekday() == self.s.weekly_day:
                    self.notifier(build_summary(state, self.ledger, now, weekly=True, tz=self.s.timezone))
                self.ledger.kv_set("summary.last_day", day.strftime("%Y-%m-%d"))
            except Exception:  # noqa: BLE001
                log.exception("error generando el resumen")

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
                      self.breakout_loop, self.contract_values_loop, self.scanner_loop, self.overnight_loop, self.pool_loop,
                      self.venues_loop,
                      self.dashboard_loop, self.maintenance_loop, self.summary_loop, self.notifier.run)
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
        await self.yahoo.close()
        await self.pool.close()
        self.ledger.close()
        log.info("laboratorio detenido")
