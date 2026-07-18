"""
Ken Bot V2 – Welcome / Goodbye / Auto-Role / Verification Cog
"""

import discord
from discord import app_commands
from discord.ext import commands

import config
from database import db
from utils.embeds import success, error


class Welcome(commands.Cog, name="Welcome"):
    """👋 Welcome, goodbye, auto-role, and verification."""

    def __init__(self, bot):
        self.bot = bot

    # ── Member join ───────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        row = await db.get_guild(member.guild.id)

        # Auto role
        if row["auto_role"]:
            role = member.guild.get_role(row["auto_role"])
            if role:
                try:
                    await member.add_roles(role, reason="Auto-role on join")
                except Exception:
                    pass

        # Welcome message
        if row["welcome_channel"]:
            ch = member.guild.get_channel(row["welcome_channel"])
            if ch:
                msg = (row["welcome_message"] or
                       "Welcome to **{guild}**, {user}! 🎉\nYou are member #{count}.")
                msg = (msg.replace("{user}", member.mention)
                          .replace("{guild}", member.guild.name)
                          .replace("{count}", str(member.guild.member_count))
                          .replace("{username}", member.name))
                embed = discord.Embed(
                    description=msg,
                    colour=config.COLOUR_SUCCESS,
                )
                embed.set_author(name=str(member), icon_url=member.display_avatar.url)
                embed.set_thumbnail(url=member.display_avatar.url)
                embed.set_footer(text=f"{member.guild.name} • Member #{member.guild.member_count}")
                try:
                    await ch.send(embed=embed)
                except Exception:
                    pass

        # Invite tracker
        if config.INVITE_TRACKER_ENABLED:
            try:
                guild_invites = await member.guild.invites()
                for inv in guild_invites:
                    stored = await db.fetchone(
                        "SELECT uses FROM invites WHERE guild_id=? AND code=?",
                        (member.guild.id, inv.code),
                    )
                    stored_uses = stored["uses"] if stored else 0
                    if inv.uses > stored_uses:
                        await db.execute(
                            """INSERT INTO invites (guild_id, user_id, code, uses, invitee_count)
                               VALUES (?,?,?,?,1)
                               ON CONFLICT(guild_id, user_id) DO UPDATE SET uses=excluded.uses, invitee_count=invitee_count+1""",
                            (member.guild.id, inv.inviter.id if inv.inviter else 0, inv.code, inv.uses),
                        )
                        break
            except Exception:
                pass

    # ── Member leave ──────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        row = await db.get_guild(member.guild.id)
        if row["goodbye_channel"]:
            ch = member.guild.get_channel(row["goodbye_channel"])
            if ch:
                msg = (row["goodbye_message"] or
                       "**{user}** has left the server. Goodbye! 👋")
                msg = (msg.replace("{user}", str(member))
                          .replace("{guild}", member.guild.name)
                          .replace("{count}", str(member.guild.member_count)))
                embed = discord.Embed(description=msg, colour=config.COLOUR_ERROR)
                embed.set_author(name=str(member), icon_url=member.display_avatar.url)
                try:
                    await ch.send(embed=embed)
                except Exception:
                    pass

    # ── Configuration ─────────────────────────────────────────────────────────

    @app_commands.command(name="setwelcome", description="Configure the welcome channel and message")
    @app_commands.default_permissions(administrator=True)
    async def setwelcome(self, interaction: discord.Interaction,
                         channel: discord.TextChannel,
                         message: str = None):
        await db.get_guild(interaction.guild_id)
        await db.set_guild(interaction.guild_id,
                           welcome_channel=channel.id,
                           welcome_message=message)
        embed = success(f"Welcome channel set to {channel.mention}.")
        if message:
            embed.add_field(name="Custom Message", value=message)
        embed.add_field(name="Placeholders",
                        value="`{user}` `{guild}` `{count}` `{username}`", inline=False)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="setgoodbye", description="Configure the goodbye channel and message")
    @app_commands.default_permissions(administrator=True)
    async def setgoodbye(self, interaction: discord.Interaction,
                         channel: discord.TextChannel,
                         message: str = None):
        await db.get_guild(interaction.guild_id)
        await db.set_guild(interaction.guild_id,
                           goodbye_channel=channel.id,
                           goodbye_message=message)
        await interaction.response.send_message(embed=success(f"Goodbye channel set to {channel.mention}."))

    @app_commands.command(name="setautorole", description="Set the auto-role for new members")
    @app_commands.default_permissions(administrator=True)
    async def setautorole(self, interaction: discord.Interaction, role: discord.Role = None):
        await db.get_guild(interaction.guild_id)
        await db.set_guild(interaction.guild_id, auto_role=role.id if role else None)
        if role:
            await interaction.response.send_message(embed=success(f"Auto-role set to {role.mention}."))
        else:
            await interaction.response.send_message(embed=success("Auto-role removed."))

    # ── Verification ──────────────────────────────────────────────────────────

    @app_commands.command(name="verification", description="Send a verification button panel")
    @app_commands.default_permissions(administrator=True)
    async def verification(self, interaction: discord.Interaction,
                           channel: discord.TextChannel,
                           role: discord.Role,
                           message: str = "Click the button below to verify and gain access!"):
        embed = discord.Embed(
            title="✅ Verification",
            description=message,
            colour=config.COLOUR_SUCCESS,
        )
        view = VerificationView(role.id)
        await channel.send(embed=embed, view=view)
        await interaction.response.send_message(
            embed=success(f"Verification panel sent to {channel.mention} — grants {role.mention}."),
            ephemeral=True,
        )

    # ── Invite tracker commands ───────────────────────────────────────────────

    @app_commands.command(name="invites", description="Check invite count for a member")
    async def invites(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        row = await db.fetchone(
            "SELECT invitee_count FROM invites WHERE guild_id=? AND user_id=?",
            (interaction.guild_id, target.id),
        )
        count = row["invitee_count"] if row else 0
        await interaction.response.send_message(
            embed=success(f"{target.mention} has invited **{count}** member(s).")
        )

    @app_commands.command(name="inviteleaderboard", description="Top inviters in this server")
    async def inviteleaderboard(self, interaction: discord.Interaction):
        rows = await db.fetchall(
            "SELECT user_id, invitee_count FROM invites WHERE guild_id=? ORDER BY invitee_count DESC LIMIT 10",
            (interaction.guild_id,),
        )
        embed = discord.Embed(title="📨 Invite Leaderboard", colour=config.COLOUR_PRIMARY)
        for i, row in enumerate(rows, 1):
            member = interaction.guild.get_member(row["user_id"])
            name = member.display_name if member else str(row["user_id"])
            embed.add_field(name=f"#{i} {name}", value=f"{row['invitee_count']} invites", inline=False)
        await interaction.response.send_message(embed=embed)


class VerificationView(discord.ui.View):
    def __init__(self, role_id: int):
        super().__init__(timeout=None)
        self.role_id = role_id

    @discord.ui.button(label="Verify", style=discord.ButtonStyle.success, emoji="✅",
                       custom_id="verify_btn")
    async def verify(self, interaction: discord.Interaction, button: discord.ui.Button):
        role = interaction.guild.get_role(self.role_id)
        if not role:
            return await interaction.response.send_message("Verification role not found.", ephemeral=True)
        if role in interaction.user.roles:
            return await interaction.response.send_message("You are already verified!", ephemeral=True)
        await interaction.user.add_roles(role, reason="Verification")
        await interaction.response.send_message("✅ You have been verified!", ephemeral=True)


async def setup(bot):
    await bot.add_cog(Welcome(bot))
