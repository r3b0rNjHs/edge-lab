"""Proceso principal 24/7: datos de mercado, grabadora, estrategias en papel y panel."""

from __future__ import annotations

import asyncio
import functools
import logging
import signal
import time

import httpx
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import Settings
from .dashboard import build_state_iter, run_steps, write_state
from .feed import WS_EEA_URL, run_rest, run_ws
from .ledger import Ledger
from .market import MarketState
from .notify import Notifier
from .okx import OkxError, OkxRest
from .recorder import MarketRecorder
from .summary import build_summary, next_run
from .audit import summary_lines as audit_lines
from .lab_view import EVERY as LAB_EVERY, build_iter as lab_build_iter
from .brain.shadow import Shadow, summary_line as shadow_line
from .events import HL_MAKER, HL_TAKER
from . import hyperliquid as hl, korea, upbit_watch, venues
from .news import NewsRecorder
from .director import Director
from .strategies.arbitrage import ArbitrageMonitor
from .strategies.breakout import BreakoutStrategy
from .strategies.grid import GridStrategy
from .chain import ChainError, UniV3PoolReader
from .strategies.liquidity import VARIANTS, LiquidityStrategy
from .strategies.market_maker_v2 import KrakenScanner, LighterScanner, MarketMakerV16Kraken, MarketMakerV16Lighter, MarketMakerV16Spot, HLScanner, MarketMakerV12, MarketMakerV13, MarketMakerV14, MarketMakerV15, MarketMakerV16, MarketMakerV17, MarketMakerV18, MarketMakerV19, MarketMakerV20, MarketMakerV21, MarketMakerV22, MarketMakerV23, MarketMakerV24, CoinScanner, LowSpreadScanner, MarketMakerV13HL, MarketMakerV16HL, MarketMakerV16XPerp, SpotScanner, XPerpScanner, MarketMakerV2, MarketMakerV4, SpreadScanner
from .strategies.overnight import OvernightStrategy
from .strategies.rsi2 import Rsi2Strategy
from .strategies.funding_extreme import FundingExtremeStrategy
from .strategies.listing_binance import ListingBinanceStrategy
from .strategies.token_unlocks import TokenUnlocksStrategy
from .strategies.world_overnight import WorldOvernightStrategy
from .strategies.asia_overnight import AsiaOvernightStrategy
from .strategies.ibs import IbsStrategy
from .strategies.ibs_okx_spot import IbsSpSoxlStrategy
from .strategies.ibs_kraken import IbsKrIntelStrategy, IbsKrKoreaStrategy, IbsKrQqqStrategy, IbsKrSoxlStrategy, RevKrTeslaStrategy, VixKrSoxlStrategy
from .strategies.ibs_xperp import IbsXPerpSoxlStrategy, IbsXPerpStrategy, VixXPerpSoxlStrategy
from .strategies.btc_drop import BtcDropHunter, BtcDropHunter240
from .strategies.wick_hunter import WickHunter, WickHunterHL, WickHunterXPerp, WickHunterXPerpBrake, WickHunterXPerpEspejo, WickHunterXPerpHalf, WickHunterXPerpLadder, WickHunterXPerpLever, WickHunterLighter, WickHunterLighterLever
from .strategies.ibs_lighter import LIGHTER_IBS, LIGHTER_SYMBOLS, LighterExecution
from .lighter import LighterFeed
from .strategies.ibs_hl import VOL_TWINS, IbsHlBabaStrategy, IbsHlIntelStrategy, IbsHlSemisStrategy, IbsHlSoxlStrategy, VixHlLiteStrategy, VixHlSoxlStrategy, IbsHlKoreaStrategy, IbsHlStrategy, ReversalHlTeslaStrategy
from .execution import HlExecutor
from .execution_okx import OkxEuExecutor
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



def code_version() -> str:
    """Commit del código en marcha (para no contar los despliegues como reinicios)."""
    import subprocess
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[1], capture_output=True,
                              text=True, timeout=5).stdout.strip() or "?"
    except Exception:  # noqa: BLE001
        return "?"

