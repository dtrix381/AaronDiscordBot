import os
import io
import math
import random
import time
import asyncio
from dataclasses import dataclass
from typing import Optional, Dict, List, Tuple
import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands
from PIL import Image, ImageDraw, ImageFont
from PIL import Image, ImageDraw, ImageOps
from PIL import Image, ImageDraw, ImageFilter
import requests
import json
import re
from discord.ext import tasks
import aiohttp
from datetime import datetime, date, timezone, timedelta
from discord.ui import View, button
from PIL import ImageFilter
from PIL import ImageFont
import asyncio, time
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from datetime import datetime, timedelta
from dotenv import load_dotenv
from pathlib import Path
import sys
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET
import sqlite3
import csv
from decimal import Decimal, InvalidOperation
from aiohttp import web
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.exceptions import InvalidSignature

# Load .env file locally
load_dotenv()

# ===================== CONFIG =====================
TOKEN = os.getenv("DISCORD_BOT_TOKEN")
if not TOKEN:
    raise SystemExit("❌ DISCORD_BOT_TOKEN is not set in environment variables.")

DB_PATH = "/data/aaronjay.db"

# Project root directory (where your kick.py lives)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Images folder inside project
ASSETS_DIR = os.path.join(BASE_DIR, "images")
BOARD_IMAGE_PATH = os.path.join(ASSETS_DIR, "monopoly_board.png")
FONT_PATH = Path(__file__).parent / "fonts" / "Roboto-Bold.ttf"
GUILD_ID = 1158852103268225104

# ===================== DISCORD BOT =====================
intents = discord.Intents.default()
intents.guilds = True
intents.presences = True
intents.message_content = True
intents.messages = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)
guild = discord.Object(id=GUILD_ID)

# --- Testing cheat: force next roll ---
# maps guild_id -> (d1, d2) or guild_id -> total (we will store (d1,d2))
FORCED_NEXT_ROLL: Dict[int, Tuple[int, int]] = {}


def choose_dice_for_total(total: int) -> Optional[Tuple[int, int]]:
    """Return a random dice pair (d1,d2) with 1<=d<=6 that sums to total.
       If impossible, return None.
    """
    pairs = [(a, b) for a in range(1, 7) for b in range(1, 7) if a + b == total]
    if not pairs:
        return None
    return random.choice(pairs)


REDEEM_THRESHOLD = 10000
STARTING_COINS = 1500
ROLL_COOLDOWN_HOURS = 4
ROLL_COOLDOWN_SECONDS = ROLL_COOLDOWN_HOURS * 3600
TURN_DECISION_TIMEOUT = 60
TAX_ANNOUNCE_CHANNEL_ID = 1419651787559796807
GLOBAL_ROLL_LOCK = asyncio.Lock()
ADMIN_ID = 488015447417946151
JOIN_CHANNEL_ID = None
GIVEAWAY_CHANNEL_ID = None
ROLL_CHANNEL_ID = None
ROLLS_HISTORY_CHANNEL_ID = None
MONOPOLY_TRANSACTIONS_CHANNEL_ID = None
TAX_CHANNEL_ID = None
REDEEM_CHANNEL_ID = None
RULES_CHANNEL_ID = None
COMMANDS_CHANNEL_ID = None
MONOPOLY_ROLE_ID = None
LOG_CHANNEL_ID = None
ELIGIBLE_ROLE_ID = 1419593812501594195
WINNERS_COUNT = 5
LOG_CHANNEL_ID = 1419655999538597929
ALLOWED_CHANNEL_IDS = [1283632002322530314]
API_BASE = os.getenv("AFFILIATE_API_BASE")
API_TOKEN = os.getenv("AFFILIATE_API_TOKEN")
POLITE_DELAY = (1.0, 2.5)
ASK_CHANNEL_ID = 1470361281285324821
CALL_CHANNEL_ID = 1470361355105075366

# ===================== STAKE MONTHLY LEADERBOARD =====================

STAKE_API_URL = "https://api.stake.com/affiliate/leaderboard"
STAKE_API_TOKEN = os.getenv("STAKE_API_TOKEN")
STAKE_PAGE_SIZE = 50
STAKE_DISPLAY_SIZE = 10
STAKE_MAX_PAGES = 100
STAKE_ADMIN_ID = 488015447417946151
STAKE_ROLE_ID = 1569886974330937455
STAKE_MAIN_LB_CHANNEL_ID = 1576232836212719736
STAKE_MAIN_LB_VIEW = None
STAKE_RACE_ANNOUNCEMENT_CHANNEL_ID = 1158852103863795723
STAKE_RACE_DISPLAY_SIZE = 5
STAKE_RACE_ROLE_ID = 1569886974330937455
STAKE_RACE_ADMIN_ID = 488015447417946151
STAKE_RACE_TIMEZONE = timezone.utc

# Load Kick OAuth token
KICK_TOKEN_PATH = "kick_token.json"
KICK_OAUTH_TOKEN = None

if os.path.exists(KICK_TOKEN_PATH):
    with open(KICK_TOKEN_PATH, "r") as f:
        data = json.load(f)
        KICK_OAUTH_TOKEN = data.get("access_token")

current_giveaway_msg_id = None
ACTIVE_GIVEAWAYS = {}

ALLOWED_COMMANDS = [
    "give_roll",
    "jail",
    "monopoly_profile",
    "monopoly_leaderboard",
    "monopoly_board",
    "rumble_start"
]

# Colors
BOARD_BG = (18, 20, 24)
TILE_BG = (30, 33, 39)
TILE_BORDER = (80, 86, 100)
TEXT_COLOR = (235, 238, 245)
ACCENT = (120, 170, 255)
GROUP_COLORS = {
    "brown": (122, 88, 57),
    "lightblue": (148, 194, 255),
    "pink": (243, 168, 188),
    "orange": (255, 181, 94),
    "red": (255, 102, 102),
    "yellow": (255, 230, 102),
    "green": (120, 200, 120),
    "darkblue": (72, 118, 255),
    "provider": (160, 160, 160),  # railroads equivalent
    "utility": (200, 200, 200),
}

SLOT_BOARD: List[Dict] = [
    {"idx": 0, "type": "go", "name": "GO! Start Spinning", "image": "images/0.png"},
    {"idx": 1, "type": "property", "name": "RIP City", "price": 100, "rent": 15, "group": "brown",
     "image": "images/1.png"},
    {"idx": 2, "type": "chest", "name": "Bonus Chest", "image": "images/2.png"},
    {"idx": 3, "type": "property", "name": "The Dog House", "price": 90, "rent": 13.5, "group": "brown",
     "image": "images/3.png"},
    {"idx": 4, "type": "tax", "name": "Dead Spin Deduction", "amount": 200, "image": "images/4.png"},
    {"idx": 5, "type": "provider", "name": "Pragmatic Play", "price": 200, "rent": 25, "group": "provider",
     "image": "images/5.png"},
    {"idx": 6, "type": "property", "name": "Wild West Gold", "price": 130, "rent": 20.8, "group": "lightblue",
     "image": "images/6.png"},
    {"idx": 7, "type": "gamble", "name": "Bonus Gamble", "image": "images/7.png"},
    {"idx": 8, "type": "property", "name": "Chaos Crew", "price": 120, "rent": 18, "group": "lightblue",
     "image": "images/8.png"},
    {"idx": 9, "type": "property", "name": "Toshi Video Club", "price": 100, "rent": 15, "group": "lightblue",
     "image": "images/9.png"},

    {"idx": 10, "type": "jail", "name": "San Quentin Xways Jail", "image": "images/10.png"},
    {"idx": 11, "type": "property", "name": "Gates of Olympus", "price": 180, "rent": 30.6, "group": "pink",
     "image": "images/11.png"},
    {"idx": 12, "type": "utility", "name": "Money Train", "price": 150, "rent": 4, "group": "utility",
     "image": "images/12.png"},
    {"idx": 13, "type": "property", "name": "Zombie School Megaways", "price": 200, "rent": 30, "group": "pink",
     "image": "images/13.png"},
    {"idx": 14, "type": "property", "name": "Gemhalla", "price": 170, "rent": 27.2, "group": "pink",
     "image": "images/14.png"},
    {"idx": 15, "type": "provider", "name": "Hacksaw Gaming", "price": 200, "rent": 25, "group": "provider",
     "image": "images/15.png"},
    {"idx": 16, "type": "property", "name": "Deadwood R.I.P", "price": 190, "rent": 28.5, "group": "orange",
     "image": "images/16.png"},
    {"idx": 17, "type": "chest", "name": "Bonus Chest", "image": "images/17.png"},
    {"idx": 18, "type": "property", "name": "Gates of Hades", "price": 180, "rent": 27, "group": "orange",
     "image": "images/18.png"},
    {"idx": 19, "type": "property", "name": "Dragon's Domain", "price": 160, "rent": 24, "group": "orange",
     "image": "images/19.png"},

    {"idx": 20, "type": "free", "name": "Safe Spin Zone", "image": "images/20.png"},
    {"idx": 21, "type": "property", "name": "Club Tropicana", "price": 250, "rent": 45, "group": "red",
     "image": "images/21.png"},
    {"idx": 22, "type": "gamble", "name": "Bonus Gamble", "image": "images/22.png"},
    {"idx": 23, "type": "property", "name": "Gates of Valhalla", "price": 220, "rent": 33, "group": "red",
     "image": "images/23.png"},
    {"idx": 24, "type": "property", "name": "Sweet Kingdom", "price": 210, "rent": 33.6, "group": "red",
     "image": "images/24.png"},
    {"idx": 25, "type": "provider", "name": "NoLimit City", "price": 200, "rent": 25, "group": "provider",
     "image": "images/25.png"},
    {"idx": 26, "type": "property", "name": "Temple Tumble", "price": 200, "rent": 36, "group": "yellow",
     "image": "images/26.png"},
    {"idx": 27, "type": "property", "name": "Cursed Seas", "price": 220, "rent": 39.6, "group": "yellow",
     "image": "images/27.png"},
    {"idx": 28, "type": "utility", "name": "Beast Below", "price": 150, "rent": 4, "group": "utility",
     "image": "images/28.png"},
    {"idx": 29, "type": "property", "name": "Fighter Pit", "price": 240, "rent": 40.8, "group": "yellow",
     "image": "images/29.png"},

    {"idx": 30, "type": "gotojail", "name": "Go To San Quentin Jail", "image": "images/30.png"},
    {"idx": 31, "type": "property", "name": "Brick House Bonanza", "price": 320, "rent": 60.8, "group": "green",
     "image": "images/31.png"},
    {"idx": 32, "type": "property", "name": "Zombie Carnival", "price": 300, "rent": 51, "group": "green",
     "image": "images/32.png"},
    {"idx": 33, "type": "chest", "name": "Bonus Chest", "image": "images/33.png"},
    {"idx": 34, "type": "property", "name": "Devil's Crossroad", "price": 310, "rent": 55.8, "group": "green",
     "image": "images/34.png"},
    {"idx": 35, "type": "provider", "name": "B Gaming", "price": 200, "rent": 25, "group": "provider",
     "image": "images/35.png"},
    {"idx": 36, "type": "gamble", "name": "Bonus Gamble", "image": "images/36.png"},
    {"idx": 37, "type": "property", "name": "Clover Club", "price": 400, "rent": 80, "group": "darkblue",
     "image": "images/37.png"},
    {"idx": 38, "type": "tax", "name": "Scatter Tax", "amount": 100, "image": "images/38.png"},
    {"idx": 39, "type": "property", "name": "Space Zoo", "price": 350, "rent": 66.5, "group": "darkblue",
     "image": "images/39.png"},
]

PROPERTY_GROUPS: Dict[str, List[int]] = {}
for sq in SLOT_BOARD:
    if sq.get("type") in ("property", "provider", "utility"):
        grp = sq.get("group")
        PROPERTY_GROUPS.setdefault(grp, []).append(sq["idx"])

# Gamble / Chest cards (simple, flavorful)
GAMBLE_CARDS = [
    {
        "name": "Advance to GO — Starlight Princess",
        "desc": "To GO we go! Advance to GO — Starlight Princess grants you <:coin:1418612412885635206> $200 Coins!",
        "effect": "advance_go",
        "image": "images/starlight_princess.png"
    },
    {
        "name": "Advance to Olympus — Zeus's Blessing",
        "desc": "By Zeus’s blessing, advance to Olympus! Passing GO rewards you <:coin:1418612412885635206> $200 Coins!",
        "effect": "advance_olympus",
        "image": "images/ze_zeus.png"
    },
    {
        "name": "Advance to Sweet Kingdom — Sweet Bonanza",
        "desc": "You found a Lollipop from Sweet Bonanza, but it isn’t enough... travel to Sweet Kingdom to collect more sweets!",
        "effect": "advance_sweet",
        "image": "images/sweet_bonanza.png"
    },
    {
        "name": "Advance to Zombie Carnival — Rotten Horde",
        "desc": "Rotten zombie hordes drag you into Zombie Carnival! Passing GO rewards you <:coin:1418612412885635206> $200 Coins!",
        "effect": "advance_zombie",
        "image": "images/rotten.png"
    },
    {
        "name": "Advance to Nearest Provider — Dragon’s Flight",
        "desc": "Dragon Hero roars: 'Fly with me to the nearest Provider! Seize it if unowned, but if guarded, pay double rent as tribute!'",
        "effect": "nearest_provider",
        "image": "images/dragon_hero.png"
    },
    {
        "name": "Advance to Nearest Utility Realm — Madame Destiny’s Prophecy",
        "desc": "Madame Destiny declares: 'Fate guides you onward — whether to Money Train’s rails of fortune or Beast Below’s sunken treasures!! If free, claim it. If owned, roll dice ×10 Coins as destiny’s toll.'",
        "effect": "nearest_utility",
        "image": "images/madame_destiny.png"
    },
    {
        "name": "Aztec Treasure Dividend — John Hunter’s Reward",
        "desc": "John Hunter grins: 'The treasures of the Aztecs are ours — I grant you <:coin:1418612412885635206> $125 Coins!'",
        "effect": 125,
        "image": "images/john_hunter.png"
    },
    {
        "name": "Get Out of Jail Free — Athena’s Token",
        "desc": "Athena says: 'I grant you this token of Wisdom — should fate lock you away, it will guide you out. A Wild Card of divine favor.'",
        "effect": "jail_card",
        "image": "images/athena.png"
    },
    {
        "name": "Backstep of Mischief — Loki’s Trick",
        "desc": "Loki tricked you again! Return to your position before the roll, then roll a single die and move backward by its number!",
        "effect": "back_dice",
        "image": "images/loki.png"
    },
    {
        "name": "Go To Jail — Cash Crew Snitch",
        "desc": "Cash Crew’s heist went wrong — your teammate got caught and ratted you out! You go straight to San Quentin xWays Jail!",
        "effect": "gotojail",
        "image": "images/cash_crew.png"
    },
    {
        "name": "Le Bandit’s Cut — Tribute Theft",
        "desc": "Le Bandit snickers: 'Looks like I’ll take $50 from every property you own — call it my cut!'",
        "effect": "letax",
        "image": "images/le_bandit.png"
    },
    {
        "name": "Pickle Bandits Ambush",
        "desc": "The Pickle Bandits ambush you: 'Hand over <:coin:1418612412885635206> $75 Coins — or we’ll sour your day!'",
        "effect": -75,
        "image": "images/pickle_bandits.png"
    },
    {
        "name": "Mustang Gold Respin",
        "desc": "The wild Mustang bursts forward — granting you another roll!",
        "effect": "extra_turn",
        "image": "images/mustang_gold.png"
    },
    {
        "name": "Pirate Treasure Split Tribute",
        "desc": "The Pirate Bonanza captain grins: ‘A fair share for all — pay <:coin:1418612412885635206> $10 Coins to each matey, the treasure must be divided!’",
        "effect": "pay_each",
        "image": "images/pirate_bonanza.png"
    },
    {
        "name": "Big Bass Catch",
        "desc": "You lend the fisherman a hand in Big Bass Bonanza — together you haul in a prize catch worth <:coin:1418612412885635206> $175 Coins!",
        "effect": 175,
        "image": "images/big_bass_bonanza.png"
    },
    {
        "name": "Lucky Penny’s Gift",
        "desc": "Lucky Penny beams with fortune: ‘Take 25% of the Slot Prize Pool — may luck keep shining on you!’",
        "effect": "slot_prize",
        "image": "images/lucky_penny.png"
    },
]
CHEST_CARDS = [
    {
        "name": "Elvis Frog Performance Bonus",
        "desc": "Elvis Frog thanks you for rocking the stage with him — you collect <:coin:1418612412885635206> $200 Coins as your share!",
        "effect": 200,
        "image": "images/elvis_frog.png"
    },
    {
        "name": "Cai Shen’s Hidden Chest",
        "desc": "Cai Shen smiles as a chest bursts open with fortune — you collect <:coin:1418612412885635206> $200 Coins!",
        "effect": 200,
        "image": "images/chests_of_cai_shen.png"
    },
    {
        "name": "Wanted Dead or a Wild — Bought Freedom",
        "desc": "The outlaws of Wanted Dead or a Wild drag you into the saloon — you pay <:coin:1418612412885635206> $50 Coins to buy your way out alive.",
        "effect": -50,
        "image": "images/wanted.png"
    },
    {
        "name": "Fire in the Hole Blast",
        "desc": "You help the miner set off the blast — the explosion reveals hidden gold, and you grab <:coin:1418612412885635206> $50 Coins from the freshly blasted stash!",
        "effect": 50,
        "image": "images/fire_in_the_hole.png"
    },
    {
        "name": "Evil Eyes Curse",
        "desc": "The Evil Eyes glare at the board: ‘Land on someone’s property and watch the curse! They’ll pay you the rent instead!’",
        "effect": "rent_reversal",
        "image": "images/evil_eyes.png"
    },
    {
        "name": "Tombstone RIP Dead Spin",
        "desc": "In *Tombstone RIP*, your spin flatlines… Lose <:coin:1418612412885635206> $100 Coins to resurrect your chances.",
        "effect": -100,
        "image": "images/tombstone_rip.png"
    },
    {
        "name": "Danny Dollar Payday",
        "desc": "Danny Dollar makes it rain: ‘The cash shower hits you this time — scoop up <:coin:1418612412885635206> $100 Coins from my dollar storm!’",
        "effect": 100,
        "image": "images/danny_dollar.png"
    },
    {
        "name": "Duck Hunter’s Buyback",
        "desc": "You hand over a duck to the Duck Hunter — he pays you <:coin:1418612412885635206> $20 Coins and awards you 1 entry into the $20 Weekly Bonus Buy! 🎟️ Open a ticket and tag us to claim your bonus.",
        "effect": 20,
        "image": "images/duck_hunter.png"
    },
    {
        "name": "Wild Beach Birthday Bash",
        "desc": "The Wild Beach Party turns into your Jackpot Birthday celebration — every player donates <:coin:1418612412885635206> $10 Coins to keep the party going!",
        "effect": "birthday",
        "image": "images/wild_beach_party.png"
    },
    {
        "name": "Snoop Dogg’s Chill Bonus",
        "desc": "Snoop Dogg leans back: ‘Thanks for ridin’ with me — take <:coin:1418612412885635206> $150 Coins for keepin’ it real.’",
        "effect": 150,
        "image": "images/snoop_dogg_dollars.png"
    },
    {
        "name": "Karen Maneater’s Greasy Bill",
        "desc": "Karen snarls: ‘Extra cheese, extra charge!’ — you’re stuck paying <:coin:1418612412885635206> $150 Coins for her junk-fueled feast.",
        "effect": -150,
        "image": "images/karen_maneater.png"
    },
    {
        "name": "Twisted Lab Experiment Fee",
        "desc": "The mad scientist from Twisted Lab demands: ‘Knowledge has a price!’ Pay <:coin:1418612412885635206> $125 Coins for his warped coaching session.",
        "effect": -125,
        "image": "images/twisted_lab.png"
    },
    {
        "name": "Fruit Party Sale Profit",
        "desc": "From your Fruit Party harvest, eager buyers snap up your fruits — you earn <:coin:1418612412885635206> $75 Coins!",
        "effect": 75,
        "image": "images/fruit_party.png"
    },
    {
        "name": "Infective Claim Bonus",
        "desc": "The virus spreads… but the lab grants you <:coin:1418612412885635206> $50 Coins per property owned as ‘hazard pay.’",
        "effect": "insurance",
        "image": "images/infective_wild.png"
    },
    {
        "name": "Frank’s Diner Pie Contest",
        "desc": "Farmer Frank chuckles at the diner: ‘You didn’t win, but your pie-eating skills impressed me!’ Collect <:coin:1418612412885635206> $25 Coins as second prize.",
        "effect": 25,
        "image": "images/franks_farm.png"
    },
    {
        "name": "Midas’s Golden Inheritance",
        "desc": "King Midas touches your fate: ‘All that glitters is now yours!’ You inherit <:coin:1418612412885635206> $175 Coins in pure gold.",
        "effect": 175,
        "image": "images/hand_of_midas.png"
    },
]

# ------------------ Database Setup ----------------
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS players (
  user_id INTEGER NOT NULL,
  username TEXT,
  coins INTEGER NOT NULL DEFAULT 0,
  position INTEGER NOT NULL DEFAULT 0,
  jailed_until INTEGER DEFAULT 0,
  last_roll INTEGER DEFAULT 0,
  PRIMARY KEY (user_id)
);

CREATE TABLE IF NOT EXISTS properties (
  idx INTEGER NOT NULL,
  owner_id INTEGER,
  mortgaged INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (idx)
);

CREATE TABLE IF NOT EXISTS transactions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  amount INTEGER NOT NULL,
  reason TEXT,
  ts INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS game_state (
  id INTEGER PRIMARY KEY,
  bank_pool INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS daily_giveaway (
  guild_id INTEGER NOT NULL,
  message_id INTEGER NOT NULL,
  giveaway_date TEXT NOT NULL,
  PRIMARY KEY (guild_id, giveaway_date)
);
"""


async def init_db():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(SCHEMA_SQL)
        await db.commit()


async def get_rolls_history_channel(guild: discord.Guild):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT rolls_history_channel_id
            FROM monopoly_channels
            WHERE guild_id=?
            """,
            (guild.id,)
        ) as cur:
            row = await cur.fetchone()

    if not row or not row[0]:
        return None

    return guild.get_channel(row[0])
# ------------------ Board Image -------------------

def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        if FONT_PATH and os.path.exists(FONT_PATH):
            return ImageFont.truetype(FONT_PATH, size)
    except Exception:
        pass
    return ImageFont.load_default()


def generate_dice_face(value: int, size: int = 100) -> Image.Image:
    """Generate a glowing red dice with white pips."""
    # Transparent base
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    margin = size // 10
    radius = size // 6
    pip_r = size // 10

    # ✨ Glow layer (blurred red behind dice)
    glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.rounded_rectangle(
        (margin, margin, size - margin, size - margin),
        radius=radius,
        fill=(255, 50, 50, 160),  # soft red glow
    )
    glow = glow.filter(ImageFilter.GaussianBlur(size // 8))

    # 🎲 Dice body (solid red on top of glow)
    dice_layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(dice_layer)
    draw.rounded_rectangle(
        (margin, margin, size - margin, size - margin),
        radius=radius,
        fill=(200, 0, 0, 255),  # red dice body
    )

    # ⚪ White pips
    positions = {
        1: [(0.5, 0.5)],
        2: [(0.25, 0.25), (0.75, 0.75)],
        3: [(0.25, 0.25), (0.5, 0.5), (0.75, 0.75)],
        4: [(0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)],
        5: [(0.25, 0.25), (0.75, 0.25), (0.5, 0.5), (0.25, 0.75), (0.75, 0.75)],
        6: [(0.25, 0.25), (0.75, 0.25), (0.25, 0.5), (0.75, 0.5), (0.25, 0.75), (0.75, 0.75)],
    }

    for (px, py) in positions[value]:
        cx, cy = int(px * size), int(py * size)
        draw.ellipse(
            (cx - pip_r, cy - pip_r, cx + pip_r, cy + pip_r),
            fill=(255, 255, 255, 255),  # white dots
        )

    # Merge glow + dice
    out = Image.alpha_composite(glow, dice_layer)
    return out


def board_coords(size: int, margin: int) -> Dict[int, Tuple[int, int, int, int]]:
    """
    Produce 40 non-overlapping tile rectangles around the board using an 11x11 grid.
    Grid approach: create 11 equal logical cells per side (grid_units=11),
    compute integer boundaries (rounded) and map perimeter cells to 40 tile rects.

    Returns mapping idx -> (x0, y0, x1, y1) for idx in 0..39.
    """
    coords: Dict[int, Tuple[int, int, int, int]] = {}

    # inner square (area where tiles live)
    inner = size - 2 * margin
    if inner <= 0:
        raise ValueError("size and margin result in non-positive inner area")

    grid_units = 11  # as you requested (11 logical steps per side)
    # cell size as float (we will round to integer boundaries)
    cell_f = inner / grid_units

    # compute integer boundary positions from left/top to right/bottom
    # accumulate float then round each boundary to avoid cumulative rounding drift
    bounds: List[int] = [margin]
    acc = margin
    for i in range(grid_units):
        acc += cell_f
        bounds.append(int(round(acc)))

    # bounds now has length grid_units + 1 (12)
    # bounding indexes: 0 .. grid_units  (0..11)

    # --- Bottom row: indices 0..9 (rightmost -> leftmost)
    # We'll follow the same index orientation as your SLOT_BOARD (0 is GO at bottom-right)
    for i in range(10):
        # index i maps to the i-th tile from the right edge moving left
        x0 = bounds[grid_units - (i + 1)]
        x1 = bounds[grid_units - i]
        y0 = bounds[grid_units - 1]
        y1 = bounds[grid_units]
        coords[i] = (x0, y0, x1, y1)

    # --- Left column: indices 10..19 (bottom -> top)
    for i in range(10):
        x0 = bounds[0]
        x1 = bounds[1]
        # i==0 => bottom-most left column tile, so use the same scheme as bottom
        y0 = bounds[grid_units - (i + 1)]
        y1 = bounds[grid_units - i]
        coords[10 + i] = (x0, y0, x1, y1)

    # --- Top row: indices 20..29 (left -> right)
    for i in range(10):
        x0 = bounds[i]
        x1 = bounds[i + 1]
        y0 = bounds[0]
        y1 = bounds[1]
        coords[20 + i] = (x0, y0, x1, y1)

    # --- Right column: indices 30..39 (top -> bottom)
    for i in range(10):
        x0 = bounds[grid_units - 1]
        x1 = bounds[grid_units]
        y0 = bounds[i]
        y1 = bounds[i + 1]
        coords[30 + i] = (x0, y0, x1, y1)

    # sanity check: ensure we produced all 40 indices
    missing = [i for i in range(40) if i not in coords]
    if missing:
        raise RuntimeError(f"board_coords did not produce indexes: {missing}")

    return coords


def generate_base_board(
    path: str = BOARD_IMAGE_PATH,
    size: int = 1600,
    margin: int = 80,
    center_override: str = None,
    include_center: bool = False,      # <-- new flag
) -> None:
    img = Image.new("RGB", (size, size), BOARD_BG)
    draw = ImageDraw.Draw(img)
    coords = board_coords(size, margin)
    title_font = load_font(56)
    name_font = load_font(20)

    # 🔹 Draw all tiles (no center art here)
    for sq in SLOT_BOARD:
        idx = sq["idx"]
        x0, y0, x1, y1 = coords[idx]
        draw.rectangle([x0, y0, x1, y1], fill=TILE_BG, outline=TILE_BORDER, width=3)

        # Group bar
        if sq["type"] in ("property", "provider", "utility"):
            gcol = GROUP_COLORS.get(sq.get("group", ""), (100, 100, 100))
            draw.rectangle([x0, y0, x1, y0 + 18], fill=gcol)

        # Slot/property name
        name = sq["name"]
        try:
            tw = draw.textlength(name, font=name_font)
        except Exception:
            tw = name_font.getsize(name)[0]
        name_x = x0 + (x1 - x0 - tw) / 2
        name_y = y0 + 22
        for ox in [-1, 1]:
            for oy in [-1, 1]:
                draw.text((name_x + ox, name_y + oy), name, font=name_font, fill=(0, 0, 0))
        draw.text((name_x, name_y), name, font=name_font, fill=(255, 215, 0))

        # Tile image (inside the tile rectangle)
        if "image" in sq and os.path.exists(sq["image"]):
            try:
                tile_img = Image.open(sq["image"]).convert("RGBA")
                padding = 4
                img_top = name_y + name_font.size + 6
                img_bottom = y1 - padding
                img_h = img_bottom - img_top
                img_w = max(1, (x1 - x0) - (padding * 2))
                # keep aspect handled by thumbnail/resizing
                tile_img = tile_img.resize((img_w, max(1, img_h)), Image.LANCZOS)
                img.paste(tile_img, (x0 + padding, img_top), tile_img)
            except Exception as e:
                print(f"Could not load image {sq['image']}: {e}")

    # 🔹 Center label (draw once, after tiles)
    title = ""
    try:
        tw = draw.textlength(title, font=title_font)
    except Exception:
        tw = title_font.getsize(title)[0]
    draw.text(((size - tw) / 2, size / 2 - 28), title, font=title_font, fill=ACCENT)

    # 🎨 Add center artwork (only if include_center True)
    if include_center:
        if center_override and os.path.exists(center_override):
            art_path = center_override
        else:
            art_path = os.path.join("images", "center_art.png")  # default fallback

        if os.path.exists(art_path):
            try:
                art_img = Image.open(art_path).convert("RGBA")
                art_img.thumbnail((size // 3, size // 3), Image.LANCZOS)
                ax = (size - art_img.width) // 2
                ay = (size - art_img.height) // 2
                img.paste(art_img, (ax, ay), art_img)
            except Exception as e:
                print(f"Could not load center artwork: {e}")

    # Save once
    img.save(path, format="PNG")
    print(f"✅ Board image saved at {path}")

def render_board_with_players(
    guild_players: List[Tuple[int, str, int]], size: int = 1600, margin: int = 80
) -> Image.Image:
    # 🔥 Always regenerate instead of loading old PNG
    generate_base_board(BOARD_IMAGE_PATH, size, margin, include_center=False)
    base = Image.open(BOARD_IMAGE_PATH).copy()
    draw = ImageDraw.Draw(base)
    coords = board_coords(size, margin)

    # 🎨 Deterministic token colors
    def token_color(uid: int) -> Tuple[int, int, int]:
        random.seed(uid)
        return (random.randint(60, 255), random.randint(60, 255), random.randint(60, 255))

    # 🔹 Group players by tile
    tiles: Dict[int, List[Tuple[int, str]]] = {}
    for uid, uname, pos in guild_players:
        tiles.setdefault(pos, []).append((uid, uname))

    # 🔹 Render players per tile
    for pos, players in tiles.items():
        x0, y0, x1, y1 = coords.get(pos, coords[0])
        w = x1 - x0
        h = y1 - y0

        if len(players) == 1:
            # 🎯 Single player token → smaller + centered
            uid, uname = players[0]
            cx = (x0 + x1) // 2
            cy = (y0 + y1) // 2
            r = min(w, h) // 12  # ⬅️ Smaller size
            color = token_color(uid)

            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color, outline=(10, 10, 10))

            initials = ("".join([p[0] for p in uname.split() if p])).upper()[:2] or "P"
            f = load_font(16)
            tw = draw.textlength(initials, font=f)
            draw.text((cx - tw / 2, cy - 9), initials, font=f, fill=(0, 0, 0))

        else:
            # 🔹 Multiple players → grid layout
            for i, (uid, uname) in enumerate(players):
                r = min(w, h) // 6
                ox = (i % 3) * (r + 6) + 10
                oy = (i // 3) * (r + 6) + 10
                cx = x0 + 20 + ox
                cy = y0 + 20 + oy
                color = token_color(uid)
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color, outline=(10, 10, 10))

                initials = ("".join([p[0] for p in uname.split() if p])).upper()[:2] or "P"
                f = load_font(16)
                tw = draw.textlength(initials, font=f)
                draw.text((cx - tw / 2, cy - 9), initials, font=f, fill=(0, 0, 0))

    return base


def human_now() -> int:
    return int(time.time())


# ------------------ Helpers -----------------------
async def get_db():
    return await aiosqlite.connect(DB_PATH)


async def ensure_guild_state(guild_id: int):
    db = await get_db()
    try:
        await db.execute(
            "INSERT OR IGNORE INTO game_state (guild_id, bank_pool) VALUES (?, 0)",
            (guild_id,)
        )
        # seed properties rows
        for sq in SLOT_BOARD:
            await db.execute(
                "INSERT OR IGNORE INTO properties (guild_id, idx, owner_id, mortgaged) VALUES (?, ?, NULL, 0)",
                (guild_id, sq["idx"])
            )
        await db.commit()
    finally:
        await db.close()  # ✅ clean close instead of async with


async def get_player(db: aiosqlite.Connection, guild_id: int, user: discord.User) -> Optional[aiosqlite.Row]:
    db.row_factory = aiosqlite.Row
    async with db.execute("SELECT * FROM players WHERE guild_id=? AND user_id=?", (guild_id, user.id)) as cur:
        return await cur.fetchone()


async def add_tx(db: aiosqlite.Connection, guild_id: int, user_id: int, amount: int, reason: str):
    await db.execute("INSERT INTO transactions (guild_id, user_id, amount, reason, ts) VALUES (?, ?, ?, ?, ?)",
                     (guild_id, user_id, amount, reason, human_now()))


async def announce_redemption(
        db: aiosqlite.Connection,
        guild_id: int,
        user_id: int,
        bot_instance: discord.Client = None
):
    announcement = (
        f"🎉 Congratulations <@{user_id}>! You've reached <:coin:1418612412885635206> **{REDEEM_THRESHOLD} Coins** "
        f"and redeemed your balance for a **$20 Bonus Buy**! Please open a <#1248876035077046385> to claim your prize! 🎁\n"
        f"💰 Balance reset to <:coin:1418612412885635206> **{STARTING_COINS}** Coins, and all your properties are now "
        f"back on the market for anyone to buy!"
    )

    client = bot_instance or globals().get("bot")
    channel = None

    if client:
        guild = client.get_guild(guild_id)

        if guild:
            async with db.execute(
                "SELECT redeem_channel_id FROM monopoly_channels WHERE guild_id=?",
                (guild_id,)
            ) as cur:
                ch_row = await cur.fetchone()

            if ch_row and ch_row[0]:
                channel = guild.get_channel(ch_row[0])

            if not channel:
                channel = next(
                    (
                        c for c in guild.text_channels
                        if c.permissions_for(guild.me).send_messages
                    ),
                    None
                )

    if channel:
        await channel.send(announcement)
    else:
        print(f"[INFO] Would announce: {announcement}")


@dataclass(frozen=True)
class BalanceUpdate:
    final_balance: float
    reached_balance: float
    redeemed: bool


def format_balance_update(
        result: BalanceUpdate,
        label: str = "💳 Updated Balance:",
        format_spec: str = ",.2f",
        dollar: bool = True,
        bold: bool = True,
        coins: bool = True
) -> str:
    """Format the reached balance and, only on redemption, the final balance."""
    coin = "<:coin:1418612412885635206>"
    if result.redeemed:
        return (
            f"{label} {coin} **${result.reached_balance:,.2f} Coins**"
            f"\n🎉 Redeemed: **$20 Bonus Buy**"
            f"\n💰 Current Balance: {coin} **${result.final_balance:,.2f} Coins**"
        )

    # Preserve the original non-redemption display style of each transaction.
    prefix = "$" if dollar else ""
    suffix = " Coins" if coins else ""
    amount = f"{prefix}{result.final_balance:{format_spec}}{suffix}"
    if bold:
        amount = f"**{amount}**"
    return f"{label} {coin} {amount}"


async def update_balance(
        db: aiosqlite.Connection,
        guild_id: int,
        user_id: int,
        delta: int,
        reason: str,
        bot_instance: discord.Client = None,
        deferred_redemptions: Optional[List[int]] = None
) -> BalanceUpdate:
    await db.execute(
        "UPDATE players SET coins = coins + ? WHERE guild_id=? AND user_id=?",
        (delta, guild_id, user_id)
    )

    await add_tx(db, guild_id, user_id, delta, reason)

    async with db.execute(
        "SELECT coins FROM players WHERE guild_id=? AND user_id=?",
        (guild_id, user_id)
    ) as cur:
        row = await cur.fetchone()

        if not row:
            if deferred_redemptions is not None:
                raise RuntimeError(
                    f"Tribute player {user_id} no longer exists"
                )
            return BalanceUpdate(0, 0, False)

    balance = row[0]
    redeemed = balance >= REDEEM_THRESHOLD

    if redeemed:
        await db.execute(
            "UPDATE players SET coins = ? WHERE guild_id=? AND user_id=?",
            (STARTING_COINS, guild_id, user_id)
        )

        await db.execute(
            "UPDATE properties SET owner_id = NULL WHERE guild_id=? AND owner_id=?",
            (guild_id, user_id)
        )

    if deferred_redemptions is not None:
        # Tribute transfers must all commit together.
        if redeemed:
            deferred_redemptions.append(user_id)
    else:
        # Normal balance updates preserve existing behavior.
        await db.commit()

        if redeemed:
            await announce_redemption(
                db, guild_id, user_id, bot_instance
            )

    return BalanceUpdate(
        final_balance=STARTING_COINS if redeemed else balance,
        reached_balance=balance,
        redeemed=redeemed
    )


async def apply_tribute_balances(
        db: aiosqlite.Connection,
        guild_id: int,
        original_balances: dict,
        balances: dict,
        reason: str
) -> Dict[int, BalanceUpdate]:

    redeemed_users = []
    redeemed_results = {}

    try:
        for uid, projected_balance in balances.items():
            delta = projected_balance - original_balances[uid]

            if delta == 0:
                continue

            actual_balance = await update_balance(
                db,
                guild_id,
                uid,
                delta,
                reason,
                deferred_redemptions=redeemed_users
            )

            # Display the actual balance after a redemption reset.
            balances[uid] = actual_balance.final_balance
            if actual_balance.redeemed:
                redeemed_results[uid] = actual_balance

        await db.commit()

    except Exception:
        await db.rollback()
        raise

    # Announce only after every transfer and redemption has committed.
    for uid in redeemed_users:
        try:
            await announce_redemption(db, guild_id, uid)

        except Exception as error:
            print(
                f"[REDEMPTION] Announcement failed for guild {guild_id}, "
                f"user {uid}: {error}",
                flush=True
            )

    return redeemed_results

async def log_transaction(guild, msg=None, embed=None, file=None):
    tx_channel = bot.get_channel(MONOPOLY_TRANSACTIONS_CHANNEL_ID)
    if tx_channel:
        if file:
            await tx_channel.send(content=msg, embed=embed, file=file)
        elif embed:
            await tx_channel.send(content=msg, embed=embed)
        else:
            await tx_channel.send(msg)


async def fetch_avatar(bot: discord.Client, user_id: int) -> Image.Image:
    """Fetch a user's Discord avatar and return as a PIL Image."""
    user = bot.get_user(user_id) or await bot.fetch_user(user_id)
    if not user:
        # Return a default placeholder
        img = Image.new("RGB", (64, 64), color=(128, 128, 128))
        return img

    url = user.display_avatar.url
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            data = await resp.read()

    avatar = Image.open(io.BytesIO(data)).convert("RGBA")
    return avatar


def only_in_command_channel():
    async def predicate(interaction: discord.Interaction):
        # Fetch command channel ID from DB
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT commands_channel_id FROM monopoly_channels WHERE guild_id=?",
                (interaction.guild.id,)
            ) as cursor:
                row = await cursor.fetchone()
                if not row or not row[0]:
                    await interaction.response.send_message(
                        "⚠️ Command channel not configured. Contact an admin.",
                        ephemeral=True
                    )
                    return False
                commands_channel_id = row[0]

        # If the command is used somewhere else, reject
        if interaction.channel.id != commands_channel_id:
            command_name = interaction.command.name
            await interaction.response.send_message(
                f"❌ You can only use **/{command_name}** in <#{commands_channel_id}>.",
                ephemeral=True
            )
            return False

        return True

    return app_commands.check(predicate)

def only_in_roll_channel():
    async def predicate(interaction: discord.Interaction):

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT roll_channel_id FROM monopoly_channels WHERE guild_id=?",
                (interaction.guild.id,)
            ) as cursor:
                row = await cursor.fetchone()

        if not row or interaction.channel.id != row[0]:
            return False  # ❌ DO NOT SEND MESSAGE HERE

        return True

    return app_commands.check(predicate)

def circle_crop(im: Image.Image, size: int = 64) -> Image.Image:
    size = int(size)  # ✅ Ensure integer
    im = im.resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, size, size), fill=255)
    out = ImageOps.fit(im, (size, size), centering=(0.5, 0.5))
    out.putalpha(mask)
    return out


