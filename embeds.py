"""
Ken Bot V2 – Embed factory helpers
"""

import discord
from typing import Optional
import config


def success(description: str, title: str = "Success") -> discord.Embed:
    return discord.Embed(title=f"✅ {title}", description=description, colour=config.COLOUR_SUCCESS)


def error(description: str, title: str = "Error") -> discord.Embed:
    return discord.Embed(title=f"❌ {title}", description=description, colour=config.COLOUR_ERROR)


def warning(description: str, title: str = "Warning") -> discord.Embed:
    return discord.Embed(title=f"⚠️ {title}", description=description, colour=config.COLOUR_WARNING)


def info(description: str, title: str = "Info") -> discord.Embed:
    return discord.Embed(title=f"ℹ️ {title}", description=description, colour=config.COLOUR_INFO)


def mod_log(
    action: str,
    target: discord.Member,
    moderator: discord.Member,
    reason: str = "No reason provided",
    colour: int = config.COLOUR_WARNING,
    **extra_fields,
) -> discord.Embed:
    import time
    embed = discord.Embed(title=f"🛡️ {action}", colour=colour)
    embed.add_field(name="Target", value=f"{target.mention} (`{target.id}`)", inline=True)
    embed.add_field(name="Moderator", value=f"{moderator.mention} (`{moderator.id}`)", inline=True)
    embed.add_field(name="Reason", value=reason, inline=False)
    for k, v in extra_fields.items():
        embed.add_field(name=k, value=str(v), inline=True)
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.timestamp = discord.utils.utcnow()
    return embed


def economy(title: str, description: str) -> discord.Embed:
    return discord.Embed(title=title, description=description, colour=config.COLOUR_ECONOMY)


def level_up(user: discord.Member, level: int) -> discord.Embed:
    embed = discord.Embed(
        title="🎉 Level Up!",
        description=f"{user.mention} reached **Level {level}**! Keep it up!",
        colour=config.COLOUR_LEVEL,
    )
    embed.set_thumbnail(url=user.display_avatar.url)
    return embed


def paginate_list(
    items: list[str],
    title: str,
    colour: int = config.COLOUR_PRIMARY,
    per_page: int = 10,
    page: int = 0,
) -> tuple[discord.Embed, int]:
    total_pages = max(1, -(-len(items) // per_page))
    page = max(0, min(page, total_pages - 1))
    chunk = items[page * per_page : (page + 1) * per_page]
    embed = discord.Embed(
        title=title,
        description="\n".join(chunk) or "*Nothing here.*",
        colour=colour,
    )
    embed.set_footer(text=f"Page {page + 1}/{total_pages} · {len(items)} total")
    return embed, total_pages