class App:
    def __init__(self, settings: Settings):
        self.s = settings
        self.started = time.time()
        self.market = MarketState()
        self.ledger = Ledger(settings.data_dir / "ledger.sqlite")
        self.rest = OkxRest()
        # X-Perps de OKX Europe: su propio estado de mercado (libros y operaciones de eea) para el gemelo de la v10
        self.xp_market = MarketState()
        self.xp_rest = OkxRest(base_url="https://eea.okx.com")
        self.notifier = Notifier(settings.telegram_token, settings.telegram_chat_id)
        external = tuple(f"KRAKEN:{p}" for p in settings.arb_pairs) + tuple(
            f"BITVAVO:{p}" for p in settings.arb_pairs if p.endswith("-EUR"))
        self.hl_coins = settings.hl_live
        external += tuple(hl.PREFIX + c for c in self.hl_coins)
        from .leadlag import LeadLagRecorder

        # Binance frente a OKX al cuarto de segundo: fijas + monedas de las micro que tiene Binance (§145)
        self.leadlag = LeadLagRecorder(settings.data_dir, self.ledger, None, extra=self.dynamic_instruments)
        self.recorder = MarketRecorder(
            self.market, settings.data_dir / "market", settings.live_instruments + external, settings.retention_days,
            extra=self.dynamic_instruments,
        )
        self.recorder.add_extra(self.xp_market, self.eea_wanted)  # libro y operaciones de las X-Perps
        from .retired import RetiredWatch
        self.retired = RetiredWatch(self.ledger, lambda m: self.notifier(m))  # X-Perps: mejor precio y 5 niveles (§186)
        from .brain.engine import BrainEngine
        from .brain.memory import Memory

        self.brain = BrainEngine(Memory(settings.data_dir / "brain" / "memory.sqlite"),
                                 settings.data_dir / "news.sqlite", settings.data_dir / "ledger.sqlite",
                                 strategy=None, watch=self.dynamic_instruments,
                                 shadow=Shadow(settings.data_dir / "brain" / "models"))
        self.recorder.listeners.append(self.brain.on_rows)
        self.hl_radar: dict | None = None
        self.director = Director(self.ledger, settings.real_capital, notify=self.notifier)
        self.director_view: dict | None = None
        from .portfolio import PaperPortfolio
        self.portfolio = PaperPortfolio(self.ledger, notify=self.notifier)
        self.http = httpx.AsyncClient(timeout=20)
        self.leadlag.http = self.http
        self.news = NewsRecorder(settings.data_dir / "news.sqlite") if settings.news_enabled else None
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
        self.scanner = SpreadScanner(self.ledger)
        self.mm2 = MarketMakerV2(
            self.ledger, self.market, self.scanner, settings.paper_capital,
            settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier,
        )
        self.mm4 = MarketMakerV4(
            self.ledger, self.market, self.scanner, settings.paper_capital,
            settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier,
        )
        self.brain.strategy = self.scanner      # muestras en las monedas que tiene elegidas el escáner
        self.mm4.on_entry = self.brain.on_entry  # y lo que se veía en cada entrada real de la v4
        # v1, v3, v5-v11 y la adaptativa: archivadas el 28-12 (research/archivo/, docs/ciclo_de_vida.md)
        # la v10 en OKX Europe (v10_xp): archivada el 29-12 (decisión del usuario). Su escáner sigue: la grabadora graba sus X-Perps
        # y el perpetuo global de cada una (mm-precio-separado)
        self.xp_scanner = XPerpScanner(self.ledger)
        from .xperps import FEE_MAKER as XP_MAKER, FEE_TAKER as XP_TAKER
        self.mm16xp = MarketMakerV16XPerp(self.ledger, self.xp_market, self.xp_scanner, settings.paper_capital,
                                          XP_MAKER, XP_TAKER, notify=self.notifier)  # la v16 en X-Perps (29-12)
        from .strategies.market_maker_v2 import MarketMakerV16XPerpEspejo
        self.mm16xp_espejo = MarketMakerV16XPerpEspejo(self.ledger, self.xp_market, self.xp_scanner, settings.mm_real_capital or 50.0,
                                                       XP_MAKER, XP_TAKER)  # espejo del dinero real (1-1-2027), sin avisos: los da el real
        from .strategies.market_maker_v2 import MarketMakerV16XPerp6, ScannerTopN
        self.mm16xp6 = MarketMakerV16XPerp6(self.ledger, self.xp_market, ScannerTopN(self.xp_scanner, 6), settings.paper_capital,
                                            XP_MAKER, XP_TAKER)  # la v16_xp con 6 monedas (1-1-2027, mm-xp-6-monedas), sin avisos
        from .strategies.market_maker_v2 import MarketMakerV23XPerp
        self.mm23xp = MarketMakerV23XPerp(self.ledger, self.xp_market, self.xp_scanner, settings.paper_capital,
                                          XP_MAKER, XP_TAKER)  # la v23 en X-Perps (1-1-2027, mm-v23-xp), sin avisos
        # las tres gemelas de las flaquezas del real (2-1-2027, petición del usuario), en papel y sin avisos; BTC del mercado global
        from .strategies.market_maker_v2 import (BTC_INST, MarketMakerV16XPerpBTC, MarketMakerV16XPerpLado,
                                                 MarketMakerV16XPerpCorte, MarketMakerV16XPerpLibro, MarketMakerV16XPerpPropio)

        def _btc_mid() -> float | None:
            q = self.market.quote(BTC_INST, max_age=60)
            return q.mid if q is not None and q.bid > 0 and q.ask > q.bid else None
        self.mm16xp_lado = MarketMakerV16XPerpLado(self.ledger, self.xp_market, self.xp_scanner, settings.paper_capital,
                                                   XP_MAKER, XP_TAKER)
        self.mm16xp_btc = MarketMakerV16XPerpBTC(self.ledger, self.xp_market, self.xp_scanner, settings.paper_capital,
                                                 XP_MAKER, XP_TAKER, btc_source=_btc_mid)
        self.mm16xp_propio = MarketMakerV16XPerpPropio(self.ledger, self.xp_market, self.xp_scanner, settings.paper_capital,
                                                       XP_MAKER, XP_TAKER, btc_source=_btc_mid)
        self.mm16xp_corte = MarketMakerV16XPerpCorte(self.ledger, self.xp_market, self.xp_scanner, settings.paper_capital,
                                                     XP_MAKER, XP_TAKER)  # corte al minuto (2-1-2027, mm-xp-corte-minuto)
        self.mm16xp_libro = MarketMakerV16XPerpLibro(self.ledger, self.xp_market, self.xp_scanner, settings.paper_capital,
                                                     XP_MAKER, XP_TAKER)  # sin entrar con el libro en contra (2-1-2027, mm-entrada-libro)
        # la misma v16_xp con órdenes de verdad (30-12, edge_lab/mm_real.py): solo si EDGE_MM_REAL_MODE es demo o real
        self.mm16xp_real, self.mm_bridge = None, None
        mm_mode = settings.mm_real_mode
        creds = ((settings.okx_demo_key, settings.okx_demo_secret, settings.okx_demo_passphrase) if mm_mode == "demo" else
                 (settings.okx_api_key, settings.okx_api_secret, settings.okx_api_passphrase) if mm_mode == "real" else None)
        if creds and all(creds):
            from .mm_real import MarketMakerV16XPerpReal, OkxMMBridge
            from .mm_real import start_mode
            from .real_control import saved_capital
            start_mode(self.ledger, "market_maker_v16_xp_real", mm_mode, settings.mm_real_capital or settings.paper_capital)
            mm_cap = saved_capital(self.ledger, "micro", mm_mode) or settings.mm_real_capital or settings.paper_capital
            self.mm16xp_real = MarketMakerV16XPerpReal(self.ledger, self.xp_market, self.xp_scanner, mm_cap,
                                                       XP_MAKER, XP_TAKER, notify=self.notifier)
            self.mm_bridge = OkxMMBridge(
                self.mm16xp_real, mm_mode, *creds, settings.data_dir, max_usd=settings.mm_real_max_usd, notify=self.notifier,
                approved=self._real_allowed, share=settings.mm_real_share, max_loss_usd=settings.mm_real_max_loss)
            if mm_mode == "real":  # solo con la cuenta real: la de prueba restringe monedas que la real sí deja (comprobado el 1-1-2027)
                self.xp_scanner.excluded = self.mm_bridge.restricted  # el mismo dict: lo que se restrinja deja de elegirse
        elif mm_mode in ("demo", "real"):
            log.warning("EDGE_MM_REAL_MODE=%s sin su clave: la gemela de verdad no arranca", mm_mode)
        from .kraken import FEE_MAKER as KR_MAKER, FEE_TAKER as KR_TAKER, KrakenRest
        self.kr_market = MarketState()
        self.kr_rest = KrakenRest(self.http)
        self.kr_scanner = KrakenScanner(self.ledger)
        # la v10 de Kraken: archivada el 30-12 (parada en −20 %); en su lugar, la v16 (decisión del usuario)
        self.mm16kr = MarketMakerV16Kraken(self.ledger, self.kr_market, self.kr_scanner, settings.paper_capital,
                                           KR_MAKER, KR_TAKER, notify=self.notifier)
        # la v16 en Lighter (DEX, comisión 0; petición del usuario 31-12, §213): datos por el WebSocket de Lighter (lighter_feed)
        from .lighter import FEE_MAKER as LT_MAKER, FEE_TAKER as LT_TAKER
        self.lt_market = MarketState()
        self.lt_scanner = LighterScanner(self.ledger)
        self.mm16lt = MarketMakerV16Lighter(self.ledger, self.lt_market, self.lt_scanner, settings.paper_capital,
                                            LT_MAKER, LT_TAKER, notify=self.notifier)
        self.mm12 = MarketMakerV12(self.ledger, self.market, self.scanner, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        self.mm13 = MarketMakerV13(self.ledger, self.market, self.scanner, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        self.mm14 = MarketMakerV14(self.ledger, self.market, self.scanner, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        self.mm15 = MarketMakerV15(self.ledger, self.market, self.scanner, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        self.mm16 = MarketMakerV16(self.ledger, self.market, self.scanner, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        # el cerebro apunta también lo que se veía en cada entrada de la v16 (30-12: aprender qué entradas acaban aparcadas)
        self.mm16.on_entry = functools.partial(self.brain.on_entry, src="vivo_v16", strategy="market_maker_v16")
        self.mm17 = MarketMakerV17(self.ledger, self.market, self.scanner, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier,
                                   bn_source=lambda c: self.leadlag.bn.get(c))
        self.mm18 = MarketMakerV18(self.ledger, self.market, self.scanner, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        self.mm19 = MarketMakerV19(self.ledger, self.market, self.scanner, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        self.mm20 = MarketMakerV20(self.ledger, self.market, self.scanner, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        self.mm21 = MarketMakerV21(self.ledger, self.market, self.scanner, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        self.scanner22 = LowSpreadScanner(self.ledger)  # 10 pb; sigue al escáner principal (v22, 28-12)
        self.mm22 = MarketMakerV22(self.ledger, self.market, self.scanner22, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        self.mm23 = MarketMakerV23(self.ledger, self.market, self.scanner, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        self.scanner24 = CoinScanner(self.ledger)  # 10 pb y umbral por moneda; sigue al escáner principal (v24, 29-12)
        self.mm24 = MarketMakerV24(self.ledger, self.market, self.scanner24, settings.paper_capital,
                                   settings.perp_maker_fee, settings.perp_taker_fee, notify=self.notifier)
        self.hl_mm_market = MarketState()
        self.hl_mm_rest = hl.HLRest(self.http)
        self.hl_mm_scanner = HLScanner(self.ledger)
        self.mm13hl = MarketMakerV13HL(self.ledger, self.hl_mm_market, self.hl_mm_scanner, settings.paper_capital,
                                       HL_MAKER, HL_TAKER, notify=self.notifier)
        self.mm16hl = MarketMakerV16HL(self.ledger, self.hl_mm_market, self.hl_mm_scanner, settings.paper_capital,
                                       HL_MAKER, HL_TAKER, notify=self.notifier)
        self.spot_scanner = SpotScanner(self.ledger)
        # la v10 de contado: archivada el 30-12 (parada en −20 %); en su lugar, la v16 (decisión del usuario)
        self.mm16spot = MarketMakerV16Spot(self.ledger, self.xp_market, self.spot_scanner, settings.paper_capital,
                                           settings.spot_eea_maker_fee, settings.spot_eea_taker_fee,
                                           notify=self.notifier)
        self.yahoo = YahooClient()
        self.overnight = OvernightStrategy(self.ledger, self.yahoo, settings.paper_capital, notify=self.notifier)
        self.world = WorldOvernightStrategy(self.ledger, self.yahoo, settings.paper_capital, notify=self.notifier)
        self.rsi2 = Rsi2Strategy(self.ledger, self.yahoo, settings.paper_capital, notify=self.notifier)
        self.asia = AsiaOvernightStrategy(self.ledger, self.yahoo, settings.paper_capital, notify=self.notifier)
        self.ibs = IbsStrategy(self.ledger, self.yahoo, settings.paper_capital, notify=self.notifier)
        self.fext = FundingExtremeStrategy(self.ledger, self.http, settings.paper_capital, settings.perp_taker_fee,
                                           notify=self.notifier)
        self.listing = ListingBinanceStrategy(self.ledger, self.http, settings.paper_capital, settings.perp_taker_fee,
                                              notify=self.notifier)
        self.unlocks = TokenUnlocksStrategy(self.ledger, self.http, settings.paper_capital, settings.perp_taker_fee,
                                            notify=self.notifier)
        self.executor = HlExecutor(
            self.ledger, self.http, settings.data_dir, mode=settings.exec_mode, key=settings.hl_api_key,
            account=settings.hl_account, max_usd=settings.exec_max_usd, max_daily_loss=settings.exec_max_daily_loss,
            allowed=settings.exec_allowed, notify=self.notifier, capital=settings.real_capital,
            telegram=(settings.telegram_token, settings.telegram_chat_id))
        self.executor.on_command = self.watcher_command  # /deshacer del vigilante
        self.executor_okx = OkxEuExecutor(
            self.ledger, self.http, settings.data_dir, mode=settings.okx_exec_mode, key=settings.okx_api_key,
            secret=settings.okx_api_secret, passphrase=settings.okx_api_passphrase, max_usd=settings.exec_max_usd,
            max_daily_loss=settings.exec_max_daily_loss, allowed=settings.okx_exec_allowed, notify=self.notifier,
            capital=settings.real_capital)
        self.executor.others = [self.executor_okx]  # /estado de Telegram responde por los dos
        self.ibs_hl = IbsHlStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                    notify=self.notifier, executor=self.executor)
        self.ibs_hl_ewy = IbsHlKoreaStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                             notify=self.notifier, executor=self.executor)
        self.ibs_hl_intc = IbsHlIntelStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                              notify=self.notifier, executor=self.executor)
        self.ibs_hl_smh = IbsHlSemisStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                             notify=self.notifier, executor=self.executor)
        self.ibs_hl_soxl = IbsHlSoxlStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                 notify=self.notifier, executor=self.executor)
        self.ibs_hl_baba = IbsHlBabaStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                 notify=self.notifier, executor=self.executor)
        # vía regulada desde España (palanca 1d): su módulo de dinero real es el de OKX Europe
        self.ibs_xp_qqq = IbsXPerpStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                           notify=self.notifier, executor=self.executor_okx)
        self.ibs_xp_soxl = IbsXPerpSoxlStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                                notify=self.notifier, executor=self.executor_okx)
        self.vix_xp_soxl = VixXPerpSoxlStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                                notify=self.notifier, executor=self.executor_okx)
        self.vix_hl_soxl = VixHlSoxlStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                 notify=self.notifier, executor=self.executor)
        self.vix_hl_lite = VixHlLiteStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                 notify=self.notifier, executor=self.executor)
        self.rev_hl_tsla = ReversalHlTeslaStrategy(self.ledger, self.market, self.yahoo, self.http,
                                                   settings.paper_capital, notify=self.notifier, executor=self.executor)
        # vía regulada desde España en Kraken (palanca 4b, idea ibs-kraken): solo papel
        self.ibs_kr = [cls(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital, notify=self.notifier)
                       for cls in (IbsKrQqqStrategy, IbsKrKoreaStrategy, IbsKrIntelStrategy, IbsKrSoxlStrategy,
                                   VixKrSoxlStrategy, RevKrTeslaStrategy)]
        # contado de OKX Europe (MiCA), acciones tokenizadas (idea ibs-contado-okx, RESULTS §59): solo papel
        self.ibs_kr.append(IbsSpSoxlStrategy(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital,
                                             notify=self.notifier, fee=settings.spot_eea_taker_fee))
        # las 7 de acciones con el filtro de nervios (§200, decisión del usuario 31-12): solo papel, junto a las originales
        self.ibs_kr += [cls(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital, notify=self.notifier)
                        for cls in VOL_TWINS]
        # Lighter (DEX, comisión 0; RESULTS §213, petición del usuario 31-12): las de acciones y cazar mechas, solo papel.
        # Un solo WebSocket con los precios de sus mercados de acciones (el REST de Lighter admite 60 peticiones por minuto).
        self.lighter_feed = LighterFeed(self.http, LIGHTER_SYMBOLS, mm_state=self.lt_market, wanted=self.mm16lt.wanted)
        LighterExecution.feed = self.lighter_feed
        self.ibs_kr += [cls(self.ledger, self.market, self.yahoo, self.http, settings.paper_capital, notify=self.notifier)
                        for cls in LIGHTER_IBS]
        # cazar mechas (RESULTS §205-206, decisión del usuario 31-12): la misma regla en papel en tres sitios
        self.wicks = [cls(self.ledger, self.http, settings.paper_capital, notify=self.notifier)
                      for cls in (WickHunter, WickHunterXPerp, WickHunterXPerpHalf, WickHunterXPerpBrake, WickHunterXPerpLadder, WickHunterXPerpLever, WickHunterHL, WickHunterLighter, WickHunterLighterLever)]
        # caída de BTC: comprar las que caen de más (RESULTS §236, usuario 02-01-2027: «Ponerla en papel»); mismo bucle que cazar mechas
        self.wicks += [cls(self.ledger, self.http, settings.paper_capital, notify=self.notifier) for cls in (BtcDropHunter, BtcDropHunter240)]
        self.wick_espejo = WickHunterXPerpEspejo(self.ledger, self.http, settings.mechas_real_capital or 50.0)  # espejo del real, sin avisos
        self.wicks.append(self.wick_espejo)
        # cazar mechas con órdenes de verdad en X-Perps (31-12, edge_lab/wick_real.py): solo si EDGE_MECHAS_REAL_MODE es demo o real
        self.wick_real, self.wick_bridge = None, None
        wk_mode = settings.mechas_real_mode
        wk_creds = ((settings.okx_demo_key, settings.okx_demo_secret, settings.okx_demo_passphrase) if wk_mode == "demo" else
                    (settings.okx_api_key, settings.okx_api_secret, settings.okx_api_passphrase) if wk_mode == "real" else None)
        if wk_creds and all(wk_creds):
            from .wick_real import OkxWickBridge, WickHunterXPerpReal
            from .mm_real import start_mode
            start_mode(self.ledger, "cazar_mechas_xp_real", wk_mode, settings.mechas_real_capital or settings.paper_capital)
            self.wick_real = WickHunterXPerpReal(self.ledger, self.http, settings.mechas_real_capital or settings.paper_capital,
                                                 notify=self.notifier)
            self.wick_bridge = OkxWickBridge(
                self.wick_real, wk_mode, *wk_creds, settings.data_dir, max_usd=settings.mechas_real_max_usd, notify=self.notifier,
                approved=self._real_allowed, busy=self._mm_real_ids,
                share=settings.mechas_real_share, max_loss_usd=settings.mechas_real_max_loss)
            self.wicks.append(self.wick_real)
            if self.mm_bridge:
                self.mm_bridge.others = self._wick_real_ids
        elif wk_mode in ("demo", "real"):
            log.warning("EDGE_MECHAS_REAL_MODE=%s sin su clave: cazar mechas de verdad no arranca", wk_mode)
        # el mando del dinero real (1-1-2027, edge_lab/real_control.py): encender, pausar, parar, aportar… por comando, web y Telegram
        from .real_control import BOTS, Bot, Mando
        bots = {}
        if self.mm_bridge:
            bots["micro"] = Bot("micro", self.mm16xp_real, self.mm_bridge, self.mm16xp_espejo, BOTS["micro"][2], market=self.xp_market)
        if self.wick_bridge:
            bots["mechas"] = Bot("mechas", self.wick_real, self.wick_bridge, self.wick_espejo, BOTS["mechas"][2])
        self.mando = Mando(self.ledger, bots, notify=self.notifier, data_dir=settings.data_dir) if bots else None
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
                           "market_maker_v2": self.mm2, "market_maker_v4": self.mm4, "market_maker_v12": self.mm12, "market_maker_v13": self.mm13, "market_maker_v14": self.mm14, "market_maker_v15": self.mm15, "market_maker_v16": self.mm16, "market_maker_v17": self.mm17, "market_maker_v18": self.mm18, "market_maker_v19": self.mm19, "market_maker_v20": self.mm20, "market_maker_v21": self.mm21, "market_maker_v22": self.mm22, "market_maker_v23": self.mm23, "market_maker_v24": self.mm24, "market_maker_v13_hl": self.mm13hl, "market_maker_v16_hl": self.mm16hl, "market_maker_v16_xp": self.mm16xp, "market_maker_v16_xp_espejo": self.mm16xp_espejo, "market_maker_v16_xp6": self.mm16xp6, "market_maker_v23_xp": self.mm23xp, "market_maker_v16_xp_lado": self.mm16xp_lado, "market_maker_v16_xp_btc": self.mm16xp_btc, "market_maker_v16_xp_propio": self.mm16xp_propio, "market_maker_v16_xp_corte": self.mm16xp_corte, "market_maker_v16_xp_libro": self.mm16xp_libro, **({"market_maker_v16_xp_real": self.mm16xp_real} if self.mm16xp_real else {}), "market_maker_v16_spot": self.mm16spot, "market_maker_v16_kr": self.mm16kr, "market_maker_v16_lt": self.mm16lt, **{lp.name: lp for lp in self.lps}, "grid": self.grid,
                           "arbitrage": self.arb, "overnight": self.overnight,
                           "world_overnight": self.world, "rsi2": self.rsi2,
                           "asia_overnight": self.asia, "ibs": self.ibs, "ibs_hl": self.ibs_hl,
                           "ibs_hl_ewy": self.ibs_hl_ewy,
                           "ibs_hl_intc": self.ibs_hl_intc, "ibs_hl_smh": self.ibs_hl_smh, "ibs_hl_soxl": self.ibs_hl_soxl, "ibs_xp_qqq": self.ibs_xp_qqq, "ibs_xp_soxl": self.ibs_xp_soxl, "vix_xp_soxl": self.vix_xp_soxl, "ibs_hl_baba": self.ibs_hl_baba, "vix_hl_soxl": self.vix_hl_soxl, "vix_hl_lite": self.vix_hl_lite, "rev_hl_tsla": self.rev_hl_tsla, **{s.NAME: s for s in self.ibs_kr}, **{w.NAME: w for w in self.wicks},
                           "funding_extreme": self.fext, "listing_binance": self.listing,
                           "token_unlocks": self.unlocks}
        self.ticking = [self.night, self.breakout, self.mm2, self.mm4, self.mm12, self.mm13, self.mm14, self.mm15, self.mm16, self.mm17, self.mm18, self.mm19, self.mm20, self.mm21, self.mm22, self.mm23, self.mm24, self.mm13hl, self.mm16hl, self.mm16xp, self.mm16xp_espejo, self.mm16xp6, self.mm23xp, self.mm16xp_lado, self.mm16xp_btc, self.mm16xp_propio, self.mm16xp_corte, self.mm16xp_libro, self.mm16spot, self.mm16kr, self.mm16lt, self.grid, self.arb]
        if self.mm16xp_real:
            self.ticking.append(self.mm16xp_real)
        # genoma (docs/autonomia.md §4): variantes en papel que entran solas; el torneo las juzga cada noche
        self.genome: dict = self.ledger.kv_get("genome.variants", {}) or {}
        self.variants: dict = {}
        self.event_variants: list = []
        self.event_hub = None  # se crea al primer uso (solo si hay variantes de sucesos)
        for v in self.genome.values():
            self._add_variant(v)

    # --- genoma y torneo ---------------------------------------------------------------------------------------
    def _add_variant(self, v: dict) -> None:
        from .genome import build_strategy

        try:
            strat = build_strategy(v, self.ledger, self.market, self.scanner, self.s.paper_capital,
                                   self.s.perp_maker_fee, self.s.perp_taker_fee, notify=self.notifier)
        except Exception:  # noqa: BLE001 — una variante rota no para el laboratorio
            log.exception("genoma: no se pudo crear %s", v.get("id"))
            return
        if v.get("status") == "retirada" and not strat.halted:
            strat.halted = True  # retirada: no abre más operaciones y cierra lo que tenga
            self.ledger.kv_set(f"{strat.name}.halted", True)
        self.variants[v["id"]] = strat
        self.strategies[strat.name] = strat
        if v["familia"] == "sucesos":
            self.event_variants.append(strat)  # las mueve events_loop, no el bucle de segundos
        else:
            self.ticking.append(strat)

    def genome_step(self, text: str | None, now: float) -> list[str]:
        """Admite las variantes nuevas del genoma y, una vez al día, pasa el torneo. Devuelve los avisos."""
        from .genome import admit, parse
        from .tournament import run as tournament_run

        day = time.strftime("%Y-%m-%d", time.gmtime(now))
        before = set(self.genome)
        self.genome, msgs = admit(self.genome, parse(text), day)
        seen = set(self.ledger.kv_get("genome.msgs_seen", []) or [])
        out = [m for m in msgs if m not in seen]  # cada aviso (rechazo, espera) una sola vez
        self.ledger.kv_set("genome.msgs_seen", sorted(seen | set(msgs))[-500:])
        for vid in sorted(set(self.genome) - before):
            self._add_variant(self.genome[vid])
            self.ledger.event("info", "genoma", f"variante {vid} admitida en papel: {self.genome[vid]['idea']}", now)
        if self.ledger.kv_get("genome.last_tournament") != day and time.gmtime(now).tm_hour >= 3:
            halted = {vid: s.halted for vid, s in self.variants.items()}
            changes = tournament_run(self.ledger, self.genome, halted, now)
            for c in changes:
                vid = c.split(" ")[0]
                st = self.variants.get(vid)
                if st is not None and self.genome[vid]["status"] == "retirada":
                    st.halted = True
                    self.ledger.kv_set(f"{st.name}.halted", True)
                self.ledger.event("info", "torneo", c, now)
            out += [f"torneo: {c}" for c in changes]
            self.ledger.kv_set("genome.last_tournament", day)
        self.ledger.kv_set("genome.variants", self.genome)
        return out

    # --- vigilante (docs/autonomia.md §6) -------------------------------------------------------------------------
    def watch_prepare(self, now: float) -> tuple[str, str] | None:
        """Oyente: (motivo, foto) si hay que despertar a la IA; None si no. Sin token, solo lo apunta."""
        from . import watcher as W

        since = self.ledger.kv_get("watcher.since")
        self.ledger.kv_set("watcher.since", now)
        if since is None:
            return None  # la primera vez solo marca el punto de partida: no despierta por lo antiguo
        events = W.throttle(self.ledger, W.detect(self.ledger, since, now), now)
        if not events:
            return None
        W.mark_fired(self.ledger, events, now)
        why = "; ".join(e["text"] for e in events)[:300]
        if not (self.s.watch_url and self.s.watch_token):
            self.ledger.event("info", "vigilante", f"(sin token) habría despertado a la IA: {why}", now)
            return None
        try:
            audit = audit_lines(self.s.data_dir, now)
        except Exception:  # noqa: BLE001
            audit = None
        return why, W.payload(self.ledger, self._state(), events, now, audit)

    def watch_record(self, why: str, res: dict | None, err: Exception | None, now: float) -> str:
        if err is None:
            url = (res or {}).get("claude_code_session_url", "")
            self.ledger.event("info", "vigilante", f"IA despertada: {why} · {url}", now)
            return f"🛰️ Vigilante despierto: {why}\n{url}"
        # sin reintentos: cada llamada crearía otra sesión
        self.ledger.event("error", "vigilante", f"no se pudo despertar a la IA ({type(err).__name__}): {why}", now)
        return f"⚠️ Vigilante: no se pudo despertar a la IA ({type(err).__name__}). Motivo: {why}"

    def mailbox_step(self, text: str | None, now: float) -> list[str]:
        """Buzón: ejecuta una sola vez las acciones nuevas y permitidas de la IA."""
        from . import watcher as W

        done = self.ledger.kv_get("watcher.done", {}) or {}
        out = []
        for a in W.parse_actions(text):
            aid = str(a.get("id") or "")
            if not aid or aid in done:
                continue
            err = W.check(a, self.strategies, now)
            if err:
                done[aid] = {**a, "result": f"rechazada: {err}"}
                self.ledger.event("warning", "vigilante", f"acción {aid} rechazada: {err}", now)
                out.append(f"🛰️ Vigilante: acción {aid} rechazada ({err})")
                continue
            res = W.apply(a, self.strategies, self.ledger, self.market, self.executor, now)
            done[aid] = {**a, "result": res}
            self.ledger.event("info", "vigilante", f"acción {aid}: {res} · motivo: {a['motivo'][:300]}", now)
            msg = a["motivo"] if a["accion"] == "avisar" else f"{res}\nMotivo: {a['motivo']}"
            out.append(f"🛰️ Vigilante ({aid}): {msg[:900]}" + (f"\nPara deshacer: /deshacer {aid}"
                                                                 if a["accion"] in ("pausar", "reanudar", "pausar_moneda") else ""))
        self.ledger.kv_set("watcher.done", done)
        return out

    def watcher_command(self, text: str) -> bool:
        """/ayuda y /deshacer <id> desde Telegram (y las órdenes del mando del dinero real: /pausar_real …)."""
        from . import watcher as W

        if self.mando is not None:
            r = self.mando.telegram(text)
            if r is not None:
                self.notifier(r)
                return True

        if text.startswith(("/ayuda", "/help", "/start")):
            from .help_text import HELP

            self.notifier(HELP)
            return True
        if not text.startswith("/deshacer"):
            return False
        aid = text.split()[1] if len(text.split()) > 1 else ""
        done = self.ledger.kv_get("watcher.done", {}) or {}
        a = done.get(aid)
        res = W.undo(a, self.strategies, self.ledger) if a and not a.get("undone") else None
        if res:
            a["undone"] = True
            self.ledger.kv_set("watcher.done", done)
            self.ledger.event("info", "vigilante", f"deshecha {aid}: {res}")
        self.notifier(f"↩️ {res}" if res else f"↩️ No hay nada que deshacer con {aid!r}")
        return True

    async def watcher_loop(self) -> None:
        from .genome import read_branch_file
        from .watcher import BRANCH, FILE

        n = 0
        while True:
            try:
                from .watcher import fire

                now = time.time()
                wake = self.watch_prepare(now)
                if wake:
                    res, err = None, None
                    try:
                        res = await asyncio.to_thread(fire, httpx.post, self.s.watch_url, self.s.watch_token, wake[1])
                    except Exception as e:  # noqa: BLE001
                        err = e
                    self.notifier(self.watch_record(wake[0], res, err, now))
                if n % 2 == 0:
                    text = await asyncio.to_thread(read_branch_file, BRANCH, FILE)
                    for m in self.mailbox_step(text, time.time()):
                        self.notifier(m)
            except Exception:  # noqa: BLE001
                log.exception("error en el vigilante")
            n += 1
            await asyncio.sleep(60)

    async def genome_loop(self) -> None:
        from .genome import LOCAL, read_remote

        while True:
            try:
                text = await asyncio.to_thread(read_remote)
                if text is None and LOCAL.exists():
                    text = LOCAL.read_text(encoding="utf-8")
                for m in self.genome_step(text, time.time()):
                    self.notifier(f"🧬 Genoma: {m}")
            except Exception:  # noqa: BLE001
                log.exception("error en el genoma")
            await asyncio.sleep(1800)

    # --- bucles ----------------------------------------------------------
    async def feed_loop(self) -> None:
        if self.s.feed_mode == "rest":
            await run_rest(self.market, self.rest, self.s.live_instruments, self.funding_insts, extra=self.dynamic_instruments)
        else:
            await run_ws(self.market, self.s.live_instruments, self.funding_insts, extra=self.dynamic_instruments)

    async def xp_feed_loop(self) -> None:
        """Libro y operaciones de las X-Perps que quiere el gemelo de la v10 (WebSocket de OKX Europe)."""
        if self.s.feed_mode == "rest":
            await run_rest(self.xp_market, self.xp_rest, (), (), extra=self.eea_wanted)
        else:
            await run_ws(self.xp_market, (), (), extra=self.eea_wanted, url=WS_EEA_URL, liquidations=False)

    def eea_wanted(self) -> set[str]:
        """Lo que se pide al WebSocket de OKX Europe: X-Perps del gemelo y pares de contado del gemelo de contado."""
        real = self.mm16xp_real.wanted() if self.mm16xp_real else set()
        return set(self.xp_scanner.selected) | self.mm16xp.wanted() | self.mm16xp_espejo.wanted() | self.mm16xp6.wanted() | self.mm23xp.wanted() | self.mm16xp_lado.wanted() | self.mm16xp_btc.wanted() | self.mm16xp_propio.wanted() | self.mm16xp_corte.wanted() | self.mm16xp_libro.wanted() | self.mm16spot.wanted() | real

    async def hl_mm_feed_loop(self) -> None:
        """Mejor precio y operaciones de los perpetuos de Hyperliquid que quiere la v13 de Hyperliquid."""
        await hl.run_ws_dynamic(self.hl_mm_market, lambda: self.mm13hl.wanted() | self.mm16hl.wanted())

    async def hl_mm_scanner_loop(self) -> None:
        """Cada minuto: qué perpetuos de Hyperliquid cumplen la regla (≥ 0,12 % dejando un salto, ≥ 1 M$/día)."""
        last, fails = None, 0
        while True:
            try:
                sel = await self.hl_mm_scanner.scan(self.hl_mm_rest, time.time())
                fails = 0
                if sel != last:
                    log.info("[market_maker_v13_hl] escáner: %s", ", ".join(sel) if sel else "ningún perpetuo de Hyperliquid cumple la regla")
                    last = sel
            except Exception as e:  # noqa: BLE001
                fails += 1
                if fails in (1, 30):
                    log.warning("[market_maker_v13_hl] escáner: %s", e)
            await asyncio.sleep(60)

    async def kr_feed_loop(self) -> None:
        """Libro y operaciones de los perpetuos de Kraken que quiere la v16 de Kraken (WebSocket público)."""
        from .kraken import run_ws as kr_run_ws
        await kr_run_ws(self.kr_market, self.mm16kr.wanted)

    async def kr_scanner_loop(self) -> None:
        """Cada minuto: qué perpetuos de Kraken cumplen la regla del gemelo (spread ≥ 0,12 %, ≥ 0,5 M$/día)."""
        last, fails = None, 0
        while True:
            try:
                sel = await self.kr_scanner.scan(self.kr_rest, time.time())
                fails = 0
                if sel != last:
                    log.info("[market_maker_v16_kr] escáner: %s", ", ".join(sel) if sel else "ningún perpetuo de Kraken cumple la regla")
                    last = sel
            except Exception as e:  # noqa: BLE001
                fails += 1
                if fails == 1:
                    log.warning("[market_maker_v16_kr] escáner: Kraken no respondió (%s)", str(e)[:200])
            await asyncio.sleep(60)

    async def lt_scanner_loop(self) -> None:
        """Cada minuto: qué perpetuos de Lighter cumplen la regla de la v16 (spread ≥ 0,12 %, ≥ 0,5 M$/día), con los precios del
        WebSocket de Lighter."""
        last, fails = None, 0
        await asyncio.sleep(30)  # que el WebSocket traiga los primeros precios
        while True:
            try:
                sel = await self.lt_scanner.scan(self.lighter_feed, time.time())
                fails = 0
                if sel != last:
                    log.info("[market_maker_v16_lt] escáner: %s", ", ".join(sel) if sel else "ningún perpetuo de Lighter cumple la regla")
                    last = sel
            except Exception as e:  # noqa: BLE001
                fails += 1
                if fails == 1:
                    log.warning("[market_maker_v16_lt] escáner: Lighter no respondió (%s)", str(e)[:200])
            await asyncio.sleep(60)

    async def xp_scanner_loop(self) -> None:
        """Cada minuto: qué X-Perps de OKX Europe cumplen la regla del gemelo (diferencial ≥ 0,12 %, ≥ 0,5 M$/día)."""
        last, fails = None, 0
        while True:
            try:
                sel = await self.xp_scanner.scan(self.xp_rest, time.time())
                fails = 0
                if sel != last:
                    log.info("[market_maker_v10_xp] escáner: %s", ", ".join(sel) if sel else "ninguna X-Perp cumple la regla")
                    last = sel
            except Exception as e:  # noqa: BLE001
                fails += 1
                if fails == 1:
                    log.warning("[market_maker_v10_xp] escáner: OKX Europe no respondió (%s)", str(e)[:200])
            try:  # contado de OKX Europe (gemelo de contado de la v10): mismo minuto, misma API
                sel_s = await self.spot_scanner.scan(self.xp_rest, time.time())
                if sel_s != self.__dict__.get("_last_spot"):
                    log.info("[market_maker_v16_spot] escáner: %s", ", ".join(sel_s) if sel_s else "ningún par de contado cumple la regla")
                    self._last_spot = sel_s
            except Exception as e:  # noqa: BLE001
                log.warning("[market_maker_v16_spot] escáner: OKX Europe no respondió (%s)", str(e)[:200])
            await asyncio.sleep(60)

    async def overnight_loop(self) -> None:
        """Estrategias con datos de Yahoo (derivas nocturnas y RSI(2)): cada 5 min miran si ya hay vela publicada."""
        while True:
            for strat in (self.overnight, self.world, self.rsi2, self.asia, self.ibs):
                try:
                    await strat.step(time.time())
                except Exception:  # noqa: BLE001
                    log.exception("error en %s", strat.account.strategy)
            await asyncio.sleep(300)

    async def funding_extreme_loop(self) -> None:
        """Funding extremo: cada 5 min mira qué perpetuos han liquidado funding (solo pide los que tocan)."""
        while True:
            try:
                await self.fext.step(time.time())
            except Exception:  # noqa: BLE001
                log.exception("error en funding_extreme")
            await asyncio.sleep(300)

    async def listing_binance_loop(self) -> None:
        """Listados de Binance: cada 60 s lee los anuncios nuevos y cierra lo que haya cumplido su plazo."""
        while True:
            try:
                await self.listing.step(time.time())
            except Exception:  # noqa: BLE001
                log.exception("error en listing_binance")
            await asyncio.sleep(60)

    async def events_loop(self) -> None:
        """Familia «sucesos» del genoma: una lectura de las fuentes por minuto para todas las variantes vivas."""
        from .events import EventHub

        while True:
            try:
                live = [s for s in self.event_variants if not s.halted or s.st["open"]]
                if live:
                    if self.event_hub is None:
                        self.event_hub = EventHub(self.ledger, self.http)
                    needs = {s.source for s in live if not s.halted}
                    watch = set().union(*(s.watch() for s in live))
                    hl = any(s.p.get("exchange") == "hyperliquid" for s in live)
                    eea = any(s.p.get("exchange") == "okx_eea_contado" for s in live)
                    evs = await self.event_hub.step(time.time(), needs, watch, hl, eea)
                    for inst in set().union(*(s.due(evs, time.time()) for s in live)):
                        await self.event_hub.daily_vol(inst, time.time())
                    for s in live:  # filtro de flujo: rendimiento de las últimas horas de las monedas en las que toca entrar
                        if "flujo_h" in s.p:
                            for inst in s.due(evs, time.time()):
                                await self.event_hub.past_move(inst, time.time(), s.p["flujo_h"])
                        if "minoristas" in s.p:  # filtro de posición (§94): ratio de cuentas de OKX
                            for inst in s.due(evs, time.time()):
                                await self.event_hub.retail_ratio(inst, time.time())
                    for s in live:
                        s.process(evs, self.event_hub.prices, self.event_hub.funding, time.time(), self.event_hub.vols,
                                  self.event_hub.moves, self.event_hub.retail)
            except Exception:  # noqa: BLE001
                log.exception("error en los sucesos del genoma")
            await asyncio.sleep(60)

    async def token_unlocks_loop(self) -> None:
        """Desbloqueos: cada 10 min mira entradas y salidas; el calendario de DefiLlama se relee una vez al día."""
        while True:
            try:
                await self.unlocks.step(time.time())
            except Exception:  # noqa: BLE001
                log.exception("error en token_unlocks")
            await asyncio.sleep(600)

    def dynamic_instruments(self) -> set[str]:
        """Monedas que elige el escáner de la v2, y las que eligió en las últimas 24 h, más las 10 candidatas (spread ≥ 6 pb) de la última hora: se siguen recibiendo y grabando
        aunque salgan y entren de la selección, para poder diagnosticar la estrategia con su libro completo."""
        now = time.time()
        seen = self.__dict__.setdefault("_dyn_seen", {})
        for inst in self.mm2.wanted() | self.mm4.wanted() | self.mm12.wanted() | self.mm13.wanted() | self.mm14.wanted() | self.mm15.wanted() | self.mm16.wanted() | self.mm17.wanted() | self.mm18.wanted() | self.mm19.wanted() | self.mm20.wanted() | self.mm21.wanted() | self.mm22.wanted() | self.mm23.wanted() | self.mm24.wanted() | set().union(*(v.wanted() for v in self.variants.values() if hasattr(v, "wanted"))):
            seen[inst] = now
        for inst in [i for i, t in seen.items() if now - t > 86400]:
            del seen[inst]
        # candidatas del escáner: solo para grabar; se mantienen 1 h para no suscribirse y darse de baja cada minuto
        near = self.__dict__.setdefault("_near_seen", {})
        for inst in self.scanner.candidates:
            near[inst] = now
        for inst in [i for i, t in near.items() if now - t > 3600]:
            del near[inst]
        # mm-precio-separado (27-12): de cada X-Perp de la v10_xp, también el perpetuo global de la misma moneda, para comparar
        # cada segundo el precio de OKX Europe con el global
        xp = {i.split("-")[0] + "-USDT-SWAP" for i in set(self.xp_scanner.selected) | self.mm16xp.wanted() if "_XPERP" in i}
        return set(seen) | set(near) | xp

    async def brake_bars(self) -> None:
        """Velas de 1 min de OKX para el freno de volatilidad de la v12 (las monedas que podría abrir)."""
        for inst in sorted(self.scanner.selected):
            try:
                self.mm12.seed_bars(inst, await self.rest.minute_bars(inst), time.time())
            except Exception as e:  # noqa: BLE001 — sin velas, el freno no deja abrir esa moneda
                log.warning("[market_maker_v12] freno: sin velas de %s (%s)", inst, type(e).__name__)

    async def scanner_loop(self) -> None:
        """Cada minuto: qué perpetuos cumplen la regla de la v2 (spread ≥ 0,12 % y volumen ≥ 5 M$)."""
        last, fails = None, 0
        while True:
            try:
                t_scan = time.time()
                sel = await self.scanner.scan(self.rest, t_scan)
                self.scanner22.follow(self.scanner, time.time())
                self.scanner24.follow(self.scanner, time.time())
                try:
                    self.recorder.add_rows("scanner_1m", self.scanner.scan_rows(t_scan))
                except Exception:  # noqa: BLE001 — grabar el escáner nunca para el escáner
                    log.exception("grabadora: no se pudo apuntar el escáner")
                await self.brake_bars()
                if fails:
                    log.info("[market_maker_v2] escáner: OKX responde de nuevo (%d minuto(s) sin datos)", fails)
                fails = 0
                if sel != last:
                    log.info("[market_maker_v2] escáner: %s", ", ".join(sel) if sel else "ninguna moneda cumple la regla")
                    last = sel
            except Exception as e:  # noqa: BLE001 — un fallo de red de OKX se salta ese minuto
                fails += 1
                if fails == 1:  # una línea por racha de fallos, no una traza por minuto
                    log.warning("[market_maker_v2] escáner: OKX no respondió (%s: %s); se reintenta cada minuto",
                                type(e).__name__, str(e)[:200] or "sin detalle")
                if fails == 30:
                    log.exception("[market_maker_v2] escáner: 30 minutos seguidos sin datos de OKX")
            await asyncio.sleep(60)

    async def second_loop(self) -> None:
        n = 0
        while True:
            now = time.time()
            try:
                self.recorder.sample_quotes(now)
                self.recorder.close_seconds(now)
                try:
                    self.brain.tick(now)
                except Exception:  # noqa: BLE001 — el cerebro nunca para el laboratorio
                    log.exception("cerebro: error en tick")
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

    def _mm_real_ids(self) -> set[str]:
        """Contratos de X-Perps que usa la v16 de verdad (órdenes puestas o posición): cazar mechas de verdad no entra en ellos."""
        if not self.mm_bridge:
            return set()
        used = set(self.mm_bridge.live) | {i for i, q in self.mm16xp_real.account.positions.items() if q}
        return {(self.mm_bridge.inst.get(i) or {}).get("id", i) for i in used}

    async def mando_loop(self) -> None:
        """Las órdenes del comando del VPS (python -m edge_lab.real …), cada segundo."""
        while True:
            try:
                self.mando.poll_files()
                self.mando.follow()
            except Exception:  # noqa: BLE001
                log.exception("mando")
            await asyncio.sleep(1.0)

    def _real_allowed(self, name: str) -> bool:
        """Dinero real: la estrategia aprobada por el director o autorizada por el usuario como prueba (EDGE_REAL_PRUEBA, 1-1-2027)."""
        if (self.ledger.kv_get("director.status", {}) or {}).get(name) == "aprobada":
            return True
        if name in self.s.real_prueba:
            self.ledger.event("info", name, "dinero real por decisión del usuario (prueba de ejecución, EDGE_REAL_PRUEBA); "
                              "no ha pasado las reglas del director", time.time())
            return True
        return False

    def _wick_real_ids(self) -> set[str]:
        """Contratos de X-Perps que usa cazar mechas de verdad: la v16 de verdad ni los cuadra ni entra en ellos (misma cuenta)."""
        if not self.wick_bridge:
            return set()
        used = set(self.wick_bridge.live) | {i for i, q in self.wick_real.account.positions.items() if q} | set(self.wick_real.closing)
        return {(self.wick_bridge.inst.get(i) or {}).get("id", i) for i in used}

    def snapshot_equity(self, now: float) -> None:
        try:  # último precio de cada posición, en disco (contratos retirados, 31-12-2026)
            self.retired.remember(self.strategies, now)
            self.retired.stale(self.strategies, now)
        except Exception:  # noqa: BLE001 — nunca para la foto del capital
            log.exception("retirados: no se pudo guardar el último precio")
        for name, strat in self.strategies.items():
            prices = strat.prices()
            if any(inst not in prices for inst in strat.account.positions):
                continue  # falta algún precio: mejor no guardar un punto de equity falso
            equity = strat.total_equity() if hasattr(strat, "total_equity") else strat.account.equity(prices)
            self.ledger.record_equity(name, now, equity, strat.account.cash, strat.account.exposure(prices))

    async def retired_loop(self) -> None:
        """Cada 10 min: contratos retirados o con retirada anunciada (OKX, X-Perps y Hyperliquid; `edge_lab/retired.py`)."""
        from . import hyperliquid as hl
        from . import xperps
        from .retired import hl_rows, okx_rows
        await asyncio.sleep(120)
        while True:
            live: dict[str, set[str]] = {}
            exp: dict[str, float] = {}
            try:
                lv, ex = okx_rows(await self.rest.get("/api/v5/public/instruments", {"instType": "SWAP"}))
                if len(lv) > 100:  # una respuesta corta o vacía no quiere decir que se hayan retirado
                    live["okx_swap"] = lv
                    exp.update(ex)
            except Exception as e:  # noqa: BLE001
                log.warning("retirados: OKX no respondió (%s)", e)
            try:
                lv, ex = okx_rows(await xperps._get(self.http, "public/instruments", instType="FUTURES"))
                if len(lv) > 50:
                    live["xperp"] = lv
                    exp.update({k: v for k, v in ex.items() if v - time.time() < 7 * 86400})  # las X-Perps vencen lejos
            except Exception as e:  # noqa: BLE001
                log.warning("retirados: OKX Europe no respondió (%s)", e)
            try:
                metas = {}
                for dex in hl.DEXES:
                    body = {"type": "meta", **({"dex": dex} if dex else {})}
                    r = await self.http.post(hl.INFO_URL, json=body)
                    r.raise_for_status()
                    metas[dex] = r.json()["universe"]
                lv = hl_rows(metas)
                if len(lv) > 50:
                    live["hl"] = lv
            except Exception as e:  # noqa: BLE001
                log.warning("retirados: Hyperliquid no respondió (%s)", e)

            def quote(inst: str) -> float | None:
                q = self.market.quote(inst) or self.xp_market.quote(inst)
                return q.mid if q else None
            try:
                self.retired.check(self.strategies, live, exp, time.time(), quote)
            except Exception:  # noqa: BLE001
                log.exception("retirados: fallo al revisar las posiciones")
            await asyncio.sleep(600)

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

    def _state(self) -> dict:
        return run_steps(self._state_iter())

    def _state_iter(self):
        """El panel por pasos (26-12-2026): el bucle del panel suelta el bucle entre paso y paso."""
        now = time.time()
        extra: dict = {"hyperliquid": None, "news": None}
        if self.hl_radar is not None or self.hl_coins:
            live = {}
            for c in self.hl_coins:
                q = self.market.quote(hl.PREFIX + c, max_age=120, now=now)
                if q:
                    live[c] = {"mid": q.mid, "spread_bp": (q.ask - q.bid) / q.mid * 1e4, "age": round(now - q.ts, 1)}
            extra["hyperliquid"] = {"live": live, "radar": self.hl_radar}
        if self.news is not None:
            try:
                extra["news"] = {**self.news.stats(now), "latest": self.news.latest(12),
                                 "upcoming": self.news.upcoming(now, hours=36)}
            except Exception:  # noqa: BLE001
                log.exception("error leyendo noticias")
        if now - getattr(self, "_lab_ts", 0) > LAB_EVERY or getattr(self, "_lab", None) is None:
            try:
                t0 = time.perf_counter()
                self._lab = yield from lab_build_iter(self.s.data_dir, now, self.s.timezone, self.brain,
                                                      names=list(self.strategies))
                from .dashboard import PHASE_TIMES
                PHASE_TIMES["_lab_build"] = PHASE_TIMES.get("_lab_build", 0.0) + time.perf_counter() - t0
            except Exception:  # noqa: BLE001
                log.exception("panel: no se pudo preparar el laboratorio")
                self._lab = None
            self._lab_ts = now
        extra["lab"] = self._lab
        extra["director"] = self.director_view
        extra["execution"] = self.executor.summary()
        extra["execution_okx"] = self.executor_okx.summary()
        if self.mando is not None:
            extra["mando"] = {"bots": self.mando.status(), "web": bool(self.s.mando_clave)}
        return (yield from build_state_iter(self.ledger, self.market, self.recorder, self.strategies, self.s.feed_mode,
                                            self.started, extra=extra))

    async def hl_loop(self) -> None:
        """Hyperliquid en vivo: mejor compra/venta y operaciones de la lista corta (EDGE_HL_LIVE)."""
        if not self.hl_coins:
            return
        if self.s.feed_mode == "rest":
            await hl.run_rest(self.market, self.hl_coins, self.http)
        else:
            await hl.run_ws(self.market, self.hl_coins)

    async def oi_loop(self) -> None:
        """Interés abierto de OKX cada 5 min a la grabadora (oi_5m; idea mm-oi-sacudon, RESULTS §161)."""
        while True:
            t0 = time.time()
            try:
                ts = int(t0)
                self.recorder.add_rows("oi_5m", [(ts, *r) for r in await self.rest.open_interest()])
            except Exception as e:  # noqa: BLE001
                log.warning("interés abierto de OKX: %s", e)
            await asyncio.sleep(max(30.0, 300 - (time.time() - t0)))

    async def hl_radar_loop(self) -> None:
        """Radar de Hyperliquid: foto de todos los mercados cada minuto; graba los que tienen volumen."""
        while True:
            t0 = time.time()
            try:
                rows = []
                for dex in hl.DEXES:
                    rows += await hl.contexts(self.http, dex)
                ts = int(t0)
                self.recorder.add_rows("hl_ctx_1m", [
                    (ts, r["coin"], r["mark"], r["mid"], r["oracle"], r["funding"], r["oi"], r["vlm"], r["ib"], r["ia"])
                    for r in rows if r["vlm"] >= self.s.hl_radar_min_volume])
                self.hl_radar = {**hl.radar_summary(rows, self.s.hl_radar_min_volume), "ts": t0}
                if t0 - self.__dict__.get("_hl_spread_t", 0) >= 600:  # medidor de spreads cada 10 min
                    self._hl_spread_t = t0
                    crypto = [r for r in rows if ":" not in r["coin"]]
                    self.recorder.add_rows("hl_spread", await hl.spreads(self.http, crypto))
            except Exception as e:  # noqa: BLE001
                log.warning("radar de Hyperliquid: %s", e)
            await asyncio.sleep(max(5.0, 60 - (time.time() - t0)))

    async def xperp_loop(self) -> None:
        """Medidor de las X-Perps de OKX Europe (idea mm-xperps, palanca 1e): foto de spreads cada 10 min."""
        from .xperps import Snapshotter
        snap = Snapshotter(self.http)
        while True:
            t0 = time.time()
            try:
                self.recorder.add_rows("xperp_spread", await snap.rows(t0))
            except Exception as e:  # noqa: BLE001
                log.warning("medidor de X-Perps: %s", e)
            await asyncio.sleep(max(60.0, 600 - (time.time() - t0)))

    async def korea_loop(self) -> None:
        """Etiquetas de riesgo de Upbit y Bithumb, mercados nuevos y avisos de Bithumb, cada 10 minutos (§60, §64)."""
        while True:
            try:
                n = await korea.refresh(self.http, self.ledger)
                log.debug("Corea: %d monedas con etiqueta", n)
            except Exception as e:  # noqa: BLE001
                log.warning("Corea: etiquetas no leídas: %s", e)
            await asyncio.sleep(600)

    async def upbit_watch_loop(self) -> None:
        """Latencia real de los avisos de Upbit (idea upbit-avisos-segundos): no opera, solo mide."""
        while True:
            try:
                await upbit_watch.run(self.http, self.ledger)
            except Exception as e:  # noqa: BLE001
                log.warning("Upbit (latencia): %s", e)
            await asyncio.sleep(60)

    async def news_loop(self) -> None:
        """Noticias, anuncios de exchanges y calendario económico, cada 2 minutos."""
        if self.news is None:
            return
        first = True
        while True:
            try:
                new = await self.news.poll()
                if first:
                    log.info("noticias: %d titulares guardados (fuentes con error: %s)", new,
                             ", ".join(self.news.errors) or "ninguna")
                    first = False
            except Exception:  # noqa: BLE001
                log.exception("error en el registro de noticias")
            await asyncio.sleep(120)

    async def dashboard_loop(self) -> None:
        path = self.s.public_dir / "state.json"
        # 26-12-2026: cuánto tarda cada fase del panel en el VPS (kv loop.panel): el vigilante de atascos solo ve qué
        # función corría al pasar el medio segundo, no cuánto pesa cada una.
        times: dict[str, list[float]] = {}
        cycles = 0

        def lap(name: str, t0: float) -> float:
            t1 = time.perf_counter()
            v = times.setdefault(name, [0, 0.0, 0.0])
            v[0] += 1
            v[1] += t1 - t0
            v[2] = max(v[2], t1 - t0)
            return t1

        while True:
            try:
                t = time.perf_counter()
                gen = self._state_iter()
                while True:  # por pasos: entre paso y paso pasan los precios y las órdenes
                    t1 = time.perf_counter()
                    try:
                        next(gen)
                    except StopIteration as e:
                        state = e.value
                        break
                    v = times.setdefault("estado (paso más largo)", [0, 0.0, 0.0])
                    v[0] += 1
                    v[1] += time.perf_counter() - t1
                    v[2] = max(v[2], time.perf_counter() - t1)
                    await asyncio.sleep(0)
                t = lap("estado", t)
                await asyncio.sleep(0)  # dejar pasar a los demás entre fase y fase: el panel entero de una vez paraba el bucle
                t = time.perf_counter()
                try:
                    self.director_view = self.director.decide(state)
                    state["director"] = self.director_view
                except Exception:  # noqa: BLE001
                    log.exception("error en el director")
                t = lap("director", t)
                await asyncio.sleep(0)
                t = time.perf_counter()
                try:
                    from .genome import name_of
                    gs = {name_of(k): v.get("status", "viva") for k, v in self.genome.items()}
                    state["portfolio"] = self.portfolio_view = self.portfolio.step(state, time.time(), gs)
                except Exception:  # noqa: BLE001
                    log.exception("error en la cartera de ventajas")
                t = lap("cartera", t)
                await asyncio.sleep(0)
                t = time.perf_counter()
                await asyncio.to_thread(write_state, path, state)  # el volcado a JSON (1,5 MB), fuera del bucle
                lap("escritura (en hilo)", t)
                cycles += 1
                if cycles % 10 == 0:
                    from .dashboard import PHASE_TIMES
                    top = sorted(PHASE_TIMES.items(), key=lambda kv: -kv[1])[:12]
                    self.ledger.kv_set("loop.panel", {"since": self.started, "cycles": cycles, "phases": {
                        k: {"n": v[0], "mean": round(v[1] / v[0], 3), "max": round(v[2], 3)} for k, v in times.items()},
                        "por_ciclo": {k: round(v / cycles, 3) for k, v in top}})
            except Exception:  # noqa: BLE001
                log.exception("error generando el panel")
            await asyncio.sleep(30)  # 26-12: de 15 a 30 s; el panel era la mitad de los atascos del bucle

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
                state = self._state()
                try:
                    brain = shadow_line(self.brain.memory, now, now - 7 * 86400)
                except Exception:  # noqa: BLE001 — sin la línea del cerebro el resumen sigue
                    log.exception("cerebro: no se pudo resumir la sombra")
                    brain = None
                try:
                    audit = audit_lines(self.s.data_dir, now)
                    try:
                        from .ideas import load as ideas_load
                        from .scoreboard import build as sb_build, summary_line as sb_line

                        line = sb_line(sb_build(ideas_load(), self.s.data_dir / "ledger.sqlite", now))
                        if line:
                            audit = [*(audit or []), line]
                    except Exception:  # noqa: BLE001
                        log.exception("marcador: no se pudo resumir")
                except Exception:  # noqa: BLE001
                    log.exception("auditor: no se pudo leer la última auditoría")
                    audit = None
                from .team import open_prs
                prs = await open_prs(self.http)
                self.notifier(build_summary(state, self.ledger, now, tz=self.s.timezone, brain=brain, audit=audit,
                                            prs=prs))
                if day.weekday() == self.s.weekly_day:
                    self.notifier(build_summary(state, self.ledger, now, weekly=True, tz=self.s.timezone, brain=brain,
                                                audit=audit))
                self.ledger.kv_set("summary.last_day", day.strftime("%Y-%m-%d"))
            except Exception:  # noqa: BLE001
                log.exception("error generando el resumen")

    async def maintenance_loop(self) -> None:
        while True:
            removed = self.recorder.purge_old()
            if removed:
                log.info("retención: borrados %s", removed)
            free = self.recorder.free_gb()
            if free < self.s.disk_min_free_gb:
                freed = self.recorder.purge_for_space(self.s.disk_min_free_gb + 3)
                msg = (f"poco disco libre ({free:.1f} GB)" +
                       (f": borrados {len(freed)} días antiguos de la grabadora" if freed else ": revisa el VPS"))
                self.ledger.event("error", "disco", msg)
                if self.ledger.kv_get("disk.alert_day") != time.strftime("%Y-%m-%d"):
                    self.notifier(f"⚠️ {msg}")
                    self.ledger.kv_set("disk.alert_day", time.strftime("%Y-%m-%d"))
            age = time.time() - self.market.last_message_ts if self.market.last_message_ts else None
            if age is not None and age > 300:
                msg = f"sin datos de mercado desde hace {age / 60:.0f} min"
                self.ledger.event("error", "feed", msg)
                self.notifier(f"⚠️ {msg}")
            await asyncio.sleep(3600)

    async def reconcile_mm_gap(self) -> None:
        """Microtransacciones tras un reinicio (RESULTS §96): lo que habrían hecho en OKX el cierre y el stop de cada
        posición abierta mientras el laboratorio estaba caído (velas de 1 min). Kraken no: otra API de velas."""
        now = time.time()
        pairs = [(s, self.rest) for s in (self.mm2, self.mm4, self.mm12, self.mm13, self.mm14, self.mm15, self.mm16, self.mm17, self.mm18, self.mm19, self.mm20, self.mm21, self.mm22, self.mm23, self.mm24)]
        pairs += [(self.mm16xp, self.xp_rest), (self.mm16xp_espejo, self.xp_rest), (self.mm16xp6, self.xp_rest), (self.mm23xp, self.xp_rest), (self.mm16xp_lado, self.xp_rest), (self.mm16xp_btc, self.xp_rest), (self.mm16xp_propio, self.xp_rest), (self.mm16xp_corte, self.xp_rest), (self.mm16xp_libro, self.xp_rest), (self.mm16spot, self.xp_rest), (self.mm16lt, self.lighter_feed)]
        for s, rest in pairs:
            for inst in list(s.inv):
                try:
                    since = max(s.inv[inst]["entry_ts"], s.alive_ts or 0.0)
                    bars = await rest.history_minutes(inst, since, now)
                    how = s.reconcile_gap(inst, bars, now)
                    if how:
                        self.ledger.event("info", s.name, f"reinicio: {inst} cerrada como en el exchange ({how}, "
                                          f"{len(bars)} min mirados)", now)
                except Exception:  # noqa: BLE001
                    log.exception("[%s] no se pudo reconciliar %s tras el reinicio", s.name, inst)
            s._save()

    async def run(self, duration: float | None = None) -> None:
        self.ledger.event("info", "app", f"laboratorio iniciado (datos: {self.s.feed_mode})")
        self.notifier("🧪 edge-lab iniciado")
        try:
            from .watcher import record_boot, restore_coin_pauses
            warn = record_boot(self.ledger, time.time(), code_version())
            if warn:
                self.notifier(f"🔁 {warn}")
            n = restore_coin_pauses(self.strategies, self.ledger, time.time())
            if n:
                log.info("vigilante: %d pausas por moneda vigentes repuestas tras el arranque", n)
        except Exception:  # noqa: BLE001
            log.exception("no se pudo apuntar el arranque")
        await self.reconcile_mm_gap()
        # Lo cargado al arrancar (cachés, mercados, estados) no se libera: sacarlo de las recogidas completas del recolector,
        # que con cientos de miles de objetos paraban el bucle (atascos del 24/25-12 atribuidos al panel).
        import gc
        gc.collect()
        gc.freeze()
        from .loopwatch import LoopWatch
        from .memwatch import MemWatch
        self.loopwatch = LoopWatch(self.ledger)
        self.memwatch = MemWatch(self.ledger, self)
        tasks = [
            asyncio.create_task(c())
            for c in (self.loopwatch.run, self.memwatch.run, self.feed_loop, self.second_loop, self.trend_loop, self.trend_prices_loop,
                      self.breakout_loop, self.scanner_loop, self.xp_scanner_loop, self.xp_feed_loop, self.kr_scanner_loop, self.kr_feed_loop, self.lt_scanner_loop, self.hl_mm_scanner_loop, self.hl_mm_feed_loop, self.overnight_loop, self.funding_extreme_loop, self.listing_binance_loop, self.token_unlocks_loop, self.events_loop, self.pool_loop,
                      self.venues_loop, self.hl_loop, self.hl_radar_loop, self.oi_loop, self.xperp_loop, self.korea_loop, self.upbit_watch_loop, self.news_loop, self.ibs_hl.run, self.ibs_hl_ewy.run, self.ibs_hl_intc.run, self.ibs_hl_smh.run, self.ibs_hl_soxl.run, self.ibs_xp_qqq.run, self.ibs_xp_soxl.run, self.vix_xp_soxl.run, self.ibs_hl_baba.run, self.vix_hl_soxl.run, self.vix_hl_lite.run, self.rev_hl_tsla.run, *(s.run for s in self.ibs_kr), *(w.run for w in self.wicks), self.lighter_feed.run, self.executor.run, self.executor_okx.run,
                      self.leadlag.run, self.retired_loop, self.dashboard_loop, self.genome_loop, self.watcher_loop, self.maintenance_loop, self.summary_loop, self.notifier.run)
        ]
        if self.mm_bridge:
            tasks.append(asyncio.create_task(self.mm_bridge.run()))
        if self.wick_bridge:
            tasks.append(asyncio.create_task(self.wick_bridge.run()))
        if self.mando is not None:
            tasks.append(asyncio.create_task(self.mando_loop()))
            if self.s.mando_clave:
                from .mando_web import serve
                tasks.append(asyncio.create_task(serve(self.mando, self.s.mando_clave, self.s.mando_puerto, self.notifier)))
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
        for b in (self.mm_bridge, self.wick_bridge):  # antes de apagarse (un despliegue): quitar las órdenes de verdad puestas
            if b:
                try:
                    await asyncio.wait_for(b.cancel_own("al apagarse"), timeout=4)
                except Exception as e:  # noqa: BLE001  (si no da tiempo, OKX las quita a los 30 s: cancel-all-after)
                    log.warning("no se pudieron quitar las órdenes de %s al apagarse: %s", b.s.name, e)
        for t in tasks:
            t.cancel()
        _, pending = await asyncio.wait(tasks, timeout=5)  # una tarea atascada no impide guardar el estado
        if pending:
            log.warning("cierre: no terminaron en 5 s: %s; se sigue guardando el estado",
                        ", ".join(getattr(t.get_coro(), "__qualname__", "?") for t in pending))
        self.recorder.close()
        final = self._state()
        for k in ("director_view", "portfolio_view"):  # que el panel no pierda lo último calculado al apagar
            if getattr(self, k, None) is not None:
                final[k.removesuffix("_view")] = getattr(self, k)
        write_state(self.s.public_dir / "state.json", final)
        await self.rest.close()
        await self.yahoo.close()
        await self.pool.close()
        await self.http.aclose()
        if self.news is not None:
            await self.news.close()
        self.ledger.close()
        log.info("laboratorio detenido")
