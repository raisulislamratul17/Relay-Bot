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


async def main():
    _log_env()
    if not Config.token:
        logging.critical("DISCORD_TOKEN not set. Exiting.")
        sys.exit(1)
    bot = RelayBot()
    try:
        await bot.start(Config.token, reconnect=True)
    except KeyboardInterrupt:
        await bot.close()


if __name__ == "__main__":
    asyncio.run(main())
