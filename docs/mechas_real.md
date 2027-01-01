# Cazar mechas con dinero real: comprobación de riesgo (31-12-2026)

Petición del usuario: «Prepara la comprobación de riesgo para el dinero real». Esta es la lista que tiene que estar en verde antes de
la primera orden real de cazar mechas. **Nada de esto pone dinero:** el dinero real necesita un sí explícito del usuario, la estrategia
aprobada por el director y el freno `sin_dinero_real.py` en su sitio.

## 1. Lo comprobado con datos (RESULTS §211)

| # | Pregunta | Resultado | Estado |
|---|---|---|---|
| 1 | ¿Se puede comprar con poco capital? | Orden mínima en X-Perps: **BTC 4,9 $, LINK 7,4 $, AVAX 5,5 $, NEAR 2,5 $, ETH 1,6 $**; el resto < 1 $. Con un 10 % por compra hacen falta **≥ 75 $** para poder comprar LINK; con la escalera (5 % el primer tramo), **≥ 150 $**. Con 20-50 € no se podría comprar BTC, LINK ni AVAX. | ⚠️ capital mínimo ~100 $ |
| 2 | ¿Las mechas de OKX global pasan también en X-Perps? | Abril-diciembre 2026, 11 monedas: OKX global 59 compras (+1,03 % de media, ganan el 76 %); **X-Perps 46 (+0,51 %, ganan el 72 %)**. 44 de las 59 también se dan en X-Perps; 15 solo en OKX; 2 solo en X-Perps. Las mechas de X-Perps son **menos hondas** (el libro lo rellenan bots que copian el precio de fuera). | ⚠️ media ganancia |
| 3 | ¿Cuánto daría en X-Perps? | Con el 10 % por compra, esas 46 compras suman **+2,3 % en 8 meses** (unos +3-4 % al año); OKX global, +6,1 % con las mismas monedas. Pocos casos (46): mucho ruido. | ⚠️ poco |
| 4 | ¿Hay liquidez para salir? | Libro hasta un 1 % por debajo: de 4,9 M$ (BTC) a **3.400 $ (DOT)** y 44.000 $ (ARB). Para compras de 10 $ sobra en todas; DOT y ARB salen negativas en X-Perps (−0,19 % y −0,77 %, 6 compras cada una). | ✅ con tamaños pequeños |
| 5 | Peor caso por compra | Peor compra en 6,5 años: −30 %. Con 1× y margen aislado, la liquidación está casi en −100 %: no se liquida. | ✅ |
| 6 | Peor caso de la cuenta | Medido: peor día −9/−13 %, caída máxima −13/−17 %. Teórico: 10 compras abiertas a la vez que caen otro 30 % → **−30 % del capital**. | ✅ asumible si se decide |
| 7 | Peor caso de verdad | Que OKX Europe quiebre o la hackeen: se pierde lo que haya en la cuenta. **Depositar solo lo que se acepta perder.** | ℹ️ decisión del usuario |

## 2. El módulo real (escrito el 31-12, apagado)

**Hecho:** `edge_lab/wick_real.py` (`cazar_mechas_xp_real` + `OkxWickBridge`, sobre el puente de las micro), 6 tests
(`tests/test_wick_real.py`): compra post_only a −3 %, llenado, venta a mercado reduceOnly a los 60 min y su viaje; llenado a medias; orden
por debajo del mínimo de OKX; compra con precio viejo o en una moneda que usa la v16 de verdad; rechazo de post_only (no se reintenta hasta
la vela siguiente); en real, sin la aprobación del director para `cazar_mechas_xp` no arranca. Se enciende con `EDGE_MECHAS_REAL_MODE=demo`
(cuenta de prueba: 10 de las 11 monedas, falta SOL) o real; por defecto off. Capital: `EDGE_MECHAS_REAL_CAPITAL` (sin poner, el del papel).
Ensayo: `research/okx_ensayo_mechas.py [MONEDA]` (compra a −0,05 % y venta a los 2 min para no esperar una mecha).
Lo que no hace todavía: la escalera (un solo tramo por moneda) ni el freno.

