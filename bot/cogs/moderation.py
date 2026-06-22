from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed, warning_embed
from bot.template_engine import template_engine
from bot.utils import ConfirmView, parse_duration, utcnow


class Moderation(commands.Cog, name="Moderation"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="ban", description="Ban a member from the server")
    @requires_permission(PermissionBitflags.ban)
    @commands.bot_has_permissions(ban_members=True)
    async def ban(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided."):
        if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
            await ctx.reply(embed=error_embed("You cannot ban someone with a higher or equal role."), ephemeral=True)
            return
        await member.ban(reason=f"{ctx.author}: {reason}")
        await ctx.reply(embed=success_embed(f"Banned {member.mention} | {reason}"))

    @commands.hybrid_command(name="unban", description="Unban a user by ID")
    @requires_permission(PermissionBitflags.ban)
    @commands.bot_has_permissions(ban_members=True)
    async def unban(self, ctx: commands.Context, user_id: str):
        try:
            user = await self.bot.fetch_user(int(user_id))
            await ctx.guild.unban(user, reason=f"Unbanned by {ctx.author}")
            await ctx.reply(embed=success_embed(f"Unbanned {user.mention}"))
        except discord.NotFound:
            await ctx.reply(embed=error_embed("User not found or not banned."), ephemeral=True)

    @commands.hybrid_command(name="kick", description="Kick a member from the server")
    @requires_permission(PermissionBitflags.kick)
    @commands.bot_has_permissions(kick_members=True)
    async def kick(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided."):
        if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
            await ctx.reply(embed=error_embed("You cannot kick someone with a higher or equal role."), ephemeral=True)
            return
        await member.kick(reason=f"{ctx.author}: {reason}")
        await ctx.reply(embed=success_embed(f"Kicked {member.mention} | {reason}"))

    @commands.hybrid_command(name="mute", aliases=["timeout"], description="Timeout a member")
    @requires_permission(PermissionBitflags.moderate_members)
    @commands.bot_has_permissions(moderate_members=True)
    async def mute(self, ctx: commands.Context, member: discord.Member, duration: str = "10m", *, reason: str = "No reason provided."):
        delta = parse_duration(duration)
        if not delta or delta.total_seconds() > 2419200:
            await ctx.reply(embed=error_embed("Invalid duration. Max 28 days. Format: 1d/2h/30m."), ephemeral=True)
            return
        if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
            await ctx.reply(embed=error_embed("You cannot mute someone with a higher or equal role."), ephemeral=True)
            return
        await member.timeout(delta, reason=f"{ctx.author}: {reason}")
        await ctx.reply(embed=success_embed(f"Muted {member.mention} for {duration} | {reason}"))

    @commands.hybrid_command(name="unmute", description="Remove timeout from a member")
    @requires_permission(PermissionBitflags.moderate_members)
    @commands.bot_has_permissions(moderate_members=True)
    async def unmute(self, ctx: commands.Context, member: discord.Member):
        await member.timeout(None, reason=f"Unmuted by {ctx.author}")
        await ctx.reply(embed=success_embed(f"Unmuted {member.mention}"))

    @commands.hybrid_command(name="warn", description="Warn a member")
    @requires_permission(PermissionBitflags.manage_messages)
    async def warn(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided."):
        await self.bot.db.execute(
            "INSERT INTO warnings (guild_id, user_id, moderator_id, reason) VALUES ($1, $2, $3, $4)",
            ctx.guild.id, member.id, ctx.author.id, reason,
        )
        await ctx.reply(embed=success_embed(f"Warned {member.mention} | {reason}"))

    @commands.hybrid_command(name="warnings", description="View warnings for a member")
    @requires_permission(PermissionBitflags.manage_messages)
    async def warnings(self, ctx: commands.Context, member: discord.Member):
        rows = await self.bot.db.fetch(
            "SELECT * FROM warnings WHERE guild_id = $1 AND user_id = $2 ORDER BY warned_at DESC",
            ctx.guild.id, member.id,
        )
        if not rows:
            await ctx.reply(embed=info_embed(f"{member.mention} has no warnings."))
            return
        embed = base_embed(f"Warnings for {member.display_name}")
        for r in rows:
            mod = ctx.guild.get_member(r["moderator_id"])
            mod_name = mod.display_name if mod else "Unknown"
            embed.add_field(name=f"#{r['id']} by {mod_name}", value=f"Reason: {r['reason']}\n{r['warned_at'].strftime('%Y-%m-%d %H:%M UTC')}", inline=False)
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="clearwarn", description="Remove a specific warning by ID")
    @requires_permission(PermissionBitflags.manage_messages)
    async def clearwarn(self, ctx: commands.Context, warning_id: int):
        row = await self.bot.db.fetchrow("DELETE FROM warnings WHERE id = $1 AND guild_id = $2 RETURNING id", warning_id, ctx.guild.id)
        if row:
            await ctx.reply(embed=success_embed(f"Cleared warning #{warning_id}"))
        else:
            await ctx.reply(embed=error_embed("Warning not found."), ephemeral=True)

    @commands.hybrid_command(name="softban", description="Ban and immediately unban to purge messages")
    @requires_permission(PermissionBitflags.ban)
    @commands.bot_has_permissions(ban_members=True)
    async def softban(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided."):
        await member.ban(reason=f"Softban by {ctx.author}: {reason}", delete_message_days=1)
        await ctx.guild.unban(member, reason="Softban complete")
        await ctx.reply(embed=success_embed(f"Softbanned {member.mention} | {reason}"))

    @commands.hybrid_command(name="tempban", description="Temporarily ban a member")
    @requires_permission(PermissionBitflags.ban)
    @commands.bot_has_permissions(ban_members=True)
    async def tempban(self, ctx: commands.Context, member: discord.Member, duration: str = "1d", *, reason: str = "No reason provided."):
        delta = parse_duration(duration)
        if not delta:
            await ctx.reply(embed=error_embed("Invalid duration. Format: 1d/2h/30m."), ephemeral=True)
            return
        await member.ban(reason=f"Tempban by {ctx.author}: {reason}", delete_message_days=0)
        async def unban_later():
            await asyncio.sleep(delta.total_seconds())
            try:
                await ctx.guild.unban(member, reason="Tempban expired")
            except:
                pass
        asyncio.create_task(unban_later())
        await ctx.reply(embed=success_embed(f"Tempbanned {member.mention} for {duration} | {reason}"))

    @commands.hybrid_command(name="lock", description="Lock a channel")
    @requires_permission(PermissionBitflags.manage_channels)
    @commands.bot_has_permissions(manage_channels=True)
    async def lock(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        await channel.set_permissions(ctx.guild.default_role, send_messages=False, reason=f"Locked by {ctx.author}")
        await ctx.reply(embed=success_embed(f"Locked {channel.mention}"))

    @commands.hybrid_command(name="unlock", description="Unlock a channel")
    @requires_permission(PermissionBitflags.manage_channels)
    @commands.bot_has_permissions(manage_channels=True)
    async def unlock(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        await channel.set_permissions(ctx.guild.default_role, send_messages=None, reason=f"Unlocked by {ctx.author}")
        await ctx.reply(embed=success_embed(f"Unlocked {channel.mention}"))

    @commands.hybrid_command(name="slowmode", description="Set slowmode on a channel")
    @requires_permission(PermissionBitflags.manage_channels)
    async def slowmode(self, ctx: commands.Context, seconds: int = 5, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        await channel.edit(slowmode_delay=min(seconds, 21600))
        await ctx.reply(embed=success_embed(f"Slowmode set to {seconds}s in {channel.mention}"))

    @commands.hybrid_command(name="erase", aliases=["purge", "clean"], description="Purge messages")
    @requires_permission(PermissionBitflags.manage_messages)
    @commands.bot_has_permissions(manage_messages=True)
    async def erase(self, ctx: commands.Context, amount: int = 10):
        if amount < 1 or amount > 1000:
            await ctx.reply(embed=error_embed("Amount must be between 1 and 1000."), ephemeral=True)
            return
        deleted = await ctx.channel.purge(limit=min(amount + 1, 1001), bulk=True)
        await ctx.send(embed=success_embed(f"Deleted {len(deleted) - 1} messages."), delete_after=5)

    @commands.hybrid_command(name="nick", description="Set or clear a member's nickname")
    @requires_permission(PermissionBitflags.manage_nicknames)
    @commands.bot_has_permissions(manage_nicknames=True)
    async def nick(self, ctx: commands.Context, member: discord.Member, *, nickname: Optional[str] = None):
        await member.edit(nick=nickname, reason=f"Nickname change by {ctx.author}")
        await ctx.reply(embed=success_embed(f"Changed nickname for {member.mention}"))

    @commands.hybrid_command(name="snipe", description="View the last deleted message")
    async def snipe(self, ctx: commands.Context):
        entry = self.bot.snipes.get(ctx.channel.id)
        if not entry:
            await ctx.reply(embed=error_embed("Nothing to snipe."), ephemeral=True)
            return
        embed = base_embed()
        embed.set_author(name=str(entry["author"]), icon_url=entry["author"].display_avatar.url)
        embed.description = entry["content"] or "*No text content*"
        embed.timestamp = entry["deleted_at"]
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="editsnipe", description="View the last edited message")
    async def editsnipe(self, ctx: commands.Context):
        entry = self.bot.editsnipes.get(ctx.channel.id)
        if not entry:
            await ctx.reply(embed=error_embed("Nothing to editsnipe."), ephemeral=True)
            return
        embed = base_embed()
        embed.set_author(name=str(entry["author"]), icon_url=entry["author"].display_avatar.url)
        embed.add_field(name="Before", value=entry["before"] or "*Empty*", inline=False)
        embed.add_field(name="After", value=entry["after"] or "*Empty*", inline=False)
        embed.timestamp = entry["edited_at"]
        await ctx.reply(embed=embed)

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        if not hasattr(self.bot, "snipes"):
            self.bot.snipes = {}
        self.bot.snipes[message.channel.id] = {
            "author": message.author,
            "content": message.content,
            "deleted_at": utcnow(),
        }

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if not before.guild or before.author.bot:
            return
        if before.content == after.content:
            return
        if not hasattr(self.bot, "editsnipes"):
            self.bot.editsnipes = {}
        self.bot.editsnipes[before.channel.id] = {
            "author": before.author,
            "before": before.content,
            "after": after.content,
            "edited_at": utcnow(),
        }


def info_embed(desc):
    from bot.shared.embed_utils import info_embed as _ie
    return _ie(desc)


async def setup(bot):
    await bot.add_cog(Moderation(bot))
