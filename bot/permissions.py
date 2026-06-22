from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T", bound=Callable[..., Awaitable])


class PermissionBitflags:
    kick = 2
    ban = 4
    manage_channels = 16
    manage_guild = 32
    manage_messages = 8192
    manage_nicknames = 134217728
    manage_roles = 268435456
    moderate_members = 1099511627776
    administrator = 8


def requires_permission(bitmask: int):
    async def predicate(ctx: commands.Context) -> bool:
        if ctx.author.guild_permissions.administrator:
            return True
        perms = ctx.author.guild_permissions
        resolved = _resolve_permission(perms, bitmask)
        if not resolved:
            raise commands.MissingPermissions(
                [perm_name for perm_name, perm_bit in PermissionBitflags.__dict__.items()
                 if isinstance(perm_bit, int) and (bitmask & perm_bit) and not getattr(perms, perm_name, False)]
            )
        return True

    return commands.check(predicate)


def app_requires_permission(bitmask: int):
    async def predicate(interaction: discord.Interaction) -> bool:
        if not interaction.guild:
            return False
        if interaction.user.guild_permissions.administrator:
            return True
        perms = interaction.user.guild_permissions
        resolved = _resolve_permission(perms, bitmask)
        if not resolved:
            raise app_commands.MissingPermissions(
                [perm_name for perm_name, perm_bit in PermissionBitflags.__dict__.items()
                 if isinstance(perm_bit, int) and (bitmask & perm_bit) and not getattr(perms, perm_name, False)]
            )
        return True

    return app_commands.check(predicate)


def _resolve_permission(perms: discord.Permissions, bitmask: int) -> bool:
    if bitmask == PermissionBitflags.kick:
        return perms.kick_members
    if bitmask == PermissionBitflags.ban:
        return perms.ban_members
    if bitmask == PermissionBitflags.manage_channels:
        return perms.manage_channels
    if bitmask == PermissionBitflags.manage_guild:
        return perms.manage_guild
    if bitmask == PermissionBitflags.manage_messages:
        return perms.manage_messages
    if bitmask == PermissionBitflags.manage_nicknames:
        return perms.manage_nicknames
    if bitmask == PermissionBitflags.manage_roles:
        return perms.manage_roles
    if bitmask == PermissionBitflags.moderate_members:
        return perms.moderate_members
    if bitmask == PermissionBitflags.administrator:
        return perms.administrator
    return True
