from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiohttp
import discord
from discord.ext import commands
from discord.ext.commands import AutoShardedBot

from bot.database import Database
from bot.template_engine import TemplateEngine, template_engine
from config import Config, Config as BotConfig

log = logging.getLogger("relay")


class RelayBot(AutoShardedBot):
    def __init__(self):
        allowed_mentions = discord.AllowedMentions(
            roles=False, everyone=False, users=True
        )
        intents = discord.Intents.all()

        super().__init__(
            command_prefix=self._get_prefix,
            intents=intents,
            allowed_mentions=allowed_mentions,
            owner_ids=set(BotConfig.owner_ids) if BotConfig.owner_ids else {0},
            case_insensitive=True,
            strip_after_prefix=True,
        )

        self.db: Database = Database()
        self.templates: TemplateEngine = template_engine
        self.session: Optional[aiohttp.ClientSession] = None
        self.config = BotConfig
        self._current_prefixes: Dict[int, str] = {}

    async def _get_prefix(self, bot: commands.Bot, message: discord.Message) -> List[str]:
        if message.guild:
            guild_id = message.guild.id
            if guild_id not in self._current_prefixes:
                prefix = await self.db.get_prefix(guild_id, message.author.id)
                self._current_prefixes[guild_id] = prefix
            else:
                prefix = self._current_prefixes[guild_id]
            user_prefix = await self.db.fetchval(
                "SELECT prefix FROM user_prefixes WHERE user_id = $1 AND guild_id = $2",
                message.author.id, guild_id,
            )
            if user_prefix:
                return [user_prefix, prefix, Config.default_prefix]
            return [prefix, Config.default_prefix]
        return [Config.default_prefix]

    async def setup_hook(self):
        self.session = aiohttp.ClientSession()
        await self.db.connect()
        cogs_dir = Config.Paths.cogs
        for file in cogs_dir.glob("*.py"):
            if file.name.startswith("_"):
                continue
            cog_name = f"bot.cogs.{file.stem}"
            try:
                await self.load_extension(cog_name)
                log.info("Loaded cog: %s", cog_name)
            except Exception as e:
                log.error("Failed to load %s: %s", cog_name, e)

    async def close(self):
        if self.session:
            await self.session.close()
        await self.db.disconnect()
        await super().close()

    async def on_ready(self):
        log.info("Bot ready: %s (ID: %s)", self.user, self.user.id)
        try:
            synced = await self.tree.sync()
            log.info("Synced %d slash commands", len(synced))
        except Exception as e:
            log.warning("Slash sync failed (will retry): %s", e)
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name=f"{len(self.guilds)} servers | r!help",
            )
        )

    async def on_message(self, message: discord.Message, /):
        if message.author.bot or message.author.id == self.user.id:
            return
        if message.guild:
            config = await self.db.guild_config(message.guild.id)
            if message.channel.id in config.get("ignore_channels", []):
                return
            if message.author.id in config.get("ignore_users", []):
                return
            for role_id in config.get("ignore_roles", []):
                if message.author.get_role(role_id):
                    return
            cmd = message.content.split()[0].lower() if message.content else ""
            if cmd.lstrip(Config.default_prefix) in config.get("disabled_commands", []):
                return
        await self.process_commands(message)

    async def on_guild_join(self, guild: discord.Guild):
        await self.db.execute(
            "INSERT INTO guild_config (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
            guild.id,
        )