def generate_dice_face(value: int, size: int = 100) -> Image.Image:
    """Generate a dice face image with given value (1–6)."""
    img = Image.new("RGBA", (size, size), (255, 255, 255, 255))  # white dice
    draw = ImageDraw.Draw(img)

    # Draw border
    border = 6
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=15, outline=(0, 0, 0), width=border, fill=(255, 255, 255))

    # Dot positions (normalized to grid)
    dot_positions = {
        1: [(0.5, 0.5)],
        2: [(0.25, 0.25), (0.75, 0.75)],
        3: [(0.25, 0.25), (0.5, 0.5), (0.75, 0.75)],
        4: [(0.25, 0.25), (0.25, 0.75), (0.75, 0.25), (0.75, 0.75)],
        5: [(0.25, 0.25), (0.25, 0.75), (0.5, 0.5), (0.75, 0.25), (0.75, 0.75)],
        6: [(0.25, 0.25), (0.25, 0.5), (0.25, 0.75), (0.75, 0.25), (0.75, 0.5), (0.75, 0.75)],
    }

    dot_r = size // 10
    for (x, y) in dot_positions[value]:
        cx, cy = int(x * size), int(y * size)
        draw.ellipse([cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r], fill=(0, 0, 0))

    return img


async def render_board_with_players_avatars(
        bot: commands.Bot,
        guild_players: List[Tuple[int, str, int]],
        size: int = 1600,
        margin: int = 80,
        center_tile_idx: Optional[int] = None,
        dice: Optional[Tuple[int, int]] = None,
        guild_id: Optional[int] = None,
        force_default_art: bool = False,  # 👈 NEW
) -> Image.Image:
    # Ensure the cached board has a blank center
    if not os.path.exists(BOARD_IMAGE_PATH):
        os.makedirs(ASSETS_DIR, exist_ok=True)
        generate_base_board(
            BOARD_IMAGE_PATH,
            size=size,
            margin=margin,
            include_center=False
        )

    base = Image.open(BOARD_IMAGE_PATH).convert("RGBA").copy()
    coords = board_coords(size, margin)
    draw = ImageDraw.Draw(base)

    # try to load a font (fallback to default)
    try:
        font = ImageFont.truetype("arial.ttf", 14)
    except Exception:
        font = ImageFont.load_default()

    # 1) Collect owners for this guild in a single query (idx -> username)
    owners_by_idx: Dict[int, str] = {}
    if guild_id is not None:
        try:
            async with aiosqlite.connect(DB_PATH) as db:
                db.row_factory = aiosqlite.Row
                # join properties -> players to get owner username
                async with db.execute("""
                    SELECT pr.idx AS idx, p.username AS username
                    FROM properties pr
                    JOIN players p ON pr.owner_id = p.user_id
                    WHERE pr.guild_id=? AND pr.owner_id IS NOT NULL
                """, (guild_id,)) as cur:
                    rows = await cur.fetchall()
                for r in rows:
                    owners_by_idx[int(r["idx"])] = r["username"]
        except Exception as e:
            # if DB fails, just continue without owners
            print(f"[render_board] owner lookup failed: {e}")

        # 2) Draw avatars per tile (limit to 9, show +N if extra)
    tiles: Dict[int, List[Tuple[int, str]]] = {}
    for uid, uname, pos in guild_players:
        tiles.setdefault(pos, []).append((uid, uname))

    for pos, players in tiles.items():
        x0, y0, x1, y1 = coords.get(pos, coords[0])
        w, h = x1 - x0, y1 - y0

        max_tokens = 9
        display_players = players[:max_tokens]
        extra_count = len(players) - max_tokens

        grid_cols = 3
        token_size = int(min(w, h) / grid_cols) - 6

        for i, (uid, _) in enumerate(display_players):
            member = bot.get_user(uid)
            avatar_url = getattr(member, "display_avatar", None)
            avatar_url = avatar_url.url if avatar_url else None
            if not avatar_url:
                continue

            try:
                async with bot.http._HTTPClient__session.get(avatar_url) as resp:
                    avatar_bytes = await resp.read()
                avatar_img = Image.open(io.BytesIO(avatar_bytes)).convert("RGBA")
            except Exception:
                continue

            # resize + mask
            avatar_img = avatar_img.resize((token_size, token_size), Image.LANCZOS)
            mask = Image.new("L", (token_size, token_size), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, token_size, token_size), fill=255)
            avatar_img.putalpha(mask)

            # border
            border_size = 2
            border = Image.new("RGBA", (token_size + border_size * 2, token_size + border_size * 2), (0, 0, 0, 0))
            border_draw = ImageDraw.Draw(border)
            border_draw.ellipse((0, 0, border.width, border.height), fill=(255, 215, 0, 255))
            border.paste(avatar_img, (border_size, border_size), avatar_img)

            # grid placement
            col = i % grid_cols
            row = i // grid_cols
            px = x0 + 6 + col * (token_size + 6)
            py = y0 + 6 + row * (token_size + 6)
            base.paste(border, (px, py), border)

        # Draw +N counter if extra players exist
        if extra_count > 0:
            txt = f"+{extra_count}"
            draw.text(
                ((x0 + x1) // 2, (y0 + y1) // 2),
                txt,
                font=font,
                anchor="mm",
                fill=(255, 0, 0)
            )

    # 3) Draw owner names directly on tile (no background band)
    if owners_by_idx:
        for idx, owner in owners_by_idx.items():
            # guard in case coords missing
            if idx not in coords:
                continue
            x0, y0, x1, y1 = coords[idx]
            w, h = x1 - x0, y1 - y0

            # text: truncate if too long
            short = owner
            if len(short) > 16:
                short = short[:13] + "..."

            # position: centered horizontally, close to the top of the tile
            tx = (x0 + x1) // 2
            ty = y0 + 10  # adjust padding (smaller = higher)

            # draw outline for readability
            outline_color = (255, 255, 255)
            fill_color = (0, 0, 0)
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                draw.text((tx + ox, ty + oy), short, font=font, anchor="mm", fill=outline_color)
            draw.text((tx, ty), short, font=font, anchor="mm", fill=fill_color)

    # 4) Center artwork
    art_h = 0
    if force_default_art:
        # Always show default art (used by /monopoly_board)
        default_art = os.path.join(ASSETS_DIR, "default_center.png")

        if not os.path.exists(default_art):
            default_art = os.path.join(ASSETS_DIR, "center_art.png")
        if os.path.exists(default_art):
            try:
                art_img = Image.open(default_art).convert("RGBA")
                max_w, max_h = size // 3, size // 3
                art_img.thumbnail((max_w, max_h), Image.LANCZOS)
                ax = (size - art_img.width) // 2
                ay = (size - art_img.height) // 2
                base.paste(art_img, (ax, ay), art_img)
                art_h = art_img.height
            except Exception as e:
                print(f"[render_board] default art load failed: {e}")

    elif center_tile_idx is not None:
        # Only show landed tile art (used by /monopoly_roll)
        sq = SLOT_BOARD[center_tile_idx]
        tile_image = sq.get("image")
        if tile_image:
            abs_path = os.path.join(os.path.dirname(__file__), tile_image)
            if os.path.exists(abs_path):
                try:
                    art_img = Image.open(abs_path).convert("RGBA")
                    max_w, max_h = size // 3, size // 3
                    art_img.thumbnail((max_w, max_h), Image.LANCZOS)
                    ax = (size - art_img.width) // 2
                    ay = (size - art_img.height) // 2
                    base.paste(art_img, (ax, ay), art_img)
                    art_h = art_img.height
                except Exception as e:
                    print(f"[render_board] center art load failed: {e}")

    # 5) Dice overlay (unchanged logic but respects art_h)
    if dice:
        d1, d2 = dice
        dice_size = size // 12
        dice1 = generate_dice_face(d1, dice_size)
        dice2 = generate_dice_face(d2, dice_size)

        spacing = 20
        total_w = dice1.width + dice2.width + spacing
        dice_img = Image.new("RGBA", (total_w, max(dice1.height, dice2.height)), (0, 0, 0, 0))
        dice_img.paste(dice1, (0, 0), dice1)
        dice_img.paste(dice2, (dice1.width + spacing, 0), dice2)

        dx = (size - dice_img.width) // 2
        center_y = size // 2
        dy = center_y - (art_h // 2) - dice_img.height - 20
        if dy < margin + 8:
            dy = margin + 8

        base.paste(dice_img, (dx, dy), dice_img)

    return base


async def ensure_properties(db, guild_id: int):
    for sq in SLOT_BOARD:
        if sq["type"] in ("property", "provider", "utility"):
            await db.execute(
                "INSERT OR IGNORE INTO properties (guild_id, idx, owner_id, name) VALUES (?, ?, NULL, ?)",
                (guild_id, sq["idx"], sq["name"])
            )
    await db.commit()


async def set_position(db: aiosqlite.Connection, guild_id: int, user_id: int, pos: int):
    await db.execute("UPDATE players SET position=? WHERE guild_id=? AND user_id=?", (pos % 40, guild_id, user_id))


async def full_group_owned(db: aiosqlite.Connection, guild_id: int, group: str, owner_id: int) -> bool:
    idxs = PROPERTY_GROUPS.get(group, [])
    if not idxs:
        return False
    placeholders = ",".join(["?"] * len(idxs))
    async with db.execute(
            f"SELECT COUNT(*) FROM properties WHERE guild_id=? AND idx IN ({placeholders}) AND owner_id=?",
            (guild_id, *idxs, owner_id)
    ) as cur:
        c = (await cur.fetchone())[0]
    return c == len(idxs)


async def get_owner(db, guild_id: int, idx: int) -> Optional[int]:
    async with db.execute(
            "SELECT owner_id FROM properties WHERE guild_id=? AND idx=?",
            (guild_id, idx)
    ) as cur:
        row = await cur.fetchone()
        if row is None:
            return None
        return row[0]  # can be NULL (no owner yet)


# ------------------ Views (Buttons) ---------------
class BuyPassView(discord.ui.View):
    def __init__(self, owner_user_id: int, timeout: Optional[float] = TURN_DECISION_TIMEOUT):
        super().__init__(timeout=timeout)
        self.owner_user_id = owner_user_id
        self.choice: Optional[str] = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_user_id:
            await interaction.response.send_message("This prompt isn't for you.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Buy", style=discord.ButtonStyle.success)
    async def buy(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.choice = "buy"
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(view=self)
        self.stop()

    @discord.ui.button(label="Pass", style=discord.ButtonStyle.danger)
    async def pass_(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.choice = "pass"
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(view=self)
        self.stop()


# ------------------ Core Turn Logic ---------------
async def process_landing(interaction, db, player_row, roll, double_rent: bool = False, utility_card: bool = False, rent_roll: Optional[int] = None):
    guild_id = interaction.guild_id
    user = interaction.user
    pos = (player_row["position"] + roll) % 40

    # Preserve the dice total for utility rent when a card moves the player.
    rent_dice_total = roll if rent_roll is None else rent_roll

    # ✅ Save new position right away
    await set_position(db, guild_id, user.id, pos)
    await db.commit()

    # Pass GO handling
    passed_go = (player_row["position"] + roll) // 40 > 0
    if passed_go:
        new_bal = await update_balance(db, guild_id, user.id, 200, "Passed GO")

        # 👤 Show simple message in the rolling channel
        msg = (
            f"🏁 {user.mention} passed **GO** and collected <:coin:1418612412885635206> **$200 Coins**!\n"
            f"{format_balance_update(new_bal)}"
        )
        await interaction.followup.send(msg)

        # 📜 Log to transactions channel (embed with tile artwork)
        embed = discord.Embed(
            title="🏁 Passed GO",
            description=(
                f"{user.mention} passed **GO** and collected <:coin:1418612412885635206> **$200 Coins**!\n\n"
                f"{format_balance_update(new_bal)}"
            ),
            color=discord.Color.green()
        )

        # Tile artwork (GO tile is index 0 in your SLOT_BOARD)
        go_tile = SLOT_BOARD[0]
        tile_image = go_tile.get("image")
        if tile_image and os.path.exists(tile_image):
            file = discord.File(tile_image, filename="tile.png")
            embed.set_thumbnail(url="attachment://tile.png")
            await log_transaction(interaction.guild, embed=embed, file=file)
        else:
            await log_transaction(interaction.guild, embed=embed)

    sq = SLOT_BOARD[pos]

    # 🚔 Jail / GotoJail
    if sq["type"] == "gotojail":
        # 🔹 Check if player has a Get Out of Jail Free card
        async with db.execute(
                "SELECT jail_free_cards FROM players WHERE guild_id=? AND user_id=?",
                (guild_id, user.id)
        ) as cur:
            row = await cur.fetchone()
            cards = row[0] if row else 0

        if cards > 0:
            # Consume one card and skip jail
            await db.execute(
                "UPDATE players SET jail_free_cards = jail_free_cards - 1 WHERE guild_id=? AND user_id=?",
                (guild_id, user.id)
            )
            await db.commit()
            await interaction.followup.send(
                f"🆓 {user.mention} used a **Get Out of Jail Free** card! You stay free. 🚀"
            )
            return

        # No card, go to jail
        await set_position(db, guild_id, user.id, 10)
        jailed_until = human_now() + 24 * 3600  # 24 hours
        await db.execute(
            "UPDATE players SET jailed_until=? WHERE guild_id=? AND user_id=?",
            (jailed_until, guild_id, user.id)
        )
        await db.commit()
        await interaction.followup.send(
            f"🚨 Go To Jail! {user.mention} is jailed for 24 hours (can't roll)."
        )
        return

    if sq["type"] == "tax":
        amt = -int(sq.get("amount", 100))
        new_bal = await update_balance(db, guild_id, user.id, amt, f"Tax: {sq['name']}")
        await db.commit()

        # 👤 Simple message in the rolling channel
        msg = (
            f"💸 {user.mention} paid <:coin:1418612412885635206> **${-amt} Coins** for **{sq['name']}**.\n"
            f"{format_balance_update(new_bal, '💰 Updated Balance:')}"
        )
        await interaction.followup.send(msg)

        # 📜 Embed log with tile artwork
        embed = discord.Embed(
            title=f"💸 Tax Paid — {sq['name']}",
            description=(
                f"{user.mention} paid <:coin:1418612412885635206> **${-amt} Coins** for **{sq['name']}**.\n\n"
                f"{format_balance_update(new_bal)}"
            ),
            color=discord.Color.red()
        )

        tile_image = sq.get("image")
        file = None
        if tile_image and os.path.exists(tile_image):
            file = discord.File(tile_image, filename="tile.png")
            embed.set_thumbnail(url="attachment://tile.png")

        await log_transaction(interaction.guild, embed=embed, file=file)
        return

    if sq["type"] == "free":
        await interaction.followup.send(f"🅿️ {user.mention} is chilling on **{sq['name']}**.")
        return

    if sq["type"] == "jail":
        await interaction.followup.send(f"👮 {user.mention} is just visiting **Jail**.")
        return

    if sq["type"] in ("gamble", "chest"):
        # Draw a card (dict style)
        card = random.choice(GAMBLE_CARDS if sq["type"] == "gamble" else CHEST_CARDS)
        desc = card["desc"]
        effect = card.get("effect")
        card_image = card.get("image")

        embed = discord.Embed(
            title=f"🎴 {sq['type'].title()} Card — {card['name']}",
            description=f"**{desc}**\n\n",
            color=discord.Color.purple() if sq["type"] == "gamble" else discord.Color.teal()
        )

        # Attach card artwork if available, otherwise tile image
        file = None
        if card_image and os.path.exists(card_image):
            file = discord.File(card_image, filename="card.png")
            embed.set_thumbnail(url="attachment://card.png")

        # 🔹 If effect is numeric → update balance
        if isinstance(effect, int):
            new_bal = await update_balance(db, guild_id, user.id, effect, f"{sq['type'].title()} Card")
            await db.commit()

            msg = (
                f"{embed.title}\n"  # 👈 copies "🎴 Chest Card — Bad RNG"
                f"{desc}\n\n"
                f"💰 {user.mention} {'gained' if effect > 0 else 'lost'} "
                f" <:coin:1418612412885635206> **${abs(effect)} Coins**.\n"
                f"{format_balance_update(new_bal)}"
            )
            await interaction.followup.send(msg)

            embed.description += (
                f"💰 {user.mention} {'gained' if effect > 0 else 'lost'} <:coin:1418612412885635206> **${abs(effect)} Coins**.\n"
                f"{format_balance_update(new_bal)}"
            )

            await log_transaction(interaction.guild, embed=embed, file=file)
            return

        # 🔹 Special effects
        if effect == "advance_go":
            await db.execute(
                "UPDATE players SET position=? WHERE guild_id=? AND user_id=?",
                (0, guild_id, user.id)
            )
            pos = 0
            new_bal = await update_balance(db, guild_id, user.id, 200, "Advance to GO")
            await db.commit()

            embed = discord.Embed(
                title="🎴 Gamble Card — Advance to GO!",
                description=(
                    f"✨ **Starlight Princess** moves {user.mention} straight to **GO**\n"
                    f"💰 Collected: <:coin:1418612412885635206> **$200 Coins**\n"
                    f"{format_balance_update(new_bal)}"
                ),
                color=discord.Color.green()
            )

            card_path = os.path.join("images", "starlight_princess.png")

            # First send to the game channel
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)
            else:
                await interaction.followup.send(embed=embed)

            # Then log to transactions channel → reopen file
            if os.path.exists(card_path):
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await log_transaction(interaction.guild, embed=embed)

            return

        if effect == "advance_olympus":
            target_idx = 11  # Gates of Olympus tile
            old_pos = player_row["position"]

            # Move player to Olympus
            await db.execute(
                "UPDATE players SET position=? WHERE guild_id=? AND user_id=?",
                (target_idx, guild_id, user.id)
            )
            pos = target_idx

            # If wrapped around GO → award $200
            reward = 0
            if target_idx < old_pos:
                reward = 200
                new_bal = await update_balance(db, guild_id, user.id, reward, "Passed GO via Advance Olympus")
            else:
                # No reward, just fetch balance via update_balance(0)
                new_bal = await update_balance(db, guild_id, user.id, 0, "Advance Olympus")

            await db.commit()

            # --- Embed + image ---
            embed = discord.Embed(
                title="🎴 Gamble Card — Advance to Olympus!",
                description=(
                    f"⚡ By Ze Zeus’s blessing, {user.mention} advances to **Gates of Olympus**!\n"
                    f"{'💰 Collected: <:coin:1418612412885635206> **$200 Coins** for Passing **GO**\n' if reward else ''}"
                    f"{format_balance_update(new_bal)}"
                ),
                color=discord.Color.gold()
            )

            card_path = os.path.join("images", "ze_zeus.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)
            else:
                await interaction.followup.send(embed=embed)

            # Log to transaction channel (reopen file)
            if os.path.exists(card_path):
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await log_transaction(interaction.guild, embed=embed)

            # --- NEW: resolve the tile they were moved to (offer to buy / pay rent) ---
            # Fetch fresh player row (position is already updated above)
            player_row = await get_player(db, guild_id, user)
            if player_row:
                # Call process_landing again with roll=0 so the current tile gets resolved
                await process_landing(interaction, db, player_row, 0)
            return

        if effect == "advance_sweet":
            target_idx = 24  # Sweet Kingdom tile
            old_pos = player_row["position"]

            # Move player to Sweet Kingdom (no $200 reward, even if wrapped around GO)
            await db.execute(
                "UPDATE players SET position=? WHERE guild_id=? AND user_id=?",
                (target_idx, guild_id, user.id)
            )
            await update_balance(db, guild_id, user.id, 0, "Advance Sweet Kingdom")  # just fetch balance
            await db.commit()

            # --- Embed + image ---
            embed = discord.Embed(
                title="🎴 Gamble Card — Advance to Sweet Kingdom!",
                description=(
                    f"🍭 {user.mention} found a Lollipop from **Sweet Bonanza**, "
                    f"but it isn’t enough... they travel to **Sweet Kingdom** for more sweets!"
                ),
                color=discord.Color.pink()
            )

            card_path = os.path.join("images", "sweet_bonanza.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)
            else:
                await interaction.followup.send(embed=embed)

            # Log to transaction channel (reopen file)
            if os.path.exists(card_path):
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await log_transaction(interaction.guild, embed=embed)

            # --- NEW: resolve tile logic (buy/rent etc) ---
            player_row = await get_player(db, guild_id, user)
            if player_row:
                await process_landing(interaction, db, player_row, 0)

            return

        if effect == "advance_zombie":
            target_idx = 32  # Gates of Olympus tile
            old_pos = player_row["position"]

            # Move player to Olympus
            await db.execute(
                "UPDATE players SET position=? WHERE guild_id=? AND user_id=?",
                (target_idx, guild_id, user.id)
            )
            pos = target_idx

            # If wrapped around GO → award $200
            reward = 0
            if target_idx < old_pos:
                reward = 200
                new_bal = await update_balance(db, guild_id, user.id, reward, "Passed GO via Rotten Horde")
            else:
                # No reward, just fetch balance via update_balance(0)
                new_bal = await update_balance(db, guild_id, user.id, 0, "Rotten Horde")

            await db.commit()

            # --- Embed + image ---
            embed = discord.Embed(
                title="🎴 Gamble Card — Advance to Zombie Carnival!",
                description=(
                    f"🧟 Rotten zombie hordes drag {user.mention} into **Zombie Carnival**!\n"
                    f"{'💰 Collected: <:coin:1418612412885635206> **$200 Coins** for Passing **GO**\n' if reward else ''}"
                    f"{format_balance_update(new_bal)}"
                ),
                color=discord.Color.gold()
            )

            card_path = os.path.join("images", "rotten.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)
            else:
                await interaction.followup.send(embed=embed)

            # Log to transaction channel (reopen file)
            if os.path.exists(card_path):
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await log_transaction(interaction.guild, embed=embed)

            # --- NEW: resolve the tile they were moved to (offer to buy / pay rent) ---
            # Fetch fresh player row (position is already updated above)
            player_row = await get_player(db, guild_id, user)
            if player_row:
                # Call process_landing again with roll=0 so the current tile gets resolved
                await process_landing(interaction, db, player_row, 0)
            return

        if effect == "nearest_provider":
            old_pos = player_row["position"]

            # 🔹 Define provider tiles (update with your board layout)
            provider_tiles = [5, 15, 25, 35]  # example positions, adjust to your Monopoly board

            # Find nearest provider going forward
            target_idx = None
            for step in range(1, 40):
                check_pos = (old_pos + step) % 40
                if check_pos in provider_tiles:
                    target_idx = check_pos
                    break

            if target_idx is None:
                await interaction.followup.send("⚠️ No provider tiles are set on this board!")
                return

            # Move player
            await db.execute(
                "UPDATE players SET position=? WHERE guild_id=? AND user_id=?",
                (target_idx, guild_id, user.id)
            )
            await db.commit()

            # --- Embed + image ---
            embed = discord.Embed(
                title="🎴 Gamble Card — Advance to Nearest Provider!",
                description=(
                    f"🐲 Dragon Hero roars: 'Fly with me, {user.mention}, to the nearest **Provider**!\nSeize it if unowned, but if guarded, pay double rent as tribute!'\n"
                    f"You advance to **Tile {target_idx}**."
                ),
                color=discord.Color.red()
            )

            card_path = os.path.join("images", "dragon_hero.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)
            else:
                await interaction.followup.send(embed=embed)

            # Log transaction
            if os.path.exists(card_path):
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await log_transaction(interaction.guild, embed=embed)

            # --- Trigger normal landing logic (double rent applies) ---
            player_row = await get_player(db, guild_id, user)
            if player_row:
                await process_landing(interaction, db, player_row, 0, double_rent=True)

            return

        if effect == "nearest_utility":
            old_pos = player_row["position"]

            # Utility tile indices
            utility_tiles = [12, 28]

            # Find nearest utility going forward
            target_idx = None
            for step in range(1, 40):
                check_pos = (old_pos + step) % 40
                if check_pos in utility_tiles:
                    target_idx = check_pos
                    break

            if target_idx is None:
                await interaction.followup.send("⚠️ No utility tiles are set on this board!")
                return

            # Move player
            await db.execute(
                "UPDATE players SET position=? WHERE guild_id=? AND user_id=?",
                (target_idx, guild_id, user.id)
            )
            await db.commit()

            # --- Embed + image ---
            embed = discord.Embed(
                title="🎴 Gamble Card — Advance to Nearest Utility!",
                description=(
                    f"🔮 Madame Destiny declares: '{user.mention}, Fate guides you onward — whether to **Money Train’s** rails of fortune or the halls of madness in **Beast Below’s** sunken treasures!! If free, claim it. If owned, roll dice ×10 <:coin:1418612412885635206> Coins as destiny’s toll.!'\n"
                    f"You advance to **Tile {target_idx}**."
                ),
                color=discord.Color.purple()
            )

            card_path = os.path.join("images", "madame_destiny.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)
            else:
                await interaction.followup.send(embed=embed)

            # Log transaction
            if os.path.exists(card_path):
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await log_transaction(interaction.guild, embed=embed)

            # --- Trigger normal landing logic, but force special utility rent ---
            player_row = await get_player(db, guild_id, user)
            if player_row:
                # We’ll use a new flag to override rent calculation
                await process_landing(interaction, db, player_row, 0, utility_card=True)

            return

        if effect == "jail_card":
            await db.execute(
                "UPDATE players SET jail_free_cards = COALESCE(jail_free_cards, 0) + 1 WHERE guild_id=? AND user_id=?",
                (guild_id, user.id)
            )
            await db.commit()

            embed.description += f"🆓 {user.mention} got a **Get Out of Jail Free** card!"

            card_path = os.path.join("images", "athena.png")

            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)

                # re-open file for logging
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await interaction.followup.send(embed=embed)
                await log_transaction(interaction.guild, embed=embed)

            return

        if effect == "back_dice":
            # 🎲 Roll one die
            steps = random.randint(1, 6)
            target_idx = (player_row["position"] - steps) % 40

            # Move player
            await db.execute(
                "UPDATE players SET position=? WHERE guild_id=? AND user_id=?",
                (target_idx, guild_id, user.id)
            )
            await db.commit()

            # --- Embed + image ---
            embed = discord.Embed(
                title="🎴 Gamble Card — Backstep of Mischief!",
                description=(
                    f"🃏 Loki tricks {user.mention}!\n"
                    f"You rolled a **{steps}** and are forced to step back...\n"
                    f"➡️ You land on **Tile {target_idx}**."
                ),
                color=discord.Color.dark_red()
            )

            card_path = os.path.join("images", "loki.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)

                # Re-open for logging
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await interaction.followup.send(embed=embed)
                await log_transaction(interaction.guild, embed=embed)

            # --- Trigger landing effect ---
            player_row = await get_player(db, guild_id, user)
            if player_row:
                await process_landing(
                    interaction, db, player_row, 0,
                    rent_roll=rent_dice_total
                )

            return

        if effect == "gotojail":
            jail_idx = 10  # San Quentin Jail tile index

            # 🔹 Check if player has a Get Out of Jail Free card
            async with db.execute(
                    "SELECT jail_free_cards FROM players WHERE guild_id=? AND user_id=?",
                    (guild_id, user.id)
            ) as cur:
                row = await cur.fetchone()
                cards = row[0] if row else 0

            if cards > 0:
                # Consume one card and skip jail
                await db.execute(
                    "UPDATE players SET jail_free_cards = jail_free_cards - 1 WHERE guild_id=? AND user_id=?",
                    (guild_id, user.id)
                )
                await db.commit()

                embed = discord.Embed(
                    title="🎴 Gamble Card — Cash Crew Snitch",
                    description=(
                        f"🚨 The Cash Crew tried to rat out {user.mention}, but Athena’s wisdom prevailed!\n\n"
                        f"🆓 You used a **Get Out of Jail Free** card from Athena and avoided capture."
                    ),
                    color=discord.Color.green()
                )
            else:
                # No card → send player to jail
                await set_position(db, guild_id, user.id, jail_idx)
                jailed_until = human_now() + 24 * 3600  # 24 hours
                await db.execute(
                    "UPDATE players SET jailed_until=? WHERE guild_id=? AND user_id=?",
                    (jailed_until, guild_id, user.id)
                )
                await db.commit()

                embed = discord.Embed(
                    title="🎴 Gamble Card — Cash Crew Snitch",
                    description=(
                        f"🚨 Cash Crew’s heist went wrong and {user.mention} got snitched on!\n"
                        f"You are sent **directly to San Quentin xWays Jail** for 24 hours.\n"
                        f"Do not pass GO, do not collect $200."
                    ),
                    color=discord.Color.red()
                )

            # --- Embed + image ---
            card_path = os.path.join("images", "cash_crew.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)

                # Re-open for logging
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await interaction.followup.send(embed=embed)
                await log_transaction(interaction.guild, embed=embed)

            return

        if effect == "letax":
            # Count properties owned by this player
            async with db.execute(
                    "SELECT COUNT(*) FROM properties WHERE guild_id=? AND owner_id=?",
                    (guild_id, user.id)
            ) as cur:
                owned_count = (await cur.fetchone())[0]

            tribute = owned_count * 50

            # Fetch current pool
            async with db.execute("SELECT slot_prize_pool FROM game_state WHERE guild_id=?", (guild_id,)) as cur:
                row = await cur.fetchone()
            pool = row[0] if row else 0

            if tribute > 0:
                # Deduct from player
                new_bal = await update_balance(
                    db, guild_id, user.id, -tribute,
                    f"Le Bandit’s Cut — Tribute Theft (${50} × {owned_count})"
                )

                # Add to prize pool
                new_pool = pool + tribute
                await db.execute(
                    "UPDATE game_state SET slot_prize_pool=? WHERE guild_id=?",
                    (new_pool, guild_id)
                )
                await db.commit()
            else:
                new_bal = await update_balance(
                    db, guild_id, user.id, 0,
                    "Le Bandit’s Cut — No properties to steal from"
                )
                new_pool = pool  # unchanged

            # --- Embed + image ---
            embed = discord.Embed(
                title="🎴 Gamble Card — Le Bandit’s Cut!",
                description=(
                    f"🃏 Le Bandit snickers at {user.mention}!\n"
                    f"💸 He takes **$50** from each property you own.\n\n"
                    f"🏠 Properties owned: **{owned_count}**\n"
                    f"💰 Tribute Paid: <:coin:1418612412885635206> **${tribute:,} Coins**\n"
                    f"{format_balance_update(new_bal)}\n"
                    f"🏦 Slot Prize Pool Updated: <:coin:1418612412885635206> **${new_pool:,} Coins**"
                ),
                color=discord.Color.dark_red()
            )

            card_path = os.path.join("images", "le_bandit.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)

                # Re-open for logging
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await interaction.followup.send(embed=embed)
                await log_transaction(interaction.guild, embed=embed)

            return

        if effect == "extra_turn":
            # Show card message
            embed = discord.Embed(
                title="🎴 Gamble Card — Mustang Gold Respin!",
                description=(
                    f"🐎 The wild Mustang bursts forward, blessing {user.mention}!\n\n"
                    "🎲 You gain an **extra turn** with a single dice roll!"
                ),
                color=discord.Color.gold()
            )

            card_path = os.path.join("images", "mustang_gold.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)
                # re-open file for logging
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await interaction.followup.send(embed=embed)
                await log_transaction(interaction.guild, embed=embed)

            # Roll one die for the extra turn
            extra_roll = random.randint(1, 6)

            # Use the player's current Bonus Gamble position
            current_player = await get_player(db, guild_id, user)
            if not current_player:
                return

            new_pos = (current_player["position"] + extra_roll) % 40

            # Preserve the existing roll cooldown behavior
            await db.execute(
                "UPDATE players SET last_roll=? WHERE guild_id=? AND user_id=?",
                (int(time.time()), guild_id, user.id)
            )
            await db.commit()

            # Announce movement
            await interaction.followup.send(
                f"🎲 {user.mention} rolls a **{extra_roll}** and moves to **Tile {new_pos}**!"
            )

            # Let process_landing move the player and resolve the destination
            await process_landing(interaction, db, current_player, extra_roll)

            return

        if effect == "pay_each":
            # Fetch all players in this guild
            async with db.execute(
                    "SELECT user_id, coins, jailed_until FROM players WHERE guild_id=?",
                    (guild_id,)
            ) as cur:
                all_players = await cur.fetchall()

            if not all_players or len(all_players) < 2:
                await interaction.followup.send(
                    f"⚠️ {user.mention}, you’re the only player here — no tribute to split."
                )
                return

            now = human_now()
            balances = {row[0]: row[1] for row in all_players}  # coins
            original_balances = balances.copy()
            jailed_status = {row[0]: row[2] for row in all_players}

            total_tribute = 0
            tribute_lines = []

            for uid in balances.keys():
                if uid == user.id:
                    continue  # skip drawer

                if jailed_status.get(uid) and jailed_status[uid] > now:
                    tribute_lines.append(f"<@{uid}> ❌ (In Jail — No Tribute)")
                    continue  # skip jailed players

                # Active player → receive tribute
                balances[uid] += 10
                tribute_lines.append(f"<@{uid}> ✅ <:coin:1418612412885635206> + $10 → 💰 ${balances[uid]} ")
                total_tribute += 10

            if total_tribute == 0:
                await interaction.followup.send(
                    f"⚠️ All other players are jailed, {user.mention}. No tribute to pay!"
                )
                return

            # Deduct from drawer
            balances[user.id] -= total_tribute

            # Apply all transfers and automatic redemptions together.
            redeemed_users = await apply_tribute_balances(
                db, guild_id, original_balances, balances,
                "Pirate Treasure Split Tribute"
            )

            for uid, result in redeemed_users.items():
                tribute_lines.append(
                    f"🏆 <@{uid}> reached {result.reached_balance:,.2f} Coins "
                    f"and redeemed a $20 Bonus Buy! "
                    f"Current balance: {result.final_balance:,.2f} Coins."
                )

            # --- Build Embed ---
            embed = discord.Embed(
                title="🎴 Gamble Card — Pirate Treasure Split Tribute!",
                description=(
                        f"🏴‍☠️ {user.mention} must share the loot!\n\n"
                        f"💰 **Total Loot Shared:** <:coin:1418612412885635206> **${total_tribute} Coins** "
                        f"(<:coin:1418612412885635206> $10 to each free matey)\n\n"
                        f"💸 Tribute Results:\n" + "\n".join(tribute_lines) +
                        f"\n\n📉 {user.mention} now has <:coin:1418612412885635206> **{balances[user.id]} Coins**."
                ),
                color=discord.Color.dark_gold()
            )

            card_path = os.path.join("images", "pirate_bonanza.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)

                # re-open for logging
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await interaction.followup.send(embed=embed)
                await log_transaction(interaction.guild, embed=embed)

            return

        if effect == "slot_prize":
            async with db.execute("SELECT slot_prize_pool FROM game_state WHERE guild_id=?", (guild_id,)) as cur:
                row = await cur.fetchone()
            pool = row[0] if row else 0

            # --- Embed setup ---
            embed = discord.Embed(
                title="🎴 Gamble Card — Lucky Penny’s Gift!",
                description="🍀 Lucky Penny beams with fortune: *‘Take 25% of the Slot Prize Pool — may luck keep shining on you!’*\n",
                color=discord.Color.green()
            )

            if pool > 0:
                reward_percentage = 0.25
                reward = int(pool * reward_percentage)
                remaining = pool - reward

                # Update balance and fetch new balance
                new_balance = await update_balance(db, guild_id, user.id, reward, "Slot Rewards Prize")
                await db.execute(
                    "UPDATE game_state SET slot_prize_pool = ? WHERE guild_id=?",
                    (remaining, guild_id)
                )
                await db.commit()

                embed.description += (
                    f"\n💰 **Total Tax Prize Pool:** <:coin:1418612412885635206> ${pool} Coins\n"
                    f"🎰 {user.mention} claimed **{int(reward_percentage * 100)}% = <:coin:1418612412885635206> ${reward} Coins!**\n"
                    f"🏦 **Remaining Pool:** <:coin:1418612412885635206> ${remaining} Coins\n"
                    f"{format_balance_update(new_balance, '💳 **Updated Balance:**', format_spec='', bold=False)}"
                )
            else:
                embed.description += "\n🎰 The Slot Prize Pool is empty!"

            # --- Card artwork ---
            card_path = os.path.join("images", "lucky_penny.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)

                # re-open for logging
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await interaction.followup.send(embed=embed)
                await log_transaction(interaction.guild, embed=embed)

            return

        if effect == "rent_reversal":
            old_pos = player_row["position"]

            # --- Roll 2 dice ---
            die1, die2 = random.randint(1, 6), random.randint(1, 6)
            steps = die1 + die2
            target_idx = (old_pos + steps) % 40

            # Update position
            await db.execute(
                "UPDATE players SET position=? WHERE guild_id=? AND user_id=?",
                (target_idx, guild_id, user.id)
            )
            await db.commit()

            sq = SLOT_BOARD[target_idx]

            # --- First announcement (plain text) ---
            await interaction.followup.send(
                f"🎴 Gamble Card — Evil Eyes Curse!\n"
                f"👁️ The Evil Eyes glare upon {user.mention}...\n\n"
                f"🔮 Please roll another dice and watch the curse!"
            )

            # --- Dice roll + movement (embed) ---
            move_embed = discord.Embed(
                title="🎴 Gamble Card — Evil Eyes Curse!",
                description=(
                    f"👁️ The Evil Eyes glare upon {user.mention}...\n\n"
                    f"🎲 You rolled **{die1} + {die2} = {steps}** and moved to **{sq['name']} (Tile {target_idx})**.\n"
                    f"🔮 If it’s owned, the owner pays you instead!"
                ),
                color=discord.Color.dark_purple()
            )

            card_path = os.path.join("images", "evil_eyes.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                move_embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=move_embed, file=file1)

                # re-open for logging
                file2 = discord.File(card_path, filename="card.png")
                move_embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=move_embed, file=file2)
            else:
                await interaction.followup.send(embed=move_embed)
                await log_transaction(interaction.guild, embed=move_embed)

            # --- Handle tile logic ---
            if sq["type"] in ("property", "provider", "utility"):
                # Check if tile is owned
                async with db.execute(
                        "SELECT owner_id FROM properties WHERE guild_id=? AND idx=?",
                        (guild_id, target_idx)
                ) as cur:
                    row = await cur.fetchone()

                if row and row[0]:
                    owner_id = row[0]
                    if owner_id == user.id:
                        await interaction.followup.send(
                            f"👁️ The curse fizzles... {user.mention} already owns **{sq['name']}**!"
                        )
                    else:
                        # --- Reverse rent: owner pays roller ---
                        base_rent = sq.get("rent", 10)
                        rent = base_rent

                        # Full group multiplier
                        multiplier = 2 if await full_group_owned(db, guild_id, sq.get("group", ""), owner_id) else 1
                        rent *= multiplier

                        # Utility special rent
                        if sq["type"] == "utility":
                            util_die1, util_die2 = random.randint(1, 6), random.randint(1, 6)
                            util_roll = util_die1 + util_die2
                            idxs = PROPERTY_GROUPS.get("utility", [])
                            placeholders = ",".join(["?"] * len(idxs))
                            async with db.execute(
                                    f"SELECT COUNT(*) FROM properties WHERE guild_id=? AND idx IN ({placeholders}) AND owner_id=?",
                                    (guild_id, *idxs, owner_id)
                            ) as cur:
                                util_count = (await cur.fetchone())[0]
                            rent = 4 * util_roll if util_count == 1 else 10 * util_roll

                        # Provider rent: same scaling as normal landing
                        elif sq["type"] == "provider":
                            idxs = PROPERTY_GROUPS.get("provider", [])
                            placeholders = ",".join(["?"] * len(idxs))
                            async with db.execute(
                                    f"SELECT COUNT(*) FROM properties WHERE guild_id=? AND idx IN ({placeholders}) AND owner_id=?",
                                    (guild_id, *idxs, owner_id)
                            ) as cur:
                                provider_count = (await cur.fetchone())[0]

                            rent = [0, 25, 50, 100, 200][min(provider_count, 4)]

                        # Transfer rent reversed
                        new_bal_user = await update_balance(
                            db, guild_id, user.id, rent,
                            f"Rent Reversal from {sq['name']}"
                        )
                        new_bal_owner = await update_balance(
                            db, guild_id, owner_id, -rent,
                            f"Rent Reversal payment on {sq['name']}"
                        )
                        await db.commit()

                        # --- Rent Reversal Embed ---
                        pay_embed = discord.Embed(
                            title="👁️ Evil Eyes Curse — Rent Reversal!",
                            description=(
                                f"<@{owner_id}> pays {user.mention} <:coin:1418612412885635206> **${rent} Coins** for landing on **{sq['name']}**!\n\n"
                                f"{format_balance_update(new_bal_user, f'💳 {user.mention} Balance:', format_spec='', bold=False)}\n"
                                f"{format_balance_update(new_bal_owner, f'💳 <@{owner_id}> Balance:', format_spec='', bold=False)}"
                            ),
                            color=discord.Color.dark_purple()
                        )

                        if os.path.exists(card_path):
                            file1 = discord.File(card_path, filename="card.png")
                            pay_embed.set_thumbnail(url="attachment://card.png")
                            await interaction.followup.send(embed=pay_embed, file=file1)

                            # re-open for logging
                            file2 = discord.File(card_path, filename="card.png")
                            pay_embed.set_thumbnail(url="attachment://card.png")
                            await log_transaction(interaction.guild, embed=pay_embed, file=file2)
                        else:
                            await interaction.followup.send(embed=pay_embed)
                            await log_transaction(interaction.guild, embed=pay_embed)
                else:
                    # Unowned tile → use the normal Buy/Pass system
                    player_row = await get_player(db, guild_id, user)
                    if player_row:
                        await process_landing(
                            interaction, db, player_row, 0,
                            rent_roll=steps
                        )

            else:
                # --- Special tiles fallback ---
                player_row = await get_player(db, guild_id, user)
                if player_row:
                    await process_landing(
                        interaction, db, player_row, 0,
                        rent_roll=steps
                    )

            return

        if effect == "birthday":
            # Fetch all players in this guild
            async with db.execute(
                    "SELECT user_id, coins, jailed_until FROM players WHERE guild_id=?",
                    (guild_id,)
            ) as cur:
                all_players = await cur.fetchall()

            if not all_players or len(all_players) < 2:
                await interaction.followup.send(
                    f"⚠️ {user.mention}, you’re the only player here — no birthday donations."
                )
                return

            now = human_now()
            balances = {row[0]: row[1] for row in all_players}
            original_balances = balances.copy()
            jailed_status = {row[0]: row[2] for row in all_players}

            total_donation = 0
            tribute_lines = []

            # Each player donates, except the birthday celebrant
            for uid in balances.keys():
                if uid == user.id:
                    continue  # skip birthday celebrant

                donation = 10
                if jailed_status.get(uid) and jailed_status[uid] > now:
                    donation = 20  # jailed players donate double

                balances[uid] -= donation
                balances[user.id] += donation
                total_donation += donation

                tribute_lines.append(
                    f"<@{uid}> 💸 -${donation} → 💰 ${balances[uid]} "
                    + (" (⚖️ Jailed x2)" if donation == 20 else "")
                )

            # Apply all transfers and automatic redemptions together.
            redeemed_users = await apply_tribute_balances(
                db, guild_id, original_balances, balances,
                "Wild Beach Birthday Bash"
            )

            for uid, result in redeemed_users.items():
                if uid == user.id:
                    continue
                tribute_lines.append(
                    f"🏆 <@{uid}> reached {result.reached_balance:,.2f} Coins "
                    f"and redeemed a $20 Bonus Buy! "
                    f"Current balance: {result.final_balance:,.2f} Coins."
                )

            if user.id in redeemed_users:
                birthday_balance = format_balance_update(redeemed_users[user.id])
            else:
                birthday_balance = (
                    f"💳 Updated Balance: <:coin:1418612412885635206> **{balances[user.id]} Coins**"
                )

            # --- Build Embed ---
            embed = discord.Embed(
                title="🎴 Gamble Card — Wild Beach Birthday Bash!",
                description=(
                        f"🎉 The Wild Beach Party becomes {user.mention}'s Jackpot Birthday!\n\n"
                        f"🥳 Every player donates to the celebration:\n"
                        + "\n".join(tribute_lines)
                        + f"\n\n🎁 {user.mention} received a total of <:coin:1418612412885635206> **${total_donation} Coins**!\n"
                          f"{birthday_balance}"
                ),
                color=discord.Color.orange()
            )

            card_path = os.path.join("images", "wild_beach_party.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)

                # re-open for logging
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await interaction.followup.send(embed=embed)
                await log_transaction(interaction.guild, embed=embed)

            return

        if effect == "insurance":
            # Count player properties (property, provider, utility all count)
            async with db.execute(
                    "SELECT COUNT(*) FROM properties WHERE guild_id=? AND owner_id=?",
                    (guild_id, user.id)
            ) as cur:
                owned_count = (await cur.fetchone())[0]

            if owned_count == 0:
                await interaction.followup.send(
                    f"⚠️ {user.mention}, you don’t own any properties — no hazard pay awarded."
                )
                return

            # Fetch current slot prize pool
            async with db.execute("SELECT slot_prize_pool FROM game_state WHERE guild_id=?", (guild_id,)) as cur:
                row = await cur.fetchone()
            pool = row[0] if row else 0

            reward = 50 * owned_count

            if pool <= 0:
                await interaction.followup.send(
                    f"💀 {user.mention}, the Slot Prize Pool is empty — no hazard pay this time!"
                )
                return

            # Cap reward if pool is smaller than required
            actual_reward = min(reward, pool)
            remaining = pool - actual_reward

            # Apply balance update
            new_balance = await update_balance(db, guild_id, user.id, actual_reward, "Infective Claim Hazard Pay")
            await db.execute(
                "UPDATE game_state SET slot_prize_pool = ? WHERE guild_id=?",
                (remaining, guild_id)
            )
            await db.commit()

            # --- Build Embed ---
            embed = discord.Embed(
                title="🎴 Gamble Card — Infective Claim Bonus!",
                description=(
                    f"🦠 The lab pays hazard compensation to {user.mention}!\n\n"
                    f"🏠 Properties owned: **{owned_count}**\n"
                    f"💰 Hazard Pay: **${50} × {owned_count} = <:coin:1418612412885635206> ${reward} Coins**\n"
                    f"⚖️ Adjusted Payout (due to prize pool): <:coin:1418612412885635206> **${actual_reward} Coins**\n\n"
                    f"{format_balance_update(new_balance, format_spec='', dollar=False)}\n"
                    f"🏦 Slot Prize Pool Remaining: <:coin:1418612412885635206> **${remaining} Coins**"
                ),
                color=discord.Color.teal()
            )

            card_path = os.path.join("images", "infective_wild.png")
            if os.path.exists(card_path):
                file1 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await interaction.followup.send(embed=embed, file=file1)

                # re-open for logging
                file2 = discord.File(card_path, filename="card.png")
                embed.set_thumbnail(url="attachment://card.png")
                await log_transaction(interaction.guild, embed=embed, file=file2)
            else:
                await interaction.followup.send(embed=embed)
                await log_transaction(interaction.guild, embed=embed)

            return

    # Properties, Providers, Utilities
    if sq["type"] in ("property", "provider", "utility"):
        owner_id = await get_owner(db, guild_id, pos)

        # 🔹 Unowned property → Offer to buy
        if owner_id is None:
            price = sq.get("price", 100)
            view = BuyPassView(owner_user_id=user.id)

            if roll:
                arrival = f"🎲 {user.mention} rolled **{roll}** and landed on"
            else:
                arrival = f"📍 {user.mention} landed on"

            await interaction.followup.send(
                f"{arrival} **{sq['name']}** (Price: ${price}).\n"
                f"Do you want to buy it?",
                view=view
            )
            await view.wait()
            choice = view.choice or "pass"

            if choice == "buy":
                # Deduct price (can go negative)
                new_bal = await update_balance(db, guild_id, user.id, -price, f"Bought {sq['name']}")
                await db.execute(
                    "UPDATE properties SET owner_id=? WHERE guild_id=? AND idx=?",
                    (user.id, guild_id, pos)
                )
                await db.commit()

                # 🔍 Calculate projected total weekly tax for all owners
                async with db.execute("""
                    SELECT pr.idx
                    FROM properties pr
                    WHERE pr.guild_id=? AND pr.owner_id IS NOT NULL
                """, (guild_id,)) as cur:
                    owned_props = await cur.fetchall()

                total_value = sum(
                    next((sq["price"] for sq in SLOT_BOARD if sq["idx"] == row["idx"]), 0)
                    for row in owned_props
                )
                projected_weekly_tax = int(total_value * 0.1)

                # 🎰 Projected prize pool (current pool + projected weekly tax)
                async with db.execute("SELECT slot_prize_pool FROM game_state WHERE guild_id=?", (guild_id,)) as cur:
                    row = await cur.fetchone()
                current_pool = row["slot_prize_pool"] if row else 0
                projected_pool = current_pool + projected_weekly_tax

                # 🎁 Claimable amount (25% of projected pool)
                claimable_share = int(projected_pool * 0.25)

                # 📜 Transaction embed
                embed = discord.Embed(
                    title=f"🏠 Property Bought — {sq['name']}",
                    description=(
                        f"{user.mention} purchased **{sq['name']}** for <:coin:1418612412885635206> **${price:,.2f} Coins**!\n\n"
                        f"{format_balance_update(new_bal)}\n\n"
                        f"🏦 Server Projected Weekly Tax (10%): <:coin:1418612412885635206> **${projected_weekly_tax:,.2f} Coins**\n"
                        f"🎰 Slot Rewards Pool: <:coin:1418612412885635206> **${current_pool:,.2f} Coins**\n"
                    ),
                    color=discord.Color.green()
                )
                embed.set_thumbnail(url=user.display_avatar.url)

                # If property has tile artwork, attach it properly
                tile_image = sq.get("image")
                if tile_image and os.path.exists(tile_image):
                    file = discord.File(tile_image, filename="tile.png")
                    embed.set_thumbnail(url="attachment://tile.png")
                    await log_transaction(interaction.guild, embed=embed, file=file)
                else:
                    await log_transaction(interaction.guild, embed=embed)

            else:
                await interaction.followup.send(f"❌ {user.mention} passed on **{sq['name']}**.")
            return

        # 🔹 Player landed on their own property
        if owner_id == user.id:
            await interaction.followup.send(f"🏠 {user.mention} landed on their own Property **{sq['name']}**.")
            return

        # base rent + color group bonus
        base_rent = sq.get("rent", 10)
        multiplier = 2 if await full_group_owned(db, guild_id, sq.get("group", ""), owner_id) else 1
        rent = base_rent * multiplier

        # utility logic (overrides base rent)
        if sq["type"] == "utility":
            if utility_card:
                # Special rule: roll 2 dice × 10
                dice1 = random.randint(1, 6)
                dice2 = random.randint(1, 6)
                dice_total = dice1 + dice2
                rent = dice_total * 10

                await interaction.followup.send(
                    f"🎲 Madame Destiny rolls the dice for {user.mention}: **{dice1} + {dice2} = {dice_total}**\n"
                    f"🔮 Rent is <:coin:1418612412885635206> **{rent} Coins**!"
                )
            else:
                # Default Monopoly utility rent (based on roll & # of utilities owned)
                idxs = PROPERTY_GROUPS.get("utility", [])
                placeholders = ",".join(["?"] * len(idxs))
                async with db.execute(
                        f"SELECT COUNT(*) FROM properties WHERE guild_id=? AND idx IN ({placeholders}) AND owner_id=?",
                        (guild_id, *idxs, owner_id)
                ) as cur:
                    util_count = (await cur.fetchone())[0]

                rent = 4 * rent_dice_total if util_count == 1 else 10 * rent_dice_total

        # Provider logic: 1→25, 2→50, 3→100, 4→200
        if sq["type"] == "provider":
            idxs = PROPERTY_GROUPS.get("provider", [])
            placeholders = ",".join(["?"] * len(idxs))
            async with db.execute(
                    f"SELECT COUNT(*) FROM properties WHERE guild_id=? AND idx IN ({placeholders}) AND owner_id=?",
                    (guild_id, *idxs, owner_id)
            ) as cur:
                c = (await cur.fetchone())[0]
            rent = [0, 25, 50, 100, 200][min(c, 4)]

        if double_rent:
            rent *= 2

        # Apply rent transaction
        payer_bal = await update_balance(db, guild_id, user.id, -rent, f"Rent to {owner_id} for {sq['name']}")
        owner_bal = await update_balance(db, guild_id, owner_id, rent, f"Rent from {user.id} for {sq['name']}")
        await db.commit()

        # 👤 Only the payer sees this in the game channel
        payer_msg = (
            f"💰 {user.mention} landed on **{sq['name']}** and paid **${rent}** rent to <@{owner_id}>.\n"
            f"{format_balance_update(payer_bal, coins=False)}"
        )
        await interaction.followup.send(payer_msg)

        # 📜 Combined log for the transactions channel (embed w/ tile artwork)
        embed = discord.Embed(
            title=f"🏠 Rent Paid — {sq['name']}",
            description=(
                f"💸 <@{owner_id}> received **${rent:,.2f}** rent from {user.mention}.\n\n"
                f"**Updated Balances:**\n"
                f"{format_balance_update(owner_bal, f'💳 <@{owner_id}>:', coins=False)}\n"
                f"{format_balance_update(payer_bal, f'💳 {user.mention}:', coins=False)}"
            ),
            color=discord.Color.gold()
        )

        tile_image = sq.get("image")
        if tile_image and os.path.exists(tile_image):
            file = discord.File(tile_image, filename="tile.png")
            embed.set_thumbnail(url="attachment://tile.png")
            await log_transaction(interaction.guild, embed=embed, file=file)
        else:
            await log_transaction(interaction.guild, embed=embed)

        return


class GiveawayView(discord.ui.View):
    def __init__(self, guild_id, message_id):
        super().__init__(timeout=None)
        self.guild_id = guild_id
        self.message_id = message_id
        self.entries = set()  # store user_ids

    async def get_giveaway_channel_id(self):
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                    "SELECT giveaway_channel_id FROM monopoly_channels WHERE guild_id=?",
                    (self.guild_id,)
            ) as cur:
                row = await cur.fetchone()
                return row[0] if row else None

    @discord.ui.button(
        label="🎲 Join Giveaway",
        style=discord.ButtonStyle.green,
        custom_id="giveaway_join"
    )
    async def join_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        member = interaction.user

        # Safely defer the interaction
        try:
            await interaction.response.defer(ephemeral=True)
        except (discord.errors.InteractionResponded, discord.errors.NotFound):
            # Either already responded or interaction expired
            pass

        # --- Fetch Monopoly Role ID from DB ---
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                    "SELECT monopoly_role_id, join_channel_id FROM monopoly_channels WHERE guild_id = ?",
                    (interaction.guild.id,)
            ) as cursor:
                row = await cursor.fetchone()
                if not row or not row[0]:
                    await interaction.followup.send(
                        "⚠️ Monopoly role not found. Contact an admin.",
                        ephemeral=True
                    )
                    return
                monopoly_role_id, join_channel_id = row

        # --- Check if user has the role ---
        if monopoly_role_id not in [r.id for r in member.roles]:
            join_channel_mention = f"<#{join_channel_id}>" if join_channel_id else "`/monopoly_join`"
            await interaction.followup.send(
                f"⚠️ You need a Monopoly Role to join this giveaway. Please claim Role first in {join_channel_mention}!",
                ephemeral=True
            )
            return

        # --- Check if already entered ---
        if member.id in self.entries:
            await interaction.followup.send(
                "✅ You’re already entered!",
                ephemeral=True
            )
            return

        # --- Add to memory + DB ---
        self.entries.add(member.id)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR IGNORE INTO giveaway_entries (guild_id, message_id, user_id) VALUES (?, ?, ?)",
                (self.guild_id, self.message_id, member.id)
            )
            await db.commit()

        # ✅ Notify user
        await interaction.followup.send(
            f"🎉 {member.mention} joined the giveaway!",
            ephemeral=True
        )

        # --- Update main giveaway message footer ---
        giveaway_channel_id = await self.get_giveaway_channel_id()
        channel = interaction.guild.get_channel(giveaway_channel_id)
        if channel:
            try:
                msg = await channel.fetch_message(self.message_id)
                if msg.embeds:
                    embed = msg.embeds[0]
                    embed.set_footer(text=f"📡 Total Participants: {len(self.entries)}")
                    await msg.edit(embed=embed, view=self)
            except Exception as e:
                print(f"⚠️ Failed to update giveaway message: {e}")

async def load_active_giveaways():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT guild_id, message_id, giveaway_date FROM daily_giveaway") as cursor:
            rows = await cursor.fetchall()

    for guild_id, message_id, gdate in rows:
        guild = bot.get_guild(guild_id)
        if not guild:
            continue

        # Use the global GIVEAWAY_CHANNEL_ID for the channel
        channel = guild.get_channel(GIVEAWAY_CHANNEL_ID)
        if not channel:
            print(f"⚠️ Giveaway channel not found for guild {guild_id}")
            continue

        try:
            # Fetch the giveaway message
            msg = await channel.fetch_message(message_id)
        except discord.NotFound:
            print(f"⚠️ Could not restore giveaway {message_id} in guild {guild_id}: 404 Not Found")
            continue

        # Create the view and restore entries
        view = GiveawayView(guild_id, message_id)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT user_id FROM giveaway_entries WHERE guild_id=? AND message_id=?",
                (guild_id, message_id)
            ) as cur:
                entry_rows = await cur.fetchall()
            for (uid,) in entry_rows:
                view.entries.add(uid)

        # Register the view
        bot.add_view(view, message_id=message_id)
        ACTIVE_GIVEAWAYS[guild_id] = view

        # Re-attach the view to the message
        await msg.edit(view=view)
        print(f"🔄 Restored giveaway {message_id} in guild {guild_id} with {len(view.entries)} entries")

@tasks.loop(minutes=1)
async def daily_giveaway_scheduler():
    now = datetime.now(timezone.utc)

    # Post new giveaway at 01:20 UTC
    if now.hour == 0 and now.minute == 18:
        await start_daily_giveaway()

    # Draw winners at 01:15 UTC
    if now.hour == 0 and now.minute == 15:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT guild_id, message_id FROM daily_giveaway") as cur:
                rows = await cur.fetchall()

        for guild_id, message_id in rows:
            await draw_winners(guild_id, message_id)

async def draw_winners(guild_id, message_id):

    # Double draw protection FIRST
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT 1 FROM daily_giveaway WHERE guild_id=?",
            (guild_id,)
        ) as cur:
            exists = await cur.fetchone()

    if not exists:
        return  # Already drawn or no active giveaway

    guild = bot.get_guild(guild_id)
    if not guild:
        return
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
                "SELECT giveaway_channel_id, rolls_history_channel_id FROM monopoly_channels WHERE guild_id=?",
                (guild_id,)
        ) as cur:
            row = await cur.fetchone()

    if not row:
        return

    giveaway_channel_id, rolls_history_channel_id = row

    channel = guild.get_channel(giveaway_channel_id)
    log_channel = guild.get_channel(rolls_history_channel_id)

    if not channel:
        return

    view = ACTIVE_GIVEAWAYS.get(guild_id)
    if not view:
        return

    entries = list(view.entries)
    if not entries:
        await channel.send("⚠️ **Giveaway Failed:** No Participants.")
        return

    winners = random.sample(entries, min(WINNERS_COUNT, len(entries)))

    async with aiosqlite.connect(DB_PATH) as db:
        for winner_id in winners:
            await db.execute(
                "UPDATE players SET rolls_left = COALESCE(rolls_left, 0) + 1 WHERE guild_id=? AND user_id=?",
                (guild.id, winner_id)
            )
        await db.commit()

    winner_mentions = ", ".join(f"<@{w}>" for w in winners)
    await channel.send(
        f"📦 **Draw Confirmed!** Congratulations to {winner_mentions}.\n"
        f"The Slot God has distributed **+1 Free Roll ** to your Monopoly profiles! 📡"
    )

    # Log winners + updated rolls
    if log_channel:
        async with aiosqlite.connect(DB_PATH) as db:
            lines = []
            for winner_id in winners:
                async with db.execute(
                    "SELECT rolls_left FROM players WHERE guild_id=? AND user_id=?",
                    (guild.id, winner_id)
                ) as cur:
                    row = await cur.fetchone()
                rolls = row[0] if row else 0
                lines.append(f"<@{winner_id}> → 🎲 Rolls Left: **{rolls}**")
            log_text = "\n".join(lines)

        log_embed = discord.Embed(
            title="📑 Daily Giveaway — Free Rolls Distribution Log",
            description=(
                f"**Total Free Rolls Distributed:** {len(winners)}\n\n"
                f"**Winners:**\n{log_text}"
            ),
            color=0x3498DB  # Ethereum Blue
        )
        await log_channel.send(embed=log_embed)

    # Disable button after drawing
    for item in view.children:
        item.disabled = True
    try:
        msg = await channel.fetch_message(message_id)
        await msg.edit(view=view)
    except:
        pass

    # Remove old giveaway from DB
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM daily_giveaway WHERE guild_id=?",
            (guild_id,)
        )
        await db.commit()

    # Remove from memory
    ACTIVE_GIVEAWAYS.pop(guild_id, None)

async def start_daily_giveaway():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT guild_id, giveaway_channel_id FROM monopoly_channels"
        ) as cur:
            rows = await cur.fetchall()

    today = date.today().isoformat()

    for guild_id, giveaway_channel_id in rows:
        guild = bot.get_guild(guild_id)
        if not guild:
            continue

        channel = guild.get_channel(giveaway_channel_id)
        if not channel:
            continue

        # Check if already posted today
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT message_id FROM daily_giveaway WHERE guild_id=? AND giveaway_date=?",
                (guild_id, today)
            ) as cur:
                exists = await cur.fetchone()

            if exists:
                continue

        embed = discord.Embed(
            title="🗳️ Daily Giveaway — Free Rolls!",
            description=(
                f"🎁 **{WINNERS_COUNT} Lucky Players** will receive +1 Roll!\n\n"
                f"📡 Drawing winnters at ** <t:1758849300:t> **."
            ),
            color=0x3498DB
        )
        embed.set_footer(text="📡 Total Entries: 0")

        view = GiveawayView(guild_id, 0)

        # Get the Monopoly role to mention
        monopoly_role = guild.get_role(MONOPOLY_ROLE_ID)
        mention_text = monopoly_role.mention if monopoly_role else ""

        # Send the message with role mention outside the embed
        msg = await channel.send(
            content=f"{mention_text}",
            embed=embed,
            view=view,
            allowed_mentions=discord.AllowedMentions(roles=True)  # ensure the ping works
        )
        view.message_id = msg.id

        ACTIVE_GIVEAWAYS[guild_id] = view

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR REPLACE INTO daily_giveaway (guild_id, message_id, giveaway_date) VALUES (?, ?, ?)",
                (guild_id, msg.id, today)
            )
            await db.commit()

async def check_and_draw_missed_giveaways():
    await bot.wait_until_ready()

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT guild_id, message_id, giveaway_date FROM daily_giveaway") as cur:
            rows = await cur.fetchall()

    today = date.today().isoformat()

    for guild_id, message_id, giveaway_date in rows:
        # If giveaway is from previous day and not drawn yet
        if giveaway_date < today:
            print(f"⚠️ Found undrawn giveaway for guild {guild_id}, drawing now...")
            await draw_winners(guild_id, message_id)

# ------------------ Persistent weekly tasks ------------------
WEEKLY_INTERVAL_SECONDS = 7 * 24 * 60 * 60
WEEKLY_TASK_POLL_SECONDS = 30
WEEKLY_TASK_SCHEMA = """
CREATE TABLE IF NOT EXISTS weekly_task_schedule (
    task_name TEXT PRIMARY KEY,
    last_run_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS weekly_tax_outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER NOT NULL,
    scheduled_at INTEGER NOT NULL,
    destination TEXT NOT NULL,
    part INTEGER NOT NULL,
    content TEXT NOT NULL,
    embed_title TEXT,
    attempted_at INTEGER,
    sent_at INTEGER,
    UNIQUE (guild_id, scheduled_at, destination, part)
);
"""


async def ensure_weekly_task_tables():
    async with aiosqlite.connect(DB_PATH, timeout=15) as db:
        await db.executescript(WEEKLY_TASK_SCHEMA)
        await db.commit()


def latest_tax_schedule(now: datetime) -> int:
    """Most recent Tuesday 02:18 UTC (10:18 AM Philippines), including today."""
    now = now.astimezone(timezone.utc)
    scheduled = (now - timedelta(days=(now.weekday() - 1) % 7)).replace(
        hour=2, minute=18, second=0, microsecond=0
    )
    if scheduled > now:
        scheduled -= timedelta(days=7)
    return int(scheduled.timestamp())


def discord_text_length(value: str) -> int:
    # Count astral emoji as two units, conservatively staying below Discord's limits.
    return len(value.encode("utf-16-le")) // 2


def split_weekly_message(value: str, limit: int = 1800) -> list[str]:
    """Keep whole lines together where possible; split any oversized line safely."""
    parts = []
    current = ""
    for line in value.splitlines(keepends=True):
        if discord_text_length(current + line) <= limit:
            current += line
            continue
        if current:
            parts.append(current.rstrip("\n"))
            current = ""
        if discord_text_length(line) <= limit:
            current = line
            continue
        # A single unusually long line can exceed the limit by itself.
        chars = []
        units = 0
        for char in line:
            size = discord_text_length(char)
            if units + size > limit:
                parts.append("".join(chars))
                chars = []
                units = 0
            chars.append(char)
            units += size
        current = "".join(chars)
    if current:
        parts.append(current.rstrip("\n"))
    return [part for part in parts if part.strip()]


async def queue_weekly_tax_report(db, guild_id, scheduled_at, destination, content, embed_title=None):
    parts = split_weekly_message(content)
    for index, part in enumerate(parts, 1):
        title = embed_title
        if len(parts) > 1:
            label = f"Part {index}/{len(parts)}"
            if title is not None:
                title = f"{title} — {label}"
            else:
                part = f"**Weekly tax — {label}**\n{part}"
        await db.execute(
            """INSERT INTO weekly_tax_outbox
               (guild_id, scheduled_at, destination, part, content, embed_title)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (guild_id, scheduled_at, destination, index, part, title)
        )


async def collect_due_tax_for_guild(guild_id: int, scheduled_at: int) -> bool:
    # Re-read the marker inside a write transaction to prevent double charges.
    # Balance changes, transaction logs, prize pool, schedule and queued reports
    # commit together, or SQLite rolls them all back on failure.
    async with aiosqlite.connect(DB_PATH, timeout=15) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("BEGIN IMMEDIATE")
        # If a roll held the lock across the Tuesday boundary, use the newest due week.
        scheduled_at = max(scheduled_at, latest_tax_schedule(datetime.now(timezone.utc)))
        async with db.execute(
            "SELECT last_tax_collection FROM game_state WHERE guild_id=?", (guild_id,)
        ) as cur:
            state = await cur.fetchone()
        if not state or (state["last_tax_collection"] or 0) >= scheduled_at:
            await db.rollback()
            return False

        now = int(datetime.now(timezone.utc).timestamp())
        tax_total = 0
        tax_details = []
        repossessed = []  # track repossessions

        async with db.execute(
                "SELECT user_id, coins, last_roll FROM players WHERE guild_id=?", (guild_id,)
        ) as cur:
            players = await cur.fetchall()

        for p in players:
            user_id = p["user_id"]
            current_coins = p["coins"]
            last_roll = p["last_roll"] or 0

            # Get owned properties
            async with db.execute(
                    "SELECT idx FROM properties WHERE guild_id=? AND owner_id=?",
                    (guild_id, user_id),
            ) as cur:
                owned = await cur.fetchall()

            if not owned:
                continue

            # Calculate total property value & base 10% tax
            owned_idxs = [o["idx"] for o in owned]
            total_value = sum(
                next((sq["price"] for sq in SLOT_BOARD if sq["idx"] == idx), 0)
                for idx in owned_idxs
            )
            tax = int(total_value * 0.1)

            # 🕓 Add inactivity tax: 10 coins per full day since last roll
            days_since_roll = max(0, (now - last_roll) // 86400)
            inactivity_tax = days_since_roll * 10
            total_tax = tax + inactivity_tax

            tax_total += total_tax
            prop_count = len(owned)

            if current_coins >= total_tax:
                # ✅ Player can pay tax
                new_balance = current_coins - total_tax
                await db.execute(
                    "UPDATE players SET coins = coins - ? WHERE guild_id=? AND user_id=?",
                    (total_tax, guild_id, user_id),
                )
                await add_tx(
                    db, guild_id, user_id, -total_tax,
                    f"Weekly Slot Owner Tax (10% + {days_since_roll} days inactivity = {inactivity_tax} Coins)"
                )
                tax_details.append((user_id, prop_count, tax, inactivity_tax, total_tax, new_balance))
            else:
                # ❌ Player cannot pay → Repo all properties
                await db.execute(
                    "UPDATE players SET coins = coins + ? WHERE guild_id=? AND user_id=?",
                    (total_value, guild_id, user_id),
                )
                await add_tx(db, guild_id, user_id, total_value, "Bank repossessed all properties")

                await db.execute(
                    "UPDATE properties SET owner_id=NULL WHERE guild_id=? AND owner_id=?",
                    (guild_id, user_id),
                )

                await db.execute(
                    "UPDATE players SET coins = coins - ? WHERE guild_id=? AND user_id=?",
                    (total_tax, guild_id, user_id),
                )
                await add_tx(
                    db, guild_id, user_id, -total_tax,
                    f"Weekly Slot Owner Tax (10% + {days_since_roll} days inactivity = {inactivity_tax} Coins, post-repo)"
                )

                slot_names = [sq["name"] for sq in SLOT_BOARD if sq["idx"] in owned_idxs]
                repossessed.append((user_id, slot_names))

                new_balance = current_coins + total_value - total_tax
                tax_details.append((user_id, prop_count, tax, inactivity_tax, total_tax, new_balance))


        # Preserve the actual collection timestamp for existing database readers.
        await db.execute(
            "UPDATE game_state SET slot_prize_pool = slot_prize_pool + ?, last_tax_collection=? WHERE guild_id=?",
            (tax_total, now, guild_id),
        )
        async with db.execute(
            "SELECT slot_prize_pool FROM game_state WHERE guild_id=?", (guild_id,)
        ) as cur:
            row = await cur.fetchone()
            total_pool = row["slot_prize_pool"] if row else tax_total

        breakdown_lines = [
            f"• <@{uid}> owns **{count} slots** — paid <:coin:1418612412885635206> **${total:,} Coins** "
            f"(**Tax:** ${base:,} + **Inactivity:** ${idle:,})"
            for uid, count, base, idle, total, bal in tax_details
        ]
        breakdown_msg = "\n".join(breakdown_lines) if breakdown_lines else "No slot owners were taxed this week."

        log_lines = [
            f"📑 <@{uid}>: <:coin:1418612412885635206> -**${total:,.2f}** fee | 💳 **Balance: <:coin:1418612412885635206> ${bal:,.2f}**"
            for uid, count, base, idle, total, bal in tax_details
        ]
        log_breakdown = "\n".join(log_lines) if log_lines else "No transactions processed."

        repo_lines = [
            f"💥 <@{uid}> had these properties repossessed: {', '.join(slots)}"
            for uid, slots in repossessed
        ]
        if repo_lines:
            repo_lines.append(
                "\n🏷️ All these properties are now **available to purchase** for whoever lands on them first!"
            )
        repo_msg = "\n".join(repo_lines)
        claimable_share = int(total_pool * 0.25)
        report = (
            f"🏦 **Weekly Slot Owner Tax Collected!**\n"
            f"💰 **This Week’s Total Tax:** <:coin:1418612412885635206> ${tax_total:,.2f}\n"
            f"🎰 **Total Slot Rewards Prize Pool:** <:coin:1418612412885635206> ${total_pool:,.2f}\n"
            f"💵 **Claimable per Reward Card (25%):** <:coin:1418612412885635206> ${claimable_share:,.2f}\n\n"
            f"📜 **Breakdown:**\n{breakdown_msg}"
        )
        if repo_msg:
            report += f"\n\n{repo_msg}"

        # Queue before committing the tax, so a Discord outage cannot lose the report.
        await queue_weekly_tax_report(db, guild_id, scheduled_at, "tax", report)
        await queue_weekly_tax_report(
            db, guild_id, scheduled_at, "transactions",
            f"**All Players balances have been updated:**\n\n{log_breakdown}",
            "📑 Weekly Slot Owner Tax Collected"
        )
        await db.commit()
        print(f"[WEEKLY TAX] Collected guild={guild_id}, "
              f"scheduled={datetime.fromtimestamp(scheduled_at, timezone.utc).isoformat()}, "
              f"total={tax_total}, owners={len(tax_details)}. Reports queued.", flush=True)
        return True


async def find_previously_sent_tax_part(channel, row):
    """Recover a send interrupted after Discord accepted it but before SQLite was updated."""
    after = datetime.fromtimestamp(row["attempted_at"] - 5, timezone.utc)
    async for message in channel.history(after=after, limit=None, oldest_first=False):
        if message.author.id != bot.user.id:
            continue
        if row["embed_title"] is None:
            if message.content == row["content"] and not message.embeds:
                return message
        elif any(
            embed.title == row["embed_title"] and embed.description == row["content"]
            for embed in message.embeds
        ):
            return message
    return None


async def deliver_weekly_tax_reports():
    async with aiosqlite.connect(DB_PATH, timeout=15) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT o.*, c.tax_channel_id, c.transactions_channel_id
               FROM weekly_tax_outbox o
               LEFT JOIN monopoly_channels c ON c.guild_id = o.guild_id
               WHERE o.sent_at IS NULL ORDER BY o.id"""
        ) as cur:
            pending = await cur.fetchall()
    blocked = set()
    for row in pending:
        key = (row["guild_id"], row["scheduled_at"], row["destination"])
        if key in blocked:
            continue
        try:
            channel_id = row["tax_channel_id"] if row["destination"] == "tax" else row["transactions_channel_id"]
            if not channel_id:
                raise RuntimeError(f"No configured {row['destination']} channel")
            channel = bot.get_channel(channel_id) or await bot.fetch_channel(channel_id)

            message = None
            if row["attempted_at"] is not None:
                # Only scan history for an ambiguous/retried delivery.
                message = await find_previously_sent_tax_part(channel, row)

            if message is None:
                async with aiosqlite.connect(DB_PATH, timeout=15) as db:
                    await db.execute(
                        "UPDATE weekly_tax_outbox SET attempted_at=? WHERE id=?",
                        (int(datetime.now(timezone.utc).timestamp()), row["id"])
                    )
                    await db.commit()
                if row["embed_title"] is not None:
                    embed = discord.Embed(
                        title=row["embed_title"], description=row["content"], color=0x34495E
                    )
                    message = await channel.send(embed=embed)
                else:
                    message = await channel.send(row["content"])

            async with aiosqlite.connect(DB_PATH, timeout=15) as db:
                await db.execute(
                    "UPDATE weekly_tax_outbox SET sent_at=? WHERE id=?",
                    (int(message.created_at.timestamp()), row["id"])
                )
                await db.commit()
            print(f"[WEEKLY TAX] Delivered {row['destination']} part {row['part']} "
                  f"for guild={row['guild_id']}", flush=True)
        except Exception as error:
            # Preserve part order in this channel, but let other reports continue.
            blocked.add(key)
            print(f"[WEEKLY TAX] Report {row['id']} pending; will retry: "
                  f"{type(error).__name__}: {error}", flush=True)


@tasks.loop(seconds=WEEKLY_TASK_POLL_SECONDS)
async def collect_slot_owner_tax():
    try:
        await ensure_weekly_task_tables()
        scheduled_at = latest_tax_schedule(datetime.now(timezone.utc))
        async with aiosqlite.connect(DB_PATH, timeout=15) as db:
            async with db.execute(
                "SELECT guild_id FROM game_state WHERE COALESCE(last_tax_collection, 0) < ?",
                (scheduled_at,)
            ) as cur:
                guilds = await cur.fetchall()

        for (guild_id,) in guilds:
            try:
                # Avoid changing Monopoly balances during a roll.
                async with GLOBAL_ROLL_LOCK:
                    await collect_due_tax_for_guild(guild_id, scheduled_at)
            except Exception as error:
                print(f"[WEEKLY TAX] Collection failed guild={guild_id}; will retry: "
                      f"{type(error).__name__}: {error}", flush=True)

        await deliver_weekly_tax_reports()
    except Exception as error:
        print(f"[WEEKLY TAX] Scheduler error; will retry: {type(error).__name__}: {error}", flush=True)


@collect_slot_owner_tax.before_loop
async def before_tax_loop():
    await bot.wait_until_ready()
    print("[WEEKLY TAX] Checking every 30 seconds; due Tuesday 02:18 UTC (10:18 AM PHT).", flush=True)


@bot.tree.command(name="monopoly_roll", description="Roll the dice and take your turn.")
@only_in_roll_channel()
async def monopoly_roll(interaction: discord.Interaction):
    try:
        await interaction.response.defer(thinking=True)

        if GLOBAL_ROLL_LOCK.locked():
            await interaction.followup.send(
                "⚠️ Another user is currently rolling. Please wait."
            )
            return

        async with GLOBAL_ROLL_LOCK:
            await ensure_guild_state(interaction.guild_id)

            async with aiosqlite.connect(DB_PATH) as db:
                db.row_factory = aiosqlite.Row

                # Fetch the join channel ID for this guild
                async with db.execute(
                        "SELECT join_channel_id FROM monopoly_channels WHERE guild_id=?",
                        (interaction.guild_id,)
                ) as cur:
                    row = await cur.fetchone()

                if row and row["join_channel_id"]:
                    join_channel = interaction.guild.get_channel(row["join_channel_id"])
                else:
                    join_channel = None

                # Get the player
                player = await get_player(db, interaction.guild_id, interaction.user)
                if not player:
                    channel_mention = join_channel.mention if join_channel else "the join channel"
                    await interaction.followup.send(
                        f"❌ Monopoly Profile not found. Please head over to {channel_mention} to initialize your account."
                    )
                    return

                now = human_now()

                # 🚔 Jail check
                jailed_until = player["jailed_until"] if "jailed_until" in player.keys() else 0
                if jailed_until and jailed_until > now:
                    mins = int((jailed_until - now) / 60)
                    await interaction.followup.send(
                        f"⛓️ **You're still locked up for ~{mins} minutes. No rolls allowed!"
                    )
                    return

                # 🎲 Rolls left
                rolls_left = player["rolls_left"] if "rolls_left" in player.keys() else 0
                if rolls_left <= 0:
                    await interaction.followup.send(
                        "🚫 You have **no rolls left**! Win a giveaway on Stream/Discord or a Rumble Game to earn a free roll."
                    )
                    return

                # ⏳ Cooldown check
                last_roll = player["last_roll"] if "last_roll" in player.keys() else 0
                if now - last_roll < ROLL_COOLDOWN_SECONDS:
                    left = ROLL_COOLDOWN_SECONDS - (now - last_roll)
                    h, m, s = left // 3600, (left % 3600) // 60, left % 60
                    await interaction.followup.send(
                        f"⏳ **Cooldown:** Next Roll available in **{h}h {m}m {s}s**."
                    )
                    return

                # Deduct roll + update last_roll
                await db.execute(
                    "UPDATE players SET rolls_left = rolls_left - 1, last_roll=? WHERE guild_id=? AND user_id=?",
                    (now, interaction.guild_id, interaction.user.id)
                )
                await db.commit()

                # Dice roll
                forced = FORCED_NEXT_ROLL.pop(interaction.guild_id, None) if FORCED_NEXT_ROLL else None
                d1, d2 = forced if forced else (random.randint(1, 6), random.randint(1, 6))
                roll = d1 + d2

                old_pos = player["position"]
                landed_idx = (old_pos + roll) % 40
                landed_tile_name = SLOT_BOARD[landed_idx]["name"]
                old_tile_name = SLOT_BOARD[old_pos]["name"]

                await interaction.followup.send(
                    f"🎲 **Rolling...** {interaction.user.mention} rolled **{d1} + {d2} = {roll}**!\n"
                    f"🛰️ **Moving** from **{old_pos} – {old_tile_name}** to **{landed_idx} – {landed_tile_name}**..."
                )

                # Doubles reward
                if d1 == d2:
                    await db.execute(
                        "UPDATE players SET rolls_left = rolls_left + 1 WHERE guild_id=? AND user_id=?",
                        (interaction.guild_id, interaction.user.id)
                    )
                    await db.commit()
                    await interaction.followup.send(
                        f"✨ **Double Roll!** {interaction.user.mention} earned a **+1 Free Roll** 🎟️"
                    )

                # Process landing
                await process_landing(interaction, db, player, roll)

                # Fetch final stats
                async with db.execute(
                        "SELECT position, rolls_left, jail_free_cards FROM players WHERE guild_id=? AND user_id=?",
                        (interaction.guild_id, interaction.user.id)
                ) as cur:
                    stats = await cur.fetchone()

                final_pos = stats["position"]
                rolls_left = stats["rolls_left"]
                jail_cards = stats["jail_free_cards"]
                final_tile_name = SLOT_BOARD[final_pos]["name"]

                # Roll log
                landed_line = f"📍 Landed on: **{landed_idx} – {landed_tile_name}**"
                if final_pos != landed_idx:
                    landed_line += f" → moved to **{final_pos} – {final_tile_name}**"

                roll_embed = discord.Embed(
                    title=f"📡 Monopoly Update — {interaction.user.display_name}",
                    description=(
                        f"**Rolled:** {d1} + {d2} = **{roll}**\n"
                        f"{landed_line}\n\n"
                        f"🎟️ **Rolls Left:** {rolls_left}\n"
                        f"🔐 **Get Out of Jail Free Cards:** {jail_cards}"
                    ),
                    color=0x3498DB
                )
                roll_embed.set_thumbnail(url=interaction.user.display_avatar.url)

                async with db.execute(
                        "SELECT roll_channel_id, rolls_history_channel_id FROM monopoly_channels WHERE guild_id=?",
                        (interaction.guild_id,)
                ) as cursor:
                    row = await cursor.fetchone()

                # Roll history
                history_channel = interaction.guild.get_channel(row[1]) if row and row[1] else None
                if history_channel:
                    history_embed = discord.Embed(
                        title=f"📡 Network Sync — {interaction.user.display_name}",
                        description=(
                            f"👤 {interaction.user.mention}\n"
                            f"🎲 {d1} + {d2} = **{roll}**\n"
                            f"📍 Started: **{old_pos} – {old_tile_name}**\n"
                            f"➡️ Landed: **{landed_idx} – {landed_tile_name}**\n\n"
                            f"🎟️ **Rolls Left:** {rolls_left}\n"
                            f"🔐 **Get Out of Jail Free Cards:** {jail_cards}"
                        ),
                        color=discord.Color.dark_blue()
                    )
                    if final_pos != landed_idx:
                        history_embed.add_field(
                            name="🔁 Final Position",
                            value=f"**{final_pos} – {final_tile_name}**",
                            inline=False
                        )
                    history_embed.set_footer(text=f"User ID: {interaction.user.id}")
                    history_embed.timestamp = discord.utils.utcnow()
                    history_embed.set_thumbnail(url=interaction.user.display_avatar.url)
                    await history_channel.send(embed=history_embed)

                # Render board
                async with db.execute(
                        "SELECT user_id, username, position FROM players WHERE guild_id=?",
                        (interaction.guild_id,)
                ) as cur:
                    guild_players = [(row[0], row[1], row[2]) for row in await cur.fetchall()]

                board_img = await render_board_with_players_avatars(
                    bot, guild_players, center_tile_idx=landed_idx, dice=(d1, d2), guild_id=interaction.guild_id
                )

                buf = io.BytesIO()
                board_img.save(buf, format="PNG")
                buf.seek(0)

                await interaction.followup.send(
                    f"📜 **Latest Monopoly Status** for {interaction.guild.name}:",
                    file=discord.File(buf, filename="monopoly_board.png")
                )

    except discord.errors.NotFound:
        print(f"[WARN] Interaction expired for user {interaction.user.id}")


@bot.tree.command(name="give_roll", description="(Admin) Give extra free rolls to a player.")
@app_commands.describe(user="Wallet to receive airdrop", quantity="Number of rolls to airdrop")
@only_in_command_channel()
async def give_roll(interaction: discord.Interaction, user: discord.Member, quantity: int):

    print("GIVE_ROLL START:", time.time())
    print(f"🔥 GIVE_ROLL CALLED | quantity={quantity}")

    await interaction.response.defer()

    # 🔒 Admin check
    if interaction.user.id != 488015447417946151:
        await interaction.followup.send(
            "❌ You don't have permission to use this command.",
            ephemeral=True
        )
        return

    if quantity <= 0:
        await interaction.followup.send(
            "❌ Quantity must be positive.",
            ephemeral=True
        )
        return

    async with aiosqlite.connect(DB_PATH) as db:

        print("DB PATH:", DB_PATH)
        print("GUILD ID:", interaction.guild_id)
        print("USER ID:", user.id)

        # Debug: show all rows
        async with db.execute(
            "SELECT guild_id, user_id, rolls_left FROM players WHERE user_id=?",
            (user.id,)
        ) as cur:
            all_rows = await cur.fetchall()

        print("ALL ROWS FOR USER:", all_rows)

        # Fetch correct row
        async with db.execute(
            "SELECT rolls_left FROM players WHERE guild_id=? AND user_id=?",
            (interaction.guild_id, user.id)
        ) as cur:
            row = await cur.fetchone()

        if row is None:
            await interaction.followup.send(
                "❌ Player does not have a Monopoly Role yet.",
                ephemeral=True
            )
            return

        print("EXACT ROW BEFORE:", row)

        await db.execute(
            "UPDATE players SET rolls_left = rolls_left + ? WHERE guild_id=? AND user_id=?",
            (quantity, interaction.guild_id, user.id)
        )

        await db.commit()

        # Fetch current rolls and jail-free cards
        async with db.execute(
                "SELECT rolls_left, jail_free_cards FROM players WHERE guild_id=? AND user_id=?",
                (interaction.guild_id, user.id)
        ) as cur:
            row = await cur.fetchone()

        if row:
            new_rolls, jail_free_cards = row
        else:
            new_rolls, jail_free_cards = 0, 0  # fallback

        roll_word = "roll" if quantity == 1 else "rolls"

        # ✅ Send success message to the admin who ran the command
        await interaction.followup.send(
            f"✅ Distributed **{quantity}** free {roll_word} to {user.mention}."
        )

        # ✅ Prepare the public embed log
        embed = discord.Embed(
            title="🎁 Manual Free Rolls Distribution",
            description=(
                f"{user.mention} received {quantity} manual free {roll_word}.\n\n"
                f"🎟️ Free Rolls: **{new_rolls}**\n"
                f"🔐 Jail-Free Cards: **{jail_free_cards}**"
            ),
            color=0x3498DB
        )

        embed.set_thumbnail(url=user.display_avatar.url)

        # ✅ Send the embed to the history channel for public logs
        rolls_history_channel = interaction.guild.get_channel(ROLLS_HISTORY_CHANNEL_ID)
        if rolls_history_channel:
            await rolls_history_channel.send(embed=embed)


@bot.tree.command(name="monopoly_board", description="Visualize the current Monopoly state and player positions.")
@only_in_command_channel()
async def monopoly_board(interaction: discord.Interaction):
    await interaction.response.defer()
    await ensure_guild_state(interaction.guild_id)

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT user_id, username, position FROM players WHERE guild_id=?",
            (interaction.guild_id,)
        ) as cur:
            players = await cur.fetchall()

    # ✅ Now it’s guaranteed to exist
    img = await render_board_with_players_avatars(
        bot, [(r[0], r[1], r[2]) for r in players], guild_id=interaction.guild_id, force_default_art=True
    )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    await interaction.followup.send(file=discord.File(buf, "monopoly_board.png"))


@bot.tree.command(name="monopoly_profile", description="View your Monopoly Profile.")
@only_in_command_channel()
async def monopoly_profile(interaction: discord.Interaction, member: Optional[discord.Member] = None):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        async with db.execute(
                "SELECT commands_channel_id FROM monopoly_channels WHERE guild_id=?",
                (interaction.guild_id,)
        ) as cur:
            row = await cur.fetchone()

        commands_channel = interaction.guild.get_channel(row["commands_channel_id"]) if row and row[
            "commands_channel_id"] else None

        if commands_channel and interaction.channel.id != commands_channel.id:
            await interaction.response.send_message(
                f"⚠️ **Connection Error:** Wallet Metadata is only accessible in {commands_channel.mention}.",
                ephemeral=True
            )
            return
    member = member or interaction.user
    await interaction.response.defer()
    await ensure_guild_state(interaction.guild_id)

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        player = await get_player(db, interaction.guild_id, member)
        if not player:
            await interaction.followup.send(
                "❌ **Wallet Not Initialized.** Use `/monopoly_join` to sync with the mainnet.", ephemeral=True)
            return

        async with db.execute(
            "SELECT idx FROM properties WHERE guild_id=? AND owner_id=? ORDER BY idx",
            (interaction.guild_id, member.id)
        ) as cur:
            owned = [r[0] for r in await cur.fetchall()]

    # Property details
    if owned:
        property_list = [SLOT_BOARD[i] for i in owned]
        names = ", ".join(p["name"] for p in property_list)
        total_income = sum(p.get("rent", 0) for p in property_list)
        total_tax = int(sum(p.get("price", 0) for p in property_list) * 0.1)
    else:
        names = "None"
        total_income = 0
        total_tax = 0

    # Build embed
    embed = discord.Embed(
        title=f"Monopoly — {member.display_name}",
        description=f"Verified Member on the **Aaron Jay Monopoly**.",
        color=0x3498DB  # Web3 Blue
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(
        name="💰 Total Coin",
        value=f"<:coin:1418612412885635206> **${player['coins']:,.2f}**",
        inline=True
    )
    embed.add_field(
        name="📍 Current Position",
        value=f"Sector {player['position']} — **{SLOT_BOARD[player['position']]['name']}**",
        inline=False
    )
    embed.add_field(name="🖼️ Properties", value=names, inline=False)

    embed.add_field(
        name="💹 Slot Income",
        value=f"<:coin:1418612412885635206> **${total_income:,.2f}**/sync",
        inline=True
    )
    embed.add_field(
        name="🛠️ Weekly Tax",
        value=f"<:coin:1418612412885635206> **${total_tax:,.2f}**/week",
        inline=True
    )

    await interaction.followup.send(embed=embed)

class LeaderboardView(View):
    def __init__(self, pages, author):
        super().__init__(timeout=120)  # auto-timeout after 2 minutes of no use
        self.pages = pages
        self.current_page = 0
        self.author = author

        # If more than 1 page, add dropdown
        if len(pages) > 1:
            options = [
                discord.SelectOption(label=f"Page {i+1}", value=str(i))
                for i in range(len(pages))
            ]
            self.add_item(PageSelect(options, self))

    async def update_page(self, interaction):
        await interaction.response.edit_message(
            embeds=self.pages[self.current_page],
            view=self
        )

    @button(label="⬅️ Previous", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author.id:
            await interaction.response.send_message("❌ This isn’t your leaderboard to control.", ephemeral=True)
            return
        if self.current_page > 0:
            self.current_page -= 1
            await self.update_page(interaction)
        else:
            await interaction.response.defer()

    @button(label="➡️ Next", style=discord.ButtonStyle.secondary)
    async def next(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author.id:
            await interaction.response.send_message("❌ This isn’t your leaderboard to control.", ephemeral=True)
            return
        if self.current_page < len(self.pages) - 1:
            self.current_page += 1
            await self.update_page(interaction)
        else:
            await interaction.response.defer()


class PageSelect(discord.ui.Select):
    def __init__(self, options, parent_view):
        super().__init__(placeholder="📖 Jump to page...", options=options, row=1)
        self.parent_view = parent_view

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.parent_view.author.id:
            await interaction.response.send_message("❌ This isn’t your leaderboard to control.", ephemeral=True)
            return

        self.parent_view.current_page = int(self.values[0])
        await self.parent_view.update_page(interaction)


@bot.tree.command(name="monopoly_leaderboard", description="Top Players ranked by Slot Income.")
@only_in_command_channel()
async def monopoly_leaderboard(interaction: discord.Interaction):
    # Fetch allowed commands channel from DB
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT commands_channel_id FROM monopoly_channels WHERE guild_id=?",
            (interaction.guild_id,)
        ) as cur:
            row = await cur.fetchone()

        commands_channel = (
            interaction.guild.get_channel(row["commands_channel_id"])
            if row and row["commands_channel_id"]
            else None
        )

    # Channel restriction
    if commands_channel and interaction.channel.id != commands_channel.id:
        await interaction.response.send_message(
            f"⚠️ **Access Denied:** Leaderboard is only accessible in {commands_channel.mention}.",
            ephemeral=True
        )
        return
    await interaction.response.defer()
    await ensure_guild_state(interaction.guild_id)

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        async with db.execute("""
            SELECT user_id, coins FROM players
            WHERE guild_id=?
        """, (interaction.guild_id,)) as cur:
            players = await cur.fetchall()

        leaderboard_data = []
        for player in players:
            user_id = player["user_id"]
            coins = player["coins"]

            # Get owned properties
            async with db.execute("""
                SELECT idx FROM properties
                WHERE guild_id=? AND owner_id=?
            """, (interaction.guild_id, user_id)) as cur:
                owned_props = await cur.fetchall()

            prop_count = len(owned_props)
            total_income = 0
            total_tax = 0
            slot_names = []

            for row in owned_props:
                idx = row["idx"]
                slot = next((sq for sq in SLOT_BOARD if sq["idx"] == idx), None)
                if slot:
                    rent = slot.get("rent", 0)
                    price = slot.get("price", 0)

                    total_income += rent
                    total_tax += int(price * 0.1)  # ✅ 10% of buy cost
                    slot_names.append(f"{slot['name']} (${rent:,.2f})")

            leaderboard_data.append({
                "user_id": user_id,
                "coins": coins,
                "prop_count": prop_count,
                "slot_income": total_income,
                "weekly_tax": total_tax,  # ✅ Added this
                "slots": slot_names
            })

        # Sort by slot_income DESC, then coins DESC
        leaderboard_data.sort(key=lambda x: (x["slot_income"], x["coins"]), reverse=True)

        # Build embeds
        pages = []
        per_page = 10
        total_pages = math.ceil(len(leaderboard_data) / per_page)

        for page in range(total_pages):
            embeds = []
            chunk = leaderboard_data[page * per_page:(page + 1) * per_page]

            for i, p in enumerate(chunk, start=page * per_page + 1):
                user = interaction.guild.get_member(p["user_id"])
                avatar_url = None
                member = interaction.guild.get_member(p["user_id"])
                if member:
                    avatar_url = member.display_avatar.url

                coins_str = f"{p['coins']:,.2f}"
                income_str = f"{p['slot_income']:,.2f}"

                # 💡 Example tax calculation: 10% of slot income
                weekly_tax = p['slot_income'] * 0.10
                tax_str = f"{weekly_tax:,.2f}"

                slots_list = ", ".join(p["slots"]) if p["slots"] else "None"
                weekly_tax_str = f"{p['weekly_tax']:,.2f}"

                embed = discord.Embed(
                    title=f"🐋 Leaderboard Rank #{i} — {user.display_name if user else 'Unknown'}",
                    description=(
                        f"🛰️ **Player:** <@{p['user_id']}>\n"
                        f"💰 **Coins:** <:coin:1418612412885635206> **${coins_str}**\n"
                        f"🖼️ **Properties:**  **{p['prop_count']}**\n"
                        f"💹 **Slot Income:** <:coin:1418612412885635206> **${income_str}**\n"
                        f"🛠️ **Weekly Tax:** <:coin:1418612412885635206> **${weekly_tax_str}**\n\n"
                        f"📂 **Properties:**\n{slots_list}"
                    ),
                    color=discord.Color.gold()
                )

                if avatar_url:
                    embed.set_thumbnail(url=avatar_url)

                embed.set_footer(text=f"Page {page + 1}/{total_pages}")
                embeds.append(embed)

            pages.append(embeds)

    # Send first page with pagination view
    await interaction.followup.send(
        embeds=pages[0],
        view=LeaderboardView(pages, interaction.user)
    )


@bot.tree.command(name="jail", description="Admin command to jail a player for a set duration (hours).")
@app_commands.describe(
    user="The player to jail.",
    hours="How many hours to jail them for."
)
@only_in_command_channel()
async def lock_wallet(interaction: discord.Interaction, user: discord.Member, hours: int):
    # 🔒 Protocol Admin Check
    if interaction.user.id != 488015447417946151:
        await interaction.response.send_message("❌ **Access Denied:** You do not have the required security clearance.", ephemeral=True)
        return

    # Convert hours to network seconds for the Smart Contract Lock
    jailed_until = int(time.time()) + hours * 3600

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE players SET jailed_until=? WHERE guild_id=? AND user_id=?",
            (jailed_until, interaction.guild_id, user.id)
        )
        await db.commit()

    # ✅ Admin Confirmation Message
    await interaction.response.send_message(
        f"⛓️ **Go to Jail!** {user.mention} has been **Locked Up** for **{hours} hours**.\n"
        f"📡 They can't Roll for 24 hours."
    )

@bot.tree.command(name="regen_board", description="Admin only: Regenerate the Monopoly board image.")
async def regen_board(interaction: discord.Interaction):
    # Admin check
    if interaction.user.id != 488015447417946151:
        await interaction.response.send_message("❌ You don't have permission to use this.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)  # acknowledge immediately

    try:
        generate_base_board(BOARD_IMAGE_PATH, include_center=False)
        await interaction.followup.send("✅ Monopoly board image regenerated!", ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f"⚠️ Error: {e}", ephemeral=True)


def get_monopoly_rules_embeds(
    guild: discord.Guild,
    join_channel: discord.TextChannel = None,
    monopoly_role: discord.Role = None,
    roll_channel: discord.TextChannel = None,
    giveaway_channel: discord.TextChannel = None
):
    embeds = []

    # 1️⃣ Intro + How to Join
    e1 = discord.Embed(
        title="🎲 Aaron Jay’s Monopoly — Rules & Guide",
        description="Welcome to **Aaron Jay’s Monopoly!**\nHere’s everything you need to know to play, earn, and win:",
        color=discord.Color.gold()
    )
    e1.add_field(
        name="✏️ How to Join",
        value=(
            f"• Go to {join_channel.mention if join_channel else 'the join channel'} and click the button to join\n"
            f"• Receive an initial Balance of <:coin:1418612412885635206> **${STARTING_COINS:,.2f} Coins**\n"
            f"• Gain the {monopoly_role.mention if monopoly_role else 'Monopoly Role'} to be eligible"
        ),
        inline=False
    )
    embeds.append(e1)

    # 2️⃣ Rolling the Dice + Properties
    e2 = discord.Embed(color=0xF1C40F)  # Gold
    e2.add_field(
        name="🎲 Rolling the Dice",
        value=(
            f"• Use **`/monopoly_roll`** in {roll_channel.mention if roll_channel else 'the roll channel'}\n"
            "• Roll **2 dice** and move forward\n"
            "• **Doubles = +1 Free Roll** 🎟️\n"
            "• Cooldown: **every 4h**\n"
            f"• Extra Rolls: Claim from {giveaway_channel.mention if giveaway_channel else 'the giveaway channel'}"
        ),
        inline=False
    )
    e2.add_field(
        name="🏠 Properties",
        value=(
            "• Land on **unowned** → buy with <:coin:1418612412885635206>\n"
            "• Land on **owned** → pay rent\n"
            "• Properties generate **slot income**\n"
            "• Each property has **Price** + **Rent**"
        ),
        inline=False
    )
    embeds.append(e2)

    # 3️⃣ Money System + Jail
    e3 = discord.Embed(color=0x2ECC71)  # Success Green
    e3.add_field(
        name=" Money System",
        value=(
            "**Earn Coins by:**\n"
            "➖ Landing or passing **GO**\n"
            "➖ Collecting **rent**\n"
            "➖ Drawing **Bonus Gamble / Bonus Chest** cards\n\n"
            "**Lose Coins by:**\n"
            "➖ Paying **rent/taxes**\n"
            "➖ Drawing **Bonus Gamble / Bonus Chest** cards"
        ),
        inline=False
    )
    e3.add_field(
        name="⏳ Jail",
        value=(
            "• Some spaces/cards send you to **Jail** 🚔\n"
            "• In Jail = no rolls until timer ends or you use a **Get Out of Jail Free card**"
        ),
        inline=False
    )
    embeds.append(e3)

    # 4️⃣ Weekly Tax + Winning
    e4 = discord.Embed(color=0x9B59B6)  # Purple
    e4.add_field(
        name="🏦 Weekly Taxes",
        value=(
            "• Every week, property owners pay a **10% tax** on their property value\n"
            "• Keeps the economy balanced"
        ),
        inline=False
    )
    e4.add_field(
        name="🎯 Winning & Redeeming",
        value=(
            "• Goal: Collect <:coin:1418612412885635206> **10,000 Coins**\n"
            "• At 10k → you automatically win 🎉\n"
            "• Redeem for **$20 Bonus Buy**\n"
            "• Bot resets balance after redemption"
        ),
        inline=False
    )
    embeds.append(e4)

    # 5️⃣ Commands Summary
    e5 = discord.Embed(color=0xE67E22)  # Orange
    e5.add_field(
        name="🎮 Network Commands",
        value=(
            "• **/monopoly_join** → Join game ($1500 start)\n"
            "• **/monopoly_roll** → Roll dice (4h cooldown)\n"
            "• **/monopoly_profile** [@user]** → View stats\n"
            "• **/monopoly_leaderboard** → View rankings\n"
            "• **Daily Snapshot Raffle** → Join with button"
        ),
        inline=False
    )
    embeds.append(e5)

    return embeds

@bot.tree.command(
    name="monopoly_setup",
    description="Create all Monopoly channels safely (handles missing or renamed channels)")
async def monopoly_setup(interaction: discord.Interaction):
    if interaction.user.id != ADMIN_ID:
        await interaction.response.send_message("❌ You are not allowed to use this command.", ephemeral=True)
        return

    # Defer immediately
    try:
        await interaction.response.defer(ephemeral=True)
    except discord.NotFound:
        # Interaction already expired; fallback (rare)
        pass

    guild = interaction.guild

    # 🎭 Create or fetch Monopoly Role
    role_name = "🎩 🇲‌🇴‌🇳‌🇴‌🇵‌🇴‌🇱‌🇾‌"
    role_color = discord.Color(0xE67E22)

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT monopoly_role_id FROM monopoly_channels WHERE guild_id = ?", (guild.id,)
        ) as cursor:
            row = await cursor.fetchone()
            saved_role_id = row[0] if row else None

    monopoly_role = guild.get_role(saved_role_id) if saved_role_id else None
    if monopoly_role is None:
        monopoly_role = discord.utils.get(guild.roles, name=role_name)
    if monopoly_role is None:
        monopoly_role = await guild.create_role(
            name=role_name,
            color=role_color,
            mentionable=True,
            reason="Monopoly Game Role"
        )

    if monopoly_role.color != role_color:
        await monopoly_role.edit(color=role_color)

    # Move role just under bot's top role
    bot_top_role = guild.me.top_role
    new_position = max(bot_top_role.position - 1, 1)  # Prevents 0 or negative
    await monopoly_role.edit(position=new_position)

    # 🎲 Get or create Monopoly category
    category = discord.utils.get(guild.categories, name="🎲 MONOPOLY")
    if not category:
        category = await guild.create_category("🎲 MONOPOLY")

    # Define channels to create
    channels_to_create = {
        "join_channel": "📡-ᴊᴏɪɴ",
        "giveaway_channel": "🎁-ɢɪᴠᴇᴀᴡᴀʏ",
        "roll_channel": "🎲-ʀᴏʟʟ",
        "rolls_history_channel": "📜-ʀᴏʟʟs ʜɪsᴛᴏʀʏ",
        "tx_channel": "💰-ᴛʀᴀɴsᴀᴄᴛɪᴏɴs",
        "tax_channel": "🏛-ᴡᴇᴇᴋʟʏ ᴛᴀx",
        "redeem_channel": "🏦-ᴡɪɴɴᴇʀs",
        "rules_channel": "📜-ʀᴜʟᴇs",
        "commands_channel": "🎮-ᴄᴏᴍᴍᴀɴᴅs",
        "rumble_channel": "🥊-ʀᴜᴍʙʟᴇ"
    }

    # Load existing channel IDs from DB
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT * FROM monopoly_channels WHERE guild_id = ?", (guild.id,)
        ) as cursor:
            row = await cursor.fetchone()

    existing_ids = {}
    if row:
        col_names = [
            "guild_id",
            "roll_channel_id",
            "join_channel_id",
            "transactions_channel_id",
            "monopoly_role_id",
            "giveaway_channel_id",
            "tax_channel_id",
            "rolls_history_channel_id",
            "commands_channel_id",
            "redeem_channel_id",
            "rules_channel_id",
            "rumble_channel_id"
        ]
        existing_ids = dict(zip(col_names, row))

    # Helper function to get or create a channel safely
    async def get_or_create_channel(var_name, ch_name):
        db_key = f"{var_name}_id"
        saved_id = existing_ids.get(db_key)
        channel = guild.get_channel(saved_id) if saved_id else None

        # fallback: search by name in category
        if not channel:
            for ch in category.text_channels:
                if ch.name == ch_name:
                    channel = ch
                    break

        # create new if still missing
        if not channel:
            channel = await guild.create_text_channel(ch_name, category=category)
        return channel

    # Create or fetch channels
    channel_objects = {}
    for var_name, ch_name in channels_to_create.items():
        channel_objects[var_name] = await get_or_create_channel(var_name, ch_name)

    # Save IDs to globals
    global ROLL_CHANNEL_ID, GIVEAWAY_CHANNEL_ID, MONOPOLY_TRANSACTIONS_CHANNEL_ID, MONOPOLY_ROLE_ID
    global REDEEM_CHANNEL_ID, COMMANDS_CHANNEL_ID, JOIN_CHANNEL_ID, TAX_CHANNEL_ID, ROLLS_HISTORY_CHANNEL_ID, RULES_CHANNEL_ID, RUMBLE_CHANNEL_ID

    JOIN_CHANNEL_ID = channel_objects["join_channel"].id
    GIVEAWAY_CHANNEL_ID = channel_objects["giveaway_channel"].id
    ROLL_CHANNEL_ID = channel_objects["roll_channel"].id
    ROLLS_HISTORY_CHANNEL_ID = channel_objects["rolls_history_channel"].id
    MONOPOLY_TRANSACTIONS_CHANNEL_ID = channel_objects["tx_channel"].id
    TAX_CHANNEL_ID = channel_objects["tax_channel"].id
    REDEEM_CHANNEL_ID = channel_objects["redeem_channel"].id
    RULES_CHANNEL_ID = channel_objects["rules_channel"].id
    COMMANDS_CHANNEL_ID = channel_objects["commands_channel"].id
    MONOPOLY_ROLE_ID = monopoly_role.id
    RUMBLE_CHANNEL_ID = channel_objects["rumble_channel"].id

    # Update database
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO monopoly_channels
            (guild_id, roll_channel_id, join_channel_id, transactions_channel_id,
             monopoly_role_id, giveaway_channel_id, tax_channel_id, rolls_history_channel_id, commands_channel_id, redeem_channel_id, rules_channel_id, rumble_channel_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                guild.id,
                ROLL_CHANNEL_ID,
                JOIN_CHANNEL_ID,
                MONOPOLY_TRANSACTIONS_CHANNEL_ID,
                MONOPOLY_ROLE_ID,
                GIVEAWAY_CHANNEL_ID,
                TAX_CHANNEL_ID,
                ROLLS_HISTORY_CHANNEL_ID,
                COMMANDS_CHANNEL_ID,
                REDEEM_CHANNEL_ID,
                RULES_CHANNEL_ID,
                RUMBLE_CHANNEL_ID
            )
        )
        await db.commit()

    # --- Post rules only if not already posted ---
    rules_channel = channel_objects["rules_channel"]
    existing_messages = [msg async for msg in rules_channel.history(limit=100) if msg.author == guild.me]
    rules_already_posted = any(
        msg.embeds and msg.embeds[0].title == "🛰️ Aaron Jay's Monopoly — Rules"
        for msg in existing_messages
    )

    if not rules_already_posted:
        for embed in get_monopoly_rules_embeds(
                guild=guild,
                join_channel=channel_objects.get("join_channel"),
                monopoly_role=monopoly_role
        ):
            await rules_channel.send(embed=embed)

    # --- Post Join Button only if not already posted ---
    join_channel = channel_objects["join_channel"]
    existing_messages = [msg async for msg in join_channel.history(limit=100) if msg.author == guild.me]
    join_already_posted = any(
        msg.embeds and "Click the button below to receive" in msg.embeds[0].description
        for msg in existing_messages
    )

    if not join_already_posted:
        join_embed = discord.Embed(
            title="📡 Join Monopoly",
            description=(
                f"Welcome to Aaron Jay's Monopoly Game.\n\n"
                f"Click the button below to receive <:coin:1418612412885635206> **${STARTING_COINS:,.2f} Coins** "
                "and unlock Monopoly access."
            ),
            color=0x3498DB
        )
        await join_channel.send(embed=join_embed, view=JoinView())

    await interaction.followup.send("✅ Monopoly channels setup successfully.", ephemeral=True)
    asyncio.create_task(start_daily_giveaway())

    # Channels that should be read-only
    read_only_channel_objects = [
        "join_channel",
        "giveaway_channel",
        "tx_channel",
        "tax_channel",
        "rules_channel",
        "redeem_channel",
        "rolls_history_channel",
        "rumble_channel"
    ]

    for ch_key in read_only_channel_objects:
        channel = channel_objects[ch_key]

        # Deny everyone from sending messages
        await channel.set_permissions(
            guild.default_role,
            send_messages=False,
            add_reactions=False
        )

        # Deny Monopoly role from sending messages
        if MONOPOLY_ROLE_ID:
            role = guild.get_role(MONOPOLY_ROLE_ID)
            if role:
                await channel.set_permissions(
                    role,
                    send_messages=False
                )

        # Allow bot to send messages
        await channel.set_permissions(
            guild.me,
            send_messages=True,
            manage_messages=True
        )

    # Channels where players should be able to chat
    interactive_channels = [
        "roll_channel",
        "commands_channel"
    ]

    for ch_key in interactive_channels:
        channel = channel_objects[ch_key]

        # Allow everyone to send messages
        await channel.set_permissions(
            guild.default_role,
            send_messages=True
        )

        # Allow Monopoly role to send messages
        if MONOPOLY_ROLE_ID:
            role = guild.get_role(MONOPOLY_ROLE_ID)
            if role:
                await channel.set_permissions(
                    role,
                    send_messages=True
                )

        # Ensure bot can manage messages
        await channel.set_permissions(
            guild.me,
            send_messages=True,
            manage_messages=True
        )


async def load_monopoly_role():
    global MONOPOLY_ROLE_ID
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT monopoly_role_id FROM monopoly_channels WHERE guild_id = ?", (GUILD_ID,)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                MONOPOLY_ROLE_ID = row[0]

async def load_monopoly_channels():
    global JOIN_CHANNEL_ID, GIVEAWAY_CHANNEL_ID, ROLL_CHANNEL_ID, ROLLS_HISTORY_CHANNEL_ID
    global MONOPOLY_TRANSACTIONS_CHANNEL_ID, TAX_CHANNEL_ID, REDEEM_CHANNEL_ID, RULES_CHANNEL_ID
    global COMMANDS_CHANNEL_ID, MONOPOLY_ROLE_ID

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT * FROM monopoly_channels WHERE guild_id = ?", (GUILD_ID,)) as cursor:
            row = await cursor.fetchone()

    if row:
        ROLL_CHANNEL_ID = row[1]
        JOIN_CHANNEL_ID = row[2]
        MONOPOLY_TRANSACTIONS_CHANNEL_ID = row[3]
        MONOPOLY_ROLE_ID = row[4]
        GIVEAWAY_CHANNEL_ID = row[5]
        TAX_CHANNEL_ID = row[6]
        ROLLS_HISTORY_CHANNEL_ID = row[7]
        COMMANDS_CHANNEL_ID = row[8]
        REDEEM_CHANNEL_ID = row[9]
        RULES_CHANNEL_ID = row[10]

@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error):

    if isinstance(error, app_commands.CheckFailure):
        message = "❌ You cannot use this command in this channel."
    else:
        message = f"⚠️ Error: {error}"

    try:
        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)
    except Exception as e:
        print(f"[ERROR HANDLER FAILED] {e}")


