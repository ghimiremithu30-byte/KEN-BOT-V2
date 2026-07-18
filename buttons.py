"""
Ken Bot V2 – Reusable button views
"""

import discord
from typing import Optional, Callable
import config


class ConfirmView(discord.ui.View):
    """Simple Yes/No confirmation."""

    def __init__(self, author_id: int, timeout: int = 30):
        super().__init__(timeout=timeout)
        self.author_id = author_id
        self.value: Optional[bool] = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("Not your button!", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Confirm", style=discord.ButtonStyle.success, emoji="✅")
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.value = True
        self.stop()
        await interaction.response.defer()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.danger, emoji="❌")
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.value = False
        self.stop()
        await interaction.response.defer()

    async def on_timeout(self):
        self.value = False


class PollView(discord.ui.View):
    """Live poll with ✅ / ❌ buttons and vote counts."""

    def __init__(self, question: str, author_id: int):
        super().__init__(timeout=3600)
        self.question = question
        self.author_id = author_id
        self.yes_votes: set[int] = set()
        self.no_votes: set[int] = set()

    def _build_embed(self) -> discord.Embed:
        total = len(self.yes_votes) + len(self.no_votes)
        yes_pct = (len(self.yes_votes) / total * 100) if total else 0
        no_pct  = (len(self.no_votes) / total * 100) if total else 0
        embed = discord.Embed(title="📊 Poll", description=self.question, colour=config.COLOUR_PRIMARY)
        embed.add_field(name=f"✅ Yes ({len(self.yes_votes)})", value=f"`{'█' * int(yes_pct / 10)}{'░' * (10 - int(yes_pct / 10))}` {yes_pct:.1f}%", inline=False)
        embed.add_field(name=f"❌ No ({len(self.no_votes)})", value=f"`{'█' * int(no_pct / 10)}{'░' * (10 - int(no_pct / 10))}` {no_pct:.1f}%", inline=False)
        embed.set_footer(text=f"Total votes: {total}")
        return embed

    @discord.ui.button(label="Yes", style=discord.ButtonStyle.success, emoji="✅")
    async def yes_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.no_votes.discard(interaction.user.id)
        if interaction.user.id in self.yes_votes:
            self.yes_votes.discard(interaction.user.id)
        else:
            self.yes_votes.add(interaction.user.id)
        await interaction.response.edit_message(embed=self._build_embed(), view=self)

    @discord.ui.button(label="No", style=discord.ButtonStyle.danger, emoji="❌")
    async def no_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.yes_votes.discard(interaction.user.id)
        if interaction.user.id in self.no_votes:
            self.no_votes.discard(interaction.user.id)
        else:
            self.no_votes.add(interaction.user.id)
        await interaction.response.edit_message(embed=self._build_embed(), view=self)

    @discord.ui.button(label="End Poll", style=discord.ButtonStyle.secondary, emoji="🔒")
    async def end_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            return await interaction.response.send_message("Only the author can end this poll.", ephemeral=True)
        for child in self.children:
            child.disabled = True
        embed = self._build_embed()
        embed.title = "📊 Poll (Ended)"
        await interaction.response.edit_message(embed=embed, view=self)
        self.stop()


class GiveawayView(discord.ui.View):
    """Persistent giveaway entry button."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Enter Giveaway", style=discord.ButtonStyle.success, emoji="🎉", custom_id="giveaway_enter")
    async def enter(self, interaction: discord.Interaction, button: discord.ui.Button):
        from database import db
        import json, time
        row = await db.fetchone(
            "SELECT * FROM giveaways WHERE channel_id=? AND ended=0",
            (interaction.channel_id,),
        )
        if not row:
            return await interaction.response.send_message("This giveaway has ended.", ephemeral=True)
        entries = json.loads(row["entries"])
        if interaction.user.id in entries:
            entries.remove(interaction.user.id)
            msg = "❌ You left the giveaway."
        else:
            entries.append(interaction.user.id)
            msg = "✅ You entered the giveaway!"
        await db.execute(
            "UPDATE giveaways SET entries=? WHERE id=?",
            (json.dumps(entries), row["id"]),
        )
        await interaction.response.send_message(msg, ephemeral=True)


class TicketControlView(discord.ui.View):
    """Buttons shown inside an open ticket channel."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Claim", style=discord.ButtonStyle.primary, emoji="🎫", custom_id="ticket_claim")
    async def claim(self, interaction: discord.Interaction, button: discord.ui.Button):
        from database import db
        row = await db.fetchone(
            "SELECT * FROM tickets WHERE channel_id=? AND status='open'", (interaction.channel_id,)
        )
        if not row:
            return await interaction.response.send_message("Ticket not found.", ephemeral=True)
        if row["claimed_by"]:
            return await interaction.response.send_message(
                f"Already claimed by <@{row['claimed_by']}>.", ephemeral=True
            )
        await db.execute(
            "UPDATE tickets SET claimed_by=? WHERE channel_id=?",
            (interaction.user.id, interaction.channel_id),
        )
        await interaction.response.send_message(
            f"✅ {interaction.user.mention} has claimed this ticket."
        )

    @discord.ui.button(label="Close", style=discord.ButtonStyle.danger, emoji="🔒", custom_id="ticket_close")
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        from views.modals import CloseTicketModal
        await interaction.response.send_modal(CloseTicketModal())

    @discord.ui.button(label="Transcript", style=discord.ButtonStyle.secondary, emoji="📋", custom_id="ticket_transcript")
    async def transcript(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        messages = []
        async for msg in interaction.channel.history(limit=500, oldest_first=True):
            ts = msg.created_at.strftime("%Y-%m-%d %H:%M:%S")
            messages.append(f"[{ts}] {msg.author} ({msg.author.id}): {msg.content}")
        content = "\n".join(messages)
        import io
        file = discord.File(
            fp=io.BytesIO(content.encode()),
            filename=f"transcript-{interaction.channel.name}.txt",
        )
        await interaction.followup.send("📋 Transcript generated:", file=file, ephemeral=True)
