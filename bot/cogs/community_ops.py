from __future__ import annotations

import asyncio
import random
from datetime import datetime, timedelta, timezone
from typing import Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed, warning_embed, info_embed
from bot.utils import parse_duration, utcnow


class CommunityOps(commands.Cog, name="CommunityOps"):
    def __init__(self, bot):
        self.bot = bot
        self._giveaway_tasks: dict[int, asyncio.Task] = {}
        self._timer_tasks: dict[int, asyncio.Task] = {}

    # ── Giveaways ──

    @commands.hybrid_group(name="gcreate", description="Create a giveaway")
    @requires_permission(PermissionBitflags.manage_guild)
    async def gcreate(self, ctx: commands.Context, duration: str, winners: int, *, prize: str):
        delta = parse_duration(duration)
        if not delta:
            await ctx.reply(embed=error_embed("Invalid duration."), ephemeral=True)
            return
        if winners < 1 or winners > 50:
            await ctx.reply(embed=error_embed("Winners must be 1-50."), ephemeral=True)
            return
        embed = base_embed("Giveaway", f"**{prize}**")
        embed.add_field(name="Ends", value=discord.utils.format_dt(utcnow() + delta, "R"))
        embed.add_field(name="Winners", value=str(winners))
        embed.set_footer(text="React to enter!")
        msg = await ctx.send(embed=embed)
        await msg.add_reaction("\U0001f389")
        await self.bot.db.execute(
            """INSERT INTO giveaways (message_id, guild_id, channel_id, prize, winners_count, ends_at)
               VALUES ($1, $2, $3, $4, $5, $6)""",
            msg.id, ctx.guild.id, ctx.channel.id, prize, winners, utcnow() + delta,
        )
        task = asyncio.create_task(self._end_giveaway(msg.id, delta))
        self._giveaway_tasks[msg.id] = task

    async def _end_giveaway(self, message_id: int, delta: timedelta):
        await asyncio.sleep(delta.total_seconds())
        row = await self.bot.db.fetchrow(
            "SELECT * FROM giveaways WHERE message_id = $1 AND ended = FALSE",
            message_id,
        )
        if not row:
            return
        channel = self.bot.get_channel(row["channel_id"])
        if not channel:
            return
        try:
            msg = await channel.fetch_message(message_id)
        except:
            return
        users = [u async for u in msg.reactions[0].users() if not u.bot] if msg.reactions else []
        if not users:
            await channel.send(embed=warning_embed("Giveaway ended with no entrants."), delete_after=10)
        else:
            winners = random.sample(users, min(len(users), row["winners_count"]))
            await channel.send(f"**Giveaway Winner:** {', '.join(w.mention for w in winners)} won **{row['prize']}**!")
        await self.bot.db.execute("UPDATE giveaways SET ended = TRUE WHERE message_id = $1", message_id)

    @commands.hybrid_command(name="gend", description="End a giveaway early")
    @requires_permission(PermissionBitflags.manage_guild)
    async def gend(self, ctx: commands.Context, message_id: str):
        try:
            mid = int(message_id)
        except:
            await ctx.reply(embed=error_embed("Invalid message ID."), ephemeral=True)
            return
        if mid in self._giveaway_tasks:
            self._giveaway_tasks[mid].cancel()
            del self._giveaway_tasks[mid]
        await self._end_giveaway(mid, timedelta(seconds=0))
        await ctx.reply(embed=success_embed("Giveaway ended."))

    @commands.hybrid_command(name="greroll", description="Reroll a giveaway")
    @requires_permission(PermissionBitflags.manage_guild)
    async def greroll(self, ctx: commands.Context, message_id: str):
        try:
            mid = int(message_id)
        except:
            await ctx.reply(embed=error_embed("Invalid message ID."), ephemeral=True)
            return
        row = await self.bot.db.fetchrow(
            "SELECT * FROM giveaways WHERE message_id = $1 AND ended = TRUE",
            mid,
        )
        if not row:
            await ctx.reply(embed=error_embed("Giveaway not found or not ended."), ephemeral=True)
            return
        channel = self.bot.get_channel(row["channel_id"])
        if not channel:
            return
        try:
            msg = await channel.fetch_message(mid)
        except:
            return
        users = [u async for u in msg.reactions[0].users() if not u.bot] if msg.reactions else []
        if users:
            winner = random.choice(users)
            await ctx.send(f"**New Winner:** {winner.mention} won **{row['prize']}**!")

    # ── Timers ──

    @commands.hybrid_group(name="timer", invoke_without_command=True)
    async def timer(self, ctx: commands.Context):
        await ctx.reply(embed=info_embed("Use `timer tstart <duration> [message]` to start a timer."))

    @timer.hybrid_command(name="tstart")
    async def timer_start(self, ctx: commands.Context, duration: str, *, message: str = "Timer done!"):
        delta = parse_duration(duration)
        if not delta:
            await ctx.reply(embed=error_embed("Invalid duration."), ephemeral=True)
            return
        embed = base_embed("Timer Set", f"Ends {discord.utils.format_dt(utcnow() + delta, 'R')}\nMessage: {message}")
        msg = await ctx.reply(embed=embed)
        await self.bot.db.execute(
            """INSERT INTO timers (message_id, guild_id, channel_id, ends_at, message, status)
               VALUES ($1, $2, $3, $4, $5, 'active')""",
            msg.id, ctx.guild.id, ctx.channel.id, utcnow() + delta, message,
        )
        task = asyncio.create_task(self._timer_expiry(msg.id, delta))
        self._timer_tasks[msg.id] = task

    async def _timer_expiry(self, message_id: int, delta: timedelta):
        await asyncio.sleep(delta.total_seconds())
        row = await self.bot.db.fetchrow(
            "SELECT * FROM timers WHERE message_id = $1 AND status = 'active'",
            message_id,
        )
        if not row:
            return
        channel = self.bot.get_channel(row["channel_id"])
        if channel:
            await channel.send(f"**Timer Ended:** {row['message']} <#{row['channel_id']}>")
        await self.bot.db.execute("UPDATE timers SET status = 'ended' WHERE message_id = $1", message_id)

    @timer.hybrid_command(name="tpause")
    async def timer_pause(self, ctx: commands.Context, message_id: str):
        try:
            mid = int(message_id)
        except:
            await ctx.reply(embed=error_embed("Invalid message ID."), ephemeral=True)
            return
        if mid in self._timer_tasks:
            self._timer_tasks[mid].cancel()
            del self._timer_tasks[mid]
        row = await self.bot.db.fetchrow("SELECT * FROM timers WHERE message_id = $1", mid)
        if row and row["status"] == "active":
            await self.bot.db.execute("UPDATE timers SET status = 'paused' WHERE message_id = $1", mid)
            await ctx.reply(embed=success_embed("Timer paused."))
        else:
            await ctx.reply(embed=error_embed("Timer not found or not active."), ephemeral=True)

    @timer.hybrid_command(name="tresume")
    async def timer_resume(self, ctx: commands.Context, message_id: str):
        try:
            mid = int(message_id)
        except:
            await ctx.reply(embed=error_embed("Invalid message ID."), ephemeral=True)
            return
        row = await self.bot.db.fetchrow("SELECT * FROM timers WHERE message_id = $1 AND status = 'paused'", mid)
        if not row:
            await ctx.reply(embed=error_embed("Timer not found or not paused."), ephemeral=True)
            return
        remaining = (row["ends_at"] - utcnow()).total_seconds()
        if remaining <= 0:
            await self._timer_expiry(mid, timedelta(seconds=0))
        else:
            await self.bot.db.execute("UPDATE timers SET status = 'active' WHERE message_id = $1", mid)
            task = asyncio.create_task(self._timer_expiry(mid, timedelta(seconds=remaining)))
            self._timer_tasks[mid] = task
            await ctx.reply(embed=success_embed("Timer resumed."))

    @timer.hybrid_command(name="tend")
    async def timer_end(self, ctx: commands.Context, message_id: str):
        try:
            mid = int(message_id)
        except:
            await ctx.reply(embed=error_embed("Invalid message ID."), ephemeral=True)
            return
        if mid in self._timer_tasks:
            self._timer_tasks[mid].cancel()
            del self._timer_tasks[mid]
        await self._timer_expiry(mid, timedelta(seconds=0))
        await ctx.reply(embed=success_embed("Timer ended."))

    # ── Polls ──

    @commands.hybrid_command(name="poll", description="Create a native Discord poll")
    @requires_permission(PermissionBitflags.manage_messages)
    async def poll(self, ctx: commands.Context, question: str, *options: str):
        if len(options) < 2 or len(options) > 10:
            await ctx.reply(embed=error_embed("Need 2-10 options."), ephemeral=True)
            return
        if len(question) > 300:
            await ctx.reply(embed=error_embed("Question too long (max 300 chars)."), ephemeral=True)
            return
        formatted = discord.Poll(
            question=question,
            duration=timedelta(hours=24),
        )
        for opt in options:
            if len(opt) > 55:
                await ctx.reply(embed=error_embed(f"Option too long: {opt[:20]}..."), ephemeral=True)
                return
            formatted.add_answer(text=opt)
        await ctx.send(poll=formatted)

    # ── Suggestions ──

    @commands.hybrid_group(name="suggestions", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def suggestions(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM suggestions_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Suggestions not configured."), ephemeral=True)
            return
        channel = ctx.guild.get_channel(config["channel_id"])
        await ctx.reply(embed=info_embed(f"Suggestions channel: {channel.mention if channel else 'Deleted'}"))

    @suggestions.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_guild)
    async def suggestions_setup(self, ctx: commands.Context, channel: discord.TextChannel):
        await self.bot.db.execute(
            """INSERT INTO suggestions_config (guild_id, channel_id)
               VALUES ($1, $2) ON CONFLICT (guild_id) DO UPDATE SET channel_id = EXCLUDED.channel_id""",
            ctx.guild.id, channel.id,
        )
        await ctx.reply(embed=success_embed(f"Suggestions set to {channel.mention}"))

    @suggestions.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_guild)
    async def suggestions_reset(self, ctx: commands.Context):
        await self.bot.db.execute("DELETE FROM suggestions_config WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Suggestions reset."))

    @commands.hybrid_command(name="suggest", description="Submit a suggestion")
    async def suggest(self, ctx: commands.Context, *, suggestion: str):
        config = await self.bot.db.fetchrow("SELECT * FROM suggestions_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Suggestions not configured."), ephemeral=True)
            return
        channel = ctx.guild.get_channel(config["channel_id"])
        if not channel:
            await ctx.reply(embed=error_embed("Suggestions channel deleted."), ephemeral=True)
            return
        embed = base_embed("Suggestion", suggestion)
        embed.set_author(name=ctx.author.display_name, icon_url=ctx.author.display_avatar.url)
        msg = await channel.send(embed=embed)
        await msg.add_reaction("\U0001f44d")
        await msg.add_reaction("\U0001f44e")
        await ctx.reply(embed=success_embed("Suggestion submitted!"))

    # ── Staff Applications ──

    @commands.hybrid_group(name="staffapps", invoke_without_command=True)
    @requires_permission(PermissionBitflags.administrator)
    async def staffapps(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM staff_applications_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Not configured."), ephemeral=True)
            return
        embed = base_embed("Staff Applications")
        embed.add_field(name="Enabled", value="Yes" if config["enabled"] else "No")
        review = ctx.guild.get_channel(config["review_channel_id"]) if config["review_channel_id"] else None
        embed.add_field(name="Review Channel", value=review.mention if review else "Not set")
        await ctx.reply(embed=embed)

    @staffapps.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.administrator)
    async def staffapps_setup(self, ctx: commands.Context, review_channel: discord.TextChannel):
        await self.bot.db.execute(
            """INSERT INTO staff_applications_config (guild_id, enabled, questions, review_channel_id)
               VALUES ($1, TRUE, '["Why do you want to be staff?","What experience do you have?","How active are you?"]'::jsonb, $2)
               ON CONFLICT (guild_id) DO UPDATE SET enabled = TRUE, review_channel_id = EXCLUDED.review_channel_id""",
            ctx.guild.id, review_channel.id,
        )
        await ctx.reply(embed=success_embed(f"Staff applications setup. Review: {review_channel.mention}"))

    @staffapps.hybrid_command(name="disable")
    @requires_permission(PermissionBitflags.administrator)
    async def staffapps_disable(self, ctx: commands.Context):
        await self.bot.db.execute("UPDATE staff_applications_config SET enabled = FALSE WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Staff applications disabled."))

    @staffapps.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.administrator)
    async def staffapps_reset(self, ctx: commands.Context):
        await self.bot.db.execute("DELETE FROM staff_applications_config WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Staff applications reset."))

    @commands.hybrid_command(name="apply", description="Apply for staff")
    async def apply(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow(
            "SELECT * FROM staff_applications_config WHERE guild_id = $1 AND enabled = TRUE",
            ctx.guild.id,
        )
        if not config:
            await ctx.reply(embed=error_embed("Applications not open."), ephemeral=True)
            return
        questions = config["questions"]
        answers = []
        for q in questions:
            await ctx.reply(embed=info_embed(f"**Question:** {q}\nType your answer in chat."))
            def check(m):
                return m.author == ctx.author and m.channel == ctx.channel
            try:
                msg = await self.bot.wait_for("message", timeout=120.0, check=check)
                answers.append(msg.content)
            except asyncio.TimeoutError:
                await ctx.reply(embed=error_embed("Application timed out."), ephemeral=True)
                return
        review = ctx.guild.get_channel(config["review_channel_id"])
        if review:
            embed = base_embed(f"New Application from {ctx.author}")
            for q, a in zip(questions, answers):
                embed.add_field(name=q, value=a[:1024], inline=False)
            await review.send(embed=embed)
        await ctx.reply(embed=success_embed("Application submitted!"))

    # ── Feedback ──

    @commands.hybrid_group(name="feedback", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def feedback(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM feedback_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Not configured."), ephemeral=True)
            return
        channel = ctx.guild.get_channel(config["channel_id"])
        await ctx.reply(embed=info_embed(f"Feedback channel: {channel.mention if channel else 'Deleted'}"))

    @feedback.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_guild)
    async def feedback_setup(self, ctx: commands.Context, channel: discord.TextChannel):
        await self.bot.db.execute(
            """INSERT INTO feedback_config (guild_id, channel_id)
               VALUES ($1, $2) ON CONFLICT (guild_id) DO UPDATE SET channel_id = EXCLUDED.channel_id""",
            ctx.guild.id, channel.id,
        )
        await ctx.reply(embed=success_embed(f"Feedback set to {channel.mention}"))

    @feedback.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_guild)
    async def feedback_reset(self, ctx: commands.Context):
        await self.bot.db.execute("DELETE FROM feedback_config WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Feedback reset."))

    @commands.hybrid_command(name="report", description="Report a bug/issue to bot devs")
    async def report(self, ctx: commands.Context, *, issue: str):
        embed = base_embed("Bug Report", issue)
        embed.set_author(name=str(ctx.author), icon_url=ctx.author.display_avatar.url)
        embed.add_field(name="Guild", value=ctx.guild.name if ctx.guild else "DM")
        for owner_id in self.bot.owner_ids:
            owner = self.bot.get_user(owner_id)
            if owner:
                try:
                    await owner.send(embed=embed)
                except:
                    pass
        await ctx.reply(embed=success_embed("Report sent to the development team."))


async def setup(bot):
    await bot.add_cog(CommunityOps(bot))
