#!/usr/bin/env python3
from __future__ import annotations

import asyncio
import logging
import os
import sys

from config import Config
from bot import RelayBot

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logging.getLogger("discord").setLevel(logging.WARNING)
logging.getLogger("asyncio").setLevel(logging.WARNING)


def _log_env():
    dsn = Config.postgres_dsn
    safe_dsn = dsn.split("@")[-1] if "@" in dsn else dsn
    logging.info("POSTGRES_DSN: %s", safe_dsn)
    logging.info("REDIS_DSN: %s", Config.redis_dsn.split("@")[-1] if "@" in Config.redis_dsn else Config.redis_dsn)
    logging.info("LAVALINK: %s:%s", Config.lavalink_host, Config.lavalink_port)
    logging.info("OWNER_IDS: %s", Config.owner_ids)
    logging.info("RENDER: %s", os.getenv("RENDER", "false"))


async def _health_server():
    """Tiny HTTP server so Render free web service doesn't spin down."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", int(os.getenv("PORT", "10000"))))
    s.listen(1)
    s.settimeout(1)
    loop = asyncio.get_event_loop()
    while True:
        try:
            client, _ = await loop.sock_accept(s)
            client.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nOK")
            client.close()
        except asyncio.TimeoutError:
            pass


async def main():
    _log_env()
    if not Config.token:
        logging.critical("DISCORD_TOKEN not set. Exiting.")
        sys.exit(1)

    if os.getenv("RENDER") == "true" or os.getenv("PORT"):
        asyncio.create_task(_health_server())

    bot = RelayBot()
    try:
        await bot.start(Config.token, reconnect=True)
    except KeyboardInterrupt:
        await bot.close()


if __name__ == "__main__":
    asyncio.run(main())