**(e1) hecho (31-12, 19:52):** 5 de 5 en DOGE (compra post_only de 21 contratos llenada, venta a mercado a los 172 s, cuadre a cero). Arreglado de paso: tras un llenado, el resto por debajo de la orden mínima ya no se sigue pidiendo. **31-12, 19:49:** la v16 de prueba se paró («DOGE no cuadra: OKX +210, estrategia +0»): vio la posición del ensayo en la misma cuenta. Arreglado: cada bot de verdad ignora (ni cuadra ni opera) los contratos que usa el otro. Los ensayos siguen contando: hacerlos en una moneda que no use la v16, o con la v16 parada. **31-12, 20:05, encendidas las dos en la cuenta de prueba:** OKX rechaza con 51155 («restringido por la normativa local») algunos contratos de la cuenta de prueba (la v16 lo pidió 916 veces en 3 min) y el 1× de las 10 monedas a la vez dio «Too Many Requests». Arreglado: un contrato con 51155 se marca y no se pide más (el panel lo enseña en «bloqueadas»), y el 1× espera 15 s tras un fallo. En la cuenta de prueba la orden mínima de NEAR es de 24,9 $ (en la de verdad, 2,5 $): con 100 $ no entra. **31-12, 20:20, tras desplegar los arreglos:** las dos de prueba conectadas y sin paradas. Cazar mechas tiene puestas sus compras en BTC, ETH, XRP, DOGE y AVAX y las mueve cada minuto; OKX no deja operar en la cuenta de prueba DOT, ARB, SUI ni LINK (51155) y NEAR no llega a la orden mínima; SOL no está. La v16 de prueba: 2 contratos bloqueados y 4 rechazos en total (antes, 916 en 3 min). En la cuenta de verdad la lista de contratos restringidos puede ser otra: se verá al encenderla. **Pendiente:** (e2) encenderla en la cuenta de prueba unos días y compararla con la de papel;
(e3) el dinero real, solo con un sí del usuario y `cazar_mechas_xp` aprobada.

### Lo que se pidió al módulo (31-12)

- **El módulo de órdenes reales de cazar mechas** (`cazar_mechas_xp_real`): la misma clase que el papel, como `mm_real.py` con las micro. Reutiliza el puente de X-Perps
  (WebSocket privado, cancel-all-after por etiqueta, cuadre de posiciones, mantenimiento, `data/PARAR`). Lo propio de esta estrategia:
  1. una compra post_only por moneda a −3 % del cierre del minuto anterior, movida (amend) al cerrar cada minuto: 11 movimientos por minuto, muy por debajo del límite de OKX;
  2. si post_only la rechaza (el precio ya está por debajo al moverla), no se compra: igual que la regla, que exige que el mínimo del minuto *atraviese* el límite;
  3. llenados a medias: se vende a los 60 min lo que se haya llenado;
  4. venta a mercado reduceOnly a los 60 min; si no se llena en 15 s, se reintenta;
  5. 1× y margen aislado en cada moneda antes de su primera orden; saldo en USDC.
- **Ensayo en la cuenta de prueba** (como §184): poner, mover cada minuto, llenado, venta a los 60 min, corte de conexión.
- **Comparar la de prueba con la de papel** unos días.

## 3. Lo que decide el usuario

1. **Capital:** mínimo ~100 $ (USDC) para que entren las 11 monedas con un 10 % por compra (~150 $ para la escalera).
2. **Tamaño:** 10 % por compra, 5 %, con freno o escalera (las cuatro en papel; revisión 31-03-2027).
3. **¿X-Perps o esperar?** Lo honesto: en X-Perps la ventaja es la mitad que en OKX global (punto 2) y con 100 $ daría unos pocos dólares al año. El dinero real ahí sirve
   sobre todo para **comprobar la mecánica en una cascada de verdad**, no para ganar. Alternativa: Hyperliquid (las 20 monedas; está en papel): falta saber si sus mechas
   se parecen más a las de OKX global y si es legal y sensato usarla desde España.

**1-1-2027: monedas restringidas por OKX en la cuenta de prueba (error 51155, «normativa local»).** Cazar mechas: SUI, LINK, DOT y ARB
(de las 11 de X-Perps quedan 7). La v16: TRIA y XPL. El puente ya no repetía la orden (876e524), pero lo olvidaba en cada reinicio y
el escáner de la v16 seguía eligiéndolas (2 de sus 3 monedas). Ahora se guardan por moneda en `data/okx_restringidas_<modo>.json` y el
escáner de X-Perps no las elige, pero solo con la cuenta real. La documentación de OKX no trae ninguna forma de saberlo antes de pedir
(`/account/instruments` no dice que las quite). **Pendiente:** saber si la cuenta real tiene las mismas restricciones (el usuario puede
probar a abrir DOT o SUI en X-Perps desde la app); el archivo es aparte para el modo real.

**1-1-2027, 00:24 UTC: la cuenta REAL deja operar las 14** (BTC ETH SOL XRP DOGE SUI LINK AVAX DOT NEAR ARB TRIA XPL MINA), comprobado
con `research/okx_comprobar_real.py --si`: una compra «solo maker» por moneda un 20 % por debajo del precio, aceptada y quitada al
instante; 0 rechazos 51155, nada puesto ni ninguna posición al final (la app lo confirma: todas 0 completadas). La restricción es solo
de la cuenta de prueba. Consecuencias: el papel de cazar mechas con 11 monedas y el de la v16 con las que elija su escáner sí valen para
el dinero real; la de verdad en prueba no puede operar esas 6 monedas y, al compararla con el papel, solo cuentan las demás.
