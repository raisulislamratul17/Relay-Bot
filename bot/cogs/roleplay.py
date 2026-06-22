from __future__ import annotations

import random
from typing import Optional

import aiohttp
import discord
from discord.ext import commands

from bot.shared.embed_utils import base_embed

GIF_CATEGORIES = {
    "hug": "hug", "kiss": "kiss", "pat": "pat", "cuddle": "cuddle",
    "slap": "slap", "punch": "punch", "poke": "poke", "bite": "bite",
    "tickle": "tickle", "wave": "wave", "smile": "smile", "wink": "wink",
    "dance": "dance", "cry": "cry", "sleep": "sleep", "handhold": "handhold",
    "nuzzle": "nuzzle", "nom": "nom", "smack": "smack", "clap": "clap",
    "facepalm": "facepalm", "shrug": "shrug", "celebrate": "celebrate",
    "laugh": "laugh", "yawn": "yawn", "sigh": "sigh", "happy": "happy",
    "sad": "sad", "mad": "mad", "confused": "confused", "shy": "shy",
    "tired": "tired", "surprised": "surprised", "scared": "scared",
    "nervous": "nervous", "sweat": "sweat", "pout": "pout", "stare": "stare",
    "angrystare": "angrystare", "airkiss": "airkiss", "bleh": "bleh",
    "brofist": "brofist", "cheers": "cheers", "cool": "cool", "drool": "drool",
    "evillaugh": "evillaugh", "headbang": "headbang", "love": "love",
    "nyah": "nyah", "peek": "peek", "pinch": "pinch", "slowclap": "slowclap",
    "sorry": "sorry", "sip": "sip", "thumbsup": "thumbsup", "woah": "woah",
    "yay": "yay",
}

API_URLS = [
    "https://api.waifu.pics/sfw/{category}",
    "https://nekos.life/api/v2/img/{category}",
]


async def _fetch_gif(category: str, session: aiohttp.ClientSession) -> Optional[str]:
    for url_template in API_URLS:
        try:
            url = url_template.format(category=category)
            async with session.get(url, timeout=5) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get("url") or data.get("link")
        except:
            continue
    return None


class Roleplay(commands.Cog, name="Roleplay"):
    def __init__(self, bot):
        self.bot = bot

    def _make_embed(self, action: str, author: discord.Member, target: Optional[discord.Member], gif_url: Optional[str]) -> discord.Embed:
        if target and target.id != author.id:
            phrase = f"{author.display_name} {action}s {target.display_name}!"
        else:
            phrase = f"{author.display_name} {action}s!"
        embed = base_embed(phrase)
        if gif_url:
            embed.set_image(url=gif_url)
        return embed

    async def _action(self, ctx: commands.Context, action: str, member: Optional[discord.Member] = None):
        async with ctx.typing():
            gif = await _fetch_gif(GIF_CATEGORIES.get(action, action), self.bot.session)
            embed = self._make_embed(action, ctx.author, member, gif)
            await ctx.reply(embed=embed)

    @commands.hybrid_command(name="hug", description="Hug someone")
    async def hug(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        await self._action(ctx, "hug", member)

    @commands.hybrid_command(name="kiss", description="Kiss someone")
    async def kiss(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        await self._action(ctx, "kiss", member)

    @commands.hybrid_command(name="pat", description="Pat someone")
    async def pat(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        await self._action(ctx, "pat", member)

    @commands.hybrid_command(name="cuddle", description="Cuddle someone")
    async def cuddle(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        await self._action(ctx, "cuddle", member)

    @commands.hybrid_command(name="slap", description="Slap someone")
    async def slap(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        await self._action(ctx, "slap", member)

    @commands.hybrid_command(name="poke", description="Poke someone")
    async def poke(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        await self._action(ctx, "poke", member)

    @commands.hybrid_command(name="wave", description="Wave!")
    async def wave(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        await self._action(ctx, "wave", member)

    @commands.hybrid_command(name="dance", description="Dance!")
    async def dance(self, ctx: commands.Context):
        await self._action(ctx, "dance")

    @commands.hybrid_command(name="happy", description="Express happiness")
    async def happy(self, ctx: commands.Context):
        await self._action(ctx, "happy")


async def setup(bot):
    await bot.add_cog(Roleplay(bot))
