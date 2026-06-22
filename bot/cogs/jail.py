from __future__ import annotations

import json
from typing import Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed
from bot.template_engine import template_engine


class Jail(commands.Cog, name="Jail"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="jail", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_roles)
    @commands.bot_has_permissions(manage_roles=True, manage_channels=True)
    async def jail(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM jail_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Jail not configured. Use `jail setup`."), ephemeral=True)
            return
        embed = base_embed("Jail Configuration")
        role = ctx.guild.get_role(config["role_id"]) if config["role_id"] else None
        embed.add_field(name="Jail Role", value=role.mention if role else "Not set")
        channel = ctx.guild.get_channel(config["channel_id"]) if config["channel_id"] else None
        embed.add_field(name="Jail Channel", value=channel.mention if channel else "Not set")
        log = ctx.guild.get_channel(config["log_channel_id"]) if config["log_channel_id"] else None
        embed.add_field(name="Log Channel", value=log.mention if log else "Not set")
        embed.add_field(name="Strip Roles", value="Yes" if config["strip_roles"] else "No")
        await ctx.reply(embed=embed)

    @jail.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_roles)
    @commands.bot_has_permissions(manage_roles=True, manage_channels=True)
    async def jail_setup(self, ctx: commands.Context):
        role = await ctx.guild.create_role(name="Jailed", reason="Jail system setup")
        for channel in ctx.guild.channels:
            await channel.set_permissions(role, send_messages=False, speak=False, reason="Jail setup")
        category = None
        for c in ctx.guild.categories:
            if c.name.lower() == "jail":
                category = c
                break
        if not category:
            category = await ctx.guild.create_category("Jail", reason="Jail system setup")
        jail_channel = await category.create_text_channel("jail", reason="Jail system setup")
        await jail_channel.set_permissions(ctx.guild.default_role, read_messages=False, reason="Jail setup")
        await jail_channel.set_permissions(role, read_messages=True, send_messages=True, reason="Jail setup")
        await self.bot.db.execute(
            """INSERT INTO jail_config (guild_id, role_id, channel_id, strip_roles)
               VALUES ($1, $2, $3, TRUE)
               ON CONFLICT (guild_id) DO UPDATE SET role_id = EXCLUDED.role_id, channel_id = EXCLUDED.channel_id""",
            ctx.guild.id, role.id, jail_channel.id,
        )
        await ctx.reply(embed=success_embed(f"Jail setup complete. Role: {role.mention}, Channel: {jail_channel.mention}"))

    @jail.hybrid_command(name="channel")
    @requires_permission(PermissionBitflags.manage_roles)
    async def jail_channel(self, ctx: commands.Context, channel: discord.TextChannel):
        config = await self.bot.db.fetchrow("SELECT * FROM jail_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Run `jail setup` first."), ephemeral=True)
            return
        await self.bot.db.execute("UPDATE jail_config SET channel_id = $1 WHERE guild_id = $2", channel.id, ctx.guild.id)
        await ctx.reply(embed=success_embed(f"Jail channel set to {channel.mention}"))

    @jail.hybrid_command(name="log")
    @requires_permission(PermissionBitflags.manage_roles)
    async def jail_log(self, ctx: commands.Context, channel: discord.TextChannel):
        await self.bot.db.execute("UPDATE jail_config SET log_channel_id = $1 WHERE guild_id = $2", channel.id, ctx.guild.id)
        await ctx.reply(embed=success_embed(f"Jail log channel set to {channel.mention}"))

    @jail.hybrid_command(name="dm")
    @requires_permission(PermissionBitflags.manage_roles)
    async def jail_dm(self, ctx: commands.Context, *, message: str):
        await self.bot.db.execute("UPDATE jail_config SET dm_message = $1 WHERE guild_id = $2", message, ctx.guild.id)
        await ctx.reply(embed=success_embed("Jail DM message updated."))

    @jail.hybrid_command(name="message")
    @requires_permission(PermissionBitflags.manage_roles)
    async def jail_message(self, ctx: commands.Context, *, message: str):
        await self.bot.db.execute("UPDATE jail_config SET channel_message = $1 WHERE guild_id = $2", message, ctx.guild.id)
        await ctx.reply(embed=success_embed("Jail channel message updated."))

    @jail.hybrid_command(name="strip")
    @requires_permission(PermissionBitflags.manage_roles)
    async def jail_strip(self, ctx: commands.Context, toggle: bool):
        await self.bot.db.execute("UPDATE jail_config SET strip_roles = $1 WHERE guild_id = $2", toggle, ctx.guild.id)
        await ctx.reply(embed=success_embed(f"Role stripping {'enabled' if toggle else 'disabled'}."))

    @jail.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_roles)
    async def jail_reset(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM jail_config WHERE guild_id = $1", ctx.guild.id)
        if config:
            role = ctx.guild.get_role(config["role_id"])
            if role:
                try:
                    await role.delete()
                except:
                    pass
            await self.bot.db.execute("DELETE FROM jail_config WHERE guild_id = $1", ctx.guild.id)
            await self.bot.db.execute("DELETE FROM jailed_users WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Jail system reset."))

    @commands.hybrid_command(name="jailuser", description="Jail a member")
    @requires_permission(PermissionBitflags.manage_roles)
    @commands.bot_has_permissions(manage_roles=True)
    async def jailuser(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided."):
        config = await self.bot.db.fetchrow("SELECT * FROM jail_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Jail not configured. Use `jail setup`."), ephemeral=True)
            return
        role = ctx.guild.get_role(config["role_id"])
        if not role:
            await ctx.reply(embed=error_embed("Jail role deleted. Re-run `jail setup`."), ephemeral=True)
            return
        if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
            await ctx.reply(embed=error_embed("Cannot jail someone with higher or equal role."), ephemeral=True)
            return
        existing = await self.bot.db.fetchrow(
            "SELECT * FROM jailed_users WHERE guild_id = $1 AND user_id = $2",
            ctx.guild.id, member.id,
        )
        if existing:
            await ctx.reply(embed=error_embed("Already jailed."), ephemeral=True)
            return
        roles_snapshot = [r.id for r in member.roles[1:]] if config["strip_roles"] else []
        if config["strip_roles"]:
            for r in member.roles[1:]:
                try:
                    await member.remove_roles(r, reason=f"Jailed by {ctx.author}")
                except:
                    pass
        await member.add_roles(role, reason=f"Jailed by {ctx.author}")
        await self.bot.db.execute(
            "INSERT INTO jailed_users (guild_id, user_id, roles_snapshot) VALUES ($1, $2, $3)",
            ctx.guild.id, member.id, roles_snapshot,
        )
        if config["channel_id"]:
            jail_chan = ctx.guild.get_channel(config["channel_id"])
            if jail_chan:
                msg = template_engine.render(
                    config.get("channel_message", "{user.mention} has been jailed."),
                    user=member, moderator=ctx.author, guild=ctx.guild, reason=reason,
                )
                await jail_chan.send(msg)
        if config.get("dm_message"):
            try:
                dm = template_engine.render(
                    config["dm_message"], user=member, moderator=ctx.author, guild=ctx.guild, reason=reason,
                )
                await member.send(dm)
            except:
                pass
        if config["log_channel_id"]:
            log_chan = ctx.guild.get_channel(config["log_channel_id"])
            if log_chan:
                await log_chan.send(embed=base_embed("Jail", f"{member.mention} jailed by {ctx.author.mention}\nReason: {reason}"))
        await ctx.reply(embed=success_embed(f"Jailed {member.mention} | {reason}"))

    @commands.hybrid_command(name="unjail", description="Unjail a member")
    @requires_permission(PermissionBitflags.manage_roles)
    @commands.bot_has_permissions(manage_roles=True)
    async def unjail(self, ctx: commands.Context, member: discord.Member):
        config = await self.bot.db.fetchrow("SELECT * FROM jail_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Jail not configured."), ephemeral=True)
            return
        row = await self.bot.db.fetchrow(
            "SELECT * FROM jailed_users WHERE guild_id = $1 AND user_id = $2",
            ctx.guild.id, member.id,
        )
        if not row:
            await ctx.reply(embed=error_embed("Not jailed."), ephemeral=True)
            return
        role = ctx.guild.get_role(config["role_id"])
        if role and role in member.roles:
            await member.remove_roles(role, reason=f"Unjailed by {ctx.author}")
        snapshot = row["roles_snapshot"] or []
        for role_id in snapshot:
            r = ctx.guild.get_role(role_id)
            if r and r < ctx.guild.me.top_role:
                try:
                    await member.add_roles(r, reason="Restored on unjail")
                except:
                    pass
        await self.bot.db.execute(
            "DELETE FROM jailed_users WHERE guild_id = $1 AND user_id = $2",
            ctx.guild.id, member.id,
        )
        if config["log_channel_id"]:
            log_chan = ctx.guild.get_channel(config["log_channel_id"])
            if log_chan:
                await log_chan.send(embed=base_embed("Unjail", f"{member.mention} unjailed by {ctx.author.mention}"))
        await ctx.reply(embed=success_embed(f"Unjailed {member.mention}"))


async def setup(bot):
    await bot.add_cog(Jail(bot))
