from __future__ import annotations

import os
from pathlib import Path
from typing import Final, List

from dotenv import load_dotenv

load_dotenv()


class Config:
    token: Final[str] = os.getenv("DISCORD_TOKEN", "")
    postgres_dsn: Final[str] = os.getenv("POSTGRES_DSN", "postgresql://localhost:5432/relay")
    redis_dsn: Final[str] = os.getenv("REDIS_DSN", "redis://localhost:6379/0")

    lavalink_host: Final[str] = os.getenv("LAVALINK_HOST", "localhost")
    lavalink_port: Final[int] = int(os.getenv("LAVALINK_PORT", "2333"))
    lavalink_password: Final[str] = os.getenv("LAVALINK_PASSWORD", "youshallnotpass")

    topgg_token: Final[str] = os.getenv("TOPGG_TOKEN", "")

    owner_ids: Final[List[int]] = [
        int(i) for i in os.getenv("OWNER_IDS", "").split(",") if i.strip()
    ]

    default_prefix: Final[str] = "r!"
    max_prefix_length: Final[int] = 10

    bot_name: Final[str] = "relay"
    bot_color: Final[int] = 0x5865F2
    support_url: Final[str] = "https://discord.gg/relay"
    invite_url: Final[str] = "https://discord.com/oauth2/authorize?client_id=YOUR_CLIENT_ID&permissions=8&scope=bot%20applications.commands"

    version: Final[str] = "2.0.0"

    class Paths:
        root: Final[Path] = Path(__file__).resolve().parent
        cogs: Final[Path] = root / "bot" / "cogs"

    class Cooldowns:
        default: Final[int] = 3
        mod: Final[int] = 1
        music: Final[int] = 2

    class Limits:
        max_warns: Final[int] = 100
        max_giveaway_winners: Final[int] = 50
        max_leveling_xp_min: Final[int] = 100
        max_leveling_xp_max: Final[int] = 1000
        max_leveling_cooldown: Final[int] = 300
        max_autoroles: Final[int] = 20
        max_selfrole_panels: Final[int] = 10
        max_log_categories: Final[int] = 50
        max_prefixes_per_user: Final[int] = 5
        max_prefixes_per_guild: Final[int] = 5
        timer_max_duration_days: Final[int] = 365
        osint_rate_limit: Final[int] = 5
        osint_rate_window: Final[int] = 60
        repost_max_size_mb: Final[int] = 25
