"""
Ken Bot V2 – Modal (form) views
"""

import time
import json
import discord
import config
from database import db


class CloseTicketModal(discord.ui.Modal, title="Close Ticket"):
    reason = discord.ui.TextInput(
        label="Reason for closing",
        placeholder="Enter a reason…",
        required=False,
        max_length=512,
    )

    async def on_submit(self, interaction: discord.Interaction):
        reason_text = self.reason.value or "No reason provided"
        row = await db.fetchone(
            "SELECT * FROM tickets WHERE channel_id=? AND status='open'",
            (interaction.channel_id,),
        )
        if not row:
            return await interaction.response.send_message("Ticket not found.", ephemeral=True)

        await db.execute(
            "UPDATE tickets SET status='closed' WHERE channel_id=?",
            (interaction.channel_id,),
        )

        embed = discord.Embed(
            title="🔒 Ticket Closed",
            description=f"Closed by {interaction.user.mention}\n**Reason:** {reason_text}",
            colour=config.COLOUR_ERROR,
        )

        # Disable the control buttons
        from views.buttons import TicketControlView
        view = TicketControlView()
        for child in view.children:
            child.disabled = True

        await interaction.response.edit_message(embed=embed, view=view)

        # Post reopen button
        reopen_view = ReopenTicketView()
        await interaction.channel.send(
            "This ticket has been closed. Use the button below to reopen it or delete it.",
            view=reopen_view,
        )


class ReopenTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Reopen", style=discord.ButtonStyle.success, emoji="🔓", custom_id="ticket_reopen")
    async def reopen(self, interaction: discord.Interaction, button: discord.ui.Button):
        await db.execute(
            "UPDATE tickets SET status='open' WHERE channel_id=?",
            (interaction.channel_id,),
        )
        from views.buttons import TicketControlView
        embed = discord.Embed(title="🔓 Ticket Reopened", colour=config.COLOUR_SUCCESS,
                              description=f"Reopened by {interaction.user.mention}")
        await interaction.response.send_message(embed=embed)
        await interaction.message.delete()

    @discord.ui.button(label="Delete", style=discord.ButtonStyle.danger, emoji="🗑️", custom_id="ticket_delete")
    async def delete(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Deleting channel in 5 seconds…")
        import asyncio
        await asyncio.sleep(5)
        await interaction.channel.delete(reason=f"Ticket deleted by {interaction.user}")


class CreateTicketModal(discord.ui.Modal):
    def __init__(self, ticket_type: str):
        super().__init__(title=f"New {ticket_type.capitalize()} Ticket")
        self.ticket_type = ticket_type
        self.subject = discord.ui.TextInput(
            label="Subject",
            placeholder="Brief description of your issue",
            max_length=100,
        )
        self.description = discord.ui.TextInput(
            label="Details",
            style=discord.TextStyle.paragraph,
            placeholder="Describe your issue in detail…",
            max_length=1000,
        )
        self.add_item(self.subject)
        self.add_item(self.description)

    async def on_submit(self, interaction: discord.Interaction):
        guild = interaction.guild
        cfg = await db.fetchone(
            "SELECT * FROM ticket_config WHERE guild_id=?", (guild.id,)
        )

        # Increment ticket count
        await db.execute(
            "UPDATE ticket_config SET ticket_count=ticket_count+1 WHERE guild_id=?",
            (guild.id,),
        )
        count_row = await db.fetchone(
            "SELECT ticket_count FROM ticket_config WHERE guild_id=?", (guild.id,)
        )
        ticket_num = (count_row["ticket_count"] if count_row else 1)

        # Find or create category
        category = None
        if cfg and cfg["category_id"]:
            category = guild.get_channel(cfg["category_id"])
        if not category:
            category = discord.utils.get(guild.categories, name=config.TICKET_CATEGORY_NAME)
            if not category:
                category = await guild.create_category(config.TICKET_CATEGORY_NAME)

        # Create channel
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
        }
        if cfg and cfg["support_role"]:
            role = guild.get_role(cfg["support_role"])
            if role:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        channel = await category.create_text_channel(
            name=f"{self.ticket_type}-{ticket_num:04d}",
            overwrites=overwrites,
        )

        # Save to DB
        await db.execute(
            "INSERT INTO tickets (guild_id, channel_id, user_id, ticket_type, ticket_number, created_at) VALUES (?,?,?,?,?,?)",
            (guild.id, channel.id, interaction.user.id, self.ticket_type, ticket_num, int(time.time())),
        )

        info_cfg = config.TICKET_TYPES.get(self.ticket_type, {})
        embed = discord.Embed(
            title=f"{info_cfg.get('emoji', '🎫')} {info_cfg.get('label', self.ticket_type.capitalize())} Ticket #{ticket_num:04d}",
            description=f"**Subject:** {self.subject.value}\n\n{self.description.value}",
            colour=info_cfg.get("colour", config.COLOUR_PRIMARY),
        )
        embed.set_footer(text=f"Opened by {interaction.user}", icon_url=interaction.user.display_avatar.url)

        from views.buttons import TicketControlView
        await channel.send(content=interaction.user.mention, embed=embed, view=TicketControlView())
        await interaction.response.send_message(
            f"✅ Your ticket has been created: {channel.mention}", ephemeral=True
        )


