# El cerebro, replanteado (30-12-2026, petición del usuario)

> «si el cerebro es importante, deberiamos de darle una vuelta grande y ver como puede sernos util de verdad»

## 1. Qué ha fallado, y por qué siempre igual

Cinco intentos en dos semanas, y todos le hacían **la misma pregunta**: «¿esta operación concreta saldrá bien o mal?» (lo que en
`docs/cerebro.md` es el nivel 1, la entrada, y el 2, la salida).

| Intento | Pregunta | Resultado |
|---|---|---|
| `brain-bars` (16-12) | ¿Esta entrada de la v4 acabará en pérdida grande? (velas) | AUC ≈ 0,5 |
| `brain-book` (§67, 22-12) | Lo mismo, con una semana de libro | AUC ≈ 0,5 |
| `mm-cerebro-aparcado` (§136, 27-12) | ¿Aguantar o salir de una aparcada? (velas) | Peor que aguantar siempre |
| `desplomes` (§150) | ¿Viene un desplome en esta moneda? | Acierta un 55-60 %; no da dinero |
| `cerebro-v16-aparcadas` (§181, 30-12) | ¿Esta entrada de la v16 acabará aparcada? | AUC 0,53 / 0,74 / 0,60; no da dinero |

Hay dos razones de fondo, y las dos se ven en los datos:

1. **Una operación de microtransacciones es casi una moneda al aire.** Dura segundos. Lo que decide si se llena del lado bueno es el
   flujo de los próximos segundos, que nadie ve al entrar. Los profesionales tampoco lo adivinan una a una: ganan por volumen y
   se protegen del flujo tóxico en conjunto (`docs/cerebro.md` §3.3).
2. **Las operaciones malas que de verdad cuestan son poquísimas.** En los cuatro tramos del simulador, la v16 pierde en un día
   y una moneda concretos (un «moneda-día») solo **5 veces en 312**. Con 5 casos no aprende nada ningún modelo.

## 2. Dónde está el dinero de verdad (v16 en el simulador, fase 0)

| Tramo | Moneda-días | Total | El 10 % mejor de moneda-días | Moneda-días con pérdida |
|---|---|---|---|---|
| jun-jul | 68 | −7,61 $ | +3,07 $ | 3, con −14,60 $ (RE −10,51) |
| ago-sep | 118 | +18,09 $ | **+10,19 $** | 0 |
| oct-nov | 73 | +20,40 $ | **+17,69 $** (AKE +12,75) | 1, con −2,24 $ |
| dic | 53 | +6,85 $ | +5,07 $ | 1, con −4,55 $ |

**Dos decisiones explican casi todo el resultado:**
- **Dónde cotizar.** Unos pocos moneda-días (AKE, UP, BSP, AXIS…) dan entre la mitad y casi todo el beneficio de cada tramo, y casi
  todos los demás dan céntimos. Encontrar antes y más a menudo las monedas «tipo AKE» es la palanca grande. **Es el escáner**, justo
  lo que el usuario pidió mejorar.
- **Cuándo no estar.** 1-3 moneda-días por tramo se llevan lo que ganan semanas (RE, CP, PURR; BANANA en Hyperliquid).

Ninguna de las dos es «¿esta operación sí o no?». Son **¿qué moneda?** y **¿qué hora?**, y de eso hay muchos más casos (cientos de
monedas candidatas por hora, no 5 golpes).

## 3. La propuesta: tres cerebros pequeños con preguntas que sí tienen respuesta

Ordenados por lo que pueden aportar.

### A. El cerebro del escáner (el grande)

- **Pregunta:** cada hora, de todas las monedas candidatas, ¿en cuáles ganaría la v16 si cotizara la próxima hora?
- **Casos:** decenas de candidatas por hora (cuántas exactamente se mide en el primer paso) y de 600 a 1.400 horas por tramo: decenas de miles de casos por tramo, no 5.
- **Cómo se obtiene la respuesta:** el simulador cotiza **cada candidata por separado** durante una hora («¿qué habría pasado?»).
  Así se sabe también lo que dieron las monedas que el escáner no eligió. Es pesado: va al VPS por la cola.
- **Qué mira:** lo que ya mira el escáner (spread, volumen) más actividad, volatilidad, flujo, cuánto lleva la moneda en el escáner y
  cómo le fue la hora anterior. Las variables, de `features.py`.
