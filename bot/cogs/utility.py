from __future__ import annotations

import math
import os
import platform
import random
import time
from typing import Optional

import discord
import psutil
from discord.ext import commands

from bot.shared.embed_utils import base_embed, error_embed, success_embed, info_embed
from bot.utils import utcnow
from config import Config


class Utility(commands.Cog, name="Utility"):
    def __init__(self, bot):
        self.bot = bot
        self.start_time = time.time()

    @commands.hybrid_command(name="ping", description="Check bot latency")
    async def ping(self, ctx: commands.Context):
        ws = round(self.bot.latency * 1000)
        embed = base_embed("Pong!")
        embed.add_field(name="WebSocket", value=f"{ws}ms")
        before = time.monotonic()
        msg = await ctx.reply(embed=embed)
        after = time.monotonic()
        embed.add_field(name="Typing", value=f"{(after - before) * 1000:.0f}ms")
        await msg.edit(embed=embed)

    @commands.hybrid_command(name="uptime", description="Show bot uptime")
    async def uptime(self, ctx: commands.Context):
        delta = time.time() - self.start_time
        days, remainder = divmod(int(delta), 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes, seconds = divmod(remainder, 60)
        await ctx.reply(embed=info_embed(f"Uptime: {days}d {hours}h {minutes}m {seconds}s"))

    @commands.hybrid_command(name="stats", description="Show bot statistics")
    async def stats(self, ctx: commands.Context):
        embed = base_embed(f"{Config.bot_name} Statistics")
        embed.add_field(name="Servers", value=str(len(self.bot.guilds)), inline=True)
        embed.add_field(name="Users", value=str(sum(g.member_count for g in self.bot.guilds)), inline=True)
        embed.add_field(name="Shards", value=str(self.bot.shard_count or 1), inline=True)
        embed.add_field(name="Commands", value=str(len(list(self.bot.walk_commands()))), inline=True)
        embed.add_field(name="Python", value=platform.python_version(), inline=True)
        embed.add_field(name="discord.py", value=discord.__version__, inline=True)
        process = psutil.Process(os.getpid())
        embed.add_field(name="Memory", value=f"{process.memory_info().rss / 1024 / 1024:.1f} MB", inline=True)
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="serverinfo", description="Show server information")
    async def serverinfo(self, ctx: commands.Context):
        guild = ctx.guild
        embed = base_embed(guild.name)
        embed.set_thumbnail(url=guild.icon.url if guild.icon else None)
        embed.add_field(name="Owner", value=guild.owner.mention if guild.owner else "Unknown")
        embed.add_field(name="Members", value=str(guild.member_count))
        embed.add_field(name="Channels", value=str(len(guild.channels)))
        embed.add_field(name="Roles", value=str(len(guild.roles)))
        embed.add_field(name="Boosts", value=str(guild.premium_subscription_count))
        embed.add_field(name="Level", value=str(guild.premium_tier))
        embed.add_field(name="Created", value=discord.utils.format_dt(guild.created_at, "R"))
        if guild.banner:
            embed.set_image(url=guild.banner.url)
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="userinfo", description="Show user information")
    async def userinfo(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        member = member or ctx.author
        embed = base_embed(member.display_name)
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(name="ID", value=str(member.id))
        embed.add_field(name="Bot", value="Yes" if member.bot else "No")
        embed.add_field(name="Joined", value=discord.utils.format_dt(member.joined_at, "R") if member.joined_at else "Unknown")
        embed.add_field(name="Registered", value=discord.utils.format_dt(member.created_at, "R"))
        roles = [r.mention for r in member.roles[1:]]
        if roles:
            embed.add_field(name=f"Roles [{len(roles)}]", value=", ".join(roles[:10]), inline=False)
        top_role = member.top_role if member.roles[1:] else None
        if top_role:
            embed.add_field(name="Top Role", value=top_role.mention, inline=True)
        if member.voice:
            embed.add_field(name="Voice", value=member.voice.channel.mention)
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="avatar", description="Get a user's avatar")
    async def avatar(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        member = member or ctx.author
        embed = base_embed(f"{member.display_name}'s Avatar")
        embed.set_image(url=member.display_avatar.url)
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="banner", description="Get a user's banner")
    async def banner(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        member = member or ctx.author
        user = await self.bot.fetch_user(member.id)
        if user.banner:
            embed = base_embed(f"{member.display_name}'s Banner")
            embed.set_image(url=user.banner.url)
            await ctx.reply(embed=embed)
        else:
            await ctx.reply(embed=error_embed("No banner found."), ephemeral=True)

    @commands.hybrid_command(name="botinfo", description="Show bot information")
    async def botinfo(self, ctx: commands.Context):
        embed = base_embed(f"{Config.bot_name} Info")
        embed.add_field(name="Version", value=Config.version)
        embed.add_field(name="Support", value=f"[Join]({Config.support_url})")
        embed.add_field(name="Invite", value=f"[Invite]({Config.invite_url})")
        embed.set_footer(text=f"Made by the relay team")
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="membercount", description="Show server member count")
    async def membercount(self, ctx: commands.Context):
        guild = ctx.guild
        members = guild.members
        bots = sum(1 for m in members if m.bot)
        humans = len(members) - bots
        embed = base_embed(f"Member Count for {guild.name}")
        embed.add_field(name="Total", value=str(len(members)))
        embed.add_field(name="Humans", value=str(humans))
        embed.add_field(name="Bots", value=str(bots))
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="afk", description="Set AFK status")
    async def afk(self, ctx: commands.Context, *, message: str = "AFK"):
        await self.bot.db.execute(
            "INSERT INTO afk_users (user_id, guild_id, message, since) VALUES ($1, $2, $3, $4) ON CONFLICT (user_id, guild_id) DO UPDATE SET message = EXCLUDED.message, since = EXCLUDED.since",
            ctx.author.id, ctx.guild.id, message, utcnow(),
        )
        await ctx.reply(embed=success_embed(f"AFK set: {message}"))

    @commands.hybrid_command(name="math", description="Evaluate a math expression")
    async def math(self, ctx: commands.Context, *, expression: str):
        allowed = "0123456789+-*/(). "
        if not all(c in allowed for c in expression):
            await ctx.reply(embed=error_embed("Only basic math allowed."), ephemeral=True)
            return
        try:
            result = eval(expression, {"__builtins__": {}}, {})
            await ctx.reply(embed=success_embed(f"**{expression}** = {result}"))
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Error: {e}"), ephemeral=True)

    @commands.hybrid_command(name="vote", description="Get Top.gg vote link")
    async def vote(self, ctx: commands.Context):
        embed = base_embed("Vote for relay!")
        embed.description = f"Support the bot by voting! [Vote here](https://top.gg/bot/{self.bot.user.id}/vote)"
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="support", description="Get support server invite")
    async def support(self, ctx: commands.Context):
        await ctx.reply(embed=info_embed(f"Join the support server: {Config.support_url}"))

    @commands.hybrid_command(name="invite", description="Get bot invite link")
    async def invite(self, ctx: commands.Context):
        await ctx.reply(embed=info_embed(f"Invite me: {Config.invite_url}"))

    @commands.hybrid_command(name="steal", description="Steal an emoji from another server")
    @requires_permission(PermissionBitflags.manage_guild)
    async def steal(self, ctx: commands.Context, emoji: str, *, name: Optional[str] = None):
        try:
            parsed = await commands.PartialEmojiConverter().convert(ctx, emoji)
            if not parsed.id:
                await ctx.reply(embed=error_embed("Invalid custom emoji."))
                return
            async with self.bot.session.get(parsed.url) as resp:
                data = await resp.read()
            new_emoji = await ctx.guild.create_custom_emoji(name=name or parsed.name, image=data)
            await ctx.reply(embed=success_embed(f"Stolen {new_emoji} as :{new_emoji.name}:"))
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Failed: {e}"), ephemeral=True)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        if message.mentions:
            for mention in message.mentions:
                row = await self.bot.db.fetchrow(
                    "SELECT * FROM afk_users WHERE user_id = $1 AND guild_id = $2",
                    mention.id, message.guild.id,
                )
                if row:
                    await message.channel.send(
                        f"{mention.mention} is AFK: {row['message']} ({discord.utils.format_dt(row['since'], 'R')})",
                        delete_after=10,
                    )
        if message.author.id:
            await self.bot.db.execute(
                "DELETE FROM afk_users WHERE user_id = $1 AND guild_id = $2",
                message.author.id, message.guild.id,
            )


async def setup(bot):
    await bot.add_cog(Utility(bot))
