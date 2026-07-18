"""
Ken Bot V2 – Configuration Module
All bot-wide settings and constants live here.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── Bot Core ──────────────────────────────────────────────────────────────────
TOKEN          = os.getenv("TOKEN", "")
PREFIX         = os.getenv("PREFIX", "!")
OWNER_IDS      = [int(i) for i in os.getenv("OWNER_IDS", "0").split(",") if i.strip().isdigit()]
SUPPORT_SERVER = os.getenv("SUPPORT_SERVER", "https://discord.gg/support")
DATABASE_PATH  = os.getenv("DATABASE_PATH", "data/kenbot.db")

# ── Lavalink (Music) ──────────────────────────────────────────────────────────
LAVALINK_HOST     = os.getenv("LAVALINK_HOST", "localhost")
LAVALINK_PORT     = int(os.getenv("LAVALINK_PORT", "2333"))
LAVALINK_PASSWORD = os.getenv("LAVALINK_PASSWORD", "youshallnotpass")

# ── Log Channels ──────────────────────────────────────────────────────────────
LOG_CHANNEL_ID       = int(os.getenv("LOG_CHANNEL_ID", "0")) or None
ERROR_LOG_CHANNEL_ID = int(os.getenv("ERROR_LOG_CHANNEL_ID", "0")) or None

# ── Colours ───────────────────────────────────────────────────────────────────
COLOUR_PRIMARY = 0x5865F2   # Discord Blurple
COLOUR_SUCCESS = 0x57F287   # Green
COLOUR_WARNING = 0xFEE75C   # Yellow
COLOUR_ERROR   = 0xED4245   # Red
COLOUR_INFO    = 0xEB459E   # Pink
COLOUR_ECONOMY = 0xF1C40F   # Gold
COLOUR_MUSIC   = 0x1ED760   # Spotify green
COLOUR_LEVEL   = 0xFF73FA   # Violet
COLOUR_MONO    = 0x2F3136   # Dark embed

# ── Economy ───────────────────────────────────────────────────────────────────
DAILY_AMOUNT    = 500
WEEKLY_AMOUNT   = 3_500
WORK_MIN        = 100
WORK_MAX        = 750
BEG_MIN         = 10
BEG_MAX         = 200
CRIME_MIN       = 200
CRIME_MAX       = 1_500
ROB_MIN_BALANCE = 500       # target must have at least this to be robbed
ROB_SUCCESS     = 0.45      # 45 % success chance
STARTING_BALANCE = 1_000
DAILY_STREAK_BONUS = 50     # extra per streak day (capped at 30 days)

# ── Leveling ──────────────────────────────────────────────────────────────────
XP_PER_MESSAGE_MIN = 5
XP_PER_MESSAGE_MAX = 15
XP_COOLDOWN        = 60     # seconds between XP grants per user
LEVEL_FORMULA_BASE = 100    # xp_needed = base * (level ** 1.5)

# ── Anti-Nuke ─────────────────────────────────────────────────────────────────
# Maximum actions within WINDOW seconds before punishment fires
ANTINUKE_THRESHOLD = 5
ANTINUKE_WINDOW    = 10     # seconds

# ── AutoMod ───────────────────────────────────────────────────────────────────
SPAM_THRESHOLD       = 7    # messages within SPAM_WINDOW seconds
SPAM_WINDOW          = 6
MASS_MENTION_LIMIT   = 5
CAPS_THRESHOLD       = 0.70 # 70 % uppercase = caps violation
DUPLICATE_THRESHOLD  = 3    # same message N times in a row

# ── Tickets ───────────────────────────────────────────────────────────────────
TICKET_CATEGORY_NAME  = "Tickets"
TICKET_LOG_CHANNEL    = "ticket-logs"
TICKET_TYPES = {
    "support":     {"emoji": "🎫", "label": "Support",     "colour": COLOUR_PRIMARY},
    "report":      {"emoji": "🚨", "label": "Report",      "colour": COLOUR_ERROR},
    "partnership": {"emoji": "🤝", "label": "Partnership", "colour": COLOUR_INFO},
    "billing":     {"emoji": "💳", "label": "Billing",     "colour": COLOUR_ECONOMY},
}

# ── Premium Tiers ─────────────────────────────────────────────────────────────
PREMIUM_TIERS = {
    1: {"name": "Premium I",   "colour": 0xCD7F32, "perks": ["economy_boost_10", "daily_2x"]},
    2: {"name": "Premium II",  "colour": 0xC0C0C0, "perks": ["economy_boost_25", "daily_3x", "xp_boost_2x"]},
    3: {"name": "Ken Premium", "colour": 0xFFD700, "perks": ["economy_boost_50", "daily_5x", "xp_boost_3x", "custom_role"]},
}

# ── Cooldowns (seconds) ───────────────────────────────────────────────────────
COOLDOWN_DAILY   = 86_400   # 24 h
COOLDOWN_WEEKLY  = 604_800  # 7 d
COOLDOWN_WORK    = 3_600    # 1 h
COOLDOWN_BEG     = 30
COOLDOWN_CRIME   = 7_200    # 2 h
COOLDOWN_ROB     = 3_600    # 1 h

# ── Starboard ─────────────────────────────────────────────────────────────────
STARBOARD_EMOJI     = "⭐"
STARBOARD_THRESHOLD = 3

# ── Counting ──────────────────────────────────────────────────────────────────
COUNTING_RESET_ON_WRONG = True

# ── Music ─────────────────────────────────────────────────────────────────────
MUSIC_VOLUME_DEFAULT = 50
MUSIC_VOLUME_MAX     = 200

# ── Invite Tracker ────────────────────────────────────────────────────────────
INVITE_TRACKER_ENABLED = True

# ── Status Rotator ────────────────────────────────────────────────────────────
STATUS_ROTATION_INTERVAL = 30  # seconds
STATUS_LIST = [
    "🎮 /help | Ken Bot V2",
    "👥 Serving {guilds} servers",
    "🛡️ Protecting {users} users",
]

# ── Cogs to load ──────────────────────────────────────────────────────────────
COGS = [
    "cogs.moderation",
    "cogs.antinuke",
    "cogs.automod",
    "cogs.tickets",
    "cogs.applications",
    "cogs.economy",
    "cogs.fun",
    "cogs.music",
    "cogs.leveling",
    "cogs.welcome",
    "cogs.logging",
    "cogs.premium",
    "cogs.utility",
    "cogs.extra",
]
