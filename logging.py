"""
Ken Bot V2 – Logging Cog
message logs, edit logs, delete logs, role logs, member logs,
voice logs, channel logs, invite logs, emoji logs, sticker logs, mod logs.
"""

import discord
from discord import app_commands
from discord.ext import commands

import config
from database import db
from utils.embeds import success


async def _get_log_channel(guild: discord.Guild) -> discord.TextChannel | None:
    row = await db.fetchone("SELECT log_channel FROM guild_config WHERE guild_id=?", (guild.id,))
    if row and row["log_channel"]:
        return guild.get_channel(row["log_channel"])
    return None


async def _send(guild: discord.Guild, embed: discord.Embed):
    ch = await _get_log_channel(guild)
    if ch:
        try:
            await ch.send(embed=embed)
        except Exception:
            pass


class Logging(commands.Cog, name="Logging"):
    """📊 Server logging."""

    def __init__(self, bot):
        self.bot = bot

    # ── Setup ─────────────────────────────────────────────────────────────────

    @app_commands.command(name="setlogchannel", description="Set the server log channel")
    @app_commands.default_permissions(administrator=True)
    async def setlogchannel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await db.get_guild(interaction.guild_id)
        await db.set_guild(interaction.guild_id, log_channel=channel.id)
        await interaction.response.send_message(embed=success(f"Log channel set to {channel.mention}."))

    # ── Message Logs ──────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        embed = discord.Embed(
            title="🗑️ Message Deleted",
            colour=config.COLOUR_ERROR,
        )
        embed.add_field(name="Author", value=f"{message.author.mention} (`{message.author.id}`)", inline=True)
        embed.add_field(name="Channel", value=message.channel.mention, inline=True)
        embed.add_field(name="Content", value=message.content[:1024] or "*[No text content]*", inline=False)
        embed.timestamp = discord.utils.utcnow()
        if message.attachments:
            embed.add_field(name="Attachments", value=", ".join(a.filename for a in message.attachments), inline=False)
        await _send(message.guild, embed)

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if before.author.bot or not before.guild or before.content == after.content:
            return
        embed = discord.Embed(
            title="✏️ Message Edited",
            colour=config.COLOUR_WARNING,
            url=after.jump_url,
        )
        embed.add_field(name="Author", value=f"{before.author.mention} (`{before.author.id}`)", inline=True)
        embed.add_field(name="Channel", value=before.channel.mention, inline=True)
        embed.add_field(name="Before", value=before.content[:512] or "*empty*", inline=False)
        embed.add_field(name="After", value=after.content[:512] or "*empty*", inline=False)
        embed.timestamp = discord.utils.utcnow()
        await _send(before.guild, embed)

    # ── Member Logs ───────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        embed = discord.Embed(
            title="📥 Member Joined",
            colour=config.COLOUR_SUCCESS,
        )
        embed.set_author(name=str(member), icon_url=member.display_avatar.url)
        embed.add_field(name="User", value=f"{member.mention} (`{member.id}`)", inline=True)
        embed.add_field(name="Account Age", value=f"<t:{int(member.created_at.timestamp())}:R>", inline=True)
        embed.add_field(name="Member Count", value=str(member.guild.member_count), inline=True)
        embed.timestamp = discord.utils.utcnow()
        await _send(member.guild, embed)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        embed = discord.Embed(
            title="📤 Member Left",
            colour=config.COLOUR_ERROR,
        )
        embed.set_author(name=str(member), icon_url=member.display_avatar.url)
        embed.add_field(name="User", value=f"{member.mention} (`{member.id}`)", inline=True)
        embed.add_field(name="Joined", value=f"<t:{int(member.joined_at.timestamp())}:R>" if member.joined_at else "Unknown", inline=True)
        roles = [r.mention for r in member.roles if not r.is_default()]
        if roles:
            embed.add_field(name="Roles", value=", ".join(roles[:10]), inline=False)
        embed.timestamp = discord.utils.utcnow()
        await _send(member.guild, embed)

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        # Role changes
        added   = set(after.roles) - set(before.roles)
        removed = set(before.roles) - set(after.roles)
        if added or removed:
            embed = discord.Embed(title="🏷️ Roles Updated", colour=config.COLOUR_INFO)
            embed.set_author(name=str(after), icon_url=after.display_avatar.url)
            if added:
                embed.add_field(name="Roles Added", value=", ".join(r.mention for r in added), inline=False)
            if removed:
                embed.add_field(name="Roles Removed", value=", ".join(r.mention for r in removed), inline=False)
            embed.timestamp = discord.utils.utcnow()
            await _send(after.guild, embed)

        # Nickname
        if before.nick != after.nick:
            embed = discord.Embed(title="✏️ Nickname Changed", colour=config.COLOUR_INFO)
            embed.add_field(name="Before", value=before.nick or "*None*")
            embed.add_field(name="After", value=after.nick or "*None*")
            embed.set_author(name=str(after), icon_url=after.display_avatar.url)
            embed.timestamp = discord.utils.utcnow()
            await _send(after.guild, embed)

    # ── Voice Logs ────────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if before.channel == after.channel:
            return
        if not before.channel and after.channel:
            action, colour = "joined", config.COLOUR_SUCCESS
            desc = f"Joined **{after.channel.name}**"
        elif before.channel and not after.channel:
            action, colour = "left", config.COLOUR_ERROR
            desc = f"Left **{before.channel.name}**"
        else:
            action, colour = "moved", config.COLOUR_WARNING
            desc = f"Moved from **{before.channel.name}** → **{after.channel.name}**"
        embed = discord.Embed(title=f"🎙️ Voice {action.capitalize()}", description=desc, colour=colour)
        embed.set_author(name=str(member), icon_url=member.display_avatar.url)
        embed.timestamp = discord.utils.utcnow()
        await _send(member.guild, embed)

    # ── Channel Logs ──────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel):
        embed = discord.Embed(title="📢 Channel Created", colour=config.COLOUR_SUCCESS)
        embed.add_field(name="Name", value=channel.name)
        embed.add_field(name="Type", value=str(channel.type).replace("_", " ").title())
        embed.timestamp = discord.utils.utcnow()
        await _send(channel.guild, embed)

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        embed = discord.Embed(title="🗑️ Channel Deleted", colour=config.COLOUR_ERROR)
        embed.add_field(name="Name", value=channel.name)
        embed.add_field(name="Type", value=str(channel.type).replace("_", " ").title())
        embed.timestamp = discord.utils.utcnow()
        await _send(channel.guild, embed)

    # ── Role Logs ─────────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_guild_role_create(self, role: discord.Role):
        embed = discord.Embed(title="🏷️ Role Created", colour=config.COLOUR_SUCCESS)
        embed.add_field(name="Name", value=role.mention)
        embed.add_field(name="Colour", value=str(role.colour))
        embed.timestamp = discord.utils.utcnow()
        await _send(role.guild, embed)

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role: discord.Role):
        embed = discord.Embed(title="🗑️ Role Deleted", colour=config.COLOUR_ERROR)
        embed.add_field(name="Name", value=role.name)
        embed.timestamp = discord.utils.utcnow()
        await _send(role.guild, embed)

    # ── Emoji / Sticker Logs ──────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_guild_emojis_update(self, guild: discord.Guild, before, after):
        added   = set(e.id for e in after) - set(e.id for e in before)
        removed = set(e.id for e in before) - set(e.id for e in after)
        if added:
            new_emojis = [e for e in after if e.id in added]
            embed = discord.Embed(title="😀 Emoji Added", colour=config.COLOUR_SUCCESS)
            embed.add_field(name="Emojis", value=" ".join(str(e) for e in new_emojis))
            await _send(guild, embed)
        if removed:
            embed = discord.Embed(title="😢 Emoji Deleted", colour=config.COLOUR_ERROR)
            embed.add_field(name="Count", value=str(len(removed)))
            await _send(guild, embed)

    @commands.Cog.listener()
    async def on_guild_stickers_update(self, guild: discord.Guild, before, after):
        added   = set(s.id for s in after) - set(s.id for s in before)
        removed = set(s.id for s in before) - set(s.id for s in after)
        if added:
            embed = discord.Embed(title="🎨 Sticker Added", colour=config.COLOUR_SUCCESS)
            await _send(guild, embed)
        if removed:
            embed = discord.Embed(title="🗑️ Sticker Deleted", colour=config.COLOUR_ERROR)
            await _send(guild, embed)

    # ── Server Update ─────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_guild_update(self, before: discord.Guild, after: discord.Guild):
        changes = []
        if before.name != after.name:
            changes.append(f"**Name:** {before.name} → {after.name}")
        if before.icon != after.icon:
            changes.append("**Icon** changed")
        if before.vanity_url_code != after.vanity_url_code:
            changes.append(f"**Vanity URL:** `/{before.vanity_url_code or 'none'}` → `/{after.vanity_url_code or 'none'}`")
        if changes:
            embed = discord.Embed(title="⚙️ Server Updated", colour=config.COLOUR_INFO,
                                  description="\n".join(changes))
            embed.timestamp = discord.utils.utcnow()
            await _send(after, embed)

    # ── Invite Logs ───────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_invite_create(self, invite: discord.Invite):
        embed = discord.Embed(title="📨 Invite Created", colour=config.COLOUR_SUCCESS)
        embed.add_field(name="Code", value=invite.code)
        embed.add_field(name="Created by", value=invite.inviter.mention if invite.inviter else "Unknown")
        embed.add_field(name="Channel", value=invite.channel.mention if invite.channel else "Unknown")
        embed.add_field(name="Max Uses", value=str(invite.max_uses or "∞"))
        embed.timestamp = discord.utils.utcnow()
        await _send(invite.guild, embed)

    @commands.Cog.listener()
    async def on_invite_delete(self, invite: discord.Invite):
        embed = discord.Embed(title="🗑️ Invite Deleted", colour=config.COLOUR_ERROR)
        embed.add_field(name="Code", value=invite.code)
        embed.timestamp = discord.utils.utcnow()
        await _send(invite.guild, embed)


async def setup(bot):
    await bot.add_cog(Logging(bot))
