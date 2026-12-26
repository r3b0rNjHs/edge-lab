"""Chuleta de comandos: la manda /ayuda por Telegram y la imprime `python -m edge_lab ayuda`."""

HELP = """📖 Comandos de edge-lab

— En este chat de Telegram —
/ayuda · esta chuleta
/estado · modo (papel o real), si está parado y cuántas órdenes reales lleva
/parar · parada de emergencia del dinero real: no sale ninguna orden y, en real, cierra las posiciones en < 15 s (Hyperliquid y OKX Europe)
/reanudar · quita la parada de emergencia (también la que ponga el vigilante con parar_real)
/deshacer a00N · revierte la acción N del vigilante (pausa, pausa de moneda…). El id viene en su aviso 🛰️

— En el VPS —
Antes de cada uno: sudo -u deploy bash -lc 'cd ~/edge-lab && .venv/bin/python -m edge_lab …'
report · resumen de todas las estrategias y sus reglas de éxito
analizar <estrategia> [--eventos N] · informe completo de una estrategia
summary [--weekly] [--send] · el resumen diario/semanal (--send lo manda aquí)
okx-comprobar · comprueba la clave de OKX Europe sin operar (permisos, IP, modo, saldo)
lectura · foto de solo lectura para Claude (lectura.json; cron cada 10 min)
comparar · compara las versiones de microtransacciones
calendario · fechas de revisión pendientes y qué ejecutar ese día
cerebro [estado|etiquetar|sombra] · memoria del cerebro y su prueba a la sombra
auditar · auditoría con reglas fijas: puntos débiles y fuertes
avisar "texto" · manda un aviso por Telegram (lo usa la copia nocturna si algo falla)
ideas · registro de lo probado y lo pendiente
marcador · propuestas del investigador y si ganan a su base
genoma · variantes del genoma y cómo van en el torneo
backup <carpeta> · copia del registro (la nocturna va sola a las 04:20)
parar / reanudar · lo mismo que /parar y /reanudar
ayuda [--send] · esta chuleta (--send la manda aquí)

— Desplegar —
sudo -u deploy bash -lc 'cd ~/edge-lab && bash deploy/deploy.sh'

— Lo que va solo —
09:00 resumen diario · 04:20 copia y auditoría · 05:43 UTC investigador · vigilante al momento si pasa algo (máx. 6 al día)"""
