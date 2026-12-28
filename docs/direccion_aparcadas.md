# ¿Hacia dónde irá una posición aparcada? Lo que dice la investigación (28-12-2026)

Lo pidió el usuario el 28-12, después de §156: «investiga cómo podríamos llegar a saber hacia dónde puede tender a ir el precio de una
posición aparcada». Hasta ahora, nuestros modelos ven venir el nerviosismo, pero aciertan la dirección solo el 52 % de las veces.
Hubo tres investigaciones en internet en paralelo: literatura, señales y datos, y cómo lo hacen los creadores de mercado. Aquí está lo
que sirve, en lenguaje llano. Al final, lo que se prueba con nuestros datos (idea `mm-rebote-direccion`, `research/mm_golpes/rebote.py`).

## 1. La idea que más se repite: no todos los sacudones son iguales

El patrón que más se repite en cripto y en bolsa:
- **Vuelve:** el movimiento que es solo de esa moneda (no de todo el mercado), sin noticia detrás y en una moneda con poco volumen
  habitual. Es liquidez forzada: alguien tuvo que vender (o comprar) de golpe, y el precio se recupera cuando pasa.
- **Sigue:** el movimiento que mueve a todo el mercado, que trae una noticia (resultados, listado, hackeo) o que llega en una moneda
  líquida. Es información nueva: el precio busca su nuevo nivel y no vuelve.

Así se explicaría nuestro 52 %: un modelo que mezcla los dos tipos acierta como lanzar una moneda.

Fuentes principales:
- Bianchi, Babiak y Dickerson (2022, Riksbank WP 413): la reversión a 1 día da +0,65 %/día en las monedas de poco volumen y nada en
  las de mucho volumen. Aguanta con costes. Es lo más sólido que hay.
- Zaremba et al. (2021, IRFA): a 1 día, las monedas pequeñas e ilíquidas revierten y las grandes siguen.
- Chan (2003, JFE) y Savor (2012, JFE), en acciones: con noticia, sigue; sin noticia, revierte.
- Baldi-Lanfranchi, Collin-Dufresne y Daniel (2026, NBER w35840): lo que revierte es la parte del movimiento propia de esa acción; la
  parte que va con el mercado sigue. Las bajadas se deshacen antes que las subidas.
- Lee y Wang (2024, JFQA): tras un salto al alza, las monedas rinden menos las semanas siguientes (revierte).
- Springer (2024) y Shen, Urquhart y Wang (2022): en monedas grandes, el salto sigue el mismo día y los saltos van en racimo.
- Las subidas de «pump» en monedas pequeñas se deshacen en menos de una hora; a las 48 h, ~60 % están por debajo de donde empezaron.

Con cuidado: casi todo está medido con carteras diarias, no con posiciones sueltas; los efectos son pequeños por operación; y hay
resultados que se contradicen (Caporale y Plastun encuentran que en BTC sigue). Una ventaja realista sería un AUC de 0,55-0,60:
útil como filtro, no como bola de cristal.

## 2. Señales de los perpetuos: funding, interés abierto y liquidaciones

- **Funding:** apenas predice la dirección (un estudio con 6,1 M de datos: casi nada a 1 h y nada a 24 h). Un funding o una prima muy
  altos sí avisan de riesgo de desplome (Schmeling, Schrimpf y Todorov, BIS). Mide el riesgo, no la dirección.
- **Interés abierto (OI):** sin estudios serios, pero la intuición de los profesionales es razonable. Si el OI cae junto con el precio,
  el apalancamiento ya se limpió y es más probable el rebote. Si el OI sube mientras cae, están entrando cortos nuevos.
- **Liquidaciones:** lo forzado debería revertir más que lo voluntario. Un análisis no revisado de 2.107 caídas rápidas encuentra que
  24 h después solo el 37,7 % seguía más abajo, frente al 51,7 % de velas comparables. Hay que validarlo.
- **Flujo y libro (OFI):** funcionan a segundos o minutos, no a horas.
- **Ratio largos/cortos, monedas estables y sentimiento:** sin evidencia. Descartados de momento.

**Datos disponibles (comprobado el 28-12):**
- OKX público: OI cada 5 min (solo 2-4 días de historia), cada hora (1-2 meses) y diario; ratios y volumen taker cada hora (~31 días);
  funding cada 8 h (~3 meses); prima cada ~1 min (~6 meses). Las liquidaciones solo van en vivo, por WebSocket.
- **Binance `data.binance.vision`, `futures/um/daily/metrics`:** OI, ratios y volumen taker cada 5 min, con **años** de historia y
  gratis. Se descarga desde aquí con `research/externos.py`. Es la mejor forma de probar el OI con nuestros sacudones de 2026, en las
  monedas que también cotizan en Binance.

## 3. Cómo lo hacen los creadores de mercado profesionales

- **Ninguno espera a recuperar el precio de entrada.** Para ellos, ese precio no significa nada: importa el valor a precio de mercado
  y su riesgo, que crece con el tiempo que se tarda en deshacer la posición. Esperar 7 días con un stop del 40 % es, en el fondo, una
  martingala: dos de cada tres veces se gana poco y una de cada tres se pierde mucho. Es lo que vimos en junio-julio y en diciembre.
- **Inclinar las órdenes en vez de poner un stop** (Avellaneda-Stoikov, Guéant-Lehalle): con inventario largo se bajan las dos
  órdenes para vender antes. En la práctica, una venta límite que empieza en la entrada y va bajando hasta el precio de mercado en
  H horas, y al final cierre a mercado (lo usa Hummingbot como «límite de tiempo»).
- **Cubrir con BTC o ETH** solo sirve si el sacudón es de todo el mercado. En las monedas pequeñas, la cobertura reduce el riesgo en
  apenas ~17 % de los casos (EPFL, 2025). Lo útil es **clasificar** el sacudón, no cubrirlo.
- **VPIN:** discutido (Andersen y Bondarenko no le ven poder predictivo). Lo estándar es mirar cómo se movió el precio 1, 10 y 60 s
  después de cada llenado.
- **Reglas comunes:** no promediar a la baja; dejar de cotizar esa moneda unas horas tras un sacudón; stops medidos en volatilidad de
  la moneda y no en un % fijo; salida parcial (cerrar la mitad enseguida y gestionar la otra mitad).

## 4. Qué se prueba con nuestros datos

1. **Ya en marcha (`mm-rebote-direccion`):** todos los sacudones de ±5 % en 60 s de los cuatro tramos. Cinco minutos después, con lo
   que se sabe en ese momento, ¿vuelve el precio en 72 h? Variables: si fue de todo el mercado o solo de la moneda, volumen habitual y
   del sacudón, rebote ya hecho, quién empujó (flujo, 5 operaciones más grandes), libro, spread, tendencia previa, acción o cripto,
   bajada o subida, sacudones previos. Regla fijada en ideas.json antes de construir los datos.
2. **Después, si pasa:** simular en la v16 «cortar lo aparcado cuando el modelo dice que no vuelve».
3. **OI de Binance (5 min)** en los sacudones de las monedas que están en los dos exchanges: ¿el OI que cae avisa de rebote?
4. **Grabar en OKX** el OI cada 5 min, la prima y las liquidaciones (algo de esto ya lo graba la grabadora desde el 14-12: comprobarlo).
5. **Salidas al estilo profesional, en el simulador:** venta límite que baja hasta el precio de mercado en H horas; salida parcial del
   50 %; stop en múltiplos de la volatilidad de la moneda. Comparar con la v16 en los cuatro tramos con el verificador.
