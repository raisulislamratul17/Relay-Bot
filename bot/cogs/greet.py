from __future__ import annotations

from typing import Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed


class Greet(commands.Cog, name="Greet & Farewell"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="greet", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def greet(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM greet_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Greet not configured."), ephemeral=True)
            return
        channel = ctx.guild.get_channel(config["channel_id"]) if config["channel_id"] else None
        embed = base_embed("Welcome Configuration")
        embed.add_field(name="Channel", value=channel.mention if channel else "Not set")
        embed.add_field(name="Message", value=config["message"][:100], inline=False)
        embed.add_field(name="Card", value="Enabled" if config["card_enabled"] else "Disabled")
        await ctx.reply(embed=embed)

    @greet.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_guild)
    async def greet_setup(self, ctx: commands.Context, channel: discord.TextChannel, *, message: str = "Welcome {user.mention} to {guild}!"):
        await self.bot.db.execute(
            """INSERT INTO greet_config (guild_id, channel_id, message, card_enabled)
               VALUES ($1, $2, $3, FALSE)
               ON CONFLICT (guild_id) DO UPDATE SET channel_id = EXCLUDED.channel_id, message = EXCLUDED.message""",
            ctx.guild.id, channel.id, message,
        )
        await ctx.reply(embed=success_embed(f"Greet set to {channel.mention}"))

    @greet.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_guild)
    async def greet_reset(self, ctx: commands.Context):
        await self.bot.db.execute("DELETE FROM greet_config WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Greet reset."))

    @commands.hybrid_group(name="farewell", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def farewell(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM farewell_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Farewell not configured."), ephemeral=True)
            return
        channel = ctx.guild.get_channel(config["channel_id"]) if config["channel_id"] else None
        embed = base_embed("Farewell Configuration")
        embed.add_field(name="Channel", value=channel.mention if channel else "Not set")
        embed.add_field(name="Message", value=config["message"][:100], inline=False)
        await ctx.reply(embed=embed)

    @farewell.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_guild)
    async def farewell_setup(self, ctx: commands.Context, channel: discord.TextChannel, *, message: str = "{user} has left {guild}."):
        await self.bot.db.execute(
            """INSERT INTO farewell_config (guild_id, channel_id, message)
               VALUES ($1, $2, $3)
               ON CONFLICT (guild_id) DO UPDATE SET channel_id = EXCLUDED.channel_id, message = EXCLUDED.message""",
            ctx.guild.id, channel.id, message,
        )
        await ctx.reply(embed=success_embed(f"Farewell set to {channel.mention}"))

    @farewell.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_guild)
    async def farewell_reset(self, ctx: commands.Context):
        await self.bot.db.execute("DELETE FROM farewell_config WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Farewell reset."))

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        config = await self.bot.db.fetchrow("SELECT * FROM greet_config WHERE guild_id = $1", member.guild.id)
        if not config or not config["channel_id"]:
            return
        channel = member.guild.get_channel(config["channel_id"])
        if not channel:
            return
        msg = self.bot.templates.render(config["message"], user=member, guild=member.guild)
        try:
            await channel.send(msg)
        except:
            pass

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        config = await self.bot.db.fetchrow("SELECT * FROM farewell_config WHERE guild_id = $1", member.guild.id)
        if not config or not config["channel_id"]:
            return
        channel = member.guild.get_channel(config["channel_id"])
        if not channel:
            return
        msg = self.bot.templates.render(config["message"], user=member, guild=member.guild)
        try:
            await channel.send(msg)
        except:
            pass


async def setup(bot):
    await bot.add_cog(Greet(bot))
