"""Historial de Binance y Bybit desde sus archivos públicos (palanca 3a, docs/palancas.md).

Las APIs de Binance y Bybit están bloqueadas en el contenedor del investigador, pero sus archivos públicos no
(comprobado el 17-12-2026):
- data.binance.vision: perpetuos USDT de Binance (velas de 1 m a 1 d, funding, métricas…), por día o por mes.
- public.bybit.com: todas las operaciones de cada perpetuo de Bybit, un archivo por día.

Uso (desde research/):
    from externos import binance_symbols, binance_klines, binance_funding, bybit_trades
    df = binance_klines("WLDUSDT", "1h", "2026-06-01", "2026-12-15")
Todo se guarda en una caché (por defecto /tmp/externos) para no descargar dos veces. Solo descarga meses o días
completos y ya publicados: el día de hoy no está.
"""

from __future__ import annotations

import io
import re
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pandas as pd

BV = "https://data.binance.vision/data/futures/um"
BV_LIST = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
BYBIT = "https://public.bybit.com/trading"
CACHE = Path("/tmp/externos")
KCOLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "count",
         "taker_buy_volume", "taker_buy_quote_volume", "ignore"]


def _get(url: str, tries: int = 3) -> bytes | None:
    """Contenido de una URL, o None si no existe (404). Reintenta los errores de red."""
    for i in range(tries):
        try:
            r = httpx.get(url, timeout=60, follow_redirects=True)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.content
        except httpx.HTTPError:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))
    return None


def _cached(url: str, cache: Path) -> bytes | None:
    f = cache / re.sub(r"[^A-Za-z0-9._-]", "_", url.split("://", 1)[1])
    if f.exists():
        return f.read_bytes() or None
    data = _get(url)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data or b"")  # vacío = no existe; no se vuelve a pedir
    return data


def _csv_from_zip(data: bytes) -> pd.DataFrame:
    zf = zipfile.ZipFile(io.BytesIO(data))
    raw = zf.read(zf.namelist()[0]).decode()
    first = raw.split("\n", 1)[0]
    return pd.read_csv(io.StringIO(raw), header=0 if first[:1].isalpha() else None)


def binance_symbols(cache: Path = CACHE) -> list[str]:
    """Perpetuos de Binance con archivos (también los ya retirados: no hay sesgo de supervivencia)."""
    f = cache / "binance_symbols.txt"
    if f.exists() and time.time() - f.stat().st_mtime < 86400:
        return f.read_text().split()
    syms, marker = [], ""
    while True:
        r = httpx.get(BV_LIST, params={"delimiter": "/", "prefix": "data/futures/um/monthly/klines/",
                                       "marker": marker}, timeout=60)
        r.raise_for_status()
        got = re.findall(r"<Prefix>data/futures/um/monthly/klines/([^/<]+)/</Prefix>", r.text)
        syms += got
        if "<IsTruncated>true</IsTruncated>" not in r.text or not got:
            break
        marker = f"data/futures/um/monthly/klines/{got[-1]}/"
    syms = sorted(set(syms))
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("\n".join(syms))
    return syms


def _months_and_days(start: str, end: str) -> tuple[list[str], list[str]]:
    """Meses completos ya cerrados (archivo mensual) y días sueltos del mes en curso (archivos diarios)."""
    d0, d1 = date.fromisoformat(start), date.fromisoformat(end)
    today = datetime.now(timezone.utc).date()
    d1 = min(d1, today - timedelta(days=1))
    months, days = [], []
    d = d0.replace(day=1)
    while d <= d1:
        nxt = (d + timedelta(days=32)).replace(day=1)
        if nxt <= today.replace(day=1):
            months.append(d.strftime("%Y-%m"))
        else:
            x = max(d, d0)
            while x <= d1:
                days.append(x.isoformat())
                x += timedelta(days=1)
        d = nxt
    return months, days


