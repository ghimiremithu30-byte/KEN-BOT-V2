"""
Ken Bot V2 – Applications Cog
Staff/Helper application panel + review commands
"""

import discord
from discord import app_commands
from discord.ext import commands

import config
from database import db
from utils.embeds import success, error
from views.selects import ApplicationTypeSelect
from views.modals import ApplicationControlView


class Applications(commands.Cog, name="Applications"):
    """📝 Staff application system."""

    def __init__(self, bot):
        self.bot = bot
        bot.add_view(ApplicationTypeSelect())

    @app_commands.command(name="applicationpanel", description="Send the application panel")
    @app_commands.default_permissions(administrator=True)
    async def applicationpanel(self, interaction: discord.Interaction, channel: discord.TextChannel = None):
        ch = channel or interaction.channel
        embed = discord.Embed(
            title="📝 Staff Applications",
            description=(
                "Interested in joining our team? Apply below!\n\n"
                "👮 **Staff** — Full moderator role\n"
                "🙋 **Helper** — Trial support role"
            ),
            colour=config.COLOUR_INFO,
        )
        await ch.send(embed=embed, view=ApplicationTypeSelect())
        await interaction.response.send_message(embed=success(f"Application panel sent to {ch.mention}."), ephemeral=True)

    @app_commands.command(name="appsetup", description="Configure the application system")
    @app_commands.default_permissions(administrator=True)
    async def appsetup(self, interaction: discord.Interaction,
                       log_channel: discord.TextChannel,
                       staff_role: discord.Role = None):
        await db.execute(
            """INSERT INTO application_config (guild_id, log_channel, staff_role)
               VALUES (?,?,?)
               ON CONFLICT(guild_id) DO UPDATE SET log_channel=excluded.log_channel, staff_role=excluded.staff_role""",
            (interaction.guild_id, log_channel.id, staff_role.id if staff_role else None),
        )
        await interaction.response.send_message(
            embed=success(f"Application log set to {log_channel.mention}.")
        )

    @app_commands.command(name="applications", description="List pending applications")
    @app_commands.default_permissions(manage_guild=True)
    async def list_applications(self, interaction: discord.Interaction):
        rows = await db.fetchall(
            "SELECT * FROM applications WHERE guild_id=? AND status='pending' ORDER BY created_at DESC",
            (interaction.guild_id,),
        )
        if not rows:
            return await interaction.response.send_message(embed=success("No pending applications."))
        embed = discord.Embed(title="📝 Pending Applications", colour=config.COLOUR_INFO)
        for row in rows[:10]:
            member = interaction.guild.get_member(row["user_id"])
            embed.add_field(
                name=f"#{row['id']} — {row['app_type'].capitalize()}",
                value=f"From: {member.mention if member else str(row['user_id'])}\n<t:{row['created_at']}:R>",
                inline=False,
            )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="accept", description="Accept an application by ID")
    @app_commands.default_permissions(manage_guild=True)
    async def accept_app(self, interaction: discord.Interaction, app_id: int, reason: str = "Accepted"):
        row = await db.fetchone("SELECT * FROM applications WHERE id=? AND guild_id=?", (app_id, interaction.guild_id))
        if not row:
            return await interaction.response.send_message(embed=error("Application not found."), ephemeral=True)
        await db.execute(
            "UPDATE applications SET status='accepted', reviewed_by=? WHERE id=?",
            (interaction.user.id, app_id),
        )
        member = interaction.guild.get_member(row["user_id"])
        if member:
            try:
                await member.send(f"✅ Your **{row['app_type']}** application has been **accepted**! Reason: {reason}")
            except Exception:
                pass
        await interaction.response.send_message(embed=success(f"Application #{app_id} accepted."))

    @app_commands.command(name="reject", description="Reject an application by ID")
    @app_commands.default_permissions(manage_guild=True)
    async def reject_app(self, interaction: discord.Interaction, app_id: int, reason: str = "Rejected"):
        row = await db.fetchone("SELECT * FROM applications WHERE id=? AND guild_id=?", (app_id, interaction.guild_id))
        if not row:
            return await interaction.response.send_message(embed=error("Application not found."), ephemeral=True)
        await db.execute(
            "UPDATE applications SET status='rejected', reviewed_by=? WHERE id=?",
            (interaction.user.id, app_id),
        )
        member = interaction.guild.get_member(row["user_id"])
        if member:
            try:
                await member.send(f"❌ Your **{row['app_type']}** application has been **rejected**. Reason: {reason}")
            except Exception:
                pass
        await interaction.response.send_message(embed=success(f"Application #{app_id} rejected."))


async def setup(bot):
    await bot.add_cog(Applications(bot))
