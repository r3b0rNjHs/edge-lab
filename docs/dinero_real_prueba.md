# Prueba con dinero real: cazar mechas + microtransacciones v16 (1-1-2027)

Decisión del usuario (1-1-2027): «100 total, sin escalones, controlando el uso del capital total que haya en cuenta para que ambas
estrategias convivan, y anotando los datos de lo que va pasando para poder analizarlo». Es una **prueba de ejecución**: ninguna de las
dos ha pasado todavía las reglas de éxito del README. El usuario la autoriza a sabiendas, con la variable `EDGE_REAL_PRUEBA`; el director
sigue sin aprobarlas.

## Reglas, fijadas antes de empezar (no se cambian a la vista de resultados)

| | Cazar mechas (X-Perps) | Microtransacciones v16 (X-Perps) |
|---|---|---|
| Capital | todo el saldo (~105 $) | todo el saldo (~105 $) |
| Parte de la cuenta que puede usar | 100 % (cupo 100) | 100 % (cupo 100) |
| Tope de pérdida: deja de abrir y solo cierra | 26 $ (−25 %; usuario, 1-1-2027) | 17 $ (−16 %; usuario, 1-1-2027) |
| Freno de 5 compras por hora | no (usuario, 1-1-2027; §208: gana ~40 % más, con el doble de caída) | — |
| Primera revisión | a los 30 llenados | a los 30 llenados |
| Revisión final | 31-03-2027 | 31-03-2027 |

- **Saldo compartido** (decisión del usuario, 1-1-2027: «ambas usan el 100 % del capital y operan si tienen capital disponible, si no,
  no pueden y ya está; así tenemos el máximo rendimiento posible del dinero»). Sustituye al reparto 50/50 y al de 75 $ + el resto.
  - Cada bot cree tener toda la cuenta. Cazar mechas compra por el 10 % de lo que vale (~10,5 $; entran las 11 monedas). La micro decide
    cada lote así: el 90 % de lo que vale ahora, repartido entre todas las monedas en juego (las elegidas y las que ya tienen posición),
    sin pasar de lo que le queda libre ni de 1/3. Con ~105 $, como mucho ~31 $ por moneda, y casi siempre bastante menos: en papel
    (100 $, 1-1-2027) sus 20 últimas operaciones fueron de 6,4 $ de mediana y 11 $ como mucho (se llena a trozos y tenía 6 monedas en
    juego), y de media tiene en posiciones el 49 % del capital.
  - Antes de cada orden, el puente mira el saldo libre de OKX: si no llega, no la pone (contador «sin_saldo»).
  - **Lo que hay que vigilar:** la micro tiene órdenes puestas todo el día y OKX aparta saldo para ellas, además del que tiene en
    posiciones (de media, la mitad). Lo normal es que a cazar mechas le quede sitio para sus compras de ~10 $, pero en una caída fuerte
    la micro también se llena y puede no quedar saldo libre: gana quien llega primero. Si en las primeras semanas el contador «sin_saldo» de cazar
    mechas sube en los días de caída, se le da prioridad (la micro deja libre lo de un par de compras de cazar mechas).
  - Los espejos en papel tienen cada uno su propio saldo: no reproducen esa competencia. Lo que se separe por eso no es coste de operar.
  - El resultado de cada bot es el suyo; el de la cuenta es la suma de los dos sobre el saldo (~105 $).
  - Topes: el mismo % que en el reparto 50/50 (decisión del usuario, 1-1-2027). Entre los dos pueden perder hasta 43 $ (~41 % de la
    cuenta) antes de pararse.
- Margen aislado a 1×, sin apalancamiento. Lo más que se puede perder es lo que hay metido en cada posición, y el tope corta antes.
- Cuando un bot llega a su tope, cierra lo que tenga y se para. **No vuelve a abrir solo**, aunque se reinicie; lo rearma el usuario
  (ver abajo).
