# Lo que vale la pena (la foto corta)

Petición del usuario (02-01-2027): «necesito saber que está todo controlado y me da miedo perder cosas por el camino». Aquí va
**solo lo que ya ha dado señales de valer**, lo que está en dinero real y lo que espera una decisión. El detalle de cada cosa está en
RESULTS (§), en `research/ideas.json` (id) y en el ROADMAP. **Se actualiza en el mismo commit que cada resultado o decisión** (CLAUDE.md).

Última actualización: 02-01-2027 (tarde), revisada punto por punto con el usuario. Repasado hasta: §236 de RESULTS.

**Cómo se mantiene al día:** cada mensaje tuyo hace que Claude apunte aquí (§0) en ese mismo turno lo que decides u opinas (`.claude/hooks/memoria.py`), y al acabar el turno no para si queda algo sin subir. Al empezar una sesión o tras compactar, se le enseña esta foto. Además, `edge_lab/staleness.py` la vigila. Si RESULTS tiene una sección nueva sin repasar aquí, falla una prueba y no se hace commit ni se despliega. Si una fecha en negrita ya pasó, el auditor de cada noche lo apunta, el investigador lo resuelve por la mañana y el panel lo enseña.

Leyenda: 💶 en dinero real · ✅ confirmado (pasó su prueba) · 🧪 en papel, esperando su fecha · 🔬 investigándose ahora · ❓ decides tú

---

## 0. 🗣️ Lo último que has dicho o decidido (se apunta en el mismo turno, no espera a un resultado)

Una línea por decisión, opinión o petición, con fecha y tus palabras breves. Cuando se convierte en tarea, idea o regla, se enlaza
dónde quedó. Lo más viejo, cuando ya está recogido en su sitio, se quita de aquí (el historial queda en git).

- **02-01** · Cortar pronto (§232) y libro (§233): «aunque se gane poco, sigue siendo ganancia, y a lo mejor ayuda a no tener grandes pérdidas» → gemelas `_corte` y `_libro` en papel.
- **02-01** · «Todo esto es para mejorar la micro en real y sacar estrategias nuevas en OKX, no tienen por qué ser de micro. Todo tiene una razón de ser.»
- **02-01** · Binance: solo como datos, no se opera ahí.
- **02-01** · «Me da miedo perder cosas por el camino» → esta foto, el vigilante de `staleness.py` y los avisos de `.claude/hooks/memoria.py`.
- **02-01** · «Hay decisiones y cosas que pasan que no dependerán de un commit» → esta sección: se apunta en el mismo turno.
- **02-01** · El repositorio es público, pero «si tu rediseño va a empeorar lo que debes saber, prefiero que no tengas en cuenta que es público» → tus mensajes se guardan tal cual en `docs/diario/` (sin claves ni correos).
- **02-01** · §236 (empate): «Ponerla en papel» → `btc_caida_60` y `btc_caida_240` en OKX global.
- **02-01** · Caídas de BTC: «Mirarlo en minutos» → idea `btc-caida-minutos`, regla fijada antes de mirar. «Hazlo de 2024 hacia adelante» → solo 2024-2026, en dos mitades.
- **01-01** · Más capital: «multiplicar por 4 es bastante»; y crecer con más monedas, cada una con lo que aguante → `mm-xp-lote-volumen`.
- **01-01** · La micro en real sin freno de 5 compras por hora; cazar mechas en pausa; funding extremo en papel hasta el 17-02.

## 1. 💶 En dinero real (OKX Europe, X-Perps, 1×)

| Qué | Estado | Lo que sabemos | Próximo |
|---|---|---|---|
| **Micro v16** (`market_maker_v16_xp_real`) | Operando desde el 01-01 12:29. Capital 105 $, tope de pérdida 17 $ | El primer día: 92 % de operaciones ganadas; lo que pierde viene de compras que se quedan abiertas cuando cae BTC (§228, §231-§233) | Las 5 gemelas de abajo buscan arreglar eso |
| **Cazar mechas** (`cazar_mechas_xp_real`) | **En pausa** (decisión del usuario). Capital 105 $, tope 26 $ | En papel desde el 31-12; el 79 % de las compras gana (§205) | Decidir el reparto del saldo (❓ abajo) |

## 2. ✅ Confirmado que vale (pasó su prueba)

