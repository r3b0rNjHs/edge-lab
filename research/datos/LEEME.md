# research/datos: datos pequeños que tardan en rehacerse (1-1-2027)

Guardados aquí porque en el contenedor de Claude se pierden al cerrar la sesión (decisión del usuario, 1-1-2027). Solo archivos
pequeños (todo junto ~1,3 MB); lo grande va en el VPS o en edge-lab-backup (`docs/datos.md`). Al añadir uno, apuntarlo aquí y allí.

| Archivo | Qué es | Lo hizo | Lo usan |
|---|---|---|---|
| `lev_okx_ctx.npz` | Compras de cazar mechas en OKX 2023-26 (20 monedas de hoy): ts, moneda, k, resultado neto, peor caída, contexto (btc15, prior30…) | `research/mechas_apalancadas.py` | `mechas_apalancadas.py`, `mechas_techo.py` (§219), `prop_mechas.py` (§218) |
| `lev_bnhist_ctx.npz` | Lo mismo con Binance 2023-26 | igual | igual |
| `lev_bn2020_ctx.npz` | Lo mismo con Binance 2020-22 (prueba de estrés) | igual | igual |
| `acc15.csv` | Rentabilidad diaria de la cartera de las 7 acciones con filtro a 1,5×, 2011-2026 (§201) | `research/apalancamiento_acciones.py` | `plan_montecarlo.py`, `plan_real.py` |
| `v16_daily.json` | Resultado diario (%) de la micro v16 en el simulador por tramo (jj, sep, on, dic de 2026) (§202) | el simulador (`research/mm_dinamica/`) | `plan_montecarlo.py`, `plan_real.py`, `plan_web.py` |
| `btc_1h_okx.txt.gz` | Precio de BTC por horas de OKX (BTC-USDT): «ms apertura cierre» por línea, 03-06-2026 → 02-01-2027 (§228) | API pública de OKX (`history-candles`, 02-01-2027) | `mm-exposicion-btc`, `seguro-caida-general` |
| `comision_jj/*_jj_A0.pkl.gz` | Resultados del simulador de la v16 en junio-julio con comisión normal (base), sin comisión (cero), con la latencia de Lighter (lighter) y con spread ≥ 8 pb (lighter8) (§229) | contenedor de Claude, 02-01-2027 | `verificar.py` (descomprimir antes) |
| `btc_dvol_1h.json.gz` | DVOL (volatilidad implícita) y precio horario de BTC de Deribit, 04-2021 a 01-2027 (§220) | `research/opciones_put_spread.py bajar` | `opciones_put_spread.py simular research/datos` |

Uso: pasar `research/datos` como carpeta, p. ej. `python research/mechas_techo.py research/datos` o `python research/plan_real.py research/datos`.
