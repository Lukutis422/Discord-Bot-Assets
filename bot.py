import discord
from discord.ext import commands, tasks
from discord import app_commands
from dotenv import load_dotenv
import os
import random
import asyncio
import time
import io
import datetime
import json

load_dotenv()
TOKEN = os.getenv("TOKEN")

# ==================================================
# CONFIG
# ==================================================
GUILD_ID           = 1485761767497011384
TICKET_CATEGORY_ID = 1485764017107767296
STAFF_ROLE_ID      = 1485763799792357549
LOG_CHANNEL_ID     = 1485764231453474937
REP_CHANNEL_ID     = 1485764714087710771
HELP_CHANNEL_ID    = 1485764398248235089

PAYPAL_EMAIL   = "tavo@email.com"
BANK_IBAN      = "LTxxxx xxxx xxxx xxxx"
BANK_RECIPIENT = "LT MARKET"
LTC_ADDRESS    = "LTC_ADRESAS_CIA"
ETH_ADDRESS    = "0xCcd4cd678da9125F44012438fA884ccd1E6B2b2b"
SOL_ADDRESS    = "DbnF9SViN3MWnaafKYGvtBs21boYNAM8ndQaqHEWiFbL"
BUY_PRICE      = 5.00  # Numatytoji kaina /buy komandai (€)

MAIN_COLOR    = discord.Color.from_rgb(0, 170, 255)
SUCCESS_COLOR = discord.Color.from_rgb(0, 200, 100)
DANGER_COLOR  = discord.Color.from_rgb(220, 50, 50)
WARN_COLOR    = discord.Color.from_rgb(255, 165, 0)
FOOTER        = "LT MARKET | Saugūs sandoriai"

REP_COOLDOWN          = 86400   # 24 valandos
AI_COOLDOWN           = 10      # 10 sekundžių
LOW_STOCK_THRESHOLD   = 3       # Perspėjimas kai lieka mažiau nei X produktų
TICKET_DAILY_LIMIT    = 3       # Max ticket'ų per dieną vienam vartotojui
TICKET_INACTIVE_HOURS = 2       # Auto-close po X valandų neaktyvumo
VIP_PURCHASE_THRESHOLD = 5      # Kiek pirkimų reikia VIP gauti
ANTI_RAID_THRESHOLD    = 10     # Narių prisijungimų skaičius per langą
ANTI_RAID_WINDOW       = 300    # Sekundžių langas anti-raid patikrai
STATS_UPDATE_INTERVAL  = 600    # Statistikos kanalo atnaujinimas (sek)

VIP_ROLE_ID      = 0   # Pakeiskite į savo VIP rolės ID
MEMBER_ROLE_ID   = 0   # Pakeiskite į savo "Narys" rolės ID
STATS_CHANNEL_ID = 0   # Pakeiskite į statistikos kanalo ID
WELCOME_CHANNEL_ID    = 0  # Pakeiskite į welcome kanalo ID
SUGGESTION_CHANNEL_ID = 0  # Pakeiskite į siūlymų kanalo ID
STARBOARD_CHANNEL_ID  = 0  # Pakeiskite į starboard kanalo ID
STARBOARD_THRESHOLD   = 3  # Kiek ⭐ reikia patekti į starboard
BOOST_ROLE_ID         = 0  # Rolė už serverio boost'inimą
BOOST_CHANNEL_ID      = 0  # Kanalas kuriame sveikinamas boosteris
UNCLAIMED_REMIND_MIN = 30   # Po kiek minučių ping'inti staff dėl neapsiimto ticket'o

ANTI_SPAM_MESSAGES   = 5    # Kiek žinučių per langą = spam
ANTI_SPAM_WINDOW     = 4    # Sekundžių langas anti-spam patikrai
ANTI_SPAM_MUTE_MIN   = 5    # Kiek minučių nutildyti po spam

BOT_STATUSES = [
    ("watching",  "LT MARKET ticket'ų"),
    ("listening", "!komandos"),
    ("playing",   "Saugus marketplace"),
    ("watching",  "narių: {count}"),
    ("playing",   "Geriausia kokybė 🇱🇹"),
]

BAD_WORDS = [
    "nigger", "nigga", "faggot", "retard", "kike",
]  # Pridėkite savo žodžius

# ==================================================
# SANDĖLIS
# ==================================================
products = {
    "užsisakyti": ["item1:pass1", "item2:pass2", "item3:pass3"],
    "keitykla":   ["exchange1:data1", "exchange2:data2"],
    "pasikeisti": ["trade1:info1", "trade2:info2"],
}

CATEGORY_MAP = {
    "Užsisakyti":        "užsisakyti",
    "Keitykla":          "keitykla",
    "Pasikeisti":        "pasikeisti",
    "Papildyti balansą": "balansas",
}

# ==================================================
# DUOMENŲ SAUGYKLOS
# ==================================================
tickets       = {}   # channel_id -> {user_id, product, order_id, claimed_by, status, payment_method}
user_tickets  = {}   # user_id -> channel_id
balances      = {}   # user_id -> float
rep_cooldowns = {}   # user_id -> timestamp
ai_cooldowns  = {}   # user_id -> timestamp
total_reps    = 0
giveaways     = {}   # message_id -> {channel_id, prize, end_time, participants, ended}
ratings          = []   # list of {user_id, stars, order_id}
blacklist        = {}   # user_id -> {reason, by, timestamp}
purchase_history = {}   # user_id -> [{order_id, product, time, price}]
ticket_spam      = {}   # user_id -> [timestamps of today's tickets]
ticket_last_msg  = {}   # channel_id -> timestamp of last message
promo_codes      = {}   # code -> {discount_pct, uses_left, created_by}
recent_joins     = []   # list of join timestamps (anti-raid)
raid_locked      = False
staff_stats      = {}   # user_id -> {claimed, delivered}
active_sale      = None  # None arba {discount_pct, ends_at, created_by}
unclaimed_pinged = set() # channel_ids jau perspėtų dėl neapsiimto ticket'o
warnings_db      = {}   # user_id -> [{reason, by, timestamp}]
spam_tracker     = {}   # user_id -> [timestamps]
msg_count        = {}   # user_id -> message count
suggestions      = {}   # suggestion_id -> {msg_id, ch_id, author_id, text, status, up, down}
suggestion_seq   = [0]  # mutable counter for suggestion IDs
reaction_roles   = {}   # message_id -> {emoji: role_id}
starboard_posted = set() # message_ids already on starboard

bot_config     = {}   # Dinaminė konfigūracija (išsaugoma data.json)
xp_data        = {}   # user_id -> {"xp": int, "level": int}
xp_cooldowns   = {}   # user_id -> timestamp (XP per žinutę cooldown)
daily_claims   = {}   # user_id -> {"last_claim": float, "streak": int}
work_cooldowns = {}   # user_id -> timestamp
rob_cooldowns  = {}   # user_id -> timestamp

DATA_FILE = "data.json"

AUTO_RESPONSES = {
    "discord.gg":    "🚫 Reklamuoti kitų serverių draudžiama!",
    "kaina":         "💰 Kainas rasi `/kaina` komanda arba atidaryk ticket'ą!",
    "kaip pirkti":   "🛒 Eik į panel kanalą, spausk kategoriją ir atidaryk ticket'ą!",
    "scam":          "⚠️ Jei manote, kad buvote apgauti — atidarykite ticket'ą su įrodymais.",
}

bot_stats = {
    "tickets_created": 0,
    "total_sales":     0,
    "delivered":       0,
    "closed":          0,
}

# ==================================================
# AI ATSAKYMŲ BIBLIOTEKA
# ==================================================
AI_RESPONSES = [
    {
        "keywords": ["kaina", "price", "kiek kainuoja", "kaip kainuoja", "cost", "kiek"],
        "title": "💰 Kainodara",
        "desc": (
            "Kainodara priklauso nuo kategorijos ir pasirinkto produkto.\n\n"
            "📌 Tikslią kainą gausite atidarę ticket'ą.\n"
            "Staff greitai atsakys ir pateiks pasiūlymą."
        ),
    },
    {
        "keywords": ["kaip pirkti", "kaip užsisakyti", "buy", "pirkimas", "užsakymas", "kaip veikia"],
        "title": "🛒 Kaip pirkti?",
        "desc": (
            "**Pirkimo procesas:**\n\n"
            "1️⃣ Eikite į ticket kanalą\n"
            "2️⃣ Pasirinkite kategoriją iš meniu\n"
            "3️⃣ Pasirinkite apmokėjimo būdą\n"
            "4️⃣ Atlikite mokėjimą ir atsiųskite įrodymą\n"
            "5️⃣ Staff patvirtins ir pristatys produktą"
        ),
    },
    {
        "keywords": ["paypal", "pay pal", "pp"],
        "title": "💙 PayPal mokėjimas",
        "desc": (
            f"**PayPal:** `{PAYPAL_EMAIL}`\n\n"
            "Atlikite mokėjimą ir atsiųskite ekrano kopiją ticket'e.\n"
            "Staff patvirtins ir pristatys produktą."
        ),
    },
    {
        "keywords": ["bank", "bankas", "pavedimas", "iban", "transfer"],
        "title": "🏦 Banko pavedimas",
        "desc": (
            f"**Gavėjas:** `{BANK_RECIPIENT}`\n"
            f"**IBAN:** `{BANK_IBAN}`\n\n"
            "Atlikite pavedimą ir atsiųskite įrodymą ticket'e."
        ),
    },
    {
        "keywords": ["crypto", "ltc", "litecoin", "solana", "sol", "kriptovaliuta"],
        "title": "🪙 Kriptovaliuta",
        "desc": (
            "Palaikome šias kriptovaliutas:\n\n"
            f"🪙 **LTC:** `{LTC_ADDRESS}`\n"
            f"🟣 **SOL:** `{SOL_ADDRESS}`\n\n"
            "Atlikite pervedimą ir atsiųskite transakcijos ID ticket'e."
        ),
    },
    {
        "keywords": ["ticket", "bilietas", "kaip atidaryti", "paramos"],
        "title": "🎫 Ticket sistema",
        "desc": (
            "Norėdami atidaryti ticket'ą:\n\n"
            "1️⃣ Eikite į ticket kanalą\n"
            "2️⃣ Pasirinkite kategoriją iš meniu\n"
            "3️⃣ Privatus kanalas bus sukurtas automatiškai\n\n"
            "⚠️ Galimas tik vienas ticket'as vienu metu."
        ),
    },
    {
        "keywords": ["rep", "reputacija", "atsiliepimai", "review", "vouch"],
        "title": "⭐ Rep / Atsiliepimai",
        "desc": (
            "Norėdami palikti atsiliepimą:\n\n"
            "Parašykite `+rep` rep kanale!\n\n"
            "Galima rašyti kartą per 24 valandas.\n"
            "Visi atsiliepimai matomi visiems nariams."
        ),
    },
    {
        "keywords": ["stock", "sandėlis", "atsargos", "ar turite", "ar yra"],
        "title": "📦 Sandėlio info",
        "desc": (
            "Sandėlyje turimi produktai:\n\n"
            + "\n".join(
                f"• **{k.capitalize()}** — `{len(v)}` vnt."
                for k, v in products.items()
            )
            + "\n\n📌 Tikslesnei infot atidarykite ticket'ą."
        ),
    },
    {
        "keywords": ["produktas", "product", "ką parduodate", "ką turite", "parduodate"],
        "title": "🛒 Mūsų produktai",
        "desc": (
            "Siūlome šias kategorijas:\n\n"
            "🛒 **Užsisakyti** — nauji produktai\n"
            "🔄 **Keitykla** — produktų keitimas\n"
            "📦 **Pasikeisti** — keitimosi paslauga\n\n"
            "Atidarykite ticket'ą ir sužinokite daugiau!"
        ),
    },
    {
        "keywords": ["support", "pagalba", "help", "problema", "issue"],
        "title": "🆘 Pagalba",
        "desc": (
            "Kilus klausimų ar problemų:\n\n"
            "1️⃣ Atidarykite ticket'ą\n"
            "2️⃣ Aprašykite problemą\n"
            "3️⃣ Staff padės kuo greičiau\n\n"
            "⚡ Vidutinis atsakymo laikas: < 30 min."
        ),
    },
]

AI_FALLBACK = (
    "Nesu tikras dėl šio klausimo, tačiau rekomenduoju atidaryti ticket'ą — "
    "staff mielai padės! 😊"
)


def get_ai_response(text: str):
    text_lower = text.lower()
    for entry in AI_RESPONSES:
        if any(kw in text_lower for kw in entry["keywords"]):
            return entry
    return None


# ==================================================
# INTENTS & BOT
# ==================================================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True


async def get_prefix(bot_obj, message):
    return bot_config.get("prefix", "!")


bot = commands.Bot(command_prefix=get_prefix, intents=intents)


# ==================================================
# PAGALBINĖS FUNKCIJOS
# ==================================================
def is_staff(member: discord.Member) -> bool:
    return any(r.id == STAFF_ROLE_ID for r in member.roles)


# ==================================================
# DUOMENŲ IŠSAUGOJIMAS / ĮKĖLIMAS (JSON)
# ==================================================
def save_data():
    global total_reps
    try:
        data = {
            "balances":         {str(k): v for k, v in balances.items()},
            "blacklist":        {str(k): v for k, v in blacklist.items()},
            "warnings_db":      {str(k): v for k, v in warnings_db.items()},
            "purchase_history": {str(k): v for k, v in purchase_history.items()},
            "promo_codes":      promo_codes,
            "ratings":          ratings,
            "rep_cooldowns":    {str(k): v for k, v in rep_cooldowns.items()},
            "total_reps":       total_reps,
            "reaction_roles":   {str(k): v for k, v in reaction_roles.items()},
            "starboard_posted": list(starboard_posted),
            "msg_count":        {str(k): v for k, v in msg_count.items()},
            "tickets":          {str(k): v for k, v in tickets.items()},
            "bot_config":       bot_config,
            "xp_data":          {str(k): v for k, v in xp_data.items()},
            "daily_claims":     {str(k): v for k, v in daily_claims.items()},
        }
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    except Exception as e:
        print(f"[SAVE_DATA] Klaida: {e}")


def load_data():
    global balances, blacklist, warnings_db, purchase_history, promo_codes
    global ratings, rep_cooldowns, total_reps, reaction_roles, starboard_posted, msg_count, tickets
    global bot_config, xp_data, daily_claims
    if not os.path.exists(DATA_FILE):
        print("[LOAD_DATA] data.json nerastas — pradedame nuo tuščio.")
        return
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        balances         = {int(k): v for k, v in data.get("balances", {}).items()}
        blacklist        = {int(k): v for k, v in data.get("blacklist", {}).items()}
        warnings_db      = {int(k): v for k, v in data.get("warnings_db", {}).items()}
        purchase_history = {int(k): v for k, v in data.get("purchase_history", {}).items()}
        promo_codes      = data.get("promo_codes", {})
        ratings          = data.get("ratings", [])
        rep_cooldowns    = {int(k): v for k, v in data.get("rep_cooldowns", {}).items()}
        total_reps       = data.get("total_reps", 0)
        reaction_roles   = {int(k): v for k, v in data.get("reaction_roles", {}).items()}
        starboard_posted = set(data.get("starboard_posted", []))
        msg_count        = {int(k): v for k, v in data.get("msg_count", {}).items()}
        tickets          = {int(k): v for k, v in data.get("tickets", {}).items()}
        bot_config       = data.get("bot_config", {})
        xp_data          = {int(k): v for k, v in data.get("xp_data", {}).items()}
        daily_claims     = {int(k): v for k, v in data.get("daily_claims", {}).items()}
        apply_config()
        print(f"[LOAD_DATA] Duomenys įkelti iš {DATA_FILE}")
    except Exception as e:
        print(f"[LOAD_DATA] Klaida: {e}")


def apply_config():
    global STAFF_ROLE_ID, LOG_CHANNEL_ID, REP_CHANNEL_ID, HELP_CHANNEL_ID
    global VIP_ROLE_ID, MEMBER_ROLE_ID, STATS_CHANNEL_ID, WELCOME_CHANNEL_ID
    global SUGGESTION_CHANNEL_ID, STARBOARD_CHANNEL_ID, BOOST_ROLE_ID, BOOST_CHANNEL_ID
    global PAYPAL_EMAIL, BANK_IBAN, BANK_RECIPIENT, LTC_ADDRESS, SOL_ADDRESS
    global BUY_PRICE, TICKET_DAILY_LIMIT, VIP_PURCHASE_THRESHOLD, STARBOARD_THRESHOLD
    global BAD_WORDS, AUTO_RESPONSES
    c = bot_config
    if c.get("staff_role_id"):           STAFF_ROLE_ID           = int(c["staff_role_id"])
    if c.get("log_channel_id"):          LOG_CHANNEL_ID          = int(c["log_channel_id"])
    if c.get("rep_channel_id"):          REP_CHANNEL_ID          = int(c["rep_channel_id"])
    if c.get("help_channel_id"):         HELP_CHANNEL_ID         = int(c["help_channel_id"])
    if c.get("vip_role_id"):             VIP_ROLE_ID             = int(c["vip_role_id"])
    if c.get("member_role_id"):          MEMBER_ROLE_ID          = int(c["member_role_id"])
    if c.get("stats_channel_id"):        STATS_CHANNEL_ID        = int(c["stats_channel_id"])
    if c.get("welcome_channel_id"):      WELCOME_CHANNEL_ID      = int(c["welcome_channel_id"])
    if c.get("suggestion_channel_id"):   SUGGESTION_CHANNEL_ID   = int(c["suggestion_channel_id"])
    if c.get("starboard_channel_id"):    STARBOARD_CHANNEL_ID    = int(c["starboard_channel_id"])
    if c.get("boost_role_id"):           BOOST_ROLE_ID           = int(c["boost_role_id"])
    if c.get("boost_channel_id"):        BOOST_CHANNEL_ID        = int(c["boost_channel_id"])
    if c.get("paypal_email"):            PAYPAL_EMAIL            = c["paypal_email"]
    if c.get("bank_iban"):               BANK_IBAN               = c["bank_iban"]
    if c.get("bank_recipient"):          BANK_RECIPIENT          = c["bank_recipient"]
    if c.get("ltc_address"):             LTC_ADDRESS             = c["ltc_address"]
    if c.get("sol_address"):             SOL_ADDRESS             = c["sol_address"]
    if c.get("buy_price") is not None:   BUY_PRICE               = float(c["buy_price"])
    if c.get("ticket_daily_limit"):      TICKET_DAILY_LIMIT      = int(c["ticket_daily_limit"])
    if c.get("vip_purchase_threshold"):  VIP_PURCHASE_THRESHOLD  = int(c["vip_purchase_threshold"])
    if c.get("starboard_threshold"):     STARBOARD_THRESHOLD     = int(c["starboard_threshold"])
    if "bad_words"       in c and c["bad_words"]       is not None: BAD_WORDS      = c["bad_words"]
    if "auto_responses"  in c and c["auto_responses"]  is not None: AUTO_RESPONSES = c["auto_responses"]


# XP sistemos pagalbinės funkcijos
def xp_needed_for_level(level: int) -> int:
    return 50 * (level ** 2) if level > 0 else 0


def calc_level_from_xp(total_xp: int) -> int:
    level = 0
    while total_xp >= xp_needed_for_level(level + 1):
        level += 1
    return level


async def handle_level_up(guild: discord.Guild, member: discord.Member, new_level: int):
    level_roles = bot_config.get("level_roles", {})
    role_id = level_roles.get(str(new_level))
    if role_id:
        role = guild.get_role(int(role_id))
        if role:
            try:
                await member.add_roles(role, reason=f"Pasiektas {new_level} lygis")
            except Exception:
                pass
    xp_total     = xp_data.get(member.id, {}).get("xp", 0)
    xp_for_next  = xp_needed_for_level(new_level + 1)
    embed = discord.Embed(
        title="🎊 Lygis kilo!",
        description=(
            f"{member.mention} pasiekė **{new_level}** lygį! 🎉\n\n"
            f"📊 XP: `{xp_total}` / `{xp_for_next}` (iki kito lygio)"
        ),
        color=discord.Color.gold(),
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text=FOOTER)
    lv_ch_id = bot_config.get("level_up_channel_id", 0)
    if lv_ch_id:
        ch = guild.get_channel(int(lv_ch_id))
        if ch:
            try:
                await ch.send(embed=embed)
                return
            except Exception:
                pass
    try:
        dm_embed = embed.copy()
        dm_embed.description = (
            f"Sveikiname! Jūs pasiekėte **{new_level}** lygį serverio **{guild.name}**! 🎉\n\n"
            f"📊 Iš viso XP: `{xp_total}`"
        )
        await member.send(embed=dm_embed)
    except Exception:
        pass


@tasks.loop(minutes=5)
async def auto_save():
    save_data()
    print("[AUTO_SAVE] Duomenys išsaugoti.")


async def log_action(guild: discord.Guild, title: str | None, desc: str | None, color=MAIN_COLOR, embed: discord.Embed = None):
    if not LOG_CHANNEL_ID:
        return
    ch = guild.get_channel(LOG_CHANNEL_ID)
    if not ch:
        return
    if embed is None:
        embed = discord.Embed(title=title, description=desc, color=color, timestamp=discord.utils.utcnow())
        embed.set_footer(text=FOOTER)
    await ch.send(embed=embed)


