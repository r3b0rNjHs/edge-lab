# Lo que vale la pena (la foto corta)

Petición del usuario (02-01-2027): «necesito saber que está todo controlado y me da miedo perder cosas por el camino». Aquí va
**solo lo que ya ha dado señales de valer**, lo que está en dinero real y lo que espera una decisión. El detalle de cada cosa está en
RESULTS (§), en `research/ideas.json` (id) y en el ROADMAP. **Se actualiza en el mismo commit que cada resultado o decisión** (CLAUDE.md).

Última actualización: 02-01-2027.

Leyenda: 💶 en dinero real · ✅ confirmado (pasó su prueba) · 🧪 en papel, esperando su fecha · 🔬 investigándose ahora · ❓ decides tú

---

## 1. 💶 En dinero real (OKX Europe, X-Perps, 1×)

| Qué | Estado | Lo que sabemos | Próximo |
|---|---|---|---|
| **Micro v16** (`market_maker_v16_xp_real`) | Operando desde el 01-01 12:29. Capital 105 $, tope de pérdida 17 $ | El primer día: 92 % de operaciones ganadas; lo que pierde viene de compras que se quedan abiertas cuando cae BTC (§228, §231-§233) | Las 5 gemelas de abajo buscan arreglar eso |
| **Cazar mechas** (`cazar_mechas_xp_real`) | **En pausa** (decisión del usuario). Capital 105 $, tope 26 $ | En papel desde el 31-12; el 79 % de las compras gana (§205) | Decidir el reparto del saldo (❓ abajo) |

## 2. ✅ Confirmado que vale (pasó su prueba)

| Hallazgo | Cuánto | Qué hacemos con ello |
|---|---|---|
| **Pagar menos comisión de creador de mercado** (§229, §234) | Con cero comisión, +15,25 $ en ~4 meses por cada 100 $ (≈ 3,8 $/mes); gana en los 4 tramos | Tarea: leer la documentación de OKX Europe (niveles de comisión, programa de creador de mercado) |
| **El libro en contra avisa de la entrada mala** (§233) | Esas entradas van −16 pb al minuto frente a −0,3 pb; en $ poco (~1 $) | Gemela `_libro` en papel (abajo) |
| **Puerta de desplomes exigente** (v21, §151) | Gana a la puerta normal en 4 de 4 tramos (+4,14 $) | En papel; revisión el 28-01 |
| **Cazar mechas a mercado** (§221, §226) | Pasa su regla, **pero solo para las 11 monedas del bot**: +0,98 % por compra (726 compras). Con las 60 monedas maduras la cuenta se queda en cero | ❓ decides tú si va a papel (`cazar_mechas_xp_cierre`) |
| **Apalancar cazar mechas a 3× solo en calma** (§212) | Sin liquidaciones en 2023-2026 | En papel (`cazar_mechas_xp_apal`) |
| **Las 7 de acciones apalancadas a 1,5×** (§201) | +16 %/año, caída −21 %, con todos los costes | ❓ decides tú al pasarlas a real |

## 3. 🧪 En papel, esperando su fecha (el calendario completo: `edge_lab/reviews.py`)

| Qué | Por qué prometía | Fecha |
|---|---|---|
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
| **Opciones como creador de mercado** (grabando libros) | Otra vía de ingresos en OKX | **16-01** |
| **Lighter** (grabando libros) | ¿Hay margen para la micro sin comisión? | Graba hasta el 08-01 |
| **RPI de OKX** (grabando) | Órdenes con descuento en las X-Perps | Sigue |
| **Preparar junio-julio en el VPS** (`montar-jj-e`) | Un tramo más del simulador en el VPS | En cola |

## 5. ❓ Decides tú

| Decisión | Opciones | Recordatorio |
|---|---|---|
| **Reparto del saldo real** entre la micro y cazar mechas | Dejarlo así · mechas con ~50 $ · órdenes condicionadas · más saldo · subcuenta | **04-01** (programado) |
| **¿El seguro de la v23 al real?** | Según cómo vaya la v23_xp en papel | **29-01** |
| **¿Cazar mechas a mercado, a papel?** (§221) | Sí / no | — |
| **Plan maestro** (`docs/plan_maestro.md`) | Adoptarlo y cuánto aportar al mes | — |
| **Apalancar las 7 de acciones** (§201) | 1,5× al pasar a real | — |
| **Copia de la grabadora en GitHub** (~2 GB al mes) | Qué guardar antes de marzo | En espera (decisión del usuario, 01-01) |

## 6. ❌ Ya sabemos que no (para no repetirlo)

- **Más monedas a la vez en el simulador** (§230): no se puede responder ahí, porque casi nunca pasa más de una moneda. Lo responde la `_xp6` en papel.
- **Lighter como comisión más barata** (§234): empata, pero con caídas peores; no vale por sí solo.
- **La v10 en X-Perps**: −20 % en 8 días (archivada el 28-12).
- **Cortar las micro al minuto**: no está claro (§232, empate); solo sigue como gemela.
- **Seguro ante caída general** (§167): no pasa su regla.
- **Comprar lo que cae de más cuando cae BTC, con velas de 1 h** (§235): funcionaba en 2020-2021 y ya no. Sigue abierta la versión rápida, en minutos (que es lo que hace cazar mechas). Y tras una hora de BTC ≤ −2 %, BTC no sigue cayendo de media.