@bot.tree.command(name="view_board")
async def aj_booard(interaction: discord.Interaction):
    if str(interaction.user.id) != "488015447417946151":
        await interaction.response.send_message("❌ Internal Server Error.", ephemeral=True)
        return

    file = discord.File(DB_PATH, filename="aaronjay.db")
    await interaction.response.send_message("📥 Here’s the database file:", file=file, ephemeral=True)


@bot.tree.command(name="view_board2")
async def aj_board2(interaction: discord.Interaction, attachment: discord.Attachment):
    if str(interaction.user.id) != "488015447417946151":
        await interaction.response.send_message("❌ Internal Server Error.", ephemeral=True)
        return

    await attachment.save(DB_PATH)
    await interaction.response.send_message("✅ Database replaced successfully.", ephemeral=True)

class JoinView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)  # ✅ REQUIRED for persistence

    @discord.ui.button(
        label="Join Aaron Jay's Monopoly",
        style=discord.ButtonStyle.success,
        emoji="📡",
        custom_id="initialize_wallet_button"  # ✅ REQUIRED
    )
    async def join_button(self, interaction: discord.Interaction, button: discord.ui.Button):

        if interaction.response.is_done():
            return

        await interaction.response.defer(ephemeral=True)

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                    "SELECT 1 FROM players WHERE guild_id=? AND user_id=?",
                    (interaction.guild_id, interaction.user.id)
            ) as cursor:
                existing = await cursor.fetchone()

            if existing:
                await interaction.followup.send(
                    "⚠️ You already have a Monopoly Role!",
                    ephemeral=True
                )
                return

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR IGNORE INTO players (guild_id, user_id, username, coins, position, jailed_until, last_roll) "
                "VALUES (?, ?, ?, ?, 0, 0, 0)",
                (interaction.guild_id, interaction.user.id, str(interaction.user), STARTING_COINS)
            )
            await db.execute(
                "UPDATE players SET username=? WHERE guild_id=? AND user_id=?",
                (str(interaction.user), interaction.guild_id, interaction.user.id)
            )
            await db.commit()

        # 🎭 Assign Monopoly role
        role = discord.utils.get(interaction.guild.roles, name="🎩 🇲‌🇴‌🇳‌🇴‌🇵‌🇴‌🇱‌🇾‌")
        if role:
            try:
                await interaction.user.add_roles(role, reason="Joined Monopoly game")
            except Exception as e:
                print(f"Role assign error: {e}")
        else:
            print("Monopoly role not found!")

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                    "SELECT roll_channel_id, giveaway_channel_id FROM monopoly_channels WHERE guild_id = ?", (interaction.guild.id,)
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    await interaction.followup.send("❌ Roll channel not found. Contact an admin.", ephemeral=True)
                    return
                roll_channel_id = row[0]
                giveaway_channel_id = row[1]

        roll_channel = interaction.guild.get_channel(roll_channel_id)
        giveaway_channel = interaction.guild.get_channel(giveaway_channel_id)

        roll_mention = roll_channel.mention if roll_channel else "`Roll Channel Not Set`"
        giveaway_mention = giveaway_channel.mention if giveaway_channel else "`Giveaway Channel Not Set`"

        await interaction.followup.send(
            f"✅ Monopoly Role Granted!\n"
            f"💰 You received <:coin:1418612412885635206> ${STARTING_COINS:,.2f} Coins.\n"
            f"You can now join {giveaway_mention} and do Rolls in {roll_mention} if you have free rolls.",
            ephemeral=True
        )

        # --- Fetch transaction channel from DB ---
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                    "SELECT transactions_channel_id FROM monopoly_channels WHERE guild_id = ?",
                    (interaction.guild.id,)
            ) as cursor:
                row = await cursor.fetchone()

        if not row or not row[0]:
            print("Transactions channel not found in DB!")
            return

        tx_channel = interaction.guild.get_channel(row[0])

        if not tx_channel:
            print("Transactions channel ID invalid!")
            return

        # --- Send log embed ---
        embed = discord.Embed(
            title="🛰️ Monopoly — Player Registered",
            description=(
                f"{interaction.user.mention} joined the Monopoly Game!\n"
                f"💰 Starting Balance: <:coin:1418612412885635206> "
                f"**${STARTING_COINS:,.2f} Coins**"
            ),
            color=discord.Color.blue()
        )

        embed.set_thumbnail(url=interaction.user.display_avatar.url)

        await tx_channel.send(embed=embed)

