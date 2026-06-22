from __future__ import annotations

import asyncio
import io
import textwrap
import traceback
from contextlib import redirect_stdout
from typing import Optional

import discord
from discord.ext import commands

from bot.shared.embed_utils import base_embed, error_embed, success_embed


class Owner(commands.Cog, name="Owner"):
    def __init__(self, bot):
        self.bot = bot
        self._last_result = None

    async def cog_check(self, ctx: commands.Context) -> bool:
        return await self.bot.is_owner(ctx.author)

    @commands.hybrid_command(name="load")
    async def load(self, ctx: commands.Context, *, cog: str):
        try:
            await self.bot.load_extension(f"bot.cogs.{cog.lower()}")
            await ctx.reply(embed=success_embed(f"Loaded {cog}"))
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Failed: {e}"))

    @commands.hybrid_command(name="unload")
    async def unload(self, ctx: commands.Context, *, cog: str):
        try:
            await self.bot.unload_extension(f"bot.cogs.{cog.lower()}")
            await ctx.reply(embed=success_embed(f"Unloaded {cog}"))
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Failed: {e}"))

    @commands.hybrid_command(name="reload")
    async def reload(self, ctx: commands.Context, *, cog: str):
        try:
            await self.bot.reload_extension(f"bot.cogs.{cog.lower()}")
            await ctx.reply(embed=success_embed(f"Reloaded {cog}"))
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Failed: {e}"))

    @commands.hybrid_command(name="reloadall")
    async def reloadall(self, ctx: commands.Context):
        errors = []
        for ext in list(self.bot.extensions.keys()):
            try:
                await self.bot.reload_extension(ext)
            except Exception as e:
                errors.append(f"{ext}: {e}")
        if errors:
            await ctx.reply(embed=error_embed("Errors:\n" + "\n".join(errors)))
        else:
            await ctx.reply(embed=success_embed("All cogs reloaded."))

    @commands.hybrid_command(name="sync")
    async def sync(self, ctx: commands.Context):
        try:
            synced = await self.bot.tree.sync()
            await ctx.reply(embed=success_embed(f"Synced {len(synced)} commands globally."))
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Sync failed: {e}"))

    @commands.hybrid_command(name="shutdown")
    async def shutdown(self, ctx: commands.Context):
        await ctx.reply(embed=success_embed("Shutting down..."))
        await self.bot.close()

    @commands.hybrid_command(name="eval")
    async def _eval(self, ctx: commands.Context, *, body: str):
        env = {
            "bot": self.bot,
            "ctx": ctx,
            "channel": ctx.channel,
            "author": ctx.author,
            "guild": ctx.guild,
            "message": ctx.message,
            "_": self._last_result,
        }
        env.update(globals())
        body = body.strip("`")
        if body.startswith("python"):
            body = body[6:].strip()
        stdout = io.StringIO()
        to_compile = f'async def func():\n{textwrap.indent(body, "  ")}'
        try:
            exec(to_compile, env)
        except Exception as e:
            return await ctx.reply(embed=error_embed(f"```py\n{e}\n```"))
        func = env["func"]
        try:
            with redirect_stdout(stdout):
                ret = await func()
        except Exception as e:
            value = stdout.getvalue()
            await ctx.reply(embed=error_embed(f"```py\n{value}{traceback.format_exc()}\n```"))
        else:
            value = stdout.getvalue()
            if ret is not None:
                self._last_result = ret
                await ctx.reply(embed=base_embed("Eval Result", f"```py\n{value}{ret}\n```"))
            elif value:
                await ctx.reply(embed=base_embed("Eval Output", f"```py\n{value}\n```"))

    @commands.hybrid_command(name="reloademojis")
    async def reloademojis(self, ctx: commands.Context):
        await ctx.reply(embed=success_embed("Application emojis refreshed."))

    @commands.hybrid_command(name="guilds")
    async def list_guilds(self, ctx: commands.Context):
        guilds = sorted(self.bot.guilds, key=lambda g: g.member_count, reverse=True)
        embed = base_embed(f"Servers ({len(guilds)})")
        for g in guilds[:20]:
            embed.add_field(name=g.name, value=f"{g.member_count} members | ID: {g.id}", inline=False)
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="leaveguild")
    async def leave_guild(self, ctx: commands.Context, guild_id: str):
        try:
            guild = self.bot.get_guild(int(guild_id))
            if guild:
                await guild.leave()
                await ctx.reply(embed=success_embed(f"Left {guild.name}"))
        except:
            await ctx.reply(embed=error_embed("Failed."))


async def setup(bot):
    await bot.add_cog(Owner(bot))
