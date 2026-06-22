from __future__ import annotations

import asyncio
from typing import Dict, Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed


class SocialNotifier(commands.Cog, name="SocialNotifier"):
    def __init__(self, bot):
        self.bot = bot
        self._tasks: Dict[str, asyncio.Task] = {}

    async def _poll_feed(self, guild_id: int, platform: str, source_id: str, channel_id: int):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            await asyncio.sleep(300)
            guild = self.bot.get_guild(guild_id)
            if not guild:
                break
            channel = guild.get_channel(channel_id)
            if not channel:
                break
            row = await self.bot.db.fetchrow(
                "SELECT * FROM notifier_feeds WHERE guild_id = $1 AND platform = $2 AND source_id = $3",
                guild_id, platform, source_id,
            )
            if not row:
                break
            try:
                embed = base_embed(f"New {platform.capitalize()} Post")
                embed.add_field(name="Source", value=source_id)
                embed.add_field(name="Check", value=f"https://{platform}.com/{source_id}")
                embed.set_footer(text="Social Feed Notifier")
                await channel.send(embed=embed)
            except:
                pass

    @commands.hybrid_group(name="notifier", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def notifier(self, ctx: commands.Context):
        rows = await self.bot.db.fetch(
            "SELECT * FROM notifier_feeds WHERE guild_id = $1", ctx.guild.id
        )
        if not rows:
            await ctx.reply(embed=error_embed("No feeds configured."), ephemeral=True)
            return
        embed = base_embed("Social Notifier Feeds")
        for r in rows:
            channel = ctx.guild.get_channel(r["channel_id"])
            embed.add_field(
                name=f"{r['platform'].capitalize()}: {r['source_id']}",
                value=f"Channel: {channel.mention if channel else 'Deleted'}",
                inline=False,
            )
        await ctx.reply(embed=embed)

    @notifier.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_guild)
    async def notifier_setup(self, ctx: commands.Context, platform: str, source_id: str, channel: discord.TextChannel):
        platform = platform.lower()
        if platform not in ("youtube", "twitch", "twitter", "instagram", "tiktok"):
            await ctx.reply(embed=error_embed("Platform must be youtube/twitch/twitter/instagram/tiktok."), ephemeral=True)
            return
        await self.bot.db.execute(
            """INSERT INTO notifier_feeds (guild_id, platform, source_id, channel_id)
               VALUES ($1, $2, $3, $4)
               ON CONFLICT (guild_id, platform, source_id) DO UPDATE SET channel_id = EXCLUDED.channel_id""",
            ctx.guild.id, platform, source_id, channel.id,
        )
        task_id = f"{ctx.guild.id}:{platform}:{source_id}"
        if task_id in self._tasks:
            self._tasks[task_id].cancel()
        self._tasks[task_id] = asyncio.create_task(
            self._poll_feed(ctx.guild.id, platform, source_id, channel.id)
        )
        await ctx.reply(embed=success_embed(f"Notifier set for {platform}/{source_id} in {channel.mention}."))

    @notifier.hybrid_command(name="remove")
    @requires_permission(PermissionBitflags.manage_guild)
    async def notifier_remove(self, ctx: commands.Context, platform: str, source_id: str):
        platform = platform.lower()
        await self.bot.db.execute(
            "DELETE FROM notifier_feeds WHERE guild_id = $1 AND platform = $2 AND source_id = $3",
            ctx.guild.id, platform, source_id,
        )
        task_id = f"{ctx.guild.id}:{platform}:{source_id}"
        if task_id in self._tasks:
            self._tasks[task_id].cancel()
            del self._tasks[task_id]
        await ctx.reply(embed=success_embed(f"Notifier removed for {platform}/{source_id}."))

    @notifier.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_guild)
    async def notifier_reset(self, ctx: commands.Context):
        await self.bot.db.execute("DELETE FROM notifier_feeds WHERE guild_id = $1", ctx.guild.id)
        for task_id in list(self._tasks.keys()):
            if task_id.startswith(f"{ctx.guild.id}:"):
                self._tasks[task_id].cancel()
                del self._tasks[task_id]
        await ctx.reply(embed=success_embed("All notifier feeds removed."))


async def setup(bot):
    await bot.add_cog(SocialNotifier(bot))
