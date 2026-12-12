"""
Каноничные данные Pet Simulator X 2021 — от Релиза до Fantasy World II (без Hell / Heaven / Tech):
  • Мир 1: Spawn World (9 биомов + Dominus Gate + Magma Chest, 17 яиц + Golden)
  • Мир 2: ✨ Fantasy World I & II (Enchanted Forest, Ancient, Samurai, Candy, Haunted + 5 яиц + Golden)
  • 🔮 Enchanting Circle (13 чар, включая [UNIQUE] Glittering, Magnet, Royalty!)
  • 🎫 11 каноничных Геймпассов (покупка за ⭐ Telegram Stars ИЛИ за 💎 Diamonds!)
  • 🏆 10 Достижений (+ питомец Achievement Dragon) и ☀️ Ежедневные Квесты
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

RARITIES: Dict[str, Dict[str, Any]] = {
    "basic":     {"name": "Basic",     "ico": "⚪️", "w": 1},
    "rare":      {"name": "Rare",      "ico": "🔵", "w": 2},
    "epic":      {"name": "Epic",      "ico": "🟣", "w": 3},
    "legendary": {"name": "Legendary", "ico": "🟡", "w": 4},
    "mythical":  {"name": "Mythical",  "ico": "🔴", "w": 5},
    "exclusive": {"name": "Exclusive", "ico": "🩷", "w": 6},
    "huge":      {"name": "Huge",      "ico": "👑", "w": 7},
}

TIERS: Dict[str, Dict[str, Any]] = {
    "normal":  {"name": "Обычный",  "ico": "",   "mult": 1.0},
    "golden":  {"name": "Golden",   "ico": "🌟", "mult": 3.0},
    "rainbow": {"name": "Rainbow",  "ico": "🌈", "mult": 7.0},
}

MACHINE_ODDS: Dict[int, int] = {1: 13, 2: 29, 3: 47, 4: 63, 5: 88, 6: 100}

DOMINUS_GATE_COST_GEMS = 100_000
FANTASY_CANNON_COST_COINS = 250_000_000
ENCHANT_ROLL_COST_GEMS = 10_000

# -------------------- 11 КАНОНИЧНЫХ ГЕЙМПАССОВ (⭐ STARS + 💎 DIAMONDS) --------------------

GAMEPASSES: Dict[str, Dict[str, Any]] = {
    "pet_storage": {
        "name": "Pet Storage", "ico": "🎒", "stars": 35, "gems": 25_000, "req": None,
        "desc": "+100 слотов в инвентаре (стакается)",
    },
    "egg_skip": {
        "name": "Egg Opening Skip", "ico": "⚡", "stars": 50, "gems": 45_000, "req": None,
        "desc": "Ускоренное открытие + открывает x8 яиц (в паре с Triple Eggs)",
    },
    "auto_hatch": {
        "name": "Auto Hatch", "ico": "🤖", "stars": 60, "gems": 65_000, "req": None,
        "desc": "Открытие сериями x10 и x25 яиц в 1 клик!",
    },
    "teleport": {
        "name": "Teleport", "ico": "📡", "stars": 75, "gems": 50_000, "req": None,
        "desc": "Доступ ко всем машинам и чарам из любой зоны + 50% скидка на Fusing",
    },
    "hoverboard": {
        "name": "Hoverboard", "ico": "🛹", "stars": 95, "gems": 75_000, "req": None,
        "desc": "+40% доход AFK-фарма и +15% к урону команды!",
    },
    "equip_8": {
        "name": "8 Pets Equipped", "ico": "🐾", "stars": 130, "gems": 110_000, "req": None,
        "desc": "+4 слота команды (8 питомцев вместо 4!)",
    },
    "super_storage": {
        "name": "Super Pet Storage", "ico": "🎒", "stars": 150, "gems": 140_000, "req": None,
        "desc": "+500 слотов в инвентаре (стакается)",
    },
    "vip": {
        "name": "VIP", "ico": "👑", "stars": 150, "gems": 150_000, "req": None,
        "desc": "VIP-зона (сундук раз в 4ч), тег [VIP] в топах и +25% 💎 Diamonds!",
    },
    "lucky": {
        "name": "Lucky", "ico": "🍀", "stars": 150, "gems": 160_000, "req": None,
        "desc": "Постоянно x2 к удаче в яйцах (стакается с бустами!)",
    },
    "triple_eggs": {
        "name": "Triple Eggs", "ico": "🥚", "stars": 250, "gems": 220_000, "req": None,
        "desc": "Открытие сразу x3 яиц за раз (или x8 с Egg Skip!)",
    },
    "equip_15": {
        "name": "15 Pets Equipped", "ico": "🔥", "stars": 500, "gems": 650_000, "req": "equip_8",
        "desc": "+7 слотов команды (15 петов одновременно! Требует 8 Pets Equipped)",
    },
}

# -------------------- 🔮 ЭНЧАНТЫ (ENCHANTING CIRCLE В FANTASY WORLD) --------------------

ENCHANTS: Dict[str, Dict[str, Any]] = {
    "coins_3":    {"name": "Coins III",         "ico": "💰", "w": 16.0, "unique": False, "coins_pct": 35,  "desc": "+35% 💰 Coins"},
    "coins_5":    {"name": "Coins V",           "ico": "💰", "w": 7.0,  "unique": False, "coins_pct": 75,  "desc": "+75% 💰 Coins"},
    "fcoins_3":   {"name": "Fantasy Coins III", "ico": "🌟", "w": 15.0, "unique": False, "fcoins_pct": 35, "desc": "+35% 🌟 Fantasy Coins"},
    "fcoins_5":   {"name": "Fantasy Coins V",   "ico": "🌟", "w": 6.5,  "unique": False, "fcoins_pct": 75, "desc": "+75% 🌟 Fantasy Coins"},
    "gems_3":     {"name": "Diamonds III",      "ico": "💎", "w": 14.0, "unique": False, "gems_pct": 35,   "desc": "+35% 💎 Diamonds"},
    "gems_5":     {"name": "Diamonds V",        "ico": "💎", "w": 6.0,  "unique": False, "gems_pct": 75,   "desc": "+75% 💎 Diamonds"},
    "str_3":      {"name": "Strength III",      "ico": "⚔️", "w": 14.0, "unique": False, "dmg_pct": 35,    "desc": "+35% ⚔️ Сила пета"},
    "str_5":      {"name": "Strength V",        "ico": "⚔️", "w": 6.0,  "unique": False, "dmg_pct": 80,    "desc": "+80% ⚔️ Сила пета"},
    "chest_3":    {"name": "Chest Breaker III", "ico": "💥", "w": 6.5,  "unique": False, "chest_pct": 80,  "desc": "+80% урон по Босс-сундукам"},
    "teamwork":   {"name": "Teamwork",          "ico": "🤝", "w": 5.0,  "unique": False, "team_pct": 20,   "desc": "+20% урон ВСЕЙ команде"},
    "glittering": {"name": "Glittering",        "ico": "✨", "w": 1.8,  "unique": True,  "gems_pct": 60, "glitter": True, "desc": "[UNIQUE] +60% 💎 и шанс бонус-гемов с удара!"},
    "magnet":     {"name": "Magnet",            "ico": "🧲", "w": 1.4,  "unique": True,  "coins_pct": 40, "fcoins_pct": 40, "gems_pct": 40, "desc": "[UNIQUE] +40% ко ВСЕМ валютам!"},
    "royalty":    {"name": "Royalty",           "ico": "👑", "w": 0.8,  "unique": True,  "dmg_pct": 100, "gems_pct": 100, "desc": "[UNIQUE] +100% ⚔️ Сила и +100% 💎 Diamonds!"},
}

# -------------------- 14 БИОМОВ (9 SPAWN WORLD + 5 FANTASY WORLD I & II) --------------------

BIOMES: List[Dict[str, Any]] = [
    # ===== МИР 1: SPAWN WORLD (💰 Coins) =====
    {
        "id": "town", "world": "spawn", "cur": "coins", "name": "Town", "ico": "🏡", "cost": 0,
        "facility": "Shop (Golden / Ranks / VIP)",
        "targets": [
            {"name": "🪙 Кучка монет", "hp": 35,     "rew": 45,       "gems": 2},
            {"name": "📦 Ящик Города", "hp": 180,    "rew": 220,      "gems": 6},
            {"name": "🔐 Сейф Города", "hp": 800,    "rew": 950,      "gems": 20},
        ],
    },
    {
        "id": "forest", "world": "spawn", "cur": "coins", "name": "Forest", "ico": "🌲", "cost": 10_000,
        "facility": "⬆️ Upgrades (Улучшения)",
        "targets": [
            {"name": "🪙 Лесные монеты", "hp": 420,   "rew": 520,     "gems": 10},
            {"name": "📦 Лесной ящик",   "hp": 2_200, "rew": 2_700,   "gems": 28},
            {"name": "🔐 Лесной сейф",   "hp": 9_500, "rew": 12_000,  "gems": 80},
        ],
    },
    {
        "id": "beach", "world": "spawn", "cur": "coins", "name": "Beach", "ico": "🏖", "cost": 75_000,
        "facility": "🧬 Fusing Machine",
        "targets": [
            {"name": "🪙 Ракушки монет", "hp": 3_800,  "rew": 4_200,   "gems": 35},
            {"name": "📦 Пляжный ящик",  "hp": 19_000, "rew": 22_000,  "gems": 95},
            {"name": "🔐 Пляжный сейф",  "hp": 82_000, "rew": 98_000,  "gems": 260},
        ],
    },
    {
        "id": "mine", "world": "spawn", "cur": "coins", "name": "Mine", "ico": "⛏", "cost": 400_000,
        "facility": "🌈 Rainbow Machine + 💎 Huge",
        "targets": [
            {"name": "🪙 Самородки",     "hp": 26_000,  "rew": 28_000,  "gems": 120},
            {"name": "📦 Вагонетка",     "hp": 130_000, "rew": 145_000, "gems": 340},
            {"name": "🔐 Кристал. сейф", "hp": 580_000, "rew": 640_000, "gems": 950},
        ],
    },
    {
        "id": "winter", "world": "spawn", "cur": "coins", "name": "Winter", "ico": "❄️", "cost": 1_250_000,
        "facility": "Зимние сейфы",
        "targets": [
            {"name": "🪙 Снежные монеты", "hp": 180_000,   "rew": 170_000,   "gems": 300},
            {"name": "📦 Зимний ящик",    "hp": 920_000,   "rew": 880_000,   "gems": 820},
            {"name": "🔐 Зимний сейф",    "hp": 4_000_000, "rew": 3_800_000, "gems": 2_200},
        ],
    },
    {
        "id": "glacier", "world": "spawn", "cur": "coins", "name": "Glacier", "ico": "🧊", "cost": 5_500_000,
        "facility": "Ледяные сундуки",
        "targets": [
            {"name": "🪙 Льдинки монет", "hp": 1_400_000,  "rew": 1_100_000,  "gems": 650},
            {"name": "📦 Ледяной ящик",  "hp": 7_200_000,  "rew": 5_600_000,  "gems": 1_800},
            {"name": "🔐 Ледяной сейф",  "hp": 32_000_000, "rew": 24_000_000, "gems": 4_800},
        ],
    },
    {
        "id": "desert", "world": "spawn", "cur": "coins", "name": "Desert", "ico": "🏜", "cost": 16_500_000,
        "facility": "Золотые пирамиды",
        "targets": [
            {"name": "🪙 Песчаные монеты", "hp": 12_000_000,  "rew": 6_500_000,   "gems": 1_400},
            {"name": "📦 Ящик Фараона",    "hp": 65_000_000,  "rew": 34_000_000,  "gems": 3_800},
            {"name": "🔐 Сейф Пирамиды",   "hp": 280_000_000, "rew": 145_000_000, "gems": 9_500},
        ],
    },
    {
        "id": "volcano", "world": "spawn", "cur": "coins", "name": "Volcano", "ico": "🌋", "cost": 50_000_000,
        "facility": "🔥 Magma Chest (180M HP)",
        "boss_chest": {"key": "magma", "name": "🔥 Magma Chest", "hp": 180_000_000, "rew": 450_000_000, "gems": 28_000},
        "targets": [
            {"name": "🪙 Лавовые монеты", "hp": 90_000_000,    "rew": 32_000_000,  "gems": 3_200},
            {"name": "📦 Обсидиан. ящик", "hp": 480_000_000,   "rew": 165_000_000, "gems": 8_200},
            {"name": "🔐 Сейф Вулкана",   "hp": 2_200_000_000, "rew": 720_000_000, "gems": 21_000},
        ],
    },
    {
        "id": "cave", "world": "spawn", "cur": "coins", "name": "Cave", "ico": "🕳", "cost": 250_000_000,
        "facility": "🚀 Пушка в Fantasy World!",
        "targets": [
            {"name": "🪙 Пещерные монеты", "hp": 800_000_000,    "rew": 140_000_000,   "gems": 6_500},
            {"name": "📦 Древний ящик",    "hp": 4_200_000_000,  "rew": 750_000_000,   "gems": 16_000},
            {"name": "🔐 Древний сейф",    "hp": 18_000_000_000, "rew": 3_200_000_000, "gems": 42_000},
        ],
    },
    # ===== МИР 2: ✨ FANTASY WORLD I & II (🌟 Fantasy Coins — до Hell Island!) =====
    {
        "id": "enchanted", "world": "fantasy", "cur": "fantasy_coins", "name": "Enchanted Forest", "ico": "✨", "cost": 0,
        "facility": "🔮 Enchanting Circle (10K 💎)",
        "targets": [
            {"name": "🌟 Волшебные монеты", "hp": 25_000_000_000,  "rew": 12_000,  "gems": 9_000},
            {"name": "📦 Сундук Леса",      "hp": 120_000_000_000, "rew": 58_000,  "gems": 22_000},
            {"name": "🔐 Сейф Фей",         "hp": 520_000_000_000, "rew": 240_000, "gems": 55_000},
        ],
    },
    {
        "id": "ancient", "world": "fantasy", "cur": "fantasy_coins", "name": "Ancient Island", "ico": "🏛", "cost": 250_000,
        "facility": "🏛 Giant Ancient Chest",
        "boss_chest": {"key": "ancient", "name": "🏛 Giant Ancient Chest", "hp": 600_000_000_000, "rew": 1_800_000, "gems": 65_000},
        "targets": [
            {"name": "🌟 Древние монеты",  "hp": 110_000_000_000,   "rew": 95_000,    "gems": 14_000},
            {"name": "📦 Реликтовый ящик", "hp": 540_000_000_000,   "rew": 460_000,   "gems": 34_000},
            {"name": "🔐 Сейф Руин",       "hp": 2_200_000_000_000, "rew": 1_900_000, "gems": 82_000},
        ],
    },
    {
        "id": "samurai", "world": "fantasy", "cur": "fantasy_coins", "name": "Samurai Island", "ico": "⛩", "cost": 2_500_000,
        "facility": "⛩ Золотые сундуки Самураев",
        "targets": [
            {"name": "🌟 Монеты Самурая",  "hp": 550_000_000_000,    "rew": 480_000,    "gems": 22_000},
            {"name": "📦 Ящик Катаны",     "hp": 2_800_000_000_000,  "rew": 2_400_000,  "gems": 52_000},
            {"name": "🔐 Сейф Сёгуна",     "hp": 11_000_000_000_000, "rew": 9_800_000,  "gems": 120_000},
        ],
    },
    {
        "id": "candy", "world": "fantasy", "cur": "fantasy_coins", "name": "Candy Island", "ico": "🍬", "cost": 15_000_000,
        "facility": "🌈 Rainbow Egg (Fantasy II)",
        "targets": [
            {"name": "🌟 Конфетные монеты", "hp": 2_600_000_000_000,  "rew": 2_200_000,  "gems": 32_000},
            {"name": "📦 Карамельный ящик", "hp": 13_000_000_000_000, "rew": 11_000_000, "gems": 75_000},
            {"name": "🔐 Сахарный сейф",    "hp": 55_000_000_000_000, "rew": 46_000_000, "gems": 170_000},
        ],
    },
    {
        "id": "haunted", "world": "fantasy", "cur": "fantasy_coins", "name": "Haunted Island", "ico": "👻", "cost": 65_000_000,
        "facility": "👻 Giant Haunted Chest + Haunted Egg",
        "boss_chest": {"key": "haunted", "name": "👻 Giant Haunted Chest", "hp": 25_000_000_000_000, "rew": 180_000_000, "gems": 210_000},
        "targets": [
            {"name": "🌟 Призрач. монеты",  "hp": 14_000_000_000_000,  "rew": 11_000_000,  "gems": 48_000},
            {"name": "📦 Гробовой ящик",    "hp": 72_000_000_000_000,  "rew": 58_000_000,  "gems": 115_000},
            {"name": "🔐 Проклятый сейф",   "hp": 300_000_000_000_000, "rew": 240_000_000, "gems": 260_000},
        ],
    },
]

BIOME_MAP: Dict[str, Dict[str, Any]] = {b["id"]: b for b in BIOMES}
SPAWN_BIOMES: List[Dict[str, Any]] = [b for b in BIOMES if b["world"] == "spawn"]
FANTASY_BIOMES: List[Dict[str, Any]] = [b for b in BIOMES if b["world"] == "fantasy"]
SPAWN_ORDER: List[str] = [b["id"] for b in SPAWN_BIOMES]
FANTASY_ORDER: List[str] = [b["id"] for b in FANTASY_BIOMES]

# -------------------- ПИТОМЦЫ (SPAWN + FANTASY I & II + ЭКСКЛЮЗИВЫ + ХУГИ) --------------------

PETS: Dict[str, Dict[str, Any]] = {
    # Spawn World
    "cat":             {"name": "Cat",             "rar": "basic",     "ico": "🐱", "power": 10},
    "dog":             {"name": "Dog",             "rar": "basic",     "ico": "🐶", "power": 12},
    "bunny":           {"name": "Bunny",           "rar": "basic",     "ico": "🐰", "power": 18},
    "chick":           {"name": "Chick",           "rar": "rare",      "ico": "🐥", "power": 28},
    "dalmatian":       {"name": "Dalmatian",       "rar": "rare",      "ico": "🐕", "power": 45},
    "corgi":           {"name": "Corgi",           "rar": "epic",      "ico": "🦊", "power": 72},
    "squirrel":        {"name": "Squirrel",        "rar": "basic",     "ico": "🐿", "power": 105},
    "piggy":           {"name": "Piggy",           "rar": "basic",     "ico": "🐷", "power": 135},
    "deer":            {"name": "Deer",            "rar": "rare",      "ico": "🦌", "power": 210},
    "fox":             {"name": "Forest Fox",      "rar": "epic",      "ico": "🦊", "power": 320},
    "raccoon":         {"name": "Raccoon",         "rar": "rare",      "ico": "🦝", "power": 400},
    "owl":             {"name": "Forest Owl",      "rar": "epic",      "ico": "🦉", "power": 620},
    "bear":            {"name": "Grizzly Bear",    "rar": "legendary", "ico": "🐻", "power": 1_150},
    "crab":            {"name": "Crab",            "rar": "basic",     "ico": "🦀", "power": 1_450},
    "turtle":          {"name": "Sea Turtle",      "rar": "rare",      "ico": "🐢", "power": 2_200},
    "ducky":           {"name": "Rubber Ducky",    "rar": "epic",      "ico": "🦆", "power": 3_400},
    "shark":           {"name": "Baby Shark",      "rar": "rare",      "ico": "🦈", "power": 4_900},
    "monkey":          {"name": "Beach Monkey",    "rar": "epic",      "ico": "🐒", "power": 7_800},
    "parrot":          {"name": "Tropical Parrot", "rar": "legendary", "ico": "🦜", "power": 15_000},
    "bat":             {"name": "Cave Bat",        "rar": "basic",     "ico": "🦇", "power": 18_500},
    "mole":            {"name": "Miner Mole",      "rar": "rare",      "ico": "🐹", "power": 28_000},
    "golem":           {"name": "Rock Golem",      "rar": "epic",      "ico": "🪨", "power": 46_000},
    "geode_cat":       {"name": "Geode Cat",       "rar": "rare",      "ico": "💎", "power": 65_000},
    "crystal_fox":     {"name": "Crystal Fox",     "rar": "epic",      "ico": "🔷", "power": 105_000},
    "amethyst_dragon": {"name": "Amethyst Dragon", "rar": "legendary", "ico": "🐉", "power": 210_000},
    "penguin":         {"name": "Penguin",         "rar": "basic",     "ico": "🐧", "power": 270_000},
    "snow_cat":        {"name": "Snow Cat",        "rar": "rare",      "ico": "🐱", "power": 420_000},
    "polar_bear":      {"name": "Polar Bear",      "rar": "epic",      "ico": "🐻‍❄️", "power": 700_000},
    "arctic_fox":      {"name": "Arctic Fox",      "rar": "rare",      "ico": "🦊", "power": 980_000},
    "husky":           {"name": "Frost Husky",     "rar": "epic",      "ico": "🐺", "power": 1_600_000},
    "ice_griffin":     {"name": "Ice Griffin",     "rar": "legendary", "ico": "🦅", "power": 3_200_000},
    "walrus":          {"name": "Walrus",          "rar": "basic",     "ico": "🦭", "power": 4_200_000},
    "icicle_dog":      {"name": "Icicle Dog",      "rar": "rare",      "ico": "🐶", "power": 6_500_000},
    "frost_wolf":      {"name": "Frost Wolf",      "rar": "epic",      "ico": "🐺", "power": 10_500_000},
    "snow_leopard":    {"name": "Snow Leopard",    "rar": "rare",      "ico": "🐆", "power": 15_000_000},
    "yeti":            {"name": "Yeti",            "rar": "epic",      "ico": "🦍", "power": 25_000_000},
    "glacier_dragon":  {"name": "Glacier Dragon",  "rar": "legendary", "ico": "🐲", "power": 52_000_000},
    "camel":           {"name": "Camel",           "rar": "basic",     "ico": "🐪", "power": 70_000_000},
    "scorpion":        {"name": "Scorpion",        "rar": "rare",      "ico": "🦂", "power": 110_000_000},
    "desert_cat":      {"name": "Desert Cat",      "rar": "epic",      "ico": "🐱", "power": 180_000_000},
    "cobra":           {"name": "Royal Cobra",     "rar": "rare",      "ico": "🐍", "power": 260_000_000},
    "anubis":          {"name": "Anubis Jackal",   "rar": "epic",      "ico": "🐺", "power": 430_000_000},
    "sphinx":          {"name": "Golden Sphinx",   "rar": "legendary", "ico": "🦁", "power": 880_000_000},
    "fire_slime":      {"name": "Fire Slime",      "rar": "basic",     "ico": "🔥", "power": 1_200_000_000},
    "lava_dog":        {"name": "Lava Dog",        "rar": "rare",      "ico": "🐶", "power": 1_900_000_000},
    "obsidian_cat":    {"name": "Obsidian Cat",    "rar": "epic",      "ico": "🐈‍⬛", "power": 3_200_000_000},
    "magma_fox":       {"name": "Magma Fox",       "rar": "rare",      "ico": "🦊", "power": 4_600_000_000},
    "inferno_hound":   {"name": "Inferno Hound",   "rar": "epic",      "ico": "🐺", "power": 7_800_000_000},
    "phoenix":         {"name": "Volcano Phoenix", "rar": "legendary", "ico": "🐦‍🔥", "power": 16_000_000_000},
    "hell_dragon":     {"name": "Hellfire Dragon", "rar": "mythical",  "ico": "🐉", "power": 42_000_000_000},
    "dom_frigidus":    {"name": "Dominus Frigidus","rar": "epic",      "ico": "💠", "power": 22_000_000_000},
    "dom_empyreus":    {"name": "Dominus Empyreus","rar": "legendary", "ico": "⚜️", "power": 54_000_000_000},
    "dom_infernus":    {"name": "Dominus Infernus","rar": "mythical",  "ico": "🔥", "power": 130_000_000_000},
    "dom_astra":       {"name": "Dominus Astra",   "rar": "mythical",  "ico": "🌌", "power": 260_000_000_000},
    # Fantasy World I
    "froggy":          {"name": "Froggy",          "rar": "basic",     "ico": "🐸", "power": 48_000_000_000},
    "cyclops":         {"name": "Cyclops",         "rar": "rare",      "ico": "👁", "power": 76_000_000_000},
    "enchanted_cat":   {"name": "Enchanted Cat",   "rar": "epic",      "ico": "🐱", "power": 125_000_000_000},
    "peacock":         {"name": "Peacock",         "rar": "legendary", "ico": "🦚", "power": 230_000_000_000},
    "fairy":           {"name": "Fairy",           "rar": "mythical",  "ico": "🧚", "power": 520_000_000_000},
    "goblin":          {"name": "Goblin",          "rar": "basic",     "ico": "👺", "power": 180_000_000_000},
    "crocodile":       {"name": "Crocodile",       "rar": "rare",      "ico": "🐊", "power": 310_000_000_000},
    "dino":            {"name": "Dino",            "rar": "epic",      "ico": "🦖", "power": 540_000_000_000},
    "king_cobra":      {"name": "King Cobra",      "rar": "legendary", "ico": "🐍", "power": 1_050_000_000_000},
    "ancient_sphinx":  {"name": "Ancient Sphinx",  "rar": "mythical",  "ico": "🦁", "power": 2_400_000_000_000},
    "panda":           {"name": "Panda",           "rar": "basic",     "ico": "🐼", "power": 750_000_000_000},
    "axolotl":         {"name": "Axolotl",         "rar": "rare",      "ico": "🦎", "power": 1_300_000_000_000},
    "white_tiger":     {"name": "White Tiger",     "rar": "epic",      "ico": "🐯", "power": 2_300_000_000_000},
    "samurai_bull":    {"name": "Samurai Bull",    "rar": "legendary", "ico": "🐂", "power": 4_600_000_000_000},
    "samurai_dragon":  {"name": "Samurai Dragon",  "rar": "mythical",  "ico": "🐲", "power": 10_500_000_000_000},
    # Fantasy World II
    "cc_lamb":         {"name": "Cotton Candy Lamb","rar": "basic",    "ico": "🐑", "power": 2_800_000_000_000},
    "rainbow_fish":    {"name": "Rainbow Fish",    "rar": "rare",      "ico": "🐠", "power": 5_000_000_000_000},
    "cupcake":         {"name": "Cupcake",         "rar": "epic",      "ico": "🧁", "power": 9_200_000_000_000},
    "unicorn":         {"name": "Unicorn",         "rar": "legendary", "ico": "🦄", "power": 19_000_000_000_000},
    "rainbow_dragon":  {"name": "Rainbow Dragon",  "rar": "mythical",  "ico": "🌈", "power": 42_000_000_000_000},
    "skele":           {"name": "Skele",           "rar": "basic",     "ico": "💀", "power": 12_000_000_000_000},
    "ghost":           {"name": "Ghost",           "rar": "rare",      "ico": "👻", "power": 22_000_000_000_000},
    "reaper":          {"name": "Reaper",          "rar": "epic",      "ico": "☠️", "power": 42_000_000_000_000},
    "willow_wisp":     {"name": "Willow Wisp",     "rar": "legendary", "ico": "🕯", "power": 88_000_000_000_000},
    "shadow_griffin":  {"name": "Shadow Griffin",  "rar": "legendary", "ico": "🦅", "power": 135_000_000_000_000},
    "agony":           {"name": "Agony",           "rar": "mythical",  "ico": "😈", "power": 260_000_000_000_000},
    "phantom_wolf":    {"name": "Phantom Wolf",    "rar": "mythical",  "ico": "🐺", "power": 520_000_000_000_000},
    # Exclusives & Achievement Pet
    "ach_dragon":      {"name": "Achievement Dragon","rar": "exclusive","ico": "🏅", "power": 500, "bf_mult": 0.92},
    "ex_storm_cat":    {"name": "Storm Agony Cat",   "rar": "exclusive","ico": "⚡", "power": 500, "bf_mult": 0.88},
    "ex_nebula_dog":   {"name": "Nebula Astro Dog",  "rar": "exclusive","ico": "🌠", "power": 500, "bf_mult": 0.92},
    "ex_galaxy_drag":  {"name": "Galaxy Dominus",    "rar": "exclusive","ico": "🌌", "power": 500, "bf_mult": 0.98},
    # Постоянные Хуги
    "huge_cat":        {"name": "Huge Cat",          "rar": "huge",     "ico": "🐱", "power": 1000, "bf_mult": 1.25, "perm": True},
    "huge_hell_rock":  {"name": "Huge Hell Rock",    "rar": "huge",     "ico": "🌋", "power": 1000, "bf_mult": 1.35, "perm": True},
    "huge_crystal_dog":{"name": "Huge Crystal Dog",  "rar": "huge",     "ico": "💎", "power": 1000, "bf_mult": 1.30, "perm": True},
    # Лимитированные и Fantasy Хуги
    "huge_pegasus":    {"name": "Huge Pegasus",      "rar": "huge",     "ico": "🦄", "power": 1000, "bf_mult": 1.45, "limited": True},
    "huge_pumpkin_cat":{"name": "Huge Pumpkin Cat",  "rar": "huge",     "ico": "🎃", "power": 1000, "bf_mult": 1.50, "limited": True},
    "huge_festive_cat":{"name": "Huge Festive Cat",  "rar": "huge",     "ico": "🎅", "power": 1000, "bf_mult": 1.50, "limited": True},
}

ALL_HUGE_IDS: Tuple[str, ...] = (
    "huge_cat", "huge_hell_rock", "huge_crystal_dog",
    "huge_pegasus", "huge_pumpkin_cat", "huge_festive_cat",
)

# -------------------- 22 ЯЙЦА (17 SPAWN + 5 FANTASY I & II) --------------------

EGGS: List[Dict[str, Any]] = [
    {"id": "cracked",   "world": "spawn", "cur": "coins", "name": "Cracked Egg",   "ico": "🥚", "biome": "town",    "cost": 300,           "drops": [("cat", 50.0), ("dog", 35.0), ("bunny", 14.99), ("huge_cat", 0.01)]},
    {"id": "spotted",   "world": "spawn", "cur": "coins", "name": "Spotted Egg",   "ico": "🐣", "biome": "town",    "cost": 1_000,         "drops": [("bunny", 45.0), ("chick", 32.0), ("dalmatian", 18.0), ("corgi", 4.99), ("huge_cat", 0.01)]},
    {"id": "wood",      "world": "spawn", "cur": "coins", "name": "Wood Egg",      "ico": "🪵", "biome": "forest",  "cost": 5_000,         "drops": [("squirrel", 48.0), ("piggy", 34.0), ("deer", 14.0), ("fox", 4.0)]},
    {"id": "grass",     "world": "spawn", "cur": "coins", "name": "Grass Egg",     "ico": "🌿", "biome": "forest",  "cost": 15_000,        "drops": [("deer", 45.0), ("raccoon", 33.0), ("owl", 17.5), ("bear", 4.5)]},
    {"id": "beachball", "world": "spawn", "cur": "coins", "name": "Beachball Egg", "ico": "🏖", "biome": "beach",   "cost": 50_000,        "drops": [("crab", 50.0), ("turtle", 34.0), ("ducky", 16.0)]},
    {"id": "coconut",   "world": "spawn", "cur": "coins", "name": "Coconut Egg",   "ico": "🥥", "biome": "beach",   "cost": 150_000,       "drops": [("turtle", 44.0), ("shark", 34.0), ("monkey", 17.5), ("parrot", 4.5)]},
    {"id": "rock",      "world": "spawn", "cur": "coins", "name": "Rock Egg",      "ico": "🪨", "biome": "mine",    "cost": 350_000,       "drops": [("bat", 50.0), ("mole", 34.0), ("golem", 16.0)]},
    {"id": "geode",     "world": "spawn", "cur": "coins", "name": "Geode Egg",     "ico": "💎", "biome": "mine",    "cost": 900_000,       "drops": [("golem", 43.0), ("geode_cat", 35.0), ("crystal_fox", 17.5), ("amethyst_dragon", 4.5)]},
    {"id": "snow",      "world": "spawn", "cur": "coins", "name": "Snow Egg",      "ico": "⛄", "biome": "winter",  "cost": 2_200_000,     "drops": [("penguin", 50.0), ("snow_cat", 34.0), ("polar_bear", 16.0)]},
    {"id": "ice",       "world": "spawn", "cur": "coins", "name": "Ice Egg",       "ico": "❄️", "biome": "winter",  "cost": 5_000_000,     "drops": [("polar_bear", 44.0), ("arctic_fox", 34.0), ("husky", 17.5), ("ice_griffin", 4.5)]},
    {"id": "icicle",    "world": "spawn", "cur": "coins", "name": "Icicle Egg",    "ico": "🧊", "biome": "glacier", "cost": 11_000_000,    "drops": [("walrus", 50.0), ("icicle_dog", 34.0), ("frost_wolf", 16.0)]},
    {"id": "yeti",      "world": "spawn", "cur": "coins", "name": "Yeti Egg",      "ico": "🏔", "biome": "glacier", "cost": 24_000_000,    "drops": [("frost_wolf", 44.0), ("snow_leopard", 34.0), ("yeti", 17.5), ("glacier_dragon", 4.5)]},
    {"id": "cactus",    "world": "spawn", "cur": "coins", "name": "Cactus Egg",    "ico": "🌵", "biome": "desert",  "cost": 45_000_000,    "drops": [("camel", 50.0), ("scorpion", 34.0), ("desert_cat", 16.0)]},
    {"id": "spiked",    "world": "spawn", "cur": "coins", "name": "Spiked Egg",    "ico": "🏜", "biome": "desert",  "cost": 95_000_000,    "drops": [("desert_cat", 44.0), ("cobra", 34.0), ("anubis", 17.5), ("sphinx", 4.5)]},
    {"id": "obsidian",  "world": "spawn", "cur": "coins", "name": "Obsidian Egg",  "ico": "🖤", "biome": "volcano", "cost": 180_000_000,   "drops": [("fire_slime", 49.98), ("lava_dog", 34.0), ("obsidian_cat", 16.0), ("huge_hell_rock", 0.02)]},
    {"id": "magma",     "world": "spawn", "cur": "coins", "name": "Magma Egg",     "ico": "🌋", "biome": "volcano", "cost": 380_000_000,   "drops": [("magma_fox", 46.0), ("inferno_hound", 36.0), ("phoenix", 16.48), ("hell_dragon", 1.5), ("huge_hell_rock", 0.02)]},
    {"id": "dominus",   "world": "spawn", "cur": "coins", "name": "Dominus Egg",   "ico": "👑", "biome": "dominus", "cost": 1_000_000_000, "drops": [("dom_frigidus", 56.0), ("dom_empyreus", 34.0), ("dom_infernus", 8.95), ("dom_astra", 1.0), ("huge_hell_rock", 0.05)]},
    {"id": "enchanted_egg", "world": "fantasy", "cur": "fantasy_coins", "name": "Enchanted Egg", "ico": "✨", "biome": "enchanted", "cost": 7_500,     "drops": [("froggy", 46.0), ("cyclops", 31.0), ("enchanted_cat", 17.0), ("peacock", 5.2), ("fairy", 0.8)]},
    {"id": "relic_egg",     "world": "fantasy", "cur": "fantasy_coins", "name": "Relic Egg",     "ico": "🏛", "biome": "ancient",   "cost": 95_000,    "drops": [("goblin", 46.0), ("crocodile", 31.0), ("dino", 17.0), ("king_cobra", 5.2), ("ancient_sphinx", 0.8)]},
    {"id": "samurai_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Samurai Egg",   "ico": "⛩", "biome": "samurai",   "cost": 235_000,   "drops": [("panda", 46.0), ("axolotl", 31.0), ("white_tiger", 17.0), ("samurai_bull", 5.2), ("samurai_dragon", 0.8)]},
    {"id": "rainbow_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Rainbow Egg",   "ico": "🌈", "biome": "candy",     "cost": 1_000_000, "drops": [("cc_lamb", 47.0), ("rainbow_fish", 31.0), ("cupcake", 16.5), ("unicorn", 4.8), ("rainbow_dragon", 0.7)]},
    {"id": "haunted_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Haunted Egg",   "ico": "👻", "biome": "haunted",   "cost": 3_500_000, "drops": [("skele", 42.0), ("ghost", 28.0), ("reaper", 18.0), ("willow_wisp", 7.5), ("shadow_griffin", 3.5), ("agony", 0.78), ("phantom_wolf", 0.2), ("huge_pumpkin_cat", 0.02)]},
]

EGG_MAP: Dict[str, Dict[str, Any]] = {e["id"]: e for e in EGGS}

# -------------------- РАНГИ, АПГРЕЙДЫ, БУСТЫ, ДОСТИЖЕНИЯ, КВЕСТЫ --------------------

RANKS: List[Dict[str, Any]] = [
    {"k": "noob",       "name": "Noob",       "ico": "🟤", "need": 0,               "coins": 600,           "gems": 200,     "boosts": 1},
    {"k": "starter",    "name": "Starter",    "ico": "⚪️", "need": 30_000,          "coins": 8_000,         "gems": 600,     "boosts": 1},
    {"k": "pro",        "name": "Pro",        "ico": "🟢", "need": 600_000,         "coins": 120_000,       "gems": 2_500,   "boosts": 2},
    {"k": "master",     "name": "Master",     "ico": "🔵", "need": 20_000_000,      "coins": 2_500_000,     "gems": 10_000,  "boosts": 2},
    {"k": "godlike",    "name": "Godlike",    "ico": "🟣", "need": 350_000_000,     "coins": 35_000_000,    "gems": 30_000,  "boosts": 3},
    {"k": "hacker",     "name": "Hacker",     "ico": "🔴", "need": 5_000_000_000,   "coins": 300_000_000,   "gems": 80_000,  "boosts": 3},
    {"k": "impossible", "name": "Impossible", "ico": "👑", "need": 80_000_000_000,  "coins": 2_500_000_000, "gems": 200_000, "boosts": 4},
]

UPGRADES_META: Dict[str, Dict[str, Any]] = {
    "equip_slots": {"name": "🐾 Слоты команды", "max": 4, "costs": [2_500, 12_000, 50_000, 180_000],     "desc": "+1 слот команды (стак. с Gamepass)"},
    "inv_space":   {"name": "🎒 Инвентарь",     "max": 4, "costs": [1_200, 6_000, 25_000, 80_000],       "desc": "+50 мест в инвентаре"},
    "pet_dmg":     {"name": "⚔️ Урон петов",    "max": 5, "costs": [1_500, 7_500, 28_000, 85_000, 240_000], "desc": "+15% урона за уровень"},
    "egg_luck":    {"name": "🍀 Удача яиц",     "max": 5, "costs": [1_800, 9_000, 35_000, 100_000, 280_000], "desc": "+15% удачи на редких петов"},
    "more_gems":   {"name": "💎 Больше гемов",  "max": 5, "costs": [1_500, 7_500, 28_000, 85_000, 240_000], "desc": "+20% 💎 за ломку целей"},
    "crit_chance": {"name": "💥 Шанс крита",    "max": 5, "costs": [2_000, 10_000, 40_000, 120_000, 300_000], "desc": "+5% шанс крита x2.0 в фарме"},
}

BOOSTS_META: Dict[str, Dict[str, Any]] = {
    "triple_coins":  {"name": "Triple Coins",  "ico": "💰", "dur_sec": 20 * 60, "desc": "x3 💰 и 🌟 Монет (20м)"},
    "triple_damage": {"name": "Triple Damage", "ico": "⚔️", "dur_sec": 20 * 60, "desc": "x3 ⚔️ Урон команды (20м)"},
    "super_lucky":   {"name": "Super Lucky",   "ico": "🍀", "dur_sec": 20 * 60, "desc": "x2 🍀 Удача в яйцах (20м)"},
    "ultra_lucky":   {"name": "Ultra Lucky",   "ico": "🌟", "dur_sec": 15 * 60, "desc": "x4 🍀 Удача на Mythic/Huge (15м)"},
}

COLLECTION_MILESTONES: List[Tuple[int, str, str]] = [
    (15, "slot", "+1 слот команды"),
    (35, "inv",  "+50 мест инвентаря"),
    (65, "luck", "+25% удачи в яйцах"),
]

ACHIEVEMENTS: List[Tuple[str, str, int, str, int, int, Optional[str]]] = [
    ("brk_25",   "breaks",   25,  "Сломать 25 целей",          3_000,   1, None),
    ("brk_200",  "breaks",  200,  "Сломать 200 целей",        15_000,   2, None),
    ("egg_30",   "hatches",  30,  "Вылупить 30 яиц",           4_000,   1, None),
    ("egg_250",  "hatches", 250,  "Вылупить 250 яиц",         25_000,   2, None),
    ("gold_5",   "goldens",   5,  "Сделать 5 Golden петов",    8_000,   1, None),
    ("rb_3",     "rainbows",  3,  "Сделать 3 Rainbow петов",  25_000,   2, None),
    ("ench_10",  "enchants", 10,  "Зачаровать петов 10 раз",  30_000,   2, None),
    ("boss_3",   "bosses",    3,  "Разбить 3 Босс-сундука",   40_000,   3, None),
    ("fant_1",   "fantasy",   1,  "Открыть ✨ Fantasy World", 50_000,   3, "ach_dragon"),
    ("huge_1",   "huges",     1,  "Выбить 1 Huge-питомца",   100_000,   4, None),
]

DAILY_QUESTS: List[Tuple[str, str, int, str, int, int]] = [
    ("dq_brk",  "breaks",  20, "Сломать 20 целей в фарме",   5_000, 1),
    ("dq_egg",  "hatches", 15, "Вылупить 15 яиц",            6_000, 1),
    ("dq_mch",  "goldens",  2, "Сделать 2 Golden/Rainbow",   8_000, 1),
    ("dq_boss", "sboss",    3, "Ударить Серверного Босса 3x", 10_000, 2),
]


def fmt_num(n: float) -> str:
    val = float(n or 0)
    sign = "-" if val < 0 else ""
    a = abs(val)
    if a >= 1_000_000_000_000_000:
        return f"{sign}{a / 1_000_000_000_000_000:.2f}Q"
    if a >= 1_000_000_000_000:
        return f"{sign}{a / 1_000_000_000_000:.2f}T"
    if a >= 1_000_000_000:
        return f"{sign}{a / 1_000_000_000:.2f}B"
    if a >= 1_000_000:
        return f"{sign}{a / 1_000_000:.2f}M"
    if a >= 10_000:
        return f"{sign}{a / 1_000:.1f}K"
    return f"{sign}{int(round(a)):,}".replace(",", " ")


def fmt_left(sec: int) -> str:
    s = max(0, int(sec))
    h, r = divmod(s, 3600)
    m, sc = divmod(r, 60)
    if h > 0:
        return f"{h}ч {m}м"
    if m > 0:
        return f"{m}м {sc}с"
    return f"{sc}с"


def get_rank_for_score(score: int) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    cur = RANKS[0]
    nxt: Optional[Dict[str, Any]] = None
    for idx, r in enumerate(RANKS):
        if score >= r["need"]:
            cur = r
            nxt = RANKS[idx + 1] if idx + 1 < len(RANKS) else None
    return cur, nxt