class ApplicationModal(discord.ui.Modal):
    def __init__(self, app_type: str):
        super().__init__(title=f"{app_type.capitalize()} Application")
        self.app_type = app_type
        self.age = discord.ui.TextInput(label="Your Age", max_length=3)
        self.experience = discord.ui.TextInput(
            label="Previous Experience",
            style=discord.TextStyle.paragraph,
            max_length=500,
        )
        self.why = discord.ui.TextInput(
            label="Why do you want this role?",
            style=discord.TextStyle.paragraph,
            max_length=500,
        )
        self.availability = discord.ui.TextInput(
            label="Weekly Availability (hours)",
            max_length=50,
        )
        self.add_item(self.age)
        self.add_item(self.experience)
        self.add_item(self.why)
        self.add_item(self.availability)

    async def on_submit(self, interaction: discord.Interaction):
        answers = json.dumps({
            "age": self.age.value,
            "experience": self.experience.value,
            "why": self.why.value,
            "availability": self.availability.value,
        })
        app_id = await db.execute(
            "INSERT INTO applications (guild_id, user_id, app_type, answers, created_at) VALUES (?,?,?,?,?)",
            (interaction.guild_id, interaction.user.id, self.app_type, answers, int(time.time())),
        )

        cfg = await db.fetchone(
            "SELECT * FROM application_config WHERE guild_id=?", (interaction.guild_id,)
        )

        embed = discord.Embed(
            title=f"📝 New {self.app_type.capitalize()} Application",
            colour=config.COLOUR_INFO,
        )
        embed.add_field(name="Applicant", value=interaction.user.mention, inline=True)
        embed.add_field(name="Age", value=self.age.value, inline=True)
        embed.add_field(name="Experience", value=self.experience.value, inline=False)
        embed.add_field(name="Why", value=self.why.value, inline=False)
        embed.add_field(name="Availability", value=self.availability.value, inline=True)
        embed.set_footer(text=f"Application ID: {app_id.lastrowid}")
        embed.set_thumbnail(url=interaction.user.display_avatar.url)

        if cfg and cfg["log_channel"]:
            ch = interaction.guild.get_channel(cfg["log_channel"])
            if ch:
                from views.buttons import ApplicationControlView
                await ch.send(embed=embed, view=ApplicationControlView(app_id.lastrowid))

        await interaction.response.send_message(
            "✅ Your application has been submitted! We'll get back to you soon.", ephemeral=True
        )


class ApplicationControlView(discord.ui.View):
    def __init__(self, app_id: int):
        super().__init__(timeout=None)
        self.app_id = app_id

    @discord.ui.button(label="Accept", style=discord.ButtonStyle.success, emoji="✅")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        await db.execute(
            "UPDATE applications SET status='accepted', reviewed_by=? WHERE id=?",
            (interaction.user.id, self.app_id),
        )
        row = await db.fetchone("SELECT * FROM applications WHERE id=?", (self.app_id,))
        if row:
            member = interaction.guild.get_member(row["user_id"])
            if member:
                try:
                    await member.send(f"✅ Your **{row['app_type']}** application in **{interaction.guild.name}** has been **accepted**!")
                except Exception:
                    pass
        for child in self.children:
            child.disabled = True
        embed = interaction.message.embeds[0]
        embed.colour = config.COLOUR_SUCCESS
        embed.add_field(name="Status", value="✅ Accepted", inline=True)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Reject", style=discord.ButtonStyle.danger, emoji="❌")
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        await db.execute(
            "UPDATE applications SET status='rejected', reviewed_by=? WHERE id=?",
            (interaction.user.id, self.app_id),
        )
        row = await db.fetchone("SELECT * FROM applications WHERE id=?", (self.app_id,))
        if row:
            member = interaction.guild.get_member(row["user_id"])
            if member:
                try:
                    await member.send(f"❌ Your **{row['app_type']}** application in **{interaction.guild.name}** has been **rejected**.")
                except Exception:
                    pass
        for child in self.children:
            child.disabled = True
        embed = interaction.message.embeds[0]
        embed.colour = config.COLOUR_ERROR
        embed.add_field(name="Status", value="❌ Rejected", inline=True)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Pending", style=discord.ButtonStyle.secondary, emoji="⏳")
    async def pending(self, interaction: discord.Interaction, button: discord.ui.Button):
        await db.execute(
            "UPDATE applications SET status='pending' WHERE id=?", (self.app_id,)
        )
        await interaction.response.send_message("Marked as pending.", ephemeral=True)


# Patch ApplicationControlView into views.buttons so it can be imported from there
import sys
sys.modules[__name__].ApplicationControlView = ApplicationControlView


class EmbedBuilderModal(discord.ui.Modal, title="Custom Embed Builder"):
    embed_title = discord.ui.TextInput(label="Title", max_length=256, required=False)
    description = discord.ui.TextInput(label="Description", style=discord.TextStyle.paragraph, max_length=4096, required=False)
    colour_hex = discord.ui.TextInput(label="Colour (hex)", placeholder="#5865F2", max_length=7, required=False)
    image_url = discord.ui.TextInput(label="Image URL", required=False)
    footer = discord.ui.TextInput(label="Footer Text", max_length=2048, required=False)

    async def on_submit(self, interaction: discord.Interaction):
        colour = config.COLOUR_PRIMARY
        if self.colour_hex.value:
            try:
                colour = int(self.colour_hex.value.strip("#"), 16)
            except ValueError:
                pass
        embed = discord.Embed(
            title=self.embed_title.value or discord.Embed.Empty,
            description=self.description.value or discord.Embed.Empty,
            colour=colour,
        )
        if self.image_url.value:
            embed.set_image(url=self.image_url.value)
        if self.footer.value:
            embed.set_footer(text=self.footer.value)
        await interaction.response.send_message(embed=embed)
