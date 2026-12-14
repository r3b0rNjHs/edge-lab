"""Avisos al móvil por Telegram (opcional: sin token configurado no hace nada)."""

from __future__ import annotations

import asyncio
import logging

import httpx

log = logging.getLogger(__name__)


class Notifier:
    def __init__(self, token: str | None, chat_id: str | None):
        self.token = token
        self.chat_id = chat_id
        self.queue: asyncio.Queue[str] = asyncio.Queue(maxsize=200)

    @property
    def enabled(self) -> bool:
        return bool(self.token and self.chat_id)

    def __call__(self, message: str) -> None:
        if not self.enabled:
            return
        try:
            self.queue.put_nowait(message)
        except asyncio.QueueFull:
            log.warning("cola de Telegram llena; aviso descartado")

    async def run(self) -> None:
        if not self.enabled:
            return
        async with httpx.AsyncClient(timeout=10, trust_env=True) as client:
            while True:
                msg = await self.queue.get()
                try:
                    r = await client.post(
                        f"https://api.telegram.org/bot{self.token}/sendMessage",
                        data={"chat_id": self.chat_id, "text": msg},
                    )
                    r.raise_for_status()
                except httpx.HTTPError as e:
                    log.warning("Telegram: %s", e)
                await asyncio.sleep(1.1)  # límite de Telegram: ~1 mensaje/segundo por chat
