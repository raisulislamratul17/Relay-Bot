from __future__ import annotations

from typing import Optional

import discord
from discord.ext import commands

from bot.shared.embed_utils import base_embed, error_embed, success_embed


class Profiles(commands.Cog, name="Profiles & Embeds"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="profile", invoke_without_command=True)
    async def profile(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        member = member or ctx.author
        row = await self.bot.db.fetchrow("SELECT * FROM user_profiles WHERE user_id = $1", member.id)
        embed = base_embed(f"{member.display_name}'s Profile")
        embed.set_thumbnail(url=member.display_avatar.url)
        if row:
            embed.add_field(name="Bio", value=row["bio"] or "No bio set", inline=False)
            embed.add_field(name="Pronouns", value=row["pronouns"] or "Not set")
            links = row.get("links") or []
            if links:
                embed.add_field(name="Links", value="\n".join(links[:5]), inline=False)
        else:
            embed.description = "No profile set. Use `profileedit` to set one."
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="profileedit", description="Edit your profile")
    async def profileedit(self, ctx: commands.Context, *, text: str):
        parts = text.split("|")
        bio = parts[0].strip() if len(parts) > 0 else ""
        pronouns = parts[1].strip() if len(parts) > 1 else ""
        links = [l.strip() for l in parts[2].split(",")] if len(parts) > 2 else []
        await self.bot.db.execute(
            """INSERT INTO user_profiles (user_id, bio, pronouns, links)
               VALUES ($1, $2, $3, $4)
               ON CONFLICT (user_id) DO UPDATE SET bio = EXCLUDED.bio, pronouns = EXCLUDED.pronouns, links = EXCLUDED.links""",
            ctx.author.id, bio, pronouns, links,
        )
        await ctx.reply(embed=success_embed("Profile updated!"))

    @commands.hybrid_command(name="embed", description="Build and send a custom embed")
    @requires_permission(16)
    async def embed(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None, *, args: str = ""):
        channel = channel or ctx.channel
        lines = args.split("|")
        embed = discord.Embed(color=0x5865F2)
        for line in lines:
            line = line.strip()
            if line.startswith("--title "):
                embed.title = line[8:]
            elif line.startswith("--desc ") or line.startswith("--description "):
                embed.description = line[12:] if line.startswith("--description ") else line[7:]
            elif line.startswith("--color "):
                try:
                    embed.color = int(line[8:].strip().lstrip("#"), 16)
                except:
                    pass
            elif line.startswith("--field "):
                parts = line[8:].split("/")
                if len(parts) >= 2:
                    embed.add_field(name=parts[0].strip(), value=parts[1].strip(), inline=len(parts) < 3 or parts[2].strip() != "false")
            elif line.startswith("--footer "):
                embed.set_footer(text=line[9:])
            elif line.startswith("--image "):
                embed.set_image(url=line[8:])
            elif line.startswith("--thumb "):
                embed.set_thumbnail(url=line[8:])
            elif line.startswith("--author "):
                embed.set_author(name=line[9:])
        await channel.send(embed=embed)
        if channel != ctx.channel:
            await ctx.reply(embed=success_embed(f"Embed sent to {channel.mention}"))

    @commands.hybrid_command(name="quote", description="Quote a message as a stylish embed")
    async def quote(self, ctx: commands.Context, message_id: str, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        try:
            mid = int(message_id)
            msg = await channel.fetch_message(mid)
        except:
            await ctx.reply(embed=error_embed("Message not found."), ephemeral=True)
            return
        embed = base_embed("Quoted Message")
        embed.description = msg.content or "*No content*"
        embed.set_author(name=str(msg.author), icon_url=msg.author.display_avatar.url)
        embed.timestamp = msg.created_at
        if msg.attachments:
            embed.set_image(url=msg.attachments[0].url)
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="setprofile", description="Set the bot's server-specific profile")
    @requires_permission(32)
    @commands.bot_has_permissions(manage_nicknames=True)
    async def setprofile(self, ctx: commands.Context, nickname: Optional[str] = None):
        await ctx.guild.me.edit(nick=nickname)
        await ctx.reply(embed=success_embed(f"Bot nickname set to `{nickname or ctx.guild.me.name}`"))


async def setup(bot):
    await bot.add_cog(Profiles(bot))