def build_panel_embed(guild: discord.Guild | None = None):
    avg_rating = sum(r["stars"] for r in ratings) / len(ratings) if ratings else 0
    stars_bar  = ("⭐" * round(avg_rating) + "☆" * (5 - round(avg_rating))) if ratings else "☆☆☆☆☆"
    total_items = sum(len(v) for v in products.values())

    desc_lines = [
        "╔══════════════════════════════╗",
        "║   **Sveiki atvykę į LT MARKET!**   ║",
        "╚══════════════════════════════╝",
        "",
        "Pasirinkite kategoriją iš meniu žemiau:",
        "",
        "🛒 **Užsisakyti** — nauja prekė",
        "🔄 **Keitykla** — produkto keitimas",
        "📦 **Pasikeisti** — keitimosi paslauga",
        "💰 **Papildyti balansą** — įdėkite lėšų",
        "",
        "⚡ Greitas atsakymas • 🔒 100% saugūs sandoriai • 🇱🇹 LT serveris",
    ]
    embed = discord.Embed(
        title="🏪 LT MARKET — Pirkimų Centras",
        description="\n".join(desc_lines),
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    if guild and guild.icon:
        embed.set_thumbnail(url=guild.icon.url)

    embed.add_field(
        name="📦 Sandėlis",
        value="\n".join(
            f"`{k.capitalize()}:` **{len(v)}** vnt." + (" ⚠️" if len(v) < LOW_STOCK_THRESHOLD else "")
            for k, v in products.items()
        ) + f"\n\n**Iš viso:** `{total_items}` vnt.",
        inline=True
    )
    embed.add_field(
        name="📊 Statistika",
        value=(
            f"🎫 Ticket'ai: **{bot_stats['tickets_created']}**\n"
            f"📦 Pristatyta: **{bot_stats['delivered']}**\n"
            f"👥 Nariai: **{guild.member_count if guild else '—'}**\n"
            f"⭐ Įvertinimas: {stars_bar}\n"
            f"`{avg_rating:.1f}/5` iš `{len(ratings)}` atsil."
        ),
        inline=True
    )
    embed.add_field(
        name="💳 Priimami mokėjimai",
        value="💙 PayPal  •  🏦 Bankas\n🪙 LTC  •  🟣 Solana",
        inline=False
    )
    embed.set_footer(text=f"LT MARKET | Saugūs sandoriai • Atnaujinta")
    return embed


# ==================================================
# SANDĖLIO PERSPĖJIMAS
# ==================================================
async def check_low_stock(guild: discord.Guild, kategorija: str):
    stock = products.get(kategorija, [])
    if len(stock) < LOW_STOCK_THRESHOLD:
        ch = guild.get_channel(LOG_CHANNEL_ID)
        if not ch:
            return
        staff = guild.get_role(STAFF_ROLE_ID)
        embed = discord.Embed(
            title="⚠️ Sandėlio perspėjimas!",
            description=(
                f"📦 **Kategorija:** `{kategorija}`\n"
                f"🔢 **Liko:** `{len(stock)}` vnt.\n\n"
                f"Papildykite sandėlį naudodami:\n"
                f"`!addstock {kategorija} <produktas>`"
            ),
            color=WARN_COLOR,
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=FOOTER)
        mention = staff.mention if staff else ""
        await ch.send(content=f"⚠️ {mention}", embed=embed)
        print(f"[LOW STOCK] '{kategorija}' — liko {len(stock)} vnt.")


# ==================================================
# TRANSCRIPT PAGALBINĖ FUNKCIJA
# ==================================================
async def send_transcript(channel: discord.TextChannel, user: discord.Member | None, guild: discord.Guild, data: dict | None):
    lines = []
    lines.append(f"=== LT MARKET | Ticket Transcript ===")
    lines.append(f"Kanalas: #{channel.name}")
    if data:
        lines.append(f"Užsakymo nr: #{data.get('order_id', 'N/A')}")
        lines.append(f"Kategorija: {data.get('product', 'N/A')}")
        lines.append(f"Apmokėjimo būdas: {data.get('payment_method', 'Nenurodyta')}")
        lines.append(f"Būsena: {data.get('status', 'N/A')}")
        lines.append(f"Apsiėmė: {data.get('claimed_by', 'Niekas')}")
    lines.append("=" * 40)
    lines.append("")

    try:
        async for msg in channel.history(limit=500, oldest_first=True):
            ts = msg.created_at.strftime("%Y-%m-%d %H:%M:%S")
            content = msg.content or ""
            attachments = " ".join(f"[Prisegtas failas: {a.filename}]" for a in msg.attachments)
            embeds_text = f" [Embed: {msg.embeds[0].title}]" if msg.embeds else ""
            lines.append(f"[{ts}] {msg.author.display_name}: {content}{attachments}{embeds_text}")
    except Exception as e:
        lines.append(f"[Klaida skaitant žinutes: {e}]")

    transcript_text = "\n".join(lines)
    file_bytes = io.BytesIO(transcript_text.encode("utf-8"))
    filename = f"transcript-{channel.name}.txt"

    if user:
        try:
            file_bytes.seek(0)
            dm_embed = discord.Embed(
                title="📋 Ticket'o Transcript",
                description=(
                    f"Jūsų ticket'o **#{channel.name}** pokalbio istorija.\n\n"
                    "Saugokite šį failą kaip įrodymą."
                ),
                color=MAIN_COLOR,
                timestamp=discord.utils.utcnow()
            )
            dm_embed.set_footer(text=FOOTER)
            await user.send(embed=dm_embed, file=discord.File(file_bytes, filename=filename))
        except Exception:
            pass

    log_ch = guild.get_channel(LOG_CHANNEL_ID)
    if log_ch:
        try:
            file_bytes.seek(0)
            log_embed = discord.Embed(
                title="📋 Ticket Transcript išsaugotas",
                description=f"**Kanalas:** #{channel.name}\n**Vartotojas:** {user.mention if user else 'Nežinomas'}",
                color=MAIN_COLOR,
                timestamp=discord.utils.utcnow()
            )
            log_embed.set_footer(text=FOOTER)
            await log_ch.send(embed=log_embed, file=discord.File(file_bytes, filename=filename))
        except Exception:
            pass


# ==================================================
# TICKET VERTINIMO SISTEMA
# ==================================================
STAR_LABELS = {1: "😞 Labai blogai", 2: "😕 Blogai", 3: "😐 Normaliai", 4: "😊 Gerai", 5: "🤩 Puikiai"}
STAR_COLORS = {1: DANGER_COLOR, 2: WARN_COLOR, 3: discord.Color.light_grey(), 4: SUCCESS_COLOR, 5: discord.Color.gold()}


class RatingView(discord.ui.View):
    def __init__(self, guild_id: int, order_id: int, user_id: int):
        super().__init__(timeout=3600)
        self.guild_id = guild_id
        self.order_id = order_id
        self.user_id  = user_id
        self.rated    = False

    async def _handle_rating(self, interaction: discord.Interaction, stars: int):
        if self.rated:
            return await interaction.response.send_message("⚠️ Jau įvertinote šį užsakymą.", ephemeral=True)
        self.rated = True
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(
            embed=discord.Embed(
                title="✅ Ačiū už įvertinimą!",
                description=f"Jūs įvertinote: **{stars}** ⭐ — {STAR_LABELS[stars]}\n\nTai padeda mums tobulėti!",
                color=STAR_COLORS[stars],
                timestamp=discord.utils.utcnow()
            ).set_footer(text=FOOTER),
            view=self
        )
        ratings.append({"user_id": self.user_id, "stars": stars, "order_id": self.order_id})
        save_data()

        guild = bot.get_guild(self.guild_id)
        if guild and REP_CHANNEL_ID:
            rep_ch = guild.get_channel(REP_CHANNEL_ID)
            if rep_ch:
                user = guild.get_member(self.user_id)
                avg = sum(r["stars"] for r in ratings) / len(ratings) if ratings else 0
                bar_5 = "⭐" * stars + "☆" * (5 - stars)
                avg_bar_filled = int(round(avg))
                embed = discord.Embed(
                    title="⭐ Naujas įvertinimas!",
                    description=(
                        f"**Vartotojas:** {user.mention if user else f'<@{self.user_id}>'}\n"
                        f"**Užsakymo nr:** `#{self.order_id}`\n"
                        f"**Įvertinimas:** {bar_5} `{stars}/5`\n"
                        f"**Komentaras:** {STAR_LABELS[stars]}"
                    ),
                    color=STAR_COLORS[stars],
                    timestamp=discord.utils.utcnow()
                )
                embed.add_field(
                    name="📊 Bendras įvertinimas",
                    value=f"{'⭐' * avg_bar_filled + '☆' * (5 - avg_bar_filled)} `{avg:.1f}/5` iš `{len(ratings)}` atsiliepimų",
                    inline=False
                )
                if user:
                    embed.set_thumbnail(url=user.display_avatar.url)
                embed.set_footer(text=FOOTER)
                await rep_ch.send(embed=embed)
        self.stop()

    @discord.ui.button(label="⭐ 1", style=discord.ButtonStyle.danger)
    async def star1(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._handle_rating(interaction, 1)

    @discord.ui.button(label="⭐ 2", style=discord.ButtonStyle.secondary)
    async def star2(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._handle_rating(interaction, 2)

    @discord.ui.button(label="⭐ 3", style=discord.ButtonStyle.secondary)
    async def star3(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._handle_rating(interaction, 3)

    @discord.ui.button(label="⭐ 4", style=discord.ButtonStyle.success)
    async def star4(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._handle_rating(interaction, 4)

    @discord.ui.button(label="⭐ 5", style=discord.ButtonStyle.success)
    async def star5(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._handle_rating(interaction, 5)


async def send_rating_request(user: discord.Member | None, guild_id: int, order_id: int | None):
    if not user or not order_id:
        return
    try:
        embed = discord.Embed(
            title="⭐ Įvertinkite mūsų paslaugą!",
            description=(
                f"🧾 **Užsakymo nr:** `#{order_id}`\n\n"
                "Kaip vertinate **LT MARKET** paslaugą?\n"
                "Paspauskite žvaigždutę žemiau — tai užima tik sekundę!\n\n"
                "Jūsų nuomonė padeda mums tobulėti. 🙏"
            ),
            color=discord.Color.gold(),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=FOOTER)
        await user.send(embed=embed, view=RatingView(guild_id, order_id, user.id))
    except Exception:
        pass


# ==================================================
# CLOSE CONFIRM VIEW
# ==================================================
class CloseConfirmView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=30)

    @discord.ui.button(label="Taip, uždaryti", style=discord.ButtonStyle.danger, emoji="❌")
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            return await interaction.response.send_message("❌ Tik staff gali uždaryti.", ephemeral=True)
        channel_id = interaction.channel.id
        data = tickets.pop(channel_id, None)
        user = None
        if data:
            user_tickets.pop(data["user_id"], None)
            bot_stats["closed"] += 1
            user = interaction.guild.get_member(data["user_id"])
            save_data()
        await interaction.response.send_message("🔒 Transcript siunčiamas ir kanalas uždaromas...")
        await send_transcript(interaction.channel, user, interaction.guild, data)
        if data:
            asyncio.create_task(send_rating_request(user, interaction.guild.id, data.get("order_id")))
        await log_action(interaction.guild, "🔒 Ticket uždarytas",
                         f"**Kanalas:** {interaction.channel.name}\n**Uždarytas:** {interaction.user.mention}",
                         DANGER_COLOR)
        await asyncio.sleep(2)
        await interaction.channel.delete()

    @discord.ui.button(label="Atšaukti", style=discord.ButtonStyle.secondary, emoji="↩️")
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("↩️ Atšaukta.", ephemeral=True)
        self.stop()


# ==================================================
# DELIVERY DONE VIEW — posted after staff claims ticket
# ==================================================
class DeliveryDoneView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Baigta pristatyti ✅", style=discord.ButtonStyle.success, emoji="📦", custom_id="ticket:delivery_done")
    async def delivery_done(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            return await interaction.response.send_message("❌ Tik staff gali pažymėti kaip pristatyta.", ephemeral=True)
        data = tickets.get(interaction.channel.id)
        if data and data.get("status") == "delivered":
            return await interaction.response.send_message("⚠️ Šis užsakymas jau pažymėtas kaip pristatytas.", ephemeral=True)

        button.disabled = True
        button.label = "✅ Pristatyta"
        await interaction.response.edit_message(view=self)

        done_embed = discord.Embed(
            title="📦 Pristatymas Patvirtintas",
            description=(
                f"{interaction.user.mention} patvirtino, kad užsakymas baigtas.\n\n"
                "✅ Produktas turėtų būti pristatytas. Jei gavote produktą — ačiū!\n"
                "❓ Problemos atveju — naudokite 🔔 Informuoti arba susisiekite su staff."
            ),
            color=SUCCESS_COLOR,
            timestamp=discord.utils.utcnow()
        )
        done_embed.add_field(name="👤 Staff", value=interaction.user.mention, inline=True)
        if data:
            done_embed.add_field(name="🧾 Užsakymo nr.", value=f"`#{data.get('order_id', '?')}`", inline=True)
        done_embed.set_footer(text=FOOTER)
        await interaction.channel.send(embed=done_embed)
        await log_action(interaction.guild, "📦 Baigta pristatyti",
                         f"**Kanalas:** {interaction.channel.name}\n**Staff:** {interaction.user.mention}")


# ==================================================
# TICKET BUTTONS (persistent)
# ==================================================
class TicketButtons(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Apsiimti", style=discord.ButtonStyle.success, emoji="🔒", custom_id="ticket:claim")
    async def claim(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            return await interaction.response.send_message("❌ Tik staff gali apsiimti.", ephemeral=True)
        data = tickets.get(interaction.channel.id)
        if data and data.get("claimed_by"):
            return await interaction.response.send_message(
                f"⚠️ Jau apsiėmė **{data['claimed_by']}**.", ephemeral=True
            )
        if data:
            data["claimed_by"] = interaction.user.name
            ss = staff_stats.setdefault(interaction.user.id, {"claimed": 0, "delivered": 0})
            ss["claimed"] += 1
            unclaimed_pinged.discard(interaction.channel.id)
        button.label = f"Apsiėmė {interaction.user.name}"
        button.disabled = True
        button.style = discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)

        claim_embed = discord.Embed(
            title="🔒 Ticket Apsiimtas",
            description=(
                f"{interaction.user.mention} apsiėmė šį ticket'ą ir pradėjo jį tvarkyti.\n\n"
                "⏳ **Prašome palaukti** — netrukus bus aptarnauti."
            ),
            color=SUCCESS_COLOR,
            timestamp=discord.utils.utcnow()
        )
        claim_embed.add_field(name="👤 Staff", value=interaction.user.mention, inline=True)
        claim_embed.add_field(name="📋 Kanalas", value=interaction.channel.mention, inline=True)
        claim_embed.add_field(
            name="📦 Kategorija",
            value=data.get("product", "Nežinoma") if data else "Nežinoma",
            inline=True
        )
        claim_embed.set_thumbnail(url=interaction.user.display_avatar.url)
        claim_embed.set_footer(text=f"Jei kyla problemų — naudokite 🔔 Informuoti • {FOOTER}")
        await interaction.channel.send(embed=claim_embed, view=DeliveryDoneView())

        await log_action(interaction.guild, "🔒 Ticket apsiimtas",
                         f"**Kanalas:** {interaction.channel.name}\n**Staff:** {interaction.user.mention}")
        print(f"[CLAIM] {interaction.user} apsiėmė {interaction.channel.name}")

    @discord.ui.button(label="Uždaryti", style=discord.ButtonStyle.danger, emoji="❌", custom_id="ticket:close")
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            return await interaction.response.send_message("❌ Tik staff gali uždaryti.", ephemeral=True)
        embed = discord.Embed(
            title="⚠️ Uždaryti ticket?",
            description="Ar tikrai norite uždaryti? Kanalas bus ištrintas.",
            color=DANGER_COLOR,
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=FOOTER)
        await interaction.response.send_message(embed=embed, view=CloseConfirmView())

    @discord.ui.button(label="Informuoti", emoji="🔔", style=discord.ButtonStyle.secondary, custom_id="ticket:notify")
    async def notify(self, interaction: discord.Interaction, button: discord.ui.Button):
        staff = interaction.guild.get_role(STAFF_ROLE_ID)
        await interaction.response.send_message(f"🔔 {staff.mention} — klientas laukia pagalbos!")


# ==================================================
# CRYPTO SENT VIEW (dinaminis, ne persistent)
# ==================================================
class CryptoSentView(discord.ui.View):
    def __init__(self, coin: str):
        super().__init__(timeout=120)
        self.coin = coin

    @discord.ui.button(label="✅ Siunčiau mokėjimą", style=discord.ButtonStyle.success)
    async def sent(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = tickets.get(interaction.channel.id if interaction.channel else None)
        if not data or interaction.user.id != data["user_id"]:
            return await interaction.response.send_message(
                "❌ Tik užsakymo savininkas gali tai paspausti.", ephemeral=True
            )
        button.disabled = True
        await interaction.response.edit_message(view=self)

        checking_embed = discord.Embed(
            title=f"🔍 Tikrinama {self.coin} blockchain...",
            description=(
                "⏳ **Jungiamasi prie tinklo...**\n"
                "📡 Ieškoma transakcijos..."
            ),
            color=WARN_COLOR,
            timestamp=discord.utils.utcnow()
        )
        checking_embed.set_footer(text=FOOTER)
        msg = await interaction.channel.send(embed=checking_embed)

        await asyncio.sleep(random.randint(3, 6))

        results = [
            ("⏳ Laukiama patvirtinimų",
             "Tinklas aptiko transakciją. Laukiama 1/3 patvirtinimų."),
            ("🔄 1/3 patvirtinimų",
             "Transakcija randama blokų grandinėje. Daugiau mazgų patvirtins netrukus."),
            ("📡 Transakcija aptikta",
             "Patvirtinimų skaičius auga. Staff peržiūrės ir patvirtins."),
        ]
        status_title, status_desc = random.choice(results)

        result_embed = discord.Embed(
            title=f"⛓️ {self.coin} | {status_title}",
            description=(
                f"**Statusas:** `{status_desc}`\n\n"
                "📋 **Tolesni veiksmai:**\n"
                "Staff peržiūrės transakciją ir patvirtins mokėjimą.\n\n"
                "⚠️ *Tai gali užtrukti kelias minutes.*"
            ),
            color=MAIN_COLOR,
            timestamp=discord.utils.utcnow()
        )
        result_embed.set_footer(text=FOOTER)
        await msg.edit(embed=result_embed)


# ==================================================
# CONFIRM PAYMENT VIEW (persistent)
# ==================================================
class ConfirmPaymentView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="✅ Patvirtinti mokėjimą", style=discord.ButtonStyle.success, custom_id="payment:confirm")
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            return await interaction.response.send_message("❌ Tik staff gali patvirtinti.", ephemeral=True)

        await interaction.response.defer()

        channel_id = interaction.channel.id
        data = tickets.get(channel_id)
        if not data:
            return await interaction.followup.send("❌ Ticket duomenys nerasti.", ephemeral=True)
        if data.get("status") == "delivered":
            return await interaction.followup.send("⚠️ Šis užsakymas jau pristatytas.", ephemeral=True)

        category = data.get("product", "užsisakyti")
        stock = products.get(category, [])
        if not stock:
            return await interaction.followup.send(
                "❌ **Sandėlis tuščias** šiai kategorijai. Papildykite produktus.", ephemeral=True
            )

        item = random.choice(stock)
        stock.remove(item)
        data["status"] = "delivered"
        bot_stats["delivered"] += 1
        bot_stats["total_sales"] += 1
        asyncio.create_task(check_low_stock(interaction.guild, category))
        ss = staff_stats.setdefault(interaction.user.id, {"claimed": 0, "delivered": 0})
        ss["delivered"] += 1

        user = interaction.guild.get_member(data["user_id"])
        purchase_history.setdefault(data["user_id"], []).append({
            "order_id": data["order_id"],
            "product":  category,
            "time":     time.time(),
            "price":    BUY_PRICE,
            "status":   "pristatyta",
        })
        save_data()
        if user:
            asyncio.create_task(_check_vip(user, interaction.guild))
        dm_ok = True
        try:
            dm_embed = discord.Embed(
                title="✅ Užsakymas pristatytas!",
                description=(
                    f"**Užsakymo nr:** `#{data['order_id']}`\n\n"
                    f"**Jūsų produktas:**\n```{item}```\n\n"
                    "🙏 Ačiū, kad pirkote **LT MARKET**!\n"
                    "Kilus klausimų — susisiekite su staff."
                ),
                color=SUCCESS_COLOR,
                timestamp=discord.utils.utcnow()
            )
            dm_embed.set_footer(text=FOOTER)
            if user:
                await user.send(embed=dm_embed)
        except Exception:
            dm_ok = False

        button.disabled = True
        button.label = "✅ Patvirtinta"
        await interaction.message.edit(view=self)

        done_embed = discord.Embed(
            title="🎉 Užsakymas pristatytas!",
            description=(
                f"Jūsų užsakymas sėkmingai įvykdytas!\n\n"
                f"Produktas išsiųstas **privačiai DM žinute**."
                + ("\n\n⚠️ *DM nepavyko — patikrinkite privatumo nustatymus.*" if not dm_ok else "")
            ),
            color=SUCCESS_COLOR,
            timestamp=discord.utils.utcnow()
        )
        done_embed.add_field(name="✅ Mokėjimas",    value="Patvirtintas",                inline=True)
        done_embed.add_field(name="📦 Produktas",    value="Išsiųstas į DM" if dm_ok else "⚠️ DM klaida", inline=True)
        done_embed.add_field(name="🧾 Užsakymo nr.", value=f"`#{data['order_id']}`",     inline=True)
        done_embed.add_field(name="⭐ Įvertinimas",  value="Netrukus gausite DM su prašymu įvertinti", inline=False)
        done_embed.set_footer(text=f"Kanalas bus uždarytas po 10 sek. • {FOOTER}")
        await interaction.channel.send(embed=done_embed)

        await log_action(interaction.guild, "📦 Produktas pristatytas",
                         f"**Užsakymo nr:** `#{data['order_id']}`\n"
                         f"**Vartotojas:** {user.mention if user else 'Nežinomas'}\n"
                         f"**Staff:** {interaction.user.mention}",
                         SUCCESS_COLOR)
        print(f"[DELIVERED] Užsakymas #{data['order_id']} → {user}")

        asyncio.create_task(send_rating_request(user, interaction.guild.id, data.get("order_id")))
        await asyncio.sleep(10)
        removed = tickets.pop(channel_id, None)
        if removed:
            user_tickets.pop(removed["user_id"], None)
            save_data()
        try:
            await send_transcript(interaction.channel, user, interaction.guild, data)
            await interaction.channel.delete()
        except Exception:
            pass


# ==================================================
# PAYMENT VIEW (persistent)
# ==================================================
class PaymentView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="💙 PayPal", style=discord.ButtonStyle.secondary, custom_id="pay:paypal")
    async def paypal(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = tickets.get(interaction.channel.id)
        if data:
            data["payment_method"] = "PayPal"
        embed = discord.Embed(
            title="💙 PAYPAL APMOKĖJIMAS",
            description=(
                f"**PayPal:** `{PAYPAL_EMAIL}`\n\n"
                "**Žingsniai:**\n"
                "1️⃣ Perveskite sumą\n"
                "2️⃣ Atsiųskite ekrano kopiją čia\n"
                "3️⃣ Palaukite staff patvirtinimo"
            ),
            color=discord.Color.from_rgb(0, 112, 186),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=FOOTER)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="🏦 Bankas", style=discord.ButtonStyle.secondary, custom_id="pay:bank")
    async def bank(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = tickets.get(interaction.channel.id)
        if data:
            data["payment_method"] = "Bank"
        embed = discord.Embed(
            title="🏦 BANKO APMOKĖJIMAS",
            description=(
                f"**Gavėjas:** `{BANK_RECIPIENT}`\n"
                f"**IBAN:** `{BANK_IBAN}`\n"
                "**Paskirtis:** `papildymas`\n\n"
                "**Žingsniai:**\n"
                "1️⃣ Atlikite pavedimą\n"
                "2️⃣ Atsiųskite pavedimo ekrano kopiją\n"
                "3️⃣ Palaukite staff patvirtinimo"
            ),
            color=discord.Color.from_rgb(0, 150, 100),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=FOOTER)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="🪙 LTC", style=discord.ButtonStyle.secondary, custom_id="pay:ltc")
    async def ltc(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = tickets.get(interaction.channel.id)
        if data:
            data["payment_method"] = "LTC"
        embed = discord.Embed(
            title="🪙 LITECOIN APMOKĖJIMAS",
            description=(
                f"**LTC adresas:**\n`{LTC_ADDRESS}`\n\n"
                "**Žingsniai:**\n"
                "1️⃣ Siųskite tikslią sumą\n"
                "2️⃣ Paspauskite žemiau kai nusiuntėte\n"
                "3️⃣ Staff patvirtins galutinai"
            ),
            color=discord.Color.from_rgb(180, 180, 180),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=FOOTER)
        await interaction.response.send_message(embed=embed, view=CryptoSentView("LTC"), ephemeral=True)

    @discord.ui.button(label="🟣 Solana", style=discord.ButtonStyle.secondary, custom_id="pay:sol")
    async def sol(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = tickets.get(interaction.channel.id)
        if data:
            data["payment_method"] = "Solana"
        embed = discord.Embed(
            title="🟣 SOLANA APMOKĖJIMAS",
            description=(
                f"**SOL adresas:**\n`{SOL_ADDRESS}`\n\n"
                "**Žingsniai:**\n"
                "1️⃣ Siųskite tikslią sumą\n"
                "2️⃣ Paspauskite žemiau kai nusiuntėte\n"
                "3️⃣ Staff patvirtins galutinai"
            ),
            color=discord.Color.from_rgb(153, 69, 255),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=FOOTER)
        await interaction.response.send_message(embed=embed, view=CryptoSentView("Solana"), ephemeral=True)


# ==================================================
# TICKET SELECT (persistent)
# ==================================================
class TicketSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Užsisakyti",        emoji="🛒", description="Užsisakykite produktą"),
            discord.SelectOption(label="Keitykla",          emoji="🔄", description="Keiskite produktą"),
            discord.SelectOption(label="Pasikeisti",        emoji="📦", description="Keitimosi paslauga"),
            discord.SelectOption(label="Papildyti balansą", emoji="💰", description="Pridėkite balansą į savo paskyrą"),
        ]
        super().__init__(
            placeholder="📌 Pasirinkite kategoriją...",
            options=options,
            custom_id="ticket:select"
        )

    async def callback(self, interaction: discord.Interaction):
        uid = interaction.user.id

        if uid in blacklist:
            entry = blacklist[uid]
            reason = entry.get("reason", "Nenurodytas")
            embed = discord.Embed(
                title="🚫 Esate užblokuotas",
                description=(
                    f"Jūs esate **blacklist'e** ir negalite kurti ticket'ų.\n\n"
                    f"**Priežastis:** {reason}\n\n"
                    "Dėl klaidų susisiekite su serverio administracija."
                ),
                color=DANGER_COLOR,
                timestamp=discord.utils.utcnow()
            )
            embed.set_footer(text=FOOTER)
            return await interaction.response.send_message(embed=embed, ephemeral=True)

        now = time.time()
        today_start = now - (now % 86400)
        spam_times = [t for t in ticket_spam.get(uid, []) if t >= today_start]
        if len(spam_times) >= TICKET_DAILY_LIMIT:
            embed = discord.Embed(
                title="⏳ Per daug ticket'ų",
                description=(
                    f"Šiandien jau sukūrėte **{TICKET_DAILY_LIMIT}** ticket'ų.\n"
                    "Palaukite iki rytojaus arba kreipkitės į staff tiesiogiai."
                ),
                color=WARN_COLOR,
                timestamp=discord.utils.utcnow()
            )
            embed.set_footer(text=FOOTER)
            return await interaction.response.send_message(embed=embed, ephemeral=True)

        if uid in user_tickets:
            ch = interaction.guild.get_channel(user_tickets[uid])
            if ch:
                return await interaction.response.send_message(
                    f"❌ Jau turi atidarytą ticket'ą: {ch.mention}", ephemeral=True
                )
            del user_tickets[uid]

        await interaction.response.defer(ephemeral=True)

        guild          = interaction.guild
        staff          = guild.get_role(STAFF_ROLE_ID)
        category_label = self.values[0]
        category_key   = CATEGORY_MAP.get(category_label, "užsisakyti")
        order_id       = random.randint(1000000, 9999999)

        channel = await guild.create_text_channel(
            name=f"order-{order_id}",
            category=guild.get_channel(TICKET_CATEGORY_ID),
            overwrites={
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                interaction.user:   discord.PermissionOverwrite(view_channel=True, send_messages=True),
                staff:              discord.PermissionOverwrite(view_channel=True, send_messages=True),
            }
        )

        created_at = time.time()
        tickets[channel.id] = {
            "user_id":        uid,
            "product":        category_key,
            "order_id":       order_id,
            "claimed_by":     None,
            "status":         "pending",
            "payment_method": None,
            "created_at":     created_at,
        }
        user_tickets[uid] = channel.id
        ticket_last_msg[channel.id] = created_at
        ticket_spam.setdefault(uid, []).append(created_at)
        bot_stats["tickets_created"] += 1
        save_data()

        is_balance_topup = (category_key == "balansas")

        try:
            topic_status = "💰 Balanso papildymas" if is_balance_topup else f"🛒 {category_label}"
            await channel.edit(topic=f"🎫 #{order_id} | {topic_status} | ⏳ Laukiama staff | 👤 {interaction.user.display_name}")
        except Exception:
            pass

        if is_balance_topup:
            embed = discord.Embed(
                title="💰 BALANSO PAPILDYMAS",
                description=(
                    f"Sveiki, {interaction.user.mention}! Jūsų ticket'as sėkmingai atidarytas.\n\n"
                    "**Kaip veikia:**\n"
                    "1️⃣ Pasirinkite apmokėjimo būdą žemiau\n"
                    "2️⃣ Sumokėkite norimą sumą\n"
                    "3️⃣ Atsiųskite mokėjimo įrodymą (ekrano kopiją)\n"
                    "4️⃣ Staff patvirtins ir pridės balansą"
                ),
                color=discord.Color.gold(),
                timestamp=discord.utils.utcnow()
            )
            embed.add_field(name="🎯 Tikslas",          value="Balanso papildymas",              inline=True)
            embed.add_field(name="💡 Min. papildymas",  value="`1.00 €`",                         inline=True)
            embed.add_field(name="🧾 Ticket nr.",       value=f"`#{order_id}`",                  inline=True)
        else:
            stock_count = len(products.get(category_key, []))
            stock_str = f"`{stock_count}` vnt." if stock_count > 0 else "**⚠️ Tikslinama**"
            embed = discord.Embed(
                title="🛒 NAUJAS UŽSAKYMAS",
                description=(
                    f"Sveiki, {interaction.user.mention}! Jūsų užsakymas priimtas.\n\n"
                    "**Tolimesni žingsniai:**\n"
                    "1️⃣ Pasirinkite apmokėjimo būdą žemiau\n"
                    "2️⃣ Atlikite mokėjimą\n"
                    "3️⃣ Atsiųskite mokėjimo įrodymą\n"
                    "4️⃣ Staff patvirtins ir pristatys produktą\n\n"
                    "⚠️ **Netaginkite staff** — jie ateis kai galės."
                ),
                color=MAIN_COLOR,
                timestamp=discord.utils.utcnow()
            )
            embed.add_field(name="📁 Kategorija",      value=category_label,    inline=True)
            embed.add_field(name="📦 Sandėlyje",       value=stock_str,          inline=True)
            embed.add_field(name="🧾 Užsakymo nr.",    value=f"`#{order_id}`",  inline=True)
            embed.add_field(name="⏳ Būsena",          value="Laukiama staff",   inline=True)
            embed.add_field(name="💰 Kaina",           value=f"`{BUY_PRICE:.2f} €`", inline=True)
            embed.add_field(name="⏱️ Vid. atsakymas", value="< 30 min.",        inline=True)
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        embed.set_footer(text=f"LT MARKET | {FOOTER}")

        await channel.send(content=staff.mention, embed=embed, view=TicketButtons())

        pay_embed = discord.Embed(
            title="💳 PASIRINKITE APMOKĖJIMO BŪDĄ",
            description=(
                "Pasirinkite vieną iš žemiau esančių mokėjimo metodų:\n\n"
                "💙 **PayPal** — greitas ir paprastas\n"
                "🏦 **Bankas** — IBAN pavedimas\n"
                "🪙 **LTC** — Litecoin kriptovaliuta\n"
                "🟣 **Solana** — SOL kriptovaliuta\n\n"
                "📸 Po apmokėjimo **atsiųskite įrodymą čia** —\n"
                "botas automatiškai informuos staff."
            ),
            color=MAIN_COLOR,
            timestamp=discord.utils.utcnow()
        )
        pay_embed.set_footer(text=FOOTER)
        await channel.send(embed=pay_embed, view=PaymentView())

        await interaction.followup.send(f"✅ Ticket sukurtas: {channel.mention}", ephemeral=True)
        await log_action(guild, "🎫 Naujas ticket",
                         f"**Vartotojas:** {interaction.user.mention}\n"
                         f"**Kategorija:** {category_label}\n"
                         f"**Užsakymo nr:** `#{order_id}`")
        print(f"[NEW TICKET] #{order_id} → {interaction.user} ({category_label})")


class TicketPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketSelect())


# ==================================================
# KOMANDOS (!prefix)
# ==================================================
@bot.command()
async def panel(ctx):
    await ctx.send(embed=build_panel_embed(ctx.guild), view=TicketPanel())
    try:
        await ctx.message.delete()
    except Exception:
        pass


@bot.command(aliases=["balance"])
async def bal(ctx, member: discord.Member = None):
    target = member or ctx.author
    amount = balances.get(target.id, 0.0)
    embed = discord.Embed(
        title="💰 Balansas",
        description=f"**{target.display_name}** balansas:\n\n**`{amount:.2f} €`**",
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command()
async def addbal(ctx, member: discord.Member, amount: float):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    balances[member.id] = balances.get(member.id, 0.0) + amount
    embed = discord.Embed(
        title="✅ Balansas papildytas",
        description=(
            f"**{member.mention}** balansas padidintas **+{amount:.2f} €**\n"
            f"**Naujas balansas:** `{balances[member.id]:.2f} €`"
        ),
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    save_data()
    await log_action(ctx.guild, "💰 Balansas papildytas",
                     f"**Vartotojas:** {member.mention}\n**Suma:** +{amount:.2f} €\n"
                     f"**Staff:** {ctx.author.mention}")


@bot.command()
async def removebal(ctx, member: discord.Member, amount: float):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    balances[member.id] = max(0.0, balances.get(member.id, 0.0) - amount)
    embed = discord.Embed(
        title="✅ Balansas sumažintas",
        description=(
            f"**{member.mention}** balansas sumažintas **-{amount:.2f} €**\n"
            f"**Naujas balansas:** `{balances[member.id]:.2f} €`"
        ),
        color=WARN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    save_data()
    await log_action(ctx.guild, "💰 Balansas sumažintas",
                     f"**Vartotojas:** {member.mention}\n**Suma:** -{amount:.2f} €\n"
                     f"**Staff:** {ctx.author.mention}")


# ==================================================
# SANDĖLIO VALDYMAS
# ==================================================
@bot.command(name="addstock")
async def addstock(ctx, kategorija: str, *, item: str):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    key = kategorija.lower().strip()
    if key not in products:
        available = ", ".join(f"`{k}`" for k in products.keys())
        return await ctx.send(f"❌ Kategorija `{key}` nerasta. Galimos: {available}", delete_after=8)
    products[key].append(item)
    embed = discord.Embed(
        title="✅ Produktas pridėtas",
        description=(
            f"📦 **Kategorija:** `{key}`\n"
            f"📝 **Produktas:** `{item}`\n"
            f"📊 **Iš viso sandėlyje:** `{len(products[key])}` vnt."
        ),
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await log_action(ctx.guild, "📦 Sandėlis papildytas",
                     f"**Kategorija:** `{key}`\n**Produktas:** `{item}`\n**Staff:** {ctx.author.mention}",
                     SUCCESS_COLOR)
    print(f"[STOCK] +1 į '{key}' — {ctx.author}")


@bot.command(name="viewstock")
async def viewstock(ctx, kategorija: str = None):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)

    if kategorija:
        key = kategorija.lower().strip()
        if key not in products:
            available = ", ".join(f"`{k}`" for k in products.keys())
            return await ctx.send(f"❌ Kategorija `{key}` nerasta. Galimos: {available}", delete_after=8)
        stock = products[key]
        if not stock:
            desc = f"📭 Kategorija `{key}` yra **tuščia**."
        else:
            items_list = "\n".join(f"`{i+1}.` `{item}`" for i, item in enumerate(stock))
            desc = f"📦 **{key.capitalize()}** — `{len(stock)}` vnt.\n\n{items_list}"
        embed = discord.Embed(title=f"📦 Sandėlis — {key.capitalize()}", description=desc, color=MAIN_COLOR, timestamp=discord.utils.utcnow())
    else:
        lines = []
        for k, v in products.items():
            if v:
                items_preview = "\n".join(f"  `{i+1}.` `{item}`" for i, item in enumerate(v))
                lines.append(f"**{k.capitalize()}** — `{len(v)}` vnt.\n{items_preview}")
            else:
                lines.append(f"**{k.capitalize()}** — 📭 Tuščia")
        embed = discord.Embed(
            title="📦 Pilnas Sandėlis",
            description="\n\n".join(lines) if lines else "Sandėlis tuščias.",
            color=MAIN_COLOR,
            timestamp=discord.utils.utcnow()
        )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    try:
        await ctx.message.delete()
    except Exception:
        pass


@bot.command(name="removestock")
async def removestock(ctx, kategorija: str, numeris: int):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    key = kategorija.lower().strip()
    if key not in products:
        available = ", ".join(f"`{k}`" for k in products.keys())
        return await ctx.send(f"❌ Kategorija `{key}` nerasta. Galimos: {available}", delete_after=8)
    stock = products[key]
    if not stock:
        return await ctx.send(f"❌ Kategorija `{key}` jau tuščia.", delete_after=5)
    if numeris < 1 or numeris > len(stock):
        return await ctx.send(f"❌ Neteisinga eilės numeris. Sandėlyje `{len(stock)}` produktų.", delete_after=5)
    removed_item = stock.pop(numeris - 1)
    embed = discord.Embed(
        title="🗑️ Produktas pašalintas",
        description=(
            f"📦 **Kategorija:** `{key}`\n"
            f"📝 **Pašalintas:** `{removed_item}`\n"
            f"📊 **Liko sandėlyje:** `{len(stock)}` vnt."
        ),
        color=WARN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "🗑️ Produktas pašalintas iš sandėlio",
                     f"**Kategorija:** `{key}`\n**Produktas:** `{removed_item}`\n**Staff:** {ctx.author.mention}",
                     WARN_COLOR)
    print(f"[STOCK] -1 iš '{key}' — {ctx.author}")


@bot.command(name="clearstock")
async def clearstock(ctx, kategorija: str):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    key = kategorija.lower().strip()
    if key not in products:
        available = ", ".join(f"`{k}`" for k in products.keys())
        return await ctx.send(f"❌ Kategorija `{key}` nerasta. Galimos: {available}", delete_after=8)
    count = len(products[key])
    products[key].clear()
    embed = discord.Embed(
        title="🗑️ Sandėlis išvalytas",
        description=f"**Kategorija:** `{key}`\n**Ištrinta:** `{count}` produktų.",
        color=DANGER_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "🗑️ Kategorija išvalyta",
                     f"**Kategorija:** `{key}`\n**Ištrinta:** `{count}` vnt.\n**Staff:** {ctx.author.mention}",
                     DANGER_COLOR)


@bot.command(name="stats")
async def show_stats(ctx):
    stock_info = "\n".join(
        f"• **{k.capitalize()}** — `{len(v)}` vnt." for k, v in products.items()
    )
    avg_rating = sum(r["stars"] for r in ratings) / len(ratings) if ratings else 0
    stars_bar  = "⭐" * round(avg_rating) + "☆" * (5 - round(avg_rating)) if ratings else "—"
    embed = discord.Embed(
        title="📊 LT MARKET Statistika",
        description=(
            f"🎫 **Ticket'ai sukurti:** `{bot_stats['tickets_created']}`\n"
            f"💰 **Iš viso pardavimų:** `{bot_stats['total_sales']}`\n"
            f"📦 **Produktai pristatyti:** `{bot_stats['delivered']}`\n"
            f"🔒 **Ticket'ai uždaryti:** `{bot_stats['closed']}`\n"
            f"⭐ **Atsiliepimai (+rep):** `{total_reps}`\n\n"
            f"**⭐ Vertinimai:**\n"
            f"{stars_bar} `{avg_rating:.1f}/5` iš `{len(ratings)}` įvertinimų\n\n"
            f"**📦 Sandėlis:**\n{stock_info}"
        ),
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command()
async def ask(ctx, *, question: str):
    async with ctx.typing():
        await asyncio.sleep(1)
    result = get_ai_response(question)
    if result:
        embed = discord.Embed(
            title=result["title"], description=result["desc"], color=MAIN_COLOR,
            timestamp=discord.utils.utcnow()
        )
    else:
        embed = discord.Embed(
            title="🤖 LT MARKET Asistantas",
            description=AI_FALLBACK,
            color=MAIN_COLOR,
            timestamp=discord.utils.utcnow()
        )
    embed.set_footer(text=FOOTER)
    await ctx.reply(embed=embed, mention_author=False)


# ==================================================
# GIVEAWAY SISTEMA
# ==================================================
def build_giveaway_embed(prize: str, end_time: float, participants: set, ended: bool = False, winner: discord.Member | None = None, total_duration: float = 0):
    remaining = max(0, int(end_time - time.time()))
    hours, rem = divmod(remaining, 3600)
    minutes, seconds = divmod(rem, 60)

    if ended:
        title = "🎊 GIVEAWAY BAIGTAS!"
        if winner:
            desc = (
                f"**Prizas:** {prize}\n\n"
                f"🏆 **Laimėtojas:** {winner.mention}\n"
                f"👥 **Dalyvavo:** `{len(participants)}` žmonių\n\n"
                f"Sveikiname laimėtoją! 🎉"
            )
        else:
            desc = f"😔 **Niekas nedalyvavo.**\n🎁 Prizas: **{prize}**"
        color = discord.Color.gold()
        embed = discord.Embed(title=title, description=desc, color=color, timestamp=discord.utils.utcnow())
        embed.set_footer(text=f"Giveaway baigtas • {FOOTER}")
    else:
        if hours > 0:
            time_str = f"{hours}h {minutes}m {seconds}s"
        elif minutes > 0:
            time_str = f"{minutes}m {seconds}s"
        else:
            time_str = f"{seconds}s"

        if total_duration > 0:
            elapsed = total_duration - remaining
            pct = min(100, int(elapsed / total_duration * 100))
            bar_done = pct // 10
            progress_bar = "🟩" * bar_done + "⬜" * (10 - bar_done)
            time_bar = f"\n{progress_bar} `{pct}%`"
        else:
            time_bar = ""

        title = "🎉 GIVEAWAY!"
        desc = (
            f"🎁 **Prizas:** {prize}\n\n"
            f"⏰ **Baigiasi:** <t:{int(end_time)}:R>\n"
            f"⏳ **Liko:** `{time_str}`{time_bar}\n\n"
            f"👥 **Dalyviai:** `{len(participants)}`\n\n"
            "🖱️ Spausk mygtuką žemiau, kad dalyvauti!"
        )
        color = discord.Color.gold()
        embed = discord.Embed(title=title, description=desc, color=color, timestamp=discord.utils.utcnow())
        embed.set_footer(text=f"🎉 Giveaway aktyvus • {FOOTER}")
    return embed


class GiveawayView(discord.ui.View):
    def __init__(self, message_id: int):
        super().__init__(timeout=None)
        self.message_id = message_id

    @discord.ui.button(label="🎉 Dalyvauti", style=discord.ButtonStyle.success, custom_id="giveaway:join")
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = giveaways.get(self.message_id)
        if not data or data["ended"]:
            return await interaction.response.send_message("⏰ Šis giveaway jau baigtas.", ephemeral=True)
        uid = interaction.user.id
        if uid in data["participants"]:
            data["participants"].discard(uid)
            await interaction.response.send_message("↩️ Išregistruotas iš giveaway.", ephemeral=True)
        else:
            data["participants"].add(uid)
            await interaction.response.send_message("✅ Dalyvauji giveaway! Sėkmės!", ephemeral=True)
        try:
            msg = await interaction.channel.fetch_message(self.message_id)
            await msg.edit(embed=build_giveaway_embed(
                data["prize"], data["end_time"], data["participants"]
            ))
        except Exception:
            pass


async def run_giveaway(channel: discord.TextChannel, message_id: int):
    data = giveaways.get(message_id)
    if not data:
        return

    total_dur = data.get("total_duration", 0)
    while time.time() < data["end_time"] and not data.get("force_end"):
        await asyncio.sleep(5)
        if not giveaways.get(message_id):
            return
        try:
            msg = await channel.fetch_message(message_id)
            await msg.edit(embed=build_giveaway_embed(
                data["prize"], data["end_time"], data["participants"], total_duration=total_dur
            ))
        except Exception:
            return

    data["ended"] = True
    participants = list(data["participants"])
    winner = None
    if participants:
        guild = channel.guild
        winner = guild.get_member(random.choice(participants))

    try:
        msg = await channel.fetch_message(message_id)
        view = discord.ui.View()
        view.add_item(discord.ui.Button(label="🎉 Giveaway baigtas", style=discord.ButtonStyle.secondary, disabled=True))
        await msg.edit(embed=build_giveaway_embed(data["prize"], data["end_time"], data["participants"], ended=True, winner=winner), view=view)
    except Exception:
        pass

    if winner:
        await channel.send(f"🎊 Sveikiname {winner.mention}! Laimėjai **{data['prize']}**! Susisiekite su staff.")
    else:
        await channel.send("😔 Niekas nedalyvavo giveaway. Geriau sekantį kartą!")

    giveaways.pop(message_id, None)
    print(f"[GIVEAWAY] Baigtas — prizas: {data['prize']}, laimėtojas: {winner}")


@bot.command(name="giveaway", aliases=["ga"])
async def start_giveaway(ctx, trukmė: int, *, prizas: str):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali paleisti giveaway.", delete_after=5)
    if trukmė < 10 or trukmė > 86400:
        return await ctx.send("❌ Trukmė turi būti nuo 10 sekundžių iki 24 valandų.", delete_after=5)

    end_time = time.time() + trukmė
    placeholder_id = 0
    view_placeholder = GiveawayView(placeholder_id)

    embed = build_giveaway_embed(prizas, end_time, set(), total_duration=trukmė)
    msg = await ctx.send(embed=embed, view=view_placeholder)

    giveaways[msg.id] = {
        "channel_id":    ctx.channel.id,
        "prize":         prizas,
        "end_time":      end_time,
        "total_duration": trukmė,
        "participants":  set(),
        "ended":         False,
        "force_end":     False,
    }

    real_view = GiveawayView(msg.id)
    await msg.edit(view=real_view)

    try:
        await ctx.message.delete()
    except Exception:
        pass

    asyncio.create_task(run_giveaway(ctx.channel, msg.id))
    print(f"[GIVEAWAY] Pradėtas — prizas: {prizas}, trukmė: {trukmė}s")


@bot.command(name="gend")
async def end_giveaway(ctx):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali baigti giveaway.", delete_after=5)
    active = [(mid, d) for mid, d in giveaways.items() if d["channel_id"] == ctx.channel.id and not d["ended"]]
    if not active:
        return await ctx.send("❌ Šiame kanale nėra aktyvaus giveaway.", delete_after=5)
    mid, data = active[0]
    data["force_end"] = True
    data["end_time"]  = time.time()
    await ctx.send("⏭️ Giveaway baigiamas...", delete_after=3)


@bot.command(name="greroll")
async def reroll_giveaway(ctx, message_id: int = None):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali reroll.", delete_after=5)
    if not message_id:
        return await ctx.send("❌ Nurodykite giveaway žinutės ID: `!greroll <message_id>`", delete_after=8)
    data = giveaways.get(message_id)
    if not data and message_id not in giveaways:
        return await ctx.send("❌ Giveaway su tokiu ID nerastas.", delete_after=5)
    participants = list(data["participants"]) if data else []
    if not participants:
        return await ctx.send("❌ Nebuvo dalyvių — reroll neįmanomas.", delete_after=5)
    winner = ctx.guild.get_member(random.choice(participants))
    await ctx.send(f"🔄 **Reroll!** Naujas laimėtojas: {winner.mention if winner else 'Nežinomas'}! 🎊")


# ==================================================
# SLASH KOMANDOS
# ==================================================
@bot.tree.command(name="panel", description="Atidaryti LT MARKET ticket panelį")
@app_commands.checks.has_permissions(manage_channels=True)
async def slash_panel(interaction: discord.Interaction):
    await interaction.response.send_message(embed=build_panel_embed(interaction.guild), view=TicketPanel())


@slash_panel.error
async def slash_panel_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    await interaction.response.send_message("❌ Neturite teisių naudoti šią komandą.", ephemeral=True)


@bot.tree.command(name="buy", description="Nusipirkti produktą iš balanso")
@app_commands.describe(
    product="Kategorija: užsisakyti / keitykla / pasikeisti",
    promo="Promo kodas (neprivaloma)"
)
async def slash_buy(interaction: discord.Interaction, product: str, promo: str = None):
    await interaction.response.defer(ephemeral=True)

    key   = product.lower().strip()
    stock = products.get(key)

    if stock is None:
        available = ", ".join(f"`{k}`" for k in products.keys())
        return await interaction.followup.send(
            f"❌ Kategorija `{key}` nerasta.\n📦 **Galimos kategorijos:** {available}",
            ephemeral=True
        )
    if not stock:
        return await interaction.followup.send(
            f"❌ Kategorija `{key}` šiuo metu **tuščia**. Bandykite vėliau.",
            ephemeral=True
        )

    final_price = BUY_PRICE
    if active_sale and time.time() < active_sale["ends_at"]:
        final_price = round(BUY_PRICE * (1 - active_sale["discount_pct"] / 100), 2)

    promo_info  = ""
    if promo:
        code = promo.upper().strip()
        promo_data = promo_codes.get(code)
        if not promo_data:
            return await interaction.followup.send("❌ Promo kodas **nerastas** arba negalioja.", ephemeral=True)
        if promo_data["uses_left"] == 0:
            return await interaction.followup.send("❌ Promo kodas jau **išnaudotas**.", ephemeral=True)
        discount    = promo_data["discount_pct"]
        final_price = round(BUY_PRICE * (1 - discount / 100), 2)
        promo_info  = f"\n🏷️ **Promo:** `{code}` — **{discount}%** nuolaida"
        if promo_data["uses_left"] > 0:
            promo_data["uses_left"] -= 1

    balance = balances.get(interaction.user.id, 0.0)
    if balance < final_price:
        return await interaction.followup.send(
            f"❌ **Nepakanka balanso.**\n"
            f"💰 Jūsų balansas: `{balance:.2f} €`\n"
            f"💲 Kaina: `{final_price:.2f} €`{promo_info}",
            ephemeral=True
        )

    item = random.choice(stock)
    stock.remove(item)
    balances[interaction.user.id] = balance - final_price
    bot_stats["total_sales"] += 1
    bot_stats["delivered"]   += 1
    order_id = random.randint(1000000, 9999999)

    purchase_history.setdefault(interaction.user.id, []).append({
        "order_id": order_id, "product": key,
        "time": time.time(), "price": final_price,
        "status": "pristatyta",
    })
    save_data()
    asyncio.create_task(_check_vip(interaction.user, interaction.guild))

    dm_ok = True
    try:
        dm_embed = discord.Embed(
            title="✅ Pirkimas sėkmingas!",
            description=(
                f"**Užsakymo nr:** `#{order_id}`\n"
                f"**Kategorija:** `{key}`\n"
                f"**Sumokėta:** `{final_price:.2f} €`{promo_info}\n\n"
                f"**Jūsų produktas:**\n```{item}```\n\n"
                "🙏 Ačiū, kad pirkote **LT MARKET**!"
            ),
            color=SUCCESS_COLOR,
            timestamp=discord.utils.utcnow()
        )
        dm_embed.set_footer(text=FOOTER)
        await interaction.user.send(embed=dm_embed)
    except Exception:
        dm_ok = False

    await interaction.followup.send(
        f"✅ Pirkimas sėkmingas! "
        + ("Produktas išsiųstas į DM." if dm_ok else "⚠️ DM nepavyko — patikrinkite privatumą.") + "\n"
        f"🧾 Užsakymo nr: `#{order_id}`{promo_info}",
        ephemeral=True
    )
    await log_action(interaction.guild, "🛒 /buy pardavimas",
                     f"**Vartotojas:** {interaction.user.mention}\n"
                     f"**Kategorija:** `{key}`\n"
                     f"**Suma:** `{final_price:.2f} €`{promo_info}\n"
                     f"**Užsakymo nr:** `#{order_id}`",
                     SUCCESS_COLOR)
    print(f"[BUY] #{order_id} → {interaction.user} ({key}) {promo_info}")


# ==================================================
# EMBED KŪRIMAS
# ==================================================
class EmbedModal(discord.ui.Modal, title="📝 Sukurti Embed"):
    embed_title = discord.ui.TextInput(
        label="Pavadinimas",
        placeholder="Embed pavadinimas...",
        max_length=256,
        required=True,
    )
    embed_description = discord.ui.TextInput(
        label="Tekstas",
        placeholder="Embed turinys — galima naudoti **bold**, *italic*, `code`...",
        style=discord.TextStyle.paragraph,
        max_length=4000,
        required=True,
    )
    embed_color = discord.ui.TextInput(
        label="Spalva (hex, pvz: 00AAFF)",
        placeholder="00AAFF",
        max_length=7,
        required=False,
        default="00AAFF",
    )
    embed_footer = discord.ui.TextInput(
        label="Footer tekstas (neprivaloma)",
        placeholder="LT MARKET | Saugūs sandoriai",
        max_length=200,
        required=False,
    )
    embed_image = discord.ui.TextInput(
        label="Paveikslėlio URL (neprivaloma)",
        placeholder="https://...",
        max_length=500,
        required=False,
    )

    def __init__(self, channel: discord.TextChannel):
        super().__init__()
        self.target_channel = channel

    async def on_submit(self, interaction: discord.Interaction):
        raw_color = (self.embed_color.value or "00AAFF").strip().lstrip("#")
        try:
            color = discord.Color(int(raw_color, 16))
        except ValueError:
            color = MAIN_COLOR

        embed = discord.Embed(
            title=self.embed_title.value,
            description=self.embed_description.value,
            color=color,
            timestamp=discord.utils.utcnow()
        )
        footer_text = self.embed_footer.value.strip() or FOOTER
        embed.set_footer(text=footer_text)
        img_url = self.embed_image.value.strip()
        if img_url.startswith("http"):
            embed.set_image(url=img_url)

        try:
            await self.target_channel.send(embed=embed)
            await interaction.response.send_message(
                f"✅ Embed išsiųstas į {self.target_channel.mention}!", ephemeral=True
            )
            await log_action(
                interaction.guild, "📝 Embed sukurtas",
                f"**Kanalas:** {self.target_channel.mention}\n"
                f"**Pavadinimas:** {self.embed_title.value}\n"
                f"**Staff:** {interaction.user.mention}",
                color
            )
        except discord.Forbidden:
            await interaction.response.send_message(
                f"❌ Neturiu teisių rašyti į {self.target_channel.mention}.", ephemeral=True
            )


@bot.tree.command(name="embed", description="Sukurti ir išsiųsti embed žinutę į kanalą (tik staff)")
@app_commands.describe(kanalas="Į kurį kanalą siųsti embed")
async def slash_embed(interaction: discord.Interaction, kanalas: discord.TextChannel = None):
    if not is_staff(interaction.user):
        return await interaction.response.send_message("❌ Tik staff gali naudoti šią komandą.", ephemeral=True)
    target = kanalas or interaction.channel
    await interaction.response.send_modal(EmbedModal(channel=target))


# ==================================================
# BLACKLIST KOMANDOS
# ==================================================
@bot.command(name="blacklist")
async def cmd_blacklist(ctx, member: discord.Member = None, *, reason: str = "Nenurodytas"):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not member:
        return await ctx.send("❌ Nurodykite vartotoją: `!blacklist @vartotojas [priežastis]`", delete_after=8)
    if member.id in blacklist:
        return await ctx.send(f"⚠️ **{member.display_name}** jau blacklist'e.", delete_after=6)
    blacklist[member.id] = {"reason": reason, "by": ctx.author.id, "timestamp": time.time()}
    save_data()
    embed = discord.Embed(
        title="🚫 Vartotojas užblokuotas",
        description=(
            f"**Vartotojas:** {member.mention}\n"
            f"**Priežastis:** {reason}\n"
            f"**Užblokavo:** {ctx.author.mention}"
        ),
        color=DANGER_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "🚫 Blacklist", f"**Vartotojas:** {member.mention}\n**Priežastis:** {reason}\n**Staff:** {ctx.author.mention}", DANGER_COLOR)
    try:
        dm_embed = discord.Embed(
            title="🚫 Užblokuotas — LT MARKET",
            description=f"Jūs buvote įtrauktas į **blacklist'ą**.\n\n**Priežastis:** {reason}\n\nDėl klaidų kreipkitės į administraciją.",
            color=DANGER_COLOR,
            timestamp=discord.utils.utcnow()
        )
        dm_embed.set_footer(text=FOOTER)
        await member.send(embed=dm_embed)
    except Exception:
        pass


@bot.command(name="unblacklist")
async def cmd_unblacklist(ctx, member: discord.Member = None):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not member:
        return await ctx.send("❌ Nurodykite vartotoją: `!unblacklist @vartotojas`", delete_after=8)
    if member.id not in blacklist:
        return await ctx.send(f"⚠️ **{member.display_name}** nėra blacklist'e.", delete_after=6)
    blacklist.pop(member.id)
    save_data()
    embed = discord.Embed(
        title="✅ Vartotojas atblokuotas",
        description=f"**Vartotojas:** {member.mention}\n**Atblokavo:** {ctx.author.mention}",
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "✅ Unblacklist", f"**Vartotojas:** {member.mention}\n**Staff:** {ctx.author.mention}", SUCCESS_COLOR)


@bot.command(name="bans")
async def cmd_bans(ctx):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not blacklist:
        return await ctx.send("✅ Blacklist'as tuščias.", delete_after=6)
    lines = []
    for uid, entry in blacklist.items():
        member = ctx.guild.get_member(uid)
        name = member.mention if member else f"`{uid}`"
        lines.append(f"• {name} — {entry.get('reason','—')}")
    embed = discord.Embed(
        title=f"🚫 Blacklist ({len(blacklist)} vartotojai)",
        description="\n".join(lines),
        color=DANGER_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


# ==================================================
# PIRKIMŲ ISTORIJA
# ==================================================
@bot.command(name="history")
async def cmd_history(ctx, member: discord.Member = None):
    if not is_staff(ctx.author) and member and member != ctx.author:
        return await ctx.send("❌ Tik staff gali matyti kitų istoriją.", delete_after=5)
    target = member or ctx.author
    history = purchase_history.get(target.id, [])
    if not history:
        return await ctx.send(f"📭 **{target.display_name}** neturi pirkimų istorijos.", delete_after=8)
    lines = []
    for entry in reversed(history[-10:]):
        ts = int(entry["time"])
        lines.append(
            f"• `#{entry['order_id']}` — **{entry['product'].capitalize()}** — `{entry['price']:.2f} €` — <t:{ts}:R>"
        )
    embed = discord.Embed(
        title=f"🧾 Pirkimų istorija — {target.display_name}",
        description="\n".join(lines) + (f"\n\n*Rodoma paskutiniai {min(10, len(history))} iš {len(history)}*" if len(history) > 1 else ""),
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


# ==================================================
# VARTOTOJO INFO
# ==================================================
@bot.command(name="userinfo")
async def cmd_userinfo(ctx, member: discord.Member = None):
    if not is_staff(ctx.author) and member and member != ctx.author:
        return await ctx.send("❌ Tik staff gali matyti kitų info.", delete_after=5)
    target = member or ctx.author
    bal = balances.get(target.id, 0.0)
    hist = purchase_history.get(target.id, [])
    bl = blacklist.get(target.id)
    user_ratings = [r for r in ratings if r["user_id"] == target.id]
    avg = sum(r["stars"] for r in user_ratings) / len(user_ratings) if user_ratings else None
    stars_bar = ("⭐" * round(avg) + "☆" * (5 - round(avg))) if avg else "—"

    embed = discord.Embed(
        title=f"👤 Vartotojo info — {target.display_name}",
        color=DANGER_COLOR if bl else MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.add_field(name="💰 Balansas", value=f"`{bal:.2f} €`", inline=True)
    embed.add_field(name="📦 Pirkimai", value=f"`{len(hist)}`", inline=True)
    embed.add_field(name="⭐ Vertinimai", value=f"{stars_bar} `{avg:.1f}/5`" if avg else "—", inline=True)
    embed.add_field(name="🚫 Blacklist", value=f"**Taip** — {bl['reason']}" if bl else "Ne", inline=False)
    embed.add_field(name="📅 Pasijungė", value=f"<t:{int(target.joined_at.timestamp())}:R>" if target.joined_at else "—", inline=True)
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


# ==================================================
# VIP PATIKRA
# ==================================================
async def _check_vip(member: discord.Member, guild: discord.Guild):
    if not VIP_ROLE_ID:
        return
    count = len(purchase_history.get(member.id, []))
    if count >= VIP_PURCHASE_THRESHOLD:
        role = guild.get_role(VIP_ROLE_ID)
        if role and role not in member.roles:
            try:
                await member.add_roles(role, reason=f"VIP — {count} pirkimų")
                await log_action(guild, "⭐ VIP Rolė suteikta",
                                 f"**Vartotojas:** {member.mention}\n**Pirkimų:** `{count}`",
                                 discord.Color.gold())
                embed = discord.Embed(
                    title="🌟 Gavote VIP statusą!",
                    description=(
                        f"Sveikiname, **{member.display_name}**!\n\n"
                        f"Įveikėte **{VIP_PURCHASE_THRESHOLD} pirkimų** slenkstį ir gavote **VIP** rolę.\n"
                        "Naudokitės privilegijomis ir ačiū už lojalumą! 🙏"
                    ),
                    color=discord.Color.gold(),
                    timestamp=discord.utils.utcnow()
                )
                embed.set_footer(text=FOOTER)
                await member.send(embed=embed)
            except Exception:
                pass


# ==================================================
# PROMO KODAI
# ==================================================
@bot.command(name="createpromo")
async def cmd_createpromo(ctx, code: str = None, discount: int = None, uses: int = -1):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not code or discount is None:
        return await ctx.send("❌ Naudojimas: `!createpromo KODAS PROCENTAI [panaudojimai]`\nPvz: `!createpromo SALE10 10 50`", delete_after=10)
    if not (1 <= discount <= 100):
        return await ctx.send("❌ Nuolaida turi būti tarp 1–100%.", delete_after=6)
    code = code.upper().strip()
    promo_codes[code] = {"discount_pct": discount, "uses_left": uses, "created_by": ctx.author.id}
    save_data()
    uses_text = f"`{uses}`" if uses > 0 else "**Neribota**"
    embed = discord.Embed(
        title="🏷️ Promo kodas sukurtas",
        description=(
            f"**Kodas:** `{code}`\n"
            f"**Nuolaida:** `{discount}%`\n"
            f"**Panaudojimai:** {uses_text}\n"
            f"**Sukūrė:** {ctx.author.mention}"
        ),
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "🏷️ Promo kodas sukurtas",
                     f"**Kodas:** `{code}` | **Nuolaida:** `{discount}%` | **Staff:** {ctx.author.mention}",
                     SUCCESS_COLOR)


@bot.command(name="deletepromo")
async def cmd_deletepromo(ctx, code: str = None):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not code:
        return await ctx.send("❌ Naudojimas: `!deletepromo KODAS`", delete_after=6)
    code = code.upper().strip()
    if code not in promo_codes:
        return await ctx.send(f"❌ Kodas `{code}` nerastas.", delete_after=6)
    promo_codes.pop(code)
    save_data()
    await ctx.send(f"🗑️ Promo kodas `{code}` **ištrintas**.", delete_after=8)


@bot.command(name="promos")
async def cmd_promos(ctx):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not promo_codes:
        return await ctx.send("📭 Nėra aktyvių promo kodų.", delete_after=6)
    lines = []
    for code, data in promo_codes.items():
        uses = f"`{data['uses_left']}`" if data["uses_left"] >= 0 else "**∞**"
        lines.append(f"• `{code}` — **{data['discount_pct']}%** — Liko: {uses}")
    embed = discord.Embed(
        title=f"🏷️ Aktyvūs promo kodai ({len(promo_codes)})",
        description="\n".join(lines),
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


# ==================================================
# KAINYNAS
# ==================================================
@bot.tree.command(name="kaina", description="Peržiūrėti LT MARKET kainų lentelę")
async def slash_kaina(interaction: discord.Interaction):
    lines = []
    for cat, stock in products.items():
        stock_status = f"`{len(stock)}` vnt." if stock else "**Tuščia** ⚠️"
        lines.append(f"**{cat.capitalize()}** — `{BUY_PRICE:.2f} €` — {stock_status}")
    embed = discord.Embed(
        title="💰 LT MARKET — Kainų lentelė",
        description=(
            "\n".join(lines) + "\n\n"
            "📌 Pirkti galite per `/buy` arba ticket'ą.\n"
            "💳 **Mokėjimai:** PayPal | Bankas | LTC | SOL"
        ),
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await interaction.response.send_message(embed=embed, ephemeral=False)


# ==================================================
# MUTE / UNMUTE
# ==================================================
@bot.command(name="mute")
async def cmd_mute(ctx, member: discord.Member = None, duration: str = "10m", *, reason: str = "Nenurodytas"):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not member:
        return await ctx.send("❌ Naudojimas: `!mute @vartotojas [laikas] [priežastis]`\nPvz: `!mute @Jonas 30m spam`", delete_after=10)

    multipliers = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    unit = duration[-1].lower()
    try:
        seconds = int(duration[:-1]) * multipliers.get(unit, 60)
    except ValueError:
        seconds = 600

    until = discord.utils.utcnow() + datetime.timedelta(seconds=seconds)
    try:
        await member.timeout(until, reason=reason)
    except discord.Forbidden:
        return await ctx.send("❌ Neturiu teisių nutildyti šio narį.", delete_after=6)

    embed = discord.Embed(
        title="🔇 Vartotojas nutildintas",
        description=(
            f"**Vartotojas:** {member.mention}\n"
            f"**Trukmė:** `{duration}`\n"
            f"**Priežastis:** {reason}\n"
            f"**Nutildė:** {ctx.author.mention}"
        ),
        color=WARN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "🔇 Mute",
                     f"**Vartotojas:** {member.mention}\n**Trukmė:** `{duration}`\n**Priežastis:** {reason}\n**Staff:** {ctx.author.mention}",
                     WARN_COLOR)
    try:
        dm = discord.Embed(
            title="🔇 Nutildintas — LT MARKET",
            description=f"**Trukmė:** `{duration}`\n**Priežastis:** {reason}",
            color=WARN_COLOR,
            timestamp=discord.utils.utcnow()
        )
        dm.set_footer(text=FOOTER)
        await member.send(embed=dm)
    except Exception:
        pass


@bot.command(name="unmute")
async def cmd_unmute(ctx, member: discord.Member = None):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not member:
        return await ctx.send("❌ Naudojimas: `!unmute @vartotojas`", delete_after=6)
    try:
        await member.timeout(None, reason=f"Unmute by {ctx.author}")
    except discord.Forbidden:
        return await ctx.send("❌ Neturiu teisių atšaukti nutildinimo.", delete_after=6)
    embed = discord.Embed(
        title="🔊 Nutildinimas atšauktas",
        description=f"**Vartotojas:** {member.mention}\n**Atšaukė:** {ctx.author.mention}",
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "🔊 Unmute",
                     f"**Vartotojas:** {member.mention}\n**Staff:** {ctx.author.mention}",
                     SUCCESS_COLOR)


# ==================================================
# BALSAVIMAS (POLL)
# ==================================================
POLL_EMOJIS = ["🇦", "🇧", "🇨", "🇩", "🇪", "🇫", "🇬", "🇭", "🇮", "🇯"]

@bot.command(name="poll")
async def cmd_poll(ctx, *, raw: str = None):
    if not raw:
        return await ctx.send(
            "❌ Naudojimas: `!poll Klausimas | Variantas A | Variantas B | ...`\n"
            "Pvz: `!poll Kokia spalva? | Raudona | Mėlyna | Žalia`", delete_after=12
        )
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) < 2:
        return await ctx.send("❌ Reikia bent vieno varianto. Atskirkite `|` simboliu.", delete_after=8)
    question = parts[0]
    options  = parts[1:]
    if len(options) > 10:
        return await ctx.send("❌ Maksimaliai 10 variantų.", delete_after=6)

    try:
        await ctx.message.delete()
    except Exception:
        pass

    desc_lines = [f"{POLL_EMOJIS[i]} {opt}" for i, opt in enumerate(options)]
    embed = discord.Embed(
        title=f"📊 {question}",
        description="\n".join(desc_lines),
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=f"Sukūrė: {ctx.author.display_name} • {FOOTER}")
    msg = await ctx.send(embed=embed)
    for i in range(len(options)):
        await msg.add_reaction(POLL_EMOJIS[i])


# ==================================================
# STATISTIKOS KANALAS
# ==================================================
async def update_stats_channel():
    await bot.wait_until_ready()
    stats_msg_id = None
    while not bot.is_closed():
        if not STATS_CHANNEL_ID:
            await asyncio.sleep(STATS_UPDATE_INTERVAL)
            continue
        guild = bot.get_guild(GUILD_ID)
        if not guild:
            await asyncio.sleep(STATS_UPDATE_INTERVAL)
            continue
        channel = guild.get_channel(STATS_CHANNEL_ID)
        if not channel:
            await asyncio.sleep(STATS_UPDATE_INTERVAL)
            continue

        avg_rating = sum(r["stars"] for r in ratings) / len(ratings) if ratings else 0
        stock_lines = "\n".join(
            f"• **{k.capitalize()}:** `{len(v)}` vnt." + (" ⚠️" if len(v) < LOW_STOCK_THRESHOLD else "")
            for k, v in products.items()
        )
        embed = discord.Embed(
            title="📊 LT MARKET — Statistika",
            description=(
                f"👥 **Serverio nariai:** `{guild.member_count}`\n"
                f"🎫 **Ticket'ai sukurti:** `{bot_stats['tickets_created']}`\n"
                f"📦 **Pristatyta:** `{bot_stats['delivered']}`\n"
                f"💰 **Pardavimai:** `{bot_stats['total_sales']}`\n"
                f"⭐ **Vidutinis įvertinimas:** `{avg_rating:.1f}/5`\n"
                f"🚫 **Blacklist'e:** `{len(blacklist)}`\n\n"
                f"**📦 Sandėlis:**\n{stock_lines}\n\n"
                f"🏷️ **Aktyvūs promo kodai:** `{len(promo_codes)}`"
            ),
            color=MAIN_COLOR,
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=f"Atnaujinta: {discord.utils.utcnow().strftime('%H:%M:%S')} • {FOOTER}")

        try:
            if stats_msg_id:
                try:
                    old_msg = await channel.fetch_message(stats_msg_id)
                    await old_msg.edit(embed=embed)
                except Exception:
                    msg = await channel.send(embed=embed)
                    stats_msg_id = msg.id
            else:
                msg = await channel.send(embed=embed)
                stats_msg_id = msg.id
        except Exception:
            pass

        await asyncio.sleep(STATS_UPDATE_INTERVAL)


# ==================================================
# ON MESSAGE — ticket neaktyvumo sekimas + auto atsakymai
# ==================================================
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        await bot.process_commands(message)
        return
    if message.channel.id in tickets:
        ticket_last_msg[message.channel.id] = time.time()

    if not message.author.bot and not message.author.guild_permissions.manage_messages:
        msg_count[message.author.id] = msg_count.get(message.author.id, 0) + 1

        now_t = time.time()
        spam_tracker.setdefault(message.author.id, [])
        spam_tracker[message.author.id].append(now_t)
        spam_tracker[message.author.id] = [t for t in spam_tracker[message.author.id] if now_t - t <= ANTI_SPAM_WINDOW]

        if len(spam_tracker[message.author.id]) >= ANTI_SPAM_MESSAGES:
            spam_tracker[message.author.id] = []
            try:
                until = discord.utils.utcnow() + datetime.timedelta(minutes=ANTI_SPAM_MUTE_MIN)
                await message.author.timeout(until, reason="Anti-spam: per daug žinučių")
                await message.channel.send(
                    f"🔇 {message.author.mention} nutildintas **{ANTI_SPAM_MUTE_MIN} min** dėl spam.",
                    delete_after=10
                )
                await log_action(message.guild, "🔇 Anti-spam mute",
                                 f"**Narys:** {message.author.mention} | **Priežastis:** Spam ({ANTI_SPAM_MESSAGES} žinutės/{ANTI_SPAM_WINDOW}s)",
                                 WARN_COLOR)
            except Exception:
                pass

    # ── XP SISTEMA ──
    if message.guild and not message.author.bot:
        now_xp = time.time()
        last_xp = xp_cooldowns.get(message.author.id, 0)
        if now_xp - last_xp >= 60:
            xp_cooldowns[message.author.id] = now_xp
            gain = random.randint(5, 15)
            ud = xp_data.setdefault(message.author.id, {"xp": 0, "level": 0})
            ud["xp"] += gain
            new_lv = calc_level_from_xp(ud["xp"])
            if new_lv > ud.get("level", 0):
                ud["level"] = new_lv
                bot.loop.create_task(handle_level_up(message.guild, message.author, new_lv))

    content_lower = message.content.lower()

    if not message.author.guild_permissions.manage_messages:
        for bad in BAD_WORDS:
            if bad in content_lower:
                try:
                    await message.delete()
                    await message.channel.send(
                        f"⚠️ {message.author.mention} — **draudžiamas žodis** ištrintas.",
                        delete_after=8
                    )
                    warnings_db.setdefault(message.author.id, []).append({
                        "reason": "Draudžiamas žodis",
                        "by": bot.user.id,
                        "timestamp": time.time(),
                    })
                    save_data()
                except Exception:
                    pass
                break
        else:
            for keyword, response in AUTO_RESPONSES.items():
                if keyword in content_lower:
                    try:
                        await message.channel.send(f"{message.author.mention} {response}", delete_after=15)
                    except Exception:
                        pass
                    break

    # ── MOKĖJIMO ĮRODYMO APTIKIMAS ──
    if message.channel.id in tickets:
        data = tickets[message.channel.id]
        if (message.author.id == data["user_id"]
                and data.get("status") not in ("delivered", "closed")):
            if message.attachments:
                for att in message.attachments:
                    if any(att.filename.lower().endswith(ext)
                           for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp"]):
                        data["status"] = "waiting_proof"
                        save_data()
                        staff = message.guild.get_role(STAFF_ROLE_ID)
                        staff_ping = staff.mention if staff else "@Staff"
                        proof_embed = discord.Embed(
                            title="📸 Mokėjimo įrodymas gautas",
                            description=(
                                f"**Vartotojas:** {message.author.mention}\n"
                                f"**Užsakymo nr:** `#{data['order_id']}`\n"
                                f"**Apmokėjimo būdas:** "
                                f"`{data.get('payment_method') or 'Nenurodyta'}`\n\n"
                                "✅ Staff, patikrinkite ir patvirtinkite žemiau."
                            ),
                            color=MAIN_COLOR,
                            timestamp=discord.utils.utcnow()
                        )
                        proof_embed.set_footer(text=FOOTER)
                        await message.channel.send(
                            content=f"🔔 {staff_ping}",
                            embed=proof_embed,
                            view=ConfirmPaymentView()
                        )
                        await log_action(message.guild, "📸 Įrodymas gautas",
                                         f"**Kanalas:** {message.channel.mention}\n"
                                         f"**Vartotojas:** {message.author.mention}")
                        break

    # ── REP SISTEMA ──
    if REP_CHANNEL_ID and message.channel.id == REP_CHANNEL_ID:
        if "+rep" in content_lower:
            global total_reps
            now_rep  = time.time()
            last_rep = rep_cooldowns.get(message.author.id, 0)
            if now_rep - last_rep < REP_COOLDOWN:
                remaining_h = int((REP_COOLDOWN - (now_rep - last_rep)) / 3600)
                await message.reply(
                    f"⏳ Rep galima rašyti kartą per 24h. Liko: `~{remaining_h}h`",
                    delete_after=5
                )
            else:
                rep_cooldowns[message.author.id] = now_rep
                total_reps += 1
                save_data()
                bar_filled = min(10, total_reps % 10 or 10)
                bar = "🟨" * bar_filled + "⬛" * (10 - bar_filled)
                rep_embed = discord.Embed(
                    title="⭐ Naujas atsiliepimas!",
                    description=(
                        f"{message.author.mention} paliko teigiamą atsiliepimą!\n\n"
                        f"**Iš viso atsiliepimų:** `{total_reps}`\n"
                        f"{bar}\n\n"
                        f"*Ačiū, kad palaikote LT MARKET! 🙏*"
                    ),
                    color=discord.Color.gold(),
                    timestamp=discord.utils.utcnow()
                )
                rep_embed.set_author(name=message.author.display_name, icon_url=message.author.display_avatar.url)
                rep_embed.set_footer(text=FOOTER)
                await message.channel.send(embed=rep_embed)

    # ── AI PAGALBOS KANALAS ──
    if HELP_CHANNEL_ID and message.channel.id == HELP_CHANNEL_ID:
        now_ai  = time.time()
        last_ai = ai_cooldowns.get(message.author.id, 0)
        if now_ai - last_ai >= AI_COOLDOWN:
            result = get_ai_response(message.content)
            if result:
                ai_cooldowns[message.author.id] = now_ai
                async with message.channel.typing():
                    await asyncio.sleep(1)
                ai_embed = discord.Embed(
                    title=result["title"], description=result["desc"], color=MAIN_COLOR,
                    timestamp=discord.utils.utcnow()
                )
                ai_embed.set_footer(text=FOOTER)
                await message.reply(embed=ai_embed, mention_author=False)

    # ── BOTO PAMINĖJIMAS ──
    if bot.user in message.mentions:
        now_ai  = time.time()
        last_ai = ai_cooldowns.get(message.author.id, 0)
        if now_ai - last_ai >= AI_COOLDOWN:
            ai_cooldowns[message.author.id] = now_ai
            result = get_ai_response(message.content)
            async with message.channel.typing():
                await asyncio.sleep(1)
            if result:
                mention_embed = discord.Embed(
                    title=result["title"], description=result["desc"], color=MAIN_COLOR,
                    timestamp=discord.utils.utcnow()
                )
            else:
                mention_embed = discord.Embed(
                    title="🤖 LT MARKET Asistantas",
                    description=AI_FALLBACK,
                    color=MAIN_COLOR,
                    timestamp=discord.utils.utcnow()
                )
            mention_embed.set_footer(text=FOOTER)
            await message.reply(embed=mention_embed, mention_author=False)

    await bot.process_commands(message)


# ==================================================
# AUTO-CLOSE NEAKTYVŪS TICKET'AI
# ==================================================
async def auto_close_inactive():
    await bot.wait_until_ready()
    while not bot.is_closed():
        now = time.time()

        # Neapsiimtų ticket'ų priminimas
        remind_limit = UNCLAIMED_REMIND_MIN * 60
        for ch_id, data in list(tickets.items()):
            if (data.get("claimed_by") is None
                    and data.get("status") == "pending"
                    and ch_id not in unclaimed_pinged):
                created = data.get("created_at", now)
                if now - created >= remind_limit:
                    guild = bot.get_guild(GUILD_ID)
                    if guild:
                        channel = guild.get_channel(ch_id)
                        staff_role = guild.get_role(STAFF_ROLE_ID)
                        if channel and staff_role:
                            try:
                                remind_embed = discord.Embed(
                                    title="⏰ Neapsiimtas ticket'as!",
                                    description=(
                                        f"Ticket'as `#{data['order_id']}` laukia staff "
                                        f"**{UNCLAIMED_REMIND_MIN} min.**\n"
                                        "Prašome apsiimti kuo greičiau!"
                                    ),
                                    color=WARN_COLOR,
                                    timestamp=discord.utils.utcnow()
                                )
                                remind_embed.set_footer(text=FOOTER)
                                await channel.send(content=staff_role.mention, embed=remind_embed)
                                unclaimed_pinged.add(ch_id)
                            except Exception:
                                pass

        limit = TICKET_INACTIVE_HOURS * 3600
        to_close = []
        for ch_id, last_t in list(ticket_last_msg.items()):
            if now - last_t >= limit and ch_id in tickets:
                to_close.append(ch_id)

        for ch_id in to_close:
            data = tickets.get(ch_id)
            if not data or data.get("status") == "delivered":
                ticket_last_msg.pop(ch_id, None)
                continue
            guild = bot.get_guild(GUILD_ID)
            if not guild:
                continue
            channel = guild.get_channel(ch_id)
            if not channel:
                tickets.pop(ch_id, None)
                ticket_last_msg.pop(ch_id, None)
                continue
            user = guild.get_member(data["user_id"])
            warn_embed = discord.Embed(
                title="⏰ Ticket neaktyvus",
                description=(
                    f"Šis ticket'as buvo neaktyvus **{TICKET_INACTIVE_HOURS} val.**\n"
                    "Kanalas bus **automatiškai uždarytas** po 60 sekundžių.\n\n"
                    "Jei vis dar reikia pagalbos — parašykite žinutę dabar."
                ),
                color=WARN_COLOR,
                timestamp=discord.utils.utcnow()
            )
            warn_embed.set_footer(text=FOOTER)
            try:
                await channel.send(content=user.mention if user else "", embed=warn_embed)
            except Exception:
                pass
            ticket_last_msg[ch_id] = now + 3600
            await asyncio.sleep(60)
            if ch_id not in tickets:
                continue
            still_data = tickets.pop(ch_id, None)
            if still_data:
                user_tickets.pop(still_data["user_id"], None)
                bot_stats["closed"] += 1
                save_data()
                u = guild.get_member(still_data["user_id"])
                await send_transcript(channel, u, guild, still_data)
                await log_action(guild, "⏰ Auto-close (neaktyvus)",
                                 f"**Kanalas:** {channel.name}\n**Vartotojas:** {u.mention if u else still_data['user_id']}",
                                 WARN_COLOR)
            ticket_last_msg.pop(ch_id, None)
            try:
                await channel.delete()
            except Exception:
                pass

        await asyncio.sleep(300)  # Tikrina kas 5 min


# ==================================================
# BALANSAS (vartotojo slash komanda)
# ==================================================
@bot.tree.command(name="balansas", description="Peržiūrėti savo balansą")
async def slash_balansas(interaction: discord.Interaction):
    bal  = balances.get(interaction.user.id, 0.0)
    hist = purchase_history.get(interaction.user.id, [])
    sale_line = ""
    if active_sale and time.time() < active_sale["ends_at"]:
        disc = active_sale["discount_pct"]
        left = int(active_sale["ends_at"] - time.time())
        sale_line = f"\n🔥 **Akcija aktyvna:** `-{disc}%` (baigiasi po `{left//60}m {left%60}s`)"
    embed = discord.Embed(
        title="💰 Jūsų balansas",
        description=(
            f"**Balansas:** `{bal:.2f} €`\n"
            f"**Iš viso pirkimų:** `{len(hist)}`\n"
            f"**Standartinė kaina:** `{BUY_PRICE:.2f} €`{sale_line}\n\n"
            "Balansą galite papildyti atidarę ticket'ą ir pasirinkę **💰 Papildyti balansą**."
        ),
        color=discord.Color.gold() if bal > 0 else MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=interaction.user.display_avatar.url)
    embed.set_footer(text=FOOTER)
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ==================================================
# /PROFILE SLASH KOMANDA
# ==================================================
@bot.tree.command(name="profile", description="Peržiūrėti savo LT MARKET profilį")
async def slash_profile(interaction: discord.Interaction):
    user = interaction.user
    bal = balances.get(user.id, 0.0)
    hist = purchase_history.get(user.id, [])
    warns = len(warnings_db.get(user.id, []))
    bl = blacklist.get(user.id)
    user_ratings = [r for r in ratings if r["user_id"] == user.id]
    avg = sum(r["stars"] for r in user_ratings) / len(user_ratings) if user_ratings else None
    stars_bar = ("⭐" * round(avg) + "☆" * (5 - round(avg))) if avg else "☆☆☆☆☆"
    total_spent = sum(h.get("price", 0) for h in hist)
    active_ch = user_tickets.get(user.id)
    vip_role = interaction.guild.get_role(VIP_ROLE_ID) if VIP_ROLE_ID else None
    is_vip = vip_role in user.roles if vip_role else False
    purchases_to_vip = max(0, VIP_PURCHASE_THRESHOLD - len(hist))
    vip_bar_filled = min(len(hist), VIP_PURCHASE_THRESHOLD)
    vip_bar = "🟦" * vip_bar_filled + "⬛" * (VIP_PURCHASE_THRESHOLD - vip_bar_filled) if not is_vip else "🌟" * VIP_PURCHASE_THRESHOLD

    embed = discord.Embed(
        title=f"👤 {user.display_name} — LT MARKET Profilis",
        color=discord.Color.gold() if is_vip else (DANGER_COLOR if bl else MAIN_COLOR),
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=user.display_avatar.url)

    embed.add_field(name="💰 Balansas",         value=f"`{bal:.2f} €`",          inline=True)
    embed.add_field(name="📦 Pirkimai",          value=f"`{len(hist)}`",           inline=True)
    embed.add_field(name="💸 Išleista",          value=f"`{total_spent:.2f} €`",  inline=True)
    embed.add_field(name="⭐ Vertinimai",
                    value=f"{stars_bar} `{avg:.1f}/5`" if avg else "Dar neįvertinta",
                    inline=True)
    embed.add_field(name="⚠️ Įspėjimai",        value=f"`{warns}`",               inline=True)
    embed.add_field(name="🎫 Aktyvus ticket",
                    value=f"<#{active_ch}>" if active_ch else "Nėra",
                    inline=True)
    embed.add_field(name="🚫 Blacklist",
                    value=f"**Taip** — {bl['reason']}" if bl else "Ne ✅",
                    inline=True)
    embed.add_field(name="🌟 VIP Statusas",
                    value="✅ **VIP**" if is_vip else f"Ne (liko `{purchases_to_vip}` pirkimų)",
                    inline=True)
    embed.add_field(name="📅 Prisijungė",
                    value=f"<t:{int(user.joined_at.timestamp())}:R>" if user.joined_at else "—",
                    inline=True)

    if not is_vip and len(hist) < VIP_PURCHASE_THRESHOLD:
        embed.add_field(
            name=f"🏅 Kelias į VIP ({len(hist)}/{VIP_PURCHASE_THRESHOLD})",
            value=f"{vip_bar}\n`{len(hist)}/{VIP_PURCHASE_THRESHOLD}` pirkimų",
            inline=False
        )
    embed.set_footer(text=f"ID: {user.id} • {FOOTER}")
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ==================================================
# STAFF PRODUKTYVUMAS
# ==================================================
@bot.command(name="mystats")
async def cmd_mystats(ctx, member: discord.Member = None):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    target = member or ctx.author
    ss = staff_stats.get(target.id, {"claimed": 0, "delivered": 0})
    embed = discord.Embed(
        title=f"📊 Staff statistika — {target.display_name}",
        description=(
            f"🔒 **Apsiimta ticket'ų:** `{ss['claimed']}`\n"
            f"📦 **Pristatyta:** `{ss['delivered']}`\n"
            f"✅ **Efektyvumas:** `{round(ss['delivered']/ss['claimed']*100)}%`"
            if ss['claimed'] > 0 else
            f"🔒 **Apsiimta ticket'ų:** `0`\n📦 **Pristatyta:** `0`"
        ),
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command(name="staffstats")
async def cmd_staffstats(ctx):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not staff_stats:
        return await ctx.send("📭 Dar nėra staff statistikos.", delete_after=6)
    lines = []
    sorted_staff = sorted(staff_stats.items(), key=lambda x: x[1]["delivered"], reverse=True)
    for uid, ss in sorted_staff:
        m = ctx.guild.get_member(uid)
        name = m.display_name if m else f"#{uid}"
        lines.append(f"• **{name}** — 🔒 `{ss['claimed']}` apsiimta | 📦 `{ss['delivered']}` pristatyta")
    embed = discord.Embed(
        title="📊 Visos staff statistikos",
        description="\n".join(lines),
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


# ==================================================
# NUOLAIDŲ RENGINYS (SALE)
# ==================================================
@bot.command(name="sale")
async def cmd_sale(ctx, discount: int = None, minutes: int = 60):
    global active_sale
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not discount or not (1 <= discount <= 99):
        return await ctx.send("❌ Naudojimas: `!sale PROCENTAI [minutės]`\nPvz: `!sale 20 30`", delete_after=10)
    ends_at = time.time() + minutes * 60
    active_sale = {"discount_pct": discount, "ends_at": ends_at, "created_by": ctx.author.id}
    discounted = round(BUY_PRICE * (1 - discount / 100), 2)
    embed = discord.Embed(
        title="🔥 AKCIJA PRADĖTA!",
        description=(
            f"**Nuolaida:** `-{discount}%` visoms kategorijoms!\n"
            f"**Sena kaina:** ~~`{BUY_PRICE:.2f} €`~~\n"
            f"**Akcijos kaina:** `{discounted:.2f} €`\n"
            f"**Trukmė:** `{minutes}` min.\n"
            f"**Baigiasi:** <t:{int(ends_at)}:R>\n\n"
            f"Pirkite per `/buy` arba atidarykite ticket'ą!"
        ),
        color=discord.Color.from_rgb(255, 69, 0),
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "🔥 Akcija pradėta",
                     f"**Nuolaida:** `-{discount}%` | **Trukmė:** `{minutes}` min. | **Staff:** {ctx.author.mention}",
                     discord.Color.from_rgb(255, 69, 0))
    asyncio.create_task(_end_sale_after(minutes * 60, ctx.guild))


async def _end_sale_after(seconds: int, guild: discord.Guild):
    global active_sale
    await asyncio.sleep(seconds)
    if active_sale:
        active_sale = None
        log_ch = guild.get_channel(LOG_CHANNEL_ID)
        if log_ch:
            embed = discord.Embed(
                title="⏰ Akcija baigėsi",
                description="Kainos grįžo į normalų lygį.",
                color=WARN_COLOR,
                timestamp=discord.utils.utcnow()
            )
            embed.set_footer(text=FOOTER)
            await log_ch.send(embed=embed)


@bot.command(name="endsale")
async def cmd_endsale(ctx):
    global active_sale
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not active_sale:
        return await ctx.send("⚠️ Šiuo metu nėra aktyvios akcijos.", delete_after=6)
    active_sale = None
    await ctx.send("✅ Akcija **baigta**. Kainos grįžo į normalų lygį.")
    await log_action(ctx.guild, "⏰ Akcija sustabdyta anksčiau",
                     f"**Staff:** {ctx.author.mention}", WARN_COLOR)


# ==================================================
# TAISYKLĖS IR FAQ
# ==================================================
@bot.tree.command(name="taisykles", description="Peržiūrėti serverio taisykles")
async def slash_taisykles(interaction: discord.Interaction):
    embed = discord.Embed(
        title="📜 LT MARKET — Taisyklės",
        description=(
            "**1.** 🤝 Gerbkite visus serverio narius ir staff.\n\n"
            "**2.** 🚫 Draudžiama reklamuoti kitus Discord serverius ar paslaugas.\n\n"
            "**3.** 💬 Nekurkite spam'o ar nesusijusio turinio.\n\n"
            "**4.** 🎫 Kiekvienam pirkimui — atskiras ticket'as. Nesikreipkite į staff privačiai.\n\n"
            "**5.** 💳 Mokėjimas turi būti atliktas per nurodytus kanalus (PayPal / Bankas / Crypto).\n\n"
            "**6.** 🚫 Draudžiama atlikti chargebackus ar grąžinimus be sutarimo su staff.\n\n"
            "**7.** ⭐ Po kiekvieno pirkimo prašome palikti įvertinimą — tai padeda mums tobulėti.\n\n"
            "**8.** 🔒 Taisyklių pažeidimas gali lemti blacklist'ą ir draudimą naudotis paslaugomis.\n\n"
            "*Pirkdami mūsų serveryje, sutinkate su aukščiau išvardytomis taisyklėmis.*"
        ),
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="faq", description="Dažniausiai užduodami klausimai")
async def slash_faq(interaction: discord.Interaction):
    embed = discord.Embed(
        title="❓ LT MARKET — FAQ",
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    faq_items = [
        ("Kaip pirkti?",
         "Eikite į panel kanalą → pasirinkite kategoriją → ticket'as atsidaro → pasirinkite mokėjimą → staff pristatys produktą."),
        ("Kiek kainuoja?",
         f"Standartinė kaina `{BUY_PRICE:.2f} €`. Naudokite `/kaina` detalesnei informacijai."),
        ("Kaip papildyti balansą?",
         "Panel → **💰 Papildyti balansą** → sumokėkite per pasirinktą metodą → staff pridės balansą."),
        ("Ar yra nuolaidų?",
         "Taip! Sek serverio pranešimus dėl akcijų. Taip pat galite turėti promo kodus."),
        ("Kiek laukti atsakymo?",
         "Staff paprastai atsako per kelias minutes. Jei laukiate >30 min., spauskite 🔔 ticket'e."),
        ("Nesulaukiau produkto — ką daryti?",
         "Neuždarykite ticket'o. Spauskite **🔔 Informuoti** mygtuką — staff bus perspėtas."),
        ("Kaip gauti VIP?",
         f"Įvykdykite **{VIP_PURCHASE_THRESHOLD}** pirkimų — VIP rolė suteikiama automatiškai."),
        ("Ar saugu mokėti?",
         "Taip. Visi sandoriai atliekami per ticket'us, kurie yra stebimi ir registruojami."),
    ]
    for q, a in faq_items:
        embed.add_field(name=f"❔ {q}", value=a, inline=False)
    embed.set_footer(text=FOOTER)
    await interaction.response.send_message(embed=embed)


# ==================================================
# WELCOME DM + AUTO ROLĖ + ANTI-RAID
# ==================================================
@bot.event
async def on_member_join(member: discord.Member):
    global raid_locked
    if member.guild.id != GUILD_ID:
        return

    now = time.time()
    recent_joins.append(now)
    recent_joins[:] = [t for t in recent_joins if now - t <= ANTI_RAID_WINDOW]

    if len(recent_joins) >= ANTI_RAID_THRESHOLD and not raid_locked:
        raid_locked = True
        try:
            guild = member.guild
            await guild.edit(verification_level=discord.VerificationLevel.highest,
                             reason="Anti-raid: per daug narių prisijungė")
            log_ch = guild.get_channel(LOG_CHANNEL_ID)
            if log_ch:
                staff = guild.get_role(STAFF_ROLE_ID)
                raid_embed = discord.Embed(
                    title="🚨 ANTI-RAID ĮJUNGTAS",
                    description=(
                        f"**{len(recent_joins)}** narių prisijungė per paskutines "
                        f"**{ANTI_RAID_WINDOW // 60} min.**\n\n"
                        "Serverio verifikacija pakelta į **aukščiausią** lygį.\n"
                        f"Atstatykite rankiniu būdu kai grėsmė praeis.\n\n"
                        f"Staff: {staff.mention if staff else ''}"
                    ),
                    color=DANGER_COLOR,
                    timestamp=discord.utils.utcnow()
                )
                raid_embed.set_footer(text=FOOTER)
                await log_ch.send(embed=raid_embed)
        except Exception:
            pass

    if MEMBER_ROLE_ID:
        role = member.guild.get_role(MEMBER_ROLE_ID)
        if role:
            try:
                await member.add_roles(role, reason="Auto rolė naujiems nariams")
            except Exception:
                pass

    if WELCOME_CHANNEL_ID:
        wch = member.guild.get_channel(WELCOME_CHANNEL_ID)
        if wch:
            try:
                wembed = discord.Embed(
                    title=f"👋 Sveiki atvykę, {member.display_name}!",
                    description=(
                        f"{member.mention} prisijungė prie **LT MARKET**! 🎉\n\n"
                        f"Tu esi **{member.guild.member_count}**-as narys!\n\n"
                        "Norėdami pirkti — eikite į panel kanalą ir atidarykite ticket'ą."
                    ),
                    color=SUCCESS_COLOR,
                    timestamp=discord.utils.utcnow()
                )
                wembed.set_thumbnail(url=member.display_avatar.url)
                wembed.set_footer(text=FOOTER)
                await wch.send(embed=wembed)
            except Exception:
                pass

    try:
        embed = discord.Embed(
            title="👋 Sveiki atvykę į LT MARKET!",
            description=(
                f"Sveikas, **{member.display_name}**! 🎉\n\n"
                "Esame saugaus kriptovaliutų ir skaitmeninių prekių serveris.\n\n"
                "**📌 Kaip pirkti:**\n"
                "1️⃣ Eikite į `#panel` kanalą\n"
                "2️⃣ Pasirinkite prekės kategoriją\n"
                "3️⃣ Ticket'as atsidarys — tada pasirinkite mokėjimą\n"
                "4️⃣ Gavę produktą — įvertinkite paslaugą ⭐\n\n"
                "**💳 Priimami mokėjimai:**\n"
                "• PayPal | Banko pervedimai | LTC | Solana\n\n"
                "**🏷️ Promo kodas?** Naudokite `/buy` su `promo` lauku!\n\n"
                "**❓ Klausimai?**\n"
                "Atidarykite ticket'ą arba parašykite į pagalbos kanalą.\n\n"
                "*Ačiū, kad esate su mumis!* 🙏"
            ),
            color=MAIN_COLOR,
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=FOOTER)
        embed.set_thumbnail(url=member.guild.icon.url if member.guild.icon else None)
        await member.send(embed=embed)
    except Exception:
        pass


# ==================================================
# ═══════════════════════════════════════════════════
#              SERVERIO VALDYMAS
# ═══════════════════════════════════════════════════
# ==================================================

# ─── KICK ───
@bot.command(name="kick")
@commands.has_permissions(kick_members=True)
async def cmd_kick(ctx, member: discord.Member = None, *, reason: str = "Nenurodytas"):
    if not member:
        return await ctx.send("❌ Naudojimas: `!kick @vartotojas [priežastis]`", delete_after=8)
    if member.top_role >= ctx.author.top_role:
        return await ctx.send("❌ Negalite kickinti nario su aukštesne arba lygia role.", delete_after=6)
    try:
        await member.kick(reason=f"{ctx.author}: {reason}")
    except discord.Forbidden:
        return await ctx.send("❌ Neturiu teisių išmesti šio nario.", delete_after=6)
    embed = discord.Embed(
        title="👢 Narys išmestas",
        description=f"**Narys:** {member.mention}\n**Priežastis:** {reason}\n**Išmetė:** {ctx.author.mention}",
        color=WARN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "👢 Kick",
                     f"**Narys:** {member} | **Priežastis:** {reason} | **Staff:** {ctx.author.mention}",
                     WARN_COLOR)
    try:
        dm = discord.Embed(title="👢 Išmestas iš serverio", description=f"**Serveris:** {ctx.guild.name}\n**Priežastis:** {reason}", color=WARN_COLOR, timestamp=discord.utils.utcnow())
        await member.send(embed=dm)
    except Exception:
        pass

@cmd_kick.error
async def kick_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Neturite teisių naudoti šią komandą.", delete_after=5)


# ─── BAN ───
@bot.command(name="ban")
@commands.has_permissions(ban_members=True)
async def cmd_ban(ctx, member: discord.Member = None, *, reason: str = "Nenurodytas"):
    if not member:
        return await ctx.send("❌ Naudojimas: `!ban @vartotojas [priežastis]`", delete_after=8)
    if member.top_role >= ctx.author.top_role:
        return await ctx.send("❌ Negalite uždrausti nario su aukštesne arba lygia role.", delete_after=6)
    try:
        await member.ban(reason=f"{ctx.author}: {reason}", delete_message_days=1)
    except discord.Forbidden:
        return await ctx.send("❌ Neturiu teisių uždrausti šio nario.", delete_after=6)
    ban_bar = "🟥🟥🟥🟥🟥"
    embed = discord.Embed(
        title="🔨 Narys Uždraustas",
        description=(
            f"**Narys:** {member.mention} (`{member.id}`)\n"
            f"**Priežastis:** {reason}\n"
            f"**Uždraudė:** {ctx.author.mention}"
        ),
        color=DANGER_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.add_field(
        name="🚨 Bausmė",
        value=f"{ban_bar}\n**Permanentinis banas** — nariui uždrausta prisijungti.",
        inline=False
    )
    embed.add_field(name="👤 Nario paskyrėjas", value=f"`{member.top_role.name}`", inline=True)
    embed.add_field(name="📅 Sukūrė paskyrą", value=f"<t:{int(member.created_at.timestamp())}:R>", inline=True)
    embed.add_field(name="📥 Prisijungė", value=f"<t:{int(member.joined_at.timestamp())}:R>" if member.joined_at else "Nežinoma", inline=True)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text=f"Vartotojo ID: {member.id} • {FOOTER}")
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "🔨 Ban",
                     f"**Narys:** {member.mention} (`{member.id}`) | **Priežastis:** {reason} | **Staff:** {ctx.author.mention}",
                     DANGER_COLOR)
    try:
        dm = discord.Embed(
            title="🔨 Uždraustas serveryje",
            description=(
                f"**Serveris:** {ctx.guild.name}\n"
                f"**Priežastis:** {reason}\n\n"
                "Jei manote, kad tai klaida — susisiekite su administracija."
            ),
            color=DANGER_COLOR,
            timestamp=discord.utils.utcnow()
        )
        dm.set_footer(text=FOOTER)
        await member.send(embed=dm)
    except Exception:
        pass

@cmd_ban.error
async def ban_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Neturite teisių naudoti šią komandą.", delete_after=5)


# ─── UNBAN ───
@bot.command(name="unban")
@commands.has_permissions(ban_members=True)
async def cmd_unban(ctx, *, user_input: str = None):
    if not user_input:
        return await ctx.send("❌ Naudojimas: `!unban VartotojoID`", delete_after=8)
    try:
        user_id = int(user_input.strip())
        user = await bot.fetch_user(user_id)
        await ctx.guild.unban(user, reason=f"Unban by {ctx.author}")
        embed = discord.Embed(
            title="✅ Narys atblokuotas",
            description=f"**Narys:** {user.mention} (`{user.id}`)\n**Atblokavo:** {ctx.author.mention}",
            color=SUCCESS_COLOR,
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=FOOTER)
        await ctx.send(embed=embed)
        await log_action(ctx.guild, "✅ Unban", f"**Narys:** {user} | **Staff:** {ctx.author.mention}", SUCCESS_COLOR)
    except (ValueError, discord.NotFound):
        await ctx.send("❌ Vartotojas nerastas arba neteisingas ID.", delete_after=8)
    except discord.Forbidden:
        await ctx.send("❌ Neturiu teisių atblokuoti.", delete_after=6)


# ─── WARN ───
@bot.command(name="warn")
async def cmd_warn(ctx, member: discord.Member = None, *, reason: str = "Nenurodytas"):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not member:
        return await ctx.send("❌ Naudojimas: `!warn @vartotojas [priežastis]`", delete_after=8)
    warnings_db.setdefault(member.id, []).append({
        "reason": reason, "by": ctx.author.id, "timestamp": time.time()
    })
    save_data()
    count = len(warnings_db[member.id])
    warn_filled = min(count, 3)
    warn_bar = "🟥" * warn_filled + "⬛" * (3 - warn_filled)
    auto_mute_note = "\n\n🔇 **Automatinis mute** bus pritaikytas!" if count >= 3 else f"\n*(dar `{3 - count}` įspėjimas iki auto-mute)*"
    embed = discord.Embed(
        title="⚠️ Įspėjimas",
        description=(
            f"**Narys:** {member.mention}\n"
            f"**Priežastis:** {reason}\n"
            f"**Įspėjo:** {ctx.author.mention}"
        ),
        color=WARN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.add_field(
        name=f"📊 Įspėjimai ({count}/3 iki auto-mute)",
        value=f"{warn_bar} `{count}/3`{auto_mute_note}",
        inline=False
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "⚠️ Įspėjimas",
                     f"**Narys:** {member.mention} | **Priežastis:** {reason} | **Staff:** {ctx.author.mention} | **Iš viso:** `{count}`",
                     WARN_COLOR)
    try:
        dm = discord.Embed(
            title="⚠️ Gavote įspėjimą",
            description=f"**Serveris:** {ctx.guild.name}\n**Priežastis:** {reason}\n**Iš viso įspėjimų:** `{count}`",
            color=WARN_COLOR,
            timestamp=discord.utils.utcnow()
        )
        dm.set_footer(text=FOOTER)
        await member.send(embed=dm)
    except Exception:
        pass
    if count >= 3:
        try:
            await member.timeout(discord.utils.utcnow() + datetime.timedelta(hours=1), reason="3 įspėjimai — automatinis mute")
            await ctx.send(f"🔇 {member.mention} automatiškai nutildintas 1h dėl **3 įspėjimų**.", delete_after=10)
        except Exception:
            pass


@bot.command(name="warnings")
async def cmd_warnings(ctx, member: discord.Member = None):
    target = member or ctx.author
    if not is_staff(ctx.author) and target != ctx.author:
        return await ctx.send("❌ Tik staff gali matyti kitų įspėjimus.", delete_after=5)
    warns = warnings_db.get(target.id, [])
    if not warns:
        return await ctx.send(f"✅ **{target.display_name}** neturi įspėjimų.", delete_after=8)
    lines = []
    for i, w in enumerate(warns, 1):
        by = ctx.guild.get_member(w["by"])
        by_name = by.display_name if by else "Botas"
        ts = int(w["timestamp"])
        lines.append(f"**{i}.** {w['reason']} — *{by_name}* — <t:{ts}:R>")
    embed = discord.Embed(
        title=f"⚠️ Įspėjimai — {target.display_name} ({len(warns)})",
        description="\n".join(lines),
        color=WARN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command(name="clearwarnings")
async def cmd_clearwarnings(ctx, member: discord.Member = None):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff gali naudoti šią komandą.", delete_after=5)
    if not member:
        return await ctx.send("❌ Naudojimas: `!clearwarnings @vartotojas`", delete_after=8)
    count = len(warnings_db.pop(member.id, []))
    save_data()
    await ctx.send(f"✅ Ištrinta **{count}** įspėjimų iš {member.mention}.")
    await log_action(ctx.guild, "🗑️ Įspėjimai ištrinti",
                     f"**Narys:** {member.mention} | **Kiekis:** `{count}` | **Staff:** {ctx.author.mention}",
                     SUCCESS_COLOR)


# ─── PURGE ───
@bot.command(name="purge", aliases=["clear"])
@commands.has_permissions(manage_messages=True)
async def cmd_purge(ctx, amount: int = None):
    if not amount or amount < 1:
        return await ctx.send("❌ Naudojimas: `!purge KIEKIS` (1–200)", delete_after=6)
    amount = min(amount, 200)
    try:
        await ctx.message.delete()
        deleted = await ctx.channel.purge(limit=amount)
        msg = await ctx.send(f"🗑️ Ištrinta **{len(deleted)}** žinučių.", delete_after=5)
    except discord.Forbidden:
        await ctx.send("❌ Neturiu teisių trinti žinučių.", delete_after=6)

@cmd_purge.error
async def purge_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Neturite teisių naudoti šią komandą.", delete_after=5)


# ─── SLOWMODE ───
@bot.command(name="slowmode")
@commands.has_permissions(manage_channels=True)
async def cmd_slowmode(ctx, seconds: int = 0):
    await ctx.channel.edit(slowmode_delay=seconds)
    if seconds == 0:
        await ctx.send("✅ **Lėtas režimas** išjungtas.", delete_after=6)
    else:
        await ctx.send(f"⏱️ **Lėtas režimas** nustatytas: `{seconds}s`.", delete_after=6)


# ─── LOCK / UNLOCK ───
@bot.command(name="lock")
@commands.has_permissions(manage_channels=True)
async def cmd_lock(ctx, channel: discord.TextChannel = None):
    ch = channel or ctx.channel
    overwrite = ch.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = False
    await ch.edit(overwrites={ctx.guild.default_role: overwrite})
    embed = discord.Embed(
        title="🔒 Kanalas užrakintas",
        description=f"**Kanalas:** {ch.mention}\n**Užrakino:** {ctx.author.mention}",
        color=DANGER_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "🔒 Kanalas užrakintas",
                     f"**Kanalas:** {ch.mention} | **Staff:** {ctx.author.mention}", DANGER_COLOR)


@bot.command(name="unlock")
@commands.has_permissions(manage_channels=True)
async def cmd_unlock(ctx, channel: discord.TextChannel = None):
    ch = channel or ctx.channel
    overwrite = ch.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = None
    await ch.edit(overwrites={ctx.guild.default_role: overwrite})
    embed = discord.Embed(
        title="🔓 Kanalas atrakintas",
        description=f"**Kanalas:** {ch.mention}\n**Atrakino:** {ctx.author.mention}",
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)
    await log_action(ctx.guild, "🔓 Kanalas atrakintas",
                     f"**Kanalas:** {ch.mention} | **Staff:** {ctx.author.mention}", SUCCESS_COLOR)


# ==================================================
# ═══════════════════════════════════════════════════
#              SERVERIO INFORMACIJA
# ═══════════════════════════════════════════════════
# ==================================================

@bot.command(name="serverinfo", aliases=["si"])
async def cmd_serverinfo(ctx):
    g = ctx.guild
    text_ch  = len([c for c in g.channels if isinstance(c, discord.TextChannel)])
    voice_ch = len([c for c in g.channels if isinstance(c, discord.VoiceChannel)])
    bots     = sum(1 for m in g.members if m.bot)
    humans   = g.member_count - bots
    online   = sum(1 for m in g.members if m.status != discord.Status.offline)

    embed = discord.Embed(title=f"📊 {g.name} — Serverio info", color=MAIN_COLOR, timestamp=discord.utils.utcnow())
    if g.icon:
        embed.set_thumbnail(url=g.icon.url)
    embed.add_field(name="👑 Savininkas",     value=g.owner.mention if g.owner else "—", inline=True)
    embed.add_field(name="👥 Nariai",         value=f"`{g.member_count}` (`{humans}` žm. + `{bots}` botai)", inline=True)
    embed.add_field(name="🟢 Online",         value=f"`{online}`", inline=True)
    embed.add_field(name="📝 Teksto kanalai", value=f"`{text_ch}`", inline=True)
    embed.add_field(name="🔊 Balso kanalai",  value=f"`{voice_ch}`", inline=True)
    embed.add_field(name="🎭 Rolės",          value=f"`{len(g.roles)}`", inline=True)
    embed.add_field(name="📅 Sukurtas",       value=f"<t:{int(g.created_at.timestamp())}:R>", inline=True)
    embed.add_field(name="🌍 Regionas",       value=str(g.preferred_locale), inline=True)
    embed.add_field(name="✅ Verifikacija",    value=str(g.verification_level).capitalize(), inline=True)
    if g.banner:
        embed.set_image(url=g.banner.url)
    embed.set_footer(text=f"ID: {g.id} • {FOOTER}")
    await ctx.send(embed=embed)


@bot.command(name="avatar", aliases=["av"])
async def cmd_avatar(ctx, member: discord.Member = None):
    target = member or ctx.author
    embed = discord.Embed(
        title=f"🖼️ {target.display_name} — Avatras",
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_image(url=target.display_avatar.url)
    embed.add_field(name="Parsisiųsti", value=f"[PNG]({target.display_avatar.with_format('png').url}) • [JPG]({target.display_avatar.with_format('jpeg').url}) • [WEBP]({target.display_avatar.with_format('webp').url})")
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command(name="roleinfo", aliases=["ri"])
async def cmd_roleinfo(ctx, role: discord.Role = None):
    if not role:
        return await ctx.send("❌ Naudojimas: `!roleinfo @rolė`", delete_after=6)
    members_with_role = len(role.members)
    embed = discord.Embed(
        title=f"🎭 Rolės info — {role.name}",
        color=role.color if role.color.value else MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.add_field(name="🆔 ID",           value=f"`{role.id}`",                                inline=True)
    embed.add_field(name="👥 Nariai",        value=f"`{members_with_role}`",                     inline=True)
    embed.add_field(name="📌 Pozicija",      value=f"`{role.position}`",                         inline=True)
    embed.add_field(name="🎨 Spalva",        value=f"`{str(role.color)}`",                       inline=True)
    embed.add_field(name="📣 Paminimas",     value="Taip" if role.mentionable else "Ne",          inline=True)
    embed.add_field(name="📅 Sukurta",       value=f"<t:{int(role.created_at.timestamp())}:R>",  inline=True)
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command(name="memberinfo", aliases=["mi", "whois"])
async def cmd_memberinfo(ctx, member: discord.Member = None):
    target = member or ctx.author
    roles  = [r.mention for r in reversed(target.roles) if r != ctx.guild.default_role]
    embed  = discord.Embed(title=f"👤 {target.display_name}", color=target.color if target.color.value else MAIN_COLOR, timestamp=discord.utils.utcnow())
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.add_field(name="🆔 ID",        value=f"`{target.id}`",                                     inline=True)
    embed.add_field(name="🤖 Botas?",    value="Taip" if target.bot else "Ne",                        inline=True)
    embed.add_field(name="📅 Pasijungė", value=f"<t:{int(target.joined_at.timestamp())}:R>" if target.joined_at else "—", inline=True)
    embed.add_field(name="📅 Registracija", value=f"<t:{int(target.created_at.timestamp())}:R>",     inline=True)
    embed.add_field(name="🎭 Rolės",     value=" ".join(roles[:10]) if roles else "—",                inline=False)
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


# ==================================================
# ═══════════════════════════════════════════════════
#              FUN KOMANDOS
# ═══════════════════════════════════════════════════
# ==================================================

@bot.command(name="coin", aliases=["flip"])
async def cmd_coin(ctx):
    result = random.choice(["🪙 **Galva!**", "🪙 **Uodega!**"])
    embed = discord.Embed(title="🪙 Monetos metimas", description=result, color=MAIN_COLOR, timestamp=discord.utils.utcnow())
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command(name="dice", aliases=["roll"])
async def cmd_dice(ctx, sides: int = 6):
    sides = max(2, min(sides, 1000))
    result = random.randint(1, sides)
    embed = discord.Embed(
        title="🎲 Kauliuko metimas",
        description=f"Metamas **d{sides}** — rezultatas: **{result}**",
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


EIGHT_BALL_ANSWERS = [
    "✅ Taip, tikrai!", "✅ Absoliučiai!", "✅ Atrodo, kad taip.",
    "✅ Manau, kad taip.", "🤔 Sunku pasakyti...", "🤔 Paklausite vėliau.",
    "🤔 Neaišku, bandykite dar kartą.", "❌ Abejoju.", "❌ Ne.", "❌ Tikrai ne!",
]

@bot.command(name="8ball", aliases=["8b"])
async def cmd_8ball(ctx, *, question: str = None):
    if not question:
        return await ctx.send("❌ Užduokite klausimą: `!8ball Klausimas?`", delete_after=6)
    answer = random.choice(EIGHT_BALL_ANSWERS)
    embed = discord.Embed(color=MAIN_COLOR, timestamp=discord.utils.utcnow())
    embed.add_field(name="❓ Klausimas", value=question, inline=False)
    embed.add_field(name="🎱 Atsakymas", value=answer,   inline=False)
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command(name="choose")
async def cmd_choose(ctx, *, options: str = None):
    if not options:
        return await ctx.send("❌ Naudojimas: `!choose Variantas A | Variantas B | ...`", delete_after=8)
    choices = [o.strip() for o in options.split("|") if o.strip()]
    if len(choices) < 2:
        return await ctx.send("❌ Reikia bent 2 variantų, atskirtų `|`.", delete_after=6)
    picked = random.choice(choices)
    embed = discord.Embed(
        title="🎯 Pasirinkau!",
        description=f"**{picked}**",
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=f"Iš {len(choices)} variantų • {FOOTER}")
    await ctx.send(embed=embed)


@bot.command(name="ping")
async def cmd_ping(ctx):
    latency = round(bot.latency * 1000)
    if latency < 100:
        color = SUCCESS_COLOR
        quality = "🟢 Puikus"
    elif latency < 200:
        color = WARN_COLOR
        quality = "🟡 Geras"
    else:
        color = DANGER_COLOR
        quality = "🔴 Lėtas"
    embed = discord.Embed(
        title="🏓 Pong!",
        description=(
            f"**Bot latency:** `{latency}ms`\n"
            f"**Kokybė:** {quality}"
        ),
        color=color,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command(name="lb", aliases=["topbuyers", "pirkejai"])
async def cmd_lb(ctx):
    medals = ["🥇", "🥈", "🥉"]
    embed = discord.Embed(
        title="🏆 LT MARKET — Lyderių Lenta",
        color=discord.Color.gold(),
        timestamp=discord.utils.utcnow()
    )

    # — Top Pirkėjai —
    if purchase_history:
        sorted_buyers = sorted(purchase_history.items(), key=lambda x: len(x[1]), reverse=True)[:10]
        buy_lines = []
        for i, (uid, hist) in enumerate(sorted_buyers):
            member = ctx.guild.get_member(uid)
            name   = member.display_name if member else f"<@{uid}>"
            medal  = medals[i] if i < 3 else f"`{i+1}.`"
            spent  = sum(h.get("price", 0) for h in hist)
            buy_lines.append(f"{medal} **{name}** — `{len(hist)}` pirkimų • `{spent:.2f} €`")
        embed.add_field(name="🛒 Top Pirkėjai", value="\n".join(buy_lines), inline=False)
    else:
        embed.add_field(name="🛒 Top Pirkėjai", value="*Dar nėra duomenų*", inline=False)

    # — Top Rep Nariai (daugiausia įvertinimų palikę) —
    if ratings:
        from collections import Counter
        rep_counts = Counter(r["user_id"] for r in ratings)
        top_raters = rep_counts.most_common(5)
        rep_lines = []
        for i, (uid, count) in enumerate(top_raters):
            member  = ctx.guild.get_member(uid)
            name    = member.display_name if member else f"<@{uid}>"
            medal   = medals[i] if i < 3 else f"`{i+1}.`"
            user_r  = [r for r in ratings if r["user_id"] == uid]
            avg_s   = sum(r["stars"] for r in user_r) / len(user_r)
            stars_b = "⭐" * round(avg_s) + "☆" * (5 - round(avg_s))
            rep_lines.append(f"{medal} **{name}** — {stars_b} `{avg_s:.1f}` · `{count}` atsil.")
        embed.add_field(
            name=f"⭐ Top Rep Nariai  (iš viso: {total_reps} rep)",
            value="\n".join(rep_lines),
            inline=False
        )
    else:
        embed.add_field(
            name=f"⭐ Rep (iš viso: {total_reps})",
            value="*Dar nėra atsiliepimų*",
            inline=False
        )

    embed.set_footer(text=f"Iš viso pirkimų: {bot_stats['total_sales']} • {FOOTER}")
    await ctx.send(embed=embed)


@bot.command(name="komandos", aliases=["commands"])
async def cmd_help(ctx):
    prefix = bot_config.get("prefix", "!")
    embed = discord.Embed(
        title="📖 LT MARKET — Komandų sąrašas",
        description=f"Dabartinis prefiksas: `{prefix}`",
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.add_field(name="🛒 Marketplace", value=(
        f"`{prefix}panel` · `/panel` — ticket panelis\n"
        f"`/buy` — pirkti iš balanso\n"
        f"`{prefix}bal` · `/balansas` — balansas\n"
        f"`/kaina` — kainų lentelė\n"
        f"`/profile` — jūsų profilis\n"
        f"`/taisykles` · `/faq` — info"
    ), inline=True)
    embed.add_field(name="🎮 Ekonomika", value=(
        f"`{prefix}daily` — dieninė premija\n"
        f"`{prefix}work` — uždirbti monetas\n"
        f"`{prefix}coinflip <suma>` — 50/50\n"
        f"`{prefix}slots <suma>` — slot machine\n"
        f"`{prefix}rob @narys` — vogti"
    ), inline=True)
    embed.add_field(name="📊 Lygiai & Reputacija", value=(
        f"`{prefix}rank [@narys]` — XP rangas\n"
        f"`{prefix}toplevel` — XP lyderiai\n"
        f"`{prefix}lb` — top pirkėjai\n"
        f"`{prefix}rep` / `+rep` — atsiliepimas\n"
        f"`{prefix}ping` — latency"
    ), inline=True)
    embed.add_field(name="🎉 Bendruomenė", value=(
        f"`{prefix}poll Kl. | A | B` — balsavimas\n"
        f"`{prefix}giveaway SEC PRIZAS` — giveaway\n"
        f"`{prefix}suggest` — siūlymas\n"
        f"`{prefix}coin` · `{prefix}dice` · `{prefix}8ball`\n"
        f"`{prefix}serverinfo` · `{prefix}memberinfo`"
    ), inline=True)
    embed.add_field(name="🛡️ Moderavimas (staff)", value=(
        f"`{prefix}kick` · `{prefix}ban` · `{prefix}unban`\n"
        f"`{prefix}mute` · `{prefix}unmute` · `{prefix}warn`\n"
        f"`{prefix}purge N` · `{prefix}lock` · `{prefix}unlock`\n"
        f"`{prefix}addstock` · `{prefix}viewstock`\n"
        f"`{prefix}sale` · `{prefix}endsale` · `{prefix}promos`"
    ), inline=True)
    embed.add_field(name="⚙️ Administravimas", value=(
        f"`{prefix}setup` — konfigūracijos vedlys\n"
        f"`{prefix}config` — peržiūrėti nustatymus\n"
        f"`{prefix}set <nustatymas> <reikšmė>`\n"
        f"`{prefix}setpayment` · `{prefix}setbadword`\n"
        f"`{prefix}setlevelrole` · `{prefix}addcategory`"
    ), inline=True)
    embed.set_footer(text=f"LT MARKET | Prefix: {prefix} • {FOOTER}")
    await ctx.send(embed=embed)


# ==================================================
# ═══════════════════════════════════════════════════
#         SIŪLYMŲ SISTEMA (SUGGESTIONS)
# ═══════════════════════════════════════════════════
# ==================================================

class SuggestionView(discord.ui.View):
    def __init__(self, sid: int):
        super().__init__(timeout=None)
        self.sid = sid

    def _counts(self):
        s = suggestions.get(self.sid, {})
        return s.get("up", set()), s.get("down", set())

    @discord.ui.button(label="👍 0", style=discord.ButtonStyle.success, custom_id="sug_up")
    async def up(self, interaction: discord.Interaction, button: discord.ui.Button):
        s = suggestions.get(self.sid)
        if not s:
            return await interaction.response.send_message("❌ Siūlymas nerastas.", ephemeral=True)
        uid = interaction.user.id
        s["down"].discard(uid)
        if uid in s["up"]:
            s["up"].discard(uid)
        else:
            s["up"].add(uid)
        await self._refresh(interaction, s)

    @discord.ui.button(label="👎 0", style=discord.ButtonStyle.danger, custom_id="sug_down")
    async def down(self, interaction: discord.Interaction, button: discord.ui.Button):
        s = suggestions.get(self.sid)
        if not s:
            return await interaction.response.send_message("❌ Siūlymas nerastas.", ephemeral=True)
        uid = interaction.user.id
        s["up"].discard(uid)
        if uid in s["down"]:
            s["down"].discard(uid)
        else:
            s["down"].add(uid)
        await self._refresh(interaction, s)

    async def _refresh(self, interaction: discord.Interaction, s: dict):
        up_c, down_c = len(s["up"]), len(s["down"])
        total = up_c + down_c or 1
        pct = round(up_c / total * 100)
        bar = "█" * (pct // 10) + "░" * (10 - pct // 10)
        embed = interaction.message.embeds[0]
        embed.set_field_at(0, name="📊 Balsai", value=f"👍 `{up_c}` • 👎 `{down_c}`  [{bar}] {pct}%", inline=False)
        for btn in self.children:
            if "up" in btn.custom_id:
                btn.label = f"👍 {up_c}"
            else:
                btn.label = f"👎 {down_c}"
        await interaction.response.edit_message(embed=embed, view=self)


@bot.command(name="suggest", aliases=["siulymas"])
async def cmd_suggest(ctx, *, text: str = None):
    if not text:
        return await ctx.send("❌ Naudojimas: `!suggest Jūsų siūlymas`", delete_after=8)
    try:
        await ctx.message.delete()
    except Exception:
        pass

    if not SUGGESTION_CHANNEL_ID:
        return await ctx.send("❌ Siūlymų kanalas nenurodytas (SUGGESTION_CHANNEL_ID).", delete_after=8)
    ch = ctx.guild.get_channel(SUGGESTION_CHANNEL_ID)
    if not ch:
        return await ctx.send("❌ Siūlymų kanalas nerastas.", delete_after=8)

    suggestion_seq[0] += 1
    sid = suggestion_seq[0]

    embed = discord.Embed(
        title=f"💡 Siūlymas #{sid}",
        description=f">>> {text}",
        color=0xf1c40f,
        timestamp=discord.utils.utcnow()
    )
    embed.set_author(name=ctx.author.display_name, icon_url=ctx.author.display_avatar.url)
    embed.add_field(name="📊 Balsai", value="👍 `0` • 👎 `0`  [░░░░░░░░░░] 0%", inline=False)
    embed.add_field(name="📌 Būsena", value="⏳ Laukiama", inline=True)
    embed.set_footer(text=f"ID: {sid} • {FOOTER}")

    view = SuggestionView(sid)
    msg = await ch.send(embed=embed, view=view)
    suggestions[sid] = {
        "msg_id": msg.id, "ch_id": ch.id,
        "author_id": ctx.author.id, "text": text,
        "status": "pending", "up": set(), "down": set()
    }
    await ctx.send(f"✅ Siūlymas **#{sid}** pateiktas {ch.mention}!", delete_after=8)


@bot.command(name="approve")
async def cmd_approve(ctx, sid: int = None, *, reason: str = ""):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff.", delete_after=5)
    if sid is None or sid not in suggestions:
        return await ctx.send("❌ Naudojimas: `!approve ID [priežastis]`", delete_after=8)
    s = suggestions[sid]
    s["status"] = "approved"
    ch = ctx.guild.get_channel(s["ch_id"])
    if ch:
        try:
            msg = await ch.fetch_message(s["msg_id"])
            embed = msg.embeds[0]
            embed.color = SUCCESS_COLOR
            embed.set_field_at(1, name="📌 Būsena", value=f"✅ **Patvirtinta**{' — ' + reason if reason else ''}", inline=True)
            await msg.edit(embed=embed)
        except Exception:
            pass
    await ctx.send(f"✅ Siūlymas **#{sid}** patvirtintas.", delete_after=6)


@bot.command(name="deny")
async def cmd_deny(ctx, sid: int = None, *, reason: str = ""):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff.", delete_after=5)
    if sid is None or sid not in suggestions:
        return await ctx.send("❌ Naudojimas: `!deny ID [priežastis]`", delete_after=8)
    s = suggestions[sid]
    s["status"] = "denied"
    ch = ctx.guild.get_channel(s["ch_id"])
    if ch:
        try:
            msg = await ch.fetch_message(s["msg_id"])
            embed = msg.embeds[0]
            embed.color = DANGER_COLOR
            embed.set_field_at(1, name="📌 Būsena", value=f"❌ **Atmesta**{' — ' + reason if reason else ''}", inline=True)
            await msg.edit(embed=embed)
        except Exception:
            pass
    await ctx.send(f"❌ Siūlymas **#{sid}** atmestas.", delete_after=6)


# ==================================================
# ═══════════════════════════════════════════════════
#         ANNOUNCE / REMIND / TOP
# ═══════════════════════════════════════════════════
# ==================================================

@bot.command(name="announce", aliases=["skelbimas"])
async def cmd_announce(ctx, channel: discord.TextChannel = None, *, message: str = None):
    if not is_staff(ctx.author):
        return await ctx.send("❌ Tik staff.", delete_after=5)
    if not channel or not message:
        return await ctx.send("❌ Naudojimas: `!announce #kanalas Žinutė`", delete_after=8)
    embed = discord.Embed(
        title="📢 Pranešimas",
        description=message,
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_author(name=ctx.author.display_name, icon_url=ctx.author.display_avatar.url)
    embed.set_footer(text=f"LT MARKET • {FOOTER}")
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await channel.send(embed=embed)
    await ctx.send(f"✅ Pranešimas išsiųstas į {channel.mention}.", delete_after=5)


def _parse_duration(text: str):
    units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    try:
        unit = text[-1].lower()
        val  = int(text[:-1])
        return val * units.get(unit, 60)
    except Exception:
        return None


@bot.command(name="remind", aliases=["priminimas"])
async def cmd_remind(ctx, duration: str = None, *, reminder: str = None):
    if not duration or not reminder:
        return await ctx.send("❌ Naudojimas: `!remind 10m Peržiūrėk sandėlį`", delete_after=8)
    secs = _parse_duration(duration)
    if not secs or secs > 86400 * 7:
        return await ctx.send("❌ Neteisingas laikas. Pvz.: `30s`, `10m`, `2h`, `1d`", delete_after=8)
    await ctx.send(f"⏰ Priminsiu po **{duration}**!", delete_after=6)

    async def _remind_task():
        await asyncio.sleep(secs)
        try:
            embed = discord.Embed(
                title="⏰ Priminimas!",
                description=reminder,
                color=MAIN_COLOR,
                timestamp=discord.utils.utcnow()
            )
            embed.set_footer(text=FOOTER)
            await ctx.author.send(embed=embed)
        except Exception:
            try:
                await ctx.channel.send(f"⏰ {ctx.author.mention} — Priminimas: **{reminder}**")
            except Exception:
                pass

    asyncio.create_task(_remind_task())


@bot.command(name="top", aliases=["leaderboard", "aktyvumas"])
async def cmd_top(ctx):
    if not msg_count:
        return await ctx.send("📊 Dar nėra duomenų.", delete_after=6)
    sorted_members = sorted(msg_count.items(), key=lambda x: x[1], reverse=True)[:10]
    embed = discord.Embed(title="📊 Aktyviausi nariai", color=MAIN_COLOR, timestamp=discord.utils.utcnow())
    medals = ["🥇", "🥈", "🥉"]
    lines = []
    for i, (uid, count) in enumerate(sorted_members):
        member = ctx.guild.get_member(uid)
        name = member.display_name if member else f"ID:{uid}"
        medal = medals[i] if i < 3 else f"`{i+1}.`"
        lines.append(f"{medal} **{name}** — `{count}` žinučių")
    embed.description = "\n".join(lines)
    embed.set_footer(text=f"Nuo bot'o paleidimo • {FOOTER}")
    await ctx.send(embed=embed)


# ==================================================
# ═══════════════════════════════════════════════════
#         ŽINUČIŲ REDAGAVIMO / TRYNIMO LOG'AI
# ═══════════════════════════════════════════════════
# ==================================================

@bot.event
async def on_message_edit(before: discord.Message, after: discord.Message):
    if before.author.bot or before.guild is None:
        return
    if before.content == after.content:
        return
    if before.guild.id != GUILD_ID:
        return
    embed = discord.Embed(
        title="✏️ Žinutė redaguota",
        color=0x3498db,
        timestamp=discord.utils.utcnow()
    )
    embed.set_author(name=str(before.author), icon_url=before.author.display_avatar.url)
    embed.add_field(name="📋 Kanalas",    value=before.channel.mention,                             inline=True)
    embed.add_field(name="🔗 Nuoroda",    value=f"[Eiti]({after.jump_url})",                        inline=True)
    embed.add_field(name="📝 Prieš",      value=before.content[:1020] or "—",                       inline=False)
    embed.add_field(name="✅ Po",          value=after.content[:1020] or "—",                        inline=False)
    embed.set_footer(text=f"ID: {before.author.id} • {FOOTER}")
    await log_action(before.guild, None, None, 0x3498db, embed=embed)


@bot.event
async def on_message_delete(message: discord.Message):
    if message.author.bot or message.guild is None:
        return
    if message.guild.id != GUILD_ID:
        return
    embed = discord.Embed(
        title="🗑️ Žinutė ištrinta",
        color=DANGER_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_author(name=str(message.author), icon_url=message.author.display_avatar.url)
    embed.add_field(name="📋 Kanalas",  value=message.channel.mention,        inline=True)
    embed.add_field(name="📝 Turinys",  value=message.content[:1020] or "—",  inline=False)
    if message.attachments:
        embed.add_field(name="📎 Failai", value="\n".join(a.filename for a in message.attachments), inline=False)
    embed.set_footer(text=f"ID: {message.author.id} • {FOOTER}")
    await log_action(message.guild, None, None, DANGER_COLOR, embed=embed)


@bot.event
async def on_member_remove(member: discord.Member):
    if member.guild.id != GUILD_ID:
        return
    embed = discord.Embed(
        title="👋 Narys išėjo",
        description=f"**{member.mention}** (`{member}`) paliko serverį.",
        color=WARN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="📅 Prisijungė", value=f"<t:{int(member.joined_at.timestamp())}:R>" if member.joined_at else "—", inline=True)
    embed.add_field(name="👥 Liko narių", value=f"`{member.guild.member_count}`", inline=True)
    embed.set_footer(text=f"ID: {member.id} • {FOOTER}")
    await log_action(member.guild, None, None, WARN_COLOR, embed=embed)


# ==================================================
# ═══════════════════════════════════════════════════
#         ROTUOJANTIS BOT'O STATUSAS
# ═══════════════════════════════════════════════════
# ==================================================

@tasks.loop(minutes=3)
async def rotate_status():
    guild = bot.get_guild(GUILD_ID)
    idx   = rotate_status.current_loop % len(BOT_STATUSES)
    kind, text = BOT_STATUSES[idx]
    if "{count}" in text and guild:
        text = text.replace("{count}", str(guild.member_count))
    activity_map = {
        "watching":  discord.Activity(type=discord.ActivityType.watching,  name=text),
        "listening": discord.Activity(type=discord.ActivityType.listening, name=text),
        "playing":   discord.Game(name=text),
    }
    await bot.change_presence(activity=activity_map.get(kind, discord.Game(name=text)))


# ==================================================
# ═══════════════════════════════════════════════════
#         REACTION ROLES
# ═══════════════════════════════════════════════════
# ==================================================

@bot.command(name="reactionrole", aliases=["rr"])
@commands.has_permissions(manage_roles=True)
async def cmd_reactionrole(ctx, channel: discord.TextChannel = None, msg_id: int = None, emoji: str = None, role: discord.Role = None):
    if not channel or not msg_id or not emoji or not role:
        return await ctx.send(
            "❌ Naudojimas: `!reactionrole #kanalas ŽINUTĖS_ID EMOJI @rolė`\n"
            "💡 Žinutės ID: Dešiniu peles mygtuku ant žinutės → Kopijuoti ID (įjunkite Kūrėjo režimą Nustatymuose).",
            delete_after=15
        )
    try:
        target_msg = await channel.fetch_message(msg_id)
        await target_msg.add_reaction(emoji)
        reaction_roles.setdefault(target_msg.id, {})[emoji] = role.id
        save_data()
        embed = discord.Embed(
            title="✅ Reaction role nustatyta",
            description=(
                f"**Kanalas:** {channel.mention}\n"
                f"**Žinutė ID:** `{target_msg.id}`\n"
                f"**Emoji:** {emoji}\n"
                f"**Rolė:** {role.mention}\n\n"
                f"Nariai reaguodami su {emoji} gaus {role.mention} rolę."
            ),
            color=SUCCESS_COLOR,
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=FOOTER)
        await ctx.send(embed=embed)
    except discord.NotFound:
        await ctx.send("❌ Žinutė nerasta. Patikrinkite kanalą ir ID.", delete_after=8)
    except discord.HTTPException:
        await ctx.send("❌ Neteisingas emoji arba kita klaida.", delete_after=8)


@bot.command(name="reactionroleid", aliases=["rrid"])
@commands.has_permissions(manage_roles=True)
async def cmd_reactionrole_id(ctx, channel: discord.TextChannel = None, msg_id: int = None, emoji: str = None, role: discord.Role = None):
    if not channel or not msg_id or not emoji or not role:
        return await ctx.send("❌ Naudojimas: `!reactionroleid #kanalas ŽINUTĖS_ID EMOJI @rolė`", delete_after=10)
    try:
        target_msg = await channel.fetch_message(msg_id)
        await target_msg.add_reaction(emoji)
        reaction_roles.setdefault(target_msg.id, {})[emoji] = role.id
        save_data()
        await ctx.send(f"✅ Reaction role nustatyta — {emoji} → {role.mention}", delete_after=8)
    except discord.HTTPException:
        await ctx.send("❌ Neteisingas emoji, žinutė nerasta arba kita klaida.", delete_after=8)


@bot.command(name="removereactionrole", aliases=["rrremove"])
@commands.has_permissions(manage_roles=True)
async def cmd_removereactionrole(ctx, msg_id: int = None, emoji: str = None):
    if not msg_id or not emoji:
        return await ctx.send("❌ Naudojimas: `!removereactionrole ŽINUTĖS_ID EMOJI`", delete_after=8)
    if msg_id in reaction_roles and emoji in reaction_roles[msg_id]:
        del reaction_roles[msg_id][emoji]
        if not reaction_roles[msg_id]:
            del reaction_roles[msg_id]
        save_data()
        await ctx.send(f"✅ Reaction role {emoji} pašalinta.", delete_after=6)
    else:
        await ctx.send("❌ Toks reaction role nerastas.", delete_after=6)


@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    if payload.user_id == bot.user.id:
        return
    guild = bot.get_guild(payload.guild_id)
    if not guild:
        return

    msg_id  = payload.message_id
    emoji   = str(payload.emoji)
    member  = guild.get_member(payload.user_id)
    if not member or member.bot:
        return

    if msg_id in reaction_roles and emoji in reaction_roles[msg_id]:
        role = guild.get_role(reaction_roles[msg_id][emoji])
        if role:
            try:
                await member.add_roles(role, reason="Reaction role")
            except Exception:
                pass

    if STARBOARD_CHANNEL_ID and emoji == "⭐":
        channel = guild.get_channel(payload.channel_id)
        if channel and channel.id != STARBOARD_CHANNEL_ID:
            try:
                msg = await channel.fetch_message(msg_id)
                star_reaction = discord.utils.get(msg.reactions, emoji="⭐")
                star_count = star_reaction.count if star_reaction else 0

                if star_count >= STARBOARD_THRESHOLD and msg_id not in starboard_posted:
                    starboard_ch = guild.get_channel(STARBOARD_CHANNEL_ID)
                    if starboard_ch:
                        embed = discord.Embed(
                            description=msg.content or "*(žinutė be teksto)*",
                            color=0xf1c40f,
                            timestamp=msg.created_at
                        )
                        embed.set_author(name=msg.author.display_name, icon_url=msg.author.display_avatar.url)
                        embed.add_field(name="📌 Originalas", value=f"[Eiti]({msg.jump_url})", inline=True)
                        embed.add_field(name="📋 Kanalas",    value=msg.channel.mention,        inline=True)
                        if msg.attachments:
                            embed.set_image(url=msg.attachments[0].url)
                        embed.set_footer(text=f"⭐ {star_count} | {FOOTER}")
                        await starboard_ch.send(embed=embed)
                        starboard_posted.add(msg_id)
                        save_data()
            except Exception:
                pass


@bot.event
async def on_raw_reaction_remove(payload: discord.RawReactionActionEvent):
    if payload.user_id == bot.user.id:
        return
    guild = bot.get_guild(payload.guild_id)
    if not guild:
        return

    msg_id = payload.message_id
    emoji  = str(payload.emoji)
    member = guild.get_member(payload.user_id)
    if not member or member.bot:
        return

    if msg_id in reaction_roles and emoji in reaction_roles[msg_id]:
        role = guild.get_role(reaction_roles[msg_id][emoji])
        if role:
            try:
                await member.remove_roles(role, reason="Reaction role pašalinta")
            except Exception:
                pass


# ==================================================
# ═══════════════════════════════════════════════════
#         BOOST ROLĖ + PASVEIKINIMAS
# ═══════════════════════════════════════════════════
# ==================================================

@bot.event
async def on_member_update(before: discord.Member, after: discord.Member):
    if before.guild.id != GUILD_ID:
        return
    before_boosting = before.premium_since
    after_boosting  = after.premium_since

    if before_boosting is None and after_boosting is not None:
        if BOOST_ROLE_ID:
            boost_role = after.guild.get_role(BOOST_ROLE_ID)
            if boost_role and boost_role not in after.roles:
                try:
                    await after.add_roles(boost_role, reason="Serverio boost")
                except Exception:
                    pass

        if BOOST_CHANNEL_ID:
            ch = after.guild.get_channel(BOOST_CHANNEL_ID)
            if ch:
                embed = discord.Embed(
                    title="🚀 Ačiū už boost'ą!",
                    description=(
                        f"**{after.mention}** padidino serverį su **Nitro Boost**! 💜\n\n"
                        "Dėkojame už palaikymą — jūs gausite specialią rolę ir prieigą prie išskirtinių kanalų!"
                    ),
                    color=0xf47fff,
                    timestamp=discord.utils.utcnow()
                )
                embed.set_thumbnail(url=after.display_avatar.url)
                embed.set_footer(text=FOOTER)
                try:
                    await ch.send(embed=embed)
                except Exception:
                    pass


# ==================================================
# ═══════════════════════════════════════════════════
#         DMROLE + FINDTICKET
# ═══════════════════════════════════════════════════
# ==================================================

@bot.command(name="dmrole")
async def cmd_dmrole(ctx, role: discord.Role = None, *, message: str = None):
    if not ctx.author.guild_permissions.administrator and not is_staff(ctx.author):
        return await ctx.send("❌ Tik admin/staff gali naudoti šią komandą.", delete_after=5)
    if not role or not message:
        return await ctx.send("❌ Naudojimas: `!dmrole @rolė Žinutė`", delete_after=8)

    members_with_role = [m for m in role.members if not m.bot]
    if not members_with_role:
        return await ctx.send(f"⚠️ Rolėje {role.mention} nėra narių.", delete_after=6)

    status_msg = await ctx.send(f"📨 Siunčiama DM **{len(members_with_role)}** nariams...")
    sent = 0
    failed = 0

    embed = discord.Embed(
        title=f"📨 Žinutė iš {ctx.guild.name}",
        description=message,
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_author(name=ctx.author.display_name, icon_url=ctx.author.display_avatar.url)
    embed.set_footer(text=FOOTER)

    for member in members_with_role:
        try:
            await member.send(embed=embed)
            sent += 1
            await asyncio.sleep(0.5)
        except Exception:
            failed += 1

    result = discord.Embed(
        title="📨 DM išsiuntimas baigtas",
        description=(
            f"**Rolė:** {role.mention}\n"
            f"✅ **Išsiųsta:** `{sent}`\n"
            f"❌ **Nepavyko:** `{failed}`\n"
            f"**Iš viso narių:** `{len(members_with_role)}`"
        ),
        color=SUCCESS_COLOR if failed == 0 else WARN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    result.set_footer(text=FOOTER)
    await status_msg.edit(content=None, embed=result)


@bot.command(name="findticket", aliases=["userhistory"])
async def cmd_findticket(ctx, member: discord.Member = None):
    if not is_staff(ctx.author) and member != ctx.author:
        return await ctx.send("❌ Tik staff gali peržiūrėti kitų istoriją.", delete_after=5)
    target = member or ctx.author

    history = purchase_history.get(target.id, [])
    active_ticket_ch = user_tickets.get(target.id)

    embed = discord.Embed(
        title=f"🔍 Pirkimų istorija — {target.display_name}",
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=target.display_avatar.url)

    if active_ticket_ch:
        data = tickets.get(active_ticket_ch, {})
        status = data.get("status", "atidarytas")
        claimed = data.get("claimed_by") or "Niekieno"
        embed.add_field(
            name="🎫 Aktyvus ticket'as",
            value=f"<#{active_ticket_ch}> | Statusas: `{status}` | Apsiėmė: `{claimed}`",
            inline=False
        )
    else:
        embed.add_field(name="🎫 Aktyvus ticket'as", value="*Nėra aktyvaus ticket'o*", inline=False)

    if history:
        lines = []
        for h in reversed(history[-15:]):
            ts    = int(h.get("time", 0))
            oid   = h.get("order_id", "?")
            prod  = h.get("product", "?")
            price = h.get("price", 0.0)
            stat  = h.get("status", "nežinoma")
            stat_icon = "✅" if stat == "pristatyta" else "⏳"
            lines.append(f"`#{oid}` • **{prod}** • `{price:.2f} €` • {stat_icon} `{stat}` • <t:{ts}:R>")
        embed.add_field(
            name=f"📦 Pirkimų istorija ({len(history)} viso)",
            value="\n".join(lines),
            inline=False
        )
    else:
        embed.add_field(name="📦 Pirkimų istorija", value="*Nėra pirkimų*", inline=False)

    balance = balances.get(target.id, 0.0)
    warns   = len(warnings_db.get(target.id, []))
    bl      = "🚫 Taip" if target.id in blacklist else "✅ Ne"
    embed.add_field(name="💰 Balansas",   value=f"`{balance:.2f} €`", inline=True)
    embed.add_field(name="⚠️ Įspėjimai", value=f"`{warns}`",          inline=True)
    embed.add_field(name="🚫 Blacklist",  value=bl,                    inline=True)
    embed.set_footer(text=f"ID: {target.id} • {FOOTER}")
    await ctx.send(embed=embed)


# ==================================================
# ═══════════════════════════════════════════════════
#         KONFIGŪRACIJOS SISTEMA
# ═══════════════════════════════════════════════════
# ==================================================

CONFIG_KEYS = {
    "prefix":             {"type": "str",     "cfg_key": "prefix",              "desc": "Boto prefiksas (pvz. `!` arba `?`)"},
    "staffrole":          {"type": "role",    "cfg_key": "staff_role_id",        "desc": "Staff rolė"},
    "logchannel":         {"type": "channel", "cfg_key": "log_channel_id",       "desc": "Log kanalas"},
    "repchannel":         {"type": "channel", "cfg_key": "rep_channel_id",       "desc": "Rep/atsiliepimų kanalas"},
    "helpchannel":        {"type": "channel", "cfg_key": "help_channel_id",      "desc": "AI/help kanalas"},
    "welcomechannel":     {"type": "channel", "cfg_key": "welcome_channel_id",   "desc": "Pasisveikinimų kanalas"},
    "suggestionchannel":  {"type": "channel", "cfg_key": "suggestion_channel_id","desc": "Siūlymų kanalas"},
    "starboardchannel":   {"type": "channel", "cfg_key": "starboard_channel_id", "desc": "Starboard kanalas"},
    "statschannel":       {"type": "channel", "cfg_key": "stats_channel_id",     "desc": "Statistikos kanalas"},
    "levelupchannel":     {"type": "channel", "cfg_key": "level_up_channel_id",  "desc": "Lygio kėlimo pranešimų kanalas"},
    "boostchannel":       {"type": "channel", "cfg_key": "boost_channel_id",     "desc": "Boost pasveikinimo kanalas"},
    "boostrole":          {"type": "role",    "cfg_key": "boost_role_id",        "desc": "Boost rolė"},
    "viprole":            {"type": "role",    "cfg_key": "vip_role_id",          "desc": "VIP rolė"},
    "memberrole":         {"type": "role",    "cfg_key": "member_role_id",       "desc": "Narių rolė"},
    "ticketcategory":     {"type": "category","cfg_key": "ticket_category_id",   "desc": "Ticket'ų Discord kategorija"},
    "paypal":             {"type": "str",     "cfg_key": "paypal_email",         "desc": "PayPal el. paštas"},
    "iban":               {"type": "str",     "cfg_key": "bank_iban",            "desc": "Banko IBAN"},
    "ltc":                {"type": "str",     "cfg_key": "ltc_address",          "desc": "LTC kriptovaliutos adresas"},
    "sol":                {"type": "str",     "cfg_key": "sol_address",          "desc": "SOL kriptovaliutos adresas"},
    "buyprice":           {"type": "float",   "cfg_key": "buy_price",            "desc": "Produkto kaina (€)"},
    "ticketlimit":        {"type": "int",     "cfg_key": "ticket_daily_limit",   "desc": "Max ticket'ų per dieną vienam nariui"},
    "vippurchases":       {"type": "int",     "cfg_key": "vip_purchase_threshold","desc": "Pirkimų skaičius VIP gauti"},
    "starboardmin":       {"type": "int",     "cfg_key": "starboard_threshold",  "desc": "Min. ⭐ kiekis patekti į starboard"},
}


def _fmt_cfg_value(key_info: dict, val) -> str:
    t = key_info["type"]
    if val is None:
        return "`nenustatyta`"
    if t == "role":
        return f"<@&{val}>"
    if t in ("channel", "category"):
        return f"<#{val}>"
    if t == "float":
        return f"`{float(val):.2f} €`"
    return f"`{val}`"


@bot.command(name="config", aliases=["settings", "nustatymai"])
async def cmd_config(ctx):
    if not ctx.author.guild_permissions.administrator and not is_staff(ctx.author):
        return await ctx.send("❌ Tik admin/staff gali peržiūrėti konfigūraciją.", delete_after=5)
    c = bot_config
    prefix_v   = c.get("prefix", "!")
    lines_main = [
        f"🔤 **Prefiksas:** `{prefix_v}`",
        f"👮 **Staff rolė:** {_fmt_cfg_value(CONFIG_KEYS['staffrole'], c.get('staff_role_id'))}",
        f"📋 **Log kanalas:** {_fmt_cfg_value(CONFIG_KEYS['logchannel'], c.get('log_channel_id'))}",
        f"⭐ **Rep kanalas:** {_fmt_cfg_value(CONFIG_KEYS['repchannel'], c.get('rep_channel_id'))}",
        f"🆘 **Help kanalas:** {_fmt_cfg_value(CONFIG_KEYS['helpchannel'], c.get('help_channel_id'))}",
        f"👋 **Welcome kanalas:** {_fmt_cfg_value(CONFIG_KEYS['welcomechannel'], c.get('welcome_channel_id'))}",
        f"💡 **Siūlymų kanalas:** {_fmt_cfg_value(CONFIG_KEYS['suggestionchannel'], c.get('suggestion_channel_id'))}",
        f"⭐ **Starboard kanalas:** {_fmt_cfg_value(CONFIG_KEYS['starboardchannel'], c.get('starboard_channel_id'))}",
        f"📊 **Statistikos kanalas:** {_fmt_cfg_value(CONFIG_KEYS['statschannel'], c.get('stats_channel_id'))}",
        f"🎊 **Lygio kėlimo kanalas:** {_fmt_cfg_value(CONFIG_KEYS['levelupchannel'], c.get('level_up_channel_id'))}",
        f"🚀 **Boost kanalas:** {_fmt_cfg_value(CONFIG_KEYS['boostchannel'], c.get('boost_channel_id'))}",
    ]
    lines_roles = [
        f"💎 **VIP rolė:** {_fmt_cfg_value(CONFIG_KEYS['viprole'], c.get('vip_role_id'))}",
        f"👥 **Narių rolė:** {_fmt_cfg_value(CONFIG_KEYS['memberrole'], c.get('member_role_id'))}",
        f"🚀 **Boost rolė:** {_fmt_cfg_value(CONFIG_KEYS['boostrole'], c.get('boost_role_id'))}",
    ]
    lines_market = [
        f"💙 **PayPal:** `{c.get('paypal_email', PAYPAL_EMAIL)}`",
        f"🏦 **IBAN:** `{c.get('bank_iban', BANK_IBAN)}`",
        f"🪙 **LTC:** `{c.get('ltc_address', LTC_ADDRESS)}`",
        f"🟣 **SOL:** `{c.get('sol_address', SOL_ADDRESS)}`",
        f"💰 **Kaina:** `{float(c.get('buy_price', BUY_PRICE)):.2f} €`",
        f"🎫 **Ticket limitas:** `{c.get('ticket_daily_limit', TICKET_DAILY_LIMIT)}`/dieną",
        f"💎 **VIP po:** `{c.get('vip_purchase_threshold', VIP_PURCHASE_THRESHOLD)}` pirkimų",
        f"⭐ **Starboard min.:** `{c.get('starboard_threshold', STARBOARD_THRESHOLD)}` ⭐",
    ]
    embed = discord.Embed(
        title="⚙️ LT MARKET — Konfigūracija",
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.add_field(name="📡 Kanalai", value="\n".join(lines_main), inline=False)
    embed.add_field(name="🎭 Rolės", value="\n".join(lines_roles), inline=True)
    embed.add_field(name="🛒 Marketplace", value="\n".join(lines_market), inline=True)
    embed.set_footer(text=f"Naudokite `{prefix_v}set <nustatymas> <reikšmė>` keisti • {FOOTER}")
    await ctx.send(embed=embed)


@bot.command(name="set", aliases=["setconfig"])
async def cmd_set(ctx, key: str = None, *, value: str = None):
    if not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ Tik administratoriai gali keisti konfigūraciją.", delete_after=5)
    prefix = bot_config.get("prefix", "!")
    if not key:
        keys_list = "\n".join(f"`{k}` — {v['desc']}" for k, v in CONFIG_KEYS.items())
        embed = discord.Embed(
            title="⚙️ Galimi nustatymai",
            description=f"Naudojimas: `{prefix}set <nustatymas> <reikšmė>`\n\n{keys_list}",
            color=MAIN_COLOR,
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=FOOTER)
        return await ctx.send(embed=embed)
    key = key.lower()
    if key not in CONFIG_KEYS:
        return await ctx.send(f"❌ Nežinomas nustatymas `{key}`. Rašykite `{prefix}set` sąrašui.", delete_after=8)
    if not value:
        return await ctx.send(f"❌ Nurodykite reikšmę: `{prefix}set {key} <reikšmė>`", delete_after=8)
    info = CONFIG_KEYS[key]
    t = info["type"]
    parsed = None
    try:
        if t == "role":
            if ctx.message.role_mentions:
                parsed = ctx.message.role_mentions[0].id
            else:
                parsed = int(value.strip().lstrip("<@&>").rstrip(">"))
        elif t in ("channel", "category"):
            if ctx.message.channel_mentions:
                parsed = ctx.message.channel_mentions[0].id
            else:
                parsed = int(value.strip().lstrip("<#>").rstrip(">"))
        elif t == "int":
            parsed = int(value.strip())
        elif t == "float":
            parsed = float(value.strip().replace(",", "."))
        else:
            parsed = value.strip()
    except (ValueError, IndexError):
        return await ctx.send(f"❌ Neteisingas formatas `{value}` nustatymui `{key}`.", delete_after=8)
    bot_config[info["cfg_key"]] = parsed
    apply_config()
    save_data()
    embed = discord.Embed(
        title="✅ Nustatymas išsaugotas",
        description=f"**{key}** → {_fmt_cfg_value(info, parsed)}",
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command(name="setup")
@commands.has_permissions(administrator=True)
async def cmd_setup(ctx):
    prefix = bot_config.get("prefix", "!")

    def chk(m):
        return m.author == ctx.author and m.channel == ctx.channel

    steps = [
        ("staff_role_id",       "role",    "👮 **Staff rolė**\nPaminėkite @Staff rolę arba įveskite jos ID:"),
        ("log_channel_id",      "channel", "📋 **Log kanalas**\nPaminėkite #kanalą arba įveskite jo ID:"),
        ("rep_channel_id",      "channel", "⭐ **Rep kanalas**\nPaminėkite #kanalą arba įveskite jo ID:"),
        ("help_channel_id",     "channel", "🆘 **Help/AI kanalas**\nPaminėkite #kanalą arba įveskite jo ID:"),
        ("welcome_channel_id",  "channel", "👋 **Welcome kanalas**\nPaminėkite #kanalą arba įveskite jo ID:"),
        ("paypal_email",        "str",     "💙 **PayPal el. paštas**\nĮveskite PayPal el. paštą:"),
        ("bank_iban",           "str",     "🏦 **Banko IBAN**\nĮveskite IBAN numerį:"),
        ("buy_price",           "float",   "💰 **Produkto kaina (€)**\nĮveskite kainą, pvz. `5.00`:"),
        ("prefix",              "str",     f"🔤 **Prefiksas**\nĮveskite prefiksą (pvz. `!` arba `?`). Dabartinis: `{prefix}`"),
    ]

    start_embed = discord.Embed(
        title="⚙️ LT MARKET — Konfigūracijos Vedlys",
        description=(
            "Atsakykite į klausimus, kad sukonfigūruotumėte botą.\n\n"
            "📌 Rašykite **`skip`** žingsnį praleisti.\n"
            "❌ Rašykite **`cancel`** nutraukti vedlį.\n"
            "⏰ Kiekvienas klausimas laukia **60 sekundžių**."
        ),
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    start_embed.set_footer(text=FOOTER)
    await ctx.send(embed=start_embed)
    await asyncio.sleep(1)

    for cfg_key, t, prompt in steps:
        p_embed = discord.Embed(description=f"**{prompt}**", color=MAIN_COLOR, timestamp=discord.utils.utcnow())
        p_embed.set_footer(text="skip — praleisti  •  cancel — nutraukti")
        await ctx.send(embed=p_embed)
        try:
            reply = await bot.wait_for("message", check=chk, timeout=60)
        except asyncio.TimeoutError:
            return await ctx.send("⏰ Vedlys baigė darbą (60s timeout).")
        text = reply.content.strip()
        if text.lower() == "cancel":
            return await ctx.send("❌ Konfigūracija nutraukta.")
        if text.lower() == "skip":
            await ctx.send("⏭️ Praleista.", delete_after=3)
            continue
        parsed = None
        try:
            if t == "role":
                parsed = reply.role_mentions[0].id if reply.role_mentions else int(text.strip("<@&>"))
            elif t == "channel":
                parsed = reply.channel_mentions[0].id if reply.channel_mentions else int(text.strip("<#>"))
            elif t == "float":
                parsed = float(text.replace(",", "."))
            else:
                parsed = text
        except Exception:
            await ctx.send("⚠️ Neteisingas formatas — praleista.", delete_after=5)
            continue
        if parsed is not None:
            bot_config[cfg_key] = parsed

    apply_config()
    save_data()
    done_embed = discord.Embed(
        title="✅ Konfigūracija išsaugota!",
        description=(
            "Visi nustatymai sėkmingai pritaikyti.\n\n"
            f"📋 Naudokite `{bot_config.get('prefix','!')}config` peržiūrėti visus nustatymus."
        ),
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    done_embed.set_footer(text=FOOTER)
    await ctx.send(embed=done_embed)


@bot.command(name="addcategory")
async def cmd_addcategory(ctx, name: str = None, emoji: str = "📦"):
    if not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ Tik administratoriai gali valdyti kategorijas.", delete_after=5)
    if not name:
        return await ctx.send("❌ Naudojimas: `!addcategory <pavadinimas> [emoji]`", delete_after=8)
    label = name.capitalize()
    key   = name.lower()
    if label in CATEGORY_MAP:
        return await ctx.send(f"⚠️ Kategorija `{label}` jau egzistuoja.", delete_after=6)
    CATEGORY_MAP[label] = key
    if key not in products:
        products[key] = []
    saved_cats = bot_config.get("custom_categories", {})
    saved_cats[label] = {"key": key, "emoji": emoji}
    bot_config["custom_categories"] = saved_cats
    save_data()
    embed = discord.Embed(
        title="✅ Kategorija pridėta",
        description=f"{emoji} **{label}** (`{key}`) sėkmingai pridėta į ticket meniu.",
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command(name="removecategory")
async def cmd_removecategory(ctx, *, name: str = None):
    if not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ Tik administratoriai gali valdyti kategorijas.", delete_after=5)
    if not name:
        return await ctx.send("❌ Naudojimas: `!removecategory <pavadinimas>`", delete_after=8)
    label = name.capitalize()
    if label not in CATEGORY_MAP:
        return await ctx.send(f"❌ Kategorija `{label}` nerasta.", delete_after=6)
    del CATEGORY_MAP[label]
    saved_cats = bot_config.get("custom_categories", {})
    saved_cats.pop(label, None)
    bot_config["custom_categories"] = saved_cats
    save_data()
    await ctx.send(f"✅ Kategorija **{label}** pašalinta.", delete_after=8)


@bot.command(name="setpayment")
async def cmd_setpayment(ctx, method: str = None, *, value: str = None):
    if not ctx.author.guild_permissions.administrator and not is_staff(ctx.author):
        return await ctx.send("❌ Tik admin/staff gali keisti mokėjimo duomenis.", delete_after=5)
    methods = {"paypal": "paypal_email", "iban": "bank_iban", "ltc": "ltc_address", "sol": "sol_address", "recipient": "bank_recipient"}
    if not method or method.lower() not in methods or not value:
        lines = "\n".join(f"`!setpayment {k} <reikšmė>` — {v}" for k, v in {
            "paypal": "PayPal el. paštas", "iban": "Banko IBAN", "ltc": "LTC adresas",
            "sol": "SOL adresas", "recipient": "Gavėjo vardas"
        }.items())
        return await ctx.send(f"❌ Naudojimas:\n{lines}", delete_after=12)
    cfg_key = methods[method.lower()]
    bot_config[cfg_key] = value.strip()
    apply_config()
    save_data()
    await ctx.send(f"✅ **{method.upper()}** atnaujintas: `{value.strip()}`", delete_after=8)


@bot.command(name="setbadword")
async def cmd_setbadword(ctx, action: str = None, *, word: str = None):
    if not ctx.author.guild_permissions.administrator and not is_staff(ctx.author):
        return await ctx.send("❌ Tik admin/staff gali valdyti draudžiamus žodžius.", delete_after=5)
    global BAD_WORDS
    if action == "add" and word:
        w = word.lower().strip()
        if w not in BAD_WORDS:
            BAD_WORDS.append(w)
            bot_config["bad_words"] = BAD_WORDS
            save_data()
        await ctx.send(f"✅ Draudžiamas žodis `{w}` pridėtas.", delete_after=6)
    elif action == "remove" and word:
        w = word.lower().strip()
        if w in BAD_WORDS:
            BAD_WORDS.remove(w)
            bot_config["bad_words"] = BAD_WORDS
            save_data()
            await ctx.send(f"✅ Žodis `{w}` pašalintas.", delete_after=6)
        else:
            await ctx.send(f"⚠️ Žodis `{w}` nebuvo sąraše.", delete_after=6)
    elif action == "list":
        words = "`, `".join(BAD_WORDS) if BAD_WORDS else "—"
        await ctx.send(f"🚫 **Draudžiami žodžiai:** `{words}`", delete_after=15)
    else:
        await ctx.send("❌ Naudojimas: `!setbadword add/remove/list <žodis>`", delete_after=8)


@bot.command(name="setautoresponse")
async def cmd_setautoresponse(ctx, action: str = None, keyword: str = None, *, response: str = None):
    if not ctx.author.guild_permissions.administrator and not is_staff(ctx.author):
        return await ctx.send("❌ Tik admin/staff gali valdyti auto-atsakymus.", delete_after=5)
    global AUTO_RESPONSES
    if action == "add" and keyword and response:
        AUTO_RESPONSES[keyword.lower()] = response
        bot_config["auto_responses"] = dict(AUTO_RESPONSES)
        save_data()
        await ctx.send(f"✅ Auto-atsakymas `{keyword.lower()}` pridėtas.", delete_after=6)
    elif action == "remove" and keyword:
        k = keyword.lower()
        if k in AUTO_RESPONSES:
            del AUTO_RESPONSES[k]
            bot_config["auto_responses"] = dict(AUTO_RESPONSES)
            save_data()
            await ctx.send(f"✅ Auto-atsakymas `{k}` pašalintas.", delete_after=6)
        else:
            await ctx.send(f"⚠️ Auto-atsakymas `{k}` nerastas.", delete_after=6)
    elif action == "list":
        if AUTO_RESPONSES:
            lines = "\n".join(f"• `{k}` → {v}" for k, v in list(AUTO_RESPONSES.items())[:15])
        else:
            lines = "— Nėra auto-atsakymų"
        embed = discord.Embed(title="🤖 Auto-atsakymai", description=lines, color=MAIN_COLOR, timestamp=discord.utils.utcnow())
        embed.set_footer(text=FOOTER)
        await ctx.send(embed=embed, delete_after=20)
    else:
        await ctx.send("❌ Naudojimas: `!setautoresponse add/remove/list <raktažodis> [atsakymas]`", delete_after=10)


@bot.command(name="setprefix")
async def cmd_setprefix(ctx, new_prefix: str = None):
    if not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ Tik administratoriai gali keisti prefiksą.", delete_after=5)
    pfx = bot_config.get("prefix", "!")
    if not new_prefix:
        return await ctx.send(f"❌ Naudojimas: `{pfx}setprefix <simbolis>` (pvz. `{pfx}setprefix ?`)", delete_after=8)
    if len(new_prefix) > 3:
        return await ctx.send("❌ Prefiksas negali būti ilgesnis nei 3 simboliai.", delete_after=6)
    bot_config["prefix"] = new_prefix
    save_data()
    embed = discord.Embed(
        title="✅ Prefiksas pakeistas",
        description=f"Naujas prefiksas: **`{new_prefix}`**\nPavyzdys: `{new_prefix}help`",
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command(name="badwords")
async def cmd_badwords(ctx):
    if not ctx.author.guild_permissions.administrator and not is_staff(ctx.author):
        return await ctx.send("❌ Tik admin/staff gali peržiūrėti draudžiamų žodžių sąrašą.", delete_after=5)
    words = BAD_WORDS
    if words:
        desc = "`, `".join(words)
        desc = f"`{desc}`"
    else:
        desc = "— Sąrašas tuščias"
    embed = discord.Embed(
        title=f"🚫 Draudžiami žodžiai ({len(words)} vnt.)",
        description=desc,
        color=WARN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    pfx2 = bot_config.get("prefix", "!")
    embed.set_footer(text=f"Valdymas: {pfx2}setbadword add/remove <žodis> • {FOOTER}")
    await ctx.send(embed=embed, delete_after=20)


@bot.command(name="autoresponses")
async def cmd_autoresponses(ctx):
    if not ctx.author.guild_permissions.administrator and not is_staff(ctx.author):
        return await ctx.send("❌ Tik admin/staff gali peržiūrėti auto-atsakymus.", delete_after=5)
    if AUTO_RESPONSES:
        lines = "\n".join(f"• `{k}` → {v[:80]}" for k, v in list(AUTO_RESPONSES.items())[:20])
    else:
        lines = "— Nėra auto-atsakymų"
    embed = discord.Embed(
        title=f"🤖 Auto-atsakymai ({len(AUTO_RESPONSES)} vnt.)",
        description=lines,
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    pfx3 = bot_config.get("prefix", "!")
    embed.set_footer(text=f"Valdymas: {pfx3}setautoresponse add/remove <raktažodis> • {FOOTER}")
    await ctx.send(embed=embed, delete_after=25)


@bot.command(name="setlevelrole")
async def cmd_setlevelrole(ctx, level: int = None, role: discord.Role = None):
    if not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ Tik administratoriai gali nustatyti lygio roles.", delete_after=5)
    if not level or not role:
        return await ctx.send("❌ Naudojimas: `!setlevelrole <lygis> @Rolė`", delete_after=8)
    lr = bot_config.get("level_roles", {})
    lr[str(level)] = role.id
    bot_config["level_roles"] = lr
    save_data()
    await ctx.send(f"✅ Lygis **{level}** → {role.mention} nustatyta!", delete_after=8)


@bot.command(name="levelroles")
async def cmd_levelroles(ctx):
    lr = bot_config.get("level_roles", {})
    if not lr:
        return await ctx.send("ℹ️ Lygio rolės nenustatytos. Naudokite `!setlevelrole <lygis> @Rolė`.", delete_after=10)
    lines = []
    for lvl, rid in sorted(lr.items(), key=lambda x: int(x[0])):
        role = ctx.guild.get_role(int(rid))
        lines.append(f"**Lygis {lvl}** → {role.mention if role else f'`{rid}` (nerasta)'}")
    embed = discord.Embed(title="🎭 Lygio Rolės", description="\n".join(lines), color=MAIN_COLOR, timestamp=discord.utils.utcnow())
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


# ==================================================
# ═══════════════════════════════════════════════════
#         XP / LYGIŲ SISTEMA
# ═══════════════════════════════════════════════════
# ==================================================

@bot.command(name="rank", aliases=["lygis", "xp"])
async def cmd_rank(ctx, member: discord.Member = None):
    target = member or ctx.author
    ud     = xp_data.get(target.id, {"xp": 0, "level": 0})
    xp_now = ud.get("xp", 0)
    lv_now = ud.get("level", 0)
    xp_cur = xp_needed_for_level(lv_now)
    xp_nxt = xp_needed_for_level(lv_now + 1)
    xp_seg = xp_now - xp_cur
    xp_need = xp_nxt - xp_cur
    pct     = int((xp_seg / xp_need * 10)) if xp_need > 0 else 10
    bar     = "🟦" * pct + "⬛" * (10 - pct)

    sorted_users = sorted(xp_data.items(), key=lambda x: x[1].get("xp", 0), reverse=True)
    rank_pos = next((i + 1 for i, (uid, _) in enumerate(sorted_users) if uid == target.id), "—")

    embed = discord.Embed(
        title=f"📊 {target.display_name} — XP Rangas",
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.add_field(name="🏅 Lygis",    value=f"**{lv_now}**",           inline=True)
    embed.add_field(name="✨ XP",        value=f"`{xp_now:,}`",           inline=True)
    embed.add_field(name="📈 Pozicija", value=f"**#{rank_pos}**",         inline=True)
    embed.add_field(
        name=f"Progresas → Lygis {lv_now + 1}",
        value=f"{bar} `{xp_seg}/{xp_need}` XP",
        inline=False
    )
    embed.set_footer(text=f"{FOOTER} • XP gaunamas už žinutes (1/min)")
    await ctx.send(embed=embed)


@bot.command(name="toplevel", aliases=["xptop", "lvtop"])
async def cmd_toplevel(ctx):
    if not xp_data:
        return await ctx.send("ℹ️ Dar niekas nesurinko XP.", delete_after=8)
    top = sorted(xp_data.items(), key=lambda x: x[1].get("xp", 0), reverse=True)[:10]
    medals = ["🥇", "🥈", "🥉"] + ["🏅"] * 7
    lines = []
    for i, (uid, ud) in enumerate(top):
        member = ctx.guild.get_member(uid)
        name   = member.display_name if member else f"<@{uid}>"
        lv     = ud.get("level", 0)
        xp     = ud.get("xp", 0)
        lines.append(f"{medals[i]} **{name}** — Lygis `{lv}` · `{xp:,}` XP")
    embed = discord.Embed(
        title="🏆 XP Lyderių Lenta",
        description="\n".join(lines),
        color=MAIN_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


# ==================================================
# ═══════════════════════════════════════════════════
#         EKONOMIKOS ŽAIDIMAI
# ═══════════════════════════════════════════════════
# ==================================================

DAILY_BASE    = 0.25
DAILY_STREAK  = 0.05
DAILY_SECONDS = 86400

WORK_PHRASES = [
    "Išvažiavote pristatyti paketų ir uždirbote",
    "Parduodavote lemonadą gatvėje ir susirinkote",
    "Sutvarkysite draugo kompiuterį ir gavote",
    "Pardavėte senas knygas ir gavote",
    "Atlikote freelance darbą ir gavote",
    "Laimėjote mini konkursą ir gavote",
    "Radote grynųjų gatvėje (kiek nepatogu)",
    "Išnuomojote savo kambariuką ir gavote",
    "Parašėte blogą ir gavote reklamos pelno",
    "Nutaisėte kaimynų vandens vamzdį ir gavote",
]

SLOT_SYMBOLS = ["🍒", "🍋", "🍊", "🍇", "⭐", "💎"]
SLOT_WEIGHTS = [35,   25,   20,   12,   6,    2]


def _spin_slots():
    return random.choices(SLOT_SYMBOLS, weights=SLOT_WEIGHTS, k=3)


def _slots_multiplier(reels: list) -> float:
    if reels[0] == reels[1] == reels[2]:
        m = {"💎": 10.0, "⭐": 7.0, "🍇": 5.0, "🍊": 4.0, "🍋": 3.0, "🍒": 2.0}
        return m.get(reels[0], 2.0)
    if reels[0] == reels[1] or reels[1] == reels[2] or reels[0] == reels[2]:
        return 1.5
    if "💎" in reels:
        return 1.2
    return 0.0


@bot.command(name="daily", aliases=["dieninis"])
async def cmd_daily(ctx):
    uid  = ctx.author.id
    now  = time.time()
    info = daily_claims.get(uid, {"last_claim": 0, "streak": 0})
    last = info["last_claim"]
    elapsed = now - last

    if elapsed < DAILY_SECONDS:
        remaining = int(DAILY_SECONDS - elapsed)
        h, rem = divmod(remaining, 3600)
        m_   = rem // 60
        return await ctx.send(
            f"⏳ {ctx.author.mention} Jau pasiėmėte dieniną premiją!\n"
            f"🕐 Kita premija po: **{h}h {m_}min**",
            delete_after=10
        )

    if elapsed < DAILY_SECONDS * 2:
        streak = info["streak"] + 1
    else:
        streak = 1

    reward = round(DAILY_BASE + DAILY_STREAK * min(streak - 1, 6), 2)
    balances[uid] = round(balances.get(uid, 0.0) + reward, 2)
    daily_claims[uid] = {"last_claim": now, "streak": streak}
    save_data()

    streak_bar = "🔥" * min(streak, 7) + "⬜" * max(0, 7 - streak)
    bonus_note = f" (streak x{min(streak,7)} 🔥)" if streak > 1 else ""
    embed = discord.Embed(
        title="🎁 Dieninė Premija!",
        description=(
            f"{ctx.author.mention} gavo **+{reward:.2f} €**{bonus_note}!\n\n"
            f"🔥 **Serija:** `{streak}` diena (-os)\n"
            f"{streak_bar}\n\n"
            f"💰 **Balansas:** `{balances[uid]:.2f} €`"
        ),
        color=discord.Color.gold(),
        timestamp=discord.utils.utcnow()
    )
    if streak >= 7:
        embed.add_field(name="🏆 Maksimali serija!", value="Sveikiname — jūs kiekviena diena prisijungiate!", inline=False)
    embed.set_thumbnail(url=ctx.author.display_avatar.url)
    embed.set_footer(text=f"Kita premija po 24h • {FOOTER}")
    await ctx.send(embed=embed)


@bot.command(name="coinflip", aliases=["cf", "moneta"])
async def cmd_coinflip(ctx, amount: str = None):
    uid = ctx.author.id
    bal = balances.get(uid, 0.0)
    if not amount:
        return await ctx.send(f"❌ Naudojimas: `!coinflip <suma>` (pvz. `!coinflip 0.50`)", delete_after=8)
    try:
        bet = float(amount.replace(",", "."))
    except ValueError:
        return await ctx.send("❌ Įveskite teisingą sumą.", delete_after=6)
    if bet < 0.10:
        return await ctx.send("❌ Minimali statymų suma: `0.10 €`", delete_after=6)
    if bet > 10.00:
        return await ctx.send("❌ Maksimali statymų suma: `10.00 €`", delete_after=6)
    if bal < bet:
        return await ctx.send(f"❌ Nepakankamas balansas (`{bal:.2f} €`). Reikia: `{bet:.2f} €`", delete_after=8)

    win  = random.random() < 0.5
    side = random.choice(["🪙 Galva", "🔵 Uodega"])
    if win:
        balances[uid] = round(bal + bet, 2)
        color = SUCCESS_COLOR
        result_txt = f"✅ **Laimėjote!** +`{bet:.2f} €`"
    else:
        balances[uid] = round(bal - bet, 2)
        color = DANGER_COLOR
        result_txt = f"❌ **Pralaimėjote!** -`{bet:.2f} €`"
    save_data()
    embed = discord.Embed(
        title=f"🪙 Monetų Metimas — {side}",
        description=(
            f"{result_txt}\n\n"
            f"**Statymas:** `{bet:.2f} €`\n"
            f"**Balansas:** `{balances[uid]:.2f} €`"
        ),
        color=color,
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=ctx.author.display_avatar.url)
    embed.set_footer(text=f"50/50 šansas • {FOOTER}")
    await ctx.send(embed=embed)


@bot.command(name="slots", aliases=["slot", "automatai"])
async def cmd_slots(ctx, amount: str = None):
    uid = ctx.author.id
    bal = balances.get(uid, 0.0)
    if not amount:
        return await ctx.send("❌ Naudojimas: `!slots <suma>` (pvz. `!slots 0.50`)", delete_after=8)
    try:
        bet = float(amount.replace(",", "."))
    except ValueError:
        return await ctx.send("❌ Įveskite teisingą sumą.", delete_after=6)
    if bet < 0.10:
        return await ctx.send("❌ Minimali statymų suma: `0.10 €`", delete_after=6)
    if bet > 10.00:
        return await ctx.send("❌ Maksimali statymų suma: `10.00 €`", delete_after=6)
    if bal < bet:
        return await ctx.send(f"❌ Nepakankamas balansas (`{bal:.2f} €`). Reikia: `{bet:.2f} €`", delete_after=8)

    reels = _spin_slots()
    mult  = _slots_multiplier(reels)
    gain  = round(bet * mult, 2)
    net   = round(gain - bet, 2)
    balances[uid] = round(bal + net, 2)
    save_data()

    display = "  |  ".join(reels)
    if mult >= 7:
        title = "🎰 JACKPOT!! 💎"
        color = discord.Color.gold()
    elif mult >= 2:
        title = "🎰 Laimėjote!"
        color = SUCCESS_COLOR
    elif mult > 0:
        title = "🎰 Mažas laimėjimas"
        color = MAIN_COLOR
    else:
        title = "🎰 Pralaimėjote"
        color = DANGER_COLOR

    result_txt = (
        f"**+{gain:.2f} €** (x{mult})" if mult > 0 else f"**-{bet:.2f} €**"
    )
    embed = discord.Embed(
        title=title,
        description=(
            f"╔══════════════╗\n"
            f"║  {display}  ║\n"
            f"╚══════════════╝\n\n"
            f"{result_txt}\n"
            f"**Statymas:** `{bet:.2f} €`\n"
            f"**Balansas:** `{balances[uid]:.2f} €`"
        ),
        color=color,
        timestamp=discord.utils.utcnow()
    )
    if mult == 0:
        embed.add_field(name="💡 Prizai", value="2x vienodi · 1.5x du vienodi · 1.2x 💎 bet kur · Jackpot 💎💎💎 = 10x", inline=False)
    embed.set_footer(text=FOOTER)
    await ctx.send(embed=embed)


@bot.command(name="work", aliases=["dirbti"])
async def cmd_work(ctx):
    uid = ctx.author.id
    now = time.time()
    last_w = work_cooldowns.get(uid, 0)
    cooldown_secs = 3600
    if now - last_w < cooldown_secs:
        remaining = int(cooldown_secs - (now - last_w))
        m_, s_ = divmod(remaining, 60)
        return await ctx.send(
            f"⏳ {ctx.author.mention} Jūs jau dirbote! Poilsis: **{m_}min {s_}s**",
            delete_after=8
        )
    reward = round(random.uniform(0.05, 0.30), 2)
    balances[uid] = round(balances.get(uid, 0.0) + reward, 2)
    work_cooldowns[uid] = now
    phrase = random.choice(WORK_PHRASES)
    embed = discord.Embed(
        title="💼 Darbas atliktas!",
        description=(
            f"{phrase} **+{reward:.2f} €**!\n\n"
            f"💰 **Balansas:** `{balances[uid]:.2f} €`"
        ),
        color=SUCCESS_COLOR,
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=ctx.author.display_avatar.url)
    embed.set_footer(text=f"Kitas darbas po 1h • {FOOTER}")
    await ctx.send(embed=embed)
    save_data()


@bot.command(name="rob", aliases=["vogti"])
async def cmd_rob(ctx, target: discord.Member = None):
    uid = ctx.author.id
    now = time.time()
    if not target or target.bot or target == ctx.author:
        return await ctx.send("❌ Naudojimas: `!rob @narys`", delete_after=6)
    last_r = rob_cooldowns.get(uid, 0)
    cooldown_secs = 1800
    if now - last_r < cooldown_secs:
        remaining = int(cooldown_secs - (now - last_r))
        m_, s_ = divmod(remaining, 60)
        return await ctx.send(f"⏳ Galėsite plėšti po **{m_}min {s_}s**.", delete_after=8)
    victim_bal = balances.get(target.id, 0.0)
    if victim_bal < 0.20:
        return await ctx.send(f"💸 {target.display_name} neturi pakankamai pinigų.", delete_after=6)
    rob_cooldowns[uid] = now
    success = random.random() < 0.40
    if success:
        stolen = round(random.uniform(0.10, min(victim_bal * 0.25, 2.0)), 2)
        balances[uid]       = round(balances.get(uid, 0.0) + stolen, 2)
        balances[target.id] = round(victim_bal - stolen, 2)
        save_data()
        embed = discord.Embed(
            title="🦹 Pavyko!",
            description=(
                f"{ctx.author.mention} pavogė **{stolen:.2f} €** iš {target.mention}!\n\n"
                f"💰 **Jūsų balansas:** `{balances[uid]:.2f} €`"
            ),
            color=SUCCESS_COLOR,
            timestamp=discord.utils.utcnow()
        )
    else:
        fine = round(random.uniform(0.10, 0.30), 2)
        balances[uid] = max(0.0, round(balances.get(uid, 0.0) - fine, 2))
        save_data()
        embed = discord.Embed(
            title="🚔 Sugautas!",
            description=(
                f"{ctx.author.mention} buvo sugautas plėšiant {target.mention}!\n"
                f"Sumokėjo `{fine:.2f} €` baudą.\n\n"
                f"💰 **Jūsų balansas:** `{balances[uid]:.2f} €`"
            ),
            color=DANGER_COLOR,
            timestamp=discord.utils.utcnow()
        )
    embed.set_footer(text=f"40% sėkmės tikimybė • {FOOTER}")
    await ctx.send(embed=embed)


# ==================================================
# ON READY
# ==================================================
@bot.event
async def on_ready():
    load_data()
    bot.add_view(TicketPanel())
    bot.add_view(TicketButtons())
    bot.add_view(DeliveryDoneView())
    bot.add_view(PaymentView())
    bot.add_view(ConfirmPaymentView())
    guild = discord.Object(id=GUILD_ID)
    bot.tree.copy_global_to(guild=guild)
    try:
        await bot.tree.sync(guild=guild)
        print("[READY] Slash komandos užregistruotos (guild)")
    except discord.Forbidden:
        await bot.tree.sync()
        print("[READY] Slash komandos užregistruotos (global)")
    bot.loop.create_task(auto_close_inactive())
    bot.loop.create_task(update_stats_channel())
    if not rotate_status.is_running():
        rotate_status.start()
    if not auto_save.is_running():
        auto_save.start()
    print(f"[READY] Botas prisijungė: {bot.user}")
    print(f"[READY] Serveriai: {len(bot.guilds)}")


if not TOKEN:
    raise ValueError("TOKEN aplinkos kintamasis nenurodytas! Pridėkite TOKEN į secrets.")


async def health_server():
    from aiohttp import web as aio_web
    port = int(os.environ.get("PORT", 8082))

    async def handle_health(request):
        guild_count = len(bot.guilds)
        return aio_web.Response(
            text=f"LT MARKET bot OK | Guilds: {guild_count}",
            status=200
        )

    app = aio_web.Application()
    app.router.add_get("/", handle_health)
    app.router.add_get("/health", handle_health)
    runner = aio_web.AppRunner(app)
    await runner.setup()
    site = aio_web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"[HEALTH] HTTP health server started on port {port}")


async def main():
    async with bot:
        asyncio.ensure_future(health_server())
        await bot.start(TOKEN)


import asyncio
asyncio.run(main())
