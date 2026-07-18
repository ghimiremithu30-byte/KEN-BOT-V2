"""
Ken Bot V2 – Database Manager
Async SQLite via aiosqlite. Single connection pool, auto-initialise on first use.
"""

import aiosqlite
import asyncio
import logging
from pathlib import Path
from typing import Any, Optional

import config

logger = logging.getLogger("kenbot.database")


class Database:
    """Wrapper around aiosqlite providing helper methods for all bot tables."""

    def __init__(self):
        self._db: Optional[aiosqlite.Connection] = None
        self._lock = asyncio.Lock()

    # ── Connection ────────────────────────────────────────────────────────────

    async def connect(self):
        Path(config.DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(config.DATABASE_PATH)
        self._db.row_factory = aiosqlite.Row
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.execute("PRAGMA foreign_keys=ON")
        await self._init_tables()
        logger.info("Database connected: %s", config.DATABASE_PATH)

    async def close(self):
        if self._db:
            await self._db.close()

    # ── Generic helpers ───────────────────────────────────────────────────────

    async def execute(self, query: str, params: tuple = ()) -> aiosqlite.Cursor:
        async with self._lock:
            cur = await self._db.execute(query, params)
            await self._db.commit()
            return cur

    async def fetchone(self, query: str, params: tuple = ()) -> Optional[aiosqlite.Row]:
        async with self._lock:
            cur = await self._db.execute(query, params)
            return await cur.fetchone()

    async def fetchall(self, query: str, params: tuple = ()) -> list[aiosqlite.Row]:
        async with self._lock:
            cur = await self._db.execute(query, params)
            return await cur.fetchall()

    # ── Table Initialisation ──────────────────────────────────────────────────

    async def _init_tables(self):
        stmts = [
            # ── Guild config ─────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS guild_config (
                guild_id    INTEGER PRIMARY KEY,
                prefix      TEXT    DEFAULT '!',
                log_channel INTEGER,
                mod_log     INTEGER,
                welcome_channel INTEGER,
                goodbye_channel INTEGER,
                welcome_message TEXT,
                goodbye_message TEXT,
                auto_role   INTEGER,
                mute_role   INTEGER,
                jail_role   INTEGER,
                jail_channel INTEGER,
                counting_channel INTEGER,
                counting_number  INTEGER DEFAULT 0,
                starboard_channel INTEGER,
                starboard_threshold INTEGER DEFAULT 3,
                suggestion_channel INTEGER,
                counting_last_user INTEGER,
                no_prefix_users TEXT DEFAULT '[]',
                blacklisted_users TEXT DEFAULT '[]',
                ignored_channels  TEXT DEFAULT '[]'
            )""",

            # ── Moderation ───────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS warnings (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id   INTEGER NOT NULL,
                user_id    INTEGER NOT NULL,
                mod_id     INTEGER NOT NULL,
                reason     TEXT,
                timestamp  INTEGER NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS snipe (
                guild_id   INTEGER,
                channel_id INTEGER,
                user_id    INTEGER,
                content    TEXT,
                timestamp  INTEGER,
                PRIMARY KEY (guild_id, channel_id)
            )""",
            """CREATE TABLE IF NOT EXISTS edit_snipe (
                guild_id    INTEGER,
                channel_id  INTEGER,
                user_id     INTEGER,
                before_content TEXT,
                after_content  TEXT,
                timestamp      INTEGER,
                PRIMARY KEY (guild_id, channel_id)
            )""",

            # ── Anti-Nuke ────────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS antinuke_config (
                guild_id      INTEGER PRIMARY KEY,
                enabled       INTEGER DEFAULT 0,
                punishment    TEXT    DEFAULT 'ban',
                whitelist     TEXT    DEFAULT '[]',
                anti_ban      INTEGER DEFAULT 1,
                anti_kick     INTEGER DEFAULT 1,
                anti_bot_add  INTEGER DEFAULT 1,
                anti_channel_create INTEGER DEFAULT 1,
                anti_channel_delete INTEGER DEFAULT 1,
                anti_channel_update INTEGER DEFAULT 1,
                anti_role_create    INTEGER DEFAULT 1,
                anti_role_delete    INTEGER DEFAULT 1,
                anti_role_update    INTEGER DEFAULT 1,
                anti_webhook_create INTEGER DEFAULT 1,
                anti_webhook_delete INTEGER DEFAULT 1,
                anti_webhook_update INTEGER DEFAULT 1,
                anti_emoji_delete   INTEGER DEFAULT 1,
                anti_sticker_delete INTEGER DEFAULT 1,
                anti_server_update  INTEGER DEFAULT 1,
                anti_everyone       INTEGER DEFAULT 1,
                anti_prune          INTEGER DEFAULT 1,
                anti_integration    INTEGER DEFAULT 1,
                anti_vanity         INTEGER DEFAULT 1
            )""",

            # ── AutoMod ──────────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS automod_config (
                guild_id            INTEGER PRIMARY KEY,
                anti_spam           INTEGER DEFAULT 0,
                anti_link           INTEGER DEFAULT 0,
                anti_invite         INTEGER DEFAULT 0,
                anti_scam           INTEGER DEFAULT 0,
                anti_mass_mention   INTEGER DEFAULT 0,
                anti_caps           INTEGER DEFAULT 0,
                bad_words           TEXT    DEFAULT '[]',
                anti_ghost_ping     INTEGER DEFAULT 0,
                anti_duplicate      INTEGER DEFAULT 0,
                log_channel         INTEGER,
                whitelist_roles     TEXT    DEFAULT '[]',
                whitelist_channels  TEXT    DEFAULT '[]'
            )""",

            # ── Tickets ──────────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS ticket_config (
                guild_id       INTEGER PRIMARY KEY,
                category_id    INTEGER,
                log_channel    INTEGER,
                support_role   INTEGER,
                ticket_count   INTEGER DEFAULT 0
            )""",
            """CREATE TABLE IF NOT EXISTS tickets (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id       INTEGER NOT NULL,
                channel_id     INTEGER NOT NULL,
                user_id        INTEGER NOT NULL,
                ticket_type    TEXT    DEFAULT 'support',
                ticket_number  INTEGER NOT NULL,
                claimed_by     INTEGER,
                status         TEXT    DEFAULT 'open',
                created_at     INTEGER NOT NULL
            )""",

            # ── Applications ─────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS application_config (
                guild_id      INTEGER PRIMARY KEY,
                log_channel   INTEGER,
                staff_role    INTEGER,
                questions     TEXT DEFAULT '[]'
            )""",
            """CREATE TABLE IF NOT EXISTS applications (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id      INTEGER NOT NULL,
                user_id       INTEGER NOT NULL,
                app_type      TEXT NOT NULL,
                answers       TEXT NOT NULL,
                status        TEXT DEFAULT 'pending',
                reviewed_by   INTEGER,
                created_at    INTEGER NOT NULL
            )""",

            # ── Economy ──────────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS economy (
                guild_id      INTEGER,
                user_id       INTEGER,
                wallet        INTEGER DEFAULT 0,
                bank          INTEGER DEFAULT 0,
                last_daily    INTEGER DEFAULT 0,
                last_weekly   INTEGER DEFAULT 0,
                last_work     INTEGER DEFAULT 0,
                last_beg      INTEGER DEFAULT 0,
                last_crime    INTEGER DEFAULT 0,
                last_rob      INTEGER DEFAULT 0,
                daily_streak  INTEGER DEFAULT 0,
                PRIMARY KEY (guild_id, user_id)
            )""",
            """CREATE TABLE IF NOT EXISTS shop_items (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id      INTEGER NOT NULL,
                name          TEXT NOT NULL,
                description   TEXT,
                price         INTEGER NOT NULL,
                role_id       INTEGER,
                stock         INTEGER DEFAULT -1
            )""",
            """CREATE TABLE IF NOT EXISTS inventory (
                guild_id      INTEGER,
                user_id       INTEGER,
                item_id       INTEGER,
                quantity      INTEGER DEFAULT 1,
                PRIMARY KEY (guild_id, user_id, item_id)
            )""",

            # ── Leveling ─────────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS levels (
                guild_id      INTEGER,
                user_id       INTEGER,
                xp            INTEGER DEFAULT 0,
                level         INTEGER DEFAULT 0,
                last_xp       INTEGER DEFAULT 0,
                PRIMARY KEY (guild_id, user_id)
            )""",
            """CREATE TABLE IF NOT EXISTS level_roles (
                guild_id      INTEGER,
                level         INTEGER,
                role_id       INTEGER,
                PRIMARY KEY (guild_id, level)
            )""",
            """CREATE TABLE IF NOT EXISTS level_config (
                guild_id        INTEGER PRIMARY KEY,
                enabled         INTEGER DEFAULT 1,
                channel_id      INTEGER,
                message         TEXT DEFAULT 'GG {user}, you reached level **{level}**! 🎉',
                xp_boost_roles  TEXT DEFAULT '[]'
            )""",

            # ── Premium ──────────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS premium (
                user_id       INTEGER PRIMARY KEY,
                tier          INTEGER NOT NULL,
                expires_at    INTEGER NOT NULL,
                granted_by    INTEGER,
                reminded      INTEGER DEFAULT 0
            )""",

            # ── Invite Tracker ───────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS invites (
                guild_id      INTEGER,
                user_id       INTEGER,
                code          TEXT,
                uses          INTEGER DEFAULT 0,
                invitee_count INTEGER DEFAULT 0,
                PRIMARY KEY (guild_id, user_id)
            )""",

            # ── Starboard ────────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS starboard (
                guild_id      INTEGER,
                message_id    INTEGER,
                star_message_id INTEGER,
                stars         INTEGER DEFAULT 0,
                PRIMARY KEY (guild_id, message_id)
            )""",

            # ── Suggestions ──────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS suggestions (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id      INTEGER NOT NULL,
                user_id       INTEGER NOT NULL,
                content       TEXT NOT NULL,
                message_id    INTEGER,
                status        TEXT DEFAULT 'pending',
                created_at    INTEGER NOT NULL
            )""",

            # ── Reminders ────────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS reminders (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id       INTEGER NOT NULL,
                channel_id    INTEGER NOT NULL,
                content       TEXT NOT NULL,
                remind_at     INTEGER NOT NULL,
                created_at    INTEGER NOT NULL
            )""",

            # ── AFK ──────────────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS afk (
                guild_id      INTEGER,
                user_id       INTEGER,
                reason        TEXT DEFAULT 'AFK',
                timestamp     INTEGER,
                PRIMARY KEY (guild_id, user_id)
            )""",

            # ── Auto Responder ────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS auto_responder (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id      INTEGER NOT NULL,
                trigger       TEXT NOT NULL,
                response      TEXT NOT NULL,
                exact_match   INTEGER DEFAULT 0
            )""",

            # ── Reaction Roles ────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS reaction_roles (
                guild_id      INTEGER,
                message_id    INTEGER,
                emoji         TEXT,
                role_id       INTEGER,
                PRIMARY KEY (guild_id, message_id, emoji)
            )""",

            # ── Temp Voice ────────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS temp_voice (
                guild_id      INTEGER,
                channel_id    INTEGER,
                owner_id      INTEGER,
                PRIMARY KEY (guild_id, channel_id)
            )""",
            """CREATE TABLE IF NOT EXISTS temp_voice_config (
                guild_id      INTEGER PRIMARY KEY,
                join_channel  INTEGER,
                category_id   INTEGER
            )""",

            # ── Sticky Messages ───────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS sticky_messages (
                guild_id      INTEGER,
                channel_id    INTEGER,
                content       TEXT,
                last_message  INTEGER,
                PRIMARY KEY (guild_id, channel_id)
            )""",

            # ── Giveaways ─────────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS giveaways (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id      INTEGER NOT NULL,
                channel_id    INTEGER NOT NULL,
                message_id    INTEGER,
                host_id       INTEGER NOT NULL,
                prize         TEXT NOT NULL,
                winners_count INTEGER DEFAULT 1,
                ends_at       INTEGER NOT NULL,
                ended         INTEGER DEFAULT 0,
                entries       TEXT DEFAULT '[]'
            )""",

            # ── Global Chat ───────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS global_chat (
                guild_id      INTEGER PRIMARY KEY,
                channel_id    INTEGER,
                enabled       INTEGER DEFAULT 0
            )""",

            # ── Message Counter ───────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS message_count (
                guild_id      INTEGER,
                user_id       INTEGER,
                count         INTEGER DEFAULT 0,
                PRIMARY KEY (guild_id, user_id)
            )""",

            # ── Server Backup ─────────────────────────────────────────────────
            """CREATE TABLE IF NOT EXISTS backups (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id      INTEGER NOT NULL,
                creator_id    INTEGER NOT NULL,
                data          TEXT NOT NULL,
                created_at    INTEGER NOT NULL
            )""",
        ]

        async with self._lock:
            for stmt in stmts:
                await self._db.execute(stmt)
            await self._db.commit()
        logger.info("All tables initialised")

    # ══════════════════════════════════════════════════════════════════════════
    # Domain helpers
    # ══════════════════════════════════════════════════════════════════════════

    # ── Guild config ──────────────────────────────────────────────────────────

    async def get_guild(self, guild_id: int) -> Optional[aiosqlite.Row]:
        row = await self.fetchone("SELECT * FROM guild_config WHERE guild_id=?", (guild_id,))
        if not row:
            await self.execute("INSERT OR IGNORE INTO guild_config (guild_id) VALUES (?)", (guild_id,))
            row = await self.fetchone("SELECT * FROM guild_config WHERE guild_id=?", (guild_id,))
        return row

    async def set_guild(self, guild_id: int, **kwargs):
        sets = ", ".join(f"{k}=?" for k in kwargs)
        vals = list(kwargs.values()) + [guild_id]
        await self.execute(f"UPDATE guild_config SET {sets} WHERE guild_id=?", tuple(vals))

    # ── Economy ───────────────────────────────────────────────────────────────

    async def get_economy(self, guild_id: int, user_id: int) -> aiosqlite.Row:
        row = await self.fetchone(
            "SELECT * FROM economy WHERE guild_id=? AND user_id=?", (guild_id, user_id)
        )
        if not row:
            await self.execute(
                "INSERT OR IGNORE INTO economy (guild_id, user_id, wallet) VALUES (?,?,?)",
                (guild_id, user_id, config.STARTING_BALANCE),
            )
            row = await self.fetchone(
                "SELECT * FROM economy WHERE guild_id=? AND user_id=?", (guild_id, user_id)
            )
        return row

    async def update_wallet(self, guild_id: int, user_id: int, amount: int):
        await self.get_economy(guild_id, user_id)
        await self.execute(
            "UPDATE economy SET wallet=MAX(0,wallet+?) WHERE guild_id=? AND user_id=?",
            (amount, guild_id, user_id),
        )

    async def update_bank(self, guild_id: int, user_id: int, amount: int):
        await self.get_economy(guild_id, user_id)
        await self.execute(
            "UPDATE economy SET bank=MAX(0,bank+?) WHERE guild_id=? AND user_id=?",
            (amount, guild_id, user_id),
        )

    # ── Leveling ──────────────────────────────────────────────────────────────

    async def get_level(self, guild_id: int, user_id: int) -> aiosqlite.Row:
        row = await self.fetchone(
            "SELECT * FROM levels WHERE guild_id=? AND user_id=?", (guild_id, user_id)
        )
        if not row:
            await self.execute(
                "INSERT OR IGNORE INTO levels (guild_id, user_id) VALUES (?,?)",
                (guild_id, user_id),
            )
            row = await self.fetchone(
                "SELECT * FROM levels WHERE guild_id=? AND user_id=?", (guild_id, user_id)
            )
        return row

    # ── Warnings ──────────────────────────────────────────────────────────────

    async def add_warning(self, guild_id: int, user_id: int, mod_id: int, reason: str) -> int:
        import time
        cur = await self.execute(
            "INSERT INTO warnings (guild_id, user_id, mod_id, reason, timestamp) VALUES (?,?,?,?,?)",
            (guild_id, user_id, mod_id, reason, int(time.time())),
        )
        return cur.lastrowid

    async def get_warnings(self, guild_id: int, user_id: int) -> list:
        return await self.fetchall(
            "SELECT * FROM warnings WHERE guild_id=? AND user_id=? ORDER BY timestamp DESC",
            (guild_id, user_id),
        )

    async def remove_warning(self, warn_id: int, guild_id: int) -> bool:
        cur = await self.execute(
            "DELETE FROM warnings WHERE id=? AND guild_id=?", (warn_id, guild_id)
        )
        return cur.rowcount > 0

    # ── Premium ───────────────────────────────────────────────────────────────

    async def get_premium(self, user_id: int) -> Optional[aiosqlite.Row]:
        return await self.fetchone("SELECT * FROM premium WHERE user_id=?", (user_id,))

    async def set_premium(self, user_id: int, tier: int, expires_at: int, granted_by: int):
        await self.execute(
            """INSERT INTO premium (user_id, tier, expires_at, granted_by)
               VALUES (?,?,?,?)
               ON CONFLICT(user_id) DO UPDATE SET tier=excluded.tier,
               expires_at=excluded.expires_at, granted_by=excluded.granted_by, reminded=0""",
            (user_id, tier, expires_at, granted_by),
        )

    async def remove_premium(self, user_id: int):
        await self.execute("DELETE FROM premium WHERE user_id=?", (user_id,))

    # ── Reminders ─────────────────────────────────────────────────────────────

    async def add_reminder(self, user_id: int, channel_id: int, content: str, remind_at: int) -> int:
        import time
        cur = await self.execute(
            "INSERT INTO reminders (user_id, channel_id, content, remind_at, created_at) VALUES (?,?,?,?,?)",
            (user_id, channel_id, content, remind_at, int(time.time())),
        )
        return cur.lastrowid

    async def get_due_reminders(self, now: int) -> list:
        return await self.fetchall("SELECT * FROM reminders WHERE remind_at<=?", (now,))

    async def delete_reminder(self, reminder_id: int):
        await self.execute("DELETE FROM reminders WHERE id=?", (reminder_id,))


# Singleton
db = Database()