| Hallazgo | Cuánto | Qué hacemos con ello |
|---|---|---|
| **Tras un sacudón (±5 % en 60 s), las subidas se deshacen y las bajadas siguen** (§158, 4 tramos, ~4.600 casos; `docs/direccion_aparcadas.md`) | Tras subir, el corto gana +4,5 % de media a 72 h; tras bajar, comprar pierde −5,2 % | Lo usa la v23 (cierra lo comprado tras una bajada brusca), en papel hasta el 29-01. Operarlo a pelo no pasa (§165, ❌ abajo) |
| **BTC marca la dirección, pero casi todo el movimiento de cada moneda es suyo** (§228) | XPL se mueve un 20 % más que BTC, pero el 60 % de su movimiento es propio; lo que pierde la micro cae en horas de BTC ≤ −2 % | Base de `mm-exposicion-btc` (paso 2 el 05-01), de las gemelas `_btc` y `_propio` y de `seguro-caida-general` |
| **Más capital en las mismas 3 monedas da más, pero no en proporción** (§224) | Oct-nov: 100 $ → +21 $; 300 $ → +40 $; 1.000 $ → +58 $; 3.000 $ → +84 $ (×30 de capital, ×4 de ganancia; **el usuario: «multiplicar por 4 es bastante»**). Ojo: más de la mitad es un día de AKE, y diciembre acaba en ~0 | Dato para la decisión de «más saldo»; para crecer de verdad, más monedas (xp6, `mm-xp-lote-volumen`) |
| **Kraken tiene monedas con spread ancho** (§183) | 0,52 monedas por minuto pasan el filtro (OKX Europe 0,86) | La v16_kr en papel (29-01); una cuenta de Kraken la decides tú |
| **Pagar menos comisión de creador de mercado** (§229, §234) | Con cero comisión, +15,25 $ en ~4 meses por cada 100 $ (≈ 3,8 $/mes); gana en los 4 tramos | Tarea: leer la documentación de OKX Europe (niveles de comisión, programa de creador de mercado) |
| **El libro en contra avisa de la entrada mala** (§233) | Esas entradas van −16 pb al minuto frente a −0,3 pb; en $ poco (~1 $). **El usuario: «aunque se gane poco, sigue siendo ganancia, y a lo mejor ayuda a no tener grandes pérdidas»** | Gemela `_libro` en papel; en su revisión se mira también si tiene menos pérdidas grandes |
| **Puerta de desplomes exigente** (v21, §151) | Gana a la puerta normal en 4 de 4 tramos (+4,14 $) | En papel; revisión el 28-01 |
| **Cazar mechas a mercado** (§221, §226) | Pasa su regla, **pero solo para las 11 monedas del bot**: +0,98 % por compra (726 compras). Con las 60 monedas maduras la cuenta se queda en cero | ❓ decides tú si va a papel (`cazar_mechas_xp_cierre`) |
| **Apalancar cazar mechas a 3× solo en calma** (§212) | Sin liquidaciones en 2023-2026 | En papel (`cazar_mechas_xp_apal`) |
| **Las 7 de acciones apalancadas a 1,5×** (§201) | +16 %/año, caída −21 %, con todos los costes | ❓ decides tú al pasarlas a real |

## 3. 🧪 En papel, esperando su fecha (el calendario completo: `edge_lab/reviews.py`)

| Qué | Por qué prometía | Fecha |
|---|---|---|
| **Caída de BTC: comprar las que caen de más** (`btc_caida_60` y `btc_caida_240`, §236; empate, en papel desde el 02-01) | Cuando BTC cae ≥ 1,5 % en 15 min, las monedas que caen ≥ 1 % más que su beta rebotan frente al resto (+0,60 % a 60 min); comprarlas da +0,25 % neto (a 4 h, +0,77 %). ~6 sucesos al mes | Vistazo **31-03**; veredicto con 30 sucesos |
| **Aguantar el golpe en vez de cortar** (la v16, la base de la micro real; §135) | En el simulador, 98 % de días ganadores en los tres tramos; falta la prueba con datos nuevos | **27-01** |
| **5 gemelas de las flaquezas del real**: `_lado` (tope por lado), `_btc` (pausa si BTC cae), `_propio` (aguantar solo lo propio), `_corte` (corte al minuto), `_libro` (libro en contra) | Lo visto el primer día de real (§228, §231-§233) | Vistazo el **16-01**, revisión el **01-02** |
| **v16 con 6 monedas** (`_xp6`) | En X-Perps pasan 4 monedas de media; el real se queda sin sitio | **31-01** |
| **v23 en X-Perps** (seguro contra desplomes) | Cierra lo comprado tras una bajada brusca (§159) | **29-01** → ❓ ¿al real? |
| **v24** (umbral de spread por moneda, §169) | Empata a favor de la fiabilidad: caída −5,12 → −2,75 $ | **29-01** |
| **v17-v22** (puertas, VPIN, spread ≥ 10 pb) | Empates a favor de la fiabilidad (§151-§155) | **28-01** |
| **v16 en Kraken, contado, Hyperliquid y Lighter** | Más mercados con spreads anchos; Lighter sin comisión | 28-01 / 29-01 / Lighter 15-04 |
| **Cazar mechas en papel** (OKX, X-Perps, Hyperliquid) | El que está en real, más datos | **31-03** |

## 4. 🔬 Investigándose ahora

