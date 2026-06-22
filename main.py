#!/usr/bin/env python3
from __future__ import annotations

import asyncio
import logging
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


async def main():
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
