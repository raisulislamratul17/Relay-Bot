from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed


EVENT_WINDOW = timedelta(seconds=10)


class Antinuke(commands.Cog, name="AntiNuke"):
    def __init__(self, bot):
        self.bot = bot
        self._audit_cache: Dict[int, List[Tuple[int, datetime]]] = defaultdict(list)

    @commands.hybrid_group(name="antinuke", invoke_without_command=True)
    @requires_permission(PermissionBitflags.administrator)
    async def antinuke(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM antinuke_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Antinuke not configured. Use `antinuke enable`."), ephemeral=True)
            return
        embed = base_embed("AntiNuke Configuration")
        embed.add_field(name="Enabled", value="Yes" if config["enabled"] else "No", inline=True)
        embed.add_field(name="Punishment", value=config["punishment"], inline=True)
        thresholds = config["thresholds"] or {}
        if thresholds:
            for k, v in thresholds.items():
                embed.add_field(name=f"Threshold: {k}", value=str(v), inline=True)
        await ctx.reply(embed=embed)

    @antinuke.hybrid_command(name="enable")
    @requires_permission(PermissionBitflags.administrator)
    async def antinuke_enable(self, ctx: commands.Context):
        await self.bot.db.execute(
            """INSERT INTO antinuke_config (guild_id, enabled, thresholds, punishment)
               VALUES ($1, TRUE, '{"ban":3,"kick":3,"channel_delete":2,"role_delete":2,"webhook_create":3,"bot_add":3}'::jsonb, 'kick')
               ON CONFLICT (guild_id) DO UPDATE SET enabled = TRUE""",
            ctx.guild.id,
        )
        await ctx.reply(embed=success_embed("Antinuke enabled."))

    @antinuke.hybrid_command(name="disable")
    @requires_permission(PermissionBitflags.administrator)
    async def antinuke_disable(self, ctx: commands.Context):
        await self.bot.db.execute("UPDATE antinuke_config SET enabled = FALSE WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Antinuke disabled."))

    @antinuke.hybrid_command(name="punishment")
    @requires_permission(PermissionBitflags.administrator)
    async def antinuke_punish(self, ctx: commands.Context, punishment: str):
        if punishment not in ("strip", "kick", "ban"):
            await ctx.reply(embed=error_embed("Punishment must be strip/kick/ban."), ephemeral=True)
            return
        await self.bot.db.execute(
            "UPDATE antinuke_config SET punishment = $1 WHERE guild_id = $2",
            punishment, ctx.guild.id,
        )
        await ctx.reply(embed=success_embed(f"Antinuke punishment set to {punishment}."))

    @commands.hybrid_group(name="extraowner", invoke_without_command=True)
    @requires_permission(PermissionBitflags.administrator)
    async def extraowner(self, ctx: commands.Context):
        rows = await self.bot.db.fetch(
            "SELECT user_id FROM antinuke_extra_owners WHERE guild_id = $1", ctx.guild.id
        )
        if not rows:
            await ctx.reply(embed=error_embed("No extra owners set."), ephemeral=True)
            return
        embed = base_embed("Extra Owners")
        for r in rows:
            user = self.bot.get_user(r["user_id"])
            embed.add_field(name=str(user or r["user_id"]), value=f"ID: {r['user_id']}", inline=False)
        await ctx.reply(embed=embed)

    @extraowner.hybrid_command(name="add")
    @requires_permission(PermissionBitflags.administrator)
    async def extraowner_add(self, ctx: commands.Context, user: discord.User):
        await self.bot.db.execute(
            "INSERT INTO antinuke_extra_owners (guild_id, user_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
            ctx.guild.id, user.id,
        )
        await ctx.reply(embed=success_embed(f"Added {user.mention} as extra owner."))

    @extraowner.hybrid_command(name="remove")
    @requires_permission(PermissionBitflags.administrator)
    async def extraowner_remove(self, ctx: commands.Context, user: discord.User):
        await self.bot.db.execute(
            "DELETE FROM antinuke_extra_owners WHERE guild_id = $1 AND user_id = $2",
            ctx.guild.id, user.id,
        )
        await ctx.reply(embed=success_embed(f"Removed {user.mention} from extra owners."))

    @commands.Cog.listener()
    async def on_audit_log_entry_create(self, entry: discord.AuditLogEntry):
        guild = entry.guild
        if not guild:
            return
        config = await self.bot.db.fetchrow(
            "SELECT * FROM antinuke_config WHERE guild_id = $1 AND enabled = TRUE",
            guild.id,
        )
        if not config:
            return
        thresholds = config["thresholds"] or {}
        punishment = config["punishment"]
        user = entry.user
        if not user:
            return
        if user.id == self.bot.user.id:
            return
        if user.id == guild.owner_id:
            return
        extra = await self.bot.db.fetch(
            "SELECT user_id FROM antinuke_extra_owners WHERE guild_id = $1 AND user_id = $2",
            guild.id, user.id,
        )
        if extra:
            return
        whitelisted = await self.bot.db.fetch(
            "SELECT target_id FROM antinuke_whitelist WHERE guild_id = $1 AND target_id = $2",
            guild.id, user.id,
        )
        if whitelisted:
            return

        now = datetime.now(timezone.utc)
        event_type = None

        if entry.action == discord.AuditLogAction.ban:
            event_type = "ban"
        elif entry.action == discord.AuditLogAction.kick:
            event_type = "kick"
        elif entry.action == discord.AuditLogAction.channel_delete:
            event_type = "channel_delete"
        elif entry.action == discord.AuditLogAction.role_delete:
            event_type = "role_delete"
        elif entry.action == discord.AuditLogAction.webhook_create:
            event_type = "webhook_create"
        elif entry.action == discord.AuditLogAction.bot_add:
            event_type = "bot_add"

        if not event_type:
            return

        threshold = thresholds.get(event_type, 5)
        cache = self._audit_cache[guild.id]
        cache.append((now, user.id, event_type))
        self._audit_cache[guild.id] = [
            (t, uid, e) for t, uid, e in cache
            if t > now - EVENT_WINDOW
        ]

        recent = sum(
            1 for t, uid, e in self._audit_cache[guild.id]
            if uid == user.id and e == event_type
        )

        if recent >= threshold:
            member = guild.get_member(user.id)
            if not member:
                return
            if punishment == "kick":
                try:
                    await member.kick(reason=f"Antinuke: exceeded {event_type} threshold")
                except:
                    pass
            elif punishment == "ban":
                try:
                    await member.ban(reason=f"Antinuke: exceeded {event_type} threshold")
                except:
                    pass
            elif punishment == "strip":
                try:
                    for role in member.roles[1:]:
                        await member.remove_roles(role, reason="Antinuke: role strip")
                except:
                    pass


async def setup(bot):
    await bot.add_cog(Antinuke(bot))
