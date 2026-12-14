"""Registro de noticias: titulares, anuncios de los exchanges y calendario económico, con la hora exacta en que
los vimos. Se guarda todo para poder comprobar después, con datos, si algún tipo de noticia predice el precio.

Fuentes gratuitas (sondeo cada 2 min; el calendario cada 6 h):
- RSS: Cointelegraph, Decrypt, The Block (cripto) y MarketWatch (mercados en general).
- Anuncios de OKX (nuevos listados y retiradas) y de Binance (nuevos listados y retiradas).
- Calendario económico de la semana (Forex Factory): dato, país, hora e impacto esperado.

Cada noticia se etiqueta con reglas sencillas (qué activos menciona y de qué trata: hackeo, listado, regulación,
macro…). La clasificación de sentimiento con un modelo de lenguaje se hace aparte, sobre lo grabado, para no
cargar el VPS.
"""

from __future__ import annotations

import hashlib
import logging
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

RSS = {
    "cointelegraph": "https://cointelegraph.com/rss",
    "decrypt": "https://decrypt.co/feed",
    "theblock": "https://www.theblock.co/rss.xml",
    "marketwatch": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
}
OKX_ANN = "https://www.okx.com/api/v5/support/announcements"
BINANCE_ANN = "https://www.binance.com/bapi/composite/v1/public/cms/article/catalog/list/query"
BINANCE_CATALOGS = {48: "listing", 161: "delisting"}
CALENDAR = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"

