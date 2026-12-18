# Flujo a corto plazo: ¿hay patrones en cómo se mueve una moneda? (mejora 6, 17-12-2026)

Pregunta del usuario: si mirando cómo se está moviendo una moneda en los últimos minutos u horas podemos encontrar
patrones para ganar y, sobre todo, para apartarnos antes de las caídas.

## Lo que dice la investigación publicada

- **Momento intradía.** Shen, Urquhart y Wang (*Financial Review*, 2022) encuentran momento intradía en Bitcoin: la
  primera media hora anticipa la última, sobre todo en mercados bajistas, ligado a la provisión de liquidez.
  [Fuente](https://research.birmingham.ac.uk/en/publications/bitcoin-intraday-time-series-momentum/)
- **Momento o reversión según el caso.** Caporale y Plastun encuentran momento tras días de movimientos anormales; otros
  autores encuentran reversión en XRP y EOS, y un estudio de 2026 con precios horarios de Kraken (2016-2025) encuentra
  reversión condicional en BTC. No hay consenso. [Caporale y Plastun](https://link.springer.com/doi/10.1007/s11408-020-00357-1) ·
  [Wen et al.](https://www.econbiz.de/Record/intraday-return-predictability-in-the-cryptocurrency-markets-momentum-reversal-or-both/10013534113) ·
  [Kraken, MDPI 2026](https://www.mdpi.com/1911-8074/19/9/692)
- **Desequilibrio del libro de órdenes.** Cont, Kukanov y Stoikov (2014) muestran en acciones que el desequilibrio entre
  compras y ventas en el mejor precio explica el cambio de precio **en el mismo intervalo**; en cripto, trabajos más
  recientes y menos maduros dicen que anticipa movimientos de segundos.
  [Cont et al.](https://arxiv.org/abs/1011.6402) · [cripto, 2026](https://arxiv.org/html/2602.00776)
- **Tendencia con tramos de 6 h.** Un trabajo de 2026 dice que la tendencia en tramos de 6 h funciona mejor que en horas
  o días, con parámetros ajustados a la volatilidad. [AdaptiveTrend](https://arxiv.org/html/2602.11708v1)
- **Evitar caídas.** Lo que más ayuda en los estudios es diario, no intradía: salirse por debajo de la media de 50 días
  (Grayscale, 2023) y ajustar el tamaño a la volatilidad (Man Group).
  [Grayscale](https://research.grayscale.com/reports/the-trend-is-your-friend-managing-bitcoins-volatility-with-momentum-signals) ·
  [Man Group](https://www.man.com/insights/crypto-too-hot-to-handle)

Sin leer los textos completos: son pistas, no verdades.

## Lo que ya hemos probado nosotros

| Escala | Prueba | Resultado |
|---|---|---|
| Segundos | Seguir las ráfagas del flujo (§31) | Pierde −10 a −18 pb: llegamos tarde |
| Segundos | El libro antes de entrar en microtransacciones (`mm-cuando-cotizar-libro`) | Indicio: rush_10 separa algo (AUC 0,60-0,69), no pasa |
| Minutos | Velas antes de entrar en microtransacciones (§30) | No anticipa nada |
| Minuto | Adelanto entre OKX y Hyperliquid (§36) | OKX va un poco delante, pero no cubre costes |
| Horas | Momento y reversión en tramos de 6 h (§37) | ±5-15 pb en bruto, por debajo de los costes y cambia de signo con el periodo |
| Horas | Tras las peores 24 h del mercado (§37) | Las 24 h siguientes no siguen cayendo (+0,11 %) |

## Conclusión

Los patrones existen, pero **son más pequeños que nuestros costes** (20 pb por operación a mercado) y **cambian según
el momento del mercado**. Por sí solos no dan dinero. Y salirse después de una caída no la evita: cuando la vemos, ya ha
pasado.

## Para qué sí puede servir (siguientes pasos, cada uno con su regla fijada antes)

1. **Como filtro dentro de otra estrategia.** No entrar en un suceso (desbloqueo, funding) si el flujo de las horas
   previas va fuerte en contra. Se prueba hacia delante como variante del genoma, no con los datos ya mirados.
   **En marcha (18-12):** parámetros `flujo_h` y `flujo_contra_max` en la plantilla de sucesos y cuatro variantes en
   parejas (s003/s004 desbloqueos, s005/s006 funding extremo), con y sin filtro. Regla en ideas.json,
   `flujo-filtro-sucesos`. El genoma admite como mucho 3 variantes nuevas al día: s006 puede entrar un día después.
2. **Con órdenes límite.** Con 4-6 pb de costes en vez de 20, los ±5-15 pb dejarían de ser imposibles. Probar la
   reversión de 24 h con órdenes límite sobre datos nuevos.
3. **Para el tamaño, no para la dirección.** La volatilidad de las últimas horas sí anticipa la de las siguientes: ya
   está en la capa de riesgo (`tamano: volatilidad`).
4. **El cerebro** sigue aprendiendo del libro de la grabadora (revisión del 06-01): si alguna señal de segundos llega a
   servir, será ahí.