- **Qué decide:** el orden de las monedas del escáner (hoy, el spread). No toca cómo se cotiza.
- **Regla de éxito** (se fija en ideas.json antes de mirar): el escáner con el cerebro frente a la v16, en los cuatro tramos, entrenando
  solo con tramos anteriores, y verificador fijo. GANA o EMPATA → a papel.

### B. El cerebro del peligro (las 1-3 malas por tramo)

- **Pregunta:** ¿la próxima hora en esta moneda va a ser de las que hacen daño, con el precio a más de un X % en contra durante un rato?
  Es el comienzo de todos los stops y pasa cientos de veces (los stops caros son solo 5).
- **Qué decide:** cotizar con menos tamaño o no cotizar esa hora. No cierra nada abierto.
- **Qué mira, además:** lo que solo hay en vivo (Binance por delante, liquidaciones, OI, libro de 5 niveles). Se mide primero en el
  historial con lo que hay y después en vivo.
- Es lo que hace hoy el vigilante a mano con sus pausas (BANANA, INIT). **Sus 131 pausas son casos ya etiquetados**: ¿qué se veía antes
  de cada una?

### C. El cerebro de la salida de las aparcadas (más adelante)

- `mm-cerebro-aparcado` falló con velas. Se reintenta con el libro y Binance cuando la grabadora tenga unas semanas de aparcadas en
  vivo (`vivo_v16` ya las apunta).

### Lo que no cambia

- Las pruebas fijadas del 06-01 (`brain-book`) y del 14-01 (`brain-shadow`) siguen como están: se miden y se apuntan.
- El código de variables sigue siendo uno solo (`features.py`) y el cerebro no decide nada en vivo hasta pasar su regla.

## 4. Orden propuesto

1. **A, el escáner.** Lo primero, montar en el simulador el «cotizar cada candidata por separado una hora». Así se ve si de verdad
   hay diferencia entre monedas que se pueda prever.
   - Antes de cualquier modelo, una comprobación barata: **¿la moneda que fue buena la hora anterior sigue siendo buena la siguiente?**
     Si ni eso se repite, no hay nada que aprender y se sabe en un día.
2. **B, el peligro**, empezando por las 131 pausas del vigilante.
3. **C** cuando haya datos de aparcadas en vivo.

## 5. Lo que salió el mismo día (30-12, §182)

- **A, el escáner, no pasa.** Cotizando todas las monedas con spread ≥ 4 pb, las horas positivas suman +143 $ en cuatro tramos, pero 94 horas
  desastrosas se lo comen todo, y están casi todas por debajo de 12 pb. Un modelo con las variables del libro no las separa mejor que el
  propio filtro de 12 pb: **el spread ya hace de cerebro**.
- **Consecuencia:** con lo que se ve en el libro de OKX no hay más que exprimir. El cerebro solo puede aportar con **información de fuera del
  libro**: Binance por delante, liquidaciones y OI, que solo están en vivo (prueba del 06-01 y `vivo_v16`). Para ganar más sin cerebro, **más
  mercados con spreads anchos**.
- B (el peligro) y C (las aparcadas) quedan para los datos en vivo.

## 6. Dónde queda (30-12, noche)

- Con lo que se ve en el libro de OKX ya no hay más: el escáner (A, §182) lo hace el propio spread, y el peligro (B, §187) se prevé, pero
  saltarse esas horas cuesta dinero, porque la v16 también gana en las horas movidas (§187 cont.).
- El adelanto de Binance ya se probó con el historial (§145-148): pasa en diciembre, no en octubre-noviembre.
- Queda lo que **solo hay en vivo**: interés abierto, liquidaciones, Binance en tiempo real y el libro de 5 niveles, juntos y para todas
  las v16 en papel. Hoy hay 82 moneda-horas y una sola mala (BANANA en Hyperliquid, −7,74 $): con eso no se aprende nada.
- **Regla fijada** (`cerebro-hora-vivo`, ideas.json) y **revisión el 25-01-2027**, solo si para entonces hay ≥ 30 moneda-horas malas. La
  grabadora y el leadlag ya lo graban todo: no hace falta tocar el bot.
- **Si no pasa**, el cerebro de entrada y peligro de las micro se cierra. El cerebro sigue siendo útil donde ya trabaja sin IA: el vigilante
  (pausas) y las reglas simples (§187: tras una hora de bandazo, otra el 42 % de las veces).

