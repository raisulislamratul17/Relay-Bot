from __future__ import annotations

from typing import Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed, info_embed
from config import Config


class Customization(commands.Cog, name="Customization"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="prefix", invoke_without_command=True)
    async def prefix(self, ctx: commands.Context):
        guild_prefix = await self.bot.db.fetchval(
            "SELECT prefix FROM guild_config WHERE guild_id = $1", ctx.guild.id
        )
        user_prefix = await self.bot.db.fetchval(
            "SELECT prefix FROM user_prefixes WHERE user_id = $1 AND guild_id = $2",
            ctx.author.id, ctx.guild.id,
        )
        embed = base_embed("Prefix Information")
        embed.add_field(name="Global Default", value=Config.default_prefix)
        embed.add_field(name="Guild Prefix", value=guild_prefix or "None (using default)")
        embed.add_field(name="Your Prefix", value=user_prefix or "None (using guild/default)")
        await ctx.reply(embed=embed)

    @prefix.hybrid_command(name="set")
    @requires_permission(PermissionBitflags.manage_guild)
    async def prefix_set(self, ctx: commands.Context, prefix: str):
        if len(prefix) > Config.max_prefix_length:
            await ctx.reply(embed=error_embed(f"Prefix too long (max {Config.max_prefix_length} chars)."), ephemeral=True)
            return
        await self.bot.db.set_guild_prefix(ctx.guild.id, prefix)
        self.bot._current_prefixes[ctx.guild.id] = prefix
        await ctx.reply(embed=success_embed(f"Guild prefix set to `{prefix}`"))

    @prefix.hybrid_command(name="remove")
    @requires_permission(PermissionBitflags.manage_guild)
    async def prefix_remove(self, ctx: commands.Context):
        await self.bot.db.set_guild_prefix(ctx.guild.id, Config.default_prefix)
        self.bot._current_prefixes.pop(ctx.guild.id, None)
        await ctx.reply(embed=success_embed("Guild prefix reset to default."))

    @prefix.hybrid_command(name="personal")
    async def prefix_personal(self, ctx: commands.Context, prefix: str):
        if len(prefix) > Config.max_prefix_length:
            await ctx.reply(embed=error_embed(f"Prefix too long (max {Config.max_prefix_length} chars)."), ephemeral=True)
            return
        prefixes = await self.bot.db.fetch(
            "SELECT prefix FROM user_prefixes WHERE user_id = $1 AND guild_id = $2",
            ctx.author.id, ctx.guild.id,
        )
        if len(prefixes) >= Config.Limits.max_prefixes_per_user:
            await ctx.reply(embed=error_embed("Max personal prefixes reached."), ephemeral=True)
            return
        await self.bot.db.set_user_prefix(ctx.author.id, ctx.guild.id, prefix)
        await ctx.reply(embed=success_embed(f"Personal prefix set to `{prefix}`"))

    @commands.hybrid_group(name="ignore", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def ignore(self, ctx: commands.Context):
        config = await self.bot.db.guild_config(ctx.guild.id)
        embed = base_embed("Ignore Configuration")
        if config.get("ignore_channels"):
            embed.add_field(name="Channels", value=", ".join(f"<#{cid}>" for cid in config["ignore_channels"][:10]), inline=False)
        if config.get("ignore_users"):
            embed.add_field(name="Users", value=", ".join(f"<@{uid}>" for uid in config["ignore_users"][:10]), inline=False)
        if config.get("ignore_roles"):
            embed.add_field(name="Roles", value=", ".join(f"<@&{rid}>" for rid in config["ignore_roles"][:10]), inline=False)
        await ctx.reply(embed=embed)

    @ignore.hybrid_command(name="channel")
    @requires_permission(PermissionBitflags.manage_guild)
    async def ignore_channel(self, ctx: commands.Context, channel: discord.TextChannel):
        config = await self.bot.db.guild_config(ctx.guild.id)
        channels = config.get("ignore_channels", [])
        if channel.id in channels:
            channels.remove(channel.id)
            await ctx.reply(embed=success_embed(f"Removed {channel.mention} from ignore list."))
        else:
            channels.append(channel.id)
            await ctx.reply(embed=success_embed(f"Added {channel.mention} to ignore list."))
        await self.bot.db.execute(
            "UPDATE guild_config SET ignore_channels = $1 WHERE guild_id = $2",
            channels, ctx.guild.id,
        )

    @ignore.hybrid_command(name="user")
    @requires_permission(PermissionBitflags.manage_guild)
    async def ignore_user(self, ctx: commands.Context, member: discord.Member):
        config = await self.bot.db.guild_config(ctx.guild.id)
        users = config.get("ignore_users", [])
        if member.id in users:
            users.remove(member.id)
            await ctx.reply(embed=success_embed(f"Removed {member.mention} from ignore list."))
        else:
            users.append(member.id)
            await ctx.reply(embed=success_embed(f"Added {member.mention} to ignore list."))
        await self.bot.db.execute(
            "UPDATE guild_config SET ignore_users = $1 WHERE guild_id = $2",
            users, ctx.guild.id,
        )

    @ignore.hybrid_command(name="role")
    @requires_permission(PermissionBitflags.manage_guild)
    async def ignore_role(self, ctx: commands.Context, role: discord.Role):
        config = await self.bot.db.guild_config(ctx.guild.id)
        roles = config.get("ignore_roles", [])
        if role.id in roles:
            roles.remove(role.id)
            await ctx.reply(embed=success_embed(f"Removed {role.mention} from ignore list."))
        else:
            roles.append(role.id)
            await ctx.reply(embed=success_embed(f"Added {role.mention} to ignore list."))
        await self.bot.db.execute(
            "UPDATE guild_config SET ignore_roles = $1 WHERE guild_id = $2",
            roles, ctx.guild.id,
        )

    @commands.hybrid_group(name="enable", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def enable(self, ctx: commands.Context):
        config = await self.bot.db.guild_config(ctx.guild.id)
        disabled = config.get("disabled_modules", [])
        if disabled:
            await ctx.reply(embed=info_embed("Disabled modules: " + ", ".join(disabled)))
        else:
            await ctx.reply(embed=success_embed("No disabled modules."))

    @enable.hybrid_command(name="module")
    @requires_permission(PermissionBitflags.manage_guild)
    async def enable_module(self, ctx: commands.Context, module: str):
        config = await self.bot.db.guild_config(ctx.guild.id)
        disabled = config.get("disabled_modules", [])
        if module in disabled:
            disabled.remove(module)
            await self.bot.db.execute(
                "UPDATE guild_config SET disabled_modules = $1 WHERE guild_id = $2",
                disabled, ctx.guild.id,
            )
            await ctx.reply(embed=success_embed(f"Enabled {module} module."))

    @commands.hybrid_group(name="disable", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def disable(self, ctx: commands.Context):
        config = await self.bot.db.guild_config(ctx.guild.id)
        disabled = config.get("disabled_modules", [])
        if disabled:
            await ctx.reply(embed=info_embed("Disabled modules: " + ", ".join(disabled)))
        else:
            await ctx.reply(embed=success_embed("No disabled modules."))

    @disable.hybrid_command(name="module")
    @requires_permission(PermissionBitflags.manage_guild)
    async def disable_module(self, ctx: commands.Context, module: str):
        config = await self.bot.db.guild_config(ctx.guild.id)
        disabled = config.get("disabled_modules", [])
        if module not in disabled:
            disabled.append(module)
            await self.bot.db.execute(
                "UPDATE guild_config SET disabled_modules = $1 WHERE guild_id = $2",
                disabled, ctx.guild.id,
            )
            await ctx.reply(embed=success_embed(f"Disabled {module} module."))

    @commands.hybrid_group(name="autoresponder", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def autoresponder(self, ctx: commands.Context):
        rows = await self.bot.db.fetch(
            "SELECT trigger, response FROM autoresponder WHERE guild_id = $1", ctx.guild.id
        )
        if not rows:
            await ctx.reply(embed=error_embed("No autoresponders set."), ephemeral=True)
            return
        embed = base_embed("Autoresponders")
        for r in rows[:10]:
            embed.add_field(name=r["trigger"], value=r["response"][:100], inline=False)
        await ctx.reply(embed=embed)

    @autoresponder.hybrid_command(name="add")
    @requires_permission(PermissionBitflags.manage_guild)
    async def autoresponder_add(self, ctx: commands.Context, trigger: str, *, response: str):
        await self.bot.db.execute(
            "INSERT INTO autoresponder (guild_id, trigger, response) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING",
            ctx.guild.id, trigger.lower(), response,
        )
        await ctx.reply(embed=success_embed(f"Auto-responder added for `{trigger}`"))

    @autoresponder.hybrid_command(name="remove")
    @requires_permission(PermissionBitflags.manage_guild)
    async def autoresponder_remove(self, ctx: commands.Context, trigger: str):
        await self.bot.db.execute(
            "DELETE FROM autoresponder WHERE guild_id = $1 AND trigger = $2",
            ctx.guild.id, trigger.lower(),
        )
        await ctx.reply(embed=success_embed(f"Auto-responder removed for `{trigger}`"))

    @commands.hybrid_group(name="autoreact", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def autoreact(self, ctx: commands.Context):
        rows = await self.bot.db.fetch(
            "SELECT trigger, emoji FROM autoreact WHERE guild_id = $1", ctx.guild.id
        )
        if not rows:
            await ctx.reply(embed=error_embed("No autoreacts set."), ephemeral=True)
            return
        embed = base_embed("Autoreacts")
        for r in rows[:10]:
            embed.add_field(name=r["trigger"], value=r["emoji"], inline=False)
        await ctx.reply(embed=embed)

    @autoreact.hybrid_command(name="add")
    @requires_permission(PermissionBitflags.manage_guild)
    async def autoreact_add(self, ctx: commands.Context, trigger: str, emoji: str):
        await self.bot.db.execute(
            "INSERT INTO autoreact (guild_id, trigger, emoji) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING",
            ctx.guild.id, trigger.lower(), emoji,
        )
        await ctx.reply(embed=success_embed(f"Auto-react added for `{trigger}` -> {emoji}"))

    @autoreact.hybrid_command(name="remove")
    @requires_permission(PermissionBitflags.manage_guild)
    async def autoreact_remove(self, ctx: commands.Context, trigger: str):
        await self.bot.db.execute(
            "DELETE FROM autoreact WHERE guild_id = $1 AND trigger = $2",
            ctx.guild.id, trigger.lower(),
        )
        await ctx.reply(embed=success_embed(f"Auto-react removed for `{trigger}`"))

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        config = await self.bot.db.fetchrow("SELECT disabled_modules FROM guild_config WHERE guild_id = $1", message.guild.id)
        if not config:
            return
        disabled = config.get("disabled_modules") or []

        if "autoresponder" not in disabled:
            ar_rows = await self.bot.db.fetch(
                "SELECT trigger, response FROM autoresponder WHERE guild_id = $1",
                message.guild.id,
            )
            for r in ar_rows:
                if r["trigger"] in message.content.lower():
                    await message.channel.send(self.bot.templates.render(r["response"], user=message.author, guild=message.guild))
                    break

        if "autoreact" not in disabled:
            ar_rows = await self.bot.db.fetch(
                "SELECT trigger, emoji FROM autoreact WHERE guild_id = $1",
                message.guild.id,
            )
            for r in ar_rows:
                if r["trigger"] in message.content.lower():
                    try:
                        await message.add_reaction(r["emoji"])
                    except:
                        pass
                    break


async def setup(bot):
    await bot.add_cog(Customization(bot))