| Qué | Para qué sirve | Cuándo |
|---|---|---|
| **Micro y caídas de BTC, paso 2** (`mm-exposicion-btc`) | Tope de exposición a BTC en la micro | **05-01** |
| **Repetir la medida de entradas del real** (§231) | Con una semana de datos | **09-01** |
| **Repetir el libro con las operaciones** (§233) | La grabadora guarda las operaciones de las X-Perps desde el 02-01 | **16-01** |
| **Opciones: put spreads poniendo nuestra orden en medio** (§220; «no pasa tal cual», no descartado) | Vender seguros semanales de BTC con la pérdida acotada; la horquilla se come el 85 % si se acepta el precio, pero en medio ganaría 2021-2024 | **16-01** (¿horquilla real? ¿se llenaría?). La cuenta no tiene las opciones activadas |
| **Lighter** (grabando libros) | ¿Hay margen para la micro sin comisión? | Graba hasta el 08-01 |
| **RPI de OKX** (grabando) | Órdenes con descuento en las X-Perps | Sigue |
| **Preparar junio-julio en el VPS** (`montar-jj-e`) | Un tramo más del simulador en el VPS | En cola |

## 4b. Abierto, sin empezar (que no se pierda)

| Qué | De dónde sale | Qué falta |
|---|---|---|
| **Hermanas del mismo sector** (`hermanas-sector`, idea del usuario) | ¿Revierte más la parte del movimiento que es solo de la moneda frente a su grupo (IA, memes, capa 1…)? | Escribir la lista de sectores antes de mirar y los tramos del simulador (jj en el VPS) |
| **Lote según lo que negocia cada moneda, en X-Perps** (`mm-xp-lote-volumen`, idea del usuario) | Que el bot «entienda la moneda»: el simulador no pudo probarlo (§230) | Proponerte la regla; si dices que sí, gemela en papel |
| **No perderlo todo** (`docs/riesgo_ruina.md`): (1) repetir el techo de pérdida con las monedas de cada momento, (2) apartar lo ganado cada semana, (4) puntos de exchanges nuevos, (6) combinar estrategias para que sus días malos no coincidan, (7) probabilidad de llegar a ×2/×5/×10 antes de perder la mitad | «Investiga con tranquilidad… sé imaginativa» (usuario, 01-01). La revelación: el techo quita la ruina pero no acelera; para crecer hace falta más ventaja por día | Sin empezar (2, 4, 6, 7); (1) pendiente |
| **Flaqueza 5: cuánto pierde el real por falta de saldo** | El real no pudo poner órdenes 317 veces el primer día; el espejo hizo el doble de operaciones | Comparar real y espejo; lo responde también la xp6 (31-01) |
| **Flaqueza 6: interés abierto de las X-Perps** | Si suben los contratos mientras cae el precio, entran vendedores: mal momento para comprar | La grabadora no lo guarda; hay que añadirlo |
| **Lo de cazar mechas que falta**: cuánto tarda el rebote en X-Perps (precio a 0,3, 1 y 3 s de cada mecha) y un stop para el peor caso | §223, §205 | Que el papel lo apunte al llenarse |

## 5. ❓ Decides tú

| Decisión | Opciones | Recordatorio |
|---|---|---|
| **Reparto del saldo real** entre la micro y cazar mechas | Dejarlo así · mechas con ~50 $ · órdenes condicionadas · más saldo · subcuenta | **04-01** (programado) |
| **¿El seguro de la v23 al real?** | Según cómo vaya la v23_xp en papel | **29-01** |
| **¿Cazar mechas a mercado, a papel?** (§221) | Sí / no | — |
| **¿Gemela con el lote según lo que negocia cada moneda?** (`mm-xp-lote-volumen`) | Sí / no | — |
| **Plan maestro** (`docs/plan_maestro.md`) | Adoptarlo y cuánto aportar al mes | — |
| **Apalancar las 7 de acciones** (§201) | 1,5× al pasar a real | — |
| **Copia de la grabadora en GitHub** (~2 GB al mes) | Qué guardar antes de marzo | En espera (decisión del usuario, 01-01) |

## 6. ❌ Ya sabemos que no (para no repetirlo)

- **Más monedas a la vez en el simulador** (§230): no se puede responder ahí, porque casi nunca pasa más de una moneda. Lo responde la `_xp6` en papel.
- **Lighter como comisión más barata** (§234): empata, pero con caídas peores; no vale por sí solo.
- **La v10 en X-Perps**: −20 % en 8 días (archivada el 28-12).
- **Cortar las micro al minuto**: no está claro (§232, empate); solo sigue como gemela.
- **Seguro ante caída general** (§167): no pasa su regla todavía (13 días de caída general); se vuelve a mirar con ≥ 10 días nuevos hacia el 29-01.
- **Operar a pelo los sacudones** (§165): apostar a la baja tras una subida brusca o comprar tras una bajada no pasa fuera de sus meses (la media de §158 no se repite; la mediana sí). Se repite con enero. Lo que sí vale de §158 lo usa la v23.
- **Empresas de fondeo** (§218): cazar mechas no aprueba su prueba y la micro está prohibida allí.
- **Bitstamp e Hyperliquid para la micro** (§183): casi no tienen monedas con spread ancho. Binance y Bybit sí, pero no son legales para nosotros (volver a mirar si obtienen licencia).
- **Comprar lo que cae de más cuando cae BTC, con velas de 1 h** (§235): funcionaba en 2020-2021 y ya no. Sigue abierta la versión rápida, en minutos (que es lo que hace cazar mechas). Y tras una hora de BTC ≤ −2 %, BTC no sigue cayendo de media.
