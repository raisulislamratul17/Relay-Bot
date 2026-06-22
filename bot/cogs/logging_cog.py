from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed


LOG_CATEGORIES = [
    "message_edit", "message_delete", "member_join", "member_leave",
    "member_ban", "member_unban", "member_update", "channel_create",
    "channel_delete", "channel_update", "role_create", "role_delete",
    "role_update", "voice_state", "moderation",
]


class Logging(commands.Cog, name="Logging"):
    def __init__(self, bot):
        self.bot = bot

    async def _get_log_channel(self, guild_id: int, category: str) -> Optional[discord.TextChannel]:
        row = await self.bot.db.fetchrow(
            "SELECT channel_id FROM logging_config WHERE guild_id = $1 AND category = $2 AND enabled = TRUE",
            guild_id, category,
        )
        if row:
            guild = self.bot.get_guild(guild_id)
            if guild:
                return guild.get_channel(row["channel_id"])
        return None

    async def _log(self, guild_id: int, category: str, embed: discord.Embed):
        channel = await self._get_log_channel(guild_id, category)
        if channel:
            try:
                await channel.send(embed=embed)
            except:
                pass

    @commands.hybrid_group(name="logging", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def logging(self, ctx: commands.Context):
        rows = await self.bot.db.fetch(
            "SELECT * FROM logging_config WHERE guild_id = $1", ctx.guild.id
        )
        if not rows:
            await ctx.reply(embed=error_embed("No logging channels configured."), ephemeral=True)
            return
        embed = base_embed("Logging Configuration")
        for r in rows:
            channel = ctx.guild.get_channel(r["channel_id"])
            embed.add_field(
                name=r["category"],
                value=f"{channel.mention if channel else 'Deleted'} | {'Enabled' if r['enabled'] else 'Disabled'}",
                inline=True,
            )
        await ctx.reply(embed=embed)

    @logging.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_guild)
    async def logging_setup(self, ctx: commands.Context, category: str, channel: discord.TextChannel):
        if category not in LOG_CATEGORIES:
            await ctx.reply(embed=error_embed(f"Invalid category. Options: {', '.join(LOG_CATEGORIES)}"), ephemeral=True)
            return
        await self.bot.db.execute(
            """INSERT INTO logging_config (guild_id, category, channel_id, enabled)
               VALUES ($1, $2, $3, TRUE)
               ON CONFLICT (guild_id, category) DO UPDATE SET channel_id = EXCLUDED.channel_id, enabled = TRUE""",
            ctx.guild.id, category, channel.id,
        )
        await ctx.reply(embed=success_embed(f"{category} logs set to {channel.mention}"))

    @logging.hybrid_command(name="disable")
    @requires_permission(PermissionBitflags.manage_guild)
    async def logging_disable(self, ctx: commands.Context, category: str):
        await self.bot.db.execute(
            "UPDATE logging_config SET enabled = FALSE WHERE guild_id = $1 AND category = $2",
            ctx.guild.id, category,
        )
        await ctx.reply(embed=success_embed(f"{category} logging disabled."))

    @logging.hybrid_command(name="enable")
    @requires_permission(PermissionBitflags.manage_guild)
    async def logging_enable(self, ctx: commands.Context, category: str):
        await self.bot.db.execute(
            "UPDATE logging_config SET enabled = TRUE WHERE guild_id = $1 AND category = $2",
            ctx.guild.id, category,
        )
        await ctx.reply(embed=success_embed(f"{category} logging enabled."))

    @logging.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_guild)
    async def logging_reset(self, ctx: commands.Context):
        await self.bot.db.execute("DELETE FROM logging_config WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Logging reset."))

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        embed = base_embed("Message Deleted", message.content or "*No content*")
        embed.set_author(name=str(message.author), icon_url=message.author.display_avatar.url)
        embed.add_field(name="Channel", value=message.channel.mention)
        await self._log(message.guild.id, "message_delete", embed)

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if not before.guild or before.author.bot or before.content == after.content:
            return
        embed = base_embed("Message Edited")
        embed.set_author(name=str(before.author), icon_url=before.author.display_avatar.url)
        embed.add_field(name="Before", value=before.content[:1000] or "*No content*", inline=False)
        embed.add_field(name="After", value=after.content[:1000] or "*No content*", inline=False)
        embed.add_field(name="Channel", value=before.channel.mention)
        embed.add_field(name="Jump", value=f"[Jump]({after.jump_url})")
        await self._log(before.guild.id, "message_edit", embed)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        embed = base_embed("Member Joined", f"{member.mention} ({member})")
        embed.add_field(name="Account Created", value=discord.utils.format_dt(member.created_at, "R"))
        embed.add_field(name="Member Count", value=str(member.guild.member_count))
        await self._log(member.guild.id, "member_join", embed)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        embed = base_embed("Member Left", f"{member.mention} ({member})")
        embed.add_field(name="Joined", value=discord.utils.format_dt(member.joined_at, "R") if member.joined_at else "Unknown")
        roles = [r.mention for r in member.roles[1:]]
        if roles:
            embed.add_field(name="Roles", value=", ".join(roles[:5]), inline=False)
        await self._log(member.guild.id, "member_leave", embed)

    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        embed = base_embed("Member Banned", f"{user.mention} ({user})")
        await self._log(guild.id, "member_ban", embed)

    @commands.Cog.listener()
    async def on_member_unban(self, guild: discord.Guild, user: discord.User):
        embed = base_embed("Member Unbanned", f"{user.mention} ({user})")
        await self._log(guild.id, "member_unban", embed)

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel):
        embed = base_embed("Channel Created", f"{channel.mention} ({type(channel).__name__})")
        await self._log(channel.guild.id, "channel_create", embed)

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        embed = base_embed("Channel Deleted", f"#{channel.name} ({type(channel).__name__})")
        await self._log(channel.guild.id, "channel_delete", embed)

    @commands.Cog.listener()
    async def on_guild_role_create(self, role: discord.Role):
        embed = base_embed("Role Created", f"{role.mention} ({role.name})")
        await self._log(role.guild.id, "role_create", embed)

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role: discord.Role):
        embed = base_embed("Role Deleted", f"@{role.name}")
        await self._log(role.guild.id, "role_delete", embed)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if before.channel == after.channel:
            return
        embed = base_embed("Voice State Update", member.mention)
        if before.channel:
            embed.add_field(name="Left", value=before.channel.mention)
        if after.channel:
            embed.add_field(name="Joined", value=after.channel.mention)
        await self._log(member.guild.id, "voice_state", embed)


async def setup(bot):
    await bot.add_cog(Logging(bot))
