"""Datos diarios (apertura, máximo, mínimo, cierre) de todos los mercados del escáner, en research/work/scanner/.

Fuentes gratuitas:
- Yahoo Finance: ETFs, índices, futuros y divisas (historia larga).
- Binance (data.binance.vision, ya descargado con research/download_data.sh): cripto al contado.
- Hyperliquid (research/hl_fetch.py): perpetuos de acciones, índices y materias primas (historia corta).

Uso: python -m research.scanner.data [carpeta_binance_diario] [carpeta_hl]
"""

from __future__ import annotations

import glob
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import pandas as pd

OUT = os.path.join(os.path.dirname(__file__), "..", "work", "scanner")

# símbolo de Yahoo -> (nombre, clase de activo, cómo se operaría)
ROUND4 = [(t, t, t) for t in ("MRNA", "PANW", "BE", "WDC", "BABA", "BB", "LITE", "LLY", "AAOI", "NFLX", "CRWD",
                                "GME", "IBM", "COST", "IREN", "RKLB", "HIMS", "ARM", "SOXL", "SOXS", "TQQQ", "KORU")] + [
    ("000660.KS", "SK Hynix", "SKHX"), ("005930.KS", "Samsung", "SMSN"), ("005380.KS", "Hyundai", "HYUNDAI"),
    ("9984.T", "SoftBank", "SOFTBANK")]
