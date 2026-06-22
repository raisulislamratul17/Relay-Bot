from __future__ import annotations

import asyncio
import random
from datetime import datetime, timezone
from typing import Dict, Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed

AUTOPOST_CATEGORIES = ["pfp", "banner", "avatar", "wallpaper", "food", "nature", "anime", "art"]


class AutoPost(commands.Cog, name="AutoPost"):
    def __init__(self, bot):
        self.bot = bot
        self._tasks: Dict[str, asyncio.Task] = {}

    async def _post_loop(self, guild_id: int, category: str, channel_id: int, interval: int):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            await asyncio.sleep(interval * 60)
            guild = self.bot.get_guild(guild_id)
            if not guild:
                break
            channel = guild.get_channel(channel_id)
            if not channel:
                break
            config = await self.bot.db.fetchrow(
                "SELECT channel_id FROM autopost_config WHERE guild_id = $1 AND category = $2",
                guild_id, category,
            )
            if not config:
                break
            try:
                embed = base_embed(f"AutoPost: {category.capitalize()}")
                embed.set_image(url=f"https://picsum.photos/seed/{random.randint(0, 99999)}/800/600")
                embed.set_footer(text=f"Auto-posted every {interval} min")
                await channel.send(embed=embed)
            except:
                pass

    @commands.hybrid_group(name="autopost", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def autopost(self, ctx: commands.Context):
        rows = await self.bot.db.fetch(
            "SELECT * FROM autopost_config WHERE guild_id = $1 AND category NOT LIKE 'reposter_%'",
            ctx.guild.id,
        )
        if not rows:
            await ctx.reply(embed=error_embed("No autopost configured."), ephemeral=True)
            return
        embed = base_embed("AutoPost Configuration")
        for r in rows:
            channel = ctx.guild.get_channel(r["channel_id"])
            embed.add_field(
                name=r["category"].capitalize(),
                value=f"{channel.mention if channel else 'Deleted'} | Every {r['interval_minutes']}m",
                inline=True,
            )
        await ctx.reply(embed=embed)

    @autopost.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_guild)
    async def autopost_setup(self, ctx: commands.Context, category: str, channel: discord.TextChannel, interval: int = 60):
        category = category.lower()
        if category not in AUTOPOST_CATEGORIES:
            await ctx.reply(embed=error_embed(f"Category must be one of: {', '.join(AUTOPOST_CATEGORIES)}"), ephemeral=True)
            return
        await self.bot.db.execute(
            """INSERT INTO autopost_config (guild_id, category, channel_id, interval_minutes)
               VALUES ($1, $2, $3, $4)
               ON CONFLICT (guild_id, category) DO UPDATE SET channel_id = EXCLUDED.channel_id, interval_minutes = EXCLUDED.interval_minutes""",
            ctx.guild.id, category, channel.id, interval,
        )
        task_id = f"{ctx.guild.id}:{category}"
        if task_id in self._tasks:
            self._tasks[task_id].cancel()
        self._tasks[task_id] = asyncio.create_task(
            self._post_loop(ctx.guild.id, category, channel.id, interval)
        )
        await ctx.reply(embed=success_embed(f"AutoPost for {category} set in {channel.mention} every {interval} min."))

    @autopost.hybrid_command(name="remove")
    @requires_permission(PermissionBitflags.manage_guild)
    async def autopost_remove(self, ctx: commands.Context, category: str):
        category = category.lower()
        await self.bot.db.execute(
            "DELETE FROM autopost_config WHERE guild_id = $1 AND category = $2",
            ctx.guild.id, category,
        )
        task_id = f"{ctx.guild.id}:{category}"
        if task_id in self._tasks:
            self._tasks[task_id].cancel()
            del self._tasks[task_id]
        await ctx.reply(embed=success_embed(f"AutoPost for {category} removed."))

    @autopost.hybrid_command(name="status")
    @requires_permission(PermissionBitflags.manage_guild)
    async def autopost_status(self, ctx: commands.Context):
        await ctx.invoke(self.autopost)

    @autopost.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_guild)
    async def autopost_reset(self, ctx: commands.Context):
        await self.bot.db.execute(
            "DELETE FROM autopost_config WHERE guild_id = $1 AND category NOT LIKE 'reposter_%'",
            ctx.guild.id,
        )
        for task_id in list(self._tasks.keys()):
            if task_id.startswith(f"{ctx.guild.id}:"):
                self._tasks[task_id].cancel()
                del self._tasks[task_id]
        await ctx.reply(embed=success_embed("All autopost tasks removed."))


async def setup(bot):
    await bot.add_cog(AutoPost(bot))
