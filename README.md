# 🤖 Ken Bot V2

A complete, production-ready Discord bot built with **discord.py 2.x**, featuring 100+ slash & prefix commands across 15 cogs.

---

## 📋 Requirements

- Python 3.11+
- A Discord bot token
- (Optional) Lavalink server for music commands

---

## 🚀 Quick Start

### 1. Clone / extract the project

```bash
cd kenbot_v2
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and fill in your bot token and other settings:

```env
TOKEN=your_bot_token_here
PREFIX=!
OWNER_IDS=123456789012345678
```

### 4. Run the bot

```bash
python main.py
```

---

## 🗂️ Project Structure

```
kenbot_v2/
├── main.py              # Entry point – bot init, cog loader, error handler
├── config.py            # All constants and configuration
├── database.py          # Async SQLite manager + domain helpers
├── requirements.txt     # Python dependencies
├── .env.example         # Environment variable template
├── README.md            # This file
│
├── cogs/                # Feature modules (loaded automatically)
│   ├── moderation.py    # Ban, kick, timeout, warn, purge, lock, snipe, jail…
│   ├── antinuke.py      # Anti-ban, anti-kick, anti-bot, channel/role/webhook guards
│   ├── automod.py       # Spam, links, invites, scam, caps, bad words, ghost ping…
│   ├── tickets.py       # Ticket panel, claim, close, transcript, add/remove user
│   ├── applications.py  # Staff/helper applications, accept, reject
│   ├── economy.py       # Balance, daily, weekly, work, beg, crime, rob, shop…
│   ├── fun.py           # Coinflip, dice, RPS, trivia, meme, 8ball, poll, giveaway…
│   ├── music.py         # Play, pause, skip, queue, loop, shuffle, volume (Lavalink)
│   ├── leveling.py      # XP, rank card, leaderboard, level roles, XP boost
│   ├── welcome.py       # Welcome/goodbye embeds, auto-role, verification, invites
│   ├── logging.py       # Message, member, role, voice, channel, emoji, invite logs
│   ├── premium.py       # Premium I/II/Ken Premium, expiry, DM reminders
│   ├── utility.py       # Help, ping, avatar, userinfo, serverinfo, QR, calc, AFK…
│   └── extra.py         # Counting, starboard, sticky, suggestions, backup, temp VC…
│
├── utils/               # Shared helpers
│   ├── helpers.py       # Time parsing, XP math, money formatting, JSON list utils
│   ├── embeds.py        # Embed factory (success, error, warning, mod_log…)
│   ├── checks.py        # Slash & prefix permission decorators
│   └── paginator.py     # Button-based multi-page embed paginator
│
├── views/               # discord.ui components
│   ├── buttons.py       # ConfirmView, PollView, GiveawayView, TicketControlView
│   ├── selects.py       # TicketTypeSelect, ApplicationTypeSelect, RoleSelectView
│   └── modals.py        # CloseTicketModal, CreateTicketModal, ApplicationModal, EmbedBuilderModal
│
├── events/              # (extend with custom event files if needed)
│
└── data/                # Auto-created at runtime
    └── kenbot.db        # SQLite database (auto-initialised)