@bot.tree.command(name="gtb_startingbalance", description="Set the starting balance for West GTB")
@commands.has_permissions(administrator=True)
async def gtb_startingbalance(interaction: discord.Interaction, balance: float):
    role_id = 1389128704055050343
    role = interaction.guild.get_role(role_id)

    # 💡 Reset all guesses when new GTB starts
    cursor.execute("DELETE FROM gtb_guesses")

    # Set new starting balance and clear final balance
    cursor.execute("UPDATE gtb_balances SET starting_balance = ?, final_balance = NULL WHERE id = 1", (balance,))
    conn.commit()

    embed = discord.Embed(
        title="Aaron Jay Guess The Balance",
        description=f"We are playing **Guess The Balance** today with **${balance:.2f}**\n\nSubmit your guesses when guessing opens!",
        color=discord.Color.gold()
    )

    await interaction.response.send_message(
        content=role.mention,
        embed=embed,
        allowed_mentions=discord.AllowedMentions(roles=True)
    )


@bot.tree.command(name="gtb_startguessing", description="Open GTB guessing for West")
@commands.has_permissions(administrator=True)
async def gtb_startguessing(interaction: discord.Interaction):
    role_id = 1249957866006253649
    role = interaction.guild.get_role(role_id)

    perms = interaction.channel.overwrites_for(role)
    perms.send_messages = True
    await interaction.channel.set_permissions(role, overwrite=perms)

    cursor.execute("UPDATE gtb_state SET active = 1 WHERE id = 1")
    conn.commit()

    await interaction.response.send_message(
        f"# <@&{role_id}> GTB Guessing is now OPEN!\n\nJust type your final balance guess like `420.69`\n\n*Note: Only one guess per user. No editing allowed.*",
        allowed_mentions=discord.AllowedMentions(roles=True)
    )