- Cada uno tiene su **espejo en papel** (`cazar_mechas_xp_espejo`, `market_maker_v16_xp_espejo`): misma regla y mismo capital.
  Lo que se separe el real de su espejo es lo que cuesta operar de verdad.

**Papel frente a real:** qué es idéntico, qué se arregló y qué es distinto a propósito, con sus pruebas, en `docs/papel_vs_real.md`.

**La pestaña Dinero real de la web (ordenada el 1-1-2027 a petición del usuario):** arriba, si es dinero real o de prueba, la cuenta,
el resultado real frente al papel y los botones de emergencia. Después, una tarjeta por bot con todo lo suyo: estado (uno solo, juntando el
mando y la conexión con OKX), números, sus botones y la curva real frente al papel; el detalle va plegado. Al final, plegado, lo que no es
de la prueba (los ensayos de órdenes de las IBS, el director y la cartera de ventajas).

## Quién opera y cómo

- Opera **el bot del VPS** (el proceso `edge-lab` de PM2), no una persona ni Claude. Manda las órdenes a OKX Europe con la clave real
  del `.env` (sin permiso de retiro).
- Las dos estrategias deciden exactamente igual que en papel. La diferencia es que los llenados, las comisiones y el precio los pone
  OKX de verdad.
- Cazar mechas compra «solo maker» a −3 % del minuto anterior en monedas grandes y vende a mercado a los 60 min. La micro pone
  compras y ventas «solo maker» alrededor del precio en las monedas que elige su escáner.
- Los dos bots comparten la cuenta. Ninguno toca los contratos del otro: la micro no entra en monedas con una posición o una orden de
  cazar mechas.
- Claude **no puede** encenderlo ni tocar el VPS: el freno `.claude/hooks/sin_dinero_real.py` lo impide. Lo enciende el usuario.

## Qué pasa si…

- **Hay un despliegue nuevo (el agente cada 2 h como mucho, nunca entre 20:45 y 23:10 UTC).** Antes de apagarse, cada bot quita sus
  órdenes puestas. Las posiciones abiertas se quedan en OKX, y su registro queda guardado en el disco del bot. Al volver, unos segundos
  después, vuelve a quitar lo que quedara, comprueba que sus posiciones cuadran con las de OKX y sigue donde estaba. Por ejemplo, la
  venta de los 60 min de cazar mechas sale al volver si ya tocaba.
- **El bot se cuelga o se cae el VPS.** OKX quita solo todas sus órdenes a los 30 s («cancel-all-after»: el bot renueva ese aviso cada
  10 s y, si deja de hacerlo, OKX cancela). PM2 lo vuelve a arrancar a los 5 s, y también si pasa de 600 MB de memoria. Las posiciones
  abiertas siguen en OKX hasta que el bot vuelva. A 1× no hay liquidación. **Stop de respaldo (micro, 1-1-2027):** cada posición de la micro
  tiene además en OKX un stop que la cierra entera a mercado si el precio de marca se aleja un 45 % de la entrada (el bot cierra al 40 %),
  así que aunque el bot no esté, la pérdida de una posición tiene techo. Se ve en OKX, en la columna «TP | SL», y en la web. No aparta saldo.
  No tocarlo a mano: si se quita, el bot lo vuelve a poner a los 30 s. Cazar mechas no lo tiene (no tiene stop). Si el VPS entero se cae
  mucho rato, el usuario puede cerrar a mano en la app de OKX.
- **Algo no cuadra (OKX dice una posición y el bot otra, dos veces seguidas).** El bot se para, quita sus órdenes y avisa por
  Telegram. No cierra posiciones por su cuenta: hay que mirar qué pasó.
- **OKX anuncia un mantenimiento.** Quita las órdenes 10 min antes y no pone nada hasta 1 min después.
- **Sin saldo o sin cupo.** Si la entrada no cabe en su parte de la cuenta o en el USDC libre, no se pide. Se cuenta como `sin_cupo`
  o `sin_saldo` en el panel.
