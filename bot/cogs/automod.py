from __future__ import annotations

import re
from typing import Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed


ZALGO_PATTERN = re.compile(r"[\u0300-\u036f\u0483-\u0489\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u06f0-\u06ff\u0711\u0740-\u074a\u07a6-\u07b0\u0900-\u0902\u093a-\u093c\u0941-\u0948\u094d\u0951-\u0955\u0962-\u0963\u0981\u09bc\u09be\u09c1-\u09c4\u09cd\u09e2-\u09e3\u0a01-\u0a02\u0a3c\u0a41-\u0a42\u0a47-\u0a48\u0a4b-\u0a4d\u0a70-\u0a71\u0a81-\u0a82\u0abc\u0ac1-\u0ac5\u0ac7-\u0ac8\u0acd\u0ae2-\u0ae3\u0b01\u0b3c\u0b3f\u0b41-\u0b43\u0b4d\u0b56\u0b82\u0bc0\u0bcd\u0c3e-\u0c40\u0c46-\u0c48\u0c4a-\u0c4d\u0c55-\u0c56\u0cbc\u0cbf\u0cc6\u0ccc-\u0ccd\u0ce2-\u0ce3\u0d41-\u0d43\u0d4d\u0dca\u0dd2-\u0dd4\u0dd6\u0e31\u0e34-\u0e3a\u0e47-\u0e4e\u0eb1\u0eb4-\u0eb9\u0ebb-\u0ebc\u0ec8-\u0ecd\u0f18-\u0f19\u0f35\u0f37\u0f39\u0f71-\u0f7e\u0f80-\u0f84\u0f86-\u0f87\u0f90-\u0f97\u0f99-\u0fbc\u0fc6\u102d-\u1030\u1032-\u1037\u1039-\u103a\u103d-\u103e\u1058-\u1059\u105e-\u1060\u1071-\u1074\u1082\u1085-\u1086\u108d\u109d\u1100-\u1159\u115f-\u11a2\u11a8-\u11f9\u1160-\u11ff\u17b7-\u17bd\u17c6\u17c9-\u17d3\u17dd\u180b-\u180d\u18a9\u1920-\u1922\u1927-\u1928\u1932\u1939-\u193b\u1a17-\u1a18\u1dc0-\u1dc3\u20d0-\u20dc\u20e1\u20e5-\u20f0\u2cef-\u2cf1\u2de0-\u2dff\u302a-\u302f\u3099-\u309a\U0001d165-\U0001d169\U0001d16d-\U0001d172\U0001d17b-\U0001d182\U0001d185-\U0001d18b\U0001d1aa-\U0001d1ad\U0001d242-\U0001d244\U000e0100-\U000e01ef]+")

URL_PATTERN = re.compile(r"https?://[^\s]+", re.IGNORECASE)
INVITE_PATTERN = re.compile(r"(?:discord\.(?:gg|io|me|li)|discord(?:app)?\.com/invite)/[a-zA-Z0-9_\-]+", re.IGNORECASE)
CAPS_PATTERN = re.compile(r"[A-Z]{4,}")
MENTION_PATTERN = re.compile(r"@(?:everyone|here)")


