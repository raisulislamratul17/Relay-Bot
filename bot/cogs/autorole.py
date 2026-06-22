from __future__ import annotations

from typing import Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed


class Autorole(commands.Cog, name="Autorole"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="autorole", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_roles)
    async def autorole(self, ctx: commands.Context):
        rows = await self.bot.db.fetch(
            "SELECT * FROM autoroles WHERE guild_id = $1", ctx.guild.id
        )
        if not rows:
            await ctx.reply(embed=error_embed("No autoroles configured."), ephemeral=True)
            return
        embed = base_embed("Autoroles")
        for r in rows:
            role = ctx.guild.get_role(r["role_id"])
            embed.add_field(name=r["target_type"].capitalize(), value=role.mention if role else f"Deleted ({r['role_id']})", inline=True)
        await ctx.reply(embed=embed)

    @autorole.hybrid_command(name="add")
    @requires_permission(PermissionBitflags.manage_roles)
    @commands.bot_has_permissions(manage_roles=True)
    async def autorole_add(self, ctx: commands.Context, role: discord.Role, target_type: str = "human"):
        if target_type not in ("human", "bot"):
            await ctx.reply(embed=error_embed("Target type must be human or bot."), ephemeral=True)
            return
        if role >= ctx.guild.me.top_role:
            await ctx.reply(embed=error_embed("I cannot assign that role."), ephemeral=True)
            return
        existing = await self.bot.db.fetch(
            "SELECT * FROM autoroles WHERE guild_id = $1", ctx.guild.id
        )
        if len(existing) >= 20:
            await ctx.reply(embed=error_embed("Max 20 autoroles."), ephemeral=True)
            return
        await self.bot.db.execute(
            "INSERT INTO autoroles (guild_id, role_id, target_type) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING",
            ctx.guild.id, role.id, target_type,
        )
        await ctx.reply(embed=success_embed(f"{role.mention} will be auto-assigned to {target_type}s."))

    @autorole.hybrid_command(name="remove")
    @requires_permission(PermissionBitflags.manage_roles)
    async def autorole_remove(self, ctx: commands.Context, role: discord.Role):
        await self.bot.db.execute(
            "DELETE FROM autoroles WHERE guild_id = $1 AND role_id = $2",
            ctx.guild.id, role.id,
        )
        await ctx.reply(embed=success_embed(f"Removed {role.mention} from autoroles."))

    @autorole.hybrid_command(name="show")
    @requires_permission(PermissionBitflags.manage_roles)
    async def autorole_show(self, ctx: commands.Context):
        await ctx.invoke(self.autorole)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        target_type = "bot" if member.bot else "human"
        rows = await self.bot.db.fetch(
            "SELECT role_id FROM autoroles WHERE guild_id = $1 AND target_type IN ($2, 'both')",
            member.guild.id, target_type,
        )
        for r in rows:
            role = member.guild.get_role(r["role_id"])
            if role and role < member.guild.me.top_role:
                try:
                    await member.add_roles(role, reason="Autorole")
                except:
                    pass

    # ── Selfrole ──

    @commands.hybrid_group(name="selfrole", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_roles)
    async def selfrole(self, ctx: commands.Context):
        rows = await self.bot.db.fetch(
            "SELECT * FROM selfrole_panels WHERE guild_id = $1", ctx.guild.id
        )
        if not rows:
            await ctx.reply(embed=error_embed("No selfrole panels configured."), ephemeral=True)
            return
        embed = base_embed("Selfrole Panels")
        for r in rows:
            channel = ctx.guild.get_channel(r["channel_id"])
            embed.add_field(
                name=f"Panel (Message: {r['message_id']})",
                value=f"Channel: {channel.mention if channel else 'Deleted'}",
                inline=False,
            )
        await ctx.reply(embed=embed)

    @selfrole.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_roles)
    @commands.bot_has_permissions(manage_roles=True)
    async def selfrole_setup(self, ctx: commands.Context, title: str, *roles: discord.Role):
        if len(roles) > 25:
            await ctx.reply(embed=error_embed("Max 25 roles per panel."), ephemeral=True)
            return
        for role in roles:
            if role >= ctx.guild.me.top_role:
                await ctx.reply(embed=error_embed(f"Cannot assign {role.mention}."), ephemeral=True)
                return
        embed = base_embed(title)
        for role in roles:
            embed.add_field(name=role.name, value=f"React with {self._emoji_for_role(len(roles), roles.index(role))} to get this role.", inline=False)
        msg = await ctx.send(embed=embed)
        for i in range(len(roles)):
            await msg.add_reaction(self._emoji_for_role(len(roles), i))
        await self.bot.db.execute(
            """INSERT INTO selfrole_panels (guild_id, message_id, channel_id, config)
               VALUES ($1, $2, $3, $4)
               ON CONFLICT (guild_id, message_id) DO UPDATE SET config = EXCLUDED.config""",
            ctx.guild.id, msg.id, ctx.channel.id, [r.id for r in roles],
        )

    def _emoji_for_role(self, total: int, index: int) -> str:
        emojis = ["1\ufe0f\u20e3", "2\ufe0f\u20e3", "3\ufe0f\u20e3", "4\ufe0f\u20e3", "5\ufe0f\u20e3",
                   "6\ufe0f\u20e3", "7\ufe0f\u20e3", "8\ufe0f\u20e3", "9\ufe0f\u20e3", "\U0001f51f",
                   "\U0001f1e6", "\U0001f1e7", "\U0001f1e8", "\U0001f1e9", "\U0001f1ea",
                   "\U0001f1eb", "\U0001f1ec", "\U0001f1ed", "\U0001f1ee", "\U0001f1ef",
                   "\U0001f1f0", "\U0001f1f1", "\U0001f1f2", "\U0001f1f3", "\U0001f1f4"]
        return emojis[index] if index < len(emojis) else "\u2753"

    @selfrole.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_roles)
    async def selfrole_reset(self, ctx: commands.Context):
        await self.bot.db.execute("DELETE FROM selfrole_panels WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Selfrole panels reset."))

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.member and payload.member.bot:
            return
        row = await self.bot.db.fetchrow(
            "SELECT config FROM selfrole_panels WHERE guild_id = $1 AND message_id = $2",
            payload.guild_id, payload.message_id,
        )
        if not row:
            return
        roles = row["config"]
        emojis = [self._emoji_for_role(len(roles), i) for i in range(len(roles))]
        for i, emoji in enumerate(emojis):
            if str(payload.emoji) == emoji and i < len(roles):
                role = payload.member.guild.get_role(roles[i])
                if role and role < payload.member.guild.me.top_role:
                    await payload.member.add_roles(role, reason="Selfrole")
                break

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent):
        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return
        member = guild.get_member(payload.user_id)
        if not member or member.bot:
            return
        row = await self.bot.db.fetchrow(
            "SELECT config FROM selfrole_panels WHERE guild_id = $1 AND message_id = $2",
            payload.guild_id, payload.message_id,
        )
        if not row:
            return
        roles = row["config"]
        emojis = [self._emoji_for_role(len(roles), i) for i in range(len(roles))]
        for i, emoji in enumerate(emojis):
            if str(payload.emoji) == emoji and i < len(roles):
                role = guild.get_role(roles[i])
                if role and role < guild.me.top_role:
                    await member.remove_roles(role, reason="Selfrole")
                break


async def setup(bot):
    await bot.add_cog(Autorole(bot))
