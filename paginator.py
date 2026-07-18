"""
Ken Bot V2 – Button-based paginator view
"""

import discord
from typing import Optional
import config


class Paginator(discord.ui.View):
    """Reusable paginator with first/prev/next/last buttons."""

    def __init__(self, embeds: list[discord.Embed], author_id: int, timeout: int = 120):
        super().__init__(timeout=timeout)
        self.embeds = embeds
        self.author_id = author_id
        self.page = 0
        self._update_buttons()

    def _update_buttons(self):
        total = len(self.embeds)
        self.first_btn.disabled = self.page == 0
        self.prev_btn.disabled = self.page == 0
        self.next_btn.disabled = self.page >= total - 1
        self.last_btn.disabled = self.page >= total - 1
        for embed in self.embeds:
            embed.set_footer(text=f"Page {self.page + 1}/{total}")

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("This paginator isn't for you!", ephemeral=True)
            return False
        return True

    async def _go(self, interaction: discord.Interaction, page: int):
        self.page = page
        self._update_buttons()
        await interaction.response.edit_message(embed=self.embeds[self.page], view=self)

    @discord.ui.button(emoji="⏮", style=discord.ButtonStyle.blurple)
    async def first_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._go(interaction, 0)

    @discord.ui.button(emoji="◀", style=discord.ButtonStyle.blurple)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._go(interaction, self.page - 1)

    @discord.ui.button(emoji="▶", style=discord.ButtonStyle.blurple)
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._go(interaction, self.page + 1)

    @discord.ui.button(emoji="⏭", style=discord.ButtonStyle.blurple)
    async def last_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._go(interaction, len(self.embeds) - 1)

    @discord.ui.button(emoji="🗑", style=discord.ButtonStyle.danger)
    async def delete_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.message.delete()
        self.stop()

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
