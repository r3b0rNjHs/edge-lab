# Papel frente a real: en qué se parecen y en qué no (revisión del 1-1-2027)

Petición del usuario: «no me puedo fiar de lo que me dices si papel != real». Esta revisión se hizo leyendo el código, no de memoria,
y se comprueba con pruebas que dan los mismos datos al bot real y a su espejo en papel (`tests/test_papel_igual_real.py`).

## 1. Lo que es idéntico (comprobado)

**Los espejos son el papel sin tocar.** `WickHunterXPerpEspejo` y `MarketMakerV16XPerpEspejo` solo cambian el nombre, el título y el
resumen; toda su lógica es la de `cazar_mechas_xp` y `market_maker_v16_xp`. Usan el mismo escáner, el mismo mercado, las mismas
velas y las mismas comisiones que el real (`edge_lab/app.py`).

**Las decisiones del real son las del papel.** Con los mismos datos, y llenando el real con la misma regla que usa el papel:

| Bot | Prueba | Resultado |
|---|---|---|
| Cazar mechas | 40 series de 2.000 minutos con mechas, 3 monedas | mismas compras (moneda, minuto, precio) y mismas ventas (minuto, precio) en las 40; tamaño igual ±2 % |
| Cazar mechas | en pausa 3.000 minutos | ninguno de los dos compra |
| Micro v16 | 400 s de cotizaciones con horquillas de 2 a 10 ticks | mismas órdenes (lado, precio, cantidad) en cada segundo |
| Micro v16 | una posición abierta mientras el precio cae | mismas órdenes de salida en cada momento; el real manda el cierre a mercado en el mismo momento y por el mismo motivo (stop) en que el papel cierra |

El tamaño de cazar mechas puede variar hasta un 2 %: el real lo decide al poner la orden (un minuto antes) con los precios de ese
momento, y el papel al llenarse.

## 2. Lo que la revisión encontró y se arregló (1-1-2027)

1. **Cazar mechas real se quedaba sin compra el minuto siguiente a cada venta.** Mandaba la venta y no ponía la compra nueva hasta la
   vela siguiente; el papel sí podía comprar ese minuto. En cascadas, que es cuando más compra, el real habría comprado menos. Ahora,
   en cuanto OKX confirma la venta, pone la compra de ese minuto al mismo precio que el papel (`wick_real.py`, `_quote_buy`). Antes del
   arreglo, la prueba daba compras distintas en 3 de 5 series; después, iguales en 40 de 40.
2. **El espejo seguía operando cuando el real no podía** (tope tocado, parado por no cuadrar con OKX, parada general, mantenimiento de
   OKX, o el real no arrancó). A partir de ahí ya no eran comparables. Ahora el mando para al espejo cada segundo mientras el real
   está bloqueado (`real_control.py`, `follow`).
3. **El espejo de la micro mandaba avisos a Telegram** como el real: llegaban duplicados. Ahora no avisa.

## 3. Lo que es distinto a propósito (y cómo se ve)

Esto no es un fallo: es lo que cuesta operar de verdad, o un freno que solo tiene sentido con dinero. Es justo lo que la comparación
real frente a espejo sirve para medir.

### Los dos bots

| Diferencia | Papel (espejo) | Real | Dónde se ve |
|---|---|---|---|
| Llenados | regla conservadora: se llena si el precio atraviesa la orden (la micro, además, simula la cola con las operaciones públicas) | los que da OKX: pueden ser a trozos, al tocar el precio o ninguno | «llenados» en la web; la tabla real frente a espejo |
| Comisiones | 0,02 % maker, 0,05 % taker, fijas | las que cobra OKX, apuntadas una a una | comisiones en la web y en el diario |
| Tamaño mínimo | cualquier cantidad | se redondea hacia abajo a contratos; si no llega a 1 contrato, no se pone | contador «bajo_minimo» |
| Saldo | cada espejo tiene su propio saldo | los dos comparten la cuenta: sin saldo libre en OKX, no se pone la orden | contador «sin_saldo» |
| Moneda ocupada | no aplica | OKX lleva una sola posición por contrato: si el otro bot tiene posición u órdenes en esa moneda, no entra | contador «ocupada» |
| Tope de pérdida | no tiene | deja de abrir y cierra lo que tiene; el espejo se para a la vez (arreglo 2) | «tocó su tope» en el mando |

### Cazar mechas

| Diferencia | Papel | Real |
|---|---|---|
| Cuándo está puesta la compra | todo el minuto, a −3 % del cierre del minuto anterior | desde ~3 s después de cerrar el minuto anterior (el bot espera la vela cerrada); en esos ~3 s sigue puesta la del minuto anterior, a −3 % de un cierre un minuto más viejo |
| Venta a los 60 min | al cierre de la vela, −0,05 % de deslizamiento supuesto | orden a mercado ~3 s después de ese cierre |

### Micro v16

| Diferencia | Papel | Real |
|---|---|---|
| Latencia | simula 0,11 s | la de verdad |
| Cierres a mercado (stop, tiempo, freno de volatilidad) | al precio del libro en ese momento | orden a mercado de OKX |
| Monedas restringidas por OKX (error 51155) | cotiza | no cotiza. En la cuenta real, 0 de 14 restringidas (comprobado el 1-1-2027) |
| Stop de respaldo en OKX (1-1-2027) | no lo tiene | una orden condicional de OKX que cierra la posición entera a mercado si el precio de marca pasa el stop del bot más 5 puntos (45 % con el stop del 40 %). Con el bot vivo no actúa, porque el bot cierra antes. Solo salta con el bot caído, y entonces el real cierra y el papel no (el papel tampoco vería nada, porque también está caído). Si salta, el bot lo apunta como un cierre a mercado más (motivo `stop_respaldo`) y avisa por Telegram |
| Parado por no cuadrar con OKX | — (el espejo se para: no abre) | quita todas sus órdenes, también las de salida; solo cierra a mercado por stop o tiempo. El espejo sigue con sus salidas normales |