def binance_klines(sym: str, interval: str, start: str, end: str, cache: Path = CACHE) -> pd.DataFrame:
    """Velas de un perpetuo de Binance (p. ej. "WLDUSDT", "1h") entre dos fechas UTC, incluidas.
    Índice: hora de apertura (UTC). Columnas: open, high, low, close, volume, quote_volume, count, taker_buy_*."""
    months, days = _months_and_days(start, end)
    parts = []
    for m in months:
        data = _cached(f"{BV}/monthly/klines/{sym}/{interval}/{sym}-{interval}-{m}.zip", cache)
        if data:
            parts.append(_csv_from_zip(data))
    for d in days:
        data = _cached(f"{BV}/daily/klines/{sym}/{interval}/{sym}-{interval}-{d}.zip", cache)
        if data:
            parts.append(_csv_from_zip(data))
    if not parts:
        return pd.DataFrame(columns=KCOLS[1:])
    df = pd.concat([p.set_axis(KCOLS, axis=1) for p in parts], ignore_index=True)
    ts = pd.to_numeric(df["open_time"])
    ts = ts.where(ts < 1e14, ts // 1000)  # algunos archivos recientes vienen en microsegundos
    df.index = pd.to_datetime(ts, unit="ms", utc=True)
    df = df.drop(columns=["open_time", "close_time", "ignore"]).apply(pd.to_numeric)
    df = df[~df.index.duplicated()].sort_index()
    return df[(df.index >= pd.Timestamp(start, tz="UTC")) & (df.index < pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1))]


def binance_funding(sym: str, start: str, end: str, cache: Path = CACHE) -> pd.DataFrame:
    """Funding cobrado de un perpetuo de Binance (archivos mensuales: solo meses cerrados).
    Índice: hora de liquidación (UTC). Columnas: rate (por liquidación), hours (horas entre liquidaciones)."""
    months, _ = _months_and_days(start, end)
    parts = []
    for m in months:
        data = _cached(f"{BV}/monthly/fundingRate/{sym}/{sym}-fundingRate-{m}.zip", cache)
        if data:
            parts.append(_csv_from_zip(data))
    if not parts:
        return pd.DataFrame(columns=["rate", "hours"])
    df = pd.concat(parts, ignore_index=True)
    df.index = pd.to_datetime(pd.to_numeric(df["calc_time"]), unit="ms", utc=True)
    return pd.DataFrame({"rate": pd.to_numeric(df["last_funding_rate"]),
                         "hours": pd.to_numeric(df["funding_interval_hours"])}).sort_index()


def bybit_trades(sym: str, day: str, cache: Path = CACHE) -> pd.DataFrame:
    """Todas las operaciones de un perpetuo de Bybit en un día UTC (p. ej. "BTCUSDT", "2026-12-15").
    Columnas: timestamp (s), side (Buy/Sell), size, price… tal como las publica Bybit."""
    data = _cached(f"{BYBIT}/{sym}/{sym}{day}.csv.gz", cache)
    if not data:
        return pd.DataFrame()
    return pd.read_csv(io.BytesIO(data), compression="gzip")


def bybit_announcements(backup: Path | str = "../edge-lab-backup") -> pd.DataFrame:
    """Historial de anuncios de listados de Bybit que recoge el VPS (research/recolectar.py) en la copia.
    Columnas: t (UTC), title, tags, tipo y monedas según edge_lab.events.parse_bybit."""
    import json

    from edge_lab.events import parse_bybit

    f = Path(backup) / "externos" / "bybit_anuncios.jsonl"
    if not f.exists():
        raise FileNotFoundError(f"{f}: el VPS todavía no lo ha recogido (research/recolectar.py bybit-anuncios)")
    rows = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
    df = pd.DataFrame(rows)
    df["t"] = pd.to_datetime(df["t"], unit="ms", utc=True)
    parsed = df["title"].map(parse_bybit)
    df["tipo"] = parsed.map(lambda x: x[0])
    df["monedas"] = parsed.map(lambda x: x[1])
    return df


def fx_hourly(backup: str | Path, pair: str) -> pd.DataFrame:
    """Velas horarias de Dukascopy que recoge el VPS (research/recolectar.py dukascopy-fx), índice UTC."""
    files = sorted(Path(backup, "externos", "fx").glob(f"{pair}_*.csv"))
    df = pd.concat([pd.read_csv(f) for f in files]) if files else pd.DataFrame(columns=["t", "open", "high", "low", "close", "volume"])
    df.index = pd.to_datetime(df.pop("t"), unit="s", utc=True)
    return df.sort_index()[lambda d: ~d.index.duplicated()]


def fx_daily(hourly: pd.DataFrame, cut_hour: int = 21) -> pd.DataFrame:
    """Velas diarias de lunes a viernes con corte a las `cut_hour` UTC: el día D va de D−1 cut_hour a D cut_hour."""
    h = hourly[hourly.volume > 0] if "volume" in hourly else hourly
    day = (h.index - pd.Timedelta(hours=cut_hour)).normalize() + pd.Timedelta(days=1)
    d = h.groupby(day.tz_localize(None)).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                                             close=("close", "last"), horas=("close", "size"))
    d = d[(d.index.weekday < 5) & (d.horas >= 12)]  # fuera días a medias (el último de cada descarga)
    return d.drop(columns="horas")
