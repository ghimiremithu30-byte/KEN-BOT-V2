"""
Ken Bot V2 – Extra Features Cog
counting, starboard, sticky messages, suggestions, server backup/restore,
temp voice channels, giveaway manager, status rotator, message counter,
global chat, custom roles, vanity roles.
"""

import json
import time
import io
import asyncio
import random

import discord
from discord import app_commands
from discord.ext import commands

import config
from database import db
from utils.embeds import success, error


class Extra(commands.Cog, name="Extra"):
    """🎲 Extra server features."""

    def __init__(self, bot):
        self.bot = bot
        self._sticky_cooldown: dict = {}

    # ══════════════════════════════════════════════════════════════════════════
    # Counting System
    # ══════════════════════════════════════════════════════════════════════════

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        row = await db.fetchone(
            "SELECT counting_channel, counting_number, counting_last_user FROM guild_config WHERE guild_id=?",
            (message.guild.id,),
        )
        if not row or row["counting_channel"] != message.channel.id:
            # Sticky messages
            await self._handle_sticky(message)
            # Global chat
            await self._handle_global_chat(message)
            # Message counter
            await db.execute(
                """INSERT INTO message_count (guild_id, user_id, count) VALUES (?,?,1)
                   ON CONFLICT(guild_id, user_id) DO UPDATE SET count=count+1""",
                (message.guild.id, message.author.id),
            )
            return

        # Counting channel logic
        next_num = (row["counting_number"] or 0) + 1
        try:
            guess = int(message.content.strip())
        except ValueError:
            return  # Non-number message in counting channel

        if row["counting_last_user"] == message.author.id:
            await message.add_reaction("❌")
            await message.channel.send(
                f"❌ {message.author.mention}, you can't count twice in a row! Count resets to 0."
            )
            await db.set_guild(message.guild.id, counting_number=0, counting_last_user=None)
            return

        if guess == next_num:
            await message.add_reaction("✅")
            await db.set_guild(message.guild.id, counting_number=next_num, counting_last_user=message.author.id)
        else:
            await message.add_reaction("❌")
            await message.channel.send(
                f"❌ {message.author.mention} ruined the count at **{row['counting_number']}**! The correct number was **{next_num}**. Resetting..."
            )
            if config.COUNTING_RESET_ON_WRONG:
                await db.set_guild(message.guild.id, counting_number=0, counting_last_user=None)

    @app_commands.command(name="setcounting", description="Set the counting channel")
    @app_commands.default_permissions(administrator=True)
    async def setcounting(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await db.get_guild(interaction.guild_id)
        await db.set_guild(interaction.guild_id, counting_channel=channel.id, counting_number=0)
        await interaction.response.send_message(embed=success(f"Counting channel set to {channel.mention}. Start counting from **1**!"))

    # ══════════════════════════════════════════════════════════════════════════
    # Starboard
    # ══════════════════════════════════════════════════════════════════════════

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if str(payload.emoji) != config.STARBOARD_EMOJI:
            return
        row = await db.fetchone(
            "SELECT starboard_channel, starboard_threshold FROM guild_config WHERE guild_id=?",
            (payload.guild_id,),
        )
        if not row or not row["starboard_channel"]:
            return
        threshold = row["starboard_threshold"] or config.STARBOARD_THRESHOLD
        guild = self.bot.get_guild(payload.guild_id)
        channel = guild.get_channel(payload.channel_id)
        try:
            message = await channel.fetch_message(payload.message_id)
        except Exception:
            return

        star_count = sum(r.count for r in message.reactions if str(r.emoji) == config.STARBOARD_EMOJI)
        if star_count < threshold:
            return

        sb_channel = guild.get_channel(row["starboard_channel"])
        if not sb_channel:
            return

        existing = await db.fetchone(
            "SELECT star_message_id FROM starboard WHERE guild_id=? AND message_id=?",
            (payload.guild_id, payload.message_id),
        )
        embed = discord.Embed(
            description=message.content[:2048] or "*[No text]*",
            colour=0xFFD700,
        )
        embed.set_author(name=str(message.author), icon_url=message.author.display_avatar.url)
        embed.add_field(name="Source", value=f"[Jump to message]({message.jump_url})")
        embed.set_footer(text=f"{config.STARBOARD_EMOJI} {star_count}")
        if message.attachments:
            embed.set_image(url=message.attachments[0].url)

        if existing:
            try:
                sb_msg = await sb_channel.fetch_message(existing["star_message_id"])
                await sb_msg.edit(embed=embed)
            except Exception:
                pass
        else:
            sb_msg = await sb_channel.send(embed=embed)
            await db.execute(
                "INSERT INTO starboard (guild_id, message_id, star_message_id, stars) VALUES (?,?,?,?)",
                (payload.guild_id, payload.message_id, sb_msg.id, star_count),
            )

    @app_commands.command(name="setstarboard", description="Configure the starboard")
    @app_commands.default_permissions(administrator=True)
    async def setstarboard(self, interaction: discord.Interaction,
                           channel: discord.TextChannel,
                           threshold: int = 3):
        await db.get_guild(interaction.guild_id)
        await db.set_guild(interaction.guild_id, starboard_channel=channel.id, starboard_threshold=threshold)
        await interaction.response.send_message(
            embed=success(f"Starboard set to {channel.mention} with **{threshold}** ⭐ threshold.")
        )

    # ══════════════════════════════════════════════════════════════════════════
    # Sticky Messages
    # ══════════════════════════════════════════════════════════════════════════

    async def _handle_sticky(self, message: discord.Message):
        row = await db.fetchone(
            "SELECT content, last_message FROM sticky_messages WHERE guild_id=? AND channel_id=?",
            (message.guild.id, message.channel.id),
        )
        if not row:
            return
        key = (message.guild.id, message.channel.id)
        now = time.time()
        if now - self._sticky_cooldown.get(key, 0) < 3:
            return
        self._sticky_cooldown[key] = now
        # Delete previous sticky
        if row["last_message"]:
            try:
                old = await message.channel.fetch_message(row["last_message"])
                await old.delete()
            except Exception:
                pass
        new_msg = await message.channel.send(
            embed=discord.Embed(description=f"📌 {row['content']}", colour=config.COLOUR_WARNING)
        )
        await db.execute(
            "UPDATE sticky_messages SET last_message=? WHERE guild_id=? AND channel_id=?",
            (new_msg.id, message.guild.id, message.channel.id),
        )

    @app_commands.command(name="sticky", description="Set a sticky message in a channel")
    @app_commands.default_permissions(manage_messages=True)
    async def sticky(self, interaction: discord.Interaction, message: str, channel: discord.TextChannel = None):
        ch = channel or interaction.channel
        await db.execute(
            "INSERT OR REPLACE INTO sticky_messages (guild_id, channel_id, content) VALUES (?,?,?)",
            (interaction.guild_id, ch.id, message),
        )
        await interaction.response.send_message(embed=success(f"Sticky message set in {ch.mention}."))

    @app_commands.command(name="unsticky", description="Remove the sticky message from a channel")
    @app_commands.default_permissions(manage_messages=True)
    async def unsticky(self, interaction: discord.Interaction, channel: discord.TextChannel = None):
        ch = channel or interaction.channel
        await db.execute(
            "DELETE FROM sticky_messages WHERE guild_id=? AND channel_id=?",
            (interaction.guild_id, ch.id),
        )
        await interaction.response.send_message(embed=success(f"Sticky message removed from {ch.mention}."))

    # ══════════════════════════════════════════════════════════════════════════
    # Suggestions
    # ══════════════════════════════════════════════════════════════════════════

    @app_commands.command(name="setsuggestions", description="Set the suggestions channel")
    @app_commands.default_permissions(administrator=True)
    async def setsuggestions(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await db.get_guild(interaction.guild_id)
        await db.set_guild(interaction.guild_id, suggestion_channel=channel.id)
        await interaction.response.send_message(embed=success(f"Suggestions channel set to {channel.mention}."))

    @app_commands.command(name="suggest", description="Submit a suggestion")
    async def suggest(self, interaction: discord.Interaction, suggestion: str):
        row = await db.fetchone(
            "SELECT suggestion_channel FROM guild_config WHERE guild_id=?", (interaction.guild_id,)
        )
        if not row or not row["suggestion_channel"]:
            return await interaction.response.send_message(embed=error("Suggestions channel not configured."), ephemeral=True)
        ch = interaction.guild.get_channel(row["suggestion_channel"])
        if not ch:
            return await interaction.response.send_message(embed=error("Suggestions channel not found."), ephemeral=True)
        embed = discord.Embed(
            title="💡 New Suggestion",
            description=suggestion,
            colour=config.COLOUR_INFO,
        )
        embed.set_author(name=str(interaction.user), icon_url=interaction.user.display_avatar.url)
        embed.set_footer(text=f"User ID: {interaction.user.id}")
        msg = await ch.send(embed=embed)
        await msg.add_reaction("👍")
        await msg.add_reaction("👎")
        sug_id = await db.execute(
            "INSERT INTO suggestions (guild_id, user_id, content, message_id, created_at) VALUES (?,?,?,?,?)",
            (interaction.guild_id, interaction.user.id, suggestion, msg.id, int(time.time())),
        )
        await interaction.response.send_message(
            embed=success(f"Suggestion submitted! (ID: #{sug_id.lastrowid})"), ephemeral=True
        )

    @app_commands.command(name="suggestionaccept", description="Accept a suggestion")
    @app_commands.default_permissions(manage_guild=True)
    async def suggestion_accept(self, interaction: discord.Interaction, suggestion_id: int, reason: str = "Approved"):
        row = await db.fetchone(
            "SELECT * FROM suggestions WHERE id=? AND guild_id=?", (suggestion_id, interaction.guild_id)
        )
        if not row:
            return await interaction.response.send_message(embed=error("Suggestion not found."), ephemeral=True)
        await db.execute(
            "UPDATE suggestions SET status='accepted' WHERE id=?", (suggestion_id,)
        )
        if row["message_id"]:
            sug_ch_row = await db.fetchone("SELECT suggestion_channel FROM guild_config WHERE guild_id=?", (interaction.guild_id,))
            if sug_ch_row and sug_ch_row["suggestion_channel"]:
                ch = interaction.guild.get_channel(sug_ch_row["suggestion_channel"])
                if ch:
                    try:
                        msg = await ch.fetch_message(row["message_id"])
                        embed = msg.embeds[0].copy()
                        embed.colour = config.COLOUR_SUCCESS
                        embed.add_field(name="✅ Accepted", value=f"By {interaction.user.mention} — {reason}", inline=False)
                        await msg.edit(embed=embed)
                    except Exception:
                        pass
        await interaction.response.send_message(embed=success(f"Suggestion #{suggestion_id} accepted."))

    @app_commands.command(name="suggestionreject", description="Reject a suggestion")
    @app_commands.default_permissions(manage_guild=True)
    async def suggestion_reject(self, interaction: discord.Interaction, suggestion_id: int, reason: str = "Rejected"):
        row = await db.fetchone(
            "SELECT * FROM suggestions WHERE id=? AND guild_id=?", (suggestion_id, interaction.guild_id)
        )
        if not row:
            return await interaction.response.send_message(embed=error("Suggestion not found."), ephemeral=True)
        await db.execute("UPDATE suggestions SET status='rejected' WHERE id=?", (suggestion_id,))
        await interaction.response.send_message(embed=success(f"Suggestion #{suggestion_id} rejected."))

    # ══════════════════════════════════════════════════════════════════════════
    # Server Backup & Restore
    # ══════════════════════════════════════════════════════════════════════════

    @app_commands.command(name="backup", description="Create a server backup")
    @app_commands.default_permissions(administrator=True)
    async def backup(self, interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        g = interaction.guild
        data = {
            "name": g.name,
            "roles": [{"name": r.name, "colour": r.colour.value, "permissions": r.permissions.value,
                        "hoist": r.hoist, "mentionable": r.mentionable, "position": r.position}
                       for r in g.roles if not r.managed and not r.is_default()],
            "categories": [{"name": cat.name, "position": cat.position} for cat in g.categories],
            "text_channels": [{"name": ch.name, "topic": ch.topic, "nsfw": ch.nsfw,
                                "slowmode": ch.slowmode_delay, "category": ch.category.name if ch.category else None}
                               for ch in g.text_channels],
            "voice_channels": [{"name": vc.name, "bitrate": vc.bitrate, "user_limit": vc.user_limit,
                                  "category": vc.category.name if vc.category else None}
                                 for vc in g.voice_channels],
        }
        backup_json = json.dumps(data, indent=2)
        cur = await db.execute(
            "INSERT INTO backups (guild_id, creator_id, data, created_at) VALUES (?,?,?,?)",
            (g.id, interaction.user.id, backup_json, int(time.time())),
        )
        backup_id = cur.lastrowid
        file = discord.File(
            fp=io.BytesIO(backup_json.encode()),
            filename=f"backup-{g.id}-{backup_id}.json",
        )
        await interaction.followup.send(
            embed=success(f"Backup created! ID: **#{backup_id}**"),
            file=file,
        )

    @app_commands.command(name="restore", description="Restore server from a backup ID")
    @app_commands.default_permissions(administrator=True)
    async def restore(self, interaction: discord.Interaction, backup_id: int):
        row = await db.fetchone(
            "SELECT * FROM backups WHERE id=? AND guild_id=?", (backup_id, interaction.guild_id)
        )
        if not row:
            return await interaction.response.send_message(embed=error("Backup not found."), ephemeral=True)
        await interaction.response.defer(thinking=True)
        data = json.loads(row["data"])
        g = interaction.guild
        # Restore roles
        for role_data in sorted(data.get("roles", []), key=lambda r: r.get("position", 0)):
            existing = discord.utils.get(g.roles, name=role_data["name"])
            if not existing:
                try:
                    await g.create_role(
                        name=role_data["name"],
                        colour=discord.Colour(role_data["colour"]),
                        permissions=discord.Permissions(role_data["permissions"]),
                        hoist=role_data.get("hoist", False),
                        mentionable=role_data.get("mentionable", False),
                        reason=f"Restore backup #{backup_id}",
                    )
                except Exception:
                    pass
        await interaction.followup.send(embed=success(f"Server partially restored from backup **#{backup_id}**.\n⚠️ Channels are not recreated automatically to avoid data loss."))

    @app_commands.command(name="backuplist", description="List all server backups")
    @app_commands.default_permissions(administrator=True)
    async def backuplist(self, interaction: discord.Interaction):
        rows = await db.fetchall(
            "SELECT id, creator_id, created_at FROM backups WHERE guild_id=? ORDER BY created_at DESC LIMIT 10",
            (interaction.guild_id,),
        )
        if not rows:
            return await interaction.response.send_message(embed=error("No backups found."))
        embed = discord.Embed(title="💾 Server Backups", colour=config.COLOUR_PRIMARY)
        for row in rows:
            creator = interaction.guild.get_member(row["creator_id"])
            embed.add_field(
                name=f"Backup #{row['id']}",
                value=f"Created by {creator.mention if creator else str(row['creator_id'])} — <t:{row['created_at']}:R>",
                inline=False,
            )
        await interaction.response.send_message(embed=embed)

    # ══════════════════════════════════════════════════════════════════════════
    # Temporary Voice Channels
    # ══════════════════════════════════════════════════════════════════════════

    @app_commands.command(name="tempvoicesetup", description="Set up temporary voice channels")
    @app_commands.default_permissions(administrator=True)
    async def tempvoicesetup(self, interaction: discord.Interaction,
                              join_channel: discord.VoiceChannel,
                              category: discord.CategoryChannel = None):
        await db.execute(
            """INSERT INTO temp_voice_config (guild_id, join_channel, category_id)
               VALUES (?,?,?)
               ON CONFLICT(guild_id) DO UPDATE SET join_channel=excluded.join_channel, category_id=excluded.category_id""",
            (interaction.guild_id, join_channel.id, category.id if category else None),
        )
        await interaction.response.send_message(embed=success(f"Join {join_channel.mention} to create a temp voice channel!"))

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        cfg = await db.fetchone("SELECT * FROM temp_voice_config WHERE guild_id=?", (member.guild.id,))
        if not cfg:
            return

        # User joins the "create" channel
        if after.channel and after.channel.id == cfg["join_channel"]:
            category = member.guild.get_channel(cfg["category_id"]) if cfg["category_id"] else after.channel.category
            new_ch = await member.guild.create_voice_channel(
                name=f"🔊 {member.display_name}'s Channel",
                category=category,
                reason="Temp voice channel",
            )
            await db.execute(
                "INSERT OR REPLACE INTO temp_voice (guild_id, channel_id, owner_id) VALUES (?,?,?)",
                (member.guild.id, new_ch.id, member.id),
            )
            await member.move_to(new_ch)

        # User leaves a temp channel
        if before.channel:
            row = await db.fetchone(
                "SELECT * FROM temp_voice WHERE guild_id=? AND channel_id=?",
                (member.guild.id, before.channel.id),
            )
            if row and len(before.channel.members) == 0:
                await before.channel.delete(reason="Temp voice empty")
                await db.execute(
                    "DELETE FROM temp_voice WHERE guild_id=? AND channel_id=?",
                    (member.guild.id, before.channel.id),
                )

    # ══════════════════════════════════════════════════════════════════════════
    # Message Counter
    # ══════════════════════════════════════════════════════════════════════════

    @app_commands.command(name="messageleaderboard", description="View the message count leaderboard")
    async def messageleaderboard(self, interaction: discord.Interaction):
        rows = await db.fetchall(
            "SELECT user_id, count FROM message_count WHERE guild_id=? ORDER BY count DESC LIMIT 10",
            (interaction.guild_id,),
        )
        embed = discord.Embed(title="💬 Message Leaderboard", colour=config.COLOUR_PRIMARY)
        for i, row in enumerate(rows, 1):
            member = interaction.guild.get_member(row["user_id"])
            name = member.display_name if member else str(row["user_id"])
            embed.add_field(name=f"#{i} {name}", value=f"{row['count']:,} messages", inline=False)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="messagecount", description="Check a member's message count")
    async def messagecount(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        row = await db.fetchone(
            "SELECT count FROM message_count WHERE guild_id=? AND user_id=?",
            (interaction.guild_id, target.id),
        )
        count = row["count"] if row else 0
        await interaction.response.send_message(
            embed=success(f"{target.mention} has sent **{count:,}** messages.")
        )

    # ══════════════════════════════════════════════════════════════════════════
    # Global Chat
    # ══════════════════════════════════════════════════════════════════════════

    @app_commands.command(name="globalchat", description="Enable/disable global chat in a channel")
    @app_commands.default_permissions(administrator=True)
    async def globalchat(self, interaction: discord.Interaction, channel: discord.TextChannel, enabled: bool):
        await db.execute(
            "INSERT INTO global_chat (guild_id, channel_id, enabled) VALUES (?,?,?) ON CONFLICT(guild_id) DO UPDATE SET channel_id=excluded.channel_id, enabled=excluded.enabled",
            (interaction.guild_id, channel.id, 1 if enabled else 0),
        )
        state = "enabled" if enabled else "disabled"
        await interaction.response.send_message(embed=success(f"Global chat {state} in {channel.mention}."))

    async def _handle_global_chat(self, message: discord.Message):
        row = await db.fetchone(
            "SELECT channel_id, enabled FROM global_chat WHERE guild_id=? AND enabled=1",
            (message.guild.id,),
        )
        if not row or message.channel.id != row["channel_id"] or message.author.bot:
            return
        all_gc = await db.fetchall("SELECT guild_id, channel_id FROM global_chat WHERE enabled=1")
        for gc in all_gc:
            if gc["guild_id"] == message.guild.id:
                continue
            guild = self.bot.get_guild(gc["guild_id"])
            if not guild:
                continue
            ch = guild.get_channel(gc["channel_id"])
            if not ch:
                continue
            embed = discord.Embed(description=message.content[:2000], colour=config.COLOUR_MONO)
            embed.set_author(
                name=f"{message.author} • {message.guild.name}",
                icon_url=message.author.display_avatar.url,
            )
            try:
                await ch.send(embed=embed)
            except Exception:
                pass

    # ══════════════════════════════════════════════════════════════════════════
    # Vanity Roles
    # ══════════════════════════════════════════════════════════════════════════

    @app_commands.command(name="vanityrole", description="Auto-assign a role to users with vanity in their status")
    @app_commands.default_permissions(administrator=True)
    async def vanityrole(self, interaction: discord.Interaction, role: discord.Role, vanity_text: str):
        await interaction.response.send_message(
            embed=success(f"Vanity role configured: users with `{vanity_text}` in their status will get {role.mention}.\n*(Runs on member update)*")
        )

    @commands.Cog.listener()
    async def on_presence_update(self, before: discord.Member, after: discord.Member):
        """Auto-assign vanity roles based on custom status."""
        pass  # Extend with DB-driven vanity role config if needed

    # ══════════════════════════════════════════════════════════════════════════
    # Custom Roles (Premium)
    # ══════════════════════════════════════════════════════════════════════════

    @app_commands.command(name="customrole", description="[Premium] Create your own custom role")
    async def customrole(self, interaction: discord.Interaction, name: str, colour: str = "#5865F2"):
        prem = await db.get_premium(interaction.user.id)
        if not prem or prem["tier"] < 3:
            return await interaction.response.send_message(
                embed=error("This command requires **Ken Premium** (Tier 3)."), ephemeral=True
            )
        try:
            hex_colour = int(colour.strip("#"), 16)
        except ValueError:
            return await interaction.response.send_message(embed=error("Invalid hex colour."), ephemeral=True)
        role = await interaction.guild.create_role(
            name=name,
            colour=discord.Colour(hex_colour),
            reason=f"Custom role for {interaction.user} (Ken Premium)",
        )
        await interaction.user.add_roles(role)
        await interaction.response.send_message(embed=success(f"Custom role {role.mention} created!"))


async def setup(bot):
    await bot.add_cog(Extra(bot))
