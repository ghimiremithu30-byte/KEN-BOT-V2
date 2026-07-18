"""
Ken Bot V2 – Utility Cog
help, ping, avatar, banner, userinfo, serverinfo, botinfo, roleinfo,
emojiinfo, invite, uptime, qr, calculator, reminder, afk, translate,
serverstats, autoresponder, reactionroles, autoreactions, customembeds
"""

import time
import io
import asyncio
import json
import math
import datetime

import discord
from discord import app_commands
from discord.ext import commands
import qrcode

import config
from database import db
from utils.embeds import success, error, info
from utils.helpers import humanise_seconds, parse_duration
from utils.paginator import Paginator
from views.modals import EmbedBuilderModal


class Utility(commands.Cog, name="Utility"):
    """🌍 Utility commands."""

    def __init__(self, bot):
        self.bot = bot
        self._afk_cache: dict = {}

    # ── Help ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="help", description="View all bot commands")
    async def help_cmd(self, interaction: discord.Interaction, cog_name: str = None):
        if cog_name:
            cog = self.bot.get_cog(cog_name)
            if not cog:
                return await interaction.response.send_message(embed=error(f"Cog `{cog_name}` not found."), ephemeral=True)
            cmds = cog.get_app_commands() + list(cog.get_commands())
            embed = discord.Embed(title=f"{cog.qualified_name} Commands", colour=config.COLOUR_PRIMARY)
            for cmd in cmds[:25]:
                embed.add_field(name=f"/{cmd.name}", value=getattr(cmd, "description", "No description"), inline=False)
            return await interaction.response.send_message(embed=embed)

        embeds = []
        for cog_name_key, cog in self.bot.cogs.items():
            slash_cmds = cog.get_app_commands()
            prefix_cmds = [c for c in cog.get_commands() if not isinstance(c, commands.Group)]
            if not slash_cmds and not prefix_cmds:
                continue
            embed = discord.Embed(title=cog.qualified_name, colour=config.COLOUR_PRIMARY)
            embed.description = getattr(cog, "__doc__", "") or ""
            lines = [f"`/{c.name}` — {c.description}" for c in slash_cmds[:12]]
            lines += [f"`{config.PREFIX}{c.name}` — {c.help or 'No description'}" for c in prefix_cmds[:5]]
            embed.add_field(name="Commands", value="\n".join(lines) or "*None*", inline=False)
            embeds.append(embed)

        if not embeds:
            return await interaction.response.send_message(embed=error("No commands found."))

        await interaction.response.send_message(embed=embeds[0], view=Paginator(embeds, interaction.user.id))

    @commands.command(name="help", aliases=["h"])
    async def help_prefix(self, ctx, *, cog_name: str = None):
        embed = discord.Embed(title="📚 Ken Bot V2 Help", colour=config.COLOUR_PRIMARY)
        for name, cog in self.bot.cogs.items():
            cmds = cog.get_commands()
            if cmds:
                embed.add_field(
                    name=name,
                    value=" ".join(f"`{c.name}`" for c in cmds[:8]),
                    inline=False,
                )
        embed.set_footer(text=f"Use /help or {config.PREFIX}help <cog> for more info")
        await ctx.send(embed=embed)

    # ── Ping ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="ping", description="Check bot latency")
    async def ping(self, interaction: discord.Interaction):
        ws = round(self.bot.latency * 1000)
        start = time.monotonic()
        await interaction.response.send_message("🏓 Pinging…")
        api = round((time.monotonic() - start) * 1000)
        embed = discord.Embed(title="🏓 Pong!", colour=config.COLOUR_SUCCESS)
        embed.add_field(name="WebSocket", value=f"`{ws}ms`", inline=True)
        embed.add_field(name="API", value=f"`{api}ms`", inline=True)
        embed.add_field(name="Status", value="✅ Online", inline=True)
        await interaction.edit_original_response(content=None, embed=embed)

    @commands.command(name="ping")
    async def ping_prefix(self, ctx):
        ws = round(ctx.bot.latency * 1000)
        await ctx.send(embed=discord.Embed(title="🏓 Pong!", description=f"Latency: `{ws}ms`", colour=config.COLOUR_SUCCESS))

    # ── Avatar ────────────────────────────────────────────────────────────────

    @app_commands.command(name="avatar", description="Get a member's avatar")
    async def avatar(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        formats = [f"[PNG]({target.display_avatar.replace(format='png').url})",
                   f"[JPG]({target.display_avatar.replace(format='jpg').url})",
                   f"[WebP]({target.display_avatar.replace(format='webp').url})"]
        embed = discord.Embed(title=f"🖼️ {target.display_name}'s Avatar", colour=config.COLOUR_PRIMARY)
        embed.description = " | ".join(formats)
        embed.set_image(url=target.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    # ── Banner ────────────────────────────────────────────────────────────────

    @app_commands.command(name="banner", description="Get a member's banner")
    async def banner(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        user = await self.bot.fetch_user(target.id)
        if not user.banner:
            return await interaction.response.send_message(embed=error("This user has no banner."), ephemeral=True)
        embed = discord.Embed(title=f"🖼️ {target.display_name}'s Banner", colour=config.COLOUR_PRIMARY)
        embed.set_image(url=user.banner.url)
        await interaction.response.send_message(embed=embed)

    # ── User Info ─────────────────────────────────────────────────────────────

    @app_commands.command(name="userinfo", description="View info about a member")
    async def userinfo(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        embed = discord.Embed(title=f"👤 {target}", colour=config.COLOUR_PRIMARY)
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="ID", value=f"`{target.id}`", inline=True)
        embed.add_field(name="Nickname", value=target.nick or "None", inline=True)
        embed.add_field(name="Bot", value="✅" if target.bot else "❌", inline=True)
        embed.add_field(name="Account Created", value=f"<t:{int(target.created_at.timestamp())}:R>", inline=True)
        embed.add_field(name="Joined Server", value=f"<t:{int(target.joined_at.timestamp())}:R>" if target.joined_at else "Unknown", inline=True)
        roles = [r.mention for r in reversed(target.roles) if not r.is_default()]
        embed.add_field(name=f"Roles ({len(roles)})", value=", ".join(roles[:10]) or "None", inline=False)
        embed.add_field(name="Top Role", value=target.top_role.mention, inline=True)
        badges = []
        if target.public_flags.staff:          badges.append("👮 Staff")
        if target.public_flags.partner:        badges.append("🤝 Partner")
        if target.public_flags.bug_hunter:     badges.append("🐛 Bug Hunter")
        if target.public_flags.early_supporter: badges.append("⭐ Early Supporter")
        if badges:
            embed.add_field(name="Badges", value=" ".join(badges), inline=False)
        await interaction.response.send_message(embed=embed)

    @commands.command(name="userinfo", aliases=["ui", "whois"])
    async def userinfo_prefix(self, ctx, member: discord.Member = None):
        target = member or ctx.author
        embed = discord.Embed(title=str(target), colour=config.COLOUR_PRIMARY)
        embed.add_field(name="ID", value=str(target.id))
        embed.add_field(name="Joined", value=f"<t:{int(target.joined_at.timestamp())}:R>" if target.joined_at else "?")
        await ctx.send(embed=embed)

    # ── Server Info ───────────────────────────────────────────────────────────

    @app_commands.command(name="serverinfo", description="View info about this server")
    async def serverinfo(self, interaction: discord.Interaction):
        g = interaction.guild
        embed = discord.Embed(title=f"🏠 {g.name}", colour=config.COLOUR_PRIMARY)
        if g.icon:
            embed.set_thumbnail(url=g.icon.url)
        embed.add_field(name="ID", value=f"`{g.id}`", inline=True)
        embed.add_field(name="Owner", value=g.owner.mention if g.owner else "Unknown", inline=True)
        embed.add_field(name="Created", value=f"<t:{int(g.created_at.timestamp())}:R>", inline=True)
        embed.add_field(name="Members", value=f"👥 {g.member_count:,}", inline=True)
        embed.add_field(name="Channels", value=f"💬 {len(g.text_channels)} text | 🔊 {len(g.voice_channels)} voice", inline=True)
        embed.add_field(name="Roles", value=str(len(g.roles)), inline=True)
        embed.add_field(name="Emojis", value=f"{len(g.emojis)}/{g.emoji_limit}", inline=True)
        embed.add_field(name="Boost Level", value=f"Level {g.premium_tier} ({g.premium_subscription_count} boosts)", inline=True)
        embed.add_field(name="Verification", value=str(g.verification_level).title(), inline=True)
        if g.vanity_url_code:
            embed.add_field(name="Vanity URL", value=f"discord.gg/{g.vanity_url_code}", inline=True)
        await interaction.response.send_message(embed=embed)

    # ── Bot Info ──────────────────────────────────────────────────────────────

    @app_commands.command(name="botinfo", description="View bot information")
    async def botinfo(self, interaction: discord.Interaction):
        import platform, psutil
        proc = psutil.Process()
        mem = proc.memory_info().rss / 1024 / 1024
        uptime = humanise_seconds(time.time() - self.bot.start_time)
        embed = discord.Embed(title="🤖 Ken Bot V2", colour=config.COLOUR_PRIMARY)
        embed.set_thumbnail(url=self.bot.user.display_avatar.url)
        embed.add_field(name="Servers", value=str(len(self.bot.guilds)), inline=True)
        embed.add_field(name="Users", value=str(sum(g.member_count for g in self.bot.guilds)), inline=True)
        embed.add_field(name="Latency", value=f"{round(self.bot.latency*1000)}ms", inline=True)
        embed.add_field(name="Uptime", value=uptime, inline=True)
        embed.add_field(name="Memory", value=f"{mem:.1f} MB", inline=True)
        embed.add_field(name="Python", value=platform.python_version(), inline=True)
        embed.add_field(name="discord.py", value=discord.__version__, inline=True)
        embed.add_field(name="Commands", value=str(len(self.bot.commands) + len(self.bot.tree.get_commands())), inline=True)
        await interaction.response.send_message(embed=embed)

    # ── Role Info ─────────────────────────────────────────────────────────────

    @app_commands.command(name="roleinfo", description="View info about a role")
    async def roleinfo(self, interaction: discord.Interaction, role: discord.Role):
        embed = discord.Embed(title=f"🏷️ {role.name}", colour=role.colour)
        embed.add_field(name="ID", value=f"`{role.id}`", inline=True)
        embed.add_field(name="Members", value=str(len(role.members)), inline=True)
        embed.add_field(name="Colour", value=str(role.colour), inline=True)
        embed.add_field(name="Mentionable", value="✅" if role.mentionable else "❌", inline=True)
        embed.add_field(name="Hoisted", value="✅" if role.hoist else "❌", inline=True)
        embed.add_field(name="Position", value=str(role.position), inline=True)
        embed.add_field(name="Created", value=f"<t:{int(role.created_at.timestamp())}:R>", inline=True)
        key_perms = [p.replace("_", " ").title() for p, v in role.permissions if v and p in
                     ("administrator", "manage_guild", "manage_channels", "manage_roles",
                      "kick_members", "ban_members", "manage_messages")]
        if key_perms:
            embed.add_field(name="Key Permissions", value=", ".join(key_perms), inline=False)
        await interaction.response.send_message(embed=embed)

    # ── Emoji Info ────────────────────────────────────────────────────────────

    @app_commands.command(name="emojiinfo", description="View info about a custom emoji")
    async def emojiinfo(self, interaction: discord.Interaction, emoji: str):
        try:
            eid = int(emoji.split(":")[-1].strip(">"))
            e = self.bot.get_emoji(eid)
        except Exception:
            return await interaction.response.send_message(embed=error("Invalid emoji."), ephemeral=True)
        if not e:
            return await interaction.response.send_message(embed=error("Emoji not found."), ephemeral=True)
        embed = discord.Embed(title=f"😀 {e.name}", colour=config.COLOUR_PRIMARY)
        embed.set_image(url=e.url)
        embed.add_field(name="ID", value=str(e.id))
        embed.add_field(name="Animated", value="✅" if e.animated else "❌")
        embed.add_field(name="Guild", value=e.guild.name if e.guild else "Unknown")
        await interaction.response.send_message(embed=embed)

    # ── Invite ────────────────────────────────────────────────────────────────

    @app_commands.command(name="invite", description="Get the bot's invite link")
    async def invite(self, interaction: discord.Interaction):
        perms = discord.Permissions(administrator=True)
        url = discord.utils.oauth_url(self.bot.user.id, permissions=perms)
        embed = discord.Embed(
            title="📨 Invite Ken Bot V2",
            description=f"[Click here to invite me]({url})\n[Support Server]({config.SUPPORT_SERVER})",
            colour=config.COLOUR_PRIMARY,
        )
        await interaction.response.send_message(embed=embed)

    # ── Uptime ────────────────────────────────────────────────────────────────

    @app_commands.command(name="uptime", description="View bot uptime")
    async def uptime(self, interaction: discord.Interaction):
        up = humanise_seconds(time.time() - self.bot.start_time)
        embed = discord.Embed(title="⏱️ Uptime", description=f"**{up}**", colour=config.COLOUR_SUCCESS)
        embed.add_field(name="Online since", value=f"<t:{int(self.bot.start_time)}:R>")
        await interaction.response.send_message(embed=embed)

    # ── QR Generator ─────────────────────────────────────────────────────────

    @app_commands.command(name="qr", description="Generate a QR code")
    async def qr(self, interaction: discord.Interaction, content: str):
        await interaction.response.defer()
        img = qrcode.make(content)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        file = discord.File(fp=buf, filename="qrcode.png")
        embed = discord.Embed(title="📷 QR Code", description=f"Content: `{content[:100]}`", colour=config.COLOUR_PRIMARY)
        embed.set_image(url="attachment://qrcode.png")
        await interaction.followup.send(embed=embed, file=file)

    # ── Calculator ────────────────────────────────────────────────────────────

    @app_commands.command(name="calc", description="Evaluate a math expression")
    async def calc(self, interaction: discord.Interaction, expression: str):
        allowed_names = {k: v for k, v in math.__dict__.items() if not k.startswith("_")}
        allowed_names.update({"abs": abs, "round": round, "min": min, "max": max})
        try:
            result = eval(expression, {"__builtins__": {}}, allowed_names)
            await interaction.response.send_message(
                embed=success(f"`{expression}` = **{result}**", "🧮 Calculator")
            )
        except Exception as e:
            await interaction.response.send_message(embed=error(f"Error: {e}"), ephemeral=True)

    # ── Reminder ──────────────────────────────────────────────────────────────

    @app_commands.command(name="remind", description="Set a reminder")
    async def remind(self, interaction: discord.Interaction, duration: str, *, reminder: str):
        secs = parse_duration(duration)
        if not secs:
            return await interaction.response.send_message(embed=error("Invalid duration. Use e.g. `1h30m`."), ephemeral=True)
        remind_at = int(time.time()) + secs
        rid = await db.add_reminder(interaction.user.id, interaction.channel_id, reminder, remind_at)
        await interaction.response.send_message(
            embed=success(f"⏰ Reminder set for <t:{remind_at}:R>.\n> {reminder}", "Reminder Set")
        )
        await asyncio.sleep(secs)
        row = await db.fetchone("SELECT * FROM reminders WHERE id=?", (rid,))
        if row:
            await db.delete_reminder(rid)
            ch = self.bot.get_channel(interaction.channel_id)
            if ch:
                embed = discord.Embed(
                    title="⏰ Reminder!",
                    description=f"{interaction.user.mention}\n> {reminder}",
                    colour=config.COLOUR_INFO,
                )
                await ch.send(embed=embed)

    @commands.command(name="remind", aliases=["reminder"])
    async def remind_prefix(self, ctx, duration: str, *, reminder: str):
        secs = parse_duration(duration)
        if not secs:
            return await ctx.send(embed=error("Invalid duration."))
        remind_at = int(time.time()) + secs
        await db.add_reminder(ctx.author.id, ctx.channel.id, reminder, remind_at)
        await ctx.send(embed=success(f"⏰ Reminder set for <t:{remind_at}:R>."))

    # ── AFK ───────────────────────────────────────────────────────────────────

    @app_commands.command(name="afk", description="Set your AFK status")
    async def afk_cmd(self, interaction: discord.Interaction, reason: str = "AFK"):
        await db.execute(
            "INSERT OR REPLACE INTO afk (guild_id, user_id, reason, timestamp) VALUES (?,?,?,?)",
            (interaction.guild_id, interaction.user.id, reason, int(time.time())),
        )
        self._afk_cache[(interaction.guild_id, interaction.user.id)] = reason
        await interaction.response.send_message(embed=success(f"You're now AFK: **{reason}**"))

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        # Remove AFK if user speaks
        key = (message.guild.id, message.author.id)
        if key in self._afk_cache or await db.fetchone(
            "SELECT 1 FROM afk WHERE guild_id=? AND user_id=?", (message.guild.id, message.author.id)
        ):
            await db.execute(
                "DELETE FROM afk WHERE guild_id=? AND user_id=?", (message.guild.id, message.author.id)
            )
            self._afk_cache.pop(key, None)
            try:
                await message.reply(embed=success("Welcome back! Your AFK has been removed."), delete_after=5)
            except Exception:
                pass

        # Notify of AFK mentions
        for mention in message.mentions:
            row = await db.fetchone(
                "SELECT reason, timestamp FROM afk WHERE guild_id=? AND user_id=?",
                (message.guild.id, mention.id),
            )
            if row:
                embed = discord.Embed(
                    description=f"💤 **{mention.display_name}** is AFK: {row['reason']} — <t:{row['timestamp']}:R>",
                    colour=config.COLOUR_WARNING,
                )
                await message.channel.send(embed=embed, delete_after=10)

        # Auto responder
        if message.content:
            rows = await db.fetchall(
                "SELECT * FROM auto_responder WHERE guild_id=?", (message.guild.id,)
            )
            for row in rows:
                trigger = row["trigger"].lower()
                content = message.content.lower()
                if (row["exact_match"] and content == trigger) or (not row["exact_match"] and trigger in content):
                    try:
                        await message.channel.send(row["response"])
                    except Exception:
                        pass
                    break

    # ── Translate ─────────────────────────────────────────────────────────────

    @app_commands.command(name="translate", description="Translate text to English")
    async def translate(self, interaction: discord.Interaction, text: str, target_language: str = "en"):
        await interaction.response.defer()
        try:
            from googletrans import Translator
            t = Translator()
            result = t.translate(text, dest=target_language)
            embed = discord.Embed(title="🌍 Translation", colour=config.COLOUR_PRIMARY)
            embed.add_field(name=f"From ({result.src})", value=text[:500], inline=False)
            embed.add_field(name=f"To ({result.dest})", value=result.text[:500], inline=False)
            await interaction.followup.send(embed=embed)
        except Exception as e:
            await interaction.followup.send(embed=error(f"Translation failed: {e}"))

    # ── Server Stats ──────────────────────────────────────────────────────────

    @app_commands.command(name="serverstats", description="View detailed server statistics")
    async def serverstats(self, interaction: discord.Interaction):
        g = interaction.guild
        humans  = sum(1 for m in g.members if not m.bot)
        bots    = sum(1 for m in g.members if m.bot)
        online  = sum(1 for m in g.members if m.status != discord.Status.offline)
        embed = discord.Embed(title=f"📊 {g.name} Statistics", colour=config.COLOUR_PRIMARY)
        embed.add_field(name="Total Members", value=f"{g.member_count:,}", inline=True)
        embed.add_field(name="Humans", value=f"{humans:,}", inline=True)
        embed.add_field(name="Bots", value=f"{bots:,}", inline=True)
        embed.add_field(name="Online", value=f"{online:,}", inline=True)
        embed.add_field(name="Text Channels", value=str(len(g.text_channels)), inline=True)
        embed.add_field(name="Voice Channels", value=str(len(g.voice_channels)), inline=True)
        embed.add_field(name="Roles", value=str(len(g.roles)), inline=True)
        embed.add_field(name="Emojis", value=str(len(g.emojis)), inline=True)
        embed.add_field(name="Boost Level", value=f"Level {g.premium_tier}", inline=True)
        if g.icon:
            embed.set_thumbnail(url=g.icon.url)
        await interaction.response.send_message(embed=embed)

    # ── Auto Responder ────────────────────────────────────────────────────────

    @app_commands.command(name="autoresponder", description="Add or remove an auto-responder trigger")
    @app_commands.default_permissions(manage_guild=True)
    async def autoresponder(self, interaction: discord.Interaction, action: str, trigger: str = None, response: str = None, exact: bool = False):
        if action.lower() == "add":
            if not trigger or not response:
                return await interaction.response.send_message(embed=error("Provide both trigger and response."), ephemeral=True)
            await db.execute(
                "INSERT INTO auto_responder (guild_id, trigger, response, exact_match) VALUES (?,?,?,?)",
                (interaction.guild_id, trigger.lower(), response, 1 if exact else 0),
            )
            await interaction.response.send_message(embed=success(f"Auto-responder added for `{trigger}`."))
        elif action.lower() == "remove":
            if not trigger:
                return await interaction.response.send_message(embed=error("Provide trigger to remove."), ephemeral=True)
            await db.execute(
                "DELETE FROM auto_responder WHERE guild_id=? AND trigger=?",
                (interaction.guild_id, trigger.lower()),
            )
            await interaction.response.send_message(embed=success(f"Removed auto-responder for `{trigger}`."))
        elif action.lower() == "list":
            rows = await db.fetchall(
                "SELECT trigger, response FROM auto_responder WHERE guild_id=?", (interaction.guild_id,)
            )
            embed = discord.Embed(title="Auto Responders", colour=config.COLOUR_PRIMARY)
            for row in rows[:20]:
                embed.add_field(name=row["trigger"], value=row["response"][:100], inline=False)
            await interaction.response.send_message(embed=embed)

    # ── Reaction Roles ────────────────────────────────────────────────────────

    @app_commands.command(name="reactionrole", description="Add or remove a reaction role")
    @app_commands.default_permissions(manage_roles=True)
    async def reactionrole(self, interaction: discord.Interaction, action: str, message_id: str, emoji: str, role: discord.Role = None):
        try:
            mid = int(message_id)
        except ValueError:
            return await interaction.response.send_message(embed=error("Invalid message ID."), ephemeral=True)
        if action.lower() == "add" and role:
            await db.execute(
                "INSERT OR REPLACE INTO reaction_roles (guild_id, message_id, emoji, role_id) VALUES (?,?,?,?)",
                (interaction.guild_id, mid, emoji, role.id),
            )
            await interaction.response.send_message(embed=success(f"Reaction role added: {emoji} → {role.mention}"))
        elif action.lower() == "remove":
            await db.execute(
                "DELETE FROM reaction_roles WHERE guild_id=? AND message_id=? AND emoji=?",
                (interaction.guild_id, mid, emoji),
            )
            await interaction.response.send_message(embed=success("Reaction role removed."))

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.user_id == self.bot.user.id:
            return
        row = await db.fetchone(
            "SELECT role_id FROM reaction_roles WHERE guild_id=? AND message_id=? AND emoji=?",
            (payload.guild_id, payload.message_id, str(payload.emoji)),
        )
        if not row:
            return
        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return
        member = guild.get_member(payload.user_id)
        role = guild.get_role(row["role_id"])
        if member and role:
            await member.add_roles(role, reason="Reaction role")

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent):
        row = await db.fetchone(
            "SELECT role_id FROM reaction_roles WHERE guild_id=? AND message_id=? AND emoji=?",
            (payload.guild_id, payload.message_id, str(payload.emoji)),
        )
        if not row:
            return
        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return
        member = guild.get_member(payload.user_id)
        role = guild.get_role(row["role_id"])
        if member and role:
            await member.remove_roles(role, reason="Reaction role removed")

    # ── Custom Embeds ─────────────────────────────────────────────────────────

    @app_commands.command(name="embed", description="Create a custom embed using a form")
    @app_commands.default_permissions(manage_messages=True)
    async def embed_cmd(self, interaction: discord.Interaction):
        await interaction.response.send_modal(EmbedBuilderModal())

    # ── Blacklist ─────────────────────────────────────────────────────────────

    @app_commands.command(name="blacklist", description="Blacklist a user from using the bot")
    @app_commands.default_permissions(administrator=True)
    async def blacklist(self, interaction: discord.Interaction, member: discord.Member, action: str = "add"):
        from utils.helpers import json_list_add, json_list_remove
        row = await db.get_guild(interaction.guild_id)
        bl = row["blacklisted_users"] or "[]"
        if action.lower() == "add":
            new_bl = json_list_add(bl, member.id)
            msg = f"Blacklisted {member.mention}."
        else:
            new_bl = json_list_remove(bl, member.id)
            msg = f"Removed {member.mention} from blacklist."
        await db.set_guild(interaction.guild_id, blacklisted_users=new_bl)
        await interaction.response.send_message(embed=success(msg))

    # ── No Prefix System ──────────────────────────────────────────────────────

    @app_commands.command(name="noprefix", description="Grant/revoke no-prefix access for a user")
    @app_commands.default_permissions(administrator=True)
    async def noprefix(self, interaction: discord.Interaction, member: discord.Member, action: str = "add"):
        from utils.helpers import json_list_add, json_list_remove
        row = await db.get_guild(interaction.guild_id)
        np = row["no_prefix_users"] or "[]"
        if action.lower() == "add":
            new_np = json_list_add(np, member.id)
            msg = f"Granted no-prefix access to {member.mention}."
        else:
            new_np = json_list_remove(np, member.id)
            msg = f"Removed no-prefix access from {member.mention}."
        await db.set_guild(interaction.guild_id, no_prefix_users=new_np)
        await interaction.response.send_message(embed=success(msg))

    # ── Ignore Channel ────────────────────────────────────────────────────────

    @app_commands.command(name="ignorechannel", description="Toggle bot command ignoring for a channel")
    @app_commands.default_permissions(administrator=True)
    async def ignorechannel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        from utils.helpers import json_list_add, json_list_remove, json_list_contains
        row = await db.get_guild(interaction.guild_id)
        ig = row["ignored_channels"] or "[]"
        if json_list_contains(ig, channel.id):
            new_ig = json_list_remove(ig, channel.id)
            msg = f"Unignored {channel.mention}."
        else:
            new_ig = json_list_add(ig, channel.id)
            msg = f"Now ignoring commands in {channel.mention}."
        await db.set_guild(interaction.guild_id, ignored_channels=new_ig)
        await interaction.response.send_message(embed=success(msg))


async def setup(bot):
    await bot.add_cog(Utility(bot))