YAHOO = {
    # índices de EE. UU. y sectores (ETF como referencia; se operaría con micro futuros del CME o el ETF)
    "SPY": ("S&P 500", "indice", "CME MES / ETF"), "QQQ": ("Nasdaq-100", "indice", "CME MNQ / ETF"),
    "IWM": ("Russell 2000", "indice", "CME M2K / ETF"), "DIA": ("Dow Jones", "indice", "CME MYM / ETF"),
    "XLE": ("Energía EE. UU.", "sector", "ETF"), "XLF": ("Financieras EE. UU.", "sector", "ETF"),
    "XLK": ("Tecnología EE. UU.", "sector", "ETF"), "XLV": ("Salud EE. UU.", "sector", "ETF"),
    "XLU": ("Utilities EE. UU.", "sector", "ETF"), "VNQ": ("Inmobiliario EE. UU.", "sector", "ETF"),
    # resto del mundo
    "^GDAXI": ("DAX", "indice", "Eurex FDXS"), "^STOXX50E": ("Euro Stoxx 50", "indice", "Eurex FSXE"),
    "^IBEX": ("IBEX 35", "indice", "MEFF mini"), "^FTSE": ("FTSE 100", "indice", "ICE / CFD"),
    "^N225": ("Nikkei 225", "indice", "CME / OSE micro"), "^HSI": ("Hang Seng", "indice", "HKEX mini"),
    "EEM": ("Emergentes", "indice", "ETF"), "EWZ": ("Brasil", "indice", "ETF"), "FXI": ("China", "indice", "ETF"),
    "EWY": ("Corea", "indice", "ETF / Hyperliquid"),
    "^FCHI": ("CAC 40", "indice", "Euronext micro CAC"), "^AEX": ("AEX (Países Bajos)", "indice", "Euronext"),
    "^SSMI": ("SMI (Suiza)", "indice", "Eurex"), "FTSEMIB.MI": ("FTSE MIB (Italia)", "indice", "IDEM mini"),
    "^OMX": ("OMX 30 (Suecia)", "indice", "Nasdaq Nordic"), "^KS11": ("KOSPI (Corea)", "indice", "KRX mini"),
    "^TWII": ("Taiwán", "indice", "TAIFEX mini"), "^AXJO": ("ASX 200 (Australia)", "indice", "ASX"),
    "^NSEI": ("Nifty 50 (India)", "indice", "NSE / SGX"), "^BVSP": ("Bovespa (Brasil)", "indice", "B3 mini"),
    "^MXX": ("IPC (México)", "indice", "MexDer"), "^GSPTSE": ("TSX (Canadá)", "indice", "TMX"),
    "^STI": ("STI (Singapur)", "indice", "SGX"),
    "XLI": ("Industriales EE. UU.", "sector", "ETF"), "XLP": ("Consumo básico EE. UU.", "sector", "ETF"),
    "XLY": ("Consumo discrecional EE. UU.", "sector", "ETF"), "XLB": ("Materiales EE. UU.", "sector", "ETF"),
    "SMH": ("Semiconductores", "sector", "ETF"), "IBB": ("Biotecnología", "sector", "ETF"),
    "KRE": ("Bancos regionales EE. UU.", "sector", "ETF"), "GDX": ("Mineras de oro", "sector", "ETF"),
    # bonos
    "TLT": ("Bonos EE. UU. 20 años", "bonos", "CME micro / ETF"), "IEF": ("Bonos EE. UU. 7-10 años", "bonos", "ETF"),
    "HYG": ("Bonos high yield", "bonos", "ETF"), "LQD": ("Bonos corporativos", "bonos", "ETF"),
    "EMB": ("Bonos emergentes", "bonos", "ETF"), "SHY": ("Bonos EE. UU. 1-3 años", "bonos", "ETF"),
    "ZN=F": ("Futuro bono 10 años EE. UU.", "materia_fin", "CME ZN / micro"),
    # materias primas (futuros continuos)
    "GC=F": ("Oro", "materia", "CME MGC"), "SI=F": ("Plata", "materia", "CME SIL"),
    "CL=F": ("Petróleo WTI", "materia", "CME MCL"), "NG=F": ("Gas natural", "materia", "CME QG"),
    "HG=F": ("Cobre", "materia", "CME MHG"), "ZC=F": ("Maíz", "materia", "CME XC"),
    "ZW=F": ("Trigo", "materia", "CME XW"), "ZS=F": ("Soja", "materia", "CME XK"),
    "PL=F": ("Platino", "materia", "NYMEX PL"), "PA=F": ("Paladio", "materia", "NYMEX PA"),
    "KC=F": ("Café", "materia", "ICE KC"), "SB=F": ("Azúcar", "materia", "ICE SB"), "CC=F": ("Cacao", "materia", "ICE CC"),
    "CT=F": ("Algodón", "materia", "ICE CT"), "LE=F": ("Ganado vivo", "materia", "CME LE"),
    "HE=F": ("Cerdo", "materia", "CME HE"), "RB=F": ("Gasolina", "materia", "NYMEX RB"),
    "HO=F": ("Gasóleo", "materia", "NYMEX HO"), "BZ=F": ("Brent", "materia", "ICE Brent"),
    # ronda 3 (14-12-2026): acciones de EE. UU. con perpetuo líquido en Hyperliquid (xyz, >= 4 M$/día),
    # operables con 100 € igual que el IBS del Nasdaq-100
    **{t: (t, "accion", "Hyperliquid xyz:" + t) for t in (
        "NVDA", "MU", "GOOGL", "META", "TSLA", "AAPL", "INTC", "ORCL", "AMD", "MSFT", "AMZN", "MSTR", "MRVL",
        "TSM", "AVGO", "COIN", "PLTR", "HOOD", "DELL", "NET")},
    # ronda 4 (17-12-2026, idea escaner-ronda4-xyz): subyacentes nuevos de xyz con >= 1 M$/día
    **{t: (n, "accion", "Hyperliquid xyz:" + x) for t, n, x in ROUND4},
    # índice de volatilidad: solo como señal para la familia «VIX alto» (no se opera)
    "^VIX": ("VIX", "señal", "—"),
    # divisas
    "EURUSD=X": ("EUR/USD", "divisa", "CME M6E"), "GBPUSD=X": ("GBP/USD", "divisa", "CME M6B"),
    "USDJPY=X": ("USD/JPY", "divisa", "CME MJY"), "AUDUSD=X": ("AUD/USD", "divisa", "CME M6A"),
    "USDCHF=X": ("USD/CHF", "divisa", "CME MSF"), "USDCAD=X": ("USD/CAD", "divisa", "CME MCD"),
    "NZDUSD=X": ("NZD/USD", "divisa", "CME 6N"), "EURJPY=X": ("EUR/JPY", "divisa", "CME"),
    "EURGBP=X": ("EUR/GBP", "divisa", "CME"), "USDMXN=X": ("USD/MXN", "divisa", "CME 6M"),
}


