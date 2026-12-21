"""Share a short-lived statistics snapshot between viewers of the same run."""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable

from fastapi import HTTPException


class Channel:
    def __init__(self):
        self.listeners = 0
        self.lock = asyncio.Lock()
        self.updated = 0.0
        self.frame = ""

    async def read(self, code, snapshot):
        async with self.lock:
            loop = asyncio.get_running_loop()
            if not self.frame or loop.time() - self.updated >= 0.95:
                started = loop.time()
                data = await snapshot(code)
                self.frame = "data: " + json.dumps(data, ensure_ascii=False) + "\n\n"
                self.updated = started
            return self.frame


_channels: dict[str, Channel] = {}


async def invalidate(code: str):
    # After an organizer action, new viewers must not get an outdated snapshot.
    if channel := _channels.get(code):
        async with channel.lock:
            channel.frame = ""


async def stream(code: str, snapshot: Callable[[str], Awaitable[dict]]):
    channel = _channels.setdefault(code, Channel())
    channel.listeners += 1
    try:
        last = None
        ticks = 0
        while True:
            try:
                frame = await channel.read(code, snapshot)
            except HTTPException as error:
                if error.status_code != 404:
                    raise
                yield "event: removed\ndata: {}\n\n"
                return
            except Exception:
                logging.getLogger(__name__).exception("Cannot read live statistics")
                return  # EventSource reconnects automatically.
            if frame != last:
                last = frame
                ticks = 0
                yield frame
            elif ticks >= 10:
                ticks = 0
                yield "event: ping\ndata: {}\n\n"
            await asyncio.sleep(1)
            ticks += 1
    finally:
        channel.listeners -= 1
        if not channel.listeners:
            del _channels[code]