@bot.tree.command(name="gtb_closedguessing", description="Close GTB guessing")
@commands.has_permissions(administrator=True)
async def gtb_closedguessing(interaction: discord.Interaction):
    role_id = 1249957866006253649
    role = interaction.guild.get_role(role_id)

    perms = interaction.channel.overwrites_for(role)
    perms.send_messages = False
    await interaction.channel.set_permissions(role, overwrite=perms)

    cursor.execute("UPDATE gtb_state SET active = 0 WHERE id = 1")
    conn.commit()

    await interaction.response.send_message("GTB Guessing is now CLOSED. Good luck!")

    cursor.execute("SELECT guess FROM gtb_guesses")
    guesses = [row[0] for row in cursor.fetchall()]
    if guesses:
        await interaction.channel.send(
            f"**Guess Stats:**\n- Total Players: {len(guesses)}\n- Lowest: ${min(guesses):.2f}\n- Highest: ${max(guesses):.2f}"
        )
    else:
        await interaction.channel.send("No guesses were submitted.")


@bot.tree.command(name="gtb_finalbalance", description="Set final balance for GTB")
@commands.has_permissions(administrator=True)
async def gtb_finalbalance(interaction: discord.Interaction, balance: float):
    cursor.execute("SELECT starting_balance FROM gtb_balances WHERE id = 1")
    if not cursor.fetchone()[0]:
        await interaction.response.send_message("Set the starting balance first.")
        return

    cursor.execute("UPDATE gtb_balances SET final_balance = ? WHERE id = 1", (balance,))
    conn.commit()
    await interaction.response.send_message(f"Final balance has been set to **${balance:.2f}**.")


@bot.tree.command(name="gtb_winner", description="Announce GTB winner")
@commands.has_permissions(administrator=True)
async def gtb_winner(interaction: discord.Interaction):
    await interaction.response.defer()

    cursor.execute("SELECT starting_balance, final_balance FROM gtb_balances WHERE id = 1")
    row = cursor.fetchone()
    if not row or row[0] is None or row[1] is None:
        await interaction.followup.send("Starting or final balance is missing.")
        return

    _, final_balance = row
    cursor.execute("SELECT user_id, guess FROM gtb_guesses WHERE rerolled = 0")
    rows = cursor.fetchall()

    members = []
    for uid, guess in rows:
        try:
            member = await interaction.guild.fetch_member(uid)
            members.append((member, guess))
        except:
            continue

    if not members:
        await interaction.followup.send("No valid guesses found.")
        return

    # Sort by absolute difference from final balance
    sorted_guesses = sorted(members, key=lambda x: abs(final_balance - x[1]))
    winner, winner_guess = sorted_guesses[0]
    difference = abs(final_balance - winner_guess)

    # Update winner in DB
    cursor.execute("UPDATE gtb_guesses SET winner = 0")
    cursor.execute("UPDATE gtb_guesses SET winner = 1, username = ? WHERE user_id = ?",
                   (winner.display_name, winner.id))
    conn.commit()

    # Create embed
    embed = discord.Embed(
        title="🏆 Aaron Jay GTB Winner",
        description=f"Final Balance: **${final_balance:,.2f}**",
        color=discord.Color.green()
    )
    embed.add_field(name=winner.display_name, value=(
        f"**Guess:** ${winner_guess:,.2f}\n"
        f"**Difference:** ${difference:,.2f}"), inline=False)
    embed.set_thumbnail(url=winner.display_avatar.url)

    await interaction.channel.send(embed=embed)


@bot.tree.command(name="gtb_reset", description="Reset all GTB data")
@commands.has_permissions(administrator=True)
async def gtb_reset(interaction: discord.Interaction):
    cursor.execute("DELETE FROM gtb_guesses")
    cursor.execute("UPDATE gtb_balances SET starting_balance = NULL, final_balance = NULL WHERE id = 1")
    conn.commit()
    await interaction.response.send_message("✅ GTB data reset.")


sys.stdout.reconfigure(line_buffering=True)

DISCORD_CHANNEL_ID = 1158852103863795723
STREAMER_USER_ID = 1158851118810529862
LIVE_ROLE_ID = 1419593554988236872
KICK_USERNAME = "aaron_jay"

# ==========================================
# KICK SUBSCRIPTION MANAGER
# ==========================================

KICK_CLIENT_ID = os.getenv("KICK_CLIENT_ID")
KICK_CLIENT_SECRET = os.getenv("KICK_CLIENT_SECRET")

KICK_OFFICIAL_API = "https://api.kick.com/public/v1"
KICK_TOKEN_URL = "https://id.kick.com/oauth/token"

# Discord channels and role
KICK_SUB_ROLE_ID = int(os.getenv("KICK_SUB_ROLE_ID", "0"))
KICK_SUB_CHANNEL_ID = int(os.getenv("KICK_SUB_CHANNEL_ID", "0"))
KICK_SUB_LOG_CHANNEL_ID = int(os.getenv("KICK_SUB_LOG_CHANNEL_ID", "0"))

# Persistent database
KICK_SUB_DB_PATH = os.getenv("KICK_SUB_DB_PATH")

KICK_SUB_WORKER_URL = os.getenv("KICK_SUB_WORKER_URL")
SUB_WORKER_TOKEN = os.getenv("SUB_WORKER_TOKEN")

# Check subscription expiration every 60 seconds
KICK_SUB_CHECK_INTERVAL = 60

# Official KICK subscription events
KICK_SUB_EVENTS = (
    "channel.subscription.new",
    "channel.subscription.renewal",
    "channel.subscription.gifts",
)

# Subscription manager controls
KICK_SUB_ENABLED = os.getenv(
    "KICK_SUB_ENABLED", "false"
).lower() == "true"

KICK_SUB_ROLE_ENABLED = os.getenv(
    "KICK_SUB_ROLE_ENABLED", "false"
).lower() == "true"

KICK_API_URL = f"https://kick.com/api/v1/channels/{KICK_USERNAME}"
PROXY_URL = f"https://aaronjay.dtrix381.workers.dev?u={KICK_API_URL}"

was_live = False

# ⏱️ Track stream stats
stream_start_time = None
peak_viewers = 0


class KickLiveView(discord.ui.View):
    def __init__(self, kick_username: str, button_label: str = "Watch Aaron Live on Kick"):
        super().__init__(timeout=None)

        self.add_item(
            discord.ui.Button(
                label=button_label,
                url=f"https://kick.com/{kick_username}",
                style=discord.ButtonStyle.link,
                emoji="▶️"
            )
        )


def is_valid_image_url(url: str) -> bool:
    """Check if a URL is a valid image link (jpg, png, gif, webp) anywhere in the URL."""
    if not url or not isinstance(url, str):
        return False
    return any(ext in url.lower() for ext in (".png", ".jpg", ".jpeg", ".gif", ".webp"))


@tasks.loop(seconds=10)
async def check_stream():
    global was_live, stream_start_time, peak_viewers
    print("⏱️ check_stream tick", flush=True)

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(PROXY_URL, timeout=10) as resp:
                print("🌐 Kick status", resp.status, flush=True)

                if resp.status != 200:
                    return

                data = await resp.json()

        livestream = data.get("livestream")
        is_live = livestream is not None
        print(f"[Kick Check] live={is_live}", flush=True)

        channel = bot.get_channel(DISCORD_CHANNEL_ID)
        if not channel:
            return

        # 🔴 STREAM STARTED
        if is_live and not was_live:
            stream_start_time = time.time()
            peak_viewers = livestream.get("viewer_count", 0)

            title = livestream.get("session_title") or "Live on Kick!"
            thumbnail = livestream.get("thumbnail")

            embed = discord.Embed(
                title=f"🔴 {KICK_USERNAME} is LIVE on Kick!",
                description=f"**{title}**",
                color=discord.Color.red(),
                url=f"https://kick.com/{KICK_USERNAME}"
            )

            if is_valid_image_url(thumbnail):
                embed.set_thumbnail(url=thumbnail)
            else:
                embed.set_image(
                    url="https://cdn.discordapp.com/attachments/1353382950300811394/1450100847357984799/Aaron_Jay.png?ex=69488f67&is=69473de7&hm=9f0707bd0756ce264c5ef1bc4d7374957fc22468d8c5b66af08f223cbd1e5222")

            content = (
                f"<@&{LIVE_ROLE_ID}>\n"
                f"<@{STREAMER_USER_ID}> is live right now!"
            )

            view = KickLiveView(KICK_USERNAME, "Watch Live on Kick")

            await channel.send(content=content, embed=embed, view=view)
            print("✅ Live notification sent", flush=True)

        # 📈 UPDATE PEAK VIEWERS WHILE LIVE
        if is_live and was_live:
            viewers = livestream.get("viewer_count", 0)
            peak_viewers = max(peak_viewers, viewers)

        # ⚫ STREAM ENDED
        if not is_live and was_live:
            duration = int(time.time() - stream_start_time) if stream_start_time else 0
            minutes, seconds = divmod(duration, 60)

            embed = discord.Embed(
                title="🛑 Stream Ended",
                description=(
                    "Thank you everyone for hanging out with Aaron and watching the stream 💚\n\n"
                    "We appreciate every single one of you for the support, laughs, and good vibes.\n"
                    "See you all next stream 👋🔥\n\n"
                    f"**📊 Stream Stats**\n"
                    f"• ⏱ Duration: **{minutes}m {seconds}s**\n"
                    f"• 👀 Peak Viewers: **{peak_viewers}**"
                ),
                color=discord.Color.dark_grey(),
                url=f"https://kick.com/{KICK_USERNAME}"
            )

            view = KickLiveView(KICK_USERNAME, "Watch Stream Replay")

            await channel.send(embed=embed, view=view)
            print("📴 Stream ended notification sent", flush=True)

            # Reset stats
            stream_start_time = None
            peak_viewers = 0

        was_live = is_live



    except Exception as e:

        print(f"❌ Kick error: {e}", flush=True)


# ==========================================

# KICK SUBSCRIPTION DATABASE

# ==========================================


async def init_kick_subscription_db():
    db_path = KICK_SUB_DB_PATH or DB_PATH

    async with aiosqlite.connect(db_path, timeout=30) as db:
        await db.execute("""

            CREATE TABLE IF NOT EXISTS kick_subscribers (

                kick_user_id TEXT PRIMARY KEY,

                kick_username TEXT NOT NULL,

                subscription_type TEXT NOT NULL DEFAULT 'unknown',

                subscription_status TEXT NOT NULL DEFAULT 'unverified',

                subscribed_at INTEGER,

                renewed_at INTEGER,

                expires_at INTEGER,

                discord_user_id INTEGER,

                last_updated INTEGER NOT NULL

            )

        """)

        await db.execute("""

            CREATE TABLE IF NOT EXISTS kick_subscription_events (

                event_id TEXT PRIMARY KEY,

                event_type TEXT NOT NULL,

                kick_user_id TEXT,

                kick_username TEXT,

                event_timestamp TEXT NOT NULL,

                payload TEXT NOT NULL,

                processing_status TEXT NOT NULL DEFAULT 'pending',

                received_at INTEGER NOT NULL

            )

        """)

        await db.execute("""

            CREATE TABLE IF NOT EXISTS kick_subscription_settings (

                setting_key TEXT PRIMARY KEY,

                setting_value TEXT

            )

        """)

        await db.execute("""

            CREATE INDEX IF NOT EXISTS idx_kick_sub_expiration

            ON kick_subscribers (

                subscription_status,

                expires_at

            )

        """)

        await db.execute("""

            CREATE INDEX IF NOT EXISTS idx_kick_sub_username

            ON kick_subscribers (

                kick_username COLLATE NOCASE

            )

        """)

        await db.commit()

    print(
        "✅ Kick subscription database initialized",
        flush=True
    )

# ==========================================
# KICK API AUTHENTICATION
# ==========================================

kick_sub_access_token = None
kick_sub_token_expires_at = 0
kick_sub_broadcaster_id = None

kick_sub_token_lock = asyncio.Lock()

async def get_kick_sub_access_token():
    global kick_sub_access_token
    global kick_sub_token_expires_at

    async with kick_sub_token_lock:

        if (
                kick_sub_access_token
                and time.time() < kick_sub_token_expires_at
        ):
            return kick_sub_access_token

        if not KICK_CLIENT_ID or not KICK_CLIENT_SECRET:
            raise RuntimeError(
                "Missing KICK developer credentials"
            )

        payload = {
            "grant_type": "client_credentials",
            "client_id": KICK_CLIENT_ID,
            "client_secret": KICK_CLIENT_SECRET
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                    KICK_TOKEN_URL,
                    data=payload,
                    timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status != 200:
                    raise RuntimeError(
                        f"KICK authentication failed: "
                        f"HTTP {response.status}"
                    )

                data = await response.json()

        kick_sub_access_token = data["access_token"]

        kick_sub_token_expires_at = (
                time.time()
                + int(data.get("expires_in", 3600))
                - 60
        )

        print(
            "✅ Kick subscription API authenticated",
            flush=True
        )

        return kick_sub_access_token

# ==========================================
# KICK OFFICIAL API REQUESTS
# ==========================================

async def kick_sub_api_request(
        method,
        endpoint,
        params=None,
        payload=None
):
    global kick_sub_access_token

    url = f"{KICK_OFFICIAL_API}{endpoint}"

    for attempt in range(2):

        token = await get_kick_sub_access_token()

        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json"
        }

        async with aiohttp.ClientSession() as session:
            async with session.request(
                    method,
                    url,
                    headers=headers,
                    params=params,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=30)
            ) as response:

                if response.status == 401 and attempt == 0:
                    kick_sub_access_token = None
                    continue

                if not 200 <= response.status < 300:
                    raise RuntimeError(
                        f"KICK API {method} {endpoint}: "
                        f"HTTP {response.status}"
                    )

                if response.status == 204:
                    return {}

                body = await response.text()

                return json.loads(body) if body else {}

    raise RuntimeError("KICK API authentication failed")

