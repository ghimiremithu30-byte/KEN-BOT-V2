"""
Ken Bot V2 – AutoMod Cog
Anti-spam, anti-link, anti-invite, anti-scam, anti-mass-mention,
anti-caps, bad-word filter, anti-ghost-ping, anti-duplicate.
"""

import re
import json
import time
from collections import defaultdict, deque

import discord
from discord import app_commands
from discord.ext import commands

import config
from database import db
from utils.embeds import warning


INVITE_RE   = re.compile(r"discord(?:\.gg|app\.com\/invite|\.com\/invite)\/\S+", re.IGNORECASE)
URL_RE      = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
SCAM_WORDS  = ["free nitro", "steam gift", "click here to claim", "bit.ly/nitro", "discordgift.site"]


class AutoMod(commands.Cog, name="AutoMod"):
    """🚫 Automatic moderation system."""

    def __init__(self, bot):
        self.bot = bot
        # {guild_id: {user_id: deque(timestamps)}}
        self._spam_tracker: dict = defaultdict(lambda: defaultdict(deque))
        # {guild_id: {user_id: list(messages)}}
        self._duplicate_tracker: dict = defaultdict(lambda: defaultdict(list))
        # {guild_id: {user_id: last_message}}
        self._last_msg: dict = defaultdict(dict)

    # ── Config helper ─────────────────────────────────────────────────────────

    async def _cfg(self, guild_id: int):
        return await db.fetchone("SELECT * FROM automod_config WHERE guild_id=?", (guild_id,))

    async def _ensure_cfg(self, guild_id: int):
        await db.execute("INSERT OR IGNORE INTO automod_config (guild_id) VALUES (?)", (guild_id,))

    async def _is_exempt(self, cfg, member: discord.Member, channel: discord.TextChannel) -> bool:
        if member.guild_permissions.manage_messages:
            return True
        wl_roles = json.loads(cfg["whitelist_roles"] or "[]")
        wl_channels = json.loads(cfg["whitelist_channels"] or "[]")
        if channel.id in wl_channels:
            return True
        if any(r.id in wl_roles for r in member.roles):
            return True
        return False

    async def _delete_warn(self, message: discord.Message, reason: str):
        try:
            await message.delete()
        except Exception:
            pass
        embed = warning(f"{message.author.mention}, {reason}", "AutoMod")
        try:
            msg = await message.channel.send(embed=embed, delete_after=6)
        except Exception:
            pass

        # Log to automod log channel
        cfg = await self._cfg(message.guild.id)
        if cfg and cfg["log_channel"]:
            ch = message.guild.get_channel(cfg["log_channel"])
            if ch:
                log_embed = discord.Embed(
                    title="🚫 AutoMod Action",
                    colour=config.COLOUR_WARNING,
                )
                log_embed.add_field(name="User", value=f"{message.author.mention} (`{message.author.id}`)")
                log_embed.add_field(name="Channel", value=message.channel.mention)
                log_embed.add_field(name="Reason", value=reason, inline=False)
                log_embed.add_field(name="Content", value=f"```{message.content[:500]}```", inline=False)
                log_embed.timestamp = discord.utils.utcnow()
                try:
                    await ch.send(embed=log_embed)
                except Exception:
                    pass

    # ── Main listener ─────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild or not message.content:
            return
        if not isinstance(message.author, discord.Member):
            return

        cfg = await self._cfg(message.guild.id)
        if not cfg:
            return
        if await self._is_exempt(cfg, message.author, message.channel):
            return

        content  = message.content
        guild_id = message.guild.id
        user_id  = message.author.id
        now      = time.time()

        # ── Anti Spam ────────────────────────────────────────────────────────
        if cfg["anti_spam"]:
            dq = self._spam_tracker[guild_id][user_id]
            dq.append(now)
            cutoff = now - config.SPAM_WINDOW
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= config.SPAM_THRESHOLD:
                dq.clear()
                return await self._delete_warn(message, "you are sending messages too fast (anti-spam).")

        # ── Anti Link ────────────────────────────────────────────────────────
        if cfg["anti_link"] and URL_RE.search(content):
            return await self._delete_warn(message, "links are not allowed here.")

        # ── Anti Invite ──────────────────────────────────────────────────────
        if cfg["anti_invite"] and INVITE_RE.search(content):
            return await self._delete_warn(message, "Discord invites are not allowed.")

        # ── Anti Scam ────────────────────────────────────────────────────────
        if cfg["anti_scam"] and any(w in content.lower() for w in SCAM_WORDS):
            return await self._delete_warn(message, "potential scam detected – message removed.")

        # ── Anti Mass Mention ────────────────────────────────────────────────
        if cfg["anti_mass_mention"] and len(message.mentions) >= config.MASS_MENTION_LIMIT:
            return await self._delete_warn(message, f"too many mentions (max {config.MASS_MENTION_LIMIT}).")

        # ── Anti Caps ────────────────────────────────────────────────────────
        if cfg["anti_caps"] and len(content) > 15:
            caps_ratio = sum(1 for c in content if c.isupper()) / max(len(content), 1)
            if caps_ratio >= config.CAPS_THRESHOLD:
                return await self._delete_warn(message, "too many capital letters.")

        # ── Bad Word Filter ──────────────────────────────────────────────────
        bad_words = json.loads(cfg["bad_words"] or "[]")
        if bad_words:
            lower = content.lower()
            if any(re.search(rf"\b{re.escape(w)}\b", lower) for w in bad_words):
                return await self._delete_warn(message, "your message contained a prohibited word.")

        # ── Anti Duplicate ───────────────────────────────────────────────────
        if cfg["anti_duplicate"]:
            hist = self._duplicate_tracker[guild_id][user_id]
            hist.append(content)
            if len(hist) > config.DUPLICATE_THRESHOLD:
                hist.pop(0)
            if len(hist) == config.DUPLICATE_THRESHOLD and len(set(hist)) == 1:
                hist.clear()
                return await self._delete_warn(message, "please don't send duplicate messages.")

        # Update last message for ghost ping tracking
        self._last_msg[guild_id][user_id] = message

    # ── Ghost ping listener ───────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        cfg = await self._cfg(message.guild.id)
        if not cfg or not cfg["anti_ghost_ping"]:
            return
        if message.mentions:
            embed = discord.Embed(
                title="👻 Ghost Ping Detected",
                description=(
                    f"{message.author.mention} ghost-pinged "
                    f"{', '.join(m.mention for m in message.mentions[:5])}"
                ),
                colour=config.COLOUR_WARNING,
            )
            embed.set_footer(text=f"Original content: {message.content[:200]}")
            try:
                await message.channel.send(embed=embed, delete_after=15)
            except Exception:
                pass

    # ── Slash commands ────────────────────────────────────────────────────────

    automod_group = app_commands.Group(
        name="automod",
        description="AutoMod configuration",
        default_permissions=discord.Permissions(manage_guild=True),
    )

    @automod_group.command(name="toggle", description="Toggle an automod module")
    @app_commands.describe(module="Module name", enabled="True to enable")
    async def automod_toggle(self, interaction: discord.Interaction, module: str, enabled: bool):
        valid = [
            "anti_spam", "anti_link", "anti_invite", "anti_scam",
            "anti_mass_mention", "anti_caps", "anti_ghost_ping", "anti_duplicate",
        ]
        if module not in valid:
            return await interaction.response.send_message(
                f"Invalid module. Valid options: `{'`, `'.join(valid)}`", ephemeral=True
            )
        await self._ensure_cfg(interaction.guild_id)
        await db.execute(
            f"UPDATE automod_config SET {module}=? WHERE guild_id=?",
            (1 if enabled else 0, interaction.guild_id),
        )
        state = "enabled ✅" if enabled else "disabled ❌"
        await interaction.response.send_message(f"`{module}` is now **{state}**.")

    @automod_group.command(name="badword", description="Add or remove a bad word")
    async def automod_badword(self, interaction: discord.Interaction, action: str, word: str):
        await self._ensure_cfg(interaction.guild_id)
        cfg = await self._cfg(interaction.guild_id)
        words = json.loads(cfg["bad_words"] if cfg else "[]")
        if action.lower() == "add":
            if word.lower() not in words:
                words.append(word.lower())
            msg = f"Added `{word}` to the bad word list."
        elif action.lower() == "remove":
            words = [w for w in words if w != word.lower()]
            msg = f"Removed `{word}` from the bad word list."
        else:
            return await interaction.response.send_message("Action must be `add` or `remove`.", ephemeral=True)
        await db.execute(
            "UPDATE automod_config SET bad_words=? WHERE guild_id=?",
            (json.dumps(words), interaction.guild_id),
        )
        await interaction.response.send_message(msg)

    @automod_group.command(name="setlog", description="Set the automod log channel")
    async def automod_setlog(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await self._ensure_cfg(interaction.guild_id)
        await db.execute(
            "UPDATE automod_config SET log_channel=? WHERE guild_id=?",
            (channel.id, interaction.guild_id),
        )
        await interaction.response.send_message(f"AutoMod log channel set to {channel.mention}.")

    @automod_group.command(name="whitelist", description="Whitelist a role or channel")
    async def automod_whitelist(self, interaction: discord.Interaction, action: str,
                                role: discord.Role = None, channel: discord.TextChannel = None):
        if not role and not channel:
            return await interaction.response.send_message("Provide a role or channel.", ephemeral=True)
        await self._ensure_cfg(interaction.guild_id)
        cfg = await self._cfg(interaction.guild_id)
        if role:
            wl = json.loads(cfg["whitelist_roles"] or "[]")
            if action == "add" and role.id not in wl:
                wl.append(role.id)
            elif action == "remove":
                wl = [rid for rid in wl if rid != role.id]
            await db.execute(
                "UPDATE automod_config SET whitelist_roles=? WHERE guild_id=?",
                (json.dumps(wl), interaction.guild_id),
            )
            await interaction.response.send_message(f"{action.capitalize()}ed {role.mention} {'to' if action=='add' else 'from'} role whitelist.")
        if channel:
            wl = json.loads(cfg["whitelist_channels"] or "[]")
            if action == "add" and channel.id not in wl:
                wl.append(channel.id)
            elif action == "remove":
                wl = [cid for cid in wl if cid != channel.id]
            await db.execute(
                "UPDATE automod_config SET whitelist_channels=? WHERE guild_id=?",
                (json.dumps(wl), interaction.guild_id),
            )
            await interaction.response.send_message(f"{action.capitalize()}ed {channel.mention} {'to' if action=='add' else 'from'} channel whitelist.")

    @automod_group.command(name="status", description="View automod configuration")
    async def automod_status(self, interaction: discord.Interaction):
        cfg = await self._cfg(interaction.guild_id)
        if not cfg:
            return await interaction.response.send_message("AutoMod not configured yet.", ephemeral=True)
        embed = discord.Embed(title="🚫 AutoMod Status", colour=config.COLOUR_PRIMARY)
        modules = {
            "Anti Spam": cfg["anti_spam"], "Anti Link": cfg["anti_link"],
            "Anti Invite": cfg["anti_invite"], "Anti Scam": cfg["anti_scam"],
            "Anti Mass Mention": cfg["anti_mass_mention"], "Anti Caps": cfg["anti_caps"],
            "Anti Ghost Ping": cfg["anti_ghost_ping"], "Anti Duplicate": cfg["anti_duplicate"],
        }
        for name, val in modules.items():
            embed.add_field(name=name, value="✅" if val else "❌", inline=True)
        bad_words = json.loads(cfg["bad_words"] or "[]")
        embed.add_field(name="Bad Words", value=f"`{len(bad_words)}` words filtered", inline=False)
        if cfg["log_channel"]:
            embed.add_field(name="Log Channel", value=f"<#{cfg['log_channel']}>", inline=True)
        await interaction.response.send_message(embed=embed)


async def setup(bot):
    await bot.add_cog(AutoMod(bot))
