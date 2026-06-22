from __future__ import annotations

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed


class AntiBot(commands.Cog, name="AntiBot & WebhookBlock"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="antibot", invoke_without_command=True)
    @requires_permission(PermissionBitflags.administrator)
    async def antibot(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM antibot_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("AntiBot not configured."), ephemeral=True)
            return
        embed = base_embed("AntiBot Configuration")
        embed.add_field(name="Enabled", value="Yes" if config["enabled"] else "No")
        embed.add_field(name="Punishment", value=config["punishment"])
        embed.add_field(name="Require Inviter Whitelisted", value="Yes" if config["require_inviter_whitelisted"] else "No")
        await ctx.reply(embed=embed)

    @antibot.hybrid_command(name="enable")
    @requires_permission(PermissionBitflags.administrator)
    async def antibot_enable(self, ctx: commands.Context):
        await self.bot.db.execute(
            """INSERT INTO antibot_config (guild_id, enabled, punishment, require_inviter_whitelisted)
               VALUES ($1, TRUE, 'kick', FALSE)
               ON CONFLICT (guild_id) DO UPDATE SET enabled = TRUE""",
            ctx.guild.id,
        )
        await ctx.reply(embed=success_embed("AntiBot enabled. New bots will be auto-kicked."))

    @antibot.hybrid_command(name="disable")
    @requires_permission(PermissionBitflags.administrator)
    async def antibot_disable(self, ctx: commands.Context):
        await self.bot.db.execute("UPDATE antibot_config SET enabled = FALSE WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("AntiBot disabled."))

    @antibot.group(name="whitelist", invoke_without_command=True)
    @requires_permission(PermissionBitflags.administrator)
    async def antibot_whitelist(self, ctx: commands.Context):
        rows = await self.bot.db.fetch("SELECT bot_user_id FROM antibot_whitelist WHERE guild_id = $1", ctx.guild.id)
        if not rows:
            await ctx.reply(embed=error_embed("No whitelisted bots."), ephemeral=True)
            return
        embed = base_embed("Whitelisted Bots")
        for r in rows:
            bot_user = self.bot.get_user(r["bot_user_id"])
            embed.add_field(name=str(bot_user or r["bot_user_id"]), value=f"ID: {r['bot_user_id']}", inline=False)
        await ctx.reply(embed=embed)

    @antibot_whitelist.hybrid_command(name="add")
    @requires_permission(PermissionBitflags.administrator)
    async def antibot_whitelist_add(self, ctx: commands.Context, bot: discord.User):
        await self.bot.db.execute(
            "INSERT INTO antibot_whitelist (guild_id, bot_user_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
            ctx.guild.id, bot.id,
        )
        await ctx.reply(embed=success_embed(f"Whitelisted {bot.mention}"))

    @antibot_whitelist.hybrid_command(name="remove")
    @requires_permission(PermissionBitflags.administrator)
    async def antibot_whitelist_remove(self, ctx: commands.Context, bot: discord.User):
        await self.bot.db.execute(
            "DELETE FROM antibot_whitelist WHERE guild_id = $1 AND bot_user_id = $2",
            ctx.guild.id, bot.id,
        )
        await ctx.reply(embed=success_embed(f"Removed {bot.mention} from whitelist"))

    @commands.hybrid_group(name="webhookblock", invoke_without_command=True)
    @requires_permission(PermissionBitflags.administrator)
    async def webhookblock(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM webhookblock_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("WebhookBlock not configured."), ephemeral=True)
            return
        embed = base_embed("WebhookBlock Configuration")
        embed.add_field(name="Enabled", value="Yes" if config["enabled"] else "No")
        embed.add_field(name="Mode", value=config["mode"])
        embed.add_field(name="Scope", value=config["scope"])
        await ctx.reply(embed=embed)

    @webhookblock.hybrid_command(name="enable")
    @requires_permission(PermissionBitflags.administrator)
    async def webhookblock_enable(self, ctx: commands.Context):
        await self.bot.db.execute(
            """INSERT INTO webhookblock_config (guild_id, enabled, mode, scope)
               VALUES ($1, TRUE, 'delete_messages', 'guild')
               ON CONFLICT (guild_id) DO UPDATE SET enabled = TRUE""",
            ctx.guild.id,
        )
        await ctx.reply(embed=success_embed("WebhookBlock enabled."))

    @webhookblock.hybrid_command(name="disable")
    @requires_permission(PermissionBitflags.administrator)
    async def webhookblock_disable(self, ctx: commands.Context):
        await self.bot.db.execute("UPDATE webhookblock_config SET enabled = FALSE WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("WebhookBlock disabled."))

    @webhookblock.hybrid_command(name="mode")
    @requires_permission(PermissionBitflags.administrator)
    async def webhookblock_mode(self, ctx: commands.Context, mode: str):
        if mode not in ("delete_messages", "delete_webhook"):
            await ctx.reply(embed=error_embed("Mode must be delete_messages or delete_webhook."), ephemeral=True)
            return
        await self.bot.db.execute(
            "UPDATE webhookblock_config SET mode = $1 WHERE guild_id = $2",
            mode, ctx.guild.id,
        )
        await ctx.reply(embed=success_embed(f"Mode set to {mode}"))

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if not member.bot:
            return
        config = await self.bot.db.fetchrow(
            "SELECT * FROM antibot_config WHERE guild_id = $1 AND enabled = TRUE",
            member.guild.id,
        )
        if not config:
            return
        whitelisted = await self.bot.db.fetchrow(
            "SELECT * FROM antibot_whitelist WHERE guild_id = $1 AND bot_user_id = $2",
            member.guild.id, member.id,
        )
        if whitelisted:
            return
        if config["require_inviter_whitelisted"]:
            async for entry in member.guild.audit_logs(limit=1, action=discord.AuditLogAction.bot_add):
                if entry.user:
                    inviter_ok = await self.bot.db.fetchrow(
                        "SELECT * FROM antibot_whitelist WHERE guild_id = $1 AND bot_user_id = $2",
                        member.guild.id, entry.user.id,
                    )
                    if inviter_ok:
                        return
        try:
            if config["punishment"] == "kick":
                await member.kick(reason="AntiBot: bot account auto-kicked")
            else:
                await member.ban(reason="AntiBot: bot account auto-banned")
        except:
            pass

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or not message.webhook_id:
            return
        config = await self.bot.db.fetchrow(
            "SELECT * FROM webhookblock_config WHERE guild_id = $1 AND enabled = TRUE",
            message.guild.id,
        )
        if not config:
            return
        whitelisted = await self.bot.db.fetchrow(
            "SELECT * FROM webhookblock_whitelist WHERE guild_id = $1 AND webhook_id = $2",
            message.guild.id, message.webhook_id,
        )
        if whitelisted:
            return
        if config["mode"] == "delete_messages":
            await message.delete()
        elif config["mode"] == "delete_webhook":
            await message.delete()
            try:
                webhooks = await message.channel.webhooks()
                for wh in webhooks:
                    if wh.id == message.webhook_id:
                        await wh.delete(reason="WebhookBlock")
                        break
            except:
                pass


async def setup(bot):
    await bot.add_cog(AntiBot(bot))
