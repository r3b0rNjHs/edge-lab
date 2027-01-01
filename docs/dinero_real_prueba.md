# Prueba con dinero real: cazar mechas + microtransacciones v16 (1-1-2027)

Decisión del usuario (1-1-2027): «100 total, sin escalones, controlando el uso del capital total que haya en cuenta para que ambas
estrategias convivan, y anotando los datos de lo que va pasando para poder analizarlo». Es una **prueba de ejecución**: ninguna de las
dos ha pasado todavía las reglas de éxito del README. El usuario la autoriza a sabiendas, con la variable `EDGE_REAL_PRUEBA`; el director
sigue sin aprobarlas.

## Reglas, fijadas antes de empezar (no se cambian a la vista de resultados)

| | Cazar mechas (X-Perps) | Microtransacciones v16 (X-Perps) |
|---|---|---|
| Capital | 50 $ | 50 $ |
| Parte de la cuenta que puede usar | 50 % del USDC total | 50 % del USDC total |
| Tope de pérdida: deja de abrir y solo cierra | 12,5 $ (−25 %) | 8 $ (−16 %) |
| Primera revisión | a los 30 llenados | a los 30 llenados |
| Revisión final | 31-03-2027 | 31-03-2027 |

- Margen aislado a 1×, sin apalancamiento. Lo más que se puede perder es lo que hay metido en cada posición, y el tope corta antes.
- Cuando un bot llega a su tope, cierra lo que tenga y se para. **No vuelve a abrir solo**, aunque se reinicie; lo rearma el usuario
  (ver abajo).
- Cada uno tiene su **espejo en papel** (`cazar_mechas_xp_espejo`, `market_maker_v16_xp_espejo`): misma regla y mismo capital.
  Lo que se separe el real de su espejo es lo que cuesta operar de verdad.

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
  abiertas siguen en OKX sin que nadie las vigile hasta que el bot vuelva. A 1× no hay liquidación, pero pueden moverse en contra. Si
  el VPS entero se cae mucho rato, el usuario las puede cerrar a mano en la app de OKX.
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

## Para encenderlo (lo hace el usuario en el VPS)

1. Saldo en la cuenta de futuros de OKX Europe: ~105 USDC (hecho el 1-1-2027: 105,27).
2. Añadir al `.env` del VPS (`/home/deploy/edge-lab/.env`), con `nano` o el editor que uses:

   ```
   EDGE_MM_REAL_MODE=real
   EDGE_MECHAS_REAL_MODE=real
   EDGE_MM_REAL_CAPITAL=50
   EDGE_MECHAS_REAL_CAPITAL=50
   EDGE_MM_REAL_SHARE=0.5
   EDGE_MECHAS_REAL_SHARE=0.5
   EDGE_MM_REAL_MAX_LOSS=8
   EDGE_MECHAS_REAL_MAX_LOSS=12.5
   EDGE_REAL_PRUEBA=market_maker_v16_xp,cazar_mechas_xp
   ```

   Si ya había líneas `EDGE_MM_REAL_MODE=demo` o `EDGE_MECHAS_REAL_MODE=demo`, cámbialas en vez de repetirlas. La clave real
   (`EDGE_OKX_API_KEY`, `EDGE_OKX_API_SECRET`, `EDGE_OKX_API_PASSPHRASE`) ya está: es la de la comprobación de las 14 monedas.
3. Desplegar: `sudo -u deploy bash -lc 'cd ~/edge-lab && bash deploy/deploy.sh'`.
4. Mirar en la web, pestaña Dinero real, que los dos digan «dinero real» y «operando».

Al pasar de prueba a real, el registro de la cuenta de prueba queda aparte (`<estrategia>__demo`) y los dos empiezan de cero con 50 $.

## Rearmar un bot que llegó a su tope

```
sudo -u deploy bash -lc 'cd ~/edge-lab && .venv/bin/python -m edge_lab.mm_real rearmar cazar_mechas_xp_real'
```

Después se reinicia el bot (`pm2 restart edge-lab` como deploy, o un despliegue).

## Para apagarlo

Volver a poner `EDGE_MM_REAL_MODE=demo` y `EDGE_MECHAS_REAL_MODE=demo` (u `off`) y desplegar. Las posiciones que queden abiertas
se cierran a mano en la app de OKX.
