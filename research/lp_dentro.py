"""Comisiones de dentro del rango (feeGrowthInside) frente al contador global en los fondos de dólares (§89, 23-12-2026).
Lee ticks() de los extremos reales más cercanos a ±0,5 % al principio y al final de cada mitad. Necesita la caché de
research/lp_pares.py --juego dolares en la ruta de abajo."""
import sys, json, math, httpx, time
sys.path.insert(0, 'research'); sys.path.insert(0, '.')
import lp_historia as H
from edge_lab.strategies.liquidity import liquidity_for_value, fees_from_growth
SEL_TICKS = "0xf30dba93"
def enc(t): return hex(t % (1 << 256))[2:].rjust(64, "0")
def call(pool, data, b):
    for k in range(10):
        try:
            r = httpx.post(H.RPCS[0], json={"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                                            "params": [{"to": pool, "data": data}, hex(b)]}, timeout=30).json()
            if "result" in r: return r["result"]
        except Exception: pass
        time.sleep(1 + k)
def ticks(pool, t, b):
    r = call(pool, SEL_TICKS + enc(t), b)[2:]
    w = [r[i:i + 64] for i in range(0, len(r), 64)]
    return int(w[0], 16), int(w[2], 16), int(w[3], 16), int(w[7], 16)  # liquidityGross, fgo0, fgo1, initialized
def slot_tick(pool, b):
    r = call(pool, H.SEL_SLOT0, b)[2:]
    return H._int(r[64:128], signed=True)
def glob(pool, b):
    return H._int(call(pool, H.SEL_FG0, b)[2:]), H._int(call(pool, H.SEL_FG1, b)[2:])
def find_init(pool, t, b0, b1, step):
    for k in range(0, 80):
        tt = t + step * k
        a, c = ticks(pool, tt, b0), ticks(pool, tt, b1)
        if a[3] and c[3]: return tt
        time.sleep(0.1)
def inside(pool, lo, hi, b):
    g0, g1 = glob(pool, b); cur = slot_tick(pool, b)
    _, l0, l1, _ = ticks(pool, lo, b); _, u0, u1, _ = ticks(pool, hi, b)
    b0_ = l0 if cur >= lo else g0 - l0; b1_ = l1 if cur >= lo else g1 - l1
    a0 = u0 if cur < hi else g0 - u0; a1 = u1 if cur < hi else g1 - u1
    return (g0 - b0_ - a0) % 2**256, (g1 - b1_ - a1) % 2**256, (g0, g1), cur
for name, pool, d0, d1, f in (("USDC/USDT", "0xd56da2b74ba826f19015e6b7dd9dae1903e85da1", 6, 6, "0xd56da2b7"),
                              ("DAI/USDC", "0xc18f50d6a832f12f6dcaaeee8d0c87a65b96787e", 18, 6, "0xc18f50d6")):
    rows = json.load(open(f'/tmp/claude-0/s/497661298088/scratchpad/lpd/{f}/lp_365_1797724800.json'))
    for seg, (ra, rb) in (("1.ª mitad", (rows[0], rows[len(rows)//2])), ("2.ª mitad", (rows[len(rows)//2], rows[-1]))):
        b0, b1 = ra["b"], rb["b"]
        p = ra["p"]; praw = p * 10 ** (d1 - d0)
        tc = round(math.log(praw) / math.log(1.0001))
        for w in (0.005,):
            dt = round(math.log(1 + w) / math.log(1.0001))
            lo = find_init(pool, tc - dt, b0, b1, -1); hi = find_init(pool, tc + dt, b0, b1, +1)
            i0 = inside(pool, lo, hi, b0); i1 = inside(pool, lo, hi, b1)
            plo = 1.0001 ** lo / 10 ** (d1 - d0); phi = 1.0001 ** hi / 10 ** (d1 - d0)
            L = liquidity_for_value(100, p, plo, phi)
            fe, fu = fees_from_growth(L, (i1[0] - i0[0]) % 2**256, (i1[1] - i0[1]) % 2**256, d0, d1)
            ge, gu = fees_from_growth(L, (i1[2][0] - i0[2][0]) % 2**256, (i1[2][1] - i0[2][1]) % 2**256, d0, d1)
            print(f"{name} {seg}: rango real {plo:.5f}-{phi:.5f} (pedido ±{w:.1%}) · tick al final {i1[3]} dentro={lo <= i1[3] < hi} · "
                  f"comisiones DENTRO del rango {fe * p + fu:.2f} $ · con el contador global {ge * p + gu:.2f} $", flush=True)
