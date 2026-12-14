"""Rejilla (grid) con distintas separaciones entre escalones: ¿dónde está el punto entre "microtransacciones"
(escalones de 0,1 %) y la rejilla lenta del laboratorio (2 %)? Velas de 5 min de Binance, 2021-2026.

Uso:  python research/grid_spacing.py <carpeta con los CSV de 5m>

Modelo: N escalones a ±20 % del precio de montaje; se empieza con ETH para los escalones de venta. Dentro de cada
vela el recorrido se supone apertura → extremo más cercano → el otro extremo → cierre; un escalón comprado no se
puede vender en la misma vela (conservador). Si el precio pasa 12 velas (1 h) fuera del rango, se rehace la
rejilla al precio actual (vendiendo/comprando a mercado). Comisiones: orden límite 0,02 % (perpetuo) u 0,08 %
(contado) por lado; rehacer la rejilla paga 0,05 %.
"""
import sys

import numpy as np
from numba import njit

sys.path.insert(0, __import__("os").path.dirname(__file__))
import ict  # noqa: E402  (carga de datos)


@njit(cache=True)
def grid_sim(o, h, l, c, spacing, width, maker, taker):
    """Cada hueco j (entre el nivel j y el j+1) tiene ETH (orden de venta en j+1) o dólares (compra en j)."""
    n = len(c)
    eq = np.empty(n)
    k = int(np.log(1 + width) / np.log(1 + spacing))
    m = 2 * k  # número de huecos
    levels = np.empty(m + 1)
    state = np.zeros(m, np.int8)
    cash = 1.0
    eth = 0.0
    qty = 0.0
    rebuild = True
    out = 0
    trips = 0
    for i in range(n):
        if rebuild:
            if eth > 0:
                cash += eth * o[i] * (1 - taker)
            eth = 0.0
            for j in range(m + 1):
                levels[j] = o[i] * (1 + spacing) ** (j - k)
            qty = cash / m / o[i]
            n_eth = 0
            for j in range(m):
                state[j] = 1 if levels[j] >= o[i] else 0
                n_eth += state[j]
            cash -= n_eth * qty * o[i] * (1 + taker)
            eth = n_eth * qty
            rebuild = False
            out = 0
        up_first = (h[i] - o[i]) < (o[i] - l[i])
        bought = np.zeros(m, np.int8)
        start = o[i]
        for leg in range(2):
            going_up = up_first if leg == 0 else not up_first
            if going_up:
                for j in range(m):
                    lv = levels[j + 1]
                    if state[j] == 1 and bought[j] == 0 and start < lv < h[i]:
                        cash += qty * lv * (1 - maker)
                        eth -= qty
                        state[j] = 0
                        trips += 1
                start = h[i]
            else:
                for j in range(m):
                    lv = levels[j]
                    if state[j] == 0 and l[i] < lv < start:
                        cash -= qty * lv * (1 + maker)
                        eth += qty
                        state[j] = 1
                        bought[j] = 1
                start = l[i]
        eq[i] = cash + eth * c[i]
        if c[i] < levels[0] or c[i] > levels[m]:
            out += 1
            if out >= 12:
                rebuild = True
        else:
            out = 0
    return eq, trips


def main(folder):
    for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):
        d = ict.load(folder, sym)
        o, h, l, c, t = (d[x].to_numpy() for x in ("o", "h", "l", "c", "t"))
        years = (t[-1] - t[0]) / 1000 / 86400 / 365.25
        bh = c[-1] / c[0]
        print(f"== {sym} ({years:.1f} años) · mantener: {bh ** (1 / years) - 1:+.1%}/año")
        for fee_name, maker in (("perpetuo 0,02 %", 0.0002), ("contado 0,08 %", 0.0008)):
            for sp in (0.001, 0.002, 0.005, 0.01, 0.02):
                eq, trips = grid_sim(o, h, l, c, sp, 0.20, maker, 0.0005)
                ann = eq[-1] ** (1 / years) - 1
                dd = (eq / np.maximum.accumulate(eq) - 1).min()
                yr = {}
                for y in range(2021, 2027):
                    m = (t >= np.datetime64(f"{y}-01-01").astype("datetime64[ms]").astype(np.int64)) & \
                        (t < np.datetime64(f"{y + 1}-01-01").astype("datetime64[ms]").astype(np.int64))
                    if m.sum():
                        e = eq[m]
                        yr[y] = round((e[-1] / e[0] - 1) * 100)
                print(f"  {fee_name} escalón {sp:.1%}: {ann:+.1%}/año · peor caída {dd:.0%} · "
                      f"{trips / years:,.0f} ciclos/año · por año {yr}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/f5")
