"""
Ken Bot V2 – Leveling Cog
XP system, rank card, leaderboard, level roles, level-up messages, XP boost roles.
"""

import random
import time
import json

import discord
from discord import app_commands
from discord.ext import commands

import config
from database import db
from utils.embeds import success, error, level_up
from utils.helpers import xp_for_level, level_from_xp, progress_bar


class Leveling(commands.Cog, name="Leveling"):
    """📈 XP and leveling system."""

    def __init__(self, bot):
        self.bot = bot
        self._xp_cooldown: dict = {}  # {(guild_id, user_id): last_xp_time}

    # ── XP Grant ──────────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        cfg = await db.fetchone("SELECT * FROM level_config WHERE guild_id=?", (message.guild.id,))
        if cfg and not cfg["enabled"]:
            return

        key = (message.guild.id, message.author.id)
        now = time.time()
        if now - self._xp_cooldown.get(key, 0) < config.XP_COOLDOWN:
            return
        self._xp_cooldown[key] = now

        # Check XP boost roles
        xp_mult = 1.0
        if cfg:
            boost_roles = json.loads(cfg["xp_boost_roles"] or "[]")
            for role in message.author.roles:
                if role.id in boost_roles:
                    xp_mult = 2.0
                    break
        # Premium xp boost
        prem = await db.get_premium(message.author.id)
        if prem:
            tier_perks = config.PREMIUM_TIERS.get(prem["tier"], {}).get("perks", [])
            if "xp_boost_3x" in tier_perks:
                xp_mult = 3.0
            elif "xp_boost_2x" in tier_perks and xp_mult < 2.0:
                xp_mult = 2.0

        xp_gain = int(random.randint(config.XP_PER_MESSAGE_MIN, config.XP_PER_MESSAGE_MAX) * xp_mult)
        row = await db.get_level(message.guild.id, message.author.id)
        old_level = row["level"]
        new_xp = row["xp"] + xp_gain

        # Recalculate level
        new_level = old_level
        xp_left = new_xp
        while xp_left >= xp_for_level(new_level + 1):
            xp_left -= xp_for_level(new_level + 1)
            new_level += 1

        await db.execute(
            "UPDATE levels SET xp=?, level=?, last_xp=? WHERE guild_id=? AND user_id=?",
            (new_xp, new_level, int(now), message.guild.id, message.author.id),
        )

        # Level up!
        if new_level > old_level:
            await self._handle_level_up(message, new_level, cfg)

    async def _handle_level_up(self, message: discord.Message, level: int, cfg):
        # Level roles
        role_row = await db.fetchone(
            "SELECT role_id FROM level_roles WHERE guild_id=? AND level<=? ORDER BY level DESC LIMIT 1",
            (message.guild.id, level),
        )
        if role_row:
            role = message.guild.get_role(role_row["role_id"])
            if role and role not in message.author.roles:
                try:
                    await message.author.add_roles(role, reason=f"Level {level} reward")
                except Exception:
                    pass

        # Level up message
        if cfg and cfg["channel_id"]:
            ch = message.guild.get_channel(cfg["channel_id"])
        else:
            ch = message.channel

        template = (cfg["message"] if cfg else None) or "GG {user}, you reached level **{level}**! 🎉"
        msg_text = template.replace("{user}", message.author.mention).replace("{level}", str(level))

        try:
            await ch.send(embed=level_up(message.author, level), content=msg_text)
        except Exception:
            pass

    # ── Rank Card ─────────────────────────────────────────────────────────────

    @app_commands.command(name="rank", description="View your or another member's rank")
    async def rank(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        row = await db.get_level(interaction.guild_id, target.id)
        level = row["level"]
        xp = row["xp"]
        # Calculate xp within current level
        xp_in_level = xp
        for lv in range(level):
            xp_in_level -= xp_for_level(lv + 1)
        needed = xp_for_level(level + 1)

        # Rank position
        all_rows = await db.fetchall(
            "SELECT user_id, xp FROM levels WHERE guild_id=? ORDER BY xp DESC", (interaction.guild_id,)
        )
        rank_pos = next((i + 1 for i, r in enumerate(all_rows) if r["user_id"] == target.id), "?")

        embed = discord.Embed(title=f"📊 {target.display_name}'s Rank", colour=config.COLOUR_LEVEL)
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="Level", value=f"**{level}**", inline=True)
        embed.add_field(name="Rank", value=f"**#{rank_pos}**", inline=True)
        embed.add_field(name="Total XP", value=f"**{xp:,}**", inline=True)
        embed.add_field(
            name="Progress",
            value=f"`{progress_bar(xp_in_level, needed)}`\n{xp_in_level:,}/{needed:,} XP",
            inline=False,
        )
        await interaction.response.send_message(embed=embed)

    @commands.command(name="rank", aliases=["level", "lvl"])
    async def rank_prefix(self, ctx, member: discord.Member = None):
        target = member or ctx.author
        row = await db.get_level(ctx.guild.id, target.id)
        embed = discord.Embed(title=f"📊 {target.display_name}", colour=config.COLOUR_LEVEL)
        embed.add_field(name="Level", value=str(row["level"]))
        embed.add_field(name="XP", value=f"{row['xp']:,}")
        await ctx.send(embed=embed)

    # ── Leaderboard ───────────────────────────────────────────────────────────

    @app_commands.command(name="levelboard", description="View the XP leaderboard")
    async def levelboard(self, interaction: discord.Interaction):
        rows = await db.fetchall(
            "SELECT user_id, xp, level FROM levels WHERE guild_id=? ORDER BY xp DESC LIMIT 10",
            (interaction.guild_id,),
        )
        embed = discord.Embed(title="🏆 XP Leaderboard", colour=config.COLOUR_LEVEL)
        medals = ["🥇", "🥈", "🥉"]
        for i, row in enumerate(rows):
            member = interaction.guild.get_member(row["user_id"])
            name = member.display_name if member else f"User {row['user_id']}"
            prefix = medals[i] if i < 3 else f"`#{i+1}`"
            embed.add_field(
                name=f"{prefix} {name}",
                value=f"Level {row['level']} — {row['xp']:,} XP",
                inline=False,
            )
        await interaction.response.send_message(embed=embed)

    # ── Level Config ──────────────────────────────────────────────────────────

    @app_commands.command(name="levelsetup", description="Configure the leveling system")
    @app_commands.default_permissions(administrator=True)
    async def levelsetup(self, interaction: discord.Interaction,
                         enabled: bool = True,
                         channel: discord.TextChannel = None,
                         message: str = None):
        await db.execute(
            """INSERT INTO level_config (guild_id, enabled, channel_id, message)
               VALUES (?,?,?,?)
               ON CONFLICT(guild_id) DO UPDATE SET
               enabled=excluded.enabled, channel_id=excluded.channel_id,
               message=COALESCE(excluded.message, message)""",
            (interaction.guild_id, 1 if enabled else 0,
             channel.id if channel else None, message),
        )
        embed = success(f"Leveling {'enabled' if enabled else 'disabled'}.")
        if channel:
            embed.add_field(name="Level-up Channel", value=channel.mention)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="levelrole", description="Set a role reward for a level")
    @app_commands.default_permissions(administrator=True)
    async def levelrole(self, interaction: discord.Interaction, level: int, role: discord.Role = None):
        if role:
            await db.execute(
                "INSERT OR REPLACE INTO level_roles (guild_id, level, role_id) VALUES (?,?,?)",
                (interaction.guild_id, level, role.id),
            )
            await interaction.response.send_message(
                embed=success(f"Set {role.mention} as reward for reaching level **{level}**.")
            )
        else:
            await db.execute(
                "DELETE FROM level_roles WHERE guild_id=? AND level=?", (interaction.guild_id, level)
            )
            await interaction.response.send_message(embed=success(f"Removed level **{level}** role reward."))

    @app_commands.command(name="xpboost", description="Toggle an XP boost role")
    @app_commands.default_permissions(administrator=True)
    async def xpboost(self, interaction: discord.Interaction, role: discord.Role, action: str = "add"):
        cfg = await db.fetchone("SELECT xp_boost_roles FROM level_config WHERE guild_id=?", (interaction.guild_id,))
        boosts = json.loads(cfg["xp_boost_roles"] if cfg else "[]")
        if action.lower() == "add" and role.id not in boosts:
            boosts.append(role.id)
            msg = f"Added {role.mention} as an XP boost role."
        else:
            boosts = [r for r in boosts if r != role.id]
            msg = f"Removed {role.mention} from XP boost roles."
        await db.execute(
            "UPDATE level_config SET xp_boost_roles=? WHERE guild_id=?",
            (json.dumps(boosts), interaction.guild_id),
        )
        await interaction.response.send_message(embed=success(msg))

    # ── Admin XP ──────────────────────────────────────────────────────────────

    @app_commands.command(name="setxp", description="[Admin] Set a member's XP")
    @app_commands.default_permissions(administrator=True)
    async def setxp(self, interaction: discord.Interaction, member: discord.Member, xp: int):
        await db.get_level(interaction.guild_id, member.id)
        new_level = level_from_xp(xp)
        await db.execute(
            "UPDATE levels SET xp=?, level=? WHERE guild_id=? AND user_id=?",
            (xp, new_level, interaction.guild_id, member.id),
        )
        await interaction.response.send_message(
            embed=success(f"Set {member.mention}'s XP to **{xp:,}** (Level {new_level}).")
        )

    @app_commands.command(name="resetxp", description="[Admin] Reset a member's XP")
    @app_commands.default_permissions(administrator=True)
    async def resetxp(self, interaction: discord.Interaction, member: discord.Member):
        await db.execute(
            "UPDATE levels SET xp=0, level=0 WHERE guild_id=? AND user_id=?",
            (interaction.guild_id, member.id),
        )
        await interaction.response.send_message(embed=success(f"Reset {member.mention}'s XP."))


async def setup(bot):
    await bot.add_cog(Leveling(bot))