# ==========================================
# DETECT AARON JAY'S BROADCASTER ID
# ==========================================

async def get_kick_sub_broadcaster_id():
    global kick_sub_broadcaster_id

    if kick_sub_broadcaster_id is not None:
        return kick_sub_broadcaster_id

    result = await kick_sub_api_request(
        "GET",
        "/channels",
        params={"slug": KICK_USERNAME}
    )

    channels = result.get("data", [])

    for channel in channels:

        slug = str(channel.get("slug", ""))

        if slug.casefold() != KICK_USERNAME.casefold():
            continue

        broadcaster_id = channel.get("broadcaster_user_id")

        if broadcaster_id is None:
            continue

        kick_sub_broadcaster_id = int(broadcaster_id)

        print(
            f"✅ Kick broadcaster detected: "
            f"{KICK_USERNAME} "
            f"(ID: {kick_sub_broadcaster_id})",
            flush=True
        )

        return kick_sub_broadcaster_id

    raise RuntimeError(
        f"Kick broadcaster not found: {KICK_USERNAME}"
    )

# ==========================================
# KICK WEBHOOK EVENT REGISTRATION
# ==========================================

async def register_kick_subscription_events():
    broadcaster_id = await get_kick_sub_broadcaster_id()

    # Retrieve existing event registrations
    result = await kick_sub_api_request(
        "GET",
        "/events/subscriptions",
        params={
            "broadcaster_user_id": broadcaster_id
        }
    )

    existing_events = set()

    for event in result.get("data", []):
        if str(event.get("broadcaster_user_id")) != str(broadcaster_id):
            continue

        if event.get("method") != "webhook":
            continue

        event_name = event.get("event")
        event_version = str(event.get("version", 1))

        if event_name and event_version == "1":
            existing_events.add(event_name)

    # Register only missing events
    missing_events = [
        event_name
        for event_name in KICK_SUB_EVENTS
        if event_name not in existing_events
    ]

    if not missing_events:
        print(
            "✅ All Kick subscription events already registered",
            flush=True
        )
        return

    payload = {
        "broadcaster_user_id": broadcaster_id,
        "events": [
            {
                "name": event_name,
                "version": 1
            }
            for event_name in missing_events
        ],
        "method": "webhook"
    }

    await kick_sub_api_request(
        "POST",
        "/events/subscriptions",
        payload=payload
    )

    # Verify registrations after the request
    result = await kick_sub_api_request(
        "GET",
        "/events/subscriptions",
        params={
            "broadcaster_user_id": broadcaster_id
        }
    )

    confirmed_events = {
        event.get("event")
        for event in result.get("data", [])
        if str(event.get("broadcaster_user_id")) == str(broadcaster_id)
        and event.get("method") == "webhook"
        and str(event.get("version", 1)) == "1"
    }

    for event_name in KICK_SUB_EVENTS:
        if event_name in confirmed_events:
            print(
                f"✅ Kick event registered: {event_name}",
                flush=True
            )
        else:
            print(
                f"⚠️ Kick event not confirmed: {event_name}",
                flush=True
            )

    if not set(KICK_SUB_EVENTS).issubset(confirmed_events):
        raise RuntimeError(
            "Some Kick subscription events were not registered"
        )

    print(
        "✅ Kick subscription webhook registration complete",
        flush=True
    )

# ==========================================
# CLOUDFLARE SUBSCRIPTION EVENT REQUESTS
# ==========================================

async def kick_sub_worker_request(
    method,
    endpoint,
    payload=None
):
    if not KICK_SUB_WORKER_URL:
        raise RuntimeError(
            "Missing KICK_SUB_WORKER_URL"
        )

    if not SUB_WORKER_TOKEN:
        raise RuntimeError(
            "Missing SUB_WORKER_TOKEN"
        )

    url = (
        KICK_SUB_WORKER_URL.rstrip("/")
        + endpoint
    )

    headers = {
        "Authorization": f"Bearer {SUB_WORKER_TOKEN}",
        "Accept": "application/json"
    }

    async with aiohttp.ClientSession() as session:
        async with session.request(
            method,
            url,
            headers=headers,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=30)
        ) as response:

            if not 200 <= response.status < 300:
                raise RuntimeError(
                    f"Cloudflare subscription worker "
                    f"HTTP {response.status}"
                )

            return await response.json()


# ==========================================
# RETRIEVE AND STORE SUBSCRIPTION EVENTS
# ==========================================

async def retrieve_kick_subscription_events():

    result = await kick_sub_worker_request(
        "GET",
        "/events"
    )

    events = result.get("events", [])

    if not isinstance(events, list):
        raise RuntimeError(
            "Invalid Cloudflare event response"
        )

    if not events:
        return 0

    db_path = KICK_SUB_DB_PATH or DB_PATH

    acknowledged_ids = []
    new_events = 0

    async with aiosqlite.connect(
        db_path,
        timeout=30
    ) as db:

        for event in events:

            event_id = event.get("event_id")
            event_type = event.get("event_type")
            event_timestamp = event.get("event_timestamp")
            payload = event.get("payload")

            if (
                not event_id
                or not event_type
                or not event_timestamp
                or not isinstance(payload, str)
            ):
                print(
                    "⚠️ Invalid Kick event skipped",
                    flush=True
                )
                continue

            try:
                event_data = json.loads(payload)

                if not isinstance(event_data, dict):
                    raise ValueError(
                        "Expected JSON object"
                    )

            except (ValueError, TypeError):
                print(
                    f"⚠️ Invalid Kick event payload: "
                    f"{event_id}",
                    flush=True
                )
                continue

            async with db.execute("""
                INSERT INTO kick_subscription_events (
                    event_id,
                    event_type,
                    event_timestamp,
                    payload,
                    processing_status,
                    received_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO NOTHING
            """, (
                event_id,
                event_type,
                event_timestamp,
                payload,
                "pending",
                int(time.time())
            )) as cursor:

                if cursor.rowcount > 0:
                    new_events += 1

            acknowledged_ids.append(event_id)

        # Save permanently before acknowledging
        await db.commit()

    if acknowledged_ids:

        ack_result = await kick_sub_worker_request(
            "POST",
            "/events/ack",
            payload={
                "event_ids": acknowledged_ids
            }
        )

        if ack_result.get("status") != "acknowledged":
            raise RuntimeError(
                "Cloudflare event acknowledgment failed"
            )

    if new_events > 0:
        print(
            f"📥 Saved {new_events} new Kick "
            f"subscription event(s)",
            flush=True
        )

    return new_events

# ==========================================
# KICK SUBSCRIPTION DATE CONVERSION
# ==========================================

def kick_sub_parse_timestamp(value):
    if value is None:
        return None

    try:
        if isinstance(value, (int, float)):
            return int(value)

        parsed = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return int(parsed.timestamp())

    except (ValueError, TypeError, OverflowError):
        return None


# ==========================================
# KICK SUBSCRIPTION EVENT PROCESSING
# ==========================================

async def process_kick_subscription_events():

    broadcaster_id = await get_kick_sub_broadcaster_id()
    db_path = KICK_SUB_DB_PATH or DB_PATH

    processed_count = 0

    async with aiosqlite.connect(
        db_path,
        timeout=30
    ) as db:

        db.row_factory = aiosqlite.Row

        async with db.execute("""
            SELECT *
            FROM kick_subscription_events
            WHERE processing_status = 'pending'
            ORDER BY event_timestamp ASC, event_id ASC
            LIMIT 100
        """) as cursor:
            events = await cursor.fetchall()

        for event in events:

            event_id = event["event_id"]
            event_type = event["event_type"]

            data = json.loads(event["payload"])

            broadcaster = data.get("broadcaster") or {}

            # Only accept Aaron Jay's channel events
            if str(broadcaster.get("user_id")) != str(broadcaster_id):

                await db.execute("""
                    UPDATE kick_subscription_events
                    SET processing_status = 'ignored'
                    WHERE event_id = ?
                """, (event_id,))

                continue

            # Gift events do not grant paid eligibility
            if event_type == "channel.subscription.gifts":

                gifter = data.get("gifter") or {}

                await db.execute("""
                    UPDATE kick_subscription_events
                    SET kick_user_id = ?,
                        kick_username = ?,
                        processing_status = 'gift_excluded'
                    WHERE event_id = ?
                """, (
                    str(gifter.get("user_id") or ""),
                    gifter.get("username"),
                    event_id
                ))

                processed_count += 1
                continue

            # Only process new subscriptions and renewals
            if event_type not in (
                "channel.subscription.new",
                "channel.subscription.renewal"
            ):

                await db.execute("""
                    UPDATE kick_subscription_events
                    SET processing_status = 'ignored'
                    WHERE event_id = ?
                """, (event_id,))

                continue

            subscriber = data.get("subscriber") or {}

            kick_user_id = subscriber.get("user_id")
            kick_username = subscriber.get("username")

            if not kick_user_id or not kick_username:

                await db.execute("""
                    UPDATE kick_subscription_events
                    SET processing_status = 'invalid'
                    WHERE event_id = ?
                """, (event_id,))

                continue

            kick_user_id = str(kick_user_id)

            event_time = kick_sub_parse_timestamp(
                event["event_timestamp"]
            )

            expires_at = kick_sub_parse_timestamp(
                data.get("expires_at")
            )

            if event_time is None:

                await db.execute("""
                    UPDATE kick_subscription_events
                    SET processing_status = 'invalid'
                    WHERE event_id = ?
                """, (event_id,))

                continue

            # Preserve verified paid records.
            # Unverified events cannot extend paid eligibility.
            await db.execute("""
                INSERT INTO kick_subscribers (
                    kick_user_id,
                    kick_username,
                    subscription_type,
                    subscription_status,
                    subscribed_at,
                    renewed_at,
                    expires_at,
                    last_updated
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(kick_user_id) DO UPDATE SET

                    kick_username = excluded.kick_username,

                    renewed_at = CASE
                        WHEN excluded.last_updated >=
                             kick_subscribers.last_updated
                        THEN COALESCE(
                            excluded.renewed_at,
                            kick_subscribers.renewed_at
                        )
                        ELSE kick_subscribers.renewed_at
                    END,

                    expires_at = CASE
                        WHEN kick_subscribers.subscription_type
                             = 'unknown'
                         AND excluded.last_updated >=
                             kick_subscribers.last_updated
                        THEN COALESCE(
                            excluded.expires_at,
                            kick_subscribers.expires_at
                        )
                        ELSE kick_subscribers.expires_at
                    END,

                    last_updated = MAX(
                        kick_subscribers.last_updated,
                        excluded.last_updated
                    )

                WHERE excluded.last_updated >=
                      kick_subscribers.last_updated

            """, (
                kick_user_id,
                kick_username,
                "unknown",
                "unverified",
                event_time if event_type ==
                    "channel.subscription.new" else None,
                event_time if event_type ==
                    "channel.subscription.renewal" else None,
                expires_at,
                event_time
            ))

            await db.execute("""
                UPDATE kick_subscription_events
                SET kick_user_id = ?,
                    kick_username = ?,
                    processing_status = 'unverified'
                WHERE event_id = ?
            """, (
                kick_user_id,
                kick_username,
                event_id
            ))

            processed_count += 1

        await db.commit()

    if processed_count > 0:

        print(
            f"✅ Processed {processed_count} Kick "
            f"subscription event(s)",
            flush=True
        )

    return processed_count

# ==========================================
# KICK SUBSCRIPTION LOG TYPES
# ==========================================

KICK_SUB_LOG_TYPES = {
    "new": ("New Paid Subscription", 0x2ECC71),
    "renewal": ("Subscription Renewed", 0x3498DB),
    "expired": ("Subscription Expired", 0xE74C3C),
    "resub": ("Subscription Reactivated", 0x2ECC71),
    "unmatched": ("Discord Member Not Found", 0xF39C12),
    "gift": ("Gifted Subscription Excluded", 0x95A5A6),
    "conflict": ("Duplicate Nickname Detected", 0xE67E22),
    "role_added": ("Subscribers Role Assigned", 0x2ECC71),
    "role_removed": ("Subscribers Role Removed", 0xE74C3C),
    "startup": ("Subscription Manager Started", 0x3498DB),
    "unverified": ("Subscription Requires Verification", 0xF1C40F),
    "error": ("Subscription Manager Error", 0xE74C3C)
}


# ==========================================
# DISCORD SUBSCRIPTION TIMESTAMPS
# ==========================================

def kick_sub_discord_timestamp(timestamp):

    if timestamp is None:
        return "Unknown"

    return (
        f"<t:{int(timestamp)}:F>\n"
        f"<t:{int(timestamp)}:R>"
    )


# ==========================================
# SEND SUBSCRIPTION LOG EMBED
# ==========================================

async def send_kick_subscription_log(
    log_type,
    kick_username=None,
    discord_user_id=None,
    subscribed_at=None,
    renewed_at=None,
    expires_at=None,
    description=None
):

    if not KICK_SUB_LOG_CHANNEL_ID:
        print(
            "⚠️ Missing subscription log channel ID",
            flush=True
        )
        return False

    title, color = KICK_SUB_LOG_TYPES.get(
        log_type,
        ("Subscription Manager", 0x95A5A6)
    )

    try:

        channel = bot.get_channel(
            KICK_SUB_LOG_CHANNEL_ID
        )

        if channel is None:
            channel = await bot.fetch_channel(
                KICK_SUB_LOG_CHANNEL_ID
            )

        embed = discord.Embed(
            title=title,
            description=description,
            color=color,
            timestamp=datetime.now(timezone.utc)
        )

        if kick_username:
            embed.add_field(
                name="KICK Username",
                value=str(kick_username),
                inline=True
            )

        if discord_user_id:
            embed.add_field(
                name="Discord Member",
                value=f"<@{discord_user_id}>",
                inline=True
            )

        if subscribed_at is not None:
            embed.add_field(
                name="Subscribed On",
                value=kick_sub_discord_timestamp(
                    subscribed_at
                ),
                inline=False
            )

        if renewed_at is not None:
            embed.add_field(
                name="Last Renewal",
                value=kick_sub_discord_timestamp(
                    renewed_at
                ),
                inline=False
            )

        if expires_at is not None:
            embed.add_field(
                name="Subscription Expiration",
                value=kick_sub_discord_timestamp(
                    expires_at
                ),
                inline=False
            )

        embed.set_footer(
            text="Aaron Jay | Subscription Manager"
        )

        await channel.send(
            embed=embed,
            allowed_mentions=discord.AllowedMentions.none()
        )

        return True

    except Exception as e:

        print(
            f"❌ Subscription log error: {e}",
            flush=True
        )

        return False

# ==========================================
# GET SUBSCRIPTION DISCORD SERVER AND ROLE
# ==========================================

async def get_kick_subscription_guild_role():

    channel = bot.get_channel(
        KICK_SUB_CHANNEL_ID
    )

    if channel is None:
        channel = await bot.fetch_channel(
            KICK_SUB_CHANNEL_ID
        )

    guild = getattr(channel, "guild", None)

    if guild is None:
        raise RuntimeError(
            "Subscription Discord server not found"
        )

    role = guild.get_role(
        KICK_SUB_ROLE_ID
    )

    if role is None:
        raise RuntimeError(
            "Subscribers role not found"
        )

    return guild, role


# ==========================================
# MATCH KICK USERNAME TO DISCORD NICKNAME
# ==========================================

def find_kick_subscription_members(
    members,
    kick_username
):

    username = str(kick_username).strip().casefold()

    if not username:
        return []

    return [
        member
        for member in members
        if not member.bot
        and member.nick
        and member.nick.strip().casefold() == username
    ]


# ==========================================
# PREVENT REPEATED MATCHING NOTIFICATIONS
# ==========================================

async def update_kick_sub_match_state(
    kick_user_id,
    state
):

    db_path = KICK_SUB_DB_PATH or DB_PATH

    setting_key = (
        f"match_state:{kick_user_id}"
    )

    async with aiosqlite.connect(
        db_path,
        timeout=30
    ) as db:

        async with db.execute("""
            SELECT setting_value
            FROM kick_subscription_settings
            WHERE setting_key = ?
        """, (setting_key,)) as cursor:

            previous = await cursor.fetchone()

        if previous and previous[0] == state:
            return False

        await db.execute("""
            INSERT INTO kick_subscription_settings (
                setting_key,
                setting_value
            )
            VALUES (?, ?)

            ON CONFLICT(setting_key)
            DO UPDATE SET
                setting_value = excluded.setting_value
        """, (
            setting_key,
            state
        ))

        await db.commit()

    return True


# ==========================================
# SYNCHRONIZE DISCORD SUBSCRIBERS ROLE
# ==========================================

async def sync_kick_subscription_roles():

    if not KICK_SUB_ROLE_ENABLED:
        return

    guild, role = (
        await get_kick_subscription_guild_role()
    )

    bot_member = guild.me

    if bot_member is None:
        raise RuntimeError(
            "Discord bot member not found"
        )

    if not bot_member.guild_permissions.manage_roles:
        raise RuntimeError(
            "Bot requires Manage Roles permission"
        )

    if role.managed or role >= bot_member.top_role:
        raise RuntimeError(
            "Subscribers role must be below "
            "the bot's highest role"
        )

    # Retrieve the complete server member list.
    members = [
        member
        async for member in guild.fetch_members(
            limit=None
        )
    ]

    members_by_id = {
        member.id: member
        for member in members
    }

    db_path = KICK_SUB_DB_PATH or DB_PATH
    now = int(time.time())

    async with aiosqlite.connect(
        db_path,
        timeout=30
    ) as db:

        db.row_factory = aiosqlite.Row

        async with db.execute("""
            SELECT *
            FROM kick_subscribers
        """) as cursor:

            subscribers = await cursor.fetchall()

        async with db.execute("""
            SELECT setting_key, setting_value
            FROM kick_subscription_settings
            WHERE setting_key LIKE 'managed_role:%'
        """) as cursor:

            managed_rows = await cursor.fetchall()

    managed_ids = {
        int(row["setting_value"])
        for row in managed_rows
        if str(row["setting_value"]).isdigit()
    }

    eligible_members = {}

    for subscriber in subscribers:

        if subscriber["subscription_type"] != "paid":
            continue

        if subscriber["subscription_status"] != "active":
            continue

        expires_at = subscriber["expires_at"]

        if expires_at is None or expires_at <= now:
            continue

        kick_user_id = subscriber["kick_user_id"]
        kick_username = subscriber["kick_username"]

        matches = find_kick_subscription_members(
            members,
            kick_username
        )

        if not matches:

            changed = await update_kick_sub_match_state(
                kick_user_id,
                "unmatched"
            )

            if changed:
                await send_kick_subscription_log(
                    "unmatched",
                    kick_username=kick_username,
                    expires_at=expires_at,
                    description=(
                        "No matching Discord nickname "
                        "was found."
                    )
                )

            continue

        if len(matches) > 1:

            changed = await update_kick_sub_match_state(
                kick_user_id,
                "conflict"
            )

            if changed:
                await send_kick_subscription_log(
                    "conflict",
                    kick_username=kick_username,
                    description=(
                        f"{len(matches)} Discord members "
                        "have the same matching nickname. "
                        "Manual verification is required."
                    )
                )

            continue

        member = matches[0]

        # A nickname match is not proof of ownership.
        # Require an independently verified Discord link.
        if subscriber["discord_user_id"] != member.id:

            changed = await update_kick_sub_match_state(
                kick_user_id,
                f"verification_required:{member.id}"
            )

            if changed:
                await send_kick_subscription_log(
                    "unverified",
                    kick_username=kick_username,
                    discord_user_id=member.id,
                    description=(
                        "Matching nickname found. "
                        "Account ownership must be "
                        "verified before assigning a role."
                    )
                )

            continue

        eligible_members[member.id] = subscriber

        await update_kick_sub_match_state(
            kick_user_id,
            f"matched:{member.id}"
        )

    # Assign roles to eligible verified members.
    for member_id, subscriber in eligible_members.items():

        member = members_by_id[member_id]

        if role in member.roles:
            continue

        try:

            await member.add_roles(
                role,
                reason="Verified active paid KICK subscription"
            )

            async with aiosqlite.connect(
                db_path,
                timeout=30
            ) as db:

                await db.execute("""
                    INSERT INTO kick_subscription_settings (
                        setting_key,
                        setting_value
                    )
                    VALUES (?, ?)

                    ON CONFLICT(setting_key)
                    DO UPDATE SET
                        setting_value = excluded.setting_value
                """, (
                    f"managed_role:{member_id}",
                    str(member_id)
                ))

                await db.commit()

            await send_kick_subscription_log(
                "role_added",
                kick_username=subscriber["kick_username"],
                discord_user_id=member_id,
                subscribed_at=subscriber["subscribed_at"],
                renewed_at=subscriber["renewed_at"],
                expires_at=subscriber["expires_at"]
            )

        except Exception as e:

            print(
                f"❌ Subscriber role assignment error "
                f"for {member_id}: {e}",
                flush=True
            )

    # Remove only roles managed by this system.
    for member_id in managed_ids:

        if member_id in eligible_members:
            continue

        member = members_by_id.get(member_id)

        try:

            if member and role in member.roles:

                await member.remove_roles(
                    role,
                    reason="KICK subscription no longer eligible"
                )

                await send_kick_subscription_log(
                    "role_removed",
                    discord_user_id=member_id,
                    description=(
                        "The member no longer meets "
                        "the verified subscription "
                        "eligibility requirements."
                    )
                )

            async with aiosqlite.connect(
                db_path,
                timeout=30
            ) as db:

                await db.execute("""
                    DELETE FROM kick_subscription_settings
                    WHERE setting_key = ?
                """, (
                    f"managed_role:{member_id}",
                ))

                await db.commit()

        except Exception as e:

            print(
                f"❌ Subscriber role removal error "
                f"for {member_id}: {e}",
                flush=True
            )

# ==========================================
# KICK SUBSCRIPTION EVENT NOTIFICATIONS
# ==========================================

async def notify_kick_subscription_events():

    db_path = KICK_SUB_DB_PATH or DB_PATH

    async with aiosqlite.connect(
        db_path,
        timeout=30
    ) as db:

        db.row_factory = aiosqlite.Row

        async with db.execute("""
            SELECT e.*
            FROM kick_subscription_events e

            WHERE e.processing_status IN (
                'unverified',
                'gift_excluded'
            )

            AND NOT EXISTS (
                SELECT 1
                FROM kick_subscription_settings s
                WHERE s.setting_key =
                    'event_notified:' || e.event_id
            )

            ORDER BY e.event_timestamp ASC
            LIMIT 100

        """) as cursor:

            events = await cursor.fetchall()

    for event in events:

        data = json.loads(event["payload"])

        if event["processing_status"] == "gift_excluded":

            log_type = "gift"

            description = (
                "Gift subscription event recorded. "
                "No paid subscription eligibility granted."
            )

        else:

            log_type = "unverified"

            if event["event_type"] == "channel.subscription.new":

                description = (
                    "New subscription detected. "
                    "Payment type requires verification."
                )

            else:

                description = (
                    "Subscription renewal detected. "
                    "Payment type requires verification."
                )

        sent = await send_kick_subscription_log(
            log_type,
            kick_username=event["kick_username"],
            expires_at=kick_sub_parse_timestamp(
                data.get("expires_at")
            ),
            description=description
        )

        if not sent:
            continue

        async with aiosqlite.connect(
            db_path,
            timeout=30
        ) as db:

            await db.execute("""
                INSERT OR IGNORE INTO
                kick_subscription_settings (
                    setting_key,
                    setting_value
                )
                VALUES (?, ?)
            """, (
                f"event_notified:{event['event_id']}",
                str(int(time.time()))
            ))

            await db.commit()


# ==========================================
# CHECK SUBSCRIPTION EXPIRATIONS
# ==========================================

async def expire_kick_subscriptions():

    db_path = KICK_SUB_DB_PATH or DB_PATH
    now = int(time.time())

    async with aiosqlite.connect(
        db_path,
        timeout=30
    ) as db:

        await db.execute("""
            UPDATE kick_subscribers

            SET subscription_status = 'expired'

            WHERE subscription_type = 'paid'
            AND subscription_status = 'active'
            AND expires_at IS NOT NULL
            AND expires_at <= ?
        """, (now,))

        await db.commit()

        db.row_factory = aiosqlite.Row

        async with db.execute("""
            SELECT s.*
            FROM kick_subscribers s

            WHERE s.subscription_type = 'paid'
            AND s.subscription_status = 'expired'
            AND s.expires_at IS NOT NULL

            AND NOT EXISTS (
                SELECT 1
                FROM kick_subscription_settings t
                WHERE t.setting_key =
                    'expiration_notified:'
                    || s.kick_user_id
                    || ':'
                    || s.expires_at
            )

            LIMIT 100
        """) as cursor:

            expired_subscribers = await cursor.fetchall()

    for subscriber in expired_subscribers:

        sent = await send_kick_subscription_log(
            "expired",
            kick_username=subscriber["kick_username"],
            discord_user_id=subscriber["discord_user_id"],
            subscribed_at=subscriber["subscribed_at"],
            renewed_at=subscriber["renewed_at"],
            expires_at=subscriber["expires_at"],
            description=(
                "The verified paid subscription "
                "has reached its expiration date."
            )
        )

        if not sent:
            continue

        notification_key = (
            f"expiration_notified:"
            f"{subscriber['kick_user_id']}:"
            f"{subscriber['expires_at']}"
        )

        async with aiosqlite.connect(
            db_path,
            timeout=30
        ) as db:

            await db.execute("""
                INSERT OR IGNORE INTO
                kick_subscription_settings (
                    setting_key,
                    setting_value
                )
                VALUES (?, ?)
            """, (
                notification_key,
                str(now)
            ))

            await db.commit()


# ==========================================
# KICK SUBSCRIPTION BACKGROUND MONITOR
# ==========================================

kick_sub_webhook_registered = False
kick_sub_startup_logged = False
kick_sub_next_registration_attempt = 0


@tasks.loop(seconds=KICK_SUB_CHECK_INTERVAL)
async def check_kick_subscriptions():

    global kick_sub_webhook_registered
    global kick_sub_startup_logged
    global kick_sub_next_registration_attempt

    if not KICK_SUB_ENABLED:
        return

    # Register webhooks without blocking
    # the remaining subscription operations.
    if (
        not kick_sub_webhook_registered
        and time.time() >= kick_sub_next_registration_attempt
    ):

        kick_sub_next_registration_attempt = (
            time.time() + 300
        )

        try:

            await register_kick_subscription_events()

            kick_sub_webhook_registered = True

        except Exception as e:

            print(
                f"❌ Kick webhook registration error: {e}",
                flush=True
            )

    # Send startup notification once.
    if not kick_sub_startup_logged:

        kick_sub_startup_logged = (
            await send_kick_subscription_log(
                "startup",
                description=(
                    "Subscription monitoring is active.\n"
                    f"Role management: "
                    f"{'Enabled' if KICK_SUB_ROLE_ENABLED else 'Disabled'}"
                )
            )
        )

    # Run each operation independently so
    # one failure does not stop the others.
    operations = (
        (
            "Event retrieval",
            retrieve_kick_subscription_events
        ),
        (
            "Event processing",
            process_kick_subscription_events
        ),
        (
            "Event notifications",
            notify_kick_subscription_events
        ),
        (
            "Expiration check",
            expire_kick_subscriptions
        ),
        (
            "Role synchronization",
            sync_kick_subscription_roles
        )
    )

    for operation_name, operation in operations:

        try:

            await operation()

        except Exception as e:

            print(
                f"❌ Kick subscription "
                f"{operation_name} error: {e}",
                flush=True
            )


@check_kick_subscriptions.before_loop
async def before_check_kick_subscriptions():

    await bot.wait_until_ready()

@check_stream.before_loop
async def before_check_stream():
    print("⏳ Waiting for bot to be ready before starting Kick checker...", flush=True)
    await bot.wait_until_ready()
    print("✅ Bot ready, Kick checker allowed to run", flush=True)


# --- Define function first ---
def get_affiliate_summary(date: str) -> dict:
    if not os.getenv("AFFILIATE_API_BASE") or not os.getenv("AFFILIATE_API_TOKEN"):
        raise Exception("Affiliate API environment variables not set")

    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise Exception("Date must be YYYY-MM-DD")

    url = f"{os.getenv('AFFILIATE_API_BASE').rstrip('/')}/affiliates/detailed-summary/v2/{date}"

    headers = {
        "Authorization": f"Bearer {os.getenv('AFFILIATE_API_TOKEN')}",
        "Accept": "application/json"
    }

    response = requests.get(url, headers=headers, timeout=15)

    if response.status_code != 200:
        raise Exception(f"API error {response.status_code}: {response.text}")

    return response.json()


@bot.tree.command(
    name="affiliate_summary",
    description="Get affiliate summary for a date (YYYY-MM-DD)"
)
async def affiliate_summary(interaction: discord.Interaction, date: str):
    await interaction.response.defer()
    try:
        data = get_affiliate_summary(date)
        if isinstance(data, list) and len(data) > 0:
            data = data[0]  # take the first dict in the list
        elif isinstance(data, list) and len(data) == 0:
            data = {}  # empty list → treat as no data
    except Exception as e:
        await interaction.followup.send(f"❌ {e}")
        return

    embed = discord.Embed(title=f"📊 Affiliate Summary — {date}", color=0x00FF99)
    embed.add_field(name="👥 Registrations", value=data.get("registrations", 0))
    embed.add_field(name="🎮 Active Players", value=data.get("activePlayers", 0))
    embed.add_field(name="💰 Deposits", value=f"${data.get('deposits', 0):,.2f}")
    embed.add_field(name="🎲 Total Wagered", value=f"${data.get('wagers', 0):,.2f}")
    embed.add_field(name="📉 GGR", value=f"${data.get('ggr', 0):,.2f}")
    embed.add_field(name="📈 NGR", value=f"${data.get('ngr', 0):,.2f}")
    embed.add_field(name="🏦 Commission", value=f"${data.get('commission', 0):,.2f}")

    await interaction.followup.send(embed=embed)


# Function to fetch cumulative referral stats (REAL endpoint)
def get_total_referrals() -> list:
    token = os.getenv("AFFILIATE_API_TOKEN")

    if not token:
        raise Exception("AFFILIATE_API_TOKEN not set")

    url = "https://acebet.com/api/affiliates/users"

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json"
    }

    response = requests.get(url, headers=headers, timeout=15)
    response.raise_for_status()

    data = response.json()

    # Safety check (API sometimes wraps data)
    if isinstance(data, dict) and "data" in data:
        return data["data"]

    return data


@bot.tree.command(
    name="referral_leaderboard",
    description="Show total referral stats for all referrals"
)
async def referral_leaderboard(interaction: discord.Interaction):
    await interaction.response.defer()

    try:
        referrals = get_total_referrals()
        if not referrals:
            await interaction.followup.send("No referral activity found.")
            return
    except Exception as e:
        await interaction.followup.send(f"❌ {e}")
        return

    # Sort by total wagered
    referrals.sort(key=lambda x: x.get("wagered", 0), reverse=True)

    embed = discord.Embed(
        title="📊 Referral Leaderboard — Total Stats",
        color=0x00FF99
    )

    for r in referrals[:10]:
        active = "✅" if r.get("active") else "❌"

        embed.add_field(
            name=r.get("username", "Unknown"),
            value=(
                f"🎲 Wagered: ${r.get('wagered', 0):,.2f}\n"
                f"💰 Deposited: ${r.get('deposited', 0):,.2f}\n"
                f"Active: {active}"
            ),
            inline=False
        )

    await interaction.followup.send(embed=embed)


AUTO_MESSAGE = (
    "@everyone\n\n"
    "💚 **THANK YOU FOR THE SUPPORT!** 💚\n\n"
    "I just want to take a moment to say thank you to every single one of you for the insane support on stream.\n"
    "It truly means the world to me and none of this would be possible without you legends 🙏\n\n"
    "If you’d like to continue supporting the stream, you can do so by signing up or playing on our partner sites\n"
    "using my codes below — it helps the channel out a ton and keeps everything going 🔥\n\n"
    "📲 **FOLLOW ME ON SOCIALS**\n"
    "🐦 **Twitter/X** — https://x.com/AaronJaySpinz\n"
    "📸 **Instagram** — https://www.instagram.com/aaron_jayonkick/\n\n"
    "Every signup, follow, and bit of support helps grow the community 💚"
)

LB_CHANNEL_ID = 1158852103863795723


async def get_support_reminder_timestamp():
    async with aiosqlite.connect(DB_PATH, timeout=15) as db:
        async with db.execute(
            "SELECT last_run_at FROM weekly_task_schedule WHERE task_name=?",
            ("support_reminder",)
        ) as cur:
            row = await cur.fetchone()
    return row[0] if row else None


async def save_support_reminder_timestamp(timestamp: int):
    async with aiosqlite.connect(DB_PATH, timeout=15) as db:
        await db.execute(
            """INSERT INTO weekly_task_schedule (task_name, last_run_at) VALUES (?, ?)
               ON CONFLICT(task_name) DO UPDATE SET last_run_at=MAX(last_run_at, excluded.last_run_at)""",
            ("support_reminder", timestamp)
        )
        await db.commit()


async def find_last_support_reminder(channel, after: datetime):
    # Use the currently configured message and only this bot's own posts.
    async for message in channel.history(after=after, limit=None, oldest_first=False):
        if message.author.id == bot.user.id and message.content == AUTO_MESSAGE:
            return message
    return None


