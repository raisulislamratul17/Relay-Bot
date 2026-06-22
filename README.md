<div align="center">

```
██████╗ ███████╗██╗      █████╗ ██╗   ██╗
██╔══██╗██╔════╝██║     ██╔══██╗╚██╗ ██╔╝
██████╔╝█████╗  ██║     ███████║ ╚████╔╝ 
██╔══██╗██╔══╝  ██║     ██╔══██║  ╚██╔╝  
██║  ██║███████╗███████╗██║  ██║   ██║   
╚═╝  ╚═╝╚══════╝╚══════╝╚═╝  ╚═╝   ╚═╝  
```

**free. fast. no paywalls.**

[![Python](https://img.shields.io/badge/python-3.10%2B-blue?style=flat-square&logo=python&logoColor=white&color=0d1117&labelColor=3572A5)](https://www.python.org/)
[![discord.py](https://img.shields.io/badge/discord.py-2.4%2B-blue?style=flat-square&logo=discord&logoColor=white&color=0d1117&labelColor=5865F2)](https://discordpy.readthedocs.io/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14%2B-blue?style=flat-square&logo=postgresql&logoColor=white&color=0d1117&labelColor=336791)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-6%2B-red?style=flat-square&logo=redis&logoColor=white&color=0d1117&labelColor=DC382D)](https://redis.io/)
[![License](https://img.shields.io/badge/license-MIT-blue?style=flat-square&color=0d1117&labelColor=238636)](LICENSE)
[![Version](https://img.shields.io/badge/version-2.0.0-blue?style=flat-square&color=0d1117&labelColor=6e40c9)](https://github.com/raisulislamratul17/Relay-Bot/releases)

[**Invite**](https://discord.com/oauth2/authorize?client_id=YOUR_CLIENT_ID&permissions=8&scope=bot%20applications.commands) · [**Support Server**](https://discord.gg/relay) · [**Documentation**](https://github.com/raisulislamratul17/Relay-Bot/wiki)

</div>

---

## Overview

relay is a free, multi-purpose Discord bot with zero paywalls. Built on `discord.py 2.x` with a hybrid slash + prefix command system, it replaces the full stack of single-purpose bots most servers run — moderation, music, leveling, reposters, voicemaster, security, and more — in a single, fast, well-structured codebase.

```
discord.py 2.4+ · asyncpg · wavelink 3.x · Redis · PostgreSQL · Pillow · orjson
```

---

## Modules

| Module | Commands | Description |
|---|---|---|
| 🛡️ **Moderation** | `ban` `kick` `mute` `warn` `lock` `purge` `snipe` `softban` `tempban` | Full manual punishment suite with confirmation dialogs |
| 🔒 **Jail System** | `jail` `unjail` `setup` `channel` `logs` `strip` | Role-snapshot quarantine with templated DM/log messages |
| ⚙️ **AutoMod** | `automod setup/enable/disable/whitelist` | Rule-based message filtering with per-module punishments |
| 🔱 **AntiNuke** | `antinuke` `extraowner` `whitelist` | Audit-log watcher — mass ban/delete/webhook abuse detection |
| 🚫 **AntiBot** | `antibot enable/whitelist` | Auto-kicks unauthorized bots on join |
| 🕸️ **WebhookBlock** | `webhookblock enable/whitelist` | Deletes unauthorized webhook messages or webhooks on creation |
| 🎵 **Music** | `play` `queue` `skip` `loop` `playlist` `grab` `lyrics` `similar` | Lavalink-backed with personal liked songs + full playlist management |
| 🎙️ **VoiceMaster** | `voicemaster setup/config` + button interface | Join-to-create temp voice channels with per-user controls |
| 📈 **Leveling** | `rank` `leveling setup/config` `leaderboard` `liveleaderboard` | XP system with rank cards, live-updating leaderboard, blacklisted categories |
| 📨 **Invites** | `invites` `inviter` `invited` `addinvites` | Full invite attribution tracking with per-user stats |
| 📋 **Logging** | `logging setup/enable/disable` | Per-category log channels across 15+ event types |
| 📣 **AutoPost** | `autopost setup/config/reset` | Scheduled image category feeds (pfp/banner/art) |
| 🔁 **Reposters** | passive listener | Auto-repost TikTok/Instagram/X links with clean embeds |
| 🔔 **Social Notifier** | `notifier setup/remove/reset` | Proactive feed notifications for followed external accounts |
| 🎁 **Giveaways** | `gcreate` `gedit` `gend` `greroll` | Full giveaway lifecycle management |
| 📊 **Polls** | `poll` | Native Discord polls via command |
| ⏱️ **Timers** | `tstart` `tpause` `tresume` `tend` | Countdown timers with pause/resume support |
| 💬 **Suggestions** | `suggestions setup` `suggest` | Upvote/downvote intake channel |
| 📝 **Staff Apps** | `staffapps setup/enable/disable` `apply` | Modal-based application flow → review channel |
| 📣 **Autorole** | `autorole add/remove/show` `selfrole setup` | On-join role assignment + reaction/button role panels |
| 🌐 **OSINT Toolbelt** | `domain` `ip` | DNS, WHOIS, RDAP, SSL, PTR, ASN, port scan — read-only |
| 🃏 **Roleplay** | `hug` `kiss` `pat` `slap` `dance` … 60+ | Anime-style social interaction commands with GIF embeds |
| 🎨 **Profiles & Embeds** | `profile` `embed` `container` `quote` | Custom user profiles, embed builder, Components V2 container |
| 🔧 **Utility** | `avatar` `userinfo` `serverinfo` `afk` `todo` `math` `steal` … | General-purpose utility belt |
| ⚙️ **Customization** | `prefix` `ignore` `enable` `disable` `autoresponder` `autoreact` `alias` | Per-guild + per-user config, variable/template engine |

---

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                       Discord Gateway                        │
└─────────────────────────────┬────────────────────────────────┘
                              │  AutoSharded connection
┌─────────────────────────────▼────────────────────────────────┐
│                       RelayBot core                          │
│        discord.py 2.x  ·  hybrid commands  ·  22 cogs       │
└──────────┬─────────────────────┬──────────────────┬──────────┘
           │                     │                  │
┌──────────▼──────┐   ┌──────────▼──────┐   ┌──────▼──────────┐
│   PostgreSQL    │   │      Redis      │   │    Lavalink     │
│   asyncpg pool  │   │  cache / rate   │   │  wavelink 3.x   │
│   42 tables     │   │  limit / dedupe │   │  audio node     │
└─────────────────┘   └─────────────────┘   └─────────────────┘
```

---

## Project Structure

```
Relay-Bot/
├── main.py               # Entry point — logging, bot init, graceful shutdown
├── config.py             # All env vars, constants, limits in one place
├── requirements.txt
├── .env.example
└── bot/
    ├── __init__.py       # RelayBot class, on_ready, cog loader
    ├── core/
    │   ├── db.py         # asyncpg pool + auto-DDL migration runner
    │   ├── cache.py      # Redis wrapper
    │   ├── context.py    # Custom Context with helpers
    │   ├── checks.py     # Permission bitmask decorators
    │   └── template.py   # Variable/scripting engine ({user}, {reason}, …)
    └── cogs/
        ├── moderation.py
        ├── jail.py
        ├── automod.py
        ├── antinuke.py
        ├── antibot.py
        ├── webhookblock.py
        ├── music.py
        ├── voicemaster.py
        ├── leveling.py
        ├── invites.py
        ├── logging.py
        ├── autopost.py
        ├── reposters.py
        ├── notifier.py
        ├── giveaways.py
        ├── autorole.py
        ├── utility.py
        ├── osint.py
        ├── roleplay.py
        ├── profiles.py
        ├── community.py
        └── customization.py
```

---

## Prerequisites

- **Python** 3.10+
- **PostgreSQL** 14+
- **Redis** 6+
- **Java** 17+ (for Lavalink server)

---

## Setup

```bash
# 1. Clone
git clone https://github.com/raisulislamratul17/Relay-Bot.git
cd Relay-Bot

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
```

Edit `.env`:

```env
DISCORD_TOKEN=your_token_here
POSTGRES_DSN=postgresql://user:pass@localhost:5432/relay
REDIS_DSN=redis://localhost:6379/0

LAVALINK_HOST=localhost
LAVALINK_PORT=2333
LAVALINK_PASSWORD=youshallnotpass

TOPGG_TOKEN=optional
OWNER_IDS=123456789,987654321
```

```bash
# 4. Run
python main.py
```

Tables are created automatically on first connect. The default prefix is `r!` — all commands are available as both slash and prefix.

---

## Configuration Reference

| Variable | Default | Description |
|---|---|---|
| `DISCORD_TOKEN` | — | Required. Bot token from Discord Developer Portal |
| `POSTGRES_DSN` | `postgresql://localhost:5432/relay` | PostgreSQL connection string |
| `REDIS_DSN` | `redis://localhost:6379/0` | Redis connection string |
| `LAVALINK_HOST` | `localhost` | Lavalink node host |
| `LAVALINK_PORT` | `2333` | Lavalink node port |
| `LAVALINK_PASSWORD` | `youshallnotpass` | Lavalink node password |
| `TOPGG_TOKEN` | optional | Top.gg API token for vote tracking |
| `OWNER_IDS` | — | Comma-separated Discord user IDs with owner access |

---

## Contributing

Pull requests are welcome. For significant changes, open an issue first to discuss what you'd like to change.

```bash
# Fork → branch → commit → PR
git checkout -b feature/your-feature-name
```

Please keep code style consistent with the existing codebase — type hints, `Final` constants, async throughout.

---

## License

[MIT](LICENSE) — free to use, modify, and distribute.

---

<div align="center">

made with intent &nbsp;·&nbsp; relay v2.0.0

</div>
