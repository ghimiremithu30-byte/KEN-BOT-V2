"""
Ken Bot V2 – Anti-Nuke Cog
Tracks destructive guild events and punishes perpetrators that exceed thresholds.
"""

import time
import json
import asyncio
from collections import defaultdict, deque

import discord
from discord import app_commands
from discord.ext import commands

import config
from database import db
from utils.embeds import success, error


class AntiNuke(commands.Cog, name="Anti-Nuke"):
    """🛡️ Anti-nuke protection system."""

    def __init__(self, bot):
        self.bot = bot
        # {guild_id: {user_id: deque(timestamps)}}
        self._actions: dict = defaultdict(lambda: defaultdict(deque))

    # ── Helpers ───────────────────────────────────────────────────────────────

    async def _get_cfg(self, guild_id: int):
        row = await db.fetchone("SELECT * FROM antinuke_config WHERE guild_id=?", (guild_id,))
        return row

    async def _is_whitelisted(self, guild_id: int, user_id: int) -> bool:
        cfg = await self._get_cfg(guild_id)
        if not cfg:
            return True
        wl = json.loads(cfg["whitelist"] or "[]")
        return user_id in wl

    def _track(self, guild_id: int, user_id: int) -> int:
        """Record an action and return how many occurred within the window."""
        now = time.time()
        dq = self._actions[guild_id][user_id]
        dq.append(now)
        cutoff = now - config.ANTINUKE_WINDOW
        while dq and dq[0] < cutoff:
            dq.popleft()
        return len(dq)

    async def _punish(self, guild: discord.Guild, perpetrator: discord.Member | discord.User, action_name: str):
        cfg = await self._get_cfg(guild.id)
        if not cfg:
            return
        punishment = cfg["punishment"]

        # Alert owner
        alert_embed = discord.Embed(
            title="🚨 Anti-Nuke Alert",
            description=(
                f"**Action:** {action_name}\n"
                f"**Perpetrator:** {perpetrator.mention} (`{perpetrator.id}`)\n"
                f"**Punishment:** {punishment}"
            ),
            colour=config.COLOUR_ERROR,
        )

        if punishment == "ban":
            try:
                await guild.ban(perpetrator, reason=f"[Anti-Nuke] {action_name}")
            except Exception:
                pass
        elif punishment == "kick":
            try:
                m = guild.get_member(perpetrator.id)
                if m:
                    await m.kick(reason=f"[Anti-Nuke] {action_name}")
            except Exception:
                pass
        elif punishment == "strip":
            try:
                m = guild.get_member(perpetrator.id)
                if m:
                    roles = [r for r in m.roles if not r.managed and r != guild.default_role]
                    await m.remove_roles(*roles, reason=f"[Anti-Nuke] {action_name}")
            except Exception:
                pass

        # DM owner
        try:
            owner = guild.owner
            if owner:
                await owner.send(embed=alert_embed)
        except Exception:
            pass

    async def _check(self, guild: discord.Guild, user_id: int, action_name: str, enabled_col: str):
        cfg = await self._get_cfg(guild.id)
        if not cfg or not cfg["enabled"] or not cfg[enabled_col]:
            return
        if await self._is_whitelisted(guild.id, user_id):
            return
        count = self._track(guild.id, user_id)
        if count >= config.ANTINUKE_THRESHOLD:
            # Flush counter to avoid repeated triggers
            self._actions[guild.id][user_id].clear()
            user = guild.get_member(user_id) or discord.Object(id=user_id)
            await self._punish(guild, user, action_name)

    # ── Audit log reader ──────────────────────────────────────────────────────

    async def _last_audit(self, guild: discord.Guild, action: discord.AuditLogAction):
        """Return (user_id, ) of the most recent audit log entry for an action."""
        try:
            async for entry in guild.audit_logs(limit=1, action=action):
                return entry.user_id
        except Exception:
            return None

    # ── Listeners ─────────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        uid = await self._last_audit(guild, discord.AuditLogAction.ban)
        if uid and uid != self.bot.user.id:
            await self._check(guild, uid, "Mass Ban", "anti_ban")

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        uid = await self._last_audit(member.guild, discord.AuditLogAction.kick)
        if uid and uid != self.bot.user.id:
            await self._check(member.guild, uid, "Mass Kick", "anti_kick")

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            uid = await self._last_audit(member.guild, discord.AuditLogAction.bot_add)
            if uid and uid != self.bot.user.id:
                await self._check(member.guild, uid, "Bot Add", "anti_bot_add")

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel):
        uid = await self._last_audit(channel.guild, discord.AuditLogAction.channel_create)
        if uid and uid != self.bot.user.id:
            await self._check(channel.guild, uid, "Mass Channel Create", "anti_channel_create")

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        uid = await self._last_audit(channel.guild, discord.AuditLogAction.channel_delete)
        if uid and uid != self.bot.user.id:
            await self._check(channel.guild, uid, "Mass Channel Delete", "anti_channel_delete")

    @commands.Cog.listener()
    async def on_guild_channel_update(self, before: discord.abc.GuildChannel, after: discord.abc.GuildChannel):
        uid = await self._last_audit(before.guild, discord.AuditLogAction.channel_update)
        if uid and uid != self.bot.user.id:
            await self._check(before.guild, uid, "Mass Channel Update", "anti_channel_update")

    @commands.Cog.listener()
    async def on_guild_role_create(self, role: discord.Role):
        uid = await self._last_audit(role.guild, discord.AuditLogAction.role_create)
        if uid and uid != self.bot.user.id:
            await self._check(role.guild, uid, "Mass Role Create", "anti_role_create")

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role: discord.Role):
        uid = await self._last_audit(role.guild, discord.AuditLogAction.role_delete)
        if uid and uid != self.bot.user.id:
            await self._check(role.guild, uid, "Mass Role Delete", "anti_role_delete")

    @commands.Cog.listener()
    async def on_guild_role_update(self, before: discord.Role, after: discord.Role):
        if before.permissions == after.permissions:
            return
        uid = await self._last_audit(before.guild, discord.AuditLogAction.role_update)
        if uid and uid != self.bot.user.id:
            await self._check(before.guild, uid, "Role Permission Update", "anti_role_update")

    @commands.Cog.listener()
    async def on_webhooks_update(self, channel: discord.TextChannel):
        uid = await self._last_audit(channel.guild, discord.AuditLogAction.webhook_create)
        if uid and uid != self.bot.user.id:
            await self._check(channel.guild, uid, "Webhook Create", "anti_webhook_create")

    @commands.Cog.listener()
    async def on_guild_emojis_update(self, guild: discord.Guild, before, after):
        removed = set(e.id for e in before) - set(e.id for e in after)
        if removed:
            uid = await self._last_audit(guild, discord.AuditLogAction.emoji_delete)
            if uid and uid != self.bot.user.id:
                await self._check(guild, uid, "Mass Emoji Delete", "anti_emoji_delete")

    @commands.Cog.listener()
    async def on_guild_stickers_update(self, guild: discord.Guild, before, after):
        removed = set(s.id for s in before) - set(s.id for s in after)
        if removed:
            uid = await self._last_audit(guild, discord.AuditLogAction.sticker_delete)
            if uid and uid != self.bot.user.id:
                await self._check(guild, uid, "Mass Sticker Delete", "anti_sticker_delete")

    @commands.Cog.listener()
    async def on_guild_update(self, before: discord.Guild, after: discord.Guild):
        if before.vanity_url_code != after.vanity_url_code:
            uid = await self._last_audit(before, discord.AuditLogAction.guild_update)
            if uid and uid != self.bot.user.id:
                await self._check(before, uid, "Vanity Change", "anti_vanity")

    # ── Slash Commands ────────────────────────────────────────────────────────

    antinuke_group = app_commands.Group(name="antinuke", description="Anti-nuke management", default_permissions=discord.Permissions(administrator=True))

    @antinuke_group.command(name="enable", description="Enable anti-nuke protection")
    async def antinuke_enable(self, interaction: discord.Interaction):
        await db.execute(
            "INSERT OR IGNORE INTO antinuke_config (guild_id) VALUES (?)", (interaction.guild_id,)
        )
        await db.execute(
            "UPDATE antinuke_config SET enabled=1 WHERE guild_id=?", (interaction.guild_id,)
        )
        await interaction.response.send_message(embed=success("✅ Anti-nuke is now **enabled**!"))

    @antinuke_group.command(name="disable", description="Disable anti-nuke protection")
    async def antinuke_disable(self, interaction: discord.Interaction):
        await db.execute(
            "UPDATE antinuke_config SET enabled=0 WHERE guild_id=?", (interaction.guild_id,)
        )
        await interaction.response.send_message(embed=success("Anti-nuke is now **disabled**."))

    @antinuke_group.command(name="punishment", description="Set punishment: ban, kick, or strip")
    async def antinuke_punishment(self, interaction: discord.Interaction, punishment: str):
        if punishment not in ("ban", "kick", "strip"):
            return await interaction.response.send_message(embed=error("Choose: `ban`, `kick`, or `strip`."), ephemeral=True)
        await db.execute(
            "UPDATE antinuke_config SET punishment=? WHERE guild_id=?",
            (punishment, interaction.guild_id),
        )
        await interaction.response.send_message(embed=success(f"Punishment set to **{punishment}**."))

    @antinuke_group.command(name="whitelist", description="Add or remove a user from the whitelist")
    async def antinuke_whitelist(self, interaction: discord.Interaction, member: discord.Member, action: str = "add"):
        cfg = await db.fetchone("SELECT whitelist FROM antinuke_config WHERE guild_id=?", (interaction.guild_id,))
        wl = json.loads(cfg["whitelist"] if cfg else "[]")
        if action.lower() == "add":
            if member.id not in wl:
                wl.append(member.id)
            msg = f"{member.mention} added to whitelist."
        else:
            wl = [uid for uid in wl if uid != member.id]
            msg = f"{member.mention} removed from whitelist."
        await db.execute(
            "UPDATE antinuke_config SET whitelist=? WHERE guild_id=?",
            (json.dumps(wl), interaction.guild_id),
        )
        await interaction.response.send_message(embed=success(msg))

    @antinuke_group.command(name="status", description="View anti-nuke configuration")
    async def antinuke_status(self, interaction: discord.Interaction):
        cfg = await db.fetchone("SELECT * FROM antinuke_config WHERE guild_id=?", (interaction.guild_id,))
        if not cfg:
            return await interaction.response.send_message(embed=error("Anti-nuke not configured for this server."), ephemeral=True)
        wl = json.loads(cfg["whitelist"] or "[]")
        embed = discord.Embed(title="🛡️ Anti-Nuke Status", colour=config.COLOUR_PRIMARY)
        embed.add_field(name="Enabled", value="✅ Yes" if cfg["enabled"] else "❌ No", inline=True)
        embed.add_field(name="Punishment", value=cfg["punishment"].capitalize(), inline=True)
        embed.add_field(name="Whitelist", value=", ".join(f"<@{uid}>" for uid in wl) or "None", inline=False)
        for col, label in [
            ("anti_ban", "Anti Ban"), ("anti_kick", "Anti Kick"), ("anti_bot_add", "Anti Bot Add"),
            ("anti_channel_create", "Anti Ch Create"), ("anti_channel_delete", "Anti Ch Delete"),
            ("anti_role_create", "Anti Role Create"), ("anti_role_delete", "Anti Role Delete"),
            ("anti_webhook_create", "Anti Webhook"), ("anti_everyone", "Anti Everyone"),
            ("anti_vanity", "Anti Vanity"),
        ]:
            embed.add_field(name=label, value="✅" if cfg[col] else "❌", inline=True)
        await interaction.response.send_message(embed=embed)

    @antinuke_group.command(name="toggle", description="Toggle a specific anti-nuke module")
    async def antinuke_toggle(self, interaction: discord.Interaction, module: str):
        valid = [
            "anti_ban", "anti_kick", "anti_bot_add", "anti_channel_create", "anti_channel_delete",
            "anti_channel_update", "anti_role_create", "anti_role_delete", "anti_role_update",
            "anti_webhook_create", "anti_webhook_delete", "anti_webhook_update", "anti_emoji_delete",
            "anti_sticker_delete", "anti_server_update", "anti_everyone", "anti_prune",
            "anti_integration", "anti_vanity",
        ]
        if module not in valid:
            return await interaction.response.send_message(
                embed=error(f"Invalid module. Valid: `{'`, `'.join(valid)}`"), ephemeral=True
            )
        cfg = await db.fetchone(f"SELECT {module} FROM antinuke_config WHERE guild_id=?", (interaction.guild_id,))
        new_val = 0 if (cfg and cfg[module]) else 1
        await db.execute(
            f"UPDATE antinuke_config SET {module}=? WHERE guild_id=?",
            (new_val, interaction.guild_id),
        )
        state = "enabled" if new_val else "disabled"
        await interaction.response.send_message(embed=success(f"`{module}` is now **{state}**."))


async def setup(bot):
    await bot.add_cog(AntiNuke(bot))
