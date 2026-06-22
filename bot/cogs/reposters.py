from __future__ import annotations

import re

import discord
from discord.ext import commands

from bot.shared.embed_utils import base_embed


TIKTOK_PATTERN = re.compile(r"https?://(?:www\.)?(?:tiktok\.com|vm\.tiktok\.com)/\S+", re.IGNORECASE)
INSTAGRAM_PATTERN = re.compile(r"https?://(?:www\.)?(?:instagram\.com|instagr\.am)/\S+", re.IGNORECASE)
X_PATTERN = re.compile(r"https?://(?:www\.)?(?:twitter\.com|x\.com)/\S+", re.IGNORECASE)


class Reposters(commands.Cog, name="Reposters"):
    def __init__(self, bot):
        self.bot = bot
        self._seen: set[str] = set()

    @commands.hybrid_group(name="reposter", invoke_without_command=True)
    @commands.has_permissions(manage_guild=True)
    async def reposter(self, ctx: commands.Context):
        embed = base_embed("Reposter Settings")
        for platform in ["tiktok", "instagram", "twitter"]:
            row = await self.bot.db.fetchrow(
                "SELECT channel_id FROM autopost_config WHERE guild_id = $1 AND category = $2",
                ctx.guild.id, f"reposter_{platform}",
            )
            status = f"<#{row['channel_id']}>" if row else "Disabled"
            embed.add_field(name=platform.capitalize(), value=status, inline=True)
        await ctx.reply(embed=embed)

    @reposter.hybrid_command(name="toggle")
    @commands.has_permissions(manage_guild=True)
    async def reposter_toggle(self, ctx: commands.Context, platform: str, channel: discord.TextChannel):
        platform = platform.lower()
        if platform not in ("tiktok", "instagram", "twitter"):
            await ctx.reply(embed=error_embed("Platform must be tiktok, instagram, or twitter."), ephemeral=True)
            return
        existing = await self.bot.db.fetchrow(
            "SELECT channel_id FROM autopost_config WHERE guild_id = $1 AND category = $2",
            ctx.guild.id, f"reposter_{platform}",
        )
        if existing:
            await self.bot.db.execute(
                "DELETE FROM autopost_config WHERE guild_id = $1 AND category = $2",
                ctx.guild.id, f"reposter_{platform}",
            )
            await ctx.reply(embed=success_embed(f"{platform.capitalize()} reposter disabled."))
        else:
            await self.bot.db.execute(
                "INSERT INTO autopost_config (guild_id, category, channel_id) VALUES ($1, $2, $3)",
                ctx.guild.id, f"reposter_{platform}", channel.id,
            )
            await ctx.reply(embed=success_embed(f"{platform.capitalize()} reposter enabled in {channel.mention}."))

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or not message.content or message.author.bot:
            return
        if not hasattr(self.bot, "session") or not self.bot.session:
            return

        content = message.content
        found = []

        tiktok_match = TIKTOK_PATTERN.search(content)
        instagram_match = INSTAGRAM_PATTERN.search(content)
        x_match = X_PATTERN.search(content)

        if tiktok_match:
            row = await self.bot.db.fetchrow(
                "SELECT channel_id FROM autopost_config WHERE guild_id = $1 AND category = 'reposter_tiktok'",
                message.guild.id,
            )
            if row:
                found.append(("TikTok", tiktok_match.group(0), row["channel_id"]))

        if instagram_match:
            row = await self.bot.db.fetchrow(
                "SELECT channel_id FROM autopost_config WHERE guild_id = $1 AND category = 'reposter_instagram'",
                message.guild.id,
            )
            if row:
                found.append(("Instagram", instagram_match.group(0), row["channel_id"]))

        if x_match:
            row = await self.bot.db.fetchrow(
                "SELECT channel_id FROM autopost_config WHERE guild_id = $1 AND category = 'reposter_twitter'",
                message.guild.id,
            )
            if row:
                found.append(("X/Twitter", x_match.group(0), row["channel_id"]))

        for platform, url, channel_id in found:
            if url in self._seen:
                continue
            self._seen.add(url)
            channel = message.guild.get_channel(channel_id)
            if channel and channel.id != message.channel.id:
                try:
                    fx_url = re.sub(
                        r"://(?:www\.)?(tiktok\.com|instagram\.com|twitter\.com|x\.com)",
                        r"://fx.\1" if platform == "TikTok" else r"://ddinstagram.com",
                        url,
                    )
                    embed = base_embed(f"Reposted {platform} Content")
                    embed.set_author(name=message.author.display_name, icon_url=message.author.display_avatar.url)
                    embed.add_field(name="Original", value=f"[Link]({url})")
                    if platform == "Twitter" or platform == "X/Twitter":
                        fx_url = url.replace("twitter.com", "fxtwitter.com").replace("x.com", "fxtwitter.com")
                    await channel.send(embed=embed, content=fx_url)
                except:
                    pass


def success_embed(desc):
    from bot.shared.embed_utils import success_embed as _s
    return _s(desc)

def error_embed(desc):
    from bot.shared.embed_utils import error_embed as _e
    return _e(desc)


async def setup(bot):
    await bot.add_cog(Reposters(bot))
