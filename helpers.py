"""
Ken Bot V2 – General helper utilities
"""

import re
import time
import json
import math
import humanize
import datetime
from typing import Optional, Union

import discord
from discord.ext import commands

import config


# ── Time ──────────────────────────────────────────────────────────────────────

def humanise_seconds(seconds: float) -> str:
    """Return a human-readable duration string from seconds."""
    return humanize.precisedelta(datetime.timedelta(seconds=int(seconds)), minimum_unit="seconds")


def parse_duration(text: str) -> Optional[int]:
    """Parse '1d2h30m10s' → total seconds.  Returns None if unparsable."""
    pattern = re.compile(r"(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", re.I)
    m = pattern.fullmatch(text.strip())
    if not m or not any(m.groups()):
        return None
    d, h, mn, s = (int(v) if v else 0 for v in m.groups())
    return d * 86400 + h * 3600 + mn * 60 + s


def utcnow() -> int:
    """Current UTC epoch (seconds)."""
    return int(time.time())


def timestamp(epoch: int, style: str = "R") -> str:
    """Return a Discord timestamp markdown string."""
    return f"<t:{epoch}:{style}>"


# ── Discord helpers ────────────────────────────────────────────────────────────

def get_color_from_member(member: discord.Member) -> int:
    """Return the member's top coloured-role colour or a default."""
    for role in reversed(member.roles):
        if role.colour.value:
            return role.colour.value
    return config.COLOUR_PRIMARY


def staff_check(member: discord.Member) -> bool:
    """Return True if member has any moderation-related permission."""
    return (
        member.guild_permissions.manage_messages
        or member.guild_permissions.kick_members
        or member.guild_permissions.ban_members
        or member.guild_permissions.administrator
    )


def role_hierarchy_check(ctx_or_member: Union[commands.Context, discord.Member], target: discord.Member) -> bool:
    """Return True if the actor can act on the target (role hierarchy)."""
    if isinstance(ctx_or_member, commands.Context):
        actor = ctx_or_member.author
        guild = ctx_or_member.guild
    else:
        actor = ctx_or_member
        guild = actor.guild
    if actor.id == guild.owner_id:
        return True
    if target.id == guild.owner_id:
        return False
    return actor.top_role > target.top_role


# ── Text ──────────────────────────────────────────────────────────────────────

def shorten(text: str, limit: int = 1024) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def chunks(lst: list, n: int):
    """Yield successive n-sized chunks from lst."""
    for i in range(0, len(lst), n):
        yield lst[i : i + n]


def ordinal(n: int) -> str:
    if 11 <= (n % 100) <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


# ── Economy ───────────────────────────────────────────────────────────────────

def format_money(amount: int) -> str:
    return f"💰 **{amount:,}** coins"


def xp_for_level(level: int) -> int:
    """XP needed to reach the next level from `level`."""
    return int(config.LEVEL_FORMULA_BASE * (level ** 1.5))


def level_from_xp(xp: int) -> int:
    level = 0
    while xp >= xp_for_level(level + 1):
        xp -= xp_for_level(level + 1)
        level += 1
    return level


def progress_bar(current: int, total: int, length: int = 10) -> str:
    if total == 0:
        return "▓" * length
    filled = int(length * current / total)
    bar = "█" * filled + "░" * (length - filled)
    return f"[{bar}] {current}/{total}"


# ── JSON list helpers (stored as TEXT in SQLite) ──────────────────────────────

def json_list_add(json_str: str, value) -> str:
    lst = json.loads(json_str or "[]")
    if value not in lst:
        lst.append(value)
    return json.dumps(lst)


def json_list_remove(json_str: str, value) -> str:
    lst = json.loads(json_str or "[]")
    if value in lst:
        lst.remove(value)
    return json.dumps(lst)


def json_list_contains(json_str: str, value) -> bool:
    lst = json.loads(json_str or "[]")
    return value in lst