@tasks.loop(seconds=WEEKLY_TASK_POLL_SECONDS)
async def auto_reminder():
    try:
        await ensure_weekly_task_tables()
        now = int(datetime.now(timezone.utc).timestamp())
        last_sent = await get_support_reminder_timestamp()
        if last_sent is not None and now < last_sent + WEEKLY_INTERVAL_SECONDS:
            return

        channel = bot.get_channel(LB_CHANNEL_ID) or await bot.fetch_channel(LB_CHANNEL_ID)

        if last_sent is None:
            # Migrate from the old scheduler using actual Discord history.
            # If no previous post is found, start a new seven-day countdown
            # instead of pinging everyone immediately on deployment.
            after = datetime.fromtimestamp(now - 30 * 86400, timezone.utc)
        else:
            # Recover a successful send that may have happened just before a crash.
            after = datetime.fromtimestamp(last_sent, timezone.utc)

        previous = await find_last_support_reminder(channel, after)
        if previous is not None:
            observed = math.ceil(previous.created_at.timestamp())
            if last_sent is None or observed > last_sent:
                await save_support_reminder_timestamp(observed)
                last_sent = observed
                print(f"[SUPPORT REMINDER] Recovered previous post: "
                      f"{previous.created_at.isoformat()}", flush=True)
        if last_sent is None:
            await save_support_reminder_timestamp(now)
            print("[SUPPORT REMINDER] No previous post found in the last 30 days; "
                  "first post scheduled in seven days.", flush=True)
            return

        if now < last_sent + WEEKLY_INTERVAL_SECONDS:
            return

        # Only the due path posts; restarting the worker does not reset the timer.
        message = await channel.send(AUTO_MESSAGE)
        sent_at = math.ceil(message.created_at.timestamp())
        await save_support_reminder_timestamp(sent_at)
        print(f"[SUPPORT REMINDER] Sent. Next due: "
              f"{datetime.fromtimestamp(sent_at + WEEKLY_INTERVAL_SECONDS, timezone.utc).isoformat()}",
              flush=True)
    except Exception as error:
        print(f"[SUPPORT REMINDER] Scheduler error; will retry: "
              f"{type(error).__name__}: {error}", flush=True)


@auto_reminder.before_loop
async def before_auto_reminder():
    await bot.wait_until_ready()
    print("[SUPPORT REMINDER] Persistent seven-day schedule enabled.", flush=True)


# All jokes
JOKES = [
    "Why don’t skeletons fight each other? They don’t have the guts.",
    "I told my computer I needed a break… now it won’t stop sending me Kit-Kat ads.",
    "Why did the scarecrow win an award? Because he was outstanding in his field.",
    "I would tell you a UDP joke… but you might not get it.",
    "Why do cows have hooves instead of feet? Because they lactose.",
    "I’m reading a book about anti-gravity. It’s impossible to put down!",
    "Why did the programmer quit his job? He didn’t get arrays.",
    "Parallel lines have so much in common… it’s a shame they’ll never meet.",
    "Why did the math book look sad? Because it had too many problems.",
    "How do you organize a space party? You planet.",
    "I tried to play poker at the casino… but the dealer said I was bluffing.",
    "Roulette is just a wheel of misfortune if you’re broke.",
    "Blackjack is like life… sometimes you hit 21, sometimes you bust.",
    "I went to a casino and won a free meal… it was the appetizer to my debt.",
    "Why did the gambler bring a ladder to the casino? He heard the stakes were high.",
    "Slot machines are like exes… they take all your money and make noise when you don’t want them to.",
    "Craps? I thought that was just my luck.",
    "I asked the dealer for a loan… he said “I only deal in cards.”",
    "Why don’t casinos sell clocks? They don’t want you to know how much time you’ve lost.",
    "Poker is 90% luck and 10% knowing how to look serious when you lose.",
    "Why did the poker player go to therapy? He couldn’t deal with his losses.",
    "I lost at roulette… but hey, at least my depression isn’t evenly distributed.",
    "What do you call a slot machine that tells jokes? Pun-atic.",
    "Why did the gambler go broke? He put all his chips on himself.",
    "I tried to gamble in the jungle… but the lions always cheated.",
    "Why did the cookie go to the hospital? Because it felt crummy.",
    "I told a joke about a roof… it went over everyone’s head.",
    "Why can’t your nose be 12 inches long? Because then it would be a foot.",
    "I told my dog a joke… now he’s a labracadabrador.",
    "Why don’t eggs tell jokes? They’d crack each other up.",
    "I ate a clock yesterday… it was very time-consuming.",
    "How does a penguin build its house? Igloos it together.",
    "I tried to play blackjack online… but my computer kept folding.",
    "Casinos are the only place where losing your shirt is actually legal.",
    "What do you call a gambler who cheats at cards? A “card shark” with a tiny paddle.",
    "Slot machines are like relationships… sometimes you hit the jackpot, sometimes you get nothing."
]

# Create a queue and shuffle it
joke_queue = JOKES.copy()
random.shuffle(joke_queue)


@tasks.loop(hours=48)
async def send_jokes():
    global joke_queue
    channel = bot.get_channel(LB_CHANNEL_ID)
    if channel is None:
        channel = await bot.fetch_channel(LB_CHANNEL_ID)

    # Pop a joke from the queue
    joke = joke_queue.pop(0)
    await channel.send(f"🎲 **Joke Time!** 🎲\n{joke}")

    # If queue is empty, reshuffle
    if not joke_queue:
        joke_queue = JOKES.copy()
        random.shuffle(joke_queue)
        print("🔄 All jokes sent, reshuffling the queue.")


@send_jokes.before_loop
async def before_send_jokes():
    await bot.wait_until_ready()
    print("▶️ Joke loop ready, sending every 8 hours")


NS = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}


# ====== FETCH ======
def get_existing_slot_urls():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT url FROM slots")
    urls = {row[0] for row in c.fetchall()}  # set for fast lookup
    conn.close()
    return urls


def get_all_slot_urls():
    """Fetch all /free-slots/ URLs from sitemap, skipping URLs already in DB"""
    sitemap_index_url = "https://www.demoslot.com/wp-sitemap.xml"
    response = requests.get(sitemap_index_url)
    if response.status_code != 200:
        print("Failed to download sitemap index")
        return []

    root_index = ET.fromstring(response.text)
    sub_sitemaps = [s.find('s:loc', NS).text for s in root_index.findall('s:sitemap', NS)]

    existing_urls = get_existing_slot_urls()
    slot_urls = []

    for sm_url in sub_sitemaps:
        try:
            res = requests.get(sm_url)
            sm_root = ET.fromstring(res.text)
            for loc in sm_root.findall('s:url/s:loc', NS):
                url = loc.text
                if '/free-slots/' in url and url not in existing_urls:
                    slot_urls.append(url)
        except Exception as e:
            print(f"Error fetching sitemap {sm_url}: {e}")

    print(f"Found {len(slot_urls)} new slot URLs to scrape ✅")
    return slot_urls


def fetch_page(url):
    """Fetch HTML content with retries"""
    for _ in range(3):
        try:
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                return r.text
            else:
                print(f"Status code {r.status_code} for {url}")
        except Exception as e:
            print(f"Retrying {url} due to error: {e}")
        time.sleep(2)
    return None


# ====== CLEAN NAME ======
def clean_slot_name(name):
    """Remove unwanted words from slot names"""
    unwanted_phrases = ["Demo", "Free Play", "Slot", "Free Slot"]
    for phrase in unwanted_phrases:
        name = name.replace(phrase, "")
    # Clean extra spaces and parentheses
    name = name.strip()
    name = name.replace("()", "")
    return name


# ====== PARSE SLOT ======
def parse_slot(slot_url):
    """Parse individual slot page"""
    html = fetch_page(slot_url)
    if not html:
        return None

    soup = BeautifulSoup(html, "html.parser")

    # Name
    name_tag = soup.find("h1")
    name_span = name_tag.find("span", class_="notranslate") if name_tag else None
    raw_name = name_span.get_text(strip=True) if name_span else (
        name_tag.get_text(strip=True) if name_tag else "Unknown")
    name = clean_slot_name(raw_name)

    # Provider
    provider_tag = soup.find("td", string="Provider")
    if provider_tag:
        provider = provider_tag.find_next_sibling("td").get_text(strip=True)
    else:
        figcap = soup.find("figcaption")
        provider_span = figcap.find("span") if figcap else None
        provider = provider_span.get_text(strip=True) if provider_span else "Unknown"

    # Thumbnail
    thumb_tag = soup.find("div", id="slot-demo")
    if thumb_tag and thumb_tag.get("data-bg-image"):
        thumbnail = thumb_tag["data-bg-image"].replace("url('", "").replace("')", "")
    else:
        og_image = soup.find("meta", property="og:image")
        thumbnail = og_image.get("content") if og_image else ""

    return {"name": name, "url": slot_url, "provider": provider, "thumbnail": thumbnail}


def update_db(slot_data):
    """Insert or update a slot in the DB"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO slots (name, provider, url, thumbnail)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(url) DO UPDATE SET
            name=excluded.name,
            provider=excluded.provider,
            thumbnail=excluded.thumbnail,
            updated_at=CURRENT_TIMESTAMP
    """, (slot_data["name"], slot_data["provider"], slot_data["url"], slot_data["thumbnail"]))
    conn.commit()
    conn.close()


# ====== MAIN SCRAPER ======
def scrape_and_update():
    print("Fetching all slot URLs from sitemap...")
    slot_urls = get_all_slot_urls()
    print(f"Found {len(slot_urls)} slots to add/update.")

    for index, url in enumerate(slot_urls, 1):
        slot_data = parse_slot(url)
        if slot_data:
            update_db(slot_data)
            print(f"[{index}/{len(slot_urls)}] Added/Updated: {slot_data['name']} ({slot_data['provider']})")
        time.sleep(random.uniform(*POLITE_DELAY))

    print("Scraping complete.")


def increment_provider_usage(provider):
    if provider == "ALL":
        return  # don't track ALL

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        INSERT INTO provider_usage (provider, usage_count)
        VALUES (?, 1)
        ON CONFLICT(provider)
        DO UPDATE SET usage_count = usage_count + 1
    """, (provider,))

    conn.commit()
    conn.close()


async def provider_autocomplete(interaction: discord.Interaction, current: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        SELECT s.provider,
               COALESCE(u.usage_count, 0) as usage_count,
               COUNT(slots.url) AS total_slots
        FROM (
            SELECT DISTINCT provider FROM slots
        ) s
        LEFT JOIN provider_usage u
            ON s.provider = u.provider
        LEFT JOIN slots
            ON slots.provider = s.provider
        WHERE s.provider LIKE ?
        GROUP BY s.provider
        ORDER BY usage_count DESC, total_slots DESC, s.provider ASC
        LIMIT 25
    """, (f"%{current}%",))

    providers = [row[0] for row in c.fetchall()]
    conn.close()

    choices = [app_commands.Choice(name="All Providers", value="ALL")]

    for p in providers:
        choices.append(app_commands.Choice(name=p, value=p))

    return choices[:25]


class ProviderView(discord.ui.View):
    def __init__(self, providers):
        super().__init__(timeout=60)
        self.add_item(ProviderSelect(providers))


async def send_random_slot(interaction, provider_value):
    # Track usage
    increment_provider_usage(provider_value)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    if provider_value == "ALL":
        c.execute("""
            SELECT name, provider, url, thumbnail
            FROM slots
        """)
    else:
        c.execute("""
            SELECT name, provider, url, thumbnail
            FROM slots
            WHERE provider = ?
        """, (provider_value,))

    rows = c.fetchall()
    conn.close()

    if not rows:
        await interaction.response.send_message(
            "No slots found for that provider.",
            ephemeral=True
        )
        return

    name, provider, url, thumbnail = random.choice(rows)

    embed = discord.Embed(
        title=name,
        description=f"Provider: **{provider}**",
        color=discord.Color.blue()
    )

    if thumbnail:
        embed.set_thumbnail(url=thumbnail)

    embed.set_footer(
        text="⚠️ Gamble responsibly. This bot is for entertainment purposes only. Use at your own discretion."
    )

    await interaction.response.send_message(
        content=f"{interaction.user.mention} Here’s your random slot!",
        embed=embed
    )


def get_providers_by_usage(limit=24):
    """
    Return providers for the top select menu.
    Prioritize usage_count, fallback to total slots.
    Always include providers even if usage=0.
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        SELECT s.provider,
               COALESCE(u.usage_count, 0) AS usage_count,
               COUNT(slots.url) AS total_slots
        FROM (
            SELECT DISTINCT provider FROM slots
        ) s
        LEFT JOIN provider_usage u
            ON s.provider = u.provider
        LEFT JOIN slots
            ON slots.provider = s.provider
        GROUP BY s.provider
        ORDER BY usage_count DESC, total_slots DESC, s.provider ASC
        LIMIT ?
    """, (limit,))

    providers = [row[0] for row in c.fetchall()]
    conn.close()
    return providers


class ProviderSelect(discord.ui.Select):
    def __init__(self, providers):
        options = [
            discord.SelectOption(
                label="All Providers",
                value="ALL",
                description="Pick from all providers"
            )
        ]

        # Add top providers by usage
        for p in providers:
            options.append(
                discord.SelectOption(
                    label=p,
                    value=p
                )
            )

        super().__init__(
            placeholder="Quick pick provider...",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        await send_random_slot(interaction, self.values[0])


@bot.tree.command(name="random_slot", description="Pick a random slot")
@app_commands.describe(provider="Select or type a provider")
@app_commands.autocomplete(provider=provider_autocomplete)
async def random_slot(interaction: discord.Interaction, provider: str):
    if interaction.channel_id != ASK_CHANNEL_ID:
        await interaction.response.send_message(
            f"⚠️ You can’t use that command here! Please go to <#{ASK_CHANNEL_ID}> to use `/random_slot`.",
            ephemeral=True
        )
        return

    # Fetch top providers for menu
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    providers = get_providers_by_usage()
    conn.close()

    # If user typed provider → send immediately
    if provider:
        await send_random_slot(interaction, provider)
        return

    # Otherwise show select menu
    await interaction.response.send_message(
        "Quick pick a provider below or type one:",
        view=ProviderView(providers),
        ephemeral=True
    )


# ================= SLOT CALL COMMAND =================

def get_top_slots(limit=25):
    """Return top slots by usage_count from the DB"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT s.name, s.provider, s.url, s.thumbnail, COALESCE(u.usage_count, 0) as usage_count
        FROM slots s
        LEFT JOIN slot_usage u
            ON s.name = u.slot_name
        ORDER BY usage_count DESC, s.name ASC
        LIMIT ?
    """, (limit,))
    slots = c.fetchall()
    conn.close()
    return slots


async def slot_autocomplete(interaction: discord.Interaction, current: str):
    """Autocomplete for slot names"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT s.name, s.provider
        FROM slots s
        LEFT JOIN slot_usage u
            ON s.name = u.slot_name
        WHERE s.name LIKE ?
        ORDER BY COALESCE(u.usage_count, 0) DESC, s.name ASC
        LIMIT 25
    """, (f"%{current}%",))
    slots = [f"{row[0]} - {row[1]}" for row in c.fetchall()]
    conn.close()

    return [
        app_commands.Choice(name=slot, value=slot)
        for slot in slots
    ]


def increment_slot_usage(slot_name):
    """Track how many times each slot was called"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS slot_usage (
            slot_name TEXT PRIMARY KEY,
            usage_count INTEGER DEFAULT 0
        )
    """)
    c.execute("""
        INSERT INTO slot_usage (slot_name, usage_count)
        VALUES (?, 1)
        ON CONFLICT(slot_name)
        DO UPDATE SET usage_count = usage_count + 1
    """, (slot_name,))
    conn.commit()
    conn.close()


