from __future__ import annotations

from typing import Optional

import discord
import wavelink
from discord.ext import commands

from bot.shared.embed_utils import base_embed, error_embed, success_embed


class Music(commands.Cog, name="Music"):
    def __init__(self, bot):
        self.bot = bot
        self.bot.loop.create_task(self._init_nodes())

    async def _init_nodes(self):
        await self.bot.wait_until_ready()
        nodes = [
            wavelink.Node(
                uri=f"http://{self.bot.config.lavalink_host}:{self.bot.config.lavalink_port}",
                password=self.bot.config.lavalink_password,
                identifier="relay-main",
            )
        ]
        await wavelink.Pool.connect(nodes, client=self.bot)

    def get_player(self, guild_id: int) -> Optional[wavelink.Player]:
        return self.bot.lavalink.get_player(guild_id)

    @commands.hybrid_command(name="play", description="Play a song")
    @commands.guild_only()
    async def play(self, ctx: commands.Context, *, query: str):
        if not ctx.author.voice:
            await ctx.reply(embed=error_embed("Join a voice channel first."), ephemeral=True)
            return
        player = ctx.voice_client
        if not player:
            player = await ctx.author.voice.channel.connect(cls=wavelink.Player)
        tracks = await wavelink.Playable.search(query, source=wavelink.TrackSource.YouTube)
        if not tracks:
            await ctx.reply(embed=error_embed("No results found."), ephemeral=True)
            return
        track = tracks[0]
        if player.queue:
            await player.queue.put_wait(track)
            await ctx.reply(embed=success_embed(f"Queued: **{track.title}**"))
        else:
            await player.play(track)
            embed = base_embed("Now Playing", f"**{track.title}** by {track.author}")
            embed.set_thumbnail(url=track.artwork)
            await ctx.reply(embed=embed)

    @commands.hybrid_command(name="pause", description="Pause playback")
    @commands.guild_only()
    async def pause(self, ctx: commands.Context):
        player = ctx.voice_client
        if not player or not player.playing:
            await ctx.reply(embed=error_embed("Nothing playing."), ephemeral=True)
            return
        await player.pause(not player.paused)
        await ctx.reply(embed=success_embed("Paused" if not player.paused else "Resumed"))

    @commands.hybrid_command(name="resume", description="Resume playback")
    @commands.guild_only()
    async def resume(self, ctx: commands.Context):
        player = ctx.voice_client
        if not player or not player.paused:
            await ctx.reply(embed=error_embed("Nothing paused."), ephemeral=True)
            return
        await player.pause(False)
        await ctx.reply(embed=success_embed("Resumed"))

    @commands.hybrid_command(name="stop", description="Stop playback and clear queue")
    @commands.guild_only()
    async def stop(self, ctx: commands.Context):
        player = ctx.voice_client
        if not player:
            await ctx.reply(embed=error_embed("Not connected."), ephemeral=True)
            return
        player.queue.clear()
        await player.stop()
        await ctx.reply(embed=success_embed("Stopped and cleared queue."))

    @commands.hybrid_command(name="skip", description="Skip to next track")
    @commands.guild_only()
    async def skip(self, ctx: commands.Context):
        player = ctx.voice_client
        if not player or not player.playing:
            await ctx.reply(embed=error_embed("Nothing playing."), ephemeral=True)
            return
        await player.skip(force=True)
        await ctx.reply(embed=success_embed("Skipped."))

    @commands.hybrid_command(name="queue", description="View the queue")
    @commands.guild_only()
    async def queue(self, ctx: commands.Context):
        player = ctx.voice_client
        if not player:
            await ctx.reply(embed=error_embed("Not connected."), ephemeral=True)
            return
        if not player.queue:
            await ctx.reply(embed=error_embed("Queue is empty."), ephemeral=True)
            return
        embed = base_embed(f"Queue ({len(player.queue)} tracks)")
        for i, track in enumerate(player.queue[:10], 1):
            embed.add_field(name=f"{i}. {track.title}", value=track.author, inline=False)
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="nowplaying", aliases=["np"], description="Show current track")
    @commands.guild_only()
    async def nowplaying(self, ctx: commands.Context):
        player = ctx.voice_client
        if not player or not player.playing:
            await ctx.reply(embed=error_embed("Nothing playing."), ephemeral=True)
            return
        track = player.current
        embed = base_emark("Now Playing", f"**{track.title}** by {track.author}")
        embed.set_thumbnail(url=track.artwork)
        embed.add_field(name="Duration", value=track.length)
        await ctx.reply(embed=embed)

    @commands.hybrid_command(name="volume", description="Set volume (0-100)")
    @commands.guild_only()
    async def volume(self, ctx: commands.Context, vol: int):
        player = ctx.voice_client
        if not player:
            await ctx.reply(embed=error_embed("Not connected."), ephemeral=True)
            return
        vol = max(0, min(100, vol))
        await player.set_volume(vol)
        await ctx.reply(embed=success_embed(f"Volume set to {vol}%"))

    @commands.hybrid_command(name="loop", description="Loop track/queue/off")
    @commands.guild_only()
    async def loop(self, ctx: commands.Context, mode: str = "off"):
        player = ctx.voice_client
        if not player:
            await ctx.reply(embed=error_embed("Not connected."), ephemeral=True)
            return
        if mode == "track":
            player.queue.mode = wavelink.QueueMode.loop
        elif mode == "queue":
            player.queue.mode = wavelink.QueueMode.loop_all
        else:
            player.queue.mode = wavelink.QueueMode.normal
        await ctx.reply(embed=success_embed(f"Loop mode: {mode}"))

    @commands.hybrid_command(name="shuffle", description="Shuffle the queue")
    @commands.guild_only()
    async def shuffle(self, ctx: commands.Context):
        player = ctx.voice_client
        if not player:
            await ctx.reply(embed=error_embed("Not connected."), ephemeral=True)
            return
        player.queue.shuffle()
        await ctx.reply(embed=success_embed("Queue shuffled."))

    @commands.hybrid_command(name="join", description="Join your voice channel")
    @commands.guild_only()
    async def join(self, ctx: commands.Context):
        if not ctx.author.voice:
            await ctx.reply(embed=error_embed("Join a voice channel first."), ephemeral=True)
            return
        if ctx.voice_client:
            await ctx.voice_client.move_to(ctx.author.voice.channel)
        else:
            await ctx.author.voice.channel.connect(cls=wavelink.Player)
        await ctx.reply(embed=success_embed(f"Joined {ctx.author.voice.channel.mention}"))

    @commands.hybrid_command(name="leave", description="Disconnect from voice")
    @commands.guild_only()
    async def leave(self, ctx: commands.Context):
        player = ctx.voice_client
        if not player:
            await ctx.reply(embed=error_embed("Not connected."), ephemeral=True)
            return
        await player.disconnect()
        await ctx.reply(embed=success_embed("Disconnected."))

    @commands.hybrid_command(name="lyrics", description="Search lyrics for current track")
    @commands.guild_only()
    async def lyrics(self, ctx: commands.Context, *, query: Optional[str] = None):
        player = ctx.voice_client
        search = query or (player.current.title if player and player.playing else None)
        if not search:
            await ctx.reply(embed=error_embed("Nothing playing and no query provided."), ephemeral=True)
            return
        await ctx.reply(embed=base_embed("Lyrics", f"Searching for: {search}"))


def base_emark(title, desc):
    return base_embed(title, desc)


async def setup(bot):
    await bot.add_cog(Music(bot))