def yahoo(sym: str) -> pd.DataFrame:
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}"
           "?interval=1d&period1=0&period2=9999999999")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for i in range(5):
        try:
            d = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
            break
        except Exception:  # noqa: BLE001
            time.sleep(2 ** i)
    else:
        raise RuntimeError(sym)
    q = d["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close")},
                      index=pd.to_datetime(d["timestamp"], unit="s").normalize())
    df = df[~df.index.duplicated(keep="last")].dropna()
    return df[(df > 0).all(axis=1)]


def binance(folder: str) -> dict[str, pd.DataFrame]:
    out = {}
    syms = sorted({os.path.basename(f).split("-1d-")[0] for f in glob.glob(os.path.join(folder, "*-1d-*.csv"))})
    for s in syms:
        if s in ("LUNAUSDT", "FTTUSDT"):  # colapsos y relistados: series rotas
            continue
        frames = []
        for f in sorted(glob.glob(os.path.join(folder, f"{s}-1d-*.csv"))):
            x = pd.read_csv(f, header=None, usecols=range(5))
            x = x[pd.to_numeric(x[0], errors="coerce").notna()].astype(float)
            frames.append(x)
        x = pd.concat(frames)
        ms = x[0].where(x[0] < 1e14, x[0] / 1000)  # Binance pasó a microsegundos en 2025
        x.index = pd.to_datetime(ms, unit="ms").dt.normalize()
        df = x[[1, 2, 3, 4]].set_axis(["open", "high", "low", "close"], axis=1)
        out[s.replace("USDT", "")] = df[~df.index.duplicated()].sort_index()
    return out


def hyperliquid(folder: str, min_days: int = 200) -> dict[str, pd.DataFrame]:
    out = {}
    for f in glob.glob(os.path.join(folder, "xyz_*.json")):
        d = json.load(open(f))
        k = d.get("daily") or []
        if len(k) < min_days:
            continue
        df = pd.DataFrame(k, columns=["t", "open", "close", "v"])
        df.index = pd.to_datetime(df.t, unit="ms").dt.normalize()
        df["high"] = df[["open", "close"]].max(axis=1)  # las velas guardadas no traen máximo/mínimo
        df["low"] = df[["open", "close"]].min(axis=1)
        out["HL:" + os.path.basename(f)[4:-5]] = df[["open", "high", "low", "close"]]
    return out


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    meta = {}
    for sym, (name, cls, how) in YAHOO.items():
        try:
            df = yahoo(sym)
        except RuntimeError:
            print("sin datos:", sym)
            continue
        df.to_csv(os.path.join(OUT, sym.replace("^", "_").replace("=", "_") + ".csv"))
        meta[sym] = {"name": name, "class": cls, "trade": how, "source": "yahoo",
                     "file": sym.replace("^", "_").replace("=", "_") + ".csv"}
        print(f"{sym:10s} {len(df):6d} días desde {df.index[0]:%Y-%m-%d}")
    if len(sys.argv) > 1:
        for sym, df in binance(sys.argv[1]).items():
            df.to_csv(os.path.join(OUT, f"crypto_{sym}.csv"))
            meta[sym] = {"name": sym, "class": "cripto", "trade": "OKX contado / perpetuo", "source": "binance",
                         "file": f"crypto_{sym}.csv"}
            print(f"{sym:10s} {len(df):6d} días desde {df.index[0]:%Y-%m-%d}")
    if len(sys.argv) > 2:
        for sym, df in hyperliquid(sys.argv[2]).items():
            fn = sym.replace(":", "_") + ".csv"
            df.to_csv(os.path.join(OUT, fn))
            meta[sym] = {"name": sym, "class": "hyperliquid", "trade": "Hyperliquid", "source": "hyperliquid", "file": fn}
    json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1, ensure_ascii=False)
    print(len(meta), "mercados")


