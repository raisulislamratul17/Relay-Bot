from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import asyncpg
from asyncpg import Pool

from config import Config

log = logging.getLogger("relay.db")


class Database:
    def __init__(self):
        self.pool: Optional[Pool] = None

    async def connect(self):
        dsn = Config.postgres_dsn
        safe_dsn = dsn.split("@")[-1] if "@" in dsn else dsn
        log.info("Connecting to PostgreSQL: %s", safe_dsn)
        self.pool = await asyncpg.create_pool(
            dsn=dsn,
            min_size=5,
            max_size=20,
            command_timeout=10,
        )
        log.info("PostgreSQL pool ready")
        await self._create_tables()

    async def disconnect(self):
        if self.pool:
            await self.pool.close()

    async def _create_tables(self):
        async with self.pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS guild_config (
                    guild_id BIGINT PRIMARY KEY,
                    prefix TEXT DEFAULT NULL,
                    disabled_modules JSONB DEFAULT '[]'::jsonb,
                    disabled_commands JSONB DEFAULT '[]'::jsonb,
                    ignore_channels JSONB DEFAULT '[]'::jsonb,
                    ignore_roles JSONB DEFAULT '[]'::jsonb,
                    ignore_users JSONB DEFAULT '[]'::jsonb,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS user_prefixes (
                    user_id BIGINT,
                    guild_id BIGINT DEFAULT 0,
                    prefix TEXT NOT NULL,
                    PRIMARY KEY (user_id, guild_id, prefix)
                );

                CREATE TABLE IF NOT EXISTS automod_config (
                    guild_id BIGINT PRIMARY KEY,
                    enabled BOOLEAN DEFAULT FALSE,
                    modules JSONB DEFAULT '{}'::jsonb,
                    punishments JSONB DEFAULT '{}'::jsonb
                );

                CREATE TABLE IF NOT EXISTS automod_whitelist (
                    guild_id BIGINT,
                    target_id BIGINT,
                    target_type TEXT CHECK (target_type IN ('channel','category','role','user')),
                    PRIMARY KEY (guild_id, target_id, target_type)
                );

                CREATE TABLE IF NOT EXISTS antinuke_config (
                    guild_id BIGINT PRIMARY KEY,
                    enabled BOOLEAN DEFAULT FALSE,
                    thresholds JSONB DEFAULT '{}'::jsonb,
                    punishment TEXT DEFAULT 'kick' CHECK (punishment IN ('strip','kick','ban'))
                );

                CREATE TABLE IF NOT EXISTS antinuke_extra_owners (
                    guild_id BIGINT,
                    user_id BIGINT,
                    PRIMARY KEY (guild_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS antinuke_whitelist (
                    guild_id BIGINT,
                    target_id BIGINT,
                    target_type TEXT CHECK (target_type IN ('role','user')),
                    PRIMARY KEY (guild_id, target_id, target_type)
                );

                CREATE TABLE IF NOT EXISTS antibot_config (
                    guild_id BIGINT PRIMARY KEY,
                    enabled BOOLEAN DEFAULT FALSE,
                    punishment TEXT DEFAULT 'kick' CHECK (punishment IN ('kick','ban')),
                    require_inviter_whitelisted BOOLEAN DEFAULT FALSE
                );

                CREATE TABLE IF NOT EXISTS antibot_whitelist (
                    guild_id BIGINT,
                    bot_user_id BIGINT,
                    PRIMARY KEY (guild_id, bot_user_id)
                );

                CREATE TABLE IF NOT EXISTS webhookblock_config (
                    guild_id BIGINT PRIMARY KEY,
                    enabled BOOLEAN DEFAULT FALSE,
                    mode TEXT DEFAULT 'delete_messages' CHECK (mode IN ('delete_messages','delete_webhook')),
                    scope TEXT DEFAULT 'guild' CHECK (scope IN ('guild','channel_list'))
                );

                CREATE TABLE IF NOT EXISTS webhookblock_whitelist (
                    guild_id BIGINT,
                    webhook_id BIGINT,
                    PRIMARY KEY (guild_id, webhook_id)
                );

                CREATE TABLE IF NOT EXISTS jail_config (
                    guild_id BIGINT PRIMARY KEY,
                    enabled BOOLEAN DEFAULT FALSE,
                    role_id BIGINT DEFAULT NULL,
                    channel_id BIGINT DEFAULT NULL,
                    log_channel_id BIGINT DEFAULT NULL,
                    dm_message TEXT DEFAULT 'You have been jailed in {guild}.',
                    channel_message TEXT DEFAULT '{user.mention} has been jailed.',
                    strip_roles BOOLEAN DEFAULT TRUE
                );

                CREATE TABLE IF NOT EXISTS jailed_users (
                    guild_id BIGINT,
                    user_id BIGINT,
                    roles_snapshot JSONB DEFAULT '[]'::jsonb,
                    jailed_at TIMESTAMPTZ DEFAULT NOW(),
                    PRIMARY KEY (guild_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS levels (
                    guild_id BIGINT,
                    user_id BIGINT,
                    xp BIGINT DEFAULT 0,
                    level INT DEFAULT 1,
                    last_message_at TIMESTAMPTZ DEFAULT NULL,
                    PRIMARY KEY (guild_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS level_config (
                    guild_id BIGINT PRIMARY KEY,
                    enabled BOOLEAN DEFAULT FALSE,
                    xp_min INT DEFAULT 15,
                    xp_max INT DEFAULT 25,
                    cooldown_s INT DEFAULT 60,
                    blacklisted_categories JSONB DEFAULT '[]'::jsonb
                );

                CREATE TABLE IF NOT EXISTS message_counts (
                    guild_id BIGINT,
                    user_id BIGINT,
                    total INT DEFAULT 0,
                    daily INT DEFAULT 0,
                    daily_reset_at TIMESTAMPTZ DEFAULT NOW(),
                    PRIMARY KEY (guild_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS voice_stats (
                    guild_id BIGINT,
                    user_id BIGINT,
                    total_seconds INT DEFAULT 0,
                    daily_seconds INT DEFAULT 0,
                    weekly_seconds INT DEFAULT 0,
                    reset_config JSONB DEFAULT '{}'::jsonb,
                    PRIMARY KEY (guild_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS live_leaderboards (
                    guild_id BIGINT,
                    channel_id BIGINT,
                    message_id BIGINT,
                    period TEXT DEFAULT 'daily',
                    type TEXT DEFAULT 'messages',
                    PRIMARY KEY (guild_id, type, period)
                );

                CREATE TABLE IF NOT EXISTS guild_invites_cache (
                    guild_id BIGINT,
                    code TEXT,
                    inviter_id BIGINT DEFAULT NULL,
                    uses INT DEFAULT 0,
                    PRIMARY KEY (guild_id, code)
                );

                CREATE TABLE IF NOT EXISTS invite_attributions (
                    guild_id BIGINT,
                    user_id BIGINT,
                    inviter_id BIGINT,
                    type TEXT DEFAULT 'regular' CHECK (type IN ('regular','fake','leave','bonus')),
                    joined_at TIMESTAMPTZ DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS autoroles (
                    guild_id BIGINT,
                    role_id BIGINT,
                    target_type TEXT CHECK (target_type IN ('human','bot')),
                    PRIMARY KEY (guild_id, role_id, target_type)
                );

                CREATE TABLE IF NOT EXISTS selfrole_panels (
                    guild_id BIGINT,
                    message_id BIGINT,
                    channel_id BIGINT,
                    config JSONB DEFAULT '{}'::jsonb,
                    PRIMARY KEY (guild_id, message_id)
                );

                CREATE TABLE IF NOT EXISTS logging_config (
                    guild_id BIGINT,
                    category TEXT,
                    channel_id BIGINT,
                    enabled BOOLEAN DEFAULT TRUE,
                    PRIMARY KEY (guild_id, category)
                );

                CREATE TABLE IF NOT EXISTS giveaways (
                    message_id BIGINT PRIMARY KEY,
                    guild_id BIGINT,
                    channel_id BIGINT,
                    prize TEXT NOT NULL,
                    winners_count INT DEFAULT 1,
                    ends_at TIMESTAMPTZ NOT NULL,
                    requirements JSONB DEFAULT '{}'::jsonb,
                    ended BOOLEAN DEFAULT FALSE
                );

                CREATE TABLE IF NOT EXISTS timers (
                    message_id BIGINT PRIMARY KEY,
                    guild_id BIGINT,
                    channel_id BIGINT,
                    ends_at TIMESTAMPTZ NOT NULL,
                    message TEXT DEFAULT '',
                    status TEXT DEFAULT 'active' CHECK (status IN ('active','paused','ended'))
                );

                CREATE TABLE IF NOT EXISTS voicemaster_config (
                    guild_id BIGINT PRIMARY KEY,
                    category_id BIGINT DEFAULT NULL,
                    channel_id BIGINT DEFAULT NULL,
                    default_limit INT DEFAULT 0,
                    default_bitrate INT DEFAULT 64000
                );

                CREATE TABLE IF NOT EXISTS temp_channels (
                    channel_id BIGINT PRIMARY KEY,
                    guild_id BIGINT,
                    owner_id BIGINT,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS suggestions_config (
                    guild_id BIGINT PRIMARY KEY,
                    channel_id BIGINT
                );

                CREATE TABLE IF NOT EXISTS staff_applications_config (
                    guild_id BIGINT PRIMARY KEY,
                    enabled BOOLEAN DEFAULT FALSE,
                    questions JSONB DEFAULT '[]'::jsonb,
                    review_channel_id BIGINT DEFAULT NULL
                );

                CREATE TABLE IF NOT EXISTS feedback_config (
                    guild_id BIGINT PRIMARY KEY,
                    channel_id BIGINT
                );

                CREATE TABLE IF NOT EXISTS user_profiles (
                    user_id BIGINT PRIMARY KEY,
                    bio TEXT DEFAULT '',
                    pronouns TEXT DEFAULT '',
                    links JSONB DEFAULT '[]'::jsonb,
                    theme_color INT DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS saved_embeds (
                    guild_id BIGINT,
                    name TEXT,
                    payload JSONB NOT NULL,
                    PRIMARY KEY (guild_id, name)
                );

                CREATE TABLE IF NOT EXISTS notifier_feeds (
                    guild_id BIGINT,
                    platform TEXT,
                    source_id TEXT,
                    channel_id BIGINT,
                    last_seen_id TEXT DEFAULT '',
                    PRIMARY KEY (guild_id, platform, source_id)
                );

                CREATE TABLE IF NOT EXISTS autopost_config (
                    guild_id BIGINT,
                    category TEXT,
                    channel_id BIGINT,
                    interval_minutes INT DEFAULT 60,
                    PRIMARY KEY (guild_id, category)
                );

                CREATE TABLE IF NOT EXISTS greet_config (
                    guild_id BIGINT PRIMARY KEY,
                    channel_id BIGINT DEFAULT NULL,
                    message TEXT DEFAULT 'Welcome {user.mention} to {guild}!',
                    card_enabled BOOLEAN DEFAULT FALSE
                );

                CREATE TABLE IF NOT EXISTS farewell_config (
                    guild_id BIGINT PRIMARY KEY,
                    channel_id BIGINT DEFAULT NULL,
                    message TEXT DEFAULT '{user} has left {guild}.'
                );

                CREATE TABLE IF NOT EXISTS autoresponder (
                    guild_id BIGINT,
                    trigger TEXT,
                    response TEXT NOT NULL,
                    PRIMARY KEY (guild_id, trigger)
                );

                CREATE TABLE IF NOT EXISTS autoreact (
                    guild_id BIGINT,
                    trigger TEXT,
                    emoji TEXT NOT NULL,
                    PRIMARY KEY (guild_id, trigger)
                );

                CREATE TABLE IF NOT EXISTS warnings (
                    id BIGSERIAL PRIMARY KEY,
                    guild_id BIGINT,
                    user_id BIGINT,
                    moderator_id BIGINT,
                    reason TEXT DEFAULT '',
                    warned_at TIMESTAMPTZ DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS afk_users (
                    user_id BIGINT,
                    guild_id BIGINT,
                    message TEXT DEFAULT '',
                    since TIMESTAMPTZ DEFAULT NOW(),
                    PRIMARY KEY (user_id, guild_id)
                );

                CREATE TABLE IF NOT EXISTS user_notes (
                    guild_id BIGINT,
                    user_id BIGINT,
                    note TEXT,
                    moderator_id BIGINT,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS name_history (
                    user_id BIGINT,
                    name TEXT,
                    name_type TEXT CHECK (name_type IN ('username','nickname')),
                    changed_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)

    async def execute(self, query: str, *args) -> str:
        async with self.pool.acquire() as conn:
            return await conn.execute(query, *args)

    async def fetch(self, query: str, *args) -> List[asyncpg.Record]:
        async with self.pool.acquire() as conn:
            return await conn.fetch(query, *args)

    async def fetchrow(self, query: str, *args) -> Optional[asyncpg.Record]:
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(query, *args)

    async def fetchval(self, query: str, *args):
        async with self.pool.acquire() as conn:
            return await conn.fetchval(query, *args)

    async def guild_config(self, guild_id: int) -> Dict[str, Any]:
        row = await self.fetchrow(
            "SELECT * FROM guild_config WHERE guild_id = $1", guild_id
        )
        if not row:
            await self.execute(
                "INSERT INTO guild_config (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
                guild_id,
            )
            return {"guild_id": guild_id, "prefix": None, "disabled_modules": [], "disabled_commands": [], "ignore_channels": [], "ignore_roles": [], "ignore_users": []}
        return dict(row)

    async def get_prefix(self, guild_id: int, user_id: int) -> str:
        user_row = await self.fetchrow(
            "SELECT prefix FROM user_prefixes WHERE user_id = $1 AND guild_id = $2",
            user_id, guild_id,
        )
        if user_row:
            return user_row["prefix"]
        guild_row = await self.fetchrow(
            "SELECT prefix FROM guild_config WHERE guild_id = $1",
            guild_id,
        )
        if guild_row and guild_row["prefix"]:
            return guild_row["prefix"]
        return Config.default_prefix

    async def set_guild_prefix(self, guild_id: int, prefix: str):
        await self.execute(
            """INSERT INTO guild_config (guild_id, prefix)
               VALUES ($1, $2)
               ON CONFLICT (guild_id) DO UPDATE SET prefix = EXCLUDED.prefix, updated_at = NOW()""",
            guild_id, prefix,
        )

    async def set_user_prefix(self, user_id: int, guild_id: int, prefix: str):
        await self.execute(
            """INSERT INTO user_prefixes (user_id, guild_id, prefix)
               VALUES ($1, $2, $3)
               ON CONFLICT (user_id, guild_id, prefix) DO NOTHING""",
            user_id, guild_id, prefix,
        )
