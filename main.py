"""
Ken Bot V2 – Entry Point
Run with: python main.py
"""

import asyncio
import logging
import os
import sys
import time
from pathlib import Path

import discord
from discord.ext import commands, tasks
from colorama import Fore, Style, init as colorama_init

import config
from database import db

colorama_init(autoreset=True)

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("data/kenbot.log", encoding="utf-8"),
    ],
)
logging.getLogger("discord").setLevel(logging.WARNING)
log = logging.getLogger("kenbot")

START_TIME = time.time()


# ── Bot class ─────────────────────────────────────────────────────────────────

class KenBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.all()
        super().__init__(
            command_prefix=self._get_prefix,
            intents=intents,
            help_command=None,
            owner_ids=set(config.OWNER_IDS),
            case_insensitive=True,
            strip_after_prefix=True,
        )
        self.db = db
        self.start_time = START_TIME
        self._status_index = 0

    # ── Prefix resolver ───────────────────────────────────────────────────────

    async def _get_prefix(self, bot: "KenBot", message: discord.Message):
        prefixes = [config.PREFIX]
        if message.guild:
            row = await db.fetchone(
                "SELECT prefix FROM guild_config WHERE guild_id=?", (message.guild.id,)
            )
            if row and row["prefix"]:
                prefixes = [row["prefix"]]
            # no-prefix users
            np_row = await db.fetchone(
                "SELECT no_prefix_users FROM guild_config WHERE guild_id=?",
                (message.guild.id,),
            )
            if np_row:
                import json
                no_prefix = json.loads(np_row["no_prefix_users"] or "[]")
                if message.author.id in no_prefix:
                    prefixes.append("")
        return commands.when_mentioned_or(*prefixes)(bot, message)

    # ── Setup hook ────────────────────────────────────────────────────────────

    async def setup_hook(self):
        await db.connect()
        Path("data").mkdir(exist_ok=True)

        # Load all cogs
        for cog in config.COGS:
            try:
                await self.load_extension(cog)
                log.info("  ✓ Loaded %s", cog)
            except Exception as exc:
                log.error("  ✗ Failed to load %s: %s", cog, exc)

        # Sync application commands
        await self.tree.sync()
        log.info("Slash commands synced globally")

    # ── Events ────────────────────────────────────────────────────────────────

    async def on_ready(self):
        banner = f"""
{Fore.CYAN}╔══════════════════════════════════════╗
║        Ken Bot V2  –  Online         ║
╠══════════════════════════════════════╣
║  User  : {self.user} {" " * max(0, 25 - len(str(self.user)))}║
║  ID    : {self.user.id}       ║
║  Guilds: {len(self.guilds):<6}                        ║
║  Users : {sum(g.member_count for g in self.guilds):<6}                        ║
╚══════════════════════════════════════╝{Style.RESET_ALL}"""
        print(banner)
        self.rotate_status.start()

    async def on_command_error(self, ctx: commands.Context, error: commands.CommandError):
        """Global command error handler."""
        if isinstance(error, commands.CommandOnCooldown):
            return await ctx.reply(
                f"⏳ You're on cooldown. Try again in **{error.retry_after:.1f}s**.",
                delete_after=5,
            )
        if isinstance(error, commands.MissingPermissions):
            perms = ", ".join(f"`{p}`" for p in error.missing_permissions)
            return await ctx.reply(f"🔒 You need {perms} to use this command.")
        if isinstance(error, commands.BotMissingPermissions):
            perms = ", ".join(f"`{p}`" for p in error.missing_permissions)
            return await ctx.reply(f"🤖 I'm missing {perms} to run this command.")
        if isinstance(error, commands.MissingRequiredArgument):
            return await ctx.reply(
                f"❌ Missing argument: `{error.param.name}`. Check `{ctx.prefix}help {ctx.command}`."
            )
        if isinstance(error, commands.BadArgument):
            return await ctx.reply(f"❌ Bad argument: {error}")
        if isinstance(error, commands.CommandNotFound):
            return  # silently ignore
        if isinstance(error, commands.CheckFailure):
            return await ctx.reply("🚫 You don't have permission to use this command.")
        # Unexpected – log it
        log.exception("Unhandled error in command %s", ctx.command, exc_info=error)
        embed = discord.Embed(
            title="An unexpected error occurred",
            description=f"```py\n{type(error).__name__}: {error}\n```",
            colour=config.COLOUR_ERROR,
        )
        await ctx.reply(embed=embed)

    async def on_application_command_error(
        self, interaction: discord.Interaction, error: Exception
    ):
        msg = f"❌ {error}"
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)

    # ── Status rotator ────────────────────────────────────────────────────────

    @tasks.loop(seconds=config.STATUS_ROTATION_INTERVAL)
    async def rotate_status(self):
        statuses = config.STATUS_LIST
        text = statuses[self._status_index % len(statuses)].format(
            guilds=len(self.guilds),
            users=sum(g.member_count for g in self.guilds),
        )
        await self.change_presence(
            status=discord.Status.online,
            activity=discord.Activity(type=discord.ActivityType.watching, name=text),
        )
        self._status_index += 1

    @rotate_status.before_loop
    async def before_rotate(self):
        await self.wait_until_ready()


# ── Entry point ───────────────────────────────────────────────────────────────

async def main():
    if not config.TOKEN:
        log.critical("TOKEN not set in .env – aborting")
        sys.exit(1)

    bot = KenBot()
    async with bot:
        await bot.start(config.TOKEN, reconnect=True)


if __name__ == "__main__":
    asyncio.run(main())