- **Parada de emergencia.** Escribe `/parar` al bot de Telegram.

## Lo que queda apuntado para analizar

- `data/real_diario/<estrategia>/<día>.jsonl` en el VPS: cada orden mandada y la respuesta de OKX, cada cambio de estado y llenado
  (precio, cantidad, comisión, maker o taker), el saldo cada minuto, cada cuadre con OKX, el tope y las paradas.
- El agente copia cada día cerrado a edge-lab-backup, en `externos/real_diario/`. Desde ahí se compara con el espejo de papel.
- La web, pestaña **Dinero real**, lo enseña en vivo: cuenta, cupo, tope, curva real frente a papel, posiciones y llenados.

## El mando (1-1-2027, petición del usuario: «un comando con parámetros… y un panel de control en la webapp»)

Todo lo que no es el permiso se maneja con el mando (`edge_lab/real_control.py`), por tres puertas con las mismas reglas:

- **Web**, pestaña Dinero real, panel «Mando». Pide la clave del mando (`EDGE_MANDO_CLAVE`) además de la contraseña de la web.
- **Comando en el VPS**: `sudo -u deploy bash -lc 'cd ~/edge-lab && .venv/bin/python -m edge_lab.real <orden>'`.
- **Telegram**: `/estado_real`, `/pausar_real [mechas|micro]`, `/parar_real [mechas|micro]`, `/reanudar_real [mechas|micro]`.
  Sin bot, la orden va a los dos. Por Telegram solo se puede lo que no sube el riesgo, y reanudar.

| Orden | Qué hace |
|---|---|
| `estado` | cómo está cada bot |
| `encender <bot> --capital 50 --cupo 50 --tope 12.5` | empieza a operar, con su capital ($), su parte de la cuenta (%) y su tope de pérdida ($). Solo la primera vez: después, reanudar, aportar o retirar |
| `pausar <bot\|todo>` | no abre nada nuevo; sigue vigilando y cerrando lo abierto |
| `parar <bot\|todo>` | quita sus órdenes y no hace nada más (las posiciones siguen abiertas; los stops a mercado siguen funcionando) |
| `parar <bot\|todo> --cerrar --si` | además, vende todo a mercado |
| `reanudar <bot\|todo>` | vuelve a operar tras una pausa o una parada (también tras una parada por no cuadrar: si sigue sin cuadrar, se vuelve a parar) |
| `aportar <bot> <$>` / `retirar <bot> <$>` | le suma o le quita capital; el tope se cuenta desde el capital nuevo. No mueve dinero de OKX |
| `tope <bot> <$>` / `cupo <bot> <%>` | cambia una regla |
| `rearmar <bot>` | deja volver a abrir a un bot que tocó su tope |
| `diario <bot> [n]` | las últimas n líneas del diario |

- En real, cada bot **empieza apagado**. No opera hasta «encender», aunque el `.env` tenga el permiso.
- El estado del mando se guarda: sigue igual tras un despliegue o un reinicio.
- Cada orden queda en el historial del mando (se ve en la web), en el diario del bot, en el registro y en Telegram
  («🎛️ Mando (web) · …»). Al analizar se sabe cuándo cambió cada regla.
- **El espejo sigue al real**: opera solo cuando el real opera; al encender empieza con el mismo capital; al aportar o retirar recibe
  lo mismo; al parar y cerrar, cierra también.
- **Seguridad del panel:**
  - la web sigue detrás de su contraseña;
  - cada orden lleva además la clave del mando en una cabecera propia, y otra página no puede mandarla desde tu navegador;
  - con 5 claves mal en 10 min, el panel se cierra 30 min y avisa por Telegram;
  - el servidor del mando solo escucha dentro del VPS (127.0.0.1:8790); Caddy le pasa `/api/`.
- **El permiso de dinero real no lo da el mando.** Se queda en el `.env`, y el freno de `.claude/hooks/sin_dinero_real.py` impide que
  Claude lo ponga.

