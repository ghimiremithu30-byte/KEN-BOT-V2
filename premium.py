"""
Ken Bot V2 – Premium System Cog
Premium I, Premium II, Ken Premium, expiry, DM reminders, auto-remove.
"""

import time
import asyncio
import discord
from discord import app_commands
from discord.ext import commands
from discord.ext import tasks

import config
from database import db
from utils.embeds import success, error
from utils.helpers import humanise_seconds


class Premium(commands.Cog, name="Premium"):
    """👑 Premium subscription system."""

    def __init__(self, bot):
        self.bot = bot
        self.premium_check.start()

    def cog_unload(self):
        self.premium_check.cancel()

    # ── Expiry checker ────────────────────────────────────────────────────────

    @tasks.loop(minutes=30)
    async def premium_check(self):
        now = int(time.time())
        rows = await db.fetchall(
            "SELECT * FROM premium WHERE expires_at<=?", (now,)
        )
        for row in rows:
            # Remove premium
            await db.remove_premium(row["user_id"])
            user = self.bot.get_user(row["user_id"])
            if user:
                try:
                    embed = discord.Embed(
                        title="👑 Premium Expired",
                        description=f"Your **{config.PREMIUM_TIERS[row['tier']]['name']}** subscription has expired.\nRenew to keep your perks!",
                        colour=config.COLOUR_WARNING,
                    )
                    await user.send(embed=embed)
                except Exception:
                    pass

        # DM reminder 24h before expiry
        reminder_rows = await db.fetchall(
            "SELECT * FROM premium WHERE expires_at > ? AND expires_at <= ? AND reminded=0",
            (now, now + 86400),
        )
        for row in reminder_rows:
            user = self.bot.get_user(row["user_id"])
            if user:
                try:
                    embed = discord.Embed(
                        title="⚠️ Premium Expiring Soon",
                        description=f"Your **{config.PREMIUM_TIERS[row['tier']]['name']}** expires <t:{row['expires_at']}:R>!\nRenew to avoid losing your perks.",
                        colour=config.COLOUR_WARNING,
                    )
                    await user.send(embed=embed)
                except Exception:
                    pass
                await db.execute(
                    "UPDATE premium SET reminded=1 WHERE user_id=?", (row["user_id"],)
                )

    @premium_check.before_loop
    async def before_premium_check(self):
        await self.bot.wait_until_ready()

    # ── Owner Commands ────────────────────────────────────────────────────────

    @app_commands.command(name="grantpremium", description="[Owner] Grant premium to a user")
    @app_commands.describe(user="Target user", tier="1=Premium I, 2=Premium II, 3=Ken Premium", duration="Duration e.g. 30d")
    async def grantpremium(self, interaction: discord.Interaction, user: discord.User, tier: int, duration: str):
        if interaction.user.id not in config.OWNER_IDS:
            return await interaction.response.send_message(embed=error("Owner only command."), ephemeral=True)
        if tier not in config.PREMIUM_TIERS:
            return await interaction.response.send_message(embed=error("Tier must be 1, 2, or 3."), ephemeral=True)
        from utils.helpers import parse_duration
        secs = parse_duration(duration)
        if not secs:
            return await interaction.response.send_message(embed=error("Invalid duration."), ephemeral=True)
        expires = int(time.time()) + secs
        await db.set_premium(user.id, tier, expires, interaction.user.id)
        tier_info = config.PREMIUM_TIERS[tier]
        embed = success(
            f"Granted **{tier_info['name']}** to {user.mention} for **{duration}**.\nExpires <t:{expires}:R>.",
            "👑 Premium Granted"
        )
        await interaction.response.send_message(embed=embed)
        try:
            user_embed = discord.Embed(
                title=f"👑 {tier_info['name']} Activated!",
                description=f"You have been granted **{tier_info['name']}** premium!\n**Expires:** <t:{expires}:R>\n\n**Perks:** {', '.join(tier_info['perks'])}",
                colour=tier_info["colour"],
            )
            await user.send(embed=user_embed)
        except Exception:
            pass

    @app_commands.command(name="revokepremium", description="[Owner] Revoke a user's premium")
    async def revokepremium(self, interaction: discord.Interaction, user: discord.User):
        if interaction.user.id not in config.OWNER_IDS:
            return await interaction.response.send_message(embed=error("Owner only command."), ephemeral=True)
        await db.remove_premium(user.id)
        await interaction.response.send_message(embed=success(f"Revoked premium from {user.mention}."))

    @app_commands.command(name="extendpremium", description="[Owner] Extend a user's premium")
    async def extendpremium(self, interaction: discord.Interaction, user: discord.User, duration: str):
        if interaction.user.id not in config.OWNER_IDS:
            return await interaction.response.send_message(embed=error("Owner only command."), ephemeral=True)
        from utils.helpers import parse_duration
        secs = parse_duration(duration)
        if not secs:
            return await interaction.response.send_message(embed=error("Invalid duration."), ephemeral=True)
        row = await db.get_premium(user.id)
        if not row:
            return await interaction.response.send_message(embed=error("User has no premium."), ephemeral=True)
        new_expiry = row["expires_at"] + secs
        await db.execute("UPDATE premium SET expires_at=? WHERE user_id=?", (new_expiry, user.id))
        await interaction.response.send_message(embed=success(f"Extended {user.mention}'s premium. New expiry: <t:{new_expiry}:R>."))

    # ── User Commands ─────────────────────────────────────────────────────────

    @app_commands.command(name="premium", description="Check your premium status")
    async def premium_status(self, interaction: discord.Interaction, user: discord.User = None):
        target = user or interaction.user
        row = await db.get_premium(target.id)
        now = int(time.time())
        if not row or row["expires_at"] <= now:
            embed = discord.Embed(
                title="👑 Premium Status",
                description=f"{target.mention} does not have an active premium subscription.",
                colour=config.COLOUR_MONO,
            )
        else:
            tier_info = config.PREMIUM_TIERS.get(row["tier"], {})
            embed = discord.Embed(
                title=f"👑 {tier_info.get('name', 'Premium')}",
                description=f"Active until <t:{row['expires_at']}:R>",
                colour=tier_info.get("colour", config.COLOUR_PRIMARY),
            )
            embed.add_field(name="Tier", value=tier_info.get("name", "Unknown"), inline=True)
            embed.add_field(name="Perks", value=", ".join(tier_info.get("perks", [])) or "None", inline=False)
        embed.set_thumbnail(url=target.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="premiumlist", description="[Owner] List all active premium users")
    async def premiumlist(self, interaction: discord.Interaction):
        if interaction.user.id not in config.OWNER_IDS:
            return await interaction.response.send_message(embed=error("Owner only."), ephemeral=True)
        now = int(time.time())
        rows = await db.fetchall("SELECT * FROM premium WHERE expires_at > ? ORDER BY tier DESC", (now,))
        if not rows:
            return await interaction.response.send_message(embed=error("No active premium users."))
        embed = discord.Embed(title="👑 Active Premium Users", colour=config.COLOUR_PRIMARY)
        for row in rows[:20]:
            user = self.bot.get_user(row["user_id"])
            name = str(user) if user else str(row["user_id"])
            tier_name = config.PREMIUM_TIERS.get(row["tier"], {}).get("name", str(row["tier"]))
            embed.add_field(
                name=name,
                value=f"Tier: **{tier_name}** | Expires: <t:{row['expires_at']}:R>",
                inline=False,
            )
        await interaction.response.send_message(embed=embed)

    # ── Premium-only command example ─────────────────────────────────────────

    @app_commands.command(name="premiumperks", description="View your premium perks")
    async def premiumperks(self, interaction: discord.Interaction):
        row = await db.get_premium(interaction.user.id)
        now = int(time.time())
        if not row or row["expires_at"] <= now:
            embed = discord.Embed(
                title="👑 Premium Perks",
                description="You don't have an active premium subscription!\nContact an admin to get premium.",
                colour=config.COLOUR_MONO,
            )
            embed.add_field(name="🥉 Premium I", value="• Economy boost +10%\n• 2× daily reward", inline=True)
            embed.add_field(name="🥈 Premium II", value="• Economy boost +25%\n• 3× daily reward\n• 2× XP gain", inline=True)
            embed.add_field(name="🥇 Ken Premium", value="• Economy boost +50%\n• 5× daily reward\n• 3× XP gain\n• Custom role", inline=True)
        else:
            tier_info = config.PREMIUM_TIERS.get(row["tier"], {})
            embed = discord.Embed(
                title=f"👑 {tier_info.get('name', 'Premium')} Perks",
                colour=tier_info.get("colour", config.COLOUR_PRIMARY),
            )
            for perk in tier_info.get("perks", []):
                perk_display = perk.replace("_", " ").replace("economy boost", "Economy Boost").replace("daily", "Daily").replace("xp boost", "XP Boost").replace("x", "×")
                embed.add_field(name=f"✅ {perk_display}", value="Active", inline=True)
            embed.add_field(name="Expires", value=f"<t:{row['expires_at']}:R>", inline=False)
        await interaction.response.send_message(embed=embed)


async def setup(bot):
    await bot.add_cog(Premium(bot))
