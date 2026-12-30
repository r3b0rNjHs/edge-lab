"""Uso:
  python -m edge_lab run [--feed ws|rest] [--seconds N]   arrancar el laboratorio 24/7
  python -m edge_lab trend-preview                        pesos objetivo de hoy (sin operar)
  python -m edge_lab report                               resumen en texto de las estrategias
  python -m edge_lab summary [--weekly] [--send]          resumen diario/semanal (--send: mandarlo a Telegram)
  python -m edge_lab liquidations                         análisis de cascadas de liquidaciones (datos grabados)
  python -m edge_lab analizar <estrategia>                 informe completo de una estrategia (para revisarla)
  python -m edge_lab backup <carpeta>                     vuelca el registro a texto (copia de seguridad)
"""

from __future__ import annotations

import argparse
import asyncio
import os
import dataclasses
import json
import logging
from pathlib import Path

from .config import Settings


def main() -> None:
    p = argparse.ArgumentParser(prog="edge_lab")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--feed", choices=["ws", "rest"])
    r.add_argument("--seconds", type=float, help="parar tras N segundos (pruebas)")
    sub.add_parser("trend-preview")
    sub.add_parser("report")
    an = sub.add_parser("analizar", help="informe completo de una estrategia")
    an.add_argument("estrategia", nargs="?", default="")
    an.add_argument("--eventos", type=int, default=25)
    sub.add_parser("liquidations")
    sub.add_parser("calendario", help="fechas de revisión pendientes")
    br = sub.add_parser("cerebro", help="memoria del cerebro: estado, etiquetar lo pendiente o medir la sombra")
    br.add_argument("accion", nargs="?", default="estado", choices=["estado", "etiquetar", "sombra"])
    sub.add_parser("auditar", help="auditoría con reglas fijas: puntos débiles y fuertes (la lanza la copia nocturna)")
    sub.add_parser("genoma", help="genoma y torneo: variantes en papel y su estado")
    sub.add_parser("marcador", help="marcador del investigador: sus propuestas y si ganan a su base")
    ideas_ = sub.add_parser("ideas", help="registro de ideas: lo probado y lo pendiente")
    ideas_.add_argument("estado", nargs="?", help="filtrar por estado (pendiente, probada, papel, descartada…)")
    cmp_ = sub.add_parser("comparar", help="compara las versiones de microtransacciones (revisión del 14-01)")
    cmp_.add_argument("--corte", help="despliegue de la ejecución parcial, AAAA-MM-DDTHH:MM en UTC")
    bk = sub.add_parser("backup")
    bk.add_argument("dest", type=Path)
    sm = sub.add_parser("summary")
    sm.add_argument("--weekly", action="store_true")
    sm.add_argument("--send", action="store_true", help="enviarlo también por Telegram")
    ay = sub.add_parser("ayuda", help="chuleta de comandos (Telegram y VPS)")
    ay.add_argument("--send", action="store_true", help="mandarla también por Telegram")
    av = sub.add_parser("avisar", help="manda un aviso por Telegram (lo usa la copia nocturna si algo falla)")
    av.add_argument("texto")
    sub.add_parser("okx-comprobar", help="comprueba la clave de OKX Europe (solo lee: permisos, IP, modo, saldo)")
    sub.add_parser("parar", help="parada de emergencia de las órdenes reales (cierra posiciones en modo real)")
    sub.add_parser("reanudar", help="quita la parada de emergencia")
    sub.add_parser("lectura", help="foto de solo lectura para Claude (lectura.json; la lanza cron cada 10 min)")
    args = p.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = Settings.from_env(Path.cwd())

    if args.cmd in ("parar", "reanudar"):
        stop = settings.data_dir / "PARAR"
        if args.cmd == "parar":
            stop.write_text("parada pedida desde la línea de comandos\n")
            print("Parada activada: no saldrá ninguna orden; en modo real, el laboratorio cierra las posiciones "
                  "en menos de 15 s.")
        else:
            stop.unlink(missing_ok=True)
            print("Parada quitada: las órdenes vuelven a funcionar.")
        return

    if args.cmd == "okx-comprobar":
        import httpx

        from .execution_okx import OkxEuExecutor
        from .ledger import Ledger

        if not (settings.okx_api_key and settings.okx_api_secret and settings.okx_api_passphrase):
            raise SystemExit("Faltan EDGE_OKX_API_KEY, EDGE_OKX_API_SECRET o EDGE_OKX_API_PASSPHRASE en .env")

        async def _check():
            async with httpx.AsyncClient() as h:
                ex = OkxEuExecutor(Ledger(settings.data_dir / "ledger.sqlite"), h, settings.data_dir, mode="real",
                                   key=settings.okx_api_key, secret=settings.okx_api_secret,
                                   passphrase=settings.okx_api_passphrase, allowed=settings.okx_exec_allowed)
                return await ex.check()

        try:
            rows = asyncio.run(_check())
        except Exception as e:  # noqa: BLE001
            raise SystemExit(f"❌ OKX Europe no acepta la clave: {e}")
        for ok, msg in rows:
            print(("✅ " if ok else "❌ ") + msg)
        print("\nModo configurado: " + settings.okx_exec_mode + " (no se ha enviado ninguna orden)")
        if not all(ok for ok, _ in rows):
            raise SystemExit(1)
        return

    if args.cmd == "lectura":
        from .lectura import write
        print(write(Path.cwd(), settings.data_dir / "ledger.sqlite", settings.public_dir))
        return
    if args.cmd == "ayuda":
        import httpx

        from .help_text import HELP

        print(HELP)
        if args.send:
            if not (settings.telegram_token and settings.telegram_chat_id):
                raise SystemExit("Telegram no está configurado en .env")
            r = httpx.post(f"https://api.telegram.org/bot{settings.telegram_token}/sendMessage",
                           data={"chat_id": settings.telegram_chat_id, "text": HELP}, timeout=15)
            r.raise_for_status()
            print("\n(enviado a Telegram)")
        return

    if args.cmd == "avisar":
        if not (settings.telegram_token and settings.telegram_chat_id):
            raise SystemExit("Telegram no está configurado en .env")
        httpx.post(f"https://api.telegram.org/bot{settings.telegram_token}/sendMessage",
                   data={"chat_id": settings.telegram_chat_id, "text": args.texto}, timeout=15).raise_for_status()
        return

    if args.cmd == "calendario":
        import time as _t

        from .reviews import table
        print(table(_t.time()))
        return
    if args.cmd == "auditar":
        import time as _t

        from .audit import run as audit_run, write as audit_write
        from .summary import LABELS as _L
        rep = audit_run(settings.data_dir, _t.time(), _L)
        p = audit_write(settings.data_dir, rep, _L)
        print(p.read_text(encoding="utf-8"))
        print(f"Guardado en {p}")
        return
    if args.cmd == "marcador":
        import time as _t

        from .ideas import load as ideas_load
        from .scoreboard import build as sb_build, report as sb_report
        from .genome import as_ideas
        from .lab_view import genome_known

        print(sb_report(sb_build(ideas_load() + as_ideas(genome_known(settings.data_dir)),
                                 settings.data_dir / "ledger.sqlite", _t.time())))
        return
    if args.cmd == "genoma":
        from .lab_view import genome as genome_view

        g = genome_view(settings.data_dir)
        print("===== Genoma y torneo")
        print(f"Reglas (fijadas el 17-12-2026): {g['rule']}")
        print(f"Límites: {g['max_alive']} vivas por familia · {g['max_new_per_day']} nuevas al día · siempre en papel")
        for fam, f in g["families"].items():
            print(f"Familia {fam} (base {f['base']}): " + ", ".join(
                f"{p} {lo}" if t == "str" else f"{p} [{lo}-{hi}]" if lo is not None else f"{p} (sí/no)"
                for p, (t, lo, hi) in f["params"].items()))
        if not g["variants"]:
            print("Todavía no hay variantes. El investigador las añade en research/genoma.json de la rama «genoma».")
        for v in g["variants"]:
            d = v.get("detail") or {}
            print(f"  {v['id']} · {v['status']} · {v['idea']}")
            print(f"     {', '.join(f'{k}={x}' for k, x in v['params'].items())}")
            if v.get("why"):
                print(f"     {v['why']}" + (f" · {d['days']:.0f} días, {d['trips']} operaciones" if 'days' in d else ""))
        return
    if args.cmd == "ideas":
        from .ideas import load as ideas_load, table as ideas_table
        print(ideas_table(ideas_load(), args.estado))
        return
    if args.cmd == "cerebro":
        import time as _t

        from .brain.labeler import label_entries, label_samples
        from .brain.memory import Memory

        mem = Memory(settings.data_dir / "brain" / "memory.sqlite")
        if args.accion == "sombra":
            from .brain.shadow import report as shadow_report
            print("\n".join(shadow_report(mem, _t.time())))
            mem.close()
            return
        if args.accion == "etiquetar":
            a = label_samples(mem, settings.data_dir / "market", _t.time())
            b = label_entries(mem, settings.data_dir / "ledger.sqlite")
            c = label_entries(mem, settings.data_dir / "ledger.sqlite", strategy="market_maker_v16", src="vivo_v16")
            print(f"Etiquetadas: {a} muestras, {b} entradas reales de la v4 y {c} de la v16")
        print("Memoria del cerebro (fuente · oportunidades · con resultado · ejecutadas · MAL · grandes · desde → hasta UTC)")
        for r in mem.counts():
            span = (f"{_t.strftime('%d/%m %H:%M', _t.gmtime(r['t0']))} → {_t.strftime('%d/%m %H:%M', _t.gmtime(r['t1']))}"
                    if r["t0"] else "")
            print(f"  {r['src']:<13} {r['n']:>7} · {r['labeled'] or 0:>7} · {r['filled'] or 0:>6} · {r['bad'] or 0:>5} · "
                  f"{r['big'] or 0:>4} · {span}")
        mem.close()
        return
    if args.cmd == "comparar":
        import time as _t
        from datetime import datetime as _dt, timezone as _tz

        from .compare import PARTIAL_CUTOFF, report as compare_report
        cut = (_dt.fromisoformat(args.corte).replace(tzinfo=_tz.utc).timestamp() if args.corte else PARTIAL_CUTOFF)
        print("\n".join(compare_report(settings.data_dir / "ledger.sqlite", _t.time(), cut)))
        return
    if args.cmd == "analizar":
        from .analyze import report as analyze_report

        state_file = settings.public_dir / "state.json"
        if not state_file.exists():
            raise SystemExit(f"No existe {state_file}: arranca primero el laboratorio")
        state = json.loads(state_file.read_text())
        rob_file = Path(__file__).resolve().parent.parent / "web" / "robustez.json"
        robust = json.loads(rob_file.read_text()) if rob_file.exists() else None
        if not args.estrategia:
            print("Estrategias: " + ", ".join(state.get("strategies", {})))
            return
        from .analyze import btc_regime

        print("\n".join(analyze_report(args.estrategia, state, settings.data_dir / "ledger.sqlite", robust,
                                        args.eventos, btc_regime())))
        return

    if args.cmd == "backup":
        from .backup import run as backup_run

        for line in backup_run(settings.data_dir, args.dest, settings.public_dir):
            print(line)
        return

    if args.cmd == "run":
        from .app import App

        if args.feed:
            settings = dataclasses.replace(settings, feed_mode=args.feed)
        # Bucle propio en vez de asyncio.run: al terminar, asyncio.run espera a los hilos auxiliares (p. ej. consultas
        # DNS de una reconexión), que con la red lenta tardan más que los 10 s que PM2 concede antes de matar el
        # proceso. Cuando run() devuelve, el registro y el estado ya están guardados y cerrados: se sale ya.
        loop = asyncio.new_event_loop()
        loop.run_until_complete(App(settings).run(duration=args.seconds))
        logging.shutdown()
        os._exit(0)
    elif args.cmd == "trend-preview":
        from .okx import OkxRest
        from .strategies.trend import TrendStrategy, target_weights

        async def preview() -> None:
            rest = OkxRest()

            class _NoLedger:
                def account(self, *a):
                    from .ledger import PaperAccount
                    return PaperAccount("trend", 0, 0)

                def kv_get(self, *a):
                    return {}

            strat = TrendStrategy(_NoLedger(), rest, settings.trend_universe, 0, 0)
            closes = await strat.load_closes()
            w = target_weights(closes)
            await rest.close()
            print(f"Última vela diaria cerrada: {closes.index[-1].date()}")
            for coin, weight in w.sort_values(ascending=False).items():
                print(f"  {coin:5s} {weight:7.2%}")
            print(f"  efectivo {1 - w.sum():7.2%}")

        asyncio.run(preview())
    elif args.cmd == "summary":
        import time

        import httpx

        from .ledger import Ledger
        from .summary import build_summary

        state_file = settings.public_dir / "state.json"
        if not state_file.exists():
            raise SystemExit(f"No existe {state_file}: arranca primero el laboratorio")
        ledger = Ledger(settings.data_dir / "ledger.sqlite")
        text = build_summary(json.loads(state_file.read_text()), ledger, time.time(), weekly=args.weekly,
                             tz=settings.timezone)
        print(text)
        if args.send:
            if not (settings.telegram_token and settings.telegram_chat_id):
                raise SystemExit("Telegram no está configurado en .env")
            r = httpx.post(f"https://api.telegram.org/bot{settings.telegram_token}/sendMessage",
                           data={"chat_id": settings.telegram_chat_id, "text": text}, timeout=15)
            r.raise_for_status()
            print("\n(enviado a Telegram)")
    elif args.cmd == "liquidations":
        from .liquidations import main as liq_main
        from .okx import OkxRest

        async def ct() -> dict[str, float]:
            rest = OkxRest()
            try:
                return await rest.contract_values()
            finally:
                await rest.close()

        liq_main(settings.data_dir, asyncio.run(ct()))
    elif args.cmd == "report":
        state_file = settings.public_dir / "state.json"
        if not state_file.exists():
            raise SystemExit(f"No existe {state_file}: arranca primero el laboratorio")
        state = json.loads(state_file.read_text())
        for name, s in state["strategies"].items():
            print(f"== {name}: equity {s['equity']:.2f} ({s['return']:+.2%}), caída máx {s['max_drawdown']:.2%}")
            for c in s.get("criteria", []):
                print(f"   [{'x' if c['ok'] else ' '}] {c['label']} → {c['value']}")


if __name__ == "__main__":
    main()