ASSETS = {
    "BTC": r"\bbitcoin|\bbtc\b", "ETH": r"\bether(eum)?\b|\beth\b", "SOL": r"\bsolana\b|\bsol\b",
    "XRP": r"\bxrp\b|\bripple\b", "DOGE": r"\bdoge(coin)?\b", "BNB": r"\bbnb\b", "ADA": r"\bcardano\b|\bada\b",
    "USDT": r"\btether\b|\busdt\b", "USDC": r"\bcircle\b|\busdc\b", "GOLD": r"\bgold\b", "OIL": r"\boil\b|\bcrude\b",
    "SPX": r"s&p ?500|\bstocks?\b|wall street|\bdow\b", "NDX": r"\bnasdaq\b",
}
TAGS = {
    "hack": r"\bhack|exploit|stolen|drain(ed|er)|breach",
    "listing": r"\blist(s|ing|ed)?\b|will (add|launch)",
    "delisting": r"\bdelist",
    "regulation": r"\bsec\b|regulat|\bmica\b|lawsuit|\bban\b|court|\betf\b",
    "macro": r"\bfed\b|fomc|\bcpi\b|inflation|rate (cut|hike)|jobs report|payroll|tariff|recession|treasur",
    "etf_flows": r"etf (in|out)flows?",
    "liquidations": r"liquidat",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS news (id TEXT PRIMARY KEY, seen_ts REAL, pub_ts REAL, source TEXT, kind TEXT,
                                 title TEXT, link TEXT, summary TEXT, assets TEXT, tags TEXT);
CREATE INDEX IF NOT EXISTS news_seen ON news(seen_ts);
CREATE TABLE IF NOT EXISTS calendar (id TEXT PRIMARY KEY, event_ts REAL, country TEXT, title TEXT, impact TEXT,
                                     forecast TEXT, previous TEXT, seen_ts REAL);
"""


def tag(text: str) -> tuple[str, str]:
    t = text.lower()
    assets = [a for a, rx in ASSETS.items() if re.search(rx, t)]
    tags = [k for k, rx in TAGS.items() if re.search(rx, t)]
    return ",".join(assets), ",".join(tags)


def _strip(html: str | None) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()[:500]


def parse_rss(xml: str, source: str) -> list[dict]:
    out = []
    root = ET.fromstring(xml)
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = item.findtext("pubDate")
        try:
            pub_ts = parsedate_to_datetime(pub).timestamp() if pub else None
        except (TypeError, ValueError):
            pub_ts = None
        if title:
            out.append({"source": source, "kind": "news", "title": title, "link": link, "pub_ts": pub_ts,
                        "summary": _strip(item.findtext("description"))})
    return out


class NewsRecorder:
    def __init__(self, path: Path, client: httpx.AsyncClient | None = None):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.client = client or httpx.AsyncClient(timeout=20, headers={"User-Agent": "Mozilla/5.0 edge-lab"},
                                                   follow_redirects=True)
        self.last_calendar = 0.0
        self.errors: dict[str, str] = {}

    def add(self, items: list[dict], now: float) -> int:
        new = 0
        with self.conn:
            for it in items:
                key = hashlib.sha1(f"{it['source']}|{it['title']}|{it.get('link', '')}".encode()).hexdigest()
                assets, tags = tag(f"{it['title']} {it.get('summary', '')}")
                cur = self.conn.execute(
                    "INSERT OR IGNORE INTO news VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (key, now, it.get("pub_ts"), it["source"], it["kind"], it["title"], it.get("link", ""),
                     it.get("summary", ""), assets, tags))
                new += cur.rowcount
        return new

    async def _get(self, name: str, url: str, **params):
        try:
            r = await self.client.get(url, params=params or None)
            r.raise_for_status()
            self.errors.pop(name, None)
            return r
        except Exception as e:  # noqa: BLE001 — una fuente caída no para las demás
            self.errors[name] = str(e)[:120]
            return None

    async def poll(self, now: float | None = None) -> int:
        now = now or time.time()
        items: list[dict] = []
        for name, url in RSS.items():
            r = await self._get(name, url)
            if r is not None:
                try:
                    items += parse_rss(r.text, name)
                except ET.ParseError as e:
                    self.errors[name] = f"RSS no válido: {e}"
        for ann, kind in (("announcements-new-listings", "listing"), ("announcements-delistings", "delisting")):
            r = await self._get(f"okx-{kind}", OKX_ANN, annType=ann)
            if r is not None:
                for block in r.json().get("data", []):
                    for d in block.get("details", []):
                        items.append({"source": "okx", "kind": kind, "title": d["title"], "link": d.get("url", ""),
                                      "pub_ts": int(d["pTime"]) / 1000 if d.get("pTime") else None})
        for cat, kind in BINANCE_CATALOGS.items():
            r = await self._get(f"binance-{kind}", BINANCE_ANN, catalogId=cat, pageNo=1, pageSize=20)
            if r is not None:
                for a in (r.json().get("data") or {}).get("articles", []):
                    items.append({"source": "binance", "kind": kind, "title": a["title"],
                                  "link": f"https://www.binance.com/en/support/announcement/{a.get('code', '')}",
                                  "pub_ts": None})
        new = self.add(items, now)
        if now - self.last_calendar > 6 * 3600:
            r = await self._get("calendar", CALENDAR)
            if r is not None:
                self._calendar(r.json(), now)
                self.last_calendar = now
        return new

    def _calendar(self, events: list[dict], now: float) -> None:
        with self.conn:
            for e in events:
                try:
                    ts = datetime.fromisoformat(e["date"]).timestamp()
                except (KeyError, ValueError):
                    continue
                key = hashlib.sha1(f"{e.get('country')}|{e.get('title')}|{e['date']}".encode()).hexdigest()
                self.conn.execute(
                    "INSERT INTO calendar VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                    "forecast=excluded.forecast, previous=excluded.previous",
                    (key, ts, e.get("country"), e.get("title"), e.get("impact"), e.get("forecast"),
                     e.get("previous"), now))

    # --- consultas para el panel y el resumen ---------------------------------------
    def latest(self, n: int = 10) -> list[dict]:
        rows = self.conn.execute("SELECT seen_ts, pub_ts, source, kind, title, link, assets, tags FROM news "
                                 "ORDER BY seen_ts DESC, pub_ts DESC LIMIT ?", (n,))
        return [dict(r) for r in rows]

    def upcoming(self, now: float, hours: float = 36, impact: str = "High") -> list[dict]:
        rows = self.conn.execute("SELECT event_ts, country, title, impact, forecast, previous FROM calendar "
                                 "WHERE event_ts >= ? AND event_ts <= ? AND impact = ? ORDER BY event_ts",
                                 (now - 3600, now + hours * 3600, impact))
        return [dict(r) for r in rows]

    def stats(self, now: float) -> dict:
        total = self.conn.execute("SELECT COUNT(*) FROM news").fetchone()[0]
        day = self.conn.execute("SELECT COUNT(*) FROM news WHERE seen_ts >= ?", (now - 86400,)).fetchone()[0]
        return {"total": total, "last_24h": day, "errors": dict(self.errors)}

    async def close(self) -> None:
        await self.client.aclose()
        self.conn.close()