class AutoMod(commands.Cog, name="AutoMod"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="automod", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def automod(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM automod_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Automod not configured. Use `automod setup`."), ephemeral=True)
            return
        embed = base_embed("AutoMod Configuration")
        embed.add_field(name="Enabled", value="Yes" if config["enabled"] else "No", inline=True)
        modules = config["modules"] or {}
        punishments = config["punishments"] or {}
        for module, enabled in modules.items():
            pun = punishments.get(module, "delete")
            embed.add_field(name=module.capitalize(), value=f"{'Enabled' if enabled else 'Disabled'} | Punisment: {pun}", inline=True)
        await ctx.reply(embed=embed)

    @automod.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_guild)
    async def automod_setup(self, ctx: commands.Context):
        await self.bot.db.execute(
            """INSERT INTO automod_config (guild_id, enabled, modules, punishments)
               VALUES ($1, FALSE, '{"spam":true,"mass_mention":true,"invites":false,"profanity":false,"caps":false,"zalgo":false,"links":false}'::jsonb,
               '{"spam":"warn","mass_mention":"warn","invites":"delete","profanity":"delete","caps":"delete","zalgo":"delete","links":"delete"}'::jsonb)
               ON CONFLICT (guild_id) DO NOTHING""",
            ctx.guild.id,
        )
        await ctx.reply(embed=success_embed("Automod configured. Use `automod enable` to activate."))

    @automod.hybrid_command(name="enable")
    @requires_permission(PermissionBitflags.manage_guild)
    async def automod_enable(self, ctx: commands.Context):
        await self.bot.db.execute("UPDATE automod_config SET enabled = TRUE WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Automod enabled."))

    @automod.hybrid_command(name="disable")
    @requires_permission(PermissionBitflags.manage_guild)
    async def automod_disable(self, ctx: commands.Context):
        await self.bot.db.execute("UPDATE automod_config SET enabled = FALSE WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Automod disabled."))

    @automod.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_guild)
    async def automod_reset(self, ctx: commands.Context):
        await self.bot.db.execute("DELETE FROM automod_config WHERE guild_id = $1", ctx.guild.id)
        await self.bot.db.execute("DELETE FROM automod_whitelist WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Automod reset."))

    @automod.group(name="whitelist", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def automod_whitelist(self, ctx: commands.Context):
        rows = await self.bot.db.fetch(
            "SELECT * FROM automod_whitelist WHERE guild_id = $1", ctx.guild.id
        )
        if not rows:
            await ctx.reply(embed=error_embed("No whitelisted entries."), ephemeral=True)
            return
        embed = base_embed("AutoMod Whitelist")
        for r in rows:
            embed.add_field(name=r["target_type"].capitalize(), value=f"ID: {r['target_id']}", inline=True)
        await ctx.reply(embed=embed)

    @automod_whitelist.hybrid_command(name="add")
    @requires_permission(PermissionBitflags.manage_guild)
    async def automod_whitelist_add(self, ctx: commands.Context, target_type: str, target_id: str):
        if target_type not in ("channel", "category", "role", "user"):
            await ctx.reply(embed=error_embed("Type must be channel/category/role/user."), ephemeral=True)
            return
        await self.bot.db.execute(
            "INSERT INTO automod_whitelist (guild_id, target_id, target_type) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING",
            ctx.guild.id, int(target_id), target_type,
        )
        await ctx.reply(embed=success_embed(f"Added {target_type} {target_id} to whitelist."))

    @automod_whitelist.hybrid_command(name="remove")
    @requires_permission(PermissionBitflags.manage_guild)
    async def automod_whitelist_remove(self, ctx: commands.Context, target_type: str, target_id: str):
        await self.bot.db.execute(
            "DELETE FROM automod_whitelist WHERE guild_id = $1 AND target_id = $2 AND target_type = $3",
            ctx.guild.id, int(target_id), target_type,
        )
        await ctx.reply(embed=success_embed(f"Removed {target_type} {target_id} from whitelist."))

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        config = await self.bot.db.fetchrow(
            "SELECT * FROM automod_config WHERE guild_id = $1 AND enabled = TRUE",
            message.guild.id,
        )
        if not config:
            return
        whitelisted = await self.bot.db.fetch(
            "SELECT target_id, target_type FROM automod_whitelist WHERE guild_id = $1",
            message.guild.id,
        )
        for entry in whitelisted:
            if entry["target_type"] == "channel" and message.channel.id == entry["target_id"]:
                return
            if entry["target_type"] == "user" and message.author.id == entry["target_id"]:
                return
            if entry["target_type"] == "role" and message.author.get_role(entry["target_id"]):
                return
            if entry["target_type"] == "category" and message.channel.category_id == entry["target_id"]:
                return

        modules = config["modules"] or {}
        punishments = config["punishments"] or {}
        content = message.content
        actions = []

        if modules.get("spam", False):
            pass

        if modules.get("mass_mention", False):
            if len(message.mentions) + len(message.role_mentions) > 5:
                actions.append(punishments.get("mass_mention", "warn"))

        if modules.get("invites", False) and INVITE_PATTERN.search(content):
            actions.append(punishments.get("invites", "delete"))

        if modules.get("zalgo", False) and ZALGO_PATTERN.search(content):
            actions.append(punishments.get("zalgo", "delete"))

        if modules.get("caps", False):
            if len(content) > 10 and CAPS_PATTERN.search(content):
                caps_ratio = sum(1 for c in content if c.isupper()) / len(content)
                if caps_ratio > 0.7:
                    actions.append(punishments.get("caps", "delete"))

        if modules.get("links", False) and URL_PATTERN.search(content):
            actions.append(punishments.get("links", "delete"))

        for action in set(actions):
            if action == "delete":
                await message.delete()
            elif action == "warn":
                await self.bot.db.execute(
                    "INSERT INTO warnings (guild_id, user_id, moderator_id, reason) VALUES ($1, $2, $3, 'Auto-mod: triggered rule')",
                    message.guild.id, message.author.id, self.bot.user.id,
                )
                try:
                    await message.author.send(f"Warning in {message.guild.name}: Auto-mod triggered a rule.")
                except:
                    pass
            elif action == "kick":
                try:
                    await message.author.kick(reason="Auto-mod: triggered rule")
                except:
                    pass
            elif action == "ban":
                try:
                    await message.author.ban(reason="Auto-mod: triggered rule")
                except:
                    pass


async def setup(bot):
    await bot.add_cog(AutoMod(bot))
