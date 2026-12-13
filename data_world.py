"""Игровые данные PSX Bot v2.3 — строгий канон PSX 2021 (Update 0 - Update 2)."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

RARITIES: Dict[str, Dict[str, Any]] = {
    "basic":     {"name": "Basic",     "ico": "⚪️", "w": 1},
    "rare":      {"name": "Rare",      "ico": "🔵", "w": 2},
    "epic":      {"name": "Epic",      "ico": "🟣", "w": 3},
    "legendary": {"name": "Legendary", "ico": "🟡", "w": 4},
    "mythical":  {"name": "Mythical",  "ico": "🔴", "w": 5},
    "exclusive": {"name": "Exclusive", "ico": "🩷", "w": 6},
    "huge":      {"name": "Exclusive", "ico": "👑", "w": 7},  # В 2021 редкость хьюгов тоже Exclusive
}

# Канон 2021: Normal 1x, Golden 3x, Rainbow 7x
TIERS: Dict[str, Dict[str, Any]] = {
    "normal":  {"name": "Обычный", "ico": "",   "mult": 1.0},
    "golden":  {"name": "Golden",  "ico": "🌟", "mult": 3.0},
    "rainbow": {"name": "Rainbow", "ico": "🌈", "mult": 7.0},
}

# Канон 2021: шансы и точные цены Golden / Rainbow / Fuse машин
MACHINE_ODDS: Dict[int, int] = {1: 13, 2: 29, 3: 47, 4: 63, 5: 88, 6: 100}
GOLDEN_MACHINE_COSTS: Dict[int, int] = {1: 250, 2: 400, 3: 600, 4: 800, 5: 1000, 6: 1250}
RAINBOW_MACHINE_COSTS: Dict[int, int] = {1: 400, 2: 700, 3: 1050, 4: 1400, 5: 1750, 6: 2250}
FUSING_COST_GEMS = 2_500

DOMINUS_GATE_COST_GEMS = 100_000
FANTASY_CANNON_COST_COINS = 250_000_000
ENCHANT_ROLL_COST_GEMS = 10_000

# Каноничные геймпассы эпохи 2021 (без Octuple x8, который вышел позже)
GAMEPASSES: Dict[str, Dict[str, Any]] = {
    "pet_storage": {
        "name": "Pet Storage", "ico": "🎒", "stars": 35, "gems": 25_000, "req": None,
        "desc": "+100 мест в инвентаре",
    },
    "egg_skip": {
        "name": "Egg Opening Skip", "ico": "⚡", "stars": 50, "gems": 45_000, "req": None,
        "desc": "Ускоренное открытие яиц (КД 1.2с вместо 3.0с вручную и в Auto Hatch)",
    },
    "auto_hatch": {
        "name": "Auto Hatch", "ico": "🤖", "stars": 60, "gems": 65_000, "req": None,
        "desc": "Фоновое автооткрытие выбранного яйца (x1, или x3 с Triple Eggs)",
    },
    "teleport": {
        "name": "Teleport", "ico": "📡", "stars": 75, "gems": 50_000, "req": None,
        "desc": "Доступ к машинам и телепортам всех биомов",
    },
    "hoverboard": {
        "name": "Hoverboard", "ico": "🛹", "stars": 95, "gems": 75_000, "req": None,
        "desc": "+35% доход AFK и +10% урон команды",
    },
    "equip_8": {
        "name": "8 Pets Equipped", "ico": "🐾", "stars": 130, "gems": 110_000, "req": None,
        "desc": "+4 слота команды (8 петов вместо 4)",
    },
    "super_storage": {
        "name": "Super Pet Storage", "ico": "🎒", "stars": 150, "gems": 140_000, "req": None,
        "desc": "+500 мест в инвентаре",
    },
    "vip": {
        "name": "VIP", "ico": "👑", "stars": 150, "gems": 150_000, "req": None,
        "desc": "VIP сундук (раз в 4ч), тег [VIP] и +20% Diamonds",
    },
    "lucky": {
        "name": "Lucky", "ico": "🍀", "stars": 150, "gems": 160_000, "req": None,
        "desc": "+0.75 (x1.75) к удаче в яйцах, складывается с бустами",
    },
    "triple_eggs": {
        "name": "Triple Eggs", "ico": "🥚", "stars": 250, "gems": 220_000, "req": None,
        "desc": "Открытие x3 яиц за раз (вручную и в Auto Hatch)",
    },
    "equip_15": {
        "name": "15 Pets Equipped", "ico": "🔥", "stars": 500, "gems": 650_000, "req": "equip_8",
        "desc": "+7 слотов команды (нужен 8 Pets Equipped)",
    },
}

# Каноничный Exclusive Shop 2021 (Волны 1-3: Release U0, Fantasy U1, Fantasy II U2)
# Фиксированный урон и предустановленные чары (без Companion, без машин и без переролла!)
EXCLUSIVE_SHOP: Dict[str, Dict[str, Any]] = {
    # Волна 1: Release (Update 0)
    "ex_doge": {
        "name": "Doge", "ico": "🐕", "wave": "Release (U0)", "stars": 100, "gems": 80_000,
        "enchants": "teamwork", "desc": "800 dmg | Teamwork",
    },
    "ex_chest_mimic": {
        "name": "Chest Mimic", "ico": "📦", "wave": "Release (U0)", "stars": 150, "gems": 130_000,
        "enchants": "chest_3", "desc": "4K dmg | Chest Breaker III",
    },
    "ex_dominus_astra": {
        "name": "Dominus Astra", "ico": "🌌", "wave": "Release (U0)", "stars": 450, "gems": 420_000,
        "enchants": "coins_5", "desc": "17.5K dmg | Coins V",
    },
    # Волна 2: Fantasy (Update 1)
    "ex_blobfish": {
        "name": "Blobfish", "ico": "🐡", "wave": "Fantasy (U1)", "stars": 100, "gems": 110_000,
        "enchants": "charm", "desc": "32.5K dmg | Charm",
    },
    "ex_electric_slime": {
        "name": "Electric Slime", "ico": "⚡", "wave": "Fantasy (U1)", "stars": 180, "gems": 210_000,
        "enchants": "glittering,chest_3", "desc": "75K dmg | Glittering, Chest Breaker III",
    },
    "ex_galaxy_dragon": {
        "name": "Galaxy Dragon", "ico": "🐉", "wave": "Fantasy (U1)", "stars": 420, "gems": 520_000,
        "enchants": "magnet,fcoins_5", "desc": "275K dmg | Magnet, Fantasy Coins V",
    },
    # Волна 3: Fantasy II (Update 2)
    "ex_guest_noob": {
        "name": "Guest Noob", "ico": "🧱", "wave": "Fantasy II (U2)", "stars": 110, "gems": 150_000,
        "enchants": "charm,str_2", "desc": "65K dmg | Charm, Strength II",
    },
    "ex_mushroom_king": {
        "name": "Mushroom King", "ico": "🍄", "wave": "Fantasy II (U2)", "stars": 200, "gems": 290_000,
        "enchants": "glittering,chest_3", "desc": "275K dmg | Glittering, Chest Breaker III",
    },
    "ex_storm_wolf": {
        "name": "Storm Wolf", "ico": "🐺", "wave": "Fantasy II (U2)", "stars": 500, "gems": 750_000,
        "enchants": "royalty,magnet,charm", "desc": "1.5M dmg | Royalty, Magnet, Charm",
    },
}

# Каноничные чары PSX 2021 (rollable=False для Best Friend и Strength II)
ENCHANTS: Dict[str, Dict[str, Any]] = {
    "coins_3":        {"name": "Coins III",         "ico": "💰", "w": 15.0, "unique": False, "rollable": True,  "coins_pct": 50,  "desc": "+50% Coins"},
    "coins_5":        {"name": "Coins V",           "ico": "💰", "w": 6.5,  "unique": False, "rollable": True,  "coins_pct": 100, "desc": "+100% Coins"},
    "fcoins_3":       {"name": "Fantasy Coins III", "ico": "🌟", "w": 14.0, "unique": False, "rollable": True,  "fcoins_pct": 50, "desc": "+50% Fantasy Coins"},
    "fcoins_5":       {"name": "Fantasy Coins V",   "ico": "🌟", "w": 6.0,  "unique": False, "rollable": True,  "fcoins_pct": 100,"desc": "+100% Fantasy Coins"},
    "gems_3":         {"name": "Diamonds III",      "ico": "💎", "w": 13.0, "unique": False, "rollable": True,  "gems_pct": 30,   "desc": "+30% Diamonds"},
    "gems_5":         {"name": "Diamonds V",        "ico": "💎", "w": 5.5,  "unique": False, "rollable": True,  "gems_pct": 60,   "desc": "+60% Diamonds"},
    "str_2":          {"name": "Strength II",       "ico": "⚔️", "w": 0.0,  "unique": False, "rollable": False, "dmg_pct": 25,    "desc": "+25% сила пета"},
    "str_3":          {"name": "Strength III",      "ico": "⚔️", "w": 13.0, "unique": False, "rollable": True,  "dmg_pct": 50,    "desc": "+50% сила пета"},
    "str_5":          {"name": "Strength V",        "ico": "⚔️", "w": 5.5,  "unique": False, "rollable": True,  "dmg_pct": 100,   "desc": "+100% сила пета"},
    "chest_3":        {"name": "Chest Breaker III", "ico": "💥", "w": 6.0,  "unique": False, "rollable": True,  "chest_pct": 75,  "desc": "+75% урон по босс-сундукам"},
    "teamwork":       {"name": "Teamwork",          "ico": "🤝", "w": 5.0,  "unique": False, "rollable": True,  "team_pct": 15,   "desc": "+15% урон команде"},
    "charm":          {"name": "Charm",             "ico": "🍀", "w": 3.5,  "unique": False, "rollable": True,  "dmg_pct": 10, "coins_pct": 10, "fcoins_pct": 10, "gems_pct": 10, "desc": "+10% урон, монеты и гемы"},
    "super_teamwork": {"name": "Super Teamwork",    "ico": "🔥", "w": 2.2,  "unique": True,  "rollable": True,  "team_pct": 30,   "desc": "[UNIQUE] +30% урон всей команде (стакается)"},
    "glittering":     {"name": "Glittering",        "ico": "✨", "w": 2.0,  "unique": True,  "rollable": True,  "gems_pct": 40, "glitter": True, "desc": "[UNIQUE] +40% гемов и бонус с ударов"},
    "magnet":         {"name": "Magnet",            "ico": "🧲", "w": 1.6,  "unique": True,  "rollable": True,  "coins_pct": 25, "fcoins_pct": 25, "gems_pct": 25, "desc": "[UNIQUE] +25% ко всем валютам"},
    "royalty":        {"name": "Royalty",           "ico": "👑", "w": 1.2,  "unique": True,  "rollable": True,  "dmg_pct": 100, "gems_pct": 100, "desc": "[UNIQUE] +100% сила и +100% Diamonds"},
    "best_friend":    {"name": "Best Friend",       "ico": "💛", "w": 0.0,  "unique": True,  "rollable": False, "desc": "Сила = 100% среднего топ-4 стат-петов инвентаря"},
}

# Биомы Spawn World (9 зон) + Fantasy World I-II (5 островов, точные цены и HP сундуков из дока)
BIOMES: List[Dict[str, Any]] = [
    # Spawn World (Coins)
    {
        "id": "town", "world": "spawn", "cur": "coins", "name": "Town", "ico": "🏡", "cost": 0,
        "facility": "Shop, Golden Machine, Ranks, VIP",
        "targets": [
            {"name": "Кучка монет", "hp": 10,  "rew": 22,  "gems": 1},
            {"name": "Ящик",        "hp": 45,  "rew": 95,  "gems": 2},
            {"name": "Сейф",        "hp": 180, "rew": 400, "gems": 7},
        ],
    },
    {
        "id": "forest", "world": "spawn", "cur": "coins", "name": "Forest", "ico": "🌲", "cost": 10_000,
        "facility": "Upgrades",
        "targets": [
            {"name": "Лесные монеты", "hp": 140,   "rew": 240,   "gems": 3},
            {"name": "Лесной ящик",   "hp": 620,   "rew": 1_200, "gems": 9},
            {"name": "Лесной сейф",   "hp": 2_500, "rew": 5_000, "gems": 26},
        ],
    },
    {
        "id": "beach", "world": "spawn", "cur": "coins", "name": "Beach", "ico": "🏖", "cost": 75_000,
        "facility": "Fusing Machine (2.5K 💎)",
        "targets": [
            {"name": "Ракушки",      "hp": 950,    "rew": 1_900,  "gems": 11},
            {"name": "Пляжный ящик", "hp": 4_200,  "rew": 9_500,  "gems": 32},
            {"name": "Пляжный сейф", "hp": 17_000, "rew": 41_000, "gems": 90},
        ],
    },
    {
        "id": "mine", "world": "spawn", "cur": "coins", "name": "Mine", "ico": "⛏", "cost": 400_000,
        "facility": "Rainbow Machine",
        "targets": [
            {"name": "Самородки",     "hp": 3_800,  "rew": 12_000,  "gems": 36},
            {"name": "Вагонетка",     "hp": 17_000, "rew": 62_000,  "gems": 100},
            {"name": "Кристал. сейф", "hp": 70_000, "rew": 270_000, "gems": 290},
        ],
    },
    {
        "id": "winter", "world": "spawn", "cur": "coins", "name": "Winter", "ico": "❄️", "cost": 1_250_000,
        "facility": "Snow и Ice Eggs",
        "targets": [
            {"name": "Снежные монеты", "hp": 13_000,  "rew": 75_000,    "gems": 90},
            {"name": "Зимний ящик",    "hp": 58_000,  "rew": 370_000,   "gems": 240},
            {"name": "Зимний сейф",    "hp": 240_000, "rew": 1_650_000, "gems": 680},
        ],
    },
    {
        "id": "glacier", "world": "spawn", "cur": "coins", "name": "Glacier", "ico": "🧊", "cost": 5_500_000,
        "facility": "Icicle и Yeti Eggs",
        "targets": [
            {"name": "Льдинки",      "hp": 34_000,  "rew": 480_000,    "gems": 200},
            {"name": "Ледяной ящик", "hp": 155_000, "rew": 2_450_000,  "gems": 540},
            {"name": "Ледяной сейф", "hp": 640_000, "rew": 10_500_000, "gems": 1_500},
        ],
    },
    {
        "id": "desert", "world": "spawn", "cur": "coins", "name": "Desert", "ico": "🏜", "cost": 16_500_000,
        "facility": "Cactus и Spiked Eggs",
        "targets": [
            {"name": "Песчаные монеты", "hp": 75_000,    "rew": 2_800_000,  "gems": 420},
            {"name": "Ящик Фараона",    "hp": 340_000,   "rew": 14_500_000, "gems": 1_150},
            {"name": "Сейф Пирамиды",   "hp": 1_400_000, "rew": 62_000_000, "gems": 3_000},
        ],
    },
    {
        "id": "volcano", "world": "spawn", "cur": "coins", "name": "Volcano", "ico": "🌋", "cost": 50_000_000,
        "facility": "Magma Chest (200M HP)",
        "boss_chest": {"key": "magma", "name": "Magma Chest", "hp": 200_000_000, "rew": 260_000_000, "gems": 9_000},
        "targets": [
            {"name": "Лавовые монеты", "hp": 160_000,   "rew": 14_000_000,  "gems": 920},
            {"name": "Обсидиан. ящик", "hp": 720_000,   "rew": 72_000_000,  "gems": 2_500},
            {"name": "Сейф Вулкана",   "hp": 3_000_000, "rew": 310_000_000, "gems": 6_400},
        ],
    },
    {
        "id": "cave", "world": "spawn", "cur": "coins", "name": "Cave", "ico": "🕳", "cost": 250_000_000,
        "facility": "Портал в Fantasy World",
        "targets": [
            {"name": "Пещерные монеты", "hp": 350_000,   "rew": 65_000_000,    "gems": 1_900},
            {"name": "Древний ящик",    "hp": 1_600_000, "rew": 340_000_000,   "gems": 4_900},
            {"name": "Древний сейф",    "hp": 6_800_000, "rew": 1_450_000_000, "gems": 12_500},
        ],
    },
    # Fantasy World I & II (точные цены открытия из документа: 0 / 85K / 525K / 3.5M / 18.5M)
    {
        "id": "enchanted", "world": "fantasy", "cur": "fantasy_coins", "name": "Enchanted Forest", "ico": "✨", "cost": 0,
        "facility": "Enchanting Circle (10K 💎)",
        "targets": [
            {"name": "Волшебные монеты", "hp": 900_000,    "rew": 2_600,  "gems": 2_600},
            {"name": "Сундук Леса",      "hp": 4_200_000,  "rew": 12_500, "gems": 6_500},
            {"name": "Сейф Фей",         "hp": 18_000_000, "rew": 52_000, "gems": 16_500},
        ],
    },
    {
        "id": "ancient", "world": "fantasy", "cur": "fantasy_coins", "name": "Ancient Island", "ico": "🏛", "cost": 85_000,
        "facility": "Ancient Chest (1B HP)",
        "boss_chest": {"key": "ancient", "name": "Ancient Chest", "hp": 1_000_000_000, "rew": 380_000, "gems": 21_000},
        "targets": [
            {"name": "Древние монеты",  "hp": 2_400_000,  "rew": 14_000,  "gems": 3_900},
            {"name": "Реликтовый ящик", "hp": 11_000_000, "rew": 68_000,  "gems": 9_800},
            {"name": "Сейф Руин",       "hp": 46_000_000, "rew": 280_000, "gems": 24_000},
        ],
    },
    {
        "id": "samurai", "world": "fantasy", "cur": "fantasy_coins", "name": "Samurai Island", "ico": "⛩", "cost": 525_000,
        "facility": "Samurai Egg",
        "targets": [
            {"name": "Монеты Самурая", "hp": 7_500_000,   "rew": 72_000,    "gems": 6_000},
            {"name": "Ящик Катаны",    "hp": 34_000_000,  "rew": 350_000,   "gems": 15_000},
            {"name": "Сейф Сёгуна",    "hp": 145_000_000, "rew": 1_450_000, "gems": 36_000},
        ],
    },
    {
        "id": "candy", "world": "fantasy", "cur": "fantasy_coins", "name": "Candy Island", "ico": "🍬", "cost": 3_500_000,
        "facility": "Rainbow Egg",
        "targets": [
            {"name": "Конфетные монеты", "hp": 24_000_000,  "rew": 320_000,   "gems": 8_800},
            {"name": "Карамельный ящик", "hp": 110_000_000, "rew": 1_550_000, "gems": 21_500},
            {"name": "Сахарный сейф",    "hp": 460_000_000, "rew": 6_400_000, "gems": 50_000},
        ],
    },
    {
        "id": "haunted", "world": "fantasy", "cur": "fantasy_coins", "name": "Haunted Island", "ico": "👻", "cost": 18_500_000,
        "facility": "Haunted Chest (12.5B HP)",
        "boss_chest": {"key": "haunted", "name": "Haunted Chest", "hp": 12_500_000_000, "rew": 24_000_000, "gems": 60_000},
        "targets": [
            {"name": "Призрачные монеты", "hp": 75_000_000,    "rew": 1_400_000,  "gems": 12_500},
            {"name": "Старый ящик",       "hp": 340_000_000,   "rew": 6_800_000,  "gems": 31_000},
            {"name": "Проклятый сейф",    "hp": 1_400_000_000, "rew": 28_000_000, "gems": 72_000},
        ],
    },
]

BIOME_MAP: Dict[str, Dict[str, Any]] = {b["id"]: b for b in BIOMES}
SPAWN_BIOMES: List[Dict[str, Any]] = [b for b in BIOMES if b["world"] == "spawn"]
FANTASY_BIOMES: List[Dict[str, Any]] = [b for b in BIOMES if b["world"] == "fantasy"]
SPAWN_ORDER: List[str] = [b["id"] for b in SPAWN_BIOMES]
FANTASY_ORDER: List[str] = [b["id"] for b in FANTASY_BIOMES]

# Каноничная таблица статов 2021 (Update 0 - Update 2):
#   Cat (2) -> Domortuus (23.5K, RB ~165K) -> Samurai Dragon (780K, RB 5.46M) -> Phantom Wolf (2.5M, RB 17.5M!)
#   Exclusive Shop: фиксированный урон 2021 (Doge 800 .. Storm Wolf 1.5M)
#   Huge Cat: Best Friend (100% среднего топ-4 стат-петов) + Strength V (+100%)
PETS: Dict[str, Dict[str, Any]] = {
    # Town
    "cat":              {"name": "Cat",              "rar": "basic",     "ico": "🐱", "power": 2},
    "dog":              {"name": "Dog",              "rar": "basic",     "ico": "🐶", "power": 3},
    "bunny":            {"name": "Bunny",            "rar": "basic",     "ico": "🐰", "power": 5},
    "chick":            {"name": "Chick",            "rar": "rare",      "ico": "🐥", "power": 7},
    "dalmatian":        {"name": "Dalmatian",        "rar": "rare",      "ico": "🐕", "power": 11},
    "corgi":            {"name": "Corgi",            "rar": "epic",      "ico": "🦊", "power": 18},
    # Forest
    "squirrel":         {"name": "Squirrel",         "rar": "basic",     "ico": "🐿", "power": 24},
    "piggy":            {"name": "Piggy",            "rar": "basic",     "ico": "🐷", "power": 32},
    "deer":             {"name": "Deer",             "rar": "rare",      "ico": "🦌", "power": 46},
    "fox":              {"name": "Forest Fox",       "rar": "epic",      "ico": "🦊", "power": 65},
    "raccoon":          {"name": "Raccoon",          "rar": "rare",      "ico": "🦝", "power": 82},
    "owl":              {"name": "Forest Owl",       "rar": "epic",      "ico": "🦉", "power": 115},
    "bear":             {"name": "Grizzly Bear",     "rar": "legendary", "ico": "🐻", "power": 170},
    # Beach
    "crab":             {"name": "Crab",             "rar": "basic",     "ico": "🦀", "power": 210},
    "turtle":           {"name": "Sea Turtle",       "rar": "rare",      "ico": "🐢", "power": 290},
    "ducky":            {"name": "Rubber Ducky",     "rar": "epic",      "ico": "🦆", "power": 410},
    "shark":            {"name": "Baby Shark",       "rar": "rare",      "ico": "🦈", "power": 520},
    "monkey":           {"name": "Beach Monkey",     "rar": "epic",      "ico": "🐒", "power": 720},
    "parrot":           {"name": "Tropical Parrot",  "rar": "legendary", "ico": "🦜", "power": 1_050},
    # Mine
    "bat":              {"name": "Cave Bat",         "rar": "basic",     "ico": "🦇", "power": 1_150},
    "mole":             {"name": "Miner Mole",       "rar": "rare",      "ico": "🐹", "power": 1_550},
    "golem":            {"name": "Rock Golem",       "rar": "epic",      "ico": "🪨", "power": 2_100},
    "geode_cat":        {"name": "Geode Cat",        "rar": "rare",      "ico": "💎", "power": 2_600},
    "crystal_fox":      {"name": "Crystal Fox",      "rar": "epic",      "ico": "🔷", "power": 3_400},
    "amethyst_dragon":  {"name": "Amethyst Dragon",  "rar": "legendary", "ico": "🐉", "power": 4_600},
    # Winter
    "penguin":          {"name": "Penguin",          "rar": "basic",     "ico": "🐧", "power": 4_900},
    "snow_cat":         {"name": "Snow Cat",         "rar": "rare",      "ico": "🐱", "power": 6_100},
    "polar_bear":       {"name": "Polar Bear",       "rar": "epic",      "ico": "🐻‍❄️", "power": 7_800},
    "arctic_fox":       {"name": "Arctic Fox",       "rar": "rare",      "ico": "🦊", "power": 8_600},
    "husky":            {"name": "Frost Husky",      "rar": "epic",      "ico": "🐺", "power": 10_200},
    "ice_griffin":      {"name": "Ice Griffin",      "rar": "legendary", "ico": "🦅", "power": 12_500},
    # Glacier
    "walrus":           {"name": "Walrus",           "rar": "basic",     "ico": "🦭", "power": 11_000},
    "icicle_dog":       {"name": "Icicle Dog",       "rar": "rare",      "ico": "🐶", "power": 12_200},
    "frost_wolf":       {"name": "Frost Wolf",       "rar": "epic",      "ico": "🐺", "power": 13_800},
    "snow_leopard":     {"name": "Snow Leopard",     "rar": "rare",      "ico": "🐆", "power": 14_500},
    "yeti":             {"name": "Yeti",             "rar": "epic",      "ico": "🦍", "power": 15_800},
    "glacier_dragon":   {"name": "Glacier Dragon",   "rar": "legendary", "ico": "🐲", "power": 17_200},
    # Desert
    "camel":            {"name": "Camel",            "rar": "basic",     "ico": "🐪", "power": 14_800},
    "scorpion":         {"name": "Scorpion",         "rar": "rare",      "ico": "🦂", "power": 16_000},
    "desert_cat":       {"name": "Desert Cat",       "rar": "epic",      "ico": "🐱", "power": 17_200},
    "cobra":            {"name": "Royal Cobra",      "rar": "rare",      "ico": "🐍", "power": 17_900},
    "anubis":           {"name": "Anubis Jackal",    "rar": "epic",      "ico": "🐺", "power": 18_800},
    "sphinx":           {"name": "Golden Sphinx",    "rar": "legendary", "ico": "🦁", "power": 19_800},
    # Volcano
    "fire_slime":       {"name": "Fire Slime",       "rar": "basic",     "ico": "🔥", "power": 16_500},
    "lava_dog":         {"name": "Lava Dog",         "rar": "rare",      "ico": "🐶", "power": 17_800},
    "obsidian_cat":     {"name": "Obsidian Cat",     "rar": "epic",      "ico": "🐈‍⬛", "power": 19_000},
    "magma_fox":        {"name": "Magma Fox",        "rar": "rare",      "ico": "🦊", "power": 19_600},
    "inferno_hound":    {"name": "Inferno Hound",    "rar": "epic",      "ico": "🐺", "power": 20_600},
    "phoenix":          {"name": "Volcano Phoenix",  "rar": "legendary", "ico": "🐦‍🔥", "power": 21_500},
    "hell_dragon":      {"name": "Hellfire Dragon",  "rar": "legendary", "ico": "🐉", "power": 22_200},
    # Dominus Egg (Канон Update 0: Domortuus = Legendary, 1%, Rainbow ~165K)
    "dom_infernus":     {"name": "Dominus Infernus", "rar": "epic",      "ico": "🔥", "power": 17_000},
    "dom_frigidus":     {"name": "Dominus Frigidus", "rar": "epic",      "ico": "💠", "power": 17_500},
    "dom_empyreus":     {"name": "Dominus Empyreus", "rar": "legendary", "ico": "⚜️", "power": 20_000},
    "domortuus":        {"name": "Domortuus",        "rar": "legendary", "ico": "💀", "power": 23_500},
    # Fantasy I (Update 1) — мификов ещё не было, топ — Samurai Dragon (Legendary)
    "froggy":           {"name": "Froggy",           "rar": "basic",     "ico": "🐸", "power": 32_000},
    "cyclops":          {"name": "Cyclops",          "rar": "rare",      "ico": "👁", "power": 46_000},
    "enchanted_cat":    {"name": "Enchanted Cat",    "rar": "epic",      "ico": "🐱", "power": 68_000},
    "peacock":          {"name": "Peacock",          "rar": "legendary", "ico": "🦚", "power": 105_000},
    "fairy":            {"name": "Fairy",            "rar": "legendary", "ico": "🧚", "power": 145_000},
    "goblin":           {"name": "Goblin",           "rar": "basic",     "ico": "👺", "power": 95_000},
    "crocodile":        {"name": "Crocodile",        "rar": "rare",      "ico": "🐊", "power": 135_000},
    "dino":             {"name": "Dino",             "rar": "epic",      "ico": "🦖", "power": 195_000},
    "king_cobra":       {"name": "King Cobra",       "rar": "legendary", "ico": "🐍", "power": 270_000},
    "ancient_sphinx":   {"name": "Ancient Sphinx",   "rar": "legendary", "ico": "🦁", "power": 340_000},
    "panda":            {"name": "Panda",            "rar": "basic",     "ico": "🐼", "power": 210_000},
    "axolotl":          {"name": "Axolotl",          "rar": "rare",      "ico": "🦎", "power": 290_000},
    "white_tiger":      {"name": "White Tiger",      "rar": "epic",      "ico": "🐯", "power": 410_000},
    "samurai_bull":     {"name": "Samurai Bull",     "rar": "legendary", "ico": "🐂", "power": 580_000},
    "samurai_dragon":   {"name": "Samurai Dragon",   "rar": "legendary", "ico": "🐲", "power": 780_000},
    # Fantasy II (Update 2) — Candy & Haunted; Phantom Wolf — 1-й Mythical в PSX (RB 17.5M!)
    "cc_lamb":          {"name": "Cotton Candy Lamb","rar": "basic",     "ico": "🐑", "power": 480_000},
    "rainbow_fish":     {"name": "Rainbow Fish",     "rar": "rare",      "ico": "🐠", "power": 680_000},
    "cupcake":          {"name": "Cupcake",          "rar": "epic",      "ico": "🧁", "power": 960_000},
    "unicorn":          {"name": "Unicorn",          "rar": "legendary", "ico": "🦄", "power": 1_350_000},
    "rainbow_dragon":   {"name": "Rainbow Dragon",   "rar": "legendary", "ico": "🌈", "power": 1_750_000},
    "skele":            {"name": "Skele",            "rar": "basic",     "ico": "💀", "power": 850_000},
    "ghost":            {"name": "Ghost",            "rar": "rare",      "ico": "👻", "power": 1_150_000},
    "reaper":           {"name": "Reaper",           "rar": "epic",      "ico": "☠️", "power": 1_550_000},
    "willow_wisp":      {"name": "Willow Wisp",      "rar": "legendary", "ico": "🕯", "power": 1_850_000},
    "shadow_griffin":   {"name": "Shadow Griffin",   "rar": "legendary", "ico": "🦅", "power": 2_050_000},
    "agony":            {"name": "Agony",            "rar": "legendary", "ico": "😈", "power": 2_200_000},
    "phantom_wolf":     {"name": "Phantom Wolf",     "rar": "mythical",  "ico": "🐺", "power": 2_500_000},
    # Exclusive Shop (Волны 1-3: жёстко фиксированный урон 2021, без Companion!)
    "ach_dragon":       {"name": "Achievement Dragon","rar": "exclusive","ico": "🏅", "power": 25_000},
    "ex_doge":          {"name": "Doge",             "rar": "exclusive", "ico": "🐕", "power": 800},
    "ex_chest_mimic":   {"name": "Chest Mimic",      "rar": "exclusive", "ico": "📦", "power": 4_000},
    "ex_dominus_astra": {"name": "Dominus Astra",    "rar": "exclusive", "ico": "🌌", "power": 17_500},
    "ex_blobfish":      {"name": "Blobfish",         "rar": "exclusive", "ico": "🐡", "power": 32_500},
    "ex_electric_slime":{"name": "Electric Slime",   "rar": "exclusive", "ico": "⚡", "power": 75_000},
    "ex_galaxy_dragon": {"name": "Galaxy Dragon",    "rar": "exclusive", "ico": "🐉", "power": 275_000},
    "ex_guest_noob":    {"name": "Guest Noob",       "rar": "exclusive", "ico": "🧱", "power": 65_000},
    "ex_mushroom_king": {"name": "Mushroom King",    "rar": "exclusive", "ico": "🍄", "power": 275_000},
    "ex_storm_wolf":    {"name": "Storm Wolf",       "rar": "exclusive", "ico": "🐺", "power": 1_500_000},
    # Единственный OG Huge эпохи: Huge Cat (Best Friend + Strength V, сила ???)
    "huge_cat":         {"name": "Huge Cat",         "rar": "huge",      "ico": "🐱", "power": 100, "fixed_enchants": "best_friend,str_5"},
}

ALL_HUGE_IDS: Tuple[str, ...] = ("huge_cat",)

EGGS: List[Dict[str, Any]] = [
    {"id": "cracked",   "world": "spawn", "cur": "coins", "name": "Cracked Egg",   "ico": "🥚", "biome": "town",    "cost": 300,           "drops": [("cat", 50.0), ("dog", 35.0), ("bunny", 14.997), ("huge_cat", 0.003)]},
    {"id": "spotted",   "world": "spawn", "cur": "coins", "name": "Spotted Egg",   "ico": "🐣", "biome": "town",    "cost": 1_000,         "drops": [("bunny", 45.0), ("chick", 32.0), ("dalmatian", 18.0), ("corgi", 4.997), ("huge_cat", 0.003)]},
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
    {"id": "obsidian",  "world": "spawn", "cur": "coins", "name": "Obsidian Egg",  "ico": "🖤", "biome": "volcano", "cost": 180_000_000,   "drops": [("fire_slime", 50.0), ("lava_dog", 34.0), ("obsidian_cat", 16.0)]},
    {"id": "magma",     "world": "spawn", "cur": "coins", "name": "Magma Egg",     "ico": "🌋", "biome": "volcano", "cost": 380_000_000,   "drops": [("magma_fox", 46.0), ("inferno_hound", 36.0), ("phoenix", 16.5), ("hell_dragon", 1.5)]},
    {"id": "dominus",   "world": "spawn", "cur": "coins", "name": "Dominus Egg",   "ico": "👑", "biome": "dominus", "cost": 1_000_000_000, "drops": [("dom_infernus", 43.0), ("dom_frigidus", 43.0), ("dom_empyreus", 13.0), ("domortuus", 0.994), ("huge_cat", 0.006)]},
    {"id": "enchanted_egg", "world": "fantasy", "cur": "fantasy_coins", "name": "Enchanted Egg", "ico": "✨", "biome": "enchanted", "cost": 7_500,     "drops": [("froggy", 46.0), ("cyclops", 31.0), ("enchanted_cat", 17.0), ("peacock", 5.2), ("fairy", 0.8)]},
    {"id": "relic_egg",     "world": "fantasy", "cur": "fantasy_coins", "name": "Relic Egg",     "ico": "🏛", "biome": "ancient",   "cost": 45_000,    "drops": [("goblin", 46.0), ("crocodile", 31.0), ("dino", 17.0), ("king_cobra", 5.2), ("ancient_sphinx", 0.8)]},
    {"id": "samurai_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Samurai Egg",   "ico": "⛩", "biome": "samurai",   "cost": 180_000,   "drops": [("panda", 46.0), ("axolotl", 31.0), ("white_tiger", 17.0), ("samurai_bull", 5.2), ("samurai_dragon", 0.8)]},
    {"id": "rainbow_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Rainbow Egg",   "ico": "🌈", "biome": "candy",     "cost": 850_000,   "drops": [("cc_lamb", 47.0), ("rainbow_fish", 31.0), ("cupcake", 16.5), ("unicorn", 4.8), ("rainbow_dragon", 0.7)]},
    {"id": "haunted_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Haunted Egg",   "ico": "👻", "biome": "haunted",   "cost": 2_800_000, "drops": [("skele", 54.0), ("ghost", 22.0), ("reaper", 21.0), ("willow_wisp", 2.2), ("shadow_griffin", 0.55), ("agony", 0.20), ("phantom_wolf", 0.05)]},
]

EGG_MAP: Dict[str, Dict[str, Any]] = {e["id"]: e for e in EGGS}

RANKS: List[Dict[str, Any]] = [
    {"k": "noob",       "name": "Noob",       "ico": "🟤", "need": 0,               "coins": 350,           "gems": 110,    "boosts": 1},
    {"k": "starter",    "name": "Starter",    "ico": "⚪️", "need": 30_000,          "coins": 4_500,         "gems": 320,    "boosts": 1},
    {"k": "pro",        "name": "Pro",        "ico": "🟢", "need": 600_000,         "coins": 65_000,        "gems": 1_250,  "boosts": 2},
    {"k": "master",     "name": "Master",     "ico": "🔵", "need": 20_000_000,      "coins": 1_300_000,     "gems": 4_800,  "boosts": 2},
    {"k": "godlike",    "name": "Godlike",    "ico": "🟣", "need": 350_000_000,     "coins": 18_500_000,    "gems": 15_000, "boosts": 3},
    {"k": "hacker",     "name": "Hacker",     "ico": "🔴", "need": 5_000_000_000,   "coins": 150_000_000,   "gems": 38_000, "boosts": 3},
    {"k": "impossible", "name": "Impossible", "ico": "👑", "need": 80_000_000_000,  "coins": 1_200_000_000, "gems": 95_000, "boosts": 4},
]

UPGRADES_META: Dict[str, Dict[str, Any]] = {
    "equip_slots": {"name": "🐾 Слоты команды", "max": 4, "costs": [2_500, 12_000, 50_000, 180_000],        "desc": "+1 слот команды"},
    "inv_space":   {"name": "🎒 Инвентарь",     "max": 4, "costs": [1_200, 6_000, 25_000, 80_000],          "desc": "+50 мест в инвентаре"},
    "pet_dmg":     {"name": "⚔️ Урон петов",    "max": 5, "costs": [1_500, 7_500, 28_000, 85_000, 240_000], "desc": "+12% урона за уровень"},
    "egg_luck":    {"name": "🍀 Удача яиц",     "max": 5, "costs": [1_800, 9_000, 35_000, 100_000, 280_000],"desc": "+0.12 удачи за уровень"},
    "more_gems":   {"name": "💎 Больше гемов",  "max": 5, "costs": [1_500, 7_500, 28_000, 85_000, 240_000], "desc": "+18% гемов за слом целей"},
    "crit_chance": {"name": "💥 Шанс крита",    "max": 5, "costs": [2_000, 10_000, 40_000, 120_000, 300_000],"desc": "+4% шанс крита x1.9"},
}

BOOSTS_META: Dict[str, Dict[str, Any]] = {
    "triple_coins":  {"name": "Triple Coins",  "ico": "💰", "dur_sec": 20 * 60, "desc": "x3 монет (20м)"},
    "triple_damage": {"name": "Triple Damage", "ico": "⚔️", "dur_sec": 20 * 60, "desc": "x3 урон команды (20м)"},
    "super_lucky":   {"name": "Super Lucky",   "ico": "🍀", "dur_sec": 20 * 60, "desc": "+1.0 (x2) к удаче в яйцах (20м)"},
    "ultra_lucky":   {"name": "Ultra Lucky",   "ico": "🌟", "dur_sec": 15 * 60, "desc": "+2.0 (x3) к удаче в яйцах (15м)"},
}

COLLECTION_MILESTONES: List[Tuple[int, str, str]] = [
    (15, "slot", "+1 слот команды"),
    (35, "inv",  "+50 мест инвентаря"),
    (65, "luck", "+0.25 удачи в яйцах"),
]

# Категории и уровни сложности достижений (канон PSX 2021)
ACH_CATEGORIES: List[Tuple[str, str]] = [
    ("eggs",     "🥚 Яйца"),
    ("farm",     "⛏ Фарм"),
    ("machines", "🏭 Машины"),
    ("progress", "🔮 Улучшения"),
    ("worlds",   "🌍 Миры"),
]

ACH_DIFFICULTIES: Dict[str, Tuple[str, str]] = {
    "ezpz":   ("🟢", "EZPZ"),
    "easy":   ("🔵", "Easy"),
    "med":    ("🟣", "Med"),
    "hard":   ("🟠", "Hard"),
    "insane": ("🔴", "Insane"),
}

# 50 каноничных достижений PSX 2021:
# {id, cat, diff, stat, target, name, desc, rew: {coins, fcoins, gems, inv_slots, equip_slots, boost:(key,qty), pet}}
ACHIEVEMENTS: List[Dict[str, Any]] = [
    # --- 🥚 ЯЙЦА (13) ---
    {"id": "egg_op1", "cat": "eggs", "diff": "ezpz",   "stat": "hatches",    "target": 3,    "name": "Egg Opener",     "desc": "Открыть 3 яйца",          "rew": {"coins": 500}},
    {"id": "egg_op2", "cat": "eggs", "diff": "ezpz",   "stat": "hatches",    "target": 8,    "name": "Egg Opener II",  "desc": "Открыть 8 яиц",           "rew": {"coins": 1_500}},
    {"id": "egg_op3", "cat": "eggs", "diff": "easy",   "stat": "hatches",    "target": 18,   "name": "Egg Opener III", "desc": "Открыть 18 яиц",          "rew": {"coins": 5_000}},
    {"id": "egg_pro", "cat": "eggs", "diff": "easy",   "stat": "hatches",    "target": 50,   "name": "Egg Pro",        "desc": "Открыть 50 яиц",          "rew": {"gems": 2_500}},
    {"id": "egg_elt", "cat": "eggs", "diff": "med",    "stat": "hatches",    "target": 150,  "name": "Egg Elite",      "desc": "Открыть 150 яиц",         "rew": {"gems": 10_000, "boost": ("super_lucky", 1)}},
    {"id": "egg_chm", "cat": "eggs", "diff": "hard",   "stat": "hatches",    "target": 500,  "name": "Egg Champion",   "desc": "Открыть 500 яиц",         "rew": {"gems": 35_000, "boost": ("ultra_lucky", 1)}},
    {"id": "egg_lg1", "cat": "eggs", "diff": "hard",   "stat": "hatches",    "target": 750,  "name": "Egg Legend",     "desc": "Открыть 750 яиц",         "rew": {"inv_slots": 10}},
    {"id": "egg_lg2", "cat": "eggs", "diff": "hard",   "stat": "hatches",    "target": 1250, "name": "Egg Legend II",  "desc": "Открыть 1 250 яиц",       "rew": {"inv_slots": 15}},
    {"id": "egg_lg3", "cat": "eggs", "diff": "insane", "stat": "hatches",    "target": 2500, "name": "Egg Legend III", "desc": "Открыть 2 500 яиц",       "rew": {"inv_slots": 20}},
    {"id": "rar_egg", "cat": "eggs", "diff": "easy",   "stat": "hatch_rare", "target": 1,    "name": "Rare Egg!",      "desc": "Вылупить Rare пета",      "rew": {"gems": 1_000}},
    {"id": "epc_egg", "cat": "eggs", "diff": "med",    "stat": "hatch_epic", "target": 1,    "name": "Epic Egg!",      "desc": "Вылупить Epic пета",      "rew": {"gems": 2_500}},
    {"id": "leg_egg", "cat": "eggs", "diff": "hard",   "stat": "hatch_leg",  "target": 1,    "name": "Legendary Egg!", "desc": "Вылупить Legendary пета", "rew": {"gems": 10_000}},
    {"id": "myt_egg", "cat": "eggs", "diff": "insane", "stat": "hatch_myth", "target": 1,    "name": "Mythical Egg!",  "desc": "Вылупить Mythical пета",  "rew": {"gems": 50_000, "boost": ("ultra_lucky", 2)}},

    # --- ⛏ ФАРМ (12) ---
    {"id": "coin_1",  "cat": "farm", "diff": "ezpz",   "stat": "coins_broken",  "target": 20,   "name": "Coin Collector", "desc": "Сломать 20 кучек монет",   "rew": {"gems": 100}},
    {"id": "coin_2",  "cat": "farm", "diff": "easy",   "stat": "coins_broken",  "target": 250,  "name": "Coin Pro",       "desc": "Сломать 250 кучек монет",  "rew": {"gems": 1_250, "boost": ("triple_coins", 1)}},
    {"id": "coin_3",  "cat": "farm", "diff": "med",    "stat": "coins_broken",  "target": 1000, "name": "Coin Elite",     "desc": "Сломать 1 000 кучек",      "rew": {"gems": 7_500, "boost": ("triple_coins", 2)}},
    {"id": "crt_1",   "cat": "farm", "diff": "easy",   "stat": "crates_broken", "target": 10,   "name": "Crates I",       "desc": "Сломать 10 ящиков",        "rew": {"gems": 200}},
    {"id": "crt_2",   "cat": "farm", "diff": "easy",   "stat": "crates_broken", "target": 50,   "name": "Crates II",      "desc": "Сломать 50 ящиков",        "rew": {"gems": 1_200}},
    {"id": "crt_3",   "cat": "farm", "diff": "med",    "stat": "crates_broken", "target": 250,  "name": "Crates III",     "desc": "Сломать 250 ящиков",       "rew": {"gems": 8_000, "boost": ("triple_damage", 1)}},
    {"id": "safe_1",  "cat": "farm", "diff": "easy",   "stat": "safes_broken",  "target": 10,   "name": "Safes I",        "desc": "Сломать 10 сейфов",        "rew": {"gems": 250}},
    {"id": "safe_2",  "cat": "farm", "diff": "med",    "stat": "safes_broken",  "target": 50,   "name": "Safes II",       "desc": "Сломать 50 сейфов",        "rew": {"gems": 1_500, "boost": ("super_lucky", 1)}},
    {"id": "safe_3",  "cat": "farm", "diff": "hard",   "stat": "safes_broken",  "target": 250,  "name": "Safes III",      "desc": "Сломать 250 сейфов",       "rew": {"gems": 10_000, "inv_slots": 10}},
    {"id": "boss_3",  "cat": "farm", "diff": "easy",   "stat": "bosses",        "target": 3,    "name": "Chests I",       "desc": "Сломать 3 босс-сундука",   "rew": {"gems": 1_000, "boost": ("triple_damage", 1)}},
    {"id": "chst_2",  "cat": "farm", "diff": "med",    "stat": "bosses",        "target": 15,   "name": "Chests II",      "desc": "Сломать 15 босс-сундуков", "rew": {"gems": 8_000, "boost": ("triple_coins", 2)}},
    {"id": "chst_3",  "cat": "farm", "diff": "hard",   "stat": "bosses",        "target": 50,   "name": "Chests III",     "desc": "Сломать 50 босс-сундуков", "rew": {"gems": 35_000, "inv_slots": 15}},

    # --- 🏭 МАШИНЫ (13) ---
    {"id": "gld_1",   "cat": "machines", "diff": "easy", "stat": "goldens",       "target": 1,  "name": "It's Gold",         "desc": "Сделать 1 Golden пета",          "rew": {"gems": 250}},
    {"id": "gold_5",  "cat": "machines", "diff": "easy", "stat": "goldens",       "target": 5,  "name": "More Gold",         "desc": "Сделать 5 Golden петов",         "rew": {"gems": 750}},
    {"id": "gld_25",  "cat": "machines", "diff": "med",  "stat": "goldens",       "target": 25, "name": "Gold Addict",       "desc": "Сделать 25 Golden петов",        "rew": {"gems": 2_500}},
    {"id": "gld_13",  "cat": "machines", "diff": "easy", "stat": "gold_13",       "target": 1,  "name": "Lucky",             "desc": "Golden с 13% шансом (1 пет)",    "rew": {"gems": 1_000, "boost": ("super_lucky", 1)}},
    {"id": "all_in",  "cat": "machines", "diff": "hard", "stat": "gold_leg_13",   "target": 1,  "name": "Going All In",      "desc": "Legendary Golden с 13% шансом",  "rew": {"inv_slots": 20}},
    {"id": "unlk_1",  "cat": "machines", "diff": "easy", "stat": "machine_fails", "target": 5,  "name": "Unlucky",           "desc": "5 неудач в Golden/Rainbow",      "rew": {"gems": 750}},
    {"id": "unlk_2",  "cat": "machines", "diff": "med",  "stat": "machine_fails", "target": 25, "name": "Very Unlucky",      "desc": "25 неудач в Golden/Rainbow",     "rew": {"gems": 5_000}},
    {"id": "rb_1",    "cat": "machines", "diff": "med",  "stat": "rainbows",      "target": 1,  "name": "Taste the Rainbow", "desc": "Сделать 1 Rainbow пета",         "rew": {"gems": 1_500}},
    {"id": "rb_10",   "cat": "machines", "diff": "hard", "stat": "rainbows",      "target": 10, "name": "Rainbow Pro",       "desc": "Сделать 10 Rainbow петов",       "rew": {"gems": 12_000, "boost": ("ultra_lucky", 1)}},
    {"id": "rflush",  "cat": "machines", "diff": "hard", "stat": "rb_leg_13",     "target": 1,  "name": "Royal Flush",       "desc": "Legendary Rainbow с 13% шансом", "rew": {"inv_slots": 20}},
    {"id": "fus_1",   "cat": "machines", "diff": "easy", "stat": "fuses",         "target": 1,  "name": "Mad Scientist",     "desc": "Слить петов в Fusing 1 раз",     "rew": {"gems": 250}},
    {"id": "fus_15",  "cat": "machines", "diff": "med",  "stat": "fuses",         "target": 15, "name": "Frankenstein",      "desc": "Использовать Fusing 15 раз",     "rew": {"gems": 3_500}},
    {"id": "chosen",  "cat": "machines", "diff": "hard", "stat": "fuse_leg",      "target": 1,  "name": "The Chosen One",    "desc": "Получить Legendary из Fusing",   "rew": {"inv_slots": 10}},

    # --- 🔮 УЛУЧШЕНИЯ И ЧАРЫ (6) ---
    {"id": "upg_3",   "cat": "progress", "diff": "easy", "stat": "upgrades_bought", "target": 3,  "name": "Self Improvement", "desc": "Купить 3 улучшения (Forest)",   "rew": {"gems": 500}},
    {"id": "upg_5",   "cat": "progress", "diff": "easy", "stat": "upgrades_bought", "target": 5,  "name": "Big Gains",        "desc": "Купить 5 улучшений (Forest)",   "rew": {"gems": 2_000}},
    {"id": "upg_10",  "cat": "progress", "diff": "med",  "stat": "upgrades_bought", "target": 10, "name": "Perfection",       "desc": "Купить 10 улучшений (Forest)",  "rew": {"gems": 5_000, "boost": ("triple_damage", 1)}},
    {"id": "enc_1",   "cat": "progress", "diff": "easy", "stat": "enchants",        "target": 1,  "name": "Wizard",           "desc": "Зачаровать пета 1 раз",         "rew": {"gems": 1_000}},
    {"id": "ench_10", "cat": "progress", "diff": "med",  "stat": "enchants",        "target": 15, "name": "Enchanter",        "desc": "Зачаровать петов 15 раз",       "rew": {"gems": 10_000}},
    {"id": "bmagic",  "cat": "progress", "diff": "hard", "stat": "ench_unique",     "target": 1,  "name": "Black Magic",      "desc": "Выбить Unique-чару в крутке",   "rew": {"gems": 20_000, "boost": ("ultra_lucky", 1)}},

    # --- 🌍 МИРЫ И ОСОБЫЕ (6) ---
    {"id": "w_exp",   "cat": "worlds", "diff": "easy",   "stat": "spawn_biomes",   "target": 5, "name": "Explorer",          "desc": "Открыть 5 биомов Spawn",     "rew": {"coins": 50_000}},
    {"id": "w_spwn",  "cat": "worlds", "diff": "med",    "stat": "spawn_biomes",   "target": 9, "name": "Spawn Master",      "desc": "Открыть все 9 биомов Spawn", "rew": {"coins": 5_000_000}},
    {"id": "w_gate",  "cat": "worlds", "diff": "hard",   "stat": "dominus_gate",   "target": 1, "name": "The Forsaken Gate", "desc": "Открыть Dominus Gate",       "rew": {"coins": 666_666_666}},
    {"id": "fant_1",  "cat": "worlds", "diff": "hard",   "stat": "fantasy",        "target": 1, "name": "Fantasy World!",    "desc": "Открыть Fantasy World",      "rew": {"pet": "ach_dragon", "fcoins": 50_000}},
    {"id": "w_fant",  "cat": "worlds", "diff": "hard",   "stat": "fantasy_biomes", "target": 5, "name": "Island Hopper",     "desc": "Открыть 5 островов Fantasy", "rew": {"fcoins": 2_500_000, "inv_slots": 15}},
    {"id": "huge_1",  "cat": "worlds", "diff": "insane", "stat": "huges",          "target": 1, "name": "Huge Hunter",       "desc": "Выбить 1 Huge Cat",          "rew": {"gems": 100_000, "equip_slots": 1}},
]

ACH_MAP: Dict[str, Dict[str, Any]] = {a["id"]: a for a in ACHIEVEMENTS}


def fmt_ach_reward(ach: Dict[str, Any]) -> str:
    """Короткая подпись награды достижения для таблиц и уведомлений."""
    rew = ach.get("rew") or {}
    parts: List[str] = []
    if rew.get("coins"):
        parts.append(f"+{fmt_num(rew['coins'])}💰")
    if rew.get("fcoins"):
        parts.append(f"+{fmt_num(rew['fcoins'])}🌟")
    if rew.get("gems"):
        parts.append(f"+{fmt_num(rew['gems'])}💎")
    if rew.get("inv_slots"):
        parts.append(f"+{int(rew['inv_slots'])}🎒")
    if rew.get("equip_slots"):
        parts.append(f"+{int(rew['equip_slots'])}🐾")
    if rew.get("boost"):
        bk, bq = rew["boost"]
        bm = BOOSTS_META.get(bk, {"ico": "🧪", "name": bk})
        parts.append(f"+{bq}{bm['ico']}")
    if rew.get("pet"):
        pm = PETS.get(rew["pet"], {"ico": "🏅", "name": rew["pet"]})
        parts.append(f"{pm['ico']}{pm['name'].split()[0]}")
    return " ".join(parts) if parts else "-"


DAILY_QUESTS: List[Tuple[str, str, int, str, int, int]] = [
    ("dq_brk",  "breaks",  25, "Сломать 25 целей",           2_400, 1),
    ("dq_egg",  "hatches", 20, "Вылупить 20 яиц",            3_000, 1),
    ("dq_mch",  "goldens",  2, "Сделать 2 Golden/Rainbow",   4_000, 1),
    ("dq_boss", "sboss",    3, "Ударить Серверного Босса 3x", 5_000, 1),
]

INITIAL_UPDATE_LOGS: List[Tuple[str, str, str]] = [
    (
        "v1.0",
        "Релиз",
        "• Два мира: Spawn World (9 биомов + Dominus Gate) и Fantasy World (5 островов до Haunted Island).\n"
        "• 22 яйца + Golden (x9), живой пересчёт шансов от удачи, ?? для Mythical/Huge и Auto-Delete.\n"
        "• Машины: Golden (3x), Rainbow (7x), Fusing, Upgrades и ручной Enchanting Circle.\n"
        "• Exclusive Shop (3 волны: Release, Fantasy I и Fantasy II) и 11 геймпассов за Stars и Diamonds.\n"
        "• Фарм с HP, сундуки-боссы, Серверный Босс, AFK-фарм, квесты, достижения, топы и P2P-трейд.",
    ),
]


def fmt_egg_chance(pet_id: str, ch: float) -> str:
    """
    Канон PSX 2021:
      • Mythical и Huge всегда скрыты под `??`.
      • Остальные усекаются (floor) до десятых/сотых (4.9%, 14.9%, 0.99%),
        чтобы по таблице нельзя было вычислить скрытый микро-шанс (например, 0.003%).
    """
    rar = PETS.get(pet_id, {}).get("rar", "basic")
    if rar in ("mythical", "huge"):
        return "??"
    if ch < 0.01:
        return "??"
    if ch < 1.0:
        val = math.floor(ch * 100.0) / 100.0
        s = f"{val:.2f}".rstrip("0").rstrip(".")
        return f"{s}%"
    val = math.floor(ch * 10.0) / 10.0
    if abs(val - round(val)) < 1e-9:
        return f"{int(round(val))}%"
    return f"{val:.1f}%"


def fmt_pet_power_display(pet_id: str, real_power: int) -> str:
    """
    Канон PSX 2021:
      • У Huge сила всегда отображается как `???`.
      • У Exclusive (2021) и обычных петов показывается реальное число урона.
    """
    rar = PETS.get(pet_id, {}).get("rar", "basic")
    if rar == "huge":
        return "???"
    return fmt_num(real_power)


def parse_pet_enchants(raw: Any) -> List[str]:
    """Разбирает строку энчантов (`coins_5` или `royalty,magnet,charm`) в список валидных ключей."""
    if not raw:
        return []
    out: List[str] = []
    for part in str(raw).split(","):
        k = part.strip()
        if k in ENCHANTS and k not in out:
            out.append(k)
    return out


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