### Lo que salió en la revisión de punta a punta (1-1-2027)

- **Parada general.** `/parar` en Telegram, o el vigilante, para los dos bots aunque el mando diga «operando». El panel y `estado`
  lo enseñan («parada general»). Solo se quita con `/reanudar` en Telegram: «reanudar» del mando no la quita.
- **Si un bot no pudo arrancar** (p. ej. la clave mal), «reanudar» no lo reanuda: se arregla la causa y se reinicia el bot
  (`sudo -u deploy pm2 restart edge-lab`), para que pase sus comprobaciones de arranque.
- **Cazar mechas con 50 $ compraba de 5 $ en 5 $** (el 10 %): un contrato de LINK (≈ 7,2 $) o de AVAX (≈ 5,3 $) no cabía. **Decidido
  (usuario, 1-1-2027): saldo compartido**, compras de ~10,5 $; entran las 11 monedas.
- **Si el panel de la web no arranca** (clave de menos de 12 caracteres o puerto ocupado), llega un aviso por Telegram; el comando del
  VPS y Telegram siguen funcionando.

## Para encenderlo (lo hace el usuario en el VPS, una sola vez)

1. Saldo en la cuenta de futuros de OKX Europe: ~105 USDC (hecho el 1-1-2027: 105,27).
2. El permiso y la clave del mando, en el `.env` del VPS (`/home/deploy/edge-lab/.env`). Si ya había líneas `…_MODE=demo`, cámbialas
   en vez de repetirlas:

   ```
   EDGE_MM_REAL_MODE=real
   EDGE_MECHAS_REAL_MODE=real
   EDGE_REAL_PRUEBA=market_maker_v16_xp,cazar_mechas_xp
   EDGE_MANDO_CLAVE=<una clave larga que elijas tú, de 12 caracteres o más>
   ```

   La clave real de OKX (`EDGE_OKX_API_KEY`, `EDGE_OKX_API_SECRET`, `EDGE_OKX_API_PASSPHRASE`) ya está: es la de la comprobación de
   las 14 monedas. Las líneas `EDGE_*_REAL_CAPITAL`, `_SHARE` y `_MAX_LOSS` ya no hacen falta: eso lo pone el mando.
3. Que la web llegue al mando (como ubuntu): `bash /home/deploy/edge-lab/deploy/setup_mando.sh`.
4. Desplegar: `sudo -u deploy bash -lc 'cd ~/edge-lab && bash deploy/deploy.sh'`.
5. En la web, pestaña Dinero real, panel Mando: los dos bots salen «apagado». Escribe la clave y enciende cada uno con su capital,
   cupo y tope: los dos con todo el saldo y cupo 100 (cazar mechas: tope 26 $; la micro: 17 $). También con el comando:
   `… -m edge_lab.real encender mechas --capital 105 --cupo 100 --tope 26` y `… encender micro --capital 105 --cupo 100 --tope 17`.
   (El capital no puede pasar del saldo total: si OKX marca 104,9, pon 104.)

Al pasar de prueba a real, el registro de la cuenta de prueba queda aparte (`<estrategia>__demo`).

## Rearmar un bot que llegó a su tope

En el panel (botón «Rearmar») o `… -m edge_lab.real rearmar mechas`; después, «reanudar» si estaba parado.

## Para apagarlo

«Parar todo» (o «Parar y vender todo») en el panel. Para quitar el permiso, volver a poner `…_MODE=demo` en el `.env` y desplegar.

**Igualar el papel al real (1-1-2027).** Si el real no pudo operar un rato y su papel sí (p. ej. sin saldo), la orden «igualar micro»
(web: «Frente al papel» → «Igualar el papel al real»; VPS: `python -m edge_lab.real igualar micro`) pone el papel igual que el real en
ese momento. Lo que hizo el papel desde que se encendió queda aparte con otro nombre, no se borra.
