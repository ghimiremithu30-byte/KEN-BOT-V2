"""
Ken Bot V2 – Ticket System Cog
ticket panel, rename, add/remove user, ticket config
"""

import discord
from discord import app_commands
from discord.ext import commands

import config
from database import db
from utils.embeds import success, error
from views.selects import TicketTypeSelect


class Tickets(commands.Cog, name="Tickets"):
    """🎫 Ticket management system."""

    def __init__(self, bot):
        self.bot = bot
        # Re-register persistent views on startup
        bot.add_view(TicketTypeSelect())
        from views.buttons import TicketControlView
        bot.add_view(TicketControlView())

    # ── Panel ─────────────────────────────────────────────────────────────────

    @app_commands.command(name="ticketpanel", description="Send the ticket creation panel")
    @app_commands.default_permissions(administrator=True)
    async def ticketpanel(self, interaction: discord.Interaction, channel: discord.TextChannel = None):
        ch = channel or interaction.channel
        embed = discord.Embed(
            title="🎫 Support Centre",
            description=(
                "Need help? Open a ticket by selecting a category below.\n\n"
                "🎫 **Support** — General questions & help\n"
                "🚨 **Report** — Report a user or issue\n"
                "🤝 **Partnership** — Partnership enquiries\n"
                "💳 **Billing** — Payment & billing issues"
            ),
            colour=config.COLOUR_PRIMARY,
        )
        embed.set_footer(text=interaction.guild.name, icon_url=interaction.guild.icon.url if interaction.guild.icon else None)
        await ch.send(embed=embed, view=TicketTypeSelect())
        await interaction.response.send_message(embed=success(f"Ticket panel sent to {ch.mention}."), ephemeral=True)

    # ── Config ────────────────────────────────────────────────────────────────

    @app_commands.command(name="ticketsetup", description="Configure the ticket system")
    @app_commands.default_permissions(administrator=True)
    async def ticketsetup(self, interaction: discord.Interaction,
                          support_role: discord.Role = None,
                          log_channel: discord.TextChannel = None):
        await db.execute(
            """INSERT INTO ticket_config (guild_id, support_role, log_channel)
               VALUES (?,?,?)
               ON CONFLICT(guild_id) DO UPDATE SET
               support_role=excluded.support_role, log_channel=excluded.log_channel""",
            (interaction.guild_id,
             support_role.id if support_role else None,
             log_channel.id if log_channel else None),
        )
        embed = success("Ticket system configured! ✅")
        if support_role:
            embed.add_field(name="Support Role", value=support_role.mention)
        if log_channel:
            embed.add_field(name="Log Channel", value=log_channel.mention)
        await interaction.response.send_message(embed=embed)

    # ── Rename ────────────────────────────────────────────────────────────────

    @app_commands.command(name="ticketrename", description="Rename the current ticket channel")
    @app_commands.default_permissions(manage_channels=True)
    async def ticketrename(self, interaction: discord.Interaction, name: str):
        row = await db.fetchone(
            "SELECT * FROM tickets WHERE channel_id=? AND status='open'", (interaction.channel_id,)
        )
        if not row:
            return await interaction.response.send_message(embed=error("This is not an active ticket channel."), ephemeral=True)
        await interaction.channel.edit(name=name)
        await interaction.response.send_message(embed=success(f"Ticket renamed to **{name}**."))

    # ── Add / Remove user ─────────────────────────────────────────────────────

    @app_commands.command(name="ticketadd", description="Add a user to the current ticket")
    @app_commands.default_permissions(manage_channels=True)
    async def ticketadd(self, interaction: discord.Interaction, member: discord.Member):
        row = await db.fetchone(
            "SELECT * FROM tickets WHERE channel_id=?", (interaction.channel_id,)
        )
        if not row:
            return await interaction.response.send_message(embed=error("Not a ticket channel."), ephemeral=True)
        await interaction.channel.set_permissions(member, view_channel=True, send_messages=True)
        await interaction.response.send_message(embed=success(f"Added {member.mention} to the ticket."))

    @app_commands.command(name="ticketremove", description="Remove a user from the current ticket")
    @app_commands.default_permissions(manage_channels=True)
    async def ticketremove(self, interaction: discord.Interaction, member: discord.Member):
        row = await db.fetchone(
            "SELECT * FROM tickets WHERE channel_id=?", (interaction.channel_id,)
        )
        if not row:
            return await interaction.response.send_message(embed=error("Not a ticket channel."), ephemeral=True)
        await interaction.channel.set_permissions(member, overwrite=None)
        await interaction.response.send_message(embed=success(f"Removed {member.mention} from the ticket."))

    # ── List tickets ──────────────────────────────────────────────────────────

    @app_commands.command(name="tickets", description="List open tickets in this server")
    @app_commands.default_permissions(manage_channels=True)
    async def list_tickets(self, interaction: discord.Interaction):
        rows = await db.fetchall(
            "SELECT * FROM tickets WHERE guild_id=? AND status='open' ORDER BY ticket_number ASC",
            (interaction.guild_id,),
        )
        if not rows:
            return await interaction.response.send_message(embed=error("No open tickets."))
        embed = discord.Embed(title="🎫 Open Tickets", colour=config.COLOUR_PRIMARY)
        for row in rows[:20]:
            ch = interaction.guild.get_channel(row["channel_id"])
            user = interaction.guild.get_member(row["user_id"])
            embed.add_field(
                name=f"#{row['ticket_number']:04d} — {row['ticket_type'].capitalize()}",
                value=f"Channel: {ch.mention if ch else 'deleted'}\nOpened by: {user.mention if user else str(row['user_id'])}",
                inline=False,
            )
        embed.set_footer(text=f"Total open: {len(rows)}")
        await interaction.response.send_message(embed=embed)

    # ── Category setup ────────────────────────────────────────────────────────

    @app_commands.command(name="ticketcategory", description="Set the category for new ticket channels")
    @app_commands.default_permissions(administrator=True)
    async def ticketcategory(self, interaction: discord.Interaction, category: discord.CategoryChannel):
        await db.execute(
            "INSERT INTO ticket_config (guild_id, category_id) VALUES (?,?) ON CONFLICT(guild_id) DO UPDATE SET category_id=excluded.category_id",
            (interaction.guild_id, category.id),
        )
        await interaction.response.send_message(embed=success(f"Ticket category set to **{category.name}**."))


async def setup(bot):
    await bot.add_cog(Tickets(bot))