```

---

## ⚙️ Configuration

All settings live in `config.py` and are read from `.env`. Key variables:

| Variable | Description |
|---|---|
| `TOKEN` | Your Discord bot token (**required**) |
| `PREFIX` | Prefix for text commands (default: `!`) |
| `OWNER_IDS` | Comma-separated owner user IDs |
| `SUPPORT_SERVER` | Your support server invite URL |
| `LAVALINK_HOST` | Lavalink host (for music, default: `localhost`) |
| `LAVALINK_PORT` | Lavalink port (default: `2333`) |
| `LAVALINK_PASSWORD` | Lavalink password (default: `youshallnotpass`) |

---

## 🎛️ Features Overview

### 🛡️ Moderation
`/ban` `/unban` `/kick` `/timeout` `/untimeout` `/warn` `/unwarn` `/warnings`  
`/purge` `/lock` `/unlock` `/slowmode` `/nickname` `/addrole` `/removerole` `/massrole`  
`!snipe` `!editsnipe` `/jail` `/unjail` `/setprefix` `/setmodlog` `/setmuterole` `/setjailrole`

### 🛡️ Anti-Nuke
`/antinuke enable` `/antinuke disable` `/antinuke punishment` `/antinuke whitelist` `/antinuke toggle` `/antinuke status`  
Protects against: mass ban/kick, bot adds, channel/role/webhook/emoji/sticker mass deletions, vanity changes, server updates.

### 🚫 AutoMod
`/automod toggle` `/automod badword` `/automod setlog` `/automod whitelist` `/automod status`  
Protects against: spam, links, invites, scam, mass mentions, caps, bad words, ghost pings, duplicate messages.

### 🎫 Tickets
`/ticketpanel` `/ticketsetup` `/ticketrename` `/ticketadd` `/ticketremove` `/tickets` `/ticketcategory`  
Ticket types: Support, Report, Partnership, Billing. Features: claim, close, reopen, delete, transcript.

### 📝 Applications
`/applicationpanel` `/appsetup` `/applications` `/accept` `/reject`  
Application types: Staff, Helper. Full review flow with DM notifications.

### 💰 Economy
`/balance` `/daily` `/weekly` `/work` `/beg` `/crime` `/rob` `/deposit` `/withdraw`  
`/transfer` `/shop` `/buy` `/sell` `/inventory` `/richest` `/addmoney` `/removemoney` `/addshopitem` `/removeshopitem`

### 🎮 Fun
`/coinflip` `/dice` `/rps` `/guessnumber` `/trivia` `/meme` `/joke` `/8ball`  
`/ship` `/iq` `/rate` `/reverse` `/poll` `/giveaway` `/reroll`

### 🎵 Music *(requires Lavalink)*
`/play` `/pause` `/resume` `/skip` `/stop` `/queue` `/loop` `/shuffle` `/volume` `/nowplaying`

### 📈 Leveling
`/rank` `/levelboard` `/levelsetup` `/levelrole` `/xpboost` `/setxp` `/resetxp`

### 👋 Welcome
`/setwelcome` `/setgoodbye` `/setautorole` `/verification` `/invites` `/inviteleaderboard`

### 📊 Logging
`/setlogchannel`  
Auto-logs: message delete/edit, member join/leave/update, voice state, channel/role create/delete, emoji/sticker, server updates, invite create/delete.

### 👑 Premium
`/grantpremium` `/revokepremium` `/extendpremium` `/premium` `/premiumlist` `/premiumperks`  
3 tiers: Premium I (1.1× economy, 2× daily), Premium II (1.25×, 3× daily, 2× XP), Ken Premium (1.5×, 5× daily, 3× XP, custom role).

### 🌍 Utility
`/help` `/ping` `/avatar` `/banner` `/userinfo` `/serverinfo` `/botinfo` `/roleinfo` `/emojiinfo`  
`/invite` `/uptime` `/qr` `/calc` `/remind` `/afk` `/translate` `/serverstats`  
`/autoresponder` `/reactionrole` `/embed` `/blacklist` `/noprefix` `/ignorechannel`

### 🎲 Extra
`/setcounting` `/setstarboard` `/sticky` `/unsticky` `/setsuggestions` `/suggest`  
`/suggestionaccept` `/suggestionreject` `/backup` `/restore` `/backuplist`  
`/tempvoicesetup` `/messageleaderboard` `/messagecount` `/globalchat` `/vanityrole` `/customrole`

---

## 🎵 Music Setup (Optional)

1. Download [Lavalink.jar](https://github.com/lavalink-devs/Lavalink/releases)
2. Create `application.yml` next to it with your password
3. Run: `java -jar Lavalink.jar`
4. Set `LAVALINK_HOST`, `LAVALINK_PORT`, `LAVALINK_PASSWORD` in `.env`

---

## 🏠 Hosting 24/7

**Recommended hosts:**
- [Railway](https://railway.app) — simple, free tier available
- [Heroku](https://heroku.com) — classic PaaS
- [Oracle Cloud Free Tier](https://www.oracle.com/cloud/free/) — permanent free VPS
- [VPS (DigitalOcean, Linode, etc.)](https://digitalocean.com)

**With a VPS, use PM2 or systemd:**

```bash
pip install pm2
pm2 start main.py --name kenbot --interpreter python3
pm2 save
pm2 startup
```

---

## 📝 Adding Custom Cogs

1. Create `cogs/mycog.py`
2. Add the standard cog structure with `async def setup(bot)`
3. Add `"cogs.mycog"` to `COGS` in `config.py`

---

## 🐛 Troubleshooting

| Problem | Solution |
|---|---|
| Slash commands not appearing | Wait up to 1 hour, or kick and re-invite the bot with `applications.commands` scope |
| Music not working | Ensure Lavalink is running and credentials match |
| Database errors | Delete `data/kenbot.db` to reset (⚠️ erases all data) |
| Missing permissions | Ensure the bot role is above all managed roles |

---

## 📄 License

MIT — free to use, modify, and distribute.

---

*Ken Bot V2 — Built with ❤️ using discord.py 2.x*
