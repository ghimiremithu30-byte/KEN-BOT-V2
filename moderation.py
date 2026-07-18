"""
Ken Bot V2 – Moderation Cog
Commands: ban, unban, kick, timeout, untimeout, warn, unwarn, warnings,
          mute, unmute, purge, lock, unlock, slowmode, nickname,
          addrole, removerole, massrole, snipe, editsnipe, jail, unjail
"""

import time
import json
import asyncio
import discord
from discord import app_commands
from discord.ext import commands

import config
from database import db
from utils.embeds import success, error, mod_log
from utils.helpers import parse_duration, humanise_seconds, role_hierarchy_check
from utils.checks import has_mod_perms, has_admin


class Moderation(commands.Cog, name="Moderation"):
    """🛡️ Server moderation commands."""

    def __init__(self, bot):
        self.bot = bot

    # ── Helper ────────────────────────────────────────────────────────────────

    async def _send_log(self, guild: discord.Guild, embed: discord.Embed):
        row = await db.fetchone(
            "SELECT mod_log FROM guild_config WHERE guild_id=?", (guild.id,)
        )
        if row and row["mod_log"]:
            ch = guild.get_channel(row["mod_log"])
            if ch:
                try:
                    await ch.send(embed=embed)
                except Exception:
                    pass

    # ── Ban ───────────────────────────────────────────────────────────────────

    @app_commands.command(name="ban", description="Ban a member from the server")
    @app_commands.describe(member="Member to ban", reason="Reason for ban", delete_days="Days of messages to delete")
    @app_commands.default_permissions(ban_members=True)
    async def ban(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided", delete_days: int = 0):
        if not role_hierarchy_check(interaction.user, member):
            return await interaction.response.send_message(embed=error("You can't ban someone above or equal to you."), ephemeral=True)
        try:
            await member.send(embed=error(f"You have been **banned** from **{interaction.guild.name}**.\n**Reason:** {reason}"))
        except Exception:
            pass
        await member.ban(reason=f"{interaction.user}: {reason}", delete_message_days=delete_days)
        embed = mod_log("Member Banned", member, interaction.user, reason, config.COLOUR_ERROR)
        await interaction.response.send_message(embed=embed)
        await self._send_log(interaction.guild, embed)

    @commands.command(name="ban")
    @commands.has_permissions(ban_members=True)
    async def ban_prefix(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        if not role_hierarchy_check(ctx, member):
            return await ctx.send(embed=error("You can't ban someone above or equal to you."))
        try:
            await member.send(embed=error(f"You have been **banned** from **{ctx.guild.name}**.\n**Reason:** {reason}"))
        except Exception:
            pass
        await member.ban(reason=f"{ctx.author}: {reason}")
        embed = mod_log("Member Banned", member, ctx.author, reason, config.COLOUR_ERROR)
        await ctx.send(embed=embed)
        await self._send_log(ctx.guild, embed)

    # ── Unban ─────────────────────────────────────────────────────────────────

    @app_commands.command(name="unban", description="Unban a user by ID or name#disc")
    @app_commands.describe(user_id="User ID to unban", reason="Reason for unban")
    @app_commands.default_permissions(ban_members=True)
    async def unban(self, interaction: discord.Interaction, user_id: str, reason: str = "No reason provided"):
        try:
            uid = int(user_id)
        except ValueError:
            return await interaction.response.send_message(embed=error("Invalid user ID."), ephemeral=True)
        try:
            ban_entry = await interaction.guild.fetch_ban(discord.Object(id=uid))
        except discord.NotFound:
            return await interaction.response.send_message(embed=error("That user is not banned."), ephemeral=True)
        await interaction.guild.unban(ban_entry.user, reason=f"{interaction.user}: {reason}")
        embed = success(f"**{ban_entry.user}** has been unbanned.\n**Reason:** {reason}", "Member Unbanned")
        await interaction.response.send_message(embed=embed)
        await self._send_log(interaction.guild, embed)

    @commands.command(name="unban")
    @commands.has_permissions(ban_members=True)
    async def unban_prefix(self, ctx, user_id: int, *, reason: str = "No reason provided"):
        try:
            ban_entry = await ctx.guild.fetch_ban(discord.Object(id=user_id))
        except discord.NotFound:
            return await ctx.send(embed=error("That user is not banned."))
        await ctx.guild.unban(ban_entry.user, reason=f"{ctx.author}: {reason}")
        await ctx.send(embed=success(f"**{ban_entry.user}** has been unbanned.", "Member Unbanned"))

    # ── Kick ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="kick", description="Kick a member from the server")
    @app_commands.default_permissions(kick_members=True)
    async def kick(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        if not role_hierarchy_check(interaction.user, member):
            return await interaction.response.send_message(embed=error("Cannot kick someone above or equal to you."), ephemeral=True)
        try:
            await member.send(embed=error(f"You have been **kicked** from **{interaction.guild.name}**.\n**Reason:** {reason}"))
        except Exception:
            pass
        await member.kick(reason=f"{interaction.user}: {reason}")
        embed = mod_log("Member Kicked", member, interaction.user, reason, config.COLOUR_WARNING)
        await interaction.response.send_message(embed=embed)
        await self._send_log(interaction.guild, embed)

    @commands.command(name="kick")
    @commands.has_permissions(kick_members=True)
    async def kick_prefix(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        if not role_hierarchy_check(ctx, member):
            return await ctx.send(embed=error("Cannot kick someone above or equal to you."))
        await member.kick(reason=f"{ctx.author}: {reason}")
        await ctx.send(embed=mod_log("Member Kicked", member, ctx.author, reason, config.COLOUR_WARNING))

    # ── Timeout ───────────────────────────────────────────────────────────────

    @app_commands.command(name="timeout", description="Timeout a member")
    @app_commands.describe(member="Target member", duration="Duration e.g. 1h30m", reason="Reason")
    @app_commands.default_permissions(moderate_members=True)
    async def timeout_cmd(self, interaction: discord.Interaction, member: discord.Member, duration: str, reason: str = "No reason provided"):
        secs = parse_duration(duration)
        if not secs:
            return await interaction.response.send_message(embed=error("Invalid duration. Use e.g. `1h30m`."), ephemeral=True)
        until = discord.utils.utcnow() + discord.utils.utcnow().replace() - discord.utils.utcnow() + __import__("datetime").timedelta(seconds=secs)
        import datetime
        until = discord.utils.utcnow() + datetime.timedelta(seconds=secs)
        await member.timeout(until, reason=f"{interaction.user}: {reason}")
        embed = mod_log("Member Timed Out", member, interaction.user, reason, config.COLOUR_WARNING,
                        Duration=humanise_seconds(secs))
        await interaction.response.send_message(embed=embed)
        await self._send_log(interaction.guild, embed)

    @app_commands.command(name="untimeout", description="Remove timeout from a member")
    @app_commands.default_permissions(moderate_members=True)
    async def untimeout_cmd(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        await member.timeout(None, reason=f"{interaction.user}: {reason}")
        embed = mod_log("Timeout Removed", member, interaction.user, reason, config.COLOUR_SUCCESS)
        await interaction.response.send_message(embed=embed)
        await self._send_log(interaction.guild, embed)

    @commands.command(name="timeout", aliases=["mute"])
    @commands.has_permissions(moderate_members=True)
    async def timeout_prefix(self, ctx, member: discord.Member, duration: str, *, reason: str = "No reason provided"):
        secs = parse_duration(duration)
        if not secs:
            return await ctx.send(embed=error("Invalid duration."))
        import datetime
        await member.timeout(discord.utils.utcnow() + datetime.timedelta(seconds=secs), reason=f"{ctx.author}: {reason}")
        await ctx.send(embed=mod_log("Member Timed Out", member, ctx.author, reason, config.COLOUR_WARNING,
                                     Duration=humanise_seconds(secs)))

    @commands.command(name="untimeout", aliases=["unmute"])
    @commands.has_permissions(moderate_members=True)
    async def untimeout_prefix(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        await member.timeout(None, reason=f"{ctx.author}: {reason}")
        await ctx.send(embed=mod_log("Timeout Removed", member, ctx.author, reason, config.COLOUR_SUCCESS))

    # ── Warn ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="warn", description="Warn a member")
    @app_commands.default_permissions(manage_messages=True)
    async def warn(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        warn_id = await db.add_warning(interaction.guild_id, member.id, interaction.user.id, reason)
        total = len(await db.get_warnings(interaction.guild_id, member.id))
        try:
            await member.send(embed=error(
                f"You have received a warning in **{interaction.guild.name}**.\n"
                f"**Reason:** {reason}\n**Total Warnings:** {total}"
            ))
        except Exception:
            pass
        embed = mod_log("Member Warned", member, interaction.user, reason, config.COLOUR_WARNING,
                        **{"Warn ID": warn_id, "Total Warns": total})
        await interaction.response.send_message(embed=embed)
        await self._send_log(interaction.guild, embed)

    @app_commands.command(name="unwarn", description="Remove a specific warning by ID")
    @app_commands.default_permissions(manage_messages=True)
    async def unwarn(self, interaction: discord.Interaction, warn_id: int):
        removed = await db.remove_warning(warn_id, interaction.guild_id)
        if removed:
            await interaction.response.send_message(embed=success(f"Warning #{warn_id} has been removed."))
        else:
            await interaction.response.send_message(embed=error("Warning not found."), ephemeral=True)

    @app_commands.command(name="warnings", description="View warnings for a member")
    @app_commands.default_permissions(manage_messages=True)
    async def warnings(self, interaction: discord.Interaction, member: discord.Member):
        warns = await db.get_warnings(interaction.guild_id, member.id)
        if not warns:
            return await interaction.response.send_message(embed=success(f"{member.mention} has no warnings."))
        embed = discord.Embed(title=f"⚠️ Warnings for {member}", colour=config.COLOUR_WARNING)
        for w in warns[:15]:
            embed.add_field(
                name=f"#{w['id']} — <t:{w['timestamp']}:R>",
                value=f"**Reason:** {w['reason']}\n**By:** <@{w['mod_id']}>",
                inline=False,
            )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"Total: {len(warns)} warnings")
        await interaction.response.send_message(embed=embed)

    @commands.command(name="warn")
    @commands.has_permissions(manage_messages=True)
    async def warn_prefix(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        warn_id = await db.add_warning(ctx.guild.id, member.id, ctx.author.id, reason)
        total = len(await db.get_warnings(ctx.guild.id, member.id))
        await ctx.send(embed=mod_log("Member Warned", member, ctx.author, reason, config.COLOUR_WARNING,
                                     **{"Warn ID": warn_id, "Total": total}))

    @commands.command(name="warnings", aliases=["warnlist"])
    @commands.has_permissions(manage_messages=True)
    async def warnings_prefix(self, ctx, member: discord.Member):
        warns = await db.get_warnings(ctx.guild.id, member.id)
        embed = discord.Embed(title=f"Warnings for {member}", colour=config.COLOUR_WARNING)
        for w in warns[:10]:
            embed.add_field(name=f"#{w['id']}", value=f"{w['reason']} — <@{w['mod_id']}>", inline=False)
        await ctx.send(embed=embed)

    # ── Purge ─────────────────────────────────────────────────────────────────

    @app_commands.command(name="purge", description="Delete multiple messages")
    @app_commands.describe(amount="Number of messages to delete (1–200)")
    @app_commands.default_permissions(manage_messages=True)
    async def purge(self, interaction: discord.Interaction, amount: int, member: discord.Member = None):
        if not 1 <= amount <= 200:
            return await interaction.response.send_message(embed=error("Amount must be between 1 and 200."), ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        check = (lambda m: m.author == member) if member else None
        deleted = await interaction.channel.purge(limit=amount, check=check)
        await interaction.followup.send(embed=success(f"Deleted **{len(deleted)}** messages."), ephemeral=True)

    @commands.command(name="purge", aliases=["clear"])
    @commands.has_permissions(manage_messages=True)
    async def purge_prefix(self, ctx, amount: int = 10, member: discord.Member = None):
        await ctx.message.delete()
        check = (lambda m: m.author == member) if member else None
        deleted = await ctx.channel.purge(limit=amount, check=check)
        msg = await ctx.send(embed=success(f"Deleted **{len(deleted)}** messages."))
        await asyncio.sleep(3)
        await msg.delete()

    # ── Lock / Unlock ─────────────────────────────────────────────────────────

    @app_commands.command(name="lock", description="Lock a channel")
    @app_commands.default_permissions(manage_channels=True)
    async def lock(self, interaction: discord.Interaction, channel: discord.TextChannel = None, reason: str = "No reason"):
        ch = channel or interaction.channel
        overwrite = ch.overwrites_for(interaction.guild.default_role)
        overwrite.send_messages = False
        await ch.set_permissions(interaction.guild.default_role, overwrite=overwrite, reason=reason)
        await interaction.response.send_message(embed=success(f"🔒 {ch.mention} has been locked.\n**Reason:** {reason}"))

    @app_commands.command(name="unlock", description="Unlock a channel")
    @app_commands.default_permissions(manage_channels=True)
    async def unlock(self, interaction: discord.Interaction, channel: discord.TextChannel = None, reason: str = "No reason"):
        ch = channel or interaction.channel
        overwrite = ch.overwrites_for(interaction.guild.default_role)
        overwrite.send_messages = None
        await ch.set_permissions(interaction.guild.default_role, overwrite=overwrite, reason=reason)
        await interaction.response.send_message(embed=success(f"🔓 {ch.mention} has been unlocked.\n**Reason:** {reason}"))

    @commands.command(name="lock")
    @commands.has_permissions(manage_channels=True)
    async def lock_prefix(self, ctx, channel: discord.TextChannel = None, *, reason: str = "No reason"):
        ch = channel or ctx.channel
        overwrite = ch.overwrites_for(ctx.guild.default_role)
        overwrite.send_messages = False
        await ch.set_permissions(ctx.guild.default_role, overwrite=overwrite)
        await ctx.send(embed=success(f"🔒 {ch.mention} locked. **Reason:** {reason}"))

    @commands.command(name="unlock")
    @commands.has_permissions(manage_channels=True)
    async def unlock_prefix(self, ctx, channel: discord.TextChannel = None, *, reason: str = "No reason"):
        ch = channel or ctx.channel
        overwrite = ch.overwrites_for(ctx.guild.default_role)
        overwrite.send_messages = None
        await ch.set_permissions(ctx.guild.default_role, overwrite=overwrite)
        await ctx.send(embed=success(f"🔓 {ch.mention} unlocked."))

    # ── Slowmode ──────────────────────────────────────────────────────────────

    @app_commands.command(name="slowmode", description="Set slowmode on a channel")
    @app_commands.describe(seconds="0 to disable, max 21600")
    @app_commands.default_permissions(manage_channels=True)
    async def slowmode(self, interaction: discord.Interaction, seconds: int, channel: discord.TextChannel = None):
        ch = channel or interaction.channel
        await ch.edit(slowmode_delay=max(0, min(seconds, 21600)))
        if seconds == 0:
            await interaction.response.send_message(embed=success(f"Slowmode disabled in {ch.mention}."))
        else:
            await interaction.response.send_message(embed=success(f"Slowmode set to **{seconds}s** in {ch.mention}."))

    @commands.command(name="slowmode")
    @commands.has_permissions(manage_channels=True)
    async def slowmode_prefix(self, ctx, seconds: int, channel: discord.TextChannel = None):
        ch = channel or ctx.channel
        await ch.edit(slowmode_delay=max(0, min(seconds, 21600)))
        await ctx.send(embed=success(f"Slowmode set to **{seconds}s** in {ch.mention}."))

    # ── Nickname ──────────────────────────────────────────────────────────────

    @app_commands.command(name="nickname", description="Change a member's nickname")
    @app_commands.default_permissions(manage_nicknames=True)
    async def nickname(self, interaction: discord.Interaction, member: discord.Member, nickname: str = None):
        old = member.display_name
        await member.edit(nick=nickname)
        embed = success(
            f"Changed **{old}**'s nickname to **{nickname or member.name}**.",
            "Nickname Changed"
        )
        await interaction.response.send_message(embed=embed)

    # ── Add/Remove Role ───────────────────────────────────────────────────────

    @app_commands.command(name="addrole", description="Add a role to a member")
    @app_commands.default_permissions(manage_roles=True)
    async def addrole(self, interaction: discord.Interaction, member: discord.Member, role: discord.Role):
        if role in member.roles:
            return await interaction.response.send_message(embed=error("Member already has that role."), ephemeral=True)
        await member.add_roles(role, reason=f"Added by {interaction.user}")
        await interaction.response.send_message(embed=success(f"Added {role.mention} to {member.mention}."))

    @app_commands.command(name="removerole", description="Remove a role from a member")
    @app_commands.default_permissions(manage_roles=True)
    async def removerole(self, interaction: discord.Interaction, member: discord.Member, role: discord.Role):
        if role not in member.roles:
            return await interaction.response.send_message(embed=error("Member doesn't have that role."), ephemeral=True)
        await member.remove_roles(role, reason=f"Removed by {interaction.user}")
        await interaction.response.send_message(embed=success(f"Removed {role.mention} from {member.mention}."))

    @app_commands.command(name="massrole", description="Add or remove a role from all members")
    @app_commands.describe(action="add or remove", role="Target role")
    @app_commands.default_permissions(manage_roles=True)
    async def massrole(self, interaction: discord.Interaction, action: str, role: discord.Role):
        if action.lower() not in ("add", "remove"):
            return await interaction.response.send_message(embed=error("Action must be `add` or `remove`."), ephemeral=True)
        await interaction.response.defer(thinking=True)
        count = 0
        for member in interaction.guild.members:
            if member.bot:
                continue
            try:
                if action.lower() == "add" and role not in member.roles:
                    await member.add_roles(role)
                    count += 1
                elif action.lower() == "remove" and role in member.roles:
                    await member.remove_roles(role)
                    count += 1
            except Exception:
                pass
        await interaction.followup.send(embed=success(f"{action.capitalize()}ed {role.mention} for **{count}** members."))

    # ── Snipe ─────────────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        await db.execute(
            "INSERT OR REPLACE INTO snipe (guild_id, channel_id, user_id, content, timestamp) VALUES (?,?,?,?,?)",
            (message.guild.id, message.channel.id, message.author.id, message.content or "[no text content]", int(time.time())),
        )

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if before.author.bot or not before.guild or before.content == after.content:
            return
        await db.execute(
            "INSERT OR REPLACE INTO edit_snipe (guild_id, channel_id, user_id, before_content, after_content, timestamp) VALUES (?,?,?,?,?,?)",
            (before.guild.id, before.channel.id, before.author.id, before.content, after.content, int(time.time())),
        )

    @commands.command(name="snipe")
    async def snipe_cmd(self, ctx):
        row = await db.fetchone(
            "SELECT * FROM snipe WHERE guild_id=? AND channel_id=?", (ctx.guild.id, ctx.channel.id)
        )
        if not row:
            return await ctx.send(embed=error("Nothing to snipe in this channel."))
        user = ctx.guild.get_member(row["user_id"]) or f"<@{row['user_id']}>"
        embed = discord.Embed(description=row["content"], colour=config.COLOUR_PRIMARY)
        embed.set_author(name=str(user), icon_url=user.display_avatar.url if isinstance(user, discord.Member) else None)
        embed.set_footer(text=f"Deleted <t:{row['timestamp']}:R>")
        await ctx.send(embed=embed)

    @commands.command(name="editsnipe", aliases=["esnipe"])
    async def editsnipe_cmd(self, ctx):
        row = await db.fetchone(
            "SELECT * FROM edit_snipe WHERE guild_id=? AND channel_id=?", (ctx.guild.id, ctx.channel.id)
        )
        if not row:
            return await ctx.send(embed=error("Nothing to edit-snipe in this channel."))
        user = ctx.guild.get_member(row["user_id"]) or f"<@{row['user_id']}>"
        embed = discord.Embed(colour=config.COLOUR_PRIMARY)
        embed.add_field(name="Before", value=row["before_content"], inline=False)
        embed.add_field(name="After", value=row["after_content"], inline=False)
        embed.set_author(name=str(user))
        embed.set_footer(text=f"Edited <t:{row['timestamp']}:R>")
        await ctx.send(embed=embed)

    # ── Jail / Unjail ─────────────────────────────────────────────────────────

    @app_commands.command(name="jail", description="Jail a member (restricts them to the jail channel)")
    @app_commands.default_permissions(manage_roles=True)
    async def jail(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        row = await db.get_guild(interaction.guild_id)
        jail_role_id = row["jail_role"] if row else None
        if not jail_role_id:
            return await interaction.response.send_message(embed=error("No jail role configured. Use `/setjailrole` first."), ephemeral=True)
        jail_role = interaction.guild.get_role(jail_role_id)
        if not jail_role:
            return await interaction.response.send_message(embed=error("Jail role not found."), ephemeral=True)
        saved_roles = json.dumps([r.id for r in member.roles if r != interaction.guild.default_role])
        await db.execute(
            "INSERT OR REPLACE INTO afk (guild_id, user_id, reason, timestamp) VALUES (?,?,?,?)",
            (interaction.guild_id, member.id, saved_roles, int(time.time())),
        )
        await member.edit(roles=[jail_role], reason=f"Jailed by {interaction.user}: {reason}")
        embed = mod_log("Member Jailed", member, interaction.user, reason, config.COLOUR_ERROR)
        await interaction.response.send_message(embed=embed)
        await self._send_log(interaction.guild, embed)

    @app_commands.command(name="unjail", description="Release a member from jail")
    @app_commands.default_permissions(manage_roles=True)
    async def unjail(self, interaction: discord.Interaction, member: discord.Member, reason: str = "Released from jail"):
        row = await db.fetchone(
            "SELECT reason FROM afk WHERE guild_id=? AND user_id=?",
            (interaction.guild_id, member.id),
        )
        if not row:
            return await interaction.response.send_message(embed=error("Member is not jailed."), ephemeral=True)
        saved_role_ids = json.loads(row["reason"])
        roles = [interaction.guild.get_role(rid) for rid in saved_role_ids if interaction.guild.get_role(rid)]
        await member.edit(roles=roles, reason=f"Unjailed by {interaction.user}: {reason}")
        await db.execute(
            "DELETE FROM afk WHERE guild_id=? AND user_id=?",
            (interaction.guild_id, member.id),
        )
        embed = mod_log("Member Released from Jail", member, interaction.user, reason, config.COLOUR_SUCCESS)
        await interaction.response.send_message(embed=embed)
        await self._send_log(interaction.guild, embed)

    # ── Setup commands ────────────────────────────────────────────────────────

    @app_commands.command(name="setprefix", description="Change the bot prefix")
    @app_commands.default_permissions(administrator=True)
    async def setprefix(self, interaction: discord.Interaction, prefix: str):
        await db.get_guild(interaction.guild_id)
        await db.set_guild(interaction.guild_id, prefix=prefix)
        await interaction.response.send_message(embed=success(f"Prefix updated to `{prefix}`."))

    @app_commands.command(name="setmodlog", description="Set the moderation log channel")
    @app_commands.default_permissions(administrator=True)
    async def setmodlog(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await db.get_guild(interaction.guild_id)
        await db.set_guild(interaction.guild_id, mod_log=channel.id)
        await interaction.response.send_message(embed=success(f"Mod log set to {channel.mention}."))

    @app_commands.command(name="setmuterole", description="Set the mute role")
    @app_commands.default_permissions(administrator=True)
    async def setmuterole(self, interaction: discord.Interaction, role: discord.Role):
        await db.get_guild(interaction.guild_id)
        await db.set_guild(interaction.guild_id, mute_role=role.id)
        await interaction.response.send_message(embed=success(f"Mute role set to {role.mention}."))

    @app_commands.command(name="setjailrole", description="Set the jail role")
    @app_commands.default_permissions(administrator=True)
    async def setjailrole(self, interaction: discord.Interaction, role: discord.Role):
        await db.get_guild(interaction.guild_id)
        await db.set_guild(interaction.guild_id, jail_role=role.id)
        await interaction.response.send_message(embed=success(f"Jail role set to {role.mention}."))


async def setup(bot):
    await bot.add_cog(Moderation(bot))
