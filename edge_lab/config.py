"""Configuración leída de variables de entorno (y de un archivo .env si existe)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def load_dotenv(path: Path) -> None:
    """Carga KEY=VALUE de un .env sin pisar variables ya definidas."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def _csv(value: str) -> tuple[str, ...]:
    return tuple(x.strip() for x in value.split(",") if x.strip())


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    public_dir: Path
    feed_mode: str  # "ws" (producción) o "rest" (sondeo, útil para pruebas)
    telegram_token: str | None
    telegram_chat_id: str | None
    # Capital ficticio por estrategia (USDT)
    paper_capital: float
    # Comisiones de futuros perpetuos (OKX, nivel base)
    perp_maker_fee: float
    perp_taker_fee: float
    spot_eea_maker_fee: float  # contado de OKX Europe (gemelo de contado de la v10)
    spot_eea_taker_fee: float
    # Comisión de contado (taker) que se aplica a la cartera de tendencia
    spot_fee: float
    night_instruments: tuple[str, ...]
    trend_universe: tuple[str, ...]
    breakout_instruments: tuple[str, ...]
    mm_instruments: tuple[str, ...]
    arb_pairs: tuple[str, ...]
    kraken_taker_fee: float
    bitvavo_taker_fee: float
    spot_maker_fee: float
    lp_rpc_url: str
    lp_pool: str
    lp_gas_usd: float
    retention_days: int
    timezone: str
    summary_hour: int
    weekly_day: int  # 0 = lunes … 6 = domingo
    hl_live: tuple[str, ...]  # mercados de Hyperliquid en vivo (WebSocket)
    hl_radar_min_volume: float  # el radar graba los mercados con al menos este volumen diario (USD)
    news_enabled: bool
    disk_min_free_gb: float
    real_capital: float  # capital real que repartiría el director (€)
    exec_mode: str  # papel | ensayo | real
    hl_api_key: str | None  # clave de la cartera de API de Hyperliquid (solo opera, no retira)
    hl_account: str | None  # dirección de la cuenta principal de Hyperliquid
    exec_max_usd: float  # tope por orden real
    exec_max_daily_loss: float  # pérdida diaria máxima de la cuenta real antes de parar (fracción)
    exec_allowed: tuple[str, ...]  # mercados autorizados para órdenes reales
    okx_exec_mode: str  # papel | ensayo | real (X-Perps de OKX Europe)
    okx_api_key: str | None  # clave de API de OKX Europe con permiso de operar y SIN permiso de retirar
    okx_api_secret: str | None
    okx_api_passphrase: str | None
    okx_exec_allowed: tuple[str, ...]  # monedas de X-Perp autorizadas para órdenes reales
    mm_real_mode: str = "off"  # off | demo | real: la v16_xp con órdenes de verdad (edge_lab/mm_real.py, 30-12)
    okx_demo_key: str | None = None  # clave del modo de prueba de OKX Europe (Demo Trading)
    okx_demo_secret: str | None = None
    okx_demo_passphrase: str | None = None
    mm_real_capital: float | None = None  # capital de la v16 en X-Perps (prueba); sin poner, el mismo que el papel (decisión del usuario, 30-12)
    mechas_real_mode: str = "off"  # off | demo | real: cazar mechas con órdenes de verdad en X-Perps (edge_lab/wick_real.py, 31-12)
    mechas_real_capital: float | None = None  # sin poner, el mismo que el papel
    # prueba con dinero real de las dos a la vez (decisión del usuario 1-1-2027): parte del saldo de la cuenta que puede usar cada bot,
    # pérdida en $ a partir de la cual deja de abrir, y estrategias que el usuario autoriza a operar en real sin estar aprobadas por el
    # director (una prueba de ejecución; lo escribe él en el .env del VPS)
    mm_real_share: float = 1.0
    mechas_real_share: float = 1.0
    mm_real_max_loss: float | None = None
    mechas_real_max_loss: float | None = None
    real_prueba: tuple[str, ...] = ()
    mando_clave: str | None = None  # clave del panel de mando de la web (EDGE_MANDO_CLAVE); sin ella, la web solo enseña
    mando_puerto: int = 8790
    mechas_real_max_usd: float = 30.0  # tope mínimo por orden (contra un fallo); crece hasta 1,2 × el 10 % del capital
    mm_real_max_usd: float = 35.0  # tope mínimo por orden (contra un fallo); crece hasta 1,2 × el lote del papel, que crece con lo ganado
    watch_url: str | None = None  # URL para despertar a la tarea «Vigilante» de Claude Code (docs/autonomia.md §6)
    watch_token: str | None = None  # su token: solo puede lanzar esa tarea

    @classmethod
    def from_env(cls, root: Path | None = None) -> "Settings":
        root = root or Path.cwd()
        load_dotenv(root / ".env")
        env = os.environ.get
        data_dir = Path(env("EDGE_DATA_DIR", str(root / "data")))
        return cls(
            data_dir=data_dir,
            public_dir=Path(env("EDGE_PUBLIC_DIR", str(root / "public"))),
            feed_mode=env("EDGE_FEED_MODE", "ws"),
            telegram_token=env("TELEGRAM_BOT_TOKEN") or None,
            telegram_chat_id=env("TELEGRAM_CHAT_ID") or None,
            paper_capital=float(env("EDGE_PAPER_CAPITAL", "100")),
            perp_maker_fee=float(env("EDGE_PERP_MAKER_FEE", "0.0002")),
            perp_taker_fee=float(env("EDGE_PERP_TAKER_FEE", "0.0005")),
            # las de la cuenta del usuario, nivel Lv1 (leídas con `okx-comprobar` el 18-12-2026)
            spot_eea_maker_fee=float(env("EDGE_SPOT_EEA_MAKER_FEE", "0.0008")),
            spot_eea_taker_fee=float(env("EDGE_SPOT_EEA_TAKER_FEE", "0.0010")),
            # 23-12: comisión real del contado de OKX Europe (grupos 12 y 18 de la cuenta: 0,10 % maker y 0,20 % taker, palanca 2b).
            # Nombre nuevo a propósito: el .env del VPS traía EDGE_SPOT_FEE=0.001 (de deploy/setup.sh) y lo habría tapado.
            spot_fee=float(env("EDGE_OKX_SPOT_TAKER_FEE", "0.002")),
            night_instruments=_csv(env("EDGE_NIGHT_INSTRUMENTS", "BTC-USDT-SWAP,ETH-USDT-SWAP")),
            trend_universe=_csv(
                env(
                    "EDGE_TREND_UNIVERSE",
                    "BTC,ETH,SOL,XRP,ADA,DOGE,AVAX,LINK,LTC,DOT,TRX,ATOM,BNB,POL",
                )
            ),
            breakout_instruments=_csv(env("EDGE_BREAKOUT_INSTRUMENTS", "BTC-USDT-SWAP,ETH-USDT-SWAP")),
            mm_instruments=_csv(env("EDGE_MM_INSTRUMENTS", "ADA-USDT-SWAP,WLD-USDT-SWAP,PI-USDT-SWAP")),
            arb_pairs=_csv(env("EDGE_ARB_PAIRS", "BTC-EUR,ETH-EUR,BTC-USDT,ETH-USDT")),
            kraken_taker_fee=float(env("EDGE_KRAKEN_TAKER_FEE", "0.004")),  # Kraken Pro, nivel base
            bitvavo_taker_fee=float(env("EDGE_BITVAVO_TAKER_FEE", "0.0025")),  # Bitvavo, nivel base
            spot_maker_fee=float(env("EDGE_OKX_SPOT_MAKER_FEE", "0.001")),  # OKX Europe contado, maker (grupos 12/18)
            lp_rpc_url=env("EDGE_LP_RPC_URL", "https://mainnet.base.org,https://base-rpc.publicnode.com,https://base.drpc.org"),
            lp_pool=env("EDGE_LP_POOL", "0xd0b53d9277642d899df5c87a3966a349a798f224"),  # WETH/USDC 0,05 % (Base)
            lp_gas_usd=float(env("EDGE_LP_GAS_USD", "0.10")),
            retention_days=int(env("EDGE_RETENTION_DAYS", "120")),
            timezone=env("EDGE_TIMEZONE", "Atlantic/Canary"),
            summary_hour=int(env("EDGE_SUMMARY_HOUR", "9")),
            weekly_day=int(env("EDGE_WEEKLY_DAY", "6")),
            hl_live=_csv(env("EDGE_HL_LIVE", "BTC,ETH,SOL,HYPE,xyz:XYZ100,xyz:SP500,xyz:GOLD,xyz:SILVER,xyz:CL,"
                                             "xyz:JP225,xyz:NVDA,xyz:TSLA,xyz:EWY,xyz:INTC,xyz:SMH,xyz:SOXL,xyz:BABA,xyz:LITE")),
            hl_radar_min_volume=float(env("EDGE_HL_RADAR_MIN_VOLUME", "500000")),
            news_enabled=env("EDGE_NEWS", "1") not in ("0", "false", "no"),
            disk_min_free_gb=float(env("EDGE_DISK_MIN_FREE_GB", "5")),
            real_capital=float(env("EDGE_REAL_CAPITAL", "100")),
            exec_mode=env("EDGE_EXEC_MODE", "ensayo").strip().lower(),
            hl_api_key=env("EDGE_HL_API_KEY") or None,
            hl_account=env("EDGE_HL_ACCOUNT") or None,
            exec_max_usd=float(env("EDGE_EXEC_MAX_USD", "100")),
            exec_max_daily_loss=float(env("EDGE_EXEC_MAX_DAILY_LOSS", "0.05")),
            exec_allowed=tuple(x.strip() for x in env("EDGE_EXEC_ALLOWED", "xyz:XYZ100,xyz:EWY,xyz:INTC,xyz:TSLA").split(",") if x.strip()),
            okx_exec_mode=env("EDGE_OKX_EXEC_MODE", "ensayo").strip().lower(),
            okx_api_key=env("EDGE_OKX_API_KEY") or None,
            okx_api_secret=env("EDGE_OKX_API_SECRET") or None,
            okx_api_passphrase=env("EDGE_OKX_API_PASSPHRASE") or None,
            okx_exec_allowed=tuple(x.strip() for x in env("EDGE_OKX_EXEC_ALLOWED", "QQQ,SOXL").split(",") if x.strip()),
            mm_real_mode=env("EDGE_MM_REAL_MODE", "off").strip().lower(),
            okx_demo_key=env("EDGE_OKX_DEMO_KEY") or None,
            okx_demo_secret=env("EDGE_OKX_DEMO_SECRET") or None,
            okx_demo_passphrase=env("EDGE_OKX_DEMO_PASSPHRASE") or None,
            mm_real_capital=float(env("EDGE_MM_REAL_CAPITAL")) if env("EDGE_MM_REAL_CAPITAL") else None,
            mm_real_max_usd=float(env("EDGE_MM_REAL_MAX_USD", "35")),
            mechas_real_mode=env("EDGE_MECHAS_REAL_MODE", "off").strip().lower(),
            mechas_real_capital=float(env("EDGE_MECHAS_REAL_CAPITAL")) if env("EDGE_MECHAS_REAL_CAPITAL") else None,
            mechas_real_max_usd=float(env("EDGE_MECHAS_REAL_MAX_USD", "30")),
            mm_real_share=float(env("EDGE_MM_REAL_SHARE", "1")),
            mechas_real_share=float(env("EDGE_MECHAS_REAL_SHARE", "1")),
            mm_real_max_loss=float(env("EDGE_MM_REAL_MAX_LOSS")) if env("EDGE_MM_REAL_MAX_LOSS") else None,
            mechas_real_max_loss=float(env("EDGE_MECHAS_REAL_MAX_LOSS")) if env("EDGE_MECHAS_REAL_MAX_LOSS") else None,
            mando_clave=(env("EDGE_MANDO_CLAVE") or "").strip() or None,
            mando_puerto=int(env("EDGE_MANDO_PUERTO", "8790")),
            real_prueba=tuple(x.strip() for x in (env("EDGE_REAL_PRUEBA") or "").split(",") if x.strip()),
            watch_url=env("EDGE_WATCH_URL") or None,
            watch_token=env("EDGE_WATCH_TOKEN") or None,
        )

    @property
    def live_instruments(self) -> tuple[str, ...]:
        """Contratos de los que se necesitan precios y operaciones en vivo (sin repetir)."""
        return tuple(dict.fromkeys(self.night_instruments + self.breakout_instruments + self.mm_instruments
                                   + ("ETH-USDT-SWAP",)  # cobertura de la liquidez
                                   + self.arb_pairs + ("ETH-USDT",)))  # arbitraje (contado) y rejilla
