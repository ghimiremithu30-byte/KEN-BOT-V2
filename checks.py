"""
Ken Bot V2 – Custom permission checks for slash and prefix commands
"""

import functools
from typing import Callable

import discord
from discord import app_commands
from discord.ext import commands

from database import db
import config


# ── Prefix-command decorators ─────────────────────────────────────────────────

def is_owner():
    async def predicate(ctx: commands.Context) -> bool:
        return ctx.author.id in config.OWNER_IDS
    return commands.check(predicate)


def has_mod_perms():
    """Require manage_messages or higher."""
    async def predicate(ctx: commands.Context) -> bool:
        if isinstance(ctx.author, discord.Member):
            p = ctx.author.guild_permissions
            return p.manage_messages or p.kick_members or p.ban_members or p.administrator
        return False
    return commands.check(predicate)


def has_admin():
    async def predicate(ctx: commands.Context) -> bool:
        if isinstance(ctx.author, discord.Member):
            return ctx.author.guild_permissions.administrator
        return False
    return commands.check(predicate)


def not_blacklisted():
    async def predicate(ctx: commands.Context) -> bool:
        import json
        if not ctx.guild:
            return True
        row = await db.fetchone(
            "SELECT blacklisted_users FROM guild_config WHERE guild_id=?", (ctx.guild.id,)
        )
        if not row:
            return True
        bl = json.loads(row["blacklisted_users"] or "[]")
        if ctx.author.id in bl:
            await ctx.reply("🚫 You are blacklisted from using bot commands in this server.")
            return False
        return True
    return commands.check(predicate)


def premium_required(tier: int = 1):
    """Require user to have at least `tier` premium."""
    async def predicate(ctx: commands.Context) -> bool:
        import time
        row = await db.get_premium(ctx.author.id)
        if row and row["tier"] >= tier and row["expires_at"] > int(time.time()):
            return True
        raise commands.CheckFailure(
            f"This command requires **{config.PREMIUM_TIERS[tier]['name']}** or higher."
        )
    return commands.check(predicate)


# ── Slash-command checks ──────────────────────────────────────────────────────

def slash_is_owner():
    async def predicate(interaction: discord.Interaction) -> bool:
        return interaction.user.id in config.OWNER_IDS
    return app_commands.check(predicate)


def slash_has_mod():
    async def predicate(interaction: discord.Interaction) -> bool:
        if isinstance(interaction.user, discord.Member):
            p = interaction.user.guild_permissions
            return p.manage_messages or p.kick_members or p.ban_members or p.administrator
        return False
    return app_commands.check(predicate)


def slash_has_admin():
    async def predicate(interaction: discord.Interaction) -> bool:
        if isinstance(interaction.user, discord.Member):
            return interaction.user.guild_permissions.administrator
        return False
    return app_commands.check(predicate)


def slash_premium(tier: int = 1):
    async def predicate(interaction: discord.Interaction) -> bool:
        import time
        row = await db.get_premium(interaction.user.id)
        if row and row["tier"] >= tier and row["expires_at"] > int(time.time()):
            return True
        raise app_commands.CheckFailure(
            f"This command requires **{config.PREMIUM_TIERS[tier]['name']}** or higher."
        )
    return app_commands.check(predicate)