## 3b. Las órdenes puestas apartan saldo en OKX, y en papel no (visto en real el 1-1-2027, 12:30)

- **Cazar mechas** deja puesta cada minuto una compra un 3 % por debajo en cada moneda (10 % del capital cada una). En OKX, a 1×, cada orden
  puesta aparta su valor entero del saldo: con 8 monedas, unos **72 $ apartados todo el tiempo**, aunque casi nunca se llenen. En papel
  esas órdenes no apartan nada. Resultado: la micro real se quedó con unos 3 $ libres y la de papel con todo.
- La micro pidió **937 órdenes en un minuto** que OKX rechazó por falta de saldo (51008): leía el saldo cada 60 s y no sabía lo que el otro
  bot había apartado. Arreglado: tras un «sin saldo» deja de pedir y vuelve a leer el saldo a los 5 s (`NO_BALANCE_CODES`, prueba
  `test_no_balance_rejection_stops_asking_until_balance_is_read`).
- Para volver a comparar sobre lo mismo: orden del mando **«igualar micro»** (botón «Igualar el papel al real» en la tarjeta). El papel
  se pone igual que el real (caja, posiciones e inventario) y lo que hizo desde que se encendió queda aparte como
  `market_maker_v16_xp_espejo__apartado_<fecha>` (no se borra). Pedido por el usuario el 1-1-2027 tras los 18 min sin saldo.
- Mientras los dos compartan el saldo, la micro real operará menos que su papel: la diferencia se verá en «Frente al papel» y no es un
  fallo de la estrategia. Cómo repartirlo lo decide el usuario (ROADMAP).

## 3c. Dentro de la micro: el papel tiene puestas más órdenes de las que caben en OKX (visto en real el 1-1-2027, 13:25-13:35)

- Con TRIA y LIT abiertas (~61 $), el real no pudo poner las compras y ventas de ~31 $ en otras monedas: 26 rechazos 51008 («Insufficient
  USDC balance») en XPL, TRIA y BICO. El papel, que no aparta saldo por sus órdenes puestas, siguió operando BICO y HOME.
- Del otro lado, en BICO a las 13:20 OKX llenó la venta entera (3.156, «suma») y el papel solo 32 (simula la cola con las operaciones
  públicas): ahí el real ganó más. Es lo esperado de un papel conservador.
- **Decisión del usuario (1-1-2027): no se cambia el espejo.** La diferencia sirve de dato para decidir si hace falta más saldo en
  real u otros ajustes. Se mide con «sin_saldo» y «rechazo.51008» del real y con el «Frente al papel» de la web.
- Sin confirmar en la documentación de OKX: si la compra y la venta de una misma moneda apartan saldo las dos o solo la mayor.

### 3d. Gemela «libro en contra» (02-01-2027, §233)

`market_maker_v16_xp_libro` quita en el mismo tick la orden del lado con el primer nivel casi vacío. En el real, cancelar en OKX tarda ~0,1 s
y se puede llenar mientras tanto; y en el real nuestra orden está en el libro (cambia el desequilibrio que se ve), en papel no. Si pasa al real,
medir cuántas órdenes se llenan después de pedir la cancelación.

## 4. En la cuenta de prueba (demo) la comparación no vale (visto el 1-1-2027)

La demo de OKX tiene su propio libro de órdenes, distinto del mercado de verdad, y muchos menos contratos. El espejo usa los precios
de verdad, así que en demo el real y el espejo no se pueden comparar:
- **Precios rotos:** a las 10:00 del 1-1-2027, DOGE tuvo en la demo un mínimo de 0,00004 y un máximo de 11,50 en el mismo minuto.
  Cazar mechas real (demo) compró a 0,045 y ganó 0,35 $ a la hora. En el mercado de verdad, DOGE no bajó de 0,0464: el espejo y el
  papel acertaron al no comprar.
- **Contratos:** la demo tiene 69 X-Perps y el mercado de verdad 275. De las 8 monedas en las que operó el espejo de la micro esa mañana,
  en la demo solo existían TRIA y XPL, y las dos estaban restringidas allí (51155). Por eso la micro real (demo) no hizo ninguna operación
  y su espejo hizo 20.
- Al pasar a real, lo de la demo se aparta (`mm_real.start_mode`) y el bot empieza de cero: no se mezcla con el dinero de verdad.

Con dinero real, el libro es el mismo que ve el espejo, así que la comparación sí vale desde el primer minuto.

## 5. Cómo se comprueba en marcha

- La pestaña Dinero real enseña, para cada bot, el real y su espejo lado a lado, con la diferencia.
- El diario (`data/real_diario/<bot>/<día>.jsonl`) apunta cada orden, respuesta, llenado, saldo, cuadre y orden del mando.
- Los contadores `bajo_minimo`, `sin_saldo`, `ocupada` y `sin_apalancamiento_1x` dicen cuántas veces el real no hizo lo que el papel
  por una de las razones de arriba. Si el real y su espejo se separan y ningún contador lo explica, es un fallo que hay que buscar.
