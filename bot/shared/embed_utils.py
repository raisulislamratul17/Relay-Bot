from __future__ import annotations

import discord

from config import Config


def base_embed(title: str = "", description: str = "") -> discord.Embed:
    return discord.Embed(
        title=title,
        description=description,
        color=Config.bot_color,
    )


def error_embed(description: str) -> discord.Embed:
    return discord.Embed(
        title="Error",
        description=description,
        color=0xFF0000,
    )


def success_embed(description: str) -> discord.Embed:
    return discord.Embed(
        title="Success",
        description=description,
        color=0x00FF00,
    )


def warning_embed(description: str) -> discord.Embed:
    return discord.Embed(
        title="Warning",
        description=description,
        color=0xFFA500,
    )


def info_embed(description: str) -> discord.Embed:
    return discord.Embed(
        title="Info",
        description=description,
        color=Config.bot_color,
    )
