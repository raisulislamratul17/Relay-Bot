from __future__ import annotations

from typing import Dict, List, Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed


class Invites(commands.Cog, name="Invites"):
    def __init__(self, bot):
        self.bot = bot
        self._invite_cache: Dict[int, Dict[str, int]] = {}

    async def _cache_invites(self, guild: discord.Guild):
        try:
            invites = await guild.invites()
            self._invite_cache[guild.id] = {
                inv.code: (inv.uses or 0) for inv in invites
            }
        except:
            self._invite_cache[guild.id] = {}

    @commands.Cog.listener()
    async def on_ready(self):
        for guild in self.bot.guilds:
            await self._cache_invites(guild)

    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild):
        await self._cache_invites(guild)

    @commands.Cog.listener()
    async def on_invite_create(self, invite: discord.Invite):
        if invite.guild:
            if invite.guild.id not in self._invite_cache:
                self._invite_cache[invite.guild.id] = {}
            self._invite_cache[invite.guild.id][invite.code] = invite.uses or 0

    @commands.Cog.listener()
    async def on_invite_delete(self, invite: discord.Invite):
        if invite.guild and invite.guild.id in self._invite_cache:
            self._invite_cache[invite.guild.id].pop(invite.code, None)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            return
        guild = member.guild
        try:
            invites = await guild.invites()
            current = {inv.code: inv.uses or 0 for inv in invites}
        except:
            return
        cached = self._invite_cache.get(guild.id, {})
        for code, uses in current.items():
            old = cached.get(code, 0)
            if uses > old:
                inviter_id = None
                for inv in invites:
                    if inv.code == code and inv.inviter:
                        inviter_id = inv.inviter.id
                        break
                if inviter_id:
                    await self.bot.db.execute(
                        """INSERT INTO invite_attributions (guild_id, user_id, inviter_id, type)
                           VALUES ($1, $2, $3, 'regular')""",
                        guild.id, member.id, inviter_id,
                    )
                break
        self._invite_cache[guild.id] = current

    @commands.hybrid_command(name="invites", description="View your invites")
    async def invites(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        member = member or ctx.author
        rows = await self.bot.db.fetch(
            "SELECT inviter_id, COUNT(*) as cnt FROM invite_attributions WHERE guild_id = $1 AND inviter_id = $2 GROUP BY inviter_id",
            ctx.guild.id, member.id,
        )
        total = rows[0]["cnt"] if rows else 0
        await ctx.reply(embed=base_embed(f"Invites for {member.display_name}", f"**Total:** {total}"))

    @commands.hybrid_command(name="inviter", description="View who invited a member")
    async def inviter(self, ctx: commands.Context, member: discord.Member):
        row = await self.bot.db.fetchrow(
            "SELECT inviter_id FROM invite_attributions WHERE guild_id = $1 AND user_id = $2 ORDER BY joined_at DESC",
            ctx.guild.id, member.id,
        )
        if row:
            inviter = ctx.guild.get_member(row["inviter_id"])
            await ctx.reply(embed=base_embed(f"{member.display_name} was invited by {inviter.mention if inviter else row['inviter_id']}"))
        else:
            await ctx.reply(embed=error_embed("Could not determine inviter."), ephemeral=True)

    @commands.hybrid_command(name="addinvites", description="Add bonus invites to a user")
    @requires_permission(PermissionBitflags.manage_guild)
    async def addinvites(self, ctx: commands.Context, member: discord.Member, amount: int):
        for _ in range(amount):
            await self.bot.db.execute(
                "INSERT INTO invite_attributions (guild_id, user_id, inviter_id, type) VALUES ($1, $2, $3, 'bonus')",
                ctx.guild.id, ctx.author.id, member.id,
            )
        await ctx.reply(embed=success_embed(f"Added {amount} bonus invites to {member.mention}"))

    @commands.hybrid_command(name="clearinvites", description="Clear all invites for a user")
    @requires_permission(PermissionBitflags.manage_guild)
    async def clearinvites(self, ctx: commands.Context, member: discord.Member):
        await self.bot.db.execute(
            "DELETE FROM invite_attributions WHERE guild_id = $1 AND inviter_id = $2",
            ctx.guild.id, member.id,
        )
        await ctx.reply(embed=success_embed(f"Cleared invites for {member.mention}"))


async def setup(bot):
    await bot.add_cog(Invites(bot))
