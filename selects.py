"""
Ken Bot V2 – Select menu views
"""

import discord
from typing import Optional
import config


class TicketTypeSelect(discord.ui.View):
    """Ticket creation panel – choose ticket type from a dropdown."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.select(
        cls=discord.ui.Select,
        placeholder="📩 Open a ticket…",
        custom_id="ticket_type_select",
        options=[
            discord.SelectOption(label="Support",     emoji="🎫", value="support",     description="General support request"),
            discord.SelectOption(label="Report",      emoji="🚨", value="report",      description="Report a user or bug"),
            discord.SelectOption(label="Partnership", emoji="🤝", value="partnership", description="Partnership enquiries"),
            discord.SelectOption(label="Billing",     emoji="💳", value="billing",     description="Billing & payment issues"),
        ],
    )
    async def select_callback(self, interaction: discord.Interaction, select: discord.ui.Select):
        ticket_type = select.values[0]
        from views.modals import CreateTicketModal
        await interaction.response.send_modal(CreateTicketModal(ticket_type))


class RoleSelectView(discord.ui.View):
    """Reaction-role style role selector."""

    def __init__(self, roles: list[discord.Role], author_id: int, max_values: int = 5):
        super().__init__(timeout=60)
        self.author_id = author_id
        options = [
            discord.SelectOption(label=role.name, value=str(role.id), emoji="🏷️")
            for role in roles[:25]
        ]
        self.add_item(self._build_select(options, max_values))

    def _build_select(self, options, max_values):
        select = discord.ui.Select(
            placeholder="Select roles…",
            options=options,
            min_values=0,
            max_values=min(max_values, len(options)),
        )
        select.callback = self._callback
        return select

    async def _callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id:
            return await interaction.response.send_message("Not your selector!", ephemeral=True)
        self.selected = [int(v) for v in interaction.data["values"]]
        self.stop()
        await interaction.response.defer()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return True


class ApplicationTypeSelect(discord.ui.View):
    """Application type selector."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.select(
        placeholder="📝 Apply for a role…",
        custom_id="application_type_select",
        options=[
            discord.SelectOption(label="Staff",  emoji="👮", value="staff",  description="Apply for Staff"),
            discord.SelectOption(label="Helper", emoji="🙋", value="helper", description="Apply for Helper"),
        ],
    )
    async def select_callback(self, interaction: discord.Interaction, select: discord.ui.Select):
        app_type = select.values[0]
        from views.modals import ApplicationModal
        await interaction.response.send_modal(ApplicationModal(app_type))
