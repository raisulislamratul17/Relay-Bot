from __future__ import annotations

from typing import Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed


class VoiceMaster(commands.Cog, name="VoiceMaster"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="voicemaster", aliases=["vm"], invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_channels)
    async def voicemaster(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM voicemaster_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("VoiceMaster not configured. Use `voicemaster setup`."), ephemeral=True)
            return
        embed = base_embed("VoiceMaster Configuration")
        embed.add_field(name="Category", value=f"<#{config['category_id']}>" if config["category_id"] else "Not set")
        embed.add_field(name="Interface Channel", value=f"<#{config['channel_id']}>" if config["channel_id"] else "Not set")
        embed.add_field(name="Default Limit", value=str(config["default_limit"]))
        embed.add_field(name="Default Bitrate", value=f"{config['default_bitrate'] // 1000}kbps")
        await ctx.reply(embed=embed)

    @voicemaster.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_channels)
    @commands.bot_has_permissions(manage_channels=True)
    async def vm_setup(self, ctx: commands.Context):
        category = await ctx.guild.create_category("Voice Channels")
        channel = await category.create_voice_channel("Join to Create")
        await self.bot.db.execute(
            """INSERT INTO voicemaster_config (guild_id, category_id, channel_id, default_limit, default_bitrate)
               VALUES ($1, $2, $3, 0, 64000)
               ON CONFLICT (guild_id) DO UPDATE SET category_id = EXCLUDED.category_id, channel_id = EXCLUDED.channel_id""",
            ctx.guild.id, category.id, channel.id,
        )
        await ctx.reply(embed=success_embed(f"VoiceMaster setup complete. Join {channel.mention} to create a temp channel."))

    @voicemaster.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_channels)
    async def vm_reset(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM voicemaster_config WHERE guild_id = $1", ctx.guild.id)
        if config:
            try:
                category = ctx.guild.get_channel(config["category_id"])
                if category:
                    await category.delete()
            except:
                pass
        await self.bot.db.execute("DELETE FROM voicemaster_config WHERE guild_id = $1", ctx.guild.id)
        await self.bot.db.execute("DELETE FROM temp_channels WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("VoiceMaster reset."))

    @voicemaster.hybrid_command(name="config")
    @requires_permission(PermissionBitflags.manage_channels)
    async def vm_config(self, ctx: commands.Context, limit: Optional[int] = None, bitrate: Optional[int] = None):
        if limit is not None or bitrate is not None:
            updates = []
            args = []
            idx = 1
            if limit is not None:
                updates.append(f"default_limit = ${idx}")
                args.append(limit)
                idx += 1
            if bitrate is not None:
                updates.append(f"default_bitrate = ${idx}")
                args.append(bitrate * 1000)
                idx += 1
            args.append(ctx.guild.id)
            await self.bot.db.execute(
                f"UPDATE voicemaster_config SET {', '.join(updates)} WHERE guild_id = ${idx}",
                *args,
            )
            await ctx.reply(embed=success_embed("VoiceMaster defaults updated."))
        await ctx.invoke(self.voicemaster)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if member.bot:
            return
        config = await self.bot.db.fetchrow("SELECT * FROM voicemaster_config WHERE guild_id = $1", member.guild.id)
        if not config:
            return

        if after.channel and after.channel.id == config["channel_id"]:
            channel = await member.guild.create_voice_channel(
                name=f"{member.display_name}'s Channel",
                category=member.guild.get_channel(config["category_id"]),
                bitrate=config["default_bitrate"],
                user_limit=config["default_limit"] or None,
            )
            await member.move_to(channel)
            await self.bot.db.execute(
                "INSERT INTO temp_channels (channel_id, guild_id, owner_id) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING",
                channel.id, member.guild.id, member.id,
            )

        if before.channel and before.channel.id != config["channel_id"]:
            temp = await self.bot.db.fetchrow(
                "SELECT * FROM temp_channels WHERE channel_id = $1", before.channel.id
            )
            if temp and len(before.channel.members) == 0:
                await before.channel.delete()
                await self.bot.db.execute("DELETE FROM temp_channels WHERE channel_id = $1", before.channel.id)

    @commands.hybrid_command(name="voice", description="Control your temp voice channel")
    async def voice(self, ctx: commands.Context, subcommand: str, *, value: Optional[str] = None):
        temp = await self.bot.db.fetchrow(
            "SELECT * FROM temp_channels WHERE channel_id = $1 AND owner_id = $2",
            ctx.author.voice.channel.id if ctx.author.voice else 0,
            ctx.author.id,
        )
        if not temp:
            await ctx.reply(embed=error_embed("You don't own a temp channel."), ephemeral=True)
            return
        channel = ctx.guild.get_channel(temp["channel_id"])
        if not channel:
            await ctx.reply(embed=error_embed("Channel not found."), ephemeral=True)
            return

        if subcommand == "rename" and value:
            await channel.edit(name=value)
            await ctx.reply(embed=success_embed(f"Channel renamed to {value}"))
        elif subcommand == "limit" and value:
            try:
                limit = int(value)
                await channel.edit(user_limit=limit if limit > 0 else None)
                await ctx.reply(embed=success_embed(f"User limit set to {limit}"))
            except:
                await ctx.reply(embed=error_embed("Invalid limit."), ephemeral=True)
        elif subcommand == "lock":
            await channel.set_permissions(ctx.guild.default_role, connect=False)
            await ctx.reply(embed=success_embed("Channel locked."))
        elif subcommand == "unlock":
            await channel.set_permissions(ctx.guild.default_role, connect=None)
            await ctx.reply(embed=success_embed("Channel unlocked."))
        elif subcommand == "hide":
            await channel.set_permissions(ctx.guild.default_role, view_channel=False)
            await ctx.reply(embed=success_embed("Channel hidden."))
        elif subcommand == "unhide":
            await channel.set_permissions(ctx.guild.default_role, view_channel=None)
            await ctx.reply(embed=success_embed("Channel unhidden."))
        elif subcommand == "claim":
            if channel.members and channel.members[0].id != ctx.author.id:
                await self.bot.db.execute(
                    "UPDATE temp_channels SET owner_id = $1 WHERE channel_id = $2",
                    ctx.author.id, channel.id,
                )
                await ctx.reply(embed=success_embed("Channel claimed."))
            else:
                await ctx.reply(embed=error_embed("No one to claim from."), ephemeral=True)
        elif subcommand == "transfer" and value:
            try:
                member = await commands.MemberConverter().convert(ctx, value)
                await self.bot.db.execute(
                    "UPDATE temp_channels SET owner_id = $1 WHERE channel_id = $2",
                    member.id, channel.id,
                )
                await ctx.reply(embed=success_embed(f"Transferred to {member.mention}"))
            except:
                await ctx.reply(embed=error_embed("Invalid member."), ephemeral=True)
        elif subcommand == "permit" and value:
            try:
                member = await commands.MemberConverter().convert(ctx, value)
                await channel.set_permissions(member, connect=True)
                await ctx.reply(embed=success_embed(f"Permitted {member.mention}"))
            except:
                await ctx.reply(embed=error_embed("Invalid member."), ephemeral=True)
        elif subcommand == "reject" and value:
            try:
                member = await commands.MemberConverter().convert(ctx, value)
                await channel.set_permissions(member, connect=False)
                await ctx.reply(embed=success_embed(f"Rejected {member.mention}"))
            except:
                await ctx.reply(embed=error_embed("Invalid member."), ephemeral=True)
        elif subcommand == "kick" and value:
            try:
                member = await commands.MemberConverter().convert(ctx, value)
                if member in channel.members:
                    await member.move_to(None)
                await ctx.reply(embed=success_embed(f"Kicked {member.mention} from channel."))
            except:
                await ctx.reply(embed=error_embed("Invalid member."), ephemeral=True)
        else:
            await ctx.reply(embed=error_embed("Invalid subcommand. Options: rename, limit, lock, unlock, hide, unhide, claim, transfer, permit, reject, kick"), ephemeral=True)


async def setup(bot):
    await bot.add_cog(VoiceMaster(bot))