XPERP_COSTS = os.path.join(os.path.dirname(__file__), "xperp_costs.json")


def add_xperps() -> None:
    """Ronda 6 (idea escaner-ronda6-xperps): subyacentes de las X-Perps de OKX Europe como mercados XP_<moneda>,
    con el coste de la foto guardada en xperp_costs.json. Reutiliza el CSV si el subyacente ya está descargado."""
    meta_f = os.path.join(OUT, "meta.json")
    meta = json.load(open(meta_f))
    xp = json.load(open(XPERP_COSTS))["xperps"]
    files = {s: m["file"] for s, m in meta.items() if m.get("source") == "yahoo"}
    done = {}
    for coin, x in sorted(xp.items()):
        sym = x["yahoo"]
        if sym not in files and sym not in done:
            try:
                df = yahoo(sym)
            except RuntimeError:
                print("sin datos en Yahoo:", coin, sym)
                continue
            if len(df) < 250:
                print("historia corta:", coin, sym, len(df))
                continue
            fn = "xp_" + sym.replace("^", "_").replace("=", "_") + ".csv"
            df.to_csv(os.path.join(OUT, fn))
            done[sym] = fn
        fn = files.get(sym) or done.get(sym)
        if fn:
            cls = "materia" if x["cat"] == "4" else "accion"
            meta["XP_" + coin] = {"name": f"{coin} (X-Perp, {sym})", "class": cls, "source": "yahoo", "file": fn,
                                  "trade": "OKX Europe " + x["inst"], "underlying": sym}
    json.dump(meta, open(meta_f, "w"), indent=1, ensure_ascii=False)
    print(sum(k.startswith("XP_") for k in meta), "mercados X-Perp")


def add_fx(backup: str) -> None:
    """Ronda 5 (idea divisas-hl): divisas de Dukascopy recogidas por el VPS, en velas diarias con corte a las
    21:00 UTC. Uso: python -m research.scanner.data --fx ~/edge-lab-backup (añade a meta.json sin bajar lo demás)."""
    from research.externos import fx_daily, fx_hourly
    meta = json.load(open(os.path.join(OUT, "meta.json")))
    names = {"EURUSD": "EUR/USD", "USDJPY": "USD/JPY", "GBPUSD": "GBP/USD"}
    perps = {"EURUSD": "xyz:EUR", "USDJPY": "xyz:JPY", "GBPUSD": "xyz:GBP"}
    for pair, name in names.items():
        df = fx_daily(fx_hourly(backup, pair))
        if df.empty:
            print("sin datos:", pair)
            continue
        sym = "DK_" + pair
        df.to_csv(os.path.join(OUT, sym + ".csv"))
        meta[sym] = {"name": name + " (Dukascopy)", "class": "divisa_hl", "trade": "Hyperliquid " + perps[pair],
                     "source": "dukascopy", "file": sym + ".csv"}
        gap = (df.open / df.close.shift(1) - 1).abs().median() * 1e4
        print(f"{sym:10s} {len(df):6d} días desde {df.index[0]:%Y-%m-%d} · hueco mediano apertura/cierre previo {gap:.2f} pb")
    json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--fx":
        add_fx(sys.argv[2])
    elif len(sys.argv) > 1 and sys.argv[1] == "--xperps":
        add_xperps()
    else:
        main()
