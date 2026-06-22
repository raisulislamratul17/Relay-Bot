from __future__ import annotations

import re
from typing import Any, Dict, Optional

import discord

VARIABLE_PATTERN = re.compile(r"\{(\w+(?:\.\w+)*)\}")


class TemplateEngine:
    def __init__(self):
        self._global_vars: Dict[str, Any] = {}

    def add_global(self, key: str, value: Any):
        self._global_vars[key] = value

    def render(
        self,
        template: str,
        *,
        user: Optional[discord.User] = None,
        member: Optional[discord.Member] = None,
        moderator: Optional[discord.Member] = None,
        victim: Optional[discord.Member] = None,
        guild: Optional[discord.Guild] = None,
        reason: str = "",
        **extra,
    ) -> str:
        ctx = {
            **self._global_vars,
            "reason": reason,
            "guild": guild.name if guild else "Unknown Server",
            "guild.count": guild.member_count if guild else 0,
            "guild.id": guild.id if guild else 0,
        }

        if user:
            ctx["user"] = user.name
            ctx["user.mention"] = user.mention
            ctx["user.id"] = user.id
            ctx["user.tag"] = str(user)
            ctx["user.discriminator"] = user.discriminator
            ctx["user.avatar"] = user.display_avatar.url

        if member:
            ctx["member"] = member.display_name
            ctx["member.mention"] = member.mention
            ctx["member.id"] = member.id
            ctx["member.tag"] = str(member)
            ctx["member.avatar"] = member.display_avatar.url

        if moderator:
            ctx["moderator"] = moderator.display_name
            ctx["moderator.mention"] = moderator.mention
            ctx["moderator.id"] = moderator.id
            ctx["moderator.tag"] = str(moderator)

        if victim:
            ctx["victim"] = victim.display_name
            ctx["victim.mention"] = victim.mention
            ctx["victim.id"] = victim.id
            ctx["victim.tag"] = str(victim)

        ctx.update(extra)

        def replacer(m: re.Match) -> str:
            key = m.group(1)
            return str(ctx.get(key, m.group(0)))

        return VARIABLE_PATTERN.sub(replacer, template)


template_engine = TemplateEngine()