async def send_slot_call(interaction: discord.Interaction, slot_value: str):
    """Send the slot call embed"""
    slot_name, provider = slot_value.split(" - ", 1)

    # Increment usage
    increment_slot_usage(slot_name)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT url, thumbnail
        FROM slots
        WHERE name = ? AND provider = ?
    """, (slot_name, provider))
    row = c.fetchone()
    conn.close()

    url, thumbnail = row if row else ("", "")

    embed = discord.Embed(
        title=slot_name,
        description=f"Provider: **{provider}**",
        color=discord.Color.green()
    )
    if thumbnail:
        embed.set_thumbnail(url=thumbnail)
    embed.set_footer(text="⚠️ Gamble responsibly. For entertainment purposes only.")

    await interaction.response.send_message(
        content=f"{interaction.user.mention} calls **{slot_name}**!",
        embed=embed
    )


# 🔄 AUTO SLOT SCRAPER LOOP
@tasks.loop(hours=24)  # change interval if you want
async def auto_scrape_slots():
    print("🔄 Auto scraping slots...")

    slot_urls = get_all_slot_urls()
    print(f"Found {len(slot_urls)} new slots to scrape.")

    for index, url in enumerate(slot_urls, 1):
        slot_data = parse_slot(url)

        if slot_data:
            update_db(slot_data)
            print(f"[{index}/{len(slot_urls)}] Added/Updated: {slot_data['name']} ({slot_data['provider']})")

        await asyncio.sleep(random.uniform(*POLITE_DELAY))

    print("✅ Auto scrape cycle complete.")


# Wait until bot is ready before first run
@auto_scrape_slots.before_loop
async def before_auto_scrape():
    await bot.wait_until_ready()
    print("⏳ Auto slot scraper waiting for bot ready...")


# ================= DISCORD COMMAND =================
@bot.tree.command(
    name="slot_call",
    description="Call a slot from the top slots")
@app_commands.describe(slot="Pick a slot to call")
@app_commands.autocomplete(slot=slot_autocomplete)
async def slot_call(interaction: discord.Interaction, slot: str):
    if interaction.channel_id != CALL_CHANNEL_ID:
        await interaction.response.send_message(
            f"⚠️ You can’t use that command here! Please go to <#{CALL_CHANNEL_ID}> to use `/slot_call`.",
            ephemeral=True
        )
        return
    await send_slot_call(interaction, slot)


async def background_scrape():
    await asyncio.sleep(1)  # small delay
    print("Starting background scraping...")
    slot_urls = get_all_slot_urls()  # uses DB-skipping version
    print(f"Found {len(slot_urls)} new slots to scrape.")

    for index, url in enumerate(slot_urls, 1):
        slot_data = parse_slot(url)
        if slot_data:
            update_db(slot_data)
            print(f"[{index}/{len(slot_urls)}] Added/Updated: {slot_data['name']} ({slot_data['provider']})")
        await asyncio.sleep(random.uniform(*POLITE_DELAY))

    print("Background scraping complete.")


@bot.event
async def on_ready():
    print("🤖 Bot ready — starting Kick checker", flush=True)

    bot.already_ready = True
    bot.add_view(JoinView())
    await load_monopoly_channels()
    await load_monopoly_role()
    await init_db()
    
    # Always regenerate a clean base board on startup
    os.makedirs(ASSETS_DIR, exist_ok=True)
    generate_base_board(BOARD_IMAGE_PATH, include_center=False)

    # 🔄 Restore any active giveaways for today
    async with aiosqlite.connect(DB_PATH) as db:
        # Ensure both tables exist
        await db.execute("""
        CREATE TABLE IF NOT EXISTS daily_giveaway (
            guild_id INTEGER NOT NULL,
            message_id INTEGER NOT NULL,
            giveaway_date TEXT NOT NULL,
            PRIMARY KEY (guild_id, giveaway_date)
        )""")
        await db.execute("""
        CREATE TABLE IF NOT EXISTS giveaway_entries (
            guild_id INTEGER NOT NULL,
            message_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            PRIMARY KEY (guild_id, message_id, user_id)
        )""")
        await db.commit()

        today = date.today().isoformat()
        async with db.execute(
                "SELECT guild_id, message_id, giveaway_date FROM daily_giveaway"
        ) as cur:
            rows = await cur.fetchall()

    for guild_id, message_id, gdate in rows:
        guild = bot.get_guild(guild_id)
        if not guild:
            continue
        channel = guild.get_channel(GIVEAWAY_CHANNEL_ID)
        if not channel:
            continue
        try:
            msg = await channel.fetch_message(message_id)
            view = GiveawayView(guild_id, message_id)

            # ✅ Restore entries from DB
            async with aiosqlite.connect(DB_PATH) as db:
                async with db.execute(
                        "SELECT user_id FROM giveaway_entries WHERE guild_id=? AND message_id=?",
                        (guild_id, message_id)
                ) as cur:
                    user_rows = await cur.fetchall()
                for (uid,) in user_rows:
                    view.entries.add(uid)

            ACTIVE_GIVEAWAYS[guild_id] = view
            bot.add_view(view, message_id=message_id)

            # ✅ If giveaway is for today, reschedule draw
            if gdate == today:
                asyncio.create_task(draw_winners_at_midnight(guild_id, message_id))
                print(f"🔄 Restored giveaway for guild {guild_id} with {len(view.entries)} entries")
        except Exception as e:
            print(f"⚠️ Could not restore giveaway {message_id} in guild {guild_id}: {e}")

    # Start daily giveaway scheduler
    if not daily_giveaway_scheduler.is_running():
        daily_giveaway_scheduler.start()

    asyncio.create_task(check_and_draw_missed_giveaways())

    # Start the slot tax loop
    if not collect_slot_owner_tax.is_running():
        print("▶️ Starting Weekly Slot Owner Tax loop...")
        collect_slot_owner_tax.start()
    else:
        print("⏩ Tax loop already running, skipping start.")


    # Start automatic main Stake leaderboard
    await init_stake_main_leaderboard_db()

    if not stake_main_leaderboard_updater.is_running():
        stake_main_leaderboard_updater.start()
        print("▶️ Main Stake leaderboard updater started")

    await init_stake_wager_races_db()

    if not wager_race_winner_checker.is_running():
        wager_race_winner_checker.start()
        print("🏁 Wager Race winner checker started")


    try:
        await bot.tree.sync()
        print("✅ Slash commands synced.")
    except Exception as e:
        print(f"❌ Sync error: {e}")

    if not check_stream.is_running():
        check_stream.start()
        print("▶️ Kick stream checker started")

    # ==========================================
    # KICK SUBSCRIPTION MANAGER STARTUP
    # ==========================================

    try:
        await init_kick_subscription_db()

        if KICK_SUB_ENABLED:

            if not check_kick_subscriptions.is_running():

                check_kick_subscriptions.start()

                print(
                    "✅ Kick subscription monitor started",
                    flush=True
                )

        else:

            print(
                "ℹ️ Kick subscription monitor disabled",
                flush=True
            )

    except Exception as e:

        print(
            f"❌ Kick subscription manager startup error: {e}",
            flush=True
        )


    if not auto_reminder.is_running():
        auto_reminder.start()

    if not send_jokes.is_running():
        send_jokes.start()

    if not auto_scrape_slots.is_running():
        auto_scrape_slots.start()
        print("▶️ Auto slot scraper started (6h loop)")


async def load_extensions():
    await bot.load_extension("cogs.affiliate")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

        # Fetch roll channel ID from DB
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
                "SELECT roll_channel_id FROM monopoly_channels WHERE guild_id=?",
                (message.guild.id,)
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return  # No roll channel set
            roll_channel_id = row[0]

        # Only restrict messages in the roll channel
    if message.channel.id == roll_channel_id:
        # Allow slash commands only (ignore messages starting with "/")
        if not message.content.startswith("/monopoly_roll"):
            try:
                await message.delete()
            except:
                pass
            warning_msg = await message.channel.send(
                f"❌ Only `/monopoly_roll` command is allowed in this channel, {message.author.mention}.",
            )
            # Auto-delete warning after 5-7 seconds
            await asyncio.sleep(6)
            await warning_msg.delete()
            return

        # Fetch command channel ID
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
                "SELECT commands_channel_id FROM monopoly_channels WHERE guild_id=?",
                (message.guild.id,)
        ) as cursor:
            row = await cursor.fetchone()
            if not row or not row[0]:
                return
            commands_channel_id = row[0]

    if message.channel.id == commands_channel_id:
        # If the message is not a slash command, delete it
        if not message.content.startswith("/"):
            try:
                await message.delete()
            except discord.Forbidden:
                pass  # no permission to delete

            # Send ephemeral-like message
            try:
                await message.channel.send(
                    f"{message.author.mention} ⚠️ Only the following commands are allowed here:\n"
                    + "\n".join(f"/{cmd}" for cmd in ALLOWED_COMMANDS),
                    delete_after=8  # deletes automatically after 8 seconds
                )
            except:
                pass

    # Channels to enforce bot-only posting
    read_only_ids = [
        RULES_CHANNEL_ID,
        REDEEM_CHANNEL_ID,
        JOIN_CHANNEL_ID,
        GIVEAWAY_CHANNEL_ID,
        MONOPOLY_TRANSACTIONS_CHANNEL_ID,
        TAX_CHANNEL_ID,
        ROLLS_HISTORY_CHANNEL_ID
    ]

    # Filter None just in case
    read_only_ids = [ch_id for ch_id in read_only_ids if ch_id]

    # If message is in a read-only channel, delete immediately
    if message.channel.id in read_only_ids:
        try:
            await message.delete()
        except discord.Forbidden:
            print(f"⚠️ Missing permission to delete message in {message.channel.name}")

        # DM user that they can't post (optional)
        try:
            await message.author.send(
                f"❌ You cannot send messages in {message.channel.mention}. Only the bot can post here."
            )
        except:
            pass  # ignore if user DMs are closed

        return  # stop processing commands in read-only channels

    # Only enforce for messages in the restricted channels
    if message.channel.id == ASK_CHANNEL_ID:
        # Check if the message is not invoking /random_slot
        if not message.content.startswith("/random_slot"):
            try:
                await message.delete()
                await message.channel.send(
                    f"{message.author.mention}, you can only use `/random_slot` in this channel!",
                    delete_after=5  # auto-delete the warning after 5 seconds
                )
            except discord.Forbidden:
                print("Missing permissions to delete message")
            return  # stop processing further

    elif message.channel.id == CALL_CHANNEL_ID:
        if not message.content.startswith("/slot_call"):
            try:
                await message.delete()
                await message.channel.send(
                    f"{message.author.mention}, you can only use `/slot_call` in this channel!",
                    delete_after=5
                )
            except discord.Forbidden:
                print("Missing permissions to delete message")
            return

    # ✅ Kick username verification
    if message.channel.id == 1419716547643052042:
        new_nick = message.content.strip()

        if not new_nick:  # nothing typed
            await message.channel.send("❌ Please send your Kick username (1–32 characters) to complete verification.")
            return

        if 1 <= len(new_nick) <= 32:
            try:
                await message.author.edit(nick=new_nick)
                role = message.guild.get_role(1419593554988236872)
                if role:
                    await message.author.add_roles(role)

                await message.channel.send(
                    f"🚫 {message.author.mention}, only verified users can enter **Aaron Jay Casino HQ**.\n\n"
                    f"We need to confirm that your Kick username is **{new_nick}**. "
                    f"If it’s not, you’ll have to verify again.\n\n"
                    f"📍 Please go to <#1248867557138497547> and verify to gain access to all channels.\n"
                )

            except discord.Forbidden:
                await message.channel.send("❌ I don't have permission to change your nickname or assign the role.")
            except discord.HTTPException as e:
                await message.channel.send(f"❌ Could not verify username. `{e}`")
        else:
            await message.channel.send("❌ Please send your Kick username (1–32 characters) to complete verification.")
            print(f"Raw message: {message.content!r} | author={message.author}")

        return

    # 🎯 GTB game handling
    if message.channel.id in ALLOWED_CHANNEL_IDS:
        cursor.execute("SELECT active FROM gtb_state WHERE id = 1")
        result = cursor.fetchone()
        if not result or result[0] == 0:
            return

        content = message.content.strip().replace(",", "")
        try:
            guess = float(content)
        except ValueError:
            await message.delete()
            await message.channel.send(f"{message.author.mention}, please enter a valid number like `420.69`.")
            return

        if guess <= 0 or guess > 1_000_000:
            await message.delete()
            await message.channel.send(f"{message.author.mention}, your guess must be between 1 and 1,000,000.")
            return

        cursor.execute("SELECT 1 FROM gtb_guesses WHERE user_id = ?", (message.author.id,))
        if cursor.fetchone():
            await message.delete()
            await message.channel.send(f"{message.author.mention}, you've already submitted a guess.")
            return

        try:
            cursor.execute(
                "INSERT INTO gtb_guesses (user_id, username, guess) VALUES (?, ?, ?)",
                (message.author.id, message.author.display_name, guess)
            )
            conn.commit()
        except Exception as e:
            await message.channel.send(f"❌ Error saving guess: `{e}`")
            return

        await message.channel.send(f"{message.author.mention} guessed **${guess:,.2f}** ✅")

    # ✅ Always call this at the very end
    await bot.process_commands(message)


# ============================================================
# TIMESTAMP FORMATTER
# Discord automatically displays this in each viewer's
# local timezone.
# ============================================================

def format_stake_timestamp(timestamp):

    if not timestamp:
        return "Unknown"

    try:
        if isinstance(timestamp, (int, float)):
            dt = datetime.fromtimestamp(
                timestamp,
                tz=timezone.utc
            )
        else:
            dt = datetime.fromisoformat(
                str(timestamp).replace("Z", "+00:00")
            )

            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)

        unix_time = int(dt.timestamp())

        return (
            f"<t:{unix_time}:F>\n"
            f"<t:{unix_time}:R>"
        )

    except (ValueError, TypeError, OverflowError):
        return "Unknown"


# ============================================================
# NUMBER FORMATTER
# ============================================================

def parse_stake_amount(value):

    if value is None:
        return 0.0

    try:
        cleaned = str(value).replace(",", "")
        cleaned = cleaned.replace("$", "")
        cleaned = cleaned.strip()

        if not cleaned:
            return 0.0

        return float(cleaned)

    except (ValueError, TypeError):
        return 0.0


# ============================================================
# FETCH STAKE MONTHLY LEADERBOARD
# ============================================================

async def fetch_stake_monthly_leaderboard():

    if not STAKE_API_TOKEN:
        raise RuntimeError(
            "STAKE_API_TOKEN is missing. "
            "Check your .env file or Render environment variables."
        )

    headers = {
        "x-access-token": STAKE_API_TOKEN,
        "Accept": "text/csv"
    }

    all_players = []
    last_updated = None

    timeout = aiohttp.ClientTimeout(total=60)

    async with aiohttp.ClientSession(
        timeout=timeout
    ) as session:

        offset = 0

        for page_number in range(STAKE_MAX_PAGES):

            params = {
                "timePeriod": "currentMonth",
                "isStakeExclusive": "false",
                "limit": STAKE_PAGE_SIZE,
                "offset": offset
            }

            async with session.get(
                STAKE_API_URL,
                headers=headers,
                params=params
            ) as response:

                response_text = await response.text()

                if response.status != 200:
                    raise RuntimeError(
                        f"Stake API returned HTTP {response.status}: "
                        f"{response_text[:500]}"
                    )

                if not response_text.strip():
                    break

                reader = csv.DictReader(
                    io.StringIO(response_text)
                )

                rows = list(reader)

                if not rows:
                    break

                for row in rows:

                    # Normalize CSV column names
                    normalized = {
                        str(key).strip().lower(): value
                        for key, value in row.items()
                        if key is not None
                    }

                    username = (
                        normalized.get("user_name")
                        or normalized.get("username")
                        or normalized.get("user")
                    )

                    wager = (
                        normalized.get(
                            "total_wagered_amount (usd)"
                        )
                        or normalized.get(
                            "total_wagered_amount"
                        )
                    )

                    updated = normalized.get(
                        "last_updated_at"
                    )

                    if updated and not last_updated:
                        last_updated = updated

                    if not username:
                        continue

                    wager_amount = parse_stake_amount(wager)

                    all_players.append({
                        "username": str(username).strip(),
                        "wager": wager_amount
                    })

                # Move to the next API page
                offset += len(rows)

                if len(rows) < STAKE_PAGE_SIZE:
                    break

    # Sort highest wager first
    all_players.sort(
        key=lambda player: player["wager"],
        reverse=True
    )

    return all_players, last_updated


def mask_stake_username(username):
    username = str(username).strip()

    if len(username) <= 3:
        return "*" * len(username)

    return "*" * (len(username) - 3) + username[-3:]

# ============================================================
# LEADERBOARD EMBED
# ============================================================

def create_stake_leaderboard_embed(
    players,
    page,
    last_updated
):

    total_players = len(players)

    total_pages = max(
        1,
        (total_players + STAKE_DISPLAY_SIZE - 1)
        // STAKE_DISPLAY_SIZE
    )

    start = page * STAKE_DISPLAY_SIZE
    end = start + STAKE_DISPLAY_SIZE

    page_players = players[start:end]

    embed = discord.Embed(
        title="🏆 Stake Monthly Wager Leaderboard",
        description=(
            "Current month's leaderboard\n"
            "Ranked by total wager"
        ),
        color=discord.Color.gold()
    )

    if not page_players:
        embed.description = "No leaderboard players found."
    else:

        leaderboard_text = []

        for index, player in enumerate(
            page_players,
            start=start + 1
        ):

            username = mask_stake_username(player["username"])
            wager = player["wager"]

            leaderboard_text.append(
                f"**#{index}** {username}\n"
                f"💰 **${wager:,.2f}**"
            )

        embed.add_field(
            name="Players",
            value="\n\n".join(leaderboard_text),
            inline=False
        )

    embed.add_field(
        name="Last Updated",
        value=format_stake_timestamp(last_updated),
        inline=False
    )

    embed.set_footer(
        text=(
            f"Page {page + 1}/{total_pages} "
            f"• {total_players:,} players"
        )
    )

    return embed



# ============================================================
# PERSISTENT MAIN STAKE LEADERBOARD VIEW
# ============================================================

class StakeLeaderboardView(discord.ui.View):

    def __init__(self, players, last_updated, page=0):

        super().__init__(timeout=None)

        self.players = players
        self.last_updated = last_updated
        self.page = page

        self.user_cooldowns = {}

        self.total_pages = max(
            1,
            (
                len(players) + STAKE_DISPLAY_SIZE - 1
            ) // STAKE_DISPLAY_SIZE
        )

        self.update_buttons()

    def update_buttons(self):

        self.total_pages = max(
            1,
            (
                len(self.players) + STAKE_DISPLAY_SIZE - 1
            ) // STAKE_DISPLAY_SIZE
        )

        self.page = max(
            0,
            min(self.page, self.total_pages - 1)
        )

        self.previous_button.disabled = self.page <= 0
        self.next_button.disabled = self.page >= self.total_pages - 1

    async def interaction_check(self, interaction):

        now = asyncio.get_running_loop().time()
        user_id = interaction.user.id

        last_click = self.user_cooldowns.get(user_id, 0)

        if now - last_click < 3:

            await interaction.response.send_message(
                "⏳ Please wait 3 seconds before using the buttons again.",
                ephemeral=True
            )

            return False

        self.user_cooldowns[user_id] = now

        return True

    async def update_message(self, interaction):

        self.update_buttons()

        embed = create_stake_leaderboard_embed(
            self.players,
            self.page,
            self.last_updated
        )

        await interaction.response.edit_message(
            embed=embed,
            view=self
        )

    @discord.ui.button(
        label="Previous",
        style=discord.ButtonStyle.secondary,
        emoji="⬅️",
        custom_id="stake_main_leaderboard_previous"
    )
    async def previous_button(self, interaction, button):

        if self.page > 0:
            self.page -= 1

        await self.update_message(interaction)

    @discord.ui.button(
        label="Next",
        style=discord.ButtonStyle.primary,
        emoji="➡️",
        custom_id="stake_main_leaderboard_next"
    )
    async def next_button(self, interaction, button):

        if self.page < self.total_pages - 1:
            self.page += 1

        await self.update_message(interaction)


# ============================================================
# STAKE REFERRAL REGISTRATION
# ============================================================

async def init_stake_referrals_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS stake_referrals (
                discord_user_id INTEGER PRIMARY KEY,
                stake_username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                registered_by INTEGER NOT NULL,
                registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()


@bot.tree.command(
    name="stake_referrals",
    description="Register a Discord member's Stake username."
)
async def stake_referrals(
    interaction: discord.Interaction,
    member: discord.Member,
    stake_username: str
):

    # Only the authorized admin can use this command
    if interaction.user.id != STAKE_ADMIN_ID:
        await interaction.response.send_message(
            "You are not authorized to use this command.",
            ephemeral=True
        )
        return

    if interaction.guild is None:
        await interaction.response.send_message(
            "This command can only be used inside a server.",
            ephemeral=True
        )
        return

    await interaction.response.defer(ephemeral=True)

    # Clean the submitted username
    stake_username = stake_username.strip()

    if not stake_username or len(stake_username) > 100:
        await interaction.followup.send(
            "Please enter a valid Stake username.",
            ephemeral=True
        )
        return

    if any(char.isspace() for char in stake_username):
        await interaction.followup.send(
            "Stake usernames cannot contain spaces.",
            ephemeral=True
        )
        return

    # Find the Stake role
    role = interaction.guild.get_role(STAKE_ROLE_ID)

    if role is None:
        await interaction.followup.send(
            "The configured Stake role was not found in this server.",
            ephemeral=True
        )
        return

    # Check bot permissions and role hierarchy
    bot_member = interaction.guild.me

    if bot_member is None or not bot_member.guild_permissions.manage_roles:
        await interaction.followup.send(
            "I need the Manage Roles permission to assign the Stake role.",
            ephemeral=True
        )
        return

    if not role.is_assignable():
        await interaction.followup.send(
            "I cannot assign the Stake role. "
            "Please move my bot role above the Stake role "
            "in Server Settings → Roles.",
            ephemeral=True
        )
        return

    # Save the Discord-to-Stake username mapping
    try:
        await init_stake_referrals_db()

        async with aiosqlite.connect(DB_PATH) as db:

            await db.execute("""
                INSERT INTO stake_referrals (
                    discord_user_id,
                    stake_username,
                    registered_by
                )
                VALUES (?, ?, ?)

                ON CONFLICT(discord_user_id)
                DO UPDATE SET
                    stake_username = excluded.stake_username,
                    registered_by = excluded.registered_by,
                    registered_at = CURRENT_TIMESTAMP
            """, (
                member.id,
                stake_username,
                interaction.user.id
            ))

            await db.commit()

    except aiosqlite.IntegrityError:

        await interaction.followup.send(
            f"❌ The Stake username **{stake_username}** "
            "is already registered to another Discord account.",
            ephemeral=True
        )
        return

    except Exception as error:

        print("[STAKE REFERRAL DB ERROR]", repr(error))

        await interaction.followup.send(
            "❌ Failed to save the Stake registration. "
            "Check the bot console for details.",
            ephemeral=True
        )
        return

    # Assign Stake role after successful database save
    try:

        if role not in member.roles:
            await member.add_roles(
                role,
                reason=f"Stake username registered by {interaction.user}"
            )

        await interaction.followup.send(
            f"✅ **Stake registration successful!**\n\n"
            f"**Discord member:** {member.mention}\n"
            f"**Stake username:** `{stake_username}`\n"
            f"**Role assigned:** {role.mention}\n\n"
            "The member is now registered in the Stake database.",
            ephemeral=True
        )

    except discord.Forbidden:

        await interaction.followup.send(
            "⚠️ The username was saved successfully, "
            "but I couldn't assign the Stake role. "
            "Please check my role permissions.",
            ephemeral=True
        )

    except Exception as error:

        print("[STAKE ROLE ERROR]", repr(error))

        await interaction.followup.send(
            "⚠️ The username was saved, but role assignment failed. "
            "Check the bot console.",
            ephemeral=True
        )


# ============================================================
# WAGER RACE LEADERBOARD EMBEDS
# ============================================================

def create_wager_race_header(race, last_updated):

    prizes = [
        Decimal(value)
        for value in json.loads(race["prizes"])
    ]

    total_prize_pool = sum(prizes)

    embed = discord.Embed(
        title=f"🏆 ${total_prize_pool:,.2f} WAGER RACE",
        description=(
            "**Wager Race Leaderboard**\n\n"
            f"📅 **Start:** {format_wager_race_date(race['start_date'])}\n"
            f"📅 **End:** {format_wager_race_date(race['end_date'])}\n\n"
            f"**🏅 Prizes**\n"
            f"{format_wager_race_prizes(prizes)}"
        ),
        color=discord.Color.gold()
    )

    embed.add_field(
        name="Last Updated",
        value=format_stake_timestamp(last_updated),
        inline=False
    )

    embed.set_footer(
        text="Wager Race • Only registered Stake role members are eligible"
    )

    return embed


def create_wager_race_player_embed(
    player,
    rank,
    page,
    total_pages
):

    member = player["member"]

    embed = discord.Embed(
        title=f"#{rank} — {member.display_name}",
        description=(
            f"**Discord:** {member.mention}\n"
            f"**Stake Username:** `{player['username']}`\n\n"
            f"💰 **Wager:** ${player['wager']:,.2f}"
        ),
        color=discord.Color.gold()
    )

    if member.display_avatar:
        embed.set_thumbnail(
            url=member.display_avatar.url
        )

    embed.set_footer(
        text=f"Page {page + 1}/{total_pages}"
    )

    return embed


def create_wager_race_embeds(
    players,
    page,
    race,
    last_updated
):

    total_players = len(players)

    total_pages = max(
        1,
        (total_players + STAKE_RACE_DISPLAY_SIZE - 1)
        // STAKE_RACE_DISPLAY_SIZE
    )

    page = max(0, min(page, total_pages - 1))

    start = page * STAKE_RACE_DISPLAY_SIZE
    end = start + STAKE_RACE_DISPLAY_SIZE

    page_players = players[start:end]

    embeds = [
        create_wager_race_header(race, last_updated)
    ]

    for index, player in enumerate(
        page_players,
        start=start + 1
    ):

        embeds.append(
            create_wager_race_player_embed(
                player,
                index,
                page,
                total_pages
            )
        )

    return embeds

# ============================================================
# WAGER RACE LEADERBOARD PAGINATION
# ============================================================

class WagerRaceLeaderboardView(discord.ui.View):

    def __init__(
        self,
        players,
        race,
        last_updated
    ):

        super().__init__(timeout=300)

        self.players = players
        self.race = race
        self.last_updated = last_updated

        self.page = 0

        self.total_pages = max(
            1,
            (len(players) + STAKE_RACE_DISPLAY_SIZE - 1)
            // STAKE_RACE_DISPLAY_SIZE
        )

        self.update_buttons()

    def update_buttons(self):

        self.total_pages = max(
            1,
            (len(self.players) + STAKE_RACE_DISPLAY_SIZE - 1)
            // STAKE_RACE_DISPLAY_SIZE
        )

        self.page = max(
            0,
            min(self.page, self.total_pages - 1)
        )

        self.previous_button.disabled = self.page <= 0

        self.next_button.disabled = (
            self.page >= self.total_pages - 1
        )

    async def update_message(self, interaction):

        self.update_buttons()

        embeds = create_wager_race_embeds(
            self.players,
            self.page,
            self.race,
            self.last_updated
        )

        await interaction.response.edit_message(
            embeds=embeds,
            view=self
        )

    @discord.ui.button(
        label="Previous",
        style=discord.ButtonStyle.secondary,
        emoji="⬅️"
    )
    async def previous_button(
        self,
        interaction,
        button
    ):

        if self.page > 0:
            self.page -= 1

        await self.update_message(interaction)

    @discord.ui.button(
        label="Next",
        style=discord.ButtonStyle.primary,
        emoji="➡️"
    )
    async def next_button(
        self,
        interaction,
        button
    ):

        if self.page < self.total_pages - 1:
            self.page += 1

        await self.update_message(interaction)


# ============================================================
# WAGER RACE LEADERBOARD COMMAND
# ============================================================

@bot.tree.command(
    name="wager_races_leaderboard",
    description="View the current Wager Race leaderboard"
)
async def wager_races_leaderboard(
    interaction: discord.Interaction
):

    await interaction.response.defer()

    try:

        # ----------------------------------------------------
        # CHECK FOR ACTIVE RACE
        # ----------------------------------------------------

        race = await get_active_wager_race()

        if not race:

            await interaction.followup.send(
                "🏁 **There is currently no active Wager Race!**\n\n"
                "Stay tuned for the next competition. "
                "Get ready to wager and compete for the prizes! 🎉"
            )

            return

        # ----------------------------------------------------
        # FETCH STAKE DATA FOR THE RACE DATE RANGE
        # ----------------------------------------------------

        players, last_updated = (
            await fetch_stake_wager_race_leaderboard(
                race["start_date"],
                race["end_date"]
            )
        )

        username_to_wager = {
            player["username"].strip().casefold(): player["wager"]
            for player in players
        }

        # ----------------------------------------------------
        # GET REGISTERED STAKE REFERRALS
        # ----------------------------------------------------

        await init_stake_referrals_db()

        async with aiosqlite.connect(DB_PATH) as db:

            async with db.execute("""
                SELECT discord_user_id, stake_username
                FROM stake_referrals
            """) as cursor:

                referral_rows = await cursor.fetchall()

        referral_map = {
            int(user_id): stake_username.strip()
            for user_id, stake_username in referral_rows
        }

        # ----------------------------------------------------
        # FILTER STAKE ROLE MEMBERS
        # ----------------------------------------------------

        guild_obj = interaction.guild

        if guild_obj is None:
            await interaction.followup.send(
                "❌ This command can only be used inside the server."
            )
            return

        role = guild_obj.get_role(STAKE_RACE_ROLE_ID)

        if role is None:
            await interaction.followup.send(
                "❌ The Stake role could not be found. "
                "Please check the configured role ID."
            )
            return

        ranked_players = []

        async for member in guild_obj.fetch_members(limit=None):

            if role not in member.roles:
                continue

            stake_username = referral_map.get(member.id)

            if not stake_username:
                continue

            username_key = stake_username.casefold()

            wager = username_to_wager.get(username_key)

            if wager is None:
                continue

            ranked_players.append({
                "member": member,
                "username": stake_username,
                "wager": wager
            })

        # ----------------------------------------------------
        # SORT PLAYERS BY WAGER
        # ----------------------------------------------------

        ranked_players.sort(
            key=lambda player: player["wager"],
            reverse=True
        )

        # ----------------------------------------------------
        # CREATE LEADERBOARD
        # ----------------------------------------------------

        view = WagerRaceLeaderboardView(
            ranked_players,
            race,
            last_updated
        )

        embeds = create_wager_race_embeds(
            ranked_players,
            0,
            race,
            last_updated
        )

        await interaction.followup.send(
            embeds=embeds,
            view=view
        )

        print(
            "[WAGER RACE LEADERBOARD]",
            f"Race ID: {race['id']}",
            f"Period: {race['start_date']} to {race['end_date']}",
            f"Eligible players: {len(ranked_players)}"
        )

    except Exception as error:

        print(
            f"[WAGER RACE LEADERBOARD ERROR] {error}"
        )

        await interaction.followup.send(
            "❌ Something went wrong while loading the Wager Race leaderboard. "
            "Please check the bot logs."
        )


# ============================================================
# FETCH STAKE MAIN LEADERBOARD (15TH - 14TH UTC)
# ============================================================

from datetime import datetime, timezone

async def fetch_stake_main_leaderboard():

    if not STAKE_API_TOKEN:
        raise RuntimeError(
            "STAKE_API_TOKEN is missing. "
            "Check your .env file or Render environment variables."
        )

    # Current date and time in UTC
    now = datetime.now(timezone.utc)

    # Determine the current competition cycle
    if now.day >= 15:
        start_year = now.year
        start_month = now.month

        if now.month == 12:
            end_year = now.year + 1
            end_month = 1
        else:
            end_year = now.year
            end_month = now.month + 1

    else:
        if now.month == 1:
            start_year = now.year - 1
            start_month = 12
        else:
            start_year = now.year
            start_month = now.month - 1

        end_year = now.year
        end_month = now.month

    # Competition starts on the 15th at 00:00 UTC
    start_date = datetime(
        start_year,
        start_month,
        15,
        0, 0, 0,
        tzinfo=timezone.utc
    )

    # Competition ends on the 14th at 23:59:59 UTC
    end_date = datetime(
        end_year,
        end_month,
        14,
        23, 59, 59,
        tzinfo=timezone.utc
    )

    # Stake customRange uses Unix timestamps in milliseconds
    start_timestamp = int(start_date.timestamp() * 1000)
    end_timestamp = int(end_date.timestamp() * 1000)

    headers = {
        "x-access-token": STAKE_API_TOKEN,
        "Accept": "text/csv"
    }

    all_players = []
    last_updated = None

    timeout = aiohttp.ClientTimeout(total=60)

    async with aiohttp.ClientSession(
        timeout=timeout
    ) as session:

        offset = 0

        for page_number in range(STAKE_MAX_PAGES):

            params = {
                "timePeriod": "customRange",
                "startDate": start_timestamp,
                "endDate": end_timestamp,
                "isStakeExclusive": "false",
                "limit": STAKE_PAGE_SIZE,
                "offset": offset
            }

            async with session.get(
                STAKE_API_URL,
                headers=headers,
                params=params
            ) as response:

                response_text = await response.text()

                if response.status != 200:
                    raise RuntimeError(
                        f"Stake API returned HTTP {response.status}: "
                        f"{response_text[:500]}"
                    )

                if not response_text.strip():
                    break

                reader = csv.DictReader(
                    io.StringIO(response_text)
                )

                rows = list(reader)

                if not rows:
                    break

                for row in rows:

                    normalized = {
                        str(key).strip().lower(): value
                        for key, value in row.items()
                        if key is not None
                    }

                    username = (
                        normalized.get("user_name")
                        or normalized.get("username")
                        or normalized.get("user")
                    )

                    wager = (
                        normalized.get(
                            "total_wagered_amount (usd)"
                        )
                        or normalized.get(
                            "total_wagered_amount"
                        )
                    )

                    updated = normalized.get(
                        "last_updated_at"
                    )

                    if updated and not last_updated:
                        last_updated = updated

                    if not username:
                        continue

                    wager_amount = parse_stake_amount(wager)

                    all_players.append({
                        "username": str(username).strip(),
                        "wager": wager_amount
                    })

                offset += len(rows)

                if len(rows) < STAKE_PAGE_SIZE:
                    break

    all_players.sort(
        key=lambda player: player["wager"],
        reverse=True
    )

    print(
        "[STAKE MAIN LEADERBOARD]",
        f"Period: {start_date.isoformat()} to {end_date.isoformat()}",
        f"Players: {len(all_players)}",
        f"Last updated: {last_updated}"
    )

    return all_players, last_updated


# ------------------------------------------------------------
# DATABASE
# ------------------------------------------------------------

async def init_stake_main_leaderboard_db():

    async with aiosqlite.connect(DB_PATH) as db:

        await db.execute("""
            CREATE TABLE IF NOT EXISTS stake_main_leaderboard (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                message_id INTEGER,
                last_updated TEXT
            )
        """)

        await db.execute("""
            INSERT OR IGNORE INTO stake_main_leaderboard (
                id,
                message_id,
                last_updated
            )
            VALUES (1, NULL, NULL)
        """)

        await db.commit()


async def save_stake_main_leaderboard_state(
    message_id,
    last_updated
):

    async with aiosqlite.connect(DB_PATH) as db:

        await db.execute("""
            UPDATE stake_main_leaderboard
            SET message_id = ?,
                last_updated = ?
            WHERE id = 1
        """, (message_id, last_updated))

        await db.commit()


async def get_stake_main_leaderboard_state():

    async with aiosqlite.connect(DB_PATH) as db:

        async with db.execute("""
            SELECT message_id, last_updated
            FROM stake_main_leaderboard
            WHERE id = 1
        """) as cursor:

            return await cursor.fetchone()


# ------------------------------------------------------------
# AUTOMATIC REFRESH CHECK
# Checks Stake once per hour.
# ------------------------------------------------------------

@tasks.loop(minutes=60)
async def stake_main_leaderboard_updater():

    global STAKE_MAIN_LB_VIEW

    try:

        print(
            "🔄 Checking Stake main leaderboard refresh...",
            flush=True
        )

        # Fetch current 15th - 14th leaderboard
        players, last_updated = (
            await fetch_stake_main_leaderboard()
        )

        if not last_updated:

            print(
                "⚠️ Stake did not provide last_updated_at. "
                "Skipping this check.",
                flush=True
            )

            return

        if not players:

            print(
                "⚠️ No players returned. Keeping existing leaderboard.",
                flush=True
            )

            return

        # Get Discord channel
        channel = bot.get_channel(
            STAKE_MAIN_LB_CHANNEL_ID
        )

        if channel is None:

            channel = await bot.fetch_channel(
                STAKE_MAIN_LB_CHANNEL_ID
            )

        # Read saved message and refresh timestamp
        state = await get_stake_main_leaderboard_state()

        message_id = state[0]
        previous_updated = state[1]

        message = None

        # Find the existing leaderboard message
        if message_id:

            try:

                message = await channel.fetch_message(
                    message_id
                )

            except discord.NotFound:

                print(
                    "⚠️ Previous leaderboard message was deleted. "
                    "Creating a new one.",
                    flush=True
                )

                message_id = None

        # ----------------------------------------------------
        # CREATE MESSAGE IF IT DOES NOT EXIST
        # ----------------------------------------------------

        if message is None:

            view = StakeLeaderboardView(
                players,
                last_updated
            )

            embed = create_stake_leaderboard_embed(
                players,
                0,
                last_updated
            )

            message = await channel.send(
                embed=embed,
                view=view
            )

            STAKE_MAIN_LB_VIEW = view

            # Register persistent buttons
            bot.add_view(
                view,
                message_id=message.id
            )

            await save_stake_main_leaderboard_state(
                message.id,
                last_updated
            )

            print(
                f"✅ Main leaderboard created. Message ID: {message.id}",
                flush=True
            )

            return

        # ----------------------------------------------------
        # RESTORE PERSISTENT BUTTONS AFTER RESTART
        # ----------------------------------------------------

        if STAKE_MAIN_LB_VIEW is None:

            STAKE_MAIN_LB_VIEW = StakeLeaderboardView(
                players,
                last_updated
            )

            bot.add_view(
                STAKE_MAIN_LB_VIEW,
                message_id=message.id
            )

            print(
                "♻️ Main leaderboard buttons restored.",
                flush=True
            )

        # ----------------------------------------------------
        # CHECK WHETHER STAKE HAS REFRESHED
        # ----------------------------------------------------

        if str(last_updated) != str(previous_updated):

            print(
                "🆕 New Stake refresh detected!",
                flush=True
            )

            # Update the existing view
            STAKE_MAIN_LB_VIEW.players = players
            STAKE_MAIN_LB_VIEW.last_updated = last_updated

            # Start the updated leaderboard on page 1
            STAKE_MAIN_LB_VIEW.page = 0

            STAKE_MAIN_LB_VIEW.update_buttons()

            embed = create_stake_leaderboard_embed(
                players,
                0,
                last_updated
            )

            # Edit the SAME Discord message
            await message.edit(
                embed=embed,
                view=STAKE_MAIN_LB_VIEW
            )

            await save_stake_main_leaderboard_state(
                message.id,
                last_updated
            )

            print(
                "✅ Main leaderboard updated successfully!",
                flush=True
            )

        else:

            print(
                "⏳ No new Stake refresh yet. "
                "Keeping the existing leaderboard.",
                flush=True
            )

    except Exception as error:

        print(
            "[STAKE MAIN LEADERBOARD AUTO UPDATE ERROR]",
            repr(error),
            flush=True
        )


@stake_main_leaderboard_updater.before_loop
async def before_stake_main_leaderboard_updater():

    await bot.wait_until_ready()


# ============================================================
# WAGER RACE DATABASE
# ============================================================

async def init_stake_wager_races_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS wager_races (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                prizes TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                announced INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()


async def get_active_wager_race():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        async with db.execute("""
            SELECT *
            FROM wager_races
            WHERE status = 'active'
            ORDER BY id DESC
            LIMIT 1
        """) as cursor:
            row = await cursor.fetchone()

    return dict(row) if row else None


def parse_wager_race_date(value):
    """
    Accepts MM DD YYYY.
    Example: 11 28 2026
    Returns a date object.
    """
    try:
        return datetime.strptime(value.strip(), "%m %d %Y").date()
    except ValueError:
        raise ValueError(
            "Invalid date. Please use MM DD YYYY format. "
            "Example: 11 28 2026"
        )


def parse_wager_race_prizes(value):
    """
    Converts comma-separated prize amounts into a list of Decimal values.
    Example: 60,20,20
    """
    try:
        prizes = [
            Decimal(item.strip())
            for item in value.split(",")
        ]

        if not prizes:
            raise ValueError

        if any(not prize.is_finite() or prize <= 0 for prize in prizes):
            raise ValueError

        return prizes

    except (InvalidOperation, ValueError):
        raise ValueError(
            "Invalid prizes. Enter positive amounts separated by commas. "
            "Example: 60,20,20"
        )


def format_wager_race_date(value):
    parsed = datetime.strptime(value, "%Y-%m-%d").date()
    return parsed.strftime("%B %d, %Y")


def parse_stake_refresh_datetime(value):
    """
    Converts Stake's last_updated_at into an aware UTC datetime.
    Supports ISO timestamps and Unix timestamps.
    """
    if not value:
        return None

    try:
        text_value = str(value).strip()

        if text_value.isdigit():
            timestamp = float(text_value)

            # Milliseconds versus seconds
            if timestamp > 100000000000:
                timestamp /= 1000

            return datetime.fromtimestamp(timestamp, tz=timezone.utc)

        parsed = datetime.fromisoformat(
            text_value.replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc)

    except (ValueError, TypeError, OverflowError):
        return None


def format_wager_race_prizes(prizes):
    lines = []

    medals = ["🥇", "🥈", "🥉"]

    for index, prize in enumerate(prizes):
        medal = medals[index] if index < 3 else f"#{index + 1}"

        lines.append(
            f"{medal} **${Decimal(str(prize)):,.2f}**"
        )

    return "\n".join(lines)

# ============================================================
# FETCH STAKE WAGER RACE LEADERBOARD
# ============================================================

async def fetch_stake_wager_race_leaderboard(start_date, end_date):

    if not STAKE_API_TOKEN:
        raise RuntimeError("STAKE_API_TOKEN is missing.")

    start_datetime = datetime.combine(
        datetime.strptime(start_date, "%Y-%m-%d").date(),
        datetime.min.time(),
        tzinfo=timezone.utc
    )

    end_datetime = datetime.combine(
        datetime.strptime(end_date, "%Y-%m-%d").date(),
        datetime.max.time(),
        tzinfo=timezone.utc
    ).replace(microsecond=0)

    start_timestamp = int(start_datetime.timestamp() * 1000)
    end_timestamp = int(end_datetime.timestamp() * 1000)

    headers = {
        "x-access-token": STAKE_API_TOKEN,
        "Accept": "text/csv"
    }

    all_players = []
    last_updated = None

    timeout = aiohttp.ClientTimeout(total=60)

    async with aiohttp.ClientSession(timeout=timeout) as session:

        offset = 0

        for page_number in range(STAKE_MAX_PAGES):

            params = {
                "timePeriod": "customRange",
                "startDate": start_timestamp,
                "endDate": end_timestamp,
                "isStakeExclusive": "false",
                "limit": STAKE_PAGE_SIZE,
                "offset": offset
            }

            async with session.get(
                STAKE_API_URL,
                headers=headers,
                params=params
            ) as response:

                response_text = await response.text()

                if response.status != 200:
                    raise RuntimeError(
                        f"Stake API returned HTTP {response.status}: "
                        f"{response_text[:500]}"
                    )

                if not response_text.strip():
                    break

                reader = csv.DictReader(io.StringIO(response_text))
                rows = list(reader)

                if not rows:
                    break

                for row in rows:

                    normalized = {
                        str(key).strip().lower(): value
                        for key, value in row.items()
                        if key is not None
                    }

                    username = (
                        normalized.get("user_name")
                        or normalized.get("username")
                        or normalized.get("user")
                    )

                    wager = (
                        normalized.get("total_wagered_amount (usd)")
                        or normalized.get("total_wagered_amount")
                    )

                    updated = normalized.get("last_updated_at")

                    if updated and not last_updated:
                        last_updated = updated

                    if not username:
                        continue

                    wager_amount = parse_stake_amount(wager)

                    all_players.append({
                        "username": str(username).strip(),
                        "wager": wager_amount
                    })

                offset += len(rows)

                if len(rows) < STAKE_PAGE_SIZE:
                    break

    all_players.sort(
        key=lambda player: player["wager"],
        reverse=True
    )

    print(
        "[WAGER RACE]",
        f"Period: {start_datetime} to {end_datetime}",
        f"Players: {len(all_players)}",
        f"Stake refresh: {last_updated}"
    )

    return all_players, last_updated

# ============================================================
# START WAGER RACE COMMAND
# ============================================================

@bot.tree.command(
    name="wager_races_start",
    description="Start a new Wager Race"
)
@discord.app_commands.describe(
    start_date="Start date in MM DD YYYY format",
    end_date="End date in MM DD YYYY format",
    prizes="Comma-separated prizes. Example: 60,20,20"
)
async def wager_races_start(
    interaction: discord.Interaction,
    start_date: str,
    end_date: str,
    prizes: str
):

    if interaction.user.id != STAKE_RACE_ADMIN_ID:
        await interaction.response.send_message(
            "⛔ You are not allowed to start Wager Races.",
            ephemeral=True
        )
        return

    active_race = await get_active_wager_race()

    if active_race:
        await interaction.response.send_message(
            "🏁 There is already an active Wager Race!\n\n"
            "You can edit the current race using `/wager_races_edit`. "
            "Another race cannot be started until this one is completed.",
            ephemeral=True
        )
        return

    try:
        parsed_start = parse_wager_race_date(start_date)
        parsed_end = parse_wager_race_date(end_date)
        parsed_prizes = parse_wager_race_prizes(prizes)

        if parsed_end < parsed_start:
            raise ValueError(
                "The end date cannot be earlier than the start date."
            )

    except ValueError as error:
        await interaction.response.send_message(
            f"❌ {error}",
            ephemeral=True
        )
        return

    start_value = parsed_start.strftime("%Y-%m-%d")
    end_value = parsed_end.strftime("%Y-%m-%d")

    prizes_value = json.dumps(
        [str(prize) for prize in parsed_prizes]
    )

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO wager_races (
                start_date,
                end_date,
                prizes,
                status,
                announced
            )
            VALUES (?, ?, ?, 'active', 0)
        """, (
            start_value,
            end_value,
            prizes_value
        ))

        await db.commit()

    total_prize_pool = sum(parsed_prizes)

    embed = discord.Embed(
        title="🏁 Wager Race Started!",
        description=(
            f"**Start:** {parsed_start.strftime('%B %d, %Y')} UTC\n"
            f"**End:** {parsed_end.strftime('%B %d, %Y')} UTC\n\n"
            f"**Total Prize Pool:** ${total_prize_pool:,.2f}\n\n"
            f"{format_wager_race_prizes(parsed_prizes)}"
        ),
        color=discord.Color.gold()
    )

    await interaction.response.send_message(embed=embed)

    print(
        "[WAGER RACE]",
        f"Started: {start_value} to {end_value}",
        f"Prizes: {prizes_value}"
    )


# ============================================================
# EDIT WAGER RACE COMMAND
# ============================================================

@bot.tree.command(
    name="wager_races_edit",
    description="Edit the current Wager Race"
)
@discord.app_commands.describe(
    start_date="New start date in MM DD YYYY format",
    end_date="New end date in MM DD YYYY format",
    prizes="New comma-separated prizes. Example: 60,20,20"
)
async def wager_races_edit(
    interaction: discord.Interaction,
    start_date: str = None,
    end_date: str = None,
    prizes: str = None
):

    if interaction.user.id != STAKE_RACE_ADMIN_ID:
        await interaction.response.send_message(
            "⛔ You are not allowed to edit Wager Races.",
            ephemeral=True
        )
        return

    race = await get_active_wager_race()

    if not race:
        await interaction.response.send_message(
            "🏁 There is no active Wager Race to edit.",
            ephemeral=True
        )
        return

    if not any([start_date, end_date, prizes]):
        await interaction.response.send_message(
            "Please provide at least one field to edit.",
            ephemeral=True
        )
        return

    try:
        new_start = (
            parse_wager_race_date(start_date).strftime("%Y-%m-%d")
            if start_date else race["start_date"]
        )

        new_end = (
            parse_wager_race_date(end_date).strftime("%Y-%m-%d")
            if end_date else race["end_date"]
        )

        if new_end < new_start:
            raise ValueError(
                "The end date cannot be earlier than the start date."
            )

        new_prizes = (
            [str(prize) for prize in parse_wager_race_prizes(prizes)]
            if prizes else json.loads(race["prizes"])
        )

    except ValueError as error:
        await interaction.response.send_message(
            f"❌ {error}",
            ephemeral=True
        )
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            UPDATE wager_races
            SET start_date = ?,
                end_date = ?,
                prizes = ?
            WHERE id = ?
              AND status = 'active'
        """, (
            new_start,
            new_end,
            json.dumps(new_prizes),
            race["id"]
        ))

        await db.commit()

    prize_values = [Decimal(value) for value in new_prizes]
    total_prize_pool = sum(prize_values)

    embed = discord.Embed(
        title="✏️ Wager Race Updated!",
        description=(
            f"**Start:** {format_wager_race_date(new_start)} UTC\n"
            f"**End:** {format_wager_race_date(new_end)} UTC\n\n"
            f"**Total Prize Pool:** ${total_prize_pool:,.2f}\n\n"
            f"{format_wager_race_prizes(prize_values)}"
        ),
        color=discord.Color.blue()
    )

    await interaction.response.send_message(embed=embed)


# ============================================================
# AUTOMATIC WAGER RACE WINNER ANNOUNCEMENT
# ============================================================

@tasks.loop(minutes=10)
async def wager_race_winner_checker():

    race = await get_active_wager_race()

    if not race:
        return

    end_datetime = datetime.combine(
        datetime.strptime(race["end_date"], "%Y-%m-%d").date(),
        datetime.max.time(),
        tzinfo=timezone.utc
    ).replace(microsecond=0)

    now = datetime.now(timezone.utc)

    if now < end_datetime:
        return

    try:
        players, last_updated = (
            await fetch_stake_wager_race_leaderboard(
                race["start_date"],
                race["end_date"]
            )
        )

        refresh_datetime = parse_stake_refresh_datetime(last_updated)

        if not refresh_datetime or refresh_datetime <= end_datetime:
            print(
                "[WAGER RACE] Waiting for a Stake refresh after race end.",
                last_updated
            )
            return

        guild_obj = bot.get_guild(GUILD_ID)

        if guild_obj is None:
            print("[WAGER RACE] Guild not found.")
            return

        announcement_channel = bot.get_channel(
            STAKE_RACE_ANNOUNCEMENT_CHANNEL_ID
        )

        if announcement_channel is None:
            announcement_channel = await bot.fetch_channel(
                STAKE_RACE_ANNOUNCEMENT_CHANNEL_ID
            )

        # Build a mapping of Stake usernames to wagers.
        username_to_wager = {
            player["username"].strip().casefold(): player["wager"]
            for player in players
        }

        # Get registered Discord-to-Stake usernames.
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("""
                SELECT discord_user_id, stake_username
                FROM stake_referrals
            """) as cursor:
                referral_rows = await cursor.fetchall()

        referral_map = {
            int(user_id): stake_username.strip()
            for user_id, stake_username in referral_rows
        }

        role = guild_obj.get_role(STAKE_RACE_ROLE_ID)

        if role is None:
            print("[WAGER RACE] Stake role not found.")
            return

        ranked_players = []

        async for member in guild_obj.fetch_members(limit=None):

            if role not in member.roles:
                continue

            stake_username = referral_map.get(member.id)

            if not stake_username:
                continue

            wager = username_to_wager.get(
                stake_username.casefold()
            )

            if wager is None:
                continue

            ranked_players.append({
                "member": member,
                "username": stake_username,
                "wager": wager
            })

        ranked_players.sort(
            key=lambda player: player["wager"],
            reverse=True
        )

        prizes = [
            Decimal(value)
            for value in json.loads(race["prizes"])
        ]

        winner_count = min(len(prizes), len(ranked_players))

        embed = discord.Embed(
            title="🏆 WAGER RACE RESULTS",
            description=(
                f"**Race Period:** "
                f"{format_wager_race_date(race['start_date'])} – "
                f"{format_wager_race_date(race['end_date'])}\n\n"
            ),
            color=discord.Color.gold()
        )

        if winner_count == 0:
            embed.description += (
                "There were no eligible registered participants "
                "for this Wager Race."
            )
        else:
            medals = ["🥇", "🥈", "🥉"]

            for index in range(winner_count):
                player = ranked_players[index]
                medal = (
                    medals[index]
                    if index < 3
                    else f"**#{index + 1}**"
                )

                embed.add_field(
                    name=f"{medal} {player['member'].display_name}",
                    value=(
                        f"Discord: {player['member'].mention}\n"
                        f"Stake: `{player['username']}`\n"
                        f"Wager: **${player['wager']:,.2f}**\n"
                        f"Prize: **${prizes[index]:,.2f}**"
                    ),
                    inline=False
                )

        embed.set_footer(
            text=f"Last Updated: {format_stake_timestamp(last_updated)}"
        )

        await announcement_channel.send(
            content="🎉 **The Wager Race has ended! Congratulations to our winners!**",
            embed=embed
        )

        # Mark the race completed only after the announcement succeeds.
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("""
                UPDATE wager_races
                SET status = 'completed',
                    announced = 1
                WHERE id = ?
                  AND status = 'active'
            """, (race["id"],))

            await db.commit()

        print("[WAGER RACE] Winners announced successfully.")

    except Exception as error:
        print(f"[WAGER RACE] Winner checker error: {error}")


@wager_race_winner_checker.before_loop
async def before_wager_race_winner_checker():
    await bot.wait_until_ready()



# Run the bot
if __name__ == "__main__":
    bot.run(TOKEN)
