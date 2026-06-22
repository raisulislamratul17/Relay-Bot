
```text
╔══════════════════════════════════════════════════════════════╗
║                    ██████  ███████  ██       █████  ██    ██ ║
║                    ██   ██ ██      ██      ██   ██  ██  ██  ║
║                    ██████  █████   ██      ███████   ████   ║
║                    ██   ██ ██      ██      ██   ██    ██    ║
║                    ██   ██ ███████ ███████ ██   ██    ██    ║
╚══════════════════════════════════════════════════════════════╝

        ╔════════════════════════════════════════════════╗
        ║              RELAY BOT v2.0.0                 ║
        ║  Multi-Purpose Discord Bot — Full Stack       ║
        ╚════════════════════════════════════════════════╝
```

```text
▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
▓  SYSTEM HEALTH :: relay.daemon                      ▓
▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓

  STATUS .......... ● ONLINE         UPTIME ........... ∞
  SHARDS .......... 1/1              LATENCY .......... <20ms
  SERVERS ......... 0                USERS ............ 0
  LAVALINK ........ ◇ CONNECTED      POSTGRES ......... ◇ POOLED
  REDIS ........... ◇ CONNECTED      MEMORY ........... ████░░ 64%

▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
```

---

```text
C:\Users\Admin\Documents\Relay- Ultimate Discord Bot\relay-bot> features /list

 MODULE              STATUS   COMMANDS
 ─────────────────────────────────────────────────────
 Moderation          [ACTIVE] ban, kick, mute, warn, purge, snipe, lock, nick, softban
 Jail                [ACTIVE] jail, unjail, setup, channel, log, dm, strip
 AutoMod             [ACTIVE] automod setup, enable, disable, whitelist
 AntiNuke            [ACTIVE] antinuke enable, extraowner, whitelist
 VoiceMaster         [ACTIVE] voicemaster setup, voice (rename/lock/hide/claim)
 Music               [ACTIVE] play, pause, skip, queue, loop, shuffle, lyrics, grab
 Leveling            [ACTIVE] leveling, rank, leaderboard, xp config
 Invites             [ACTIVE] invites, inviter, addinvites, clearinvites
 Logging             [ACTIVE] logging setup per 15 event categories
 AutoResponder       [ACTIVE] autoresponder add/remove (keyword → response)
 AutoReact           [ACTIVE] autoreact add/remove (keyword → emoji)
 AutoRole            [ACTIVE] autorole add/remove, selfrole reaction panels
 AntiBot             [ACTIVE] antibot enable, whitelist (auto-kick bots on join)
 WebhookBlock        [ACTIVE] webhookblock enable, mode (delete messages/webhooks)
 Reposters           [ACTIVE] TikTok/Instagram/X auto-reposter per platform
 AutoPost            [ACTIVE] autopost setup (pfp/banner/art on timer)
 Social Notifier     [ACTIVE] notifier setup (YouTube/Twitch/Twitter feeds)
 Giveaways           [ACTIVE] gcreate, gend, greroll
 Polls               [ACTIVE] native Discord polls
 Timers              [ACTIVE] timer tstart/tpause/tresume/tend
 Suggestions         [ACTIVE] suggestions setup, suggest command
 Staff Applications  [ACTIVE] staffapps setup, apply (modal-based flow)
 Feedback            [ACTIVE] feedback setup/report
 OSINT Toolbelt      [ACTIVE] domain/ip lookup, whois, dns, ssl, ports, ping
 Roleplay Commands   [ACTIVE] 60+ socials: hug, kiss, slap, dance, etc.
 Profiles & Embeds   [ACTIVE] profile, embed builder, quote, setprofile
 Customization       [ACTIVE] prefix (guild + personal), ignore, enable/disable
 Utility             [ACTIVE] ping, stats, serverinfo, userinfo, avatar, afk, math
```

---

```text
C:\Users\Admin\Documents\Relay- Ultimate Discord Bot\relay-bot> architecture /diagram

 ┌─────────────────────────────────────────────────────────────────┐
 │                        Discord API (Gateway)                    │
 └──────────────────────────┬──────────────────────────────────────┘
                            │ sharded connection
 ┌──────────────────────────▼──────────────────────────────────────┐
 │                    RelayBot (AutoSharded)                       │
 │  • discord.py 2.7.1   • Hybrid Slash/Prefix    • 22 Cogs       │
 └──────┬──────────────────────┬──────────────────────┬────────────┘
        │                      │                      │
 ┌──────▼──────┐    ┌─────────▼──────┐    ┌──────────▼───────────┐
 │  PostgreSQL │    │     Redis      │    │    Lavalink Node     │
 │  • asyncpg  │    │  • caching     │    │  • wavelink 3.5.x   │
 │  • 35+ tbls │    │  • rate-limit  │    │  • YouTube/Source   │
 │  • auto-DDL │    │  • dedupe      │    │  • 24/7 mode        │
 └─────────────┘    └────────────────┘    └──────────────────────┘

 ┌─────────────────────────────────────────────────────────────────┐
 │                     External Integrations                       │
 │  TikTok/IG/X Reposters • Top.gg Votes • WHOIS/RDAP APIs        │
 │  Social Feed Pollers • Anime Reaction GIF APIs                  │
 └─────────────────────────────────────────────────────────────────┘
```

---

```text
C:\Users\Admin\Documents\Relay- Ultimate Discord Bot\relay-bot> database /schema

 ┌─────────────────────────────────────────────────────────────┐
 │  TABLES: guild_config, user_prefixes, levels, level_config  │
 │  message_counts, voice_stats, live_leaderboards, warnings,  │
 │  invite_attributions, guild_invites_cache, jail_config,     │
 │  jailed_users, automod_config, automod_whitelist,           │
 │  antinuke_config, antinuke_extra_owners, antinuke_whitelist,│
 │  antibot_config, antibot_whitelist, webhookblock_config,    │
 │  webhookblock_whitelist, autoroles, selfrole_panels,        │
 │  logging_config, giveaways, timers, voicemaster_config,     │
 │  temp_channels, suggestions_config, feedback_config,        │
 │  staff_applications_config, user_profiles, saved_embeds,    │
 │  notifier_feeds, autopost_config, greet_config,             │
 │  farewell_config, autoresponder, autoreact, afk_users,      │
 │  name_history, user_notes                                   │
 │                                                             │
 │  TOTAL: 42 tables — auto-created on first connect           │
 └─────────────────────────────────────────────────────────────┘
```

---

```text
C:\Users\Admin\Documents\Relay- Ultimate Discord Bot\relay-bot> quickstart /guide

 PREREQUISITES:
   • Python 3.10+
   • PostgreSQL 14+
   • Redis 6+
   • Java 17+ (for Lavalink server)

 SETUP:

   > git clone https://github.com/raisulislamratul17/Relay-Bot.git
   > cd Relay-Bot
   > pip install -r requirements.txt

   > copy .env.example .env
   > notepad .env
     → DISCORD_TOKEN=your_token_here
     → POSTGRES_DSN=postgresql://user:pass@localhost:5432/relay
     → REDIS_DSN=redis://localhost:6379/0
     → LAVALINK_HOST=localhost
     → LAVALINK_PASSWORD=youshallnotpass

   > python main.py

 COMMANDS:
   All commands available as both /slash and r!prefix
   See feature list above for full command index.

```

```text
╔══════════════════════════════════════════════════════════════╗
║              DEPLOYED FROM CMD WITH ☕ AND ☠                 ║
║            "Works on my machine" — Every Dev Ever           ║
╚══════════════════════════════════════════════════════════════╝
```
