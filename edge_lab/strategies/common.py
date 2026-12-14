"""Piezas compartidas por las estrategias de perpetuos."""

from __future__ import annotations

from datetime import datetime, timezone

from ..ledger import Ledger, PaperAccount
from ..market import MarketState


def utc_day(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def utc_midnight(ts: float) -> float:
    d = datetime.fromtimestamp(ts, timezone.utc)
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()


class FundingSettler:
    """Cobra o paga el funding de las posiciones en perpetuos cuando llega cada liquidación.

    OKX publica la tasa del periodo en curso y la hora de liquidación (fundingTime). Al pasar esa hora con
    posición abierta se aplica: pago = posición × precio × tasa (tasa positiva: los largos pagan).
    """

    def __init__(self, ledger: Ledger, market: MarketState, account: PaperAccount, strategy: str):
        self.ledger = ledger
        self.market = market
        self.account = account
        self.strategy = strategy
        self.key = f"{strategy}.funding_done"
        self.done: dict[str, float] = ledger.kv_get(self.key, {}) or {}
        self.pending: dict[str, tuple[float, float]] = {}  # inst -> (fundingTime, tasa) visto antes de liquidarse

    def check(self, now: float) -> float:
        """Devuelve el total pagado (positivo) o cobrado (negativo) en esta llamada."""
        total = 0.0
        for inst in list(self.pending):
            if inst not in self.account.positions:
                self.pending.pop(inst)  # sin posición en esta liquidación: nada que pagar
        for inst, qty in list(self.account.positions.items()):
            due = self.pending.get(inst)
            if due and due[0] <= now and self.done.get(inst, 0) < due[0]:
                q = self.market.quote(inst, max_age=600, now=now)
                if q is not None:
                    amount = qty * q.mid * due[1]
                    self.account.charge(amount)
                    self.done[inst] = due[0]
                    total += amount
                    verb = "pagado" if amount >= 0 else "cobrado"
                    self.ledger.event("info", self.strategy,
                                      f"funding {inst}: {verb} {abs(amount):.4f} USDT (tasa {due[1]:.4%})", now)
            f = self.market.funding.get(inst)
            if f is not None and f.next_ts > now:
                self.pending[inst] = (f.next_ts, f.rate)
        if total:
            self.ledger.kv_set(self.key, self.done)
            self.ledger.save_account(self.account)
        return total
