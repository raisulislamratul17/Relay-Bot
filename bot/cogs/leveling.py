from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Optional

import discord
from discord.ext import commands

from bot.permissions import PermissionBitflags, requires_permission
from bot.shared.embed_utils import base_embed, error_embed, success_embed, info_embed
from bot.utils import ordinal, utcnow


class Leveling(commands.Cog, name="Leveling"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="leveling", invoke_without_command=True)
    @requires_permission(PermissionBitflags.manage_guild)
    async def leveling(self, ctx: commands.Context):
        config = await self.bot.db.fetchrow("SELECT * FROM level_config WHERE guild_id = $1", ctx.guild.id)
        if not config:
            await ctx.reply(embed=error_embed("Leveling not configured. Use `leveling setup`."), ephemeral=True)
            return
        embed = base_embed("Leveling Configuration")
        embed.add_field(name="Enabled", value="Yes" if config["enabled"] else "No", inline=True)
        embed.add_field(name="XP Range", value=f"{config['xp_min']}-{config['xp_max']}", inline=True)
        embed.add_field(name="Cooldown", value=f"{config['cooldown_s']}s", inline=True)
        await ctx.reply(embed=embed)

    @leveling.hybrid_command(name="setup")
    @requires_permission(PermissionBitflags.manage_guild)
    async def leveling_setup(self, ctx: commands.Context):
        await self.bot.db.execute(
            """INSERT INTO level_config (guild_id, enabled, xp_min, xp_max, cooldown_s)
               VALUES ($1, TRUE, 15, 25, 60)
               ON CONFLICT (guild_id) DO UPDATE SET enabled = TRUE""",
            ctx.guild.id,
        )
        await ctx.reply(embed=success_embed("Leveling enabled. Default: 15-25 XP per msg, 60s cooldown."))

    @leveling.hybrid_command(name="disable")
    @requires_permission(PermissionBitflags.manage_guild)
    async def leveling_disable(self, ctx: commands.Context):
        await self.bot.db.execute("UPDATE level_config SET enabled = FALSE WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("Leveling disabled."))

    @leveling.hybrid_command(name="reset")
    @requires_permission(PermissionBitflags.manage_guild)
    async def leveling_reset(self, ctx: commands.Context):
        await self.bot.db.execute("DELETE FROM levels WHERE guild_id = $1", ctx.guild.id)
        await self.bot.db.execute("UPDATE level_config SET enabled = FALSE WHERE guild_id = $1", ctx.guild.id)
        await ctx.reply(embed=success_embed("All leveling data reset."))

    @leveling.hybrid_command(name="config")
    @requires_permission(PermissionBitflags.manage_guild)
    async def leveling_config(self, ctx: commands.Context, xp_min: Optional[int] = None, xp_max: Optional[int] = None, cooldown: Optional[int] = None):
        updates = []
        args = []
        idx = 1
        if xp_min is not None:
            updates.append(f"xp_min = ${idx}")
            args.append(xp_min)
            idx += 1
        if xp_max is not None:
            updates.append(f"xp_max = ${idx}")
            args.append(xp_max)
            idx += 1
        if cooldown is not None:
            updates.append(f"cooldown_s = ${idx}")
            args.append(cooldown)
            idx += 1
        if updates:
            args.append(ctx.guild.id)
            await self.bot.db.execute(
                f"UPDATE level_config SET {', '.join(updates)} WHERE guild_id = ${idx}",
                *args,
            )
            await ctx.reply(embed=success_embed("Leveling config updated."))

    @leveling.hybrid_command(name="blacklist")
    @requires_permission(PermissionBitflags.manage_guild)
    async def leveling_blacklist(self, ctx: commands.Context, category: discord.CategoryChannel):
        config = await self.bot.db.fetchrow("SELECT blacklisted_categories FROM level_config WHERE guild_id = $1", ctx.guild.id)
        blacklisted = config["blacklisted_categories"] if config else []
        if category.id in blacklisted:
            blacklisted.remove(category.id)
            await ctx.reply(embed=success_embed(f"Removed {category.name} from blacklist."))
        else:
            blacklisted.append(category.id)
            await ctx.reply(embed=success_embed(f"Added {category.name} to blacklist."))
        await self.bot.db.execute(
            "UPDATE level_config SET blacklisted_categories = $1 WHERE guild_id = $2",
            blacklisted, ctx.guild.id,
        )

    @commands.hybrid_command(name="rank", description="View your rank card")
    async def rank(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        member = member or ctx.author
        row = await self.bot.db.fetchrow(
            "SELECT * FROM levels WHERE guild_id = $1 AND user_id = $2",
            ctx.guild.id, member.id,
        )
        if not row:
            await ctx.reply(embed=error_embed(f"{member.mention} has no XP yet."), ephemeral=True)
            return
        embed = base_embed(f"Rank: {member.display_name}", f"**Level:** {row['level']}\n**XP:** {row['xp']}")
        embed.set_thumbnail(url=member.display_avatar.url)
        xp_for_next = row["level"] * 100
        embed.add_field(name="XP to Next Level", value=f"{row['xp']}/{xp_for_next}")
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="leaderboard", description="View the server leaderboard")
    async def leaderboard(self, ctx: commands.Context):
        rows = await self.bot.db.fetch(
            "SELECT user_id, xp, level FROM levels WHERE guild_id = $1 ORDER BY xp DESC LIMIT 10",
            ctx.guild.id,
        )
        if not rows:
            await ctx.reply(embed=error_embed("No data yet."), ephemeral=True)
            return
        embed = base_embed("Leaderboard")
        for i, r in enumerate(rows, 1):
            member = ctx.guild.get_member(r["user_id"])
            name = member.display_name if member else f"Unknown ({r['user_id']})"
            embed.add_field(name=f"{ordinal(i)}. {name}", value=f"Level {r['level']} | {r['xp']} XP", inline=False)
        await ctx.reply(embed=embed)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        config = await self.bot.db.fetchrow(
            "SELECT * FROM level_config WHERE guild_id = $1 AND enabled = TRUE",
            message.guild.id,
        )
        if not config:
            return
        if message.channel.category_id in (config["blacklisted_categories"] or []):
            return
        now = utcnow()
        last = await self.bot.db.fetchval(
            "SELECT last_message_at FROM levels WHERE guild_id = $1 AND user_id = $2",
            message.guild.id, message.author.id,
        )
        if last and (now - last).total_seconds() < config["cooldown_s"]:
            return
        import random
        xp_gain = random.randint(config["xp_min"], config["xp_max"])
        row = await self.bot.db.fetchrow(
            """INSERT INTO levels (guild_id, user_id, xp, level, last_message_at)
               VALUES ($1, $2, $3, 1, $4)
               ON CONFLICT (guild_id, user_id) DO UPDATE SET
                 xp = levels.xp + EXCLUDED.xp,
                 last_message_at = EXCLUDED.last_message_at
               RETURNING xp, level""",
            message.guild.id, message.author.id, xp_gain, now,
        )
        xp = row["xp"]
        level = row["level"]
        new_level = int(xp ** 0.5) - 1
        if new_level > level:
            await self.bot.db.execute(
                "UPDATE levels SET level = $1 WHERE guild_id = $2 AND user_id = $3",
                new_level, message.guild.id, message.author.id,
            )
            try:
                await message.channel.send(f"GG {message.author.mention}, you reached level {new_level}!")
            except:
                pass


async def setup(bot):
    await bot.add_cog(Leveling(bot))
