"""Игровые данные PSX Bot v1.1 — баланс экономики, Fantasy III (Hell & Heaven) и 53 достижения."""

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
    "huge":      {"name": "Exclusive", "ico": "👑", "w": 7},
}

TIERS: Dict[str, Dict[str, Any]] = {
    "normal":  {"name": "Обычный", "ico": "",   "mult": 1.0},
    "golden":  {"name": "Golden",  "ico": "🌟", "mult": 3.0},
    "rainbow": {"name": "Rainbow", "ico": "🌈", "mult": 7.0},
}

MACHINE_ODDS: Dict[int, int] = {1: 13, 2: 29, 3: 47, 4: 63, 5: 88, 6: 100}
GOLDEN_MACHINE_COSTS: Dict[int, int] = {1: 250, 2: 400, 3: 600, 4: 800, 5: 1000, 6: 1250}
RAINBOW_MACHINE_COSTS: Dict[int, int] = {1: 400, 2: 700, 3: 1050, 4: 1400, 5: 1750, 6: 2250}

FUSING_COST_SPAWN = 2_500
FUSING_COST_FANTASY = 15_000
FUSING_COST_GEMS = FUSING_COST_SPAWN  # алиас обратной совместимости

DOMINUS_GATE_COST_GEMS = 100_000
HEAVEN_GATE_COST_GEMS = 500_000
FANTASY_CANNON_COST_COINS = 250_000_000
ENCHANT_ROLL_COST_GEMS = 10_000

# 11 каноничных геймпассов (обновлённые цены в 💎 Diamonds для долгой прогрессии; ⭐ Stars без изменений)
GAMEPASSES: Dict[str, Dict[str, Any]] = {
    "pet_storage": {
        "name": "Pet Storage", "ico": "🎒", "stars": 35, "gems": 120_000, "req": None,
        "desc": "+100 мест в инвентаре",
    },
    "egg_skip": {
        "name": "Egg Opening Skip", "ico": "⚡", "stars": 50, "gems": 250_000, "req": None,
        "desc": "Ускоренное открытие яиц (КД 1.2с вместо 3.0с вручную и в Auto Hatch)",
    },
    "teleport": {
        "name": "Teleport", "ico": "📡", "stars": 75, "gems": 300_000, "req": None,
        "desc": "Доступ к машинам и телепортам всех биомов",
    },
    "auto_hatch": {
        "name": "Auto Hatch", "ico": "🤖", "stars": 60, "gems": 400_000, "req": None,
        "desc": "Фоновое автооткрытие выбранного яйца (x1, или x3 с Triple Eggs)",
    },
    "hoverboard": {
        "name": "Hoverboard", "ico": "🛹", "stars": 95, "gems": 450_000, "req": None,
        "desc": "+35% доход AFK и +10% урон команды",
    },
    "equip_8": {
        "name": "8 Pets Equipped", "ico": "🐾", "stars": 130, "gems": 800_000, "req": None,
        "desc": "+4 слота команды (8 петов вместо 4)",
    },
    "super_storage": {
        "name": "Super Pet Storage", "ico": "🎒", "stars": 150, "gems": 900_000, "req": None,
        "desc": "+500 мест в инвентаре",
    },
    "vip": {
        "name": "VIP", "ico": "👑", "stars": 150, "gems": 1_000_000, "req": None,
        "desc": "VIP сундук (раз в 4ч), тег [VIP] и +20% Diamonds",
    },
    "lucky": {
        "name": "Lucky", "ico": "🍀", "stars": 150, "gems": 1_200_000, "req": None,
        "desc": "+0.75 (x1.75) к удаче в яйцах, складывается с бустами",
    },
    "triple_eggs": {
        "name": "Triple Eggs", "ico": "🥚", "stars": 250, "gems": 1_800_000, "req": None,
        "desc": "Открытие x3 яиц за раз (вручную и в Auto Hatch)",
    },
    "equip_15": {
        "name": "15 Pets Equipped", "ico": "🔥", "stars": 500, "gems": 4_500_000, "req": "equip_8",
        "desc": "+7 слотов команды (нужен 8 Pets Equipped)",
    },
}

# Exclusive Shop 2021 (4 волны). Покупка за 💎 привязана к прогрессу (`req_flag`) против раннего скипа биомов!
EXCLUSIVE_SHOP: Dict[str, Dict[str, Any]] = {
    # Волна 1: Release (U0) — покупка за 💎 после Mine / Volcano
    "ex_doge": {
        "name": "Doge", "ico": "🐕", "wave": "Release (U0)", "stars": 100, "gems": 280_000,
        "req_flag": "biome:mine", "req_lbl": "Mine",
        "enchants": "teamwork", "desc": "800 dmg | Teamwork",
    },
    "ex_chest_mimic": {
        "name": "Chest Mimic", "ico": "📦", "wave": "Release (U0)", "stars": 150, "gems": 450_000,
        "req_flag": "biome:mine", "req_lbl": "Mine",
        "enchants": "chest_3", "desc": "4K dmg | Chest Breaker III",
    },
    "ex_dominus_astra": {
        "name": "Dominus Astra", "ico": "🌌", "wave": "Release (U0)", "stars": 450, "gems": 1_400_000,
        "req_flag": "biome:volcano", "req_lbl": "Volcano",
        "enchants": "coins_5", "desc": "17.5K dmg | Coins V",
    },
    # Волна 2: Fantasy (U1) — покупка за 💎 после открытия Fantasy World
    "ex_blobfish": {
        "name": "Blobfish", "ico": "🐡", "wave": "Fantasy (U1)", "stars": 100, "gems": 400_000,
        "req_flag": "fantasy", "req_lbl": "Fantasy World",
        "enchants": "charm", "desc": "32.5K dmg | Charm",
    },
    "ex_electric_slime": {
        "name": "Electric Slime", "ico": "⚡", "wave": "Fantasy (U1)", "stars": 180, "gems": 750_000,
        "req_flag": "fantasy", "req_lbl": "Fantasy World",
        "enchants": "glittering,chest_3", "desc": "75K dmg | Glittering, Chest Breaker III",
    },
    "ex_galaxy_dragon": {
        "name": "Galaxy Dragon", "ico": "🐉", "wave": "Fantasy (U1)", "stars": 420, "gems": 1_800_000,
        "req_flag": "fantasy", "req_lbl": "Fantasy World",
        "enchants": "magnet,fcoins_5", "desc": "275K dmg | Magnet, Fantasy Coins V",
    },
    # Волна 3: Fantasy II (U2) — покупка за 💎 после Haunted Island
    "ex_guest_noob": {
        "name": "Guest Noob", "ico": "🧱", "wave": "Fantasy II (U2)", "stars": 110, "gems": 550_000,
        "req_flag": "biome:haunted", "req_lbl": "Haunted Island",
        "enchants": "charm,str_2", "desc": "65K dmg | Charm, Strength II",
    },
    "ex_mushroom_king": {
        "name": "Mushroom King", "ico": "🍄", "wave": "Fantasy II (U2)", "stars": 200, "gems": 1_050_000,
        "req_flag": "biome:haunted", "req_lbl": "Haunted Island",
        "enchants": "glittering,chest_3", "desc": "275K dmg | Glittering, Chest Breaker III",
    },
    "ex_storm_wolf": {
        "name": "Storm Wolf", "ico": "🐺", "wave": "Fantasy II (U2)", "stars": 500, "gems": 2_600_000,
        "req_flag": "biome:haunted", "req_lbl": "Haunted Island",
        "enchants": "royalty,magnet,charm", "desc": "1.5M dmg | Royalty, Magnet, Charm",
    },
    # Волна 4: Fantasy III (Heaven U3) — покупка за 💎 после Heaven Gate
    "ex_gargoyle": {
        "name": "Gargoyle Dragon", "ico": "🦇", "wave": "Heaven (U3)", "stars": 260, "gems": 1_600_000,
        "req_flag": "heaven_gate", "req_lbl": "Heaven Gate",
        "enchants": "glittering,teamwork", "desc": "2.8M dmg | Glittering, Teamwork",
    },
    "ex_valkyrie": {
        "name": "Valkyrie", "ico": "⚔️", "wave": "Heaven (U3)", "stars": 350, "gems": 2_200_000,
        "req_flag": "heaven_gate", "req_lbl": "Heaven Gate",
        "enchants": "royalty,chest_3", "desc": "4.2M dmg | Royalty, Chest Breaker III",
    },
    "ex_wyvern": {
        "name": "Wyvern of Hades", "ico": "🔥", "wave": "Heaven (U3)", "stars": 550, "gems": 3_500_000,
        "req_flag": "heaven_gate", "req_lbl": "Heaven Gate",
        "enchants": "royalty,super_teamwork,magnet", "desc": "6.5M dmg | Royalty, Super Teamwork, Magnet",
    },
}

ENCHANTS: Dict[str, Dict[str, Any]] = {
    "coins_3":        {"name": "Coins III",         "ico": "💰", "w": 15.0, "unique": False, "rollable": True,  "coins_pct": 40,  "desc": "+40% Coins"},
    "coins_5":        {"name": "Coins V",           "ico": "💰", "w": 6.5,  "unique": False, "rollable": True,  "coins_pct": 80,  "desc": "+80% Coins"},
    "fcoins_3":       {"name": "Fantasy Coins III", "ico": "🌟", "w": 14.0, "unique": False, "rollable": True,  "fcoins_pct": 40, "desc": "+40% Fantasy Coins"},
    "fcoins_5":       {"name": "Fantasy Coins V",   "ico": "🌟", "w": 6.0,  "unique": False, "rollable": True,  "fcoins_pct": 80, "desc": "+80% Fantasy Coins"},
    "gems_3":         {"name": "Diamonds III",      "ico": "💎", "w": 13.0, "unique": False, "rollable": True,  "gems_pct": 25,   "desc": "+25% Diamonds"},
    "gems_5":         {"name": "Diamonds V",        "ico": "💎", "w": 5.5,  "unique": False, "rollable": True,  "gems_pct": 50,   "desc": "+50% Diamonds"},
    "str_2":          {"name": "Strength II",       "ico": "⚔️", "w": 0.0,  "unique": False, "rollable": False, "dmg_pct": 25,    "desc": "+25% сила пета"},
    "str_3":          {"name": "Strength III",      "ico": "⚔️", "w": 13.0, "unique": False, "rollable": True,  "dmg_pct": 45,    "desc": "+45% сила пета"},
    "str_5":          {"name": "Strength V",        "ico": "⚔️", "w": 5.5,  "unique": False, "rollable": True,  "dmg_pct": 85,    "desc": "+85% сила пета"},
    "chest_3":        {"name": "Chest Breaker III", "ico": "💥", "w": 6.0,  "unique": False, "rollable": True,  "chest_pct": 65,  "desc": "+65% урон по босс-сундукам"},
    "teamwork":       {"name": "Teamwork",          "ico": "🤝", "w": 5.0,  "unique": False, "rollable": True,  "team_pct": 12,   "desc": "+12% урон команде"},
    "charm":          {"name": "Charm",             "ico": "🍀", "w": 3.5,  "unique": False, "rollable": True,  "dmg_pct": 10, "coins_pct": 10, "fcoins_pct": 10, "gems_pct": 10, "desc": "+10% урон, монеты и гемы"},
    "super_teamwork": {"name": "Super Teamwork",    "ico": "🔥", "w": 2.2,  "unique": True,  "rollable": True,  "team_pct": 25,   "desc": "[UNIQUE] +25% урон команде (кап +120%)"},
    "glittering":     {"name": "Glittering",        "ico": "✨", "w": 2.0,  "unique": True,  "rollable": True,  "gems_pct": 35, "glitter": True, "desc": "[UNIQUE] +35% гемов и бонус с ударов"},
    "magnet":         {"name": "Magnet",            "ico": "🧲", "w": 1.6,  "unique": True,  "rollable": True,  "coins_pct": 20, "fcoins_pct": 20, "gems_pct": 20, "desc": "[UNIQUE] +20% ко всем валютам"},
    "royalty":        {"name": "Royalty",           "ico": "👑", "w": 1.2,  "unique": True,  "rollable": True,  "dmg_pct": 85, "gems_pct": 60, "desc": "[UNIQUE] +85% сила и +60% Diamonds"},
    "best_friend":    {"name": "Best Friend",       "ico": "💛", "w": 0.0,  "unique": True,  "rollable": False, "desc": "Сила = 100% среднего топ-4 стат-петов инвентаря"},
}

# 16 биомов (9 Spawn World + 7 Fantasy World I-III до Heaven Island).
# Усилены HP целей (3-8x) и урезан дроп Diamonds (8-15x в поздних зонах) для долгой здоровой прогрессии.
BIOMES: List[Dict[str, Any]] = [
    # Spawn World (Coins)
    {
        "id": "town", "world": "spawn", "cur": "coins", "name": "Town", "ico": "🏡", "cost": 0,
        "facility": "Shop, Golden Machine, Ranks, VIP",
        "targets": [
            {"name": "Кучка монет", "hp": 12,  "rew": 20,  "gems": 1},
            {"name": "Ящик",        "hp": 55,  "rew": 85,  "gems": 2},
            {"name": "Сейф",        "hp": 220, "rew": 360, "gems": 5},
        ],
    },
    {
        "id": "forest", "world": "spawn", "cur": "coins", "name": "Forest", "ico": "🌲", "cost": 10_000,
        "facility": "Upgrades",
        "targets": [
            {"name": "Лесные монеты", "hp": 200,   "rew": 210,   "gems": 2},
            {"name": "Лесной ящик",   "hp": 900,   "rew": 1_050, "gems": 6},
            {"name": "Лесной сейф",   "hp": 3_800, "rew": 4_400, "gems": 15},
        ],
    },
    {
        "id": "beach", "world": "spawn", "cur": "coins", "name": "Beach", "ico": "🏖", "cost": 75_000,
        "facility": "Fusing Machine",
        "targets": [
            {"name": "Ракушки",      "hp": 1_600,  "rew": 1_600,  "gems": 6},
            {"name": "Пляжный ящик", "hp": 7_500,  "rew": 8_000,  "gems": 16},
            {"name": "Пляжный сейф", "hp": 32_000, "rew": 34_000, "gems": 35},
        ],
    },
    {
        "id": "mine", "world": "spawn", "cur": "coins", "name": "Mine", "ico": "⛏", "cost": 400_000,
        "facility": "Rainbow Machine",
        "targets": [
            {"name": "Самородки",     "hp": 8_500,   "rew": 10_000,  "gems": 14},
            {"name": "Вагонетка",     "hp": 40_000,  "rew": 52_000,  "gems": 32},
            {"name": "Кристал. сейф", "hp": 175_000, "rew": 225_000, "gems": 70},
        ],
    },
    {
        "id": "winter", "world": "spawn", "cur": "coins", "name": "Winter", "ico": "❄️", "cost": 1_250_000,
        "facility": "Snow и Ice Eggs",
        "targets": [
            {"name": "Снежные монеты", "hp": 35_000,  "rew": 60_000,    "gems": 28},
            {"name": "Зимний ящик",    "hp": 165_000, "rew": 300_000,   "gems": 65},
            {"name": "Зимний сейф",    "hp": 720_000, "rew": 1_300_000, "gems": 140},
        ],
    },
    {
        "id": "glacier", "world": "spawn", "cur": "coins", "name": "Glacier", "ico": "🧊", "cost": 5_500_000,
        "facility": "Icicle и Yeti Eggs",
        "targets": [
            {"name": "Льдинки",      "hp": 110_000,   "rew": 380_000,   "gems": 55},
            {"name": "Ледяной ящик", "hp": 520_000,   "rew": 1_900_000, "gems": 125},
            {"name": "Ледяной сейф", "hp": 2_200_000, "rew": 8_200_000, "gems": 280},
        ],
    },
    {
        "id": "desert", "world": "spawn", "cur": "coins", "name": "Desert", "ico": "🏜", "cost": 16_500_000,
        "facility": "Cactus и Spiked Eggs",
        "targets": [
            {"name": "Песчаные монеты", "hp": 280_000,   "rew": 2_100_000,  "gems": 95},
            {"name": "Ящик Фараона",    "hp": 1_350_000, "rew": 10_500_000, "gems": 220},
            {"name": "Сейф Пирамиды",   "hp": 5_800_000, "rew": 46_000_000, "gems": 480},
        ],
    },
    {
        "id": "volcano", "world": "spawn", "cur": "coins", "name": "Volcano", "ico": "🌋", "cost": 50_000_000,
        "facility": "Magma Chest (250M HP)",
        "boss_chest": {"key": "magma", "name": "Magma Chest", "hp": 250_000_000, "rew": 190_000_000, "gems": 2_200},
        "targets": [
            {"name": "Лавовые монеты", "hp": 720_000,    "rew": 10_500_000,  "gems": 170},
            {"name": "Обсидиан. ящик", "hp": 3_400_000,  "rew": 52_000_000,  "gems": 380},
            {"name": "Сейф Вулкана",   "hp": 14_500_000, "rew": 220_000_000, "gems": 820},
        ],
    },
    {
        "id": "cave", "world": "spawn", "cur": "coins", "name": "Cave", "ico": "🕳", "cost": 250_000_000,
        "facility": "Портал в Fantasy World",
        "targets": [
            {"name": "Пещерные монеты", "hp": 1_800_000,  "rew": 46_000_000,    "gems": 280},
            {"name": "Древний ящик",    "hp": 8_500_000,  "rew": 230_000_000,   "gems": 600},
            {"name": "Древний сейф",    "hp": 36_000_000, "rew": 1_000_000_000, "gems": 1_200},
        ],
    },
    # Fantasy World I-III (7 островов: до Heaven Island!)
    {
        "id": "enchanted", "world": "fantasy", "cur": "fantasy_coins", "name": "Enchanted Forest", "ico": "✨", "cost": 0,
        "facility": "Enchanting Circle (10K 💎)",
        "targets": [
            {"name": "Волшебные монеты", "hp": 4_500_000,  "rew": 2_000,  "gems": 450},
            {"name": "Сундук Леса",      "hp": 21_000_000, "rew": 9_500,  "gems": 900},
            {"name": "Сейф Фей",         "hp": 90_000_000, "rew": 40_000, "gems": 1_600},
        ],
    },
    {
        "id": "ancient", "world": "fantasy", "cur": "fantasy_coins", "name": "Ancient Island", "ico": "🏛", "cost": 120_000,
        "facility": "Ancient Chest (2.5B HP)",
        "boss_chest": {"key": "ancient", "name": "Ancient Chest", "hp": 2_500_000_000, "rew": 300_000, "gems": 4_500},
        "targets": [
            {"name": "Древние монеты",  "hp": 14_000_000,  "rew": 10_500,  "gems": 650},
            {"name": "Реликтовый ящик", "hp": 65_000_000,  "rew": 50_000,  "gems": 1_300},
            {"name": "Сейф Руин",       "hp": 280_000_000, "rew": 210_000, "gems": 2_300},
        ],
    },
    {
        "id": "samurai", "world": "fantasy", "cur": "fantasy_coins", "name": "Samurai Island", "ico": "⛩", "cost": 750_000,
        "facility": "Samurai Egg",
        "targets": [
            {"name": "Монеты Самурая", "hp": 45_000_000,  "rew": 52_000,    "gems": 900},
            {"name": "Ящик Катаны",    "hp": 210_000_000, "rew": 250_000,   "gems": 1_800},
            {"name": "Сейф Сёгуна",    "hp": 900_000_000, "rew": 1_050_000, "gems": 3_100},
        ],
    },
    {
        "id": "candy", "world": "fantasy", "cur": "fantasy_coins", "name": "Candy Island", "ico": "🍬", "cost": 4_500_000,
        "facility": "Rainbow Egg",
        "targets": [
            {"name": "Конфетные монеты", "hp": 140_000_000,   "rew": 240_000,   "gems": 1_150},
            {"name": "Карамельный ящик", "hp": 650_000_000,   "rew": 1_150_000, "gems": 2_300},
            {"name": "Сахарный сейф",    "hp": 2_800_000_000, "rew": 4_800_000, "gems": 3_800},
        ],
    },
    {
        "id": "haunted", "world": "fantasy", "cur": "fantasy_coins", "name": "Haunted Island", "ico": "👻", "cost": 22_000_000,
        "facility": "Haunted Chest (35B HP)",
        "boss_chest": {"key": "haunted", "name": "Haunted Chest", "hp": 35_000_000_000, "rew": 19_000_000, "gems": 8_500},
        "targets": [
            {"name": "Призрачные монеты", "hp": 420_000_000,   "rew": 1_050_000,  "gems": 1_400},
            {"name": "Старый ящик",       "hp": 1_950_000_000, "rew": 5_000_000,  "gems": 2_800},
            {"name": "Проклятый сейф",    "hp": 8_500_000_000, "rew": 21_000_000, "gems": 4_500},
        ],
    },
    # NEW v1.1: Fantasy III (Hell & Heaven)
    {
        "id": "hell", "world": "fantasy", "cur": "fantasy_coins", "name": "Hell Island", "ico": "🔥", "cost": 65_000_000,
        "facility": "Hell Chest (110B HP) + Hell Egg",
        "boss_chest": {"key": "hell", "name": "Hell Chest", "hp": 110_000_000_000, "rew": 58_000_000, "gems": 12_000},
        "targets": [
            {"name": "Адские монеты", "hp": 1_300_000_000,  "rew": 3_200_000,  "gems": 1_900},
            {"name": "Огненный ящик", "hp": 6_000_000_000,  "rew": 15_500_000, "gems": 3_800},
            {"name": "Адский сейф",   "hp": 26_000_000_000, "rew": 64_000_000, "gems": 6_000},
        ],
    },
    {
        "id": "heaven", "world": "fantasy", "cur": "fantasy_coins", "name": "Heaven Island", "ico": "☁️", "cost": 180_000_000,
        "facility": "Giant Heaven Chest (400B HP)",
        "boss_chest": {"key": "heaven", "name": "Giant Heaven Chest", "hp": 400_000_000_000, "rew": 180_000_000, "gems": 18_000},
        "targets": [
            {"name": "Небесные монеты", "hp": 4_200_000_000,  "rew": 10_000_000,  "gems": 2_600},
            {"name": "Облачный ящик",   "hp": 19_000_000_000, "rew": 48_000_000,  "gems": 5_200},
            {"name": "Небесный сейф",   "hp": 82_000_000_000, "rew": 200_000_000, "gems": 8_500},
        ],
    },
]

BIOME_MAP: Dict[str, Dict[str, Any]] = {b["id"]: b for b in BIOMES}
SPAWN_BIOMES: List[Dict[str, Any]] = [b for b in BIOMES if b["world"] == "spawn"]
FANTASY_BIOMES: List[Dict[str, Any]] = [b for b in BIOMES if b["world"] == "fantasy"]
SPAWN_ORDER: List[str] = [b["id"] for b in SPAWN_BIOMES]
FANTASY_ORDER: List[str] = [b["id"] for b in FANTASY_BIOMES]

PETS: Dict[str, Dict[str, Any]] = {
    # Town
    "cat":               {"name": "Cat",               "rar": "basic",     "ico": "🐱", "power": 2},
    "dog":               {"name": "Dog",               "rar": "basic",     "ico": "🐶", "power": 3},
    "bunny":             {"name": "Bunny",             "rar": "basic",     "ico": "🐰", "power": 5},
    "chick":             {"name": "Chick",             "rar": "rare",      "ico": "🐥", "power": 7},
    "dalmatian":         {"name": "Dalmatian",         "rar": "rare",      "ico": "🐕", "power": 11},
    "corgi":             {"name": "Corgi",             "rar": "epic",      "ico": "🦊", "power": 18},
    # Forest
    "squirrel":          {"name": "Squirrel",          "rar": "basic",     "ico": "🐿", "power": 24},
    "piggy":             {"name": "Piggy",             "rar": "basic",     "ico": "🐷", "power": 32},
    "deer":              {"name": "Deer",              "rar": "rare",      "ico": "🦌", "power": 46},
    "fox":               {"name": "Forest Fox",        "rar": "epic",      "ico": "🦊", "power": 65},
    "raccoon":           {"name": "Raccoon",           "rar": "rare",      "ico": "🦝", "power": 82},
    "owl":               {"name": "Forest Owl",        "rar": "epic",      "ico": "🦉", "power": 115},
    "bear":              {"name": "Grizzly Bear",      "rar": "legendary", "ico": "🐻", "power": 170},
    # Beach
    "crab":              {"name": "Crab",              "rar": "basic",     "ico": "🦀", "power": 210},
    "turtle":            {"name": "Sea Turtle",        "rar": "rare",      "ico": "🐢", "power": 290},
    "ducky":             {"name": "Rubber Ducky",      "rar": "epic",      "ico": "🦆", "power": 410},
    "shark":             {"name": "Baby Shark",        "rar": "rare",      "ico": "🦈", "power": 520},
    "monkey":            {"name": "Beach Monkey",      "rar": "epic",      "ico": "🐒", "power": 720},
    "parrot":            {"name": "Tropical Parrot",   "rar": "legendary", "ico": "🦜", "power": 1_050},
    # Mine
    "bat":               {"name": "Cave Bat",          "rar": "basic",     "ico": "🦇", "power": 1_150},
    "mole":              {"name": "Miner Mole",        "rar": "rare",      "ico": "🐹", "power": 1_550},
    "golem":             {"name": "Rock Golem",        "rar": "epic",      "ico": "🪨", "power": 2_100},
    "geode_cat":         {"name": "Geode Cat",         "rar": "rare",      "ico": "💎", "power": 2_600},
    "crystal_fox":       {"name": "Crystal Fox",       "rar": "epic",      "ico": "🔷", "power": 3_400},
    "amethyst_dragon":   {"name": "Amethyst Dragon",   "rar": "legendary", "ico": "🐉", "power": 4_600},
    # Winter
    "penguin":           {"name": "Penguin",           "rar": "basic",     "ico": "🐧", "power": 4_900},
    "snow_cat":          {"name": "Snow Cat",          "rar": "rare",      "ico": "🐱", "power": 6_100},
    "polar_bear":        {"name": "Polar Bear",        "rar": "epic",      "ico": "🐻‍❄️", "power": 7_800},
    "arctic_fox":        {"name": "Arctic Fox",        "rar": "rare",      "ico": "🦊", "power": 8_600},
    "husky":             {"name": "Frost Husky",       "rar": "epic",      "ico": "🐺", "power": 10_200},
    "ice_griffin":       {"name": "Ice Griffin",       "rar": "legendary", "ico": "🦅", "power": 12_500},
    # Glacier
    "walrus":            {"name": "Walrus",            "rar": "basic",     "ico": "🦭", "power": 11_000},
    "icicle_dog":        {"name": "Icicle Dog",        "rar": "rare",      "ico": "🐶", "power": 12_200},
    "frost_wolf":        {"name": "Frost Wolf",        "rar": "epic",      "ico": "🐺", "power": 13_800},
    "snow_leopard":      {"name": "Snow Leopard",      "rar": "rare",      "ico": "🐆", "power": 14_500},
    "yeti":              {"name": "Yeti",              "rar": "epic",      "ico": "🦍", "power": 15_800},
    "glacier_dragon":    {"name": "Glacier Dragon",    "rar": "legendary", "ico": "🐲", "power": 17_200},
    # Desert
    "camel":             {"name": "Camel",             "rar": "basic",     "ico": "🐪", "power": 14_800},
    "scorpion":          {"name": "Scorpion",          "rar": "rare",      "ico": "🦂", "power": 16_000},
    "desert_cat":        {"name": "Desert Cat",        "rar": "epic",      "ico": "🐱", "power": 17_200},
    "cobra":             {"name": "Royal Cobra",       "rar": "rare",      "ico": "🐍", "power": 17_900},
    "anubis":            {"name": "Anubis Jackal",     "rar": "epic",      "ico": "🐺", "power": 18_800},
    "sphinx":            {"name": "Golden Sphinx",     "rar": "legendary", "ico": "🦁", "power": 19_800},
    # Volcano
    "fire_slime":        {"name": "Fire Slime",        "rar": "basic",     "ico": "🔥", "power": 16_500},
    "lava_dog":          {"name": "Lava Dog",          "rar": "rare",      "ico": "🐶", "power": 17_800},
    "obsidian_cat":      {"name": "Obsidian Cat",      "rar": "epic",      "ico": "🐈‍⬛", "power": 19_000},
    "magma_fox":         {"name": "Magma Fox",         "rar": "rare",      "ico": "🦊", "power": 19_600},
    "inferno_hound":     {"name": "Inferno Hound",     "rar": "epic",      "ico": "🐺", "power": 20_600},
    "phoenix":           {"name": "Volcano Phoenix",   "rar": "legendary", "ico": "🐦‍🔥", "power": 21_500},
    "hell_dragon":       {"name": "Hellfire Dragon",   "rar": "legendary", "ico": "🐉", "power": 22_200},
    # Dominus
    "dom_infernus":      {"name": "Dominus Infernus",  "rar": "epic",      "ico": "🔥", "power": 17_000},
    "dom_frigidus":      {"name": "Dominus Frigidus",  "rar": "epic",      "ico": "💠", "power": 17_500},
    "dom_empyreus":      {"name": "Dominus Empyreus",  "rar": "legendary", "ico": "⚜️", "power": 20_000},
    "domortuus":         {"name": "Domortuus",         "rar": "legendary", "ico": "💀", "power": 23_500},
    # Fantasy I
    "froggy":            {"name": "Froggy",            "rar": "basic",     "ico": "🐸", "power": 32_000},
    "cyclops":           {"name": "Cyclops",           "rar": "rare",      "ico": "👁", "power": 46_000},
    "enchanted_cat":     {"name": "Enchanted Cat",     "rar": "epic",      "ico": "🐱", "power": 68_000},
    "peacock":           {"name": "Peacock",           "rar": "legendary", "ico": "🦚", "power": 105_000},
    "fairy":             {"name": "Fairy",             "rar": "legendary", "ico": "🧚", "power": 145_000},
    "goblin":            {"name": "Goblin",            "rar": "basic",     "ico": "👺", "power": 95_000},
    "crocodile":         {"name": "Crocodile",         "rar": "rare",      "ico": "🐊", "power": 135_000},
    "dino":              {"name": "Dino",              "rar": "epic",      "ico": "🦖", "power": 195_000},
    "king_cobra":        {"name": "King Cobra",        "rar": "legendary", "ico": "🐍", "power": 270_000},
    "ancient_sphinx":    {"name": "Ancient Sphinx",    "rar": "legendary", "ico": "🦁", "power": 340_000},
    "panda":             {"name": "Panda",             "rar": "basic",     "ico": "🐼", "power": 210_000},
    "axolotl":           {"name": "Axolotl",           "rar": "rare",      "ico": "🦎", "power": 290_000},
    "white_tiger":       {"name": "White Tiger",       "rar": "epic",      "ico": "🐯", "power": 410_000},
    "samurai_bull":      {"name": "Samurai Bull",      "rar": "legendary", "ico": "🐂", "power": 580_000},
    "samurai_dragon":    {"name": "Samurai Dragon",    "rar": "legendary", "ico": "🐲", "power": 780_000},
    # Fantasy II
    "cc_lamb":           {"name": "Cotton Candy Lamb", "rar": "basic",     "ico": "🐑", "power": 480_000},
    "rainbow_fish":      {"name": "Rainbow Fish",      "rar": "rare",      "ico": "🐠", "power": 680_000},
    "cupcake":           {"name": "Cupcake",           "rar": "epic",      "ico": "🧁", "power": 960_000},
    "unicorn":           {"name": "Unicorn",           "rar": "legendary", "ico": "🦄", "power": 1_350_000},
    "rainbow_dragon":    {"name": "Rainbow Dragon",    "rar": "legendary", "ico": "🌈", "power": 1_750_000},
    "skele":             {"name": "Skele",             "rar": "basic",     "ico": "💀", "power": 850_000},
    "ghost":             {"name": "Ghost",             "rar": "rare",      "ico": "👻", "power": 1_150_000},
    "reaper":            {"name": "Reaper",            "rar": "epic",      "ico": "☠️", "power": 1_550_000},
    "willow_wisp":       {"name": "Willow Wisp",       "rar": "legendary", "ico": "🕯", "power": 1_850_000},
    "shadow_griffin":    {"name": "Shadow Griffin",    "rar": "legendary", "ico": "🦅", "power": 2_050_000},
    "agony":             {"name": "Agony",             "rar": "legendary", "ico": "😈", "power": 2_200_000},
    "phantom_wolf":      {"name": "Phantom Wolf",      "rar": "mythical",  "ico": "🐺", "power": 2_500_000},
    # Fantasy III — Hell Island
    "hell_chick":        {"name": "Hell Chick",        "rar": "basic",     "ico": "🐥", "power": 1_900_000},
    "hell_bat":          {"name": "Hell Bat",          "rar": "rare",      "ico": "🦇", "power": 2_600_000},
    "hell_spider":       {"name": "Hell Spider",       "rar": "epic",      "ico": "🕷", "power": 3_500_000},
    "immortuus":         {"name": "Immortuus",         "rar": "legendary", "ico": "💀", "power": 4_500_000},
    "grim_reaper":       {"name": "Grim Reaper",       "rar": "legendary", "ico": "☠️", "power": 5_400_000},
    "empyrean_dragon":   {"name": "Empyrean Dragon",   "rar": "mythical",  "ico": "🔥", "power": 7_200_000},
    # Fantasy III — Heaven Island
    "angel_cat":         {"name": "Angel Cat",         "rar": "basic",     "ico": "🐱", "power": 4_200_000},
    "angel_dog":         {"name": "Angel Dog",         "rar": "rare",      "ico": "🐶", "power": 5_600_000},
    "pegasus":           {"name": "Pegasus",           "rar": "epic",      "ico": "🦄", "power": 7_400_000},
    "empyrean_stallion": {"name": "Empyrean Stallion", "rar": "legendary", "ico": "🐴", "power": 9_800_000},
    "angelus":           {"name": "Angelus",           "rar": "mythical",  "ico": "👼", "power": 13_500_000},
    # Exclusive Shop (Волны 1-4)
    "ach_dragon":        {"name": "Achievement Dragon","rar": "exclusive", "ico": "🏅", "power": 25_000},
    "ex_doge":           {"name": "Doge",              "rar": "exclusive", "ico": "🐕", "power": 800},
    "ex_chest_mimic":    {"name": "Chest Mimic",       "rar": "exclusive", "ico": "📦", "power": 4_000},
    "ex_dominus_astra":  {"name": "Dominus Astra",     "rar": "exclusive", "ico": "🌌", "power": 17_500},
    "ex_blobfish":       {"name": "Blobfish",          "rar": "exclusive", "ico": "🐡", "power": 32_500},
    "ex_electric_slime": {"name": "Electric Slime",    "rar": "exclusive", "ico": "⚡", "power": 75_000},
    "ex_galaxy_dragon":  {"name": "Galaxy Dragon",     "rar": "exclusive", "ico": "🐉", "power": 275_000},
    "ex_guest_noob":     {"name": "Guest Noob",        "rar": "exclusive", "ico": "🧱", "power": 65_000},
    "ex_mushroom_king":  {"name": "Mushroom King",     "rar": "exclusive", "ico": "🍄", "power": 275_000},
    "ex_storm_wolf":     {"name": "Storm Wolf",        "rar": "exclusive", "ico": "🐺", "power": 1_500_000},
    "ex_gargoyle":       {"name": "Gargoyle Dragon",   "rar": "exclusive", "ico": "🦇", "power": 2_800_000},
    "ex_valkyrie":       {"name": "Valkyrie",          "rar": "exclusive", "ico": "⚔️", "power": 4_200_000},
    "ex_wyvern":         {"name": "Wyvern of Hades",   "rar": "exclusive", "ico": "🔥", "power": 6_500_000},
    # OG Huge Cat
    "huge_cat":          {"name": "Huge Cat",          "rar": "huge",      "ico": "🐱", "power": 100, "fixed_enchants": "best_friend,str_5"},
}

ALL_HUGE_IDS: Tuple[str, ...] = ("huge_cat",)

EGGS: List[Dict[str, Any]] = [
    {"id": "cracked",       "world": "spawn",   "cur": "coins",         "name": "Cracked Egg",   "ico": "🥚", "biome": "town",      "cost": 300,           "drops": [("cat", 50.0), ("dog", 35.0), ("bunny", 14.997), ("huge_cat", 0.003)]},
    {"id": "spotted",       "world": "spawn",   "cur": "coins",         "name": "Spotted Egg",   "ico": "🐣", "biome": "town",      "cost": 1_000,         "drops": [("bunny", 45.0), ("chick", 32.0), ("dalmatian", 18.0), ("corgi", 4.997), ("huge_cat", 0.003)]},
    {"id": "wood",          "world": "spawn",   "cur": "coins",         "name": "Wood Egg",      "ico": "🪵", "biome": "forest",    "cost": 5_000,         "drops": [("squirrel", 48.0), ("piggy", 34.0), ("deer", 14.0), ("fox", 4.0)]},
    {"id": "grass",         "world": "spawn",   "cur": "coins",         "name": "Grass Egg",     "ico": "🌿", "biome": "forest",    "cost": 15_000,        "drops": [("deer", 45.0), ("raccoon", 33.0), ("owl", 17.5), ("bear", 4.5)]},
    {"id": "beachball",     "world": "spawn",   "cur": "coins",         "name": "Beachball Egg", "ico": "🏖", "biome": "beach",     "cost": 50_000,        "drops": [("crab", 50.0), ("turtle", 34.0), ("ducky", 16.0)]},
    {"id": "coconut",       "world": "spawn",   "cur": "coins",         "name": "Coconut Egg",   "ico": "🥥", "biome": "beach",     "cost": 150_000,       "drops": [("turtle", 44.0), ("shark", 34.0), ("monkey", 17.5), ("parrot", 4.5)]},
    {"id": "rock",          "world": "spawn",   "cur": "coins",         "name": "Rock Egg",      "ico": "🪨", "biome": "mine",      "cost": 350_000,       "drops": [("bat", 50.0), ("mole", 34.0), ("golem", 16.0)]},
    {"id": "geode",         "world": "spawn",   "cur": "coins",         "name": "Geode Egg",     "ico": "💎", "biome": "mine",      "cost": 900_000,       "drops": [("golem", 43.0), ("geode_cat", 35.0), ("crystal_fox", 17.5), ("amethyst_dragon", 4.5)]},
    {"id": "snow",          "world": "spawn",   "cur": "coins",         "name": "Snow Egg",      "ico": "⛄", "biome": "winter",    "cost": 2_200_000,     "drops": [("penguin", 50.0), ("snow_cat", 34.0), ("polar_bear", 16.0)]},
    {"id": "ice",           "world": "spawn",   "cur": "coins",         "name": "Ice Egg",       "ico": "❄️", "biome": "winter",    "cost": 5_000_000,     "drops": [("polar_bear", 44.0), ("arctic_fox", 34.0), ("husky", 17.5), ("ice_griffin", 4.5)]},
    {"id": "icicle",        "world": "spawn",   "cur": "coins",         "name": "Icicle Egg",    "ico": "🧊", "biome": "glacier",   "cost": 11_000_000,    "drops": [("walrus", 50.0), ("icicle_dog", 34.0), ("frost_wolf", 16.0)]},
    {"id": "yeti",          "world": "spawn",   "cur": "coins",         "name": "Yeti Egg",      "ico": "🏔", "biome": "glacier",   "cost": 24_000_000,    "drops": [("frost_wolf", 44.0), ("snow_leopard", 34.0), ("yeti", 17.5), ("glacier_dragon", 4.5)]},
    {"id": "cactus",        "world": "spawn",   "cur": "coins",         "name": "Cactus Egg",    "ico": "🌵", "biome": "desert",    "cost": 45_000_000,    "drops": [("camel", 50.0), ("scorpion", 34.0), ("desert_cat", 16.0)]},
    {"id": "spiked",        "world": "spawn",   "cur": "coins",         "name": "Spiked Egg",    "ico": "🏜", "biome": "desert",    "cost": 95_000_000,    "drops": [("desert_cat", 44.0), ("cobra", 34.0), ("anubis", 17.5), ("sphinx", 4.5)]},
    {"id": "obsidian",      "world": "spawn",   "cur": "coins",         "name": "Obsidian Egg",  "ico": "🖤", "biome": "volcano",   "cost": 180_000_000,   "drops": [("fire_slime", 50.0), ("lava_dog", 34.0), ("obsidian_cat", 16.0)]},
    {"id": "magma",         "world": "spawn",   "cur": "coins",         "name": "Magma Egg",     "ico": "🌋", "biome": "volcano",   "cost": 380_000_000,   "drops": [("magma_fox", 46.0), ("inferno_hound", 36.0), ("phoenix", 16.5), ("hell_dragon", 1.5)]},
    {"id": "dominus",       "world": "spawn",   "cur": "coins",         "name": "Dominus Egg",   "ico": "👑", "biome": "dominus",   "cost": 1_000_000_000, "drops": [("dom_infernus", 43.0), ("dom_frigidus", 43.0), ("dom_empyreus", 13.0), ("domortuus", 0.994), ("huge_cat", 0.006)]},
    {"id": "enchanted_egg", "world": "fantasy", "cur": "fantasy_coins", "name": "Enchanted Egg", "ico": "✨", "biome": "enchanted", "cost": 7_500,         "drops": [("froggy", 46.0), ("cyclops", 31.0), ("enchanted_cat", 17.0), ("peacock", 5.2), ("fairy", 0.8)]},
    {"id": "relic_egg",     "world": "fantasy", "cur": "fantasy_coins", "name": "Relic Egg",     "ico": "🏛", "biome": "ancient",   "cost": 45_000,        "drops": [("goblin", 46.0), ("crocodile", 31.0), ("dino", 17.0), ("king_cobra", 5.2), ("ancient_sphinx", 0.8)]},
    {"id": "samurai_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Samurai Egg",   "ico": "⛩", "biome": "samurai",   "cost": 180_000,       "drops": [("panda", 46.0), ("axolotl", 31.0), ("white_tiger", 17.0), ("samurai_bull", 5.2), ("samurai_dragon", 0.8)]},
    {"id": "rainbow_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Rainbow Egg",   "ico": "🌈", "biome": "candy",     "cost": 850_000,       "drops": [("cc_lamb", 47.0), ("rainbow_fish", 31.0), ("cupcake", 16.5), ("unicorn", 4.8), ("rainbow_dragon", 0.7)]},
    {"id": "haunted_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Haunted Egg",   "ico": "👻", "biome": "haunted",   "cost": 2_800_000,     "drops": [("skele", 54.0), ("ghost", 22.0), ("reaper", 21.0), ("willow_wisp", 2.2), ("shadow_griffin", 0.55), ("agony", 0.20), ("phantom_wolf", 0.05)]},
    {"id": "hell_egg",      "world": "fantasy", "cur": "fantasy_coins", "name": "Hell Egg",      "ico": "🔥", "biome": "hell",      "cost": 7_500_000,     "drops": [("hell_chick", 50.0), ("hell_bat", 27.0), ("hell_spider", 18.0), ("immortuus", 3.6), ("grim_reaper", 1.32), ("empyrean_dragon", 0.08)]},
    {"id": "heaven_egg",    "world": "fantasy", "cur": "fantasy_coins", "name": "Heaven Egg",    "ico": "☁️", "biome": "heaven",    "cost": 22_000_000,    "drops": [("angel_cat", 52.0), ("angel_dog", 27.0), ("pegasus", 17.5), ("empyrean_stallion", 3.43), ("angelus", 0.07)]},
]

EGG_MAP: Dict[str, Dict[str, Any]] = {e["id"]: e for e in EGGS}

# Урезанные награды рангов (баланс гемов v1.1)
RANKS: List[Dict[str, Any]] = [
    {"k": "noob",       "name": "Noob",       "ico": "🟤", "need": 0,               "coins": 300,         "gems": 50,     "boosts": 1},
    {"k": "starter",    "name": "Starter",    "ico": "⚪️", "need": 30_000,          "coins": 4_000,       "gems": 140,    "boosts": 1},
    {"k": "pro",        "name": "Pro",        "ico": "🟢", "need": 600_000,         "coins": 55_000,      "gems": 450,    "boosts": 2},
    {"k": "master",     "name": "Master",     "ico": "🔵", "need": 20_000_000,      "coins": 1_000_000,   "gems": 1_600,  "boosts": 2},
    {"k": "godlike",    "name": "Godlike",    "ico": "🟣", "need": 350_000_000,     "coins": 14_000_000,  "gems": 4_800,  "boosts": 3},
    {"k": "hacker",     "name": "Hacker",     "ico": "🔴", "need": 5_000_000_000,   "coins": 110_000_000, "gems": 12_000, "boosts": 3},
    {"k": "impossible", "name": "Impossible", "ico": "👑", "need": 80_000_000_000,  "coins": 800_000_000, "gems": 28_000, "boosts": 4},
]

UPGRADES_META: Dict[str, Dict[str, Any]] = {
    "equip_slots": {"name": "🐾 Слоты команды", "max": 4, "costs": [2_500, 12_000, 50_000, 180_000],        "desc": "+1 слот команды"},
    "inv_space":   {"name": "🎒 Инвентарь",     "max": 4, "costs": [1_200, 6_000, 25_000, 80_000],          "desc": "+50 мест в инвентаре"},
    "pet_dmg":     {"name": "⚔️ Урон петов",    "max": 5, "costs": [1_500, 7_500, 28_000, 85_000, 240_000], "desc": "+12% урона за уровень"},
    "egg_luck":    {"name": "🍀 Удача яиц",     "max": 5, "costs": [1_800, 9_000, 35_000, 100_000, 280_000],"desc": "+0.12 удачи за уровень"},
    "more_gems":   {"name": "💎 Больше гемов",  "max": 5, "costs": [1_500, 7_500, 28_000, 85_000, 240_000], "desc": "+15% гемов за слом целей"},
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

# 6 ежедневных Free Gifts (с урезанными гемами v1.1 + микро-шанс Huge Cat в 6-м)
FREE_GIFTS_SCHEDULE: List[Tuple[int, int, int, int, str]] = [
    (1,   300,   250, 1, "5 мин"),
    (2,   900,   600, 1, "15 мин"),
    (3,  1800, 1_200, 1, "30 мин"),
    (4,  3600, 2_400, 2, "1 час"),
    (5,  7200, 4_200, 2, "2 часа"),
    (6, 10800, 7_500, 3, "3 часа (+шанс Huge Cat)"),
]

DAILY_QUESTS: List[Tuple[str, str, int, str, int, int]] = [
    ("dq_brk",  "breaks",  30, "Сломать 30 целей",           900, 1),
    ("dq_egg",  "hatches", 25, "Вылупить 25 яиц",          1_200, 1),
    ("dq_mch",  "goldens",  2, "Сделать 2 Golden/Rainbow", 1_600, 1),
    ("dq_boss", "sboss",    3, "Ударить Серверного Босса", 2_000, 1),
]

# Категории и уровни сложности достижений (53 шт.)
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

ACHIEVEMENTS: List[Dict[str, Any]] = [
    # --- 🥚 ЯЙЦА (13) ---
    {"id": "egg_op1", "cat": "eggs", "diff": "ezpz",   "stat": "hatches",    "target": 3,    "name": "Egg Opener",     "desc": "Открыть 3 яйца",          "rew": {"coins": 400}},
    {"id": "egg_op2", "cat": "eggs", "diff": "ezpz",   "stat": "hatches",    "target": 8,    "name": "Egg Opener II",  "desc": "Открыть 8 яиц",           "rew": {"coins": 1_200}},
    {"id": "egg_op3", "cat": "eggs", "diff": "easy",   "stat": "hatches",    "target": 18,   "name": "Egg Opener III", "desc": "Открыть 18 яиц",          "rew": {"coins": 4_000}},
    {"id": "egg_pro", "cat": "eggs", "diff": "easy",   "stat": "hatches",    "target": 50,   "name": "Egg Pro",        "desc": "Открыть 50 яиц",          "rew": {"gems": 1_000}},
    {"id": "egg_elt", "cat": "eggs", "diff": "med",    "stat": "hatches",    "target": 150,  "name": "Egg Elite",      "desc": "Открыть 150 яиц",         "rew": {"gems": 4_000, "boost": ("super_lucky", 1)}},
    {"id": "egg_chm", "cat": "eggs", "diff": "hard",   "stat": "hatches",    "target": 500,  "name": "Egg Champion",   "desc": "Открыть 500 яиц",         "rew": {"gems": 14_000, "boost": ("ultra_lucky", 1)}},
    {"id": "egg_lg1", "cat": "eggs", "diff": "hard",   "stat": "hatches",    "target": 750,  "name": "Egg Legend",     "desc": "Открыть 750 яиц",         "rew": {"inv_slots": 10}},
    {"id": "egg_lg2", "cat": "eggs", "diff": "hard",   "stat": "hatches",    "target": 1250, "name": "Egg Legend II",  "desc": "Открыть 1 250 яиц",       "rew": {"inv_slots": 15}},
    {"id": "egg_lg3", "cat": "eggs", "diff": "insane", "stat": "hatches",    "target": 2500, "name": "Egg Legend III", "desc": "Открыть 2 500 яиц",       "rew": {"inv_slots": 20}},
    {"id": "rar_egg", "cat": "eggs", "diff": "easy",   "stat": "hatch_rare", "target": 1,    "name": "Rare Egg!",      "desc": "Вылупить Rare пета",      "rew": {"gems": 400}},
    {"id": "epc_egg", "cat": "eggs", "diff": "med",    "stat": "hatch_epic", "target": 1,    "name": "Epic Egg!",      "desc": "Вылупить Epic пета",      "rew": {"gems": 1_000}},
    {"id": "leg_egg", "cat": "eggs", "diff": "hard",   "stat": "hatch_leg",  "target": 1,    "name": "Legendary Egg!", "desc": "Вылупить Legendary пета", "rew": {"gems": 4_000}},
    {"id": "myt_egg", "cat": "eggs", "diff": "insane", "stat": "hatch_myth", "target": 1,    "name": "Mythical Egg!",  "desc": "Вылупить Mythical пета",  "rew": {"gems": 20_000, "boost": ("ultra_lucky", 2)}},

    # --- ⛏ ФАРМ (12) ---
    {"id": "coin_1",  "cat": "farm", "diff": "ezpz",   "stat": "coins_broken",  "target": 20,   "name": "Coin Collector", "desc": "Сломать 20 кучек монет",   "rew": {"gems": 60}},
    {"id": "coin_2",  "cat": "farm", "diff": "easy",   "stat": "coins_broken",  "target": 250,  "name": "Coin Pro",       "desc": "Сломать 250 кучек монет",  "rew": {"gems": 600, "boost": ("triple_coins", 1)}},
    {"id": "coin_3",  "cat": "farm", "diff": "med",    "stat": "coins_broken",  "target": 1000, "name": "Coin Elite",     "desc": "Сломать 1 000 кучек",      "rew": {"gems": 3_000, "boost": ("triple_coins", 2)}},
    {"id": "crt_1",   "cat": "farm", "diff": "easy",   "stat": "crates_broken", "target": 10,   "name": "Crates I",       "desc": "Сломать 10 ящиков",        "rew": {"gems": 100}},
    {"id": "crt_2",   "cat": "farm", "diff": "easy",   "stat": "crates_broken", "target": 50,   "name": "Crates II",      "desc": "Сломать 50 ящиков",        "rew": {"gems": 500}},
    {"id": "crt_3",   "cat": "farm", "diff": "med",    "stat": "crates_broken", "target": 250,  "name": "Crates III",     "desc": "Сломать 250 ящиков",       "rew": {"gems": 3_200, "boost": ("triple_damage", 1)}},
    {"id": "safe_1",  "cat": "farm", "diff": "easy",   "stat": "safes_broken",  "target": 10,   "name": "Safes I",        "desc": "Сломать 10 сейфов",        "rew": {"gems": 150}},
    {"id": "safe_2",  "cat": "farm", "diff": "med",    "stat": "safes_broken",  "target": 50,   "name": "Safes II",       "desc": "Сломать 50 сейфов",        "rew": {"gems": 700, "boost": ("super_lucky", 1)}},
    {"id": "safe_3",  "cat": "farm", "diff": "hard",   "stat": "safes_broken",  "target": 250,  "name": "Safes III",      "desc": "Сломать 250 сейфов",       "rew": {"gems": 4_500, "inv_slots": 10}},
    {"id": "boss_3",  "cat": "farm", "diff": "easy",   "stat": "bosses",        "target": 3,    "name": "Chests I",       "desc": "Сломать 3 босс-сундука",   "rew": {"gems": 500, "boost": ("triple_damage", 1)}},
    {"id": "chst_2",  "cat": "farm", "diff": "med",    "stat": "bosses",        "target": 15,   "name": "Chests II",      "desc": "Сломать 15 босс-сундуков", "rew": {"gems": 3_500, "boost": ("triple_coins", 2)}},
    {"id": "chst_3",  "cat": "farm", "diff": "hard",   "stat": "bosses",        "target": 50,   "name": "Chests III",     "desc": "Сломать 50 босс-сундуков", "rew": {"gems": 15_000, "inv_slots": 15}},

    # --- 🏭 МАШИНЫ (13) ---
    {"id": "gld_1",   "cat": "machines", "diff": "easy", "stat": "goldens",       "target": 1,  "name": "It's Gold",         "desc": "Сделать 1 Golden пета",          "rew": {"gems": 150}},
    {"id": "gold_5",  "cat": "machines", "diff": "easy", "stat": "goldens",       "target": 5,  "name": "More Gold",         "desc": "Сделать 5 Golden петов",         "rew": {"gems": 400}},
    {"id": "gld_25",  "cat": "machines", "diff": "med",  "stat": "goldens",       "target": 25, "name": "Gold Addict",       "desc": "Сделать 25 Golden петов",        "rew": {"gems": 1_200}},
    {"id": "gld_13",  "cat": "machines", "diff": "easy", "stat": "gold_13",       "target": 1,  "name": "Lucky",             "desc": "Golden с 13% шансом (1 пет)",    "rew": {"gems": 500, "boost": ("super_lucky", 1)}},
    {"id": "all_in",  "cat": "machines", "diff": "hard", "stat": "gold_leg_13",   "target": 1,  "name": "Going All In",      "desc": "Legendary Golden с 13% шансом",  "rew": {"inv_slots": 20}},
    {"id": "unlk_1",  "cat": "machines", "diff": "easy", "stat": "machine_fails", "target": 5,  "name": "Unlucky",           "desc": "5 неудач в Golden/Rainbow",      "rew": {"gems": 400}},
    {"id": "unlk_2",  "cat": "machines", "diff": "med",  "stat": "machine_fails", "target": 25, "name": "Very Unlucky",      "desc": "25 неудач в Golden/Rainbow",     "rew": {"gems": 2_200}},
    {"id": "rb_1",    "cat": "machines", "diff": "med",  "stat": "rainbows",      "target": 1,  "name": "Taste the Rainbow", "desc": "Сделать 1 Rainbow пета",         "rew": {"gems": 800}},
    {"id": "rb_10",   "cat": "machines", "diff": "hard", "stat": "rainbows",      "target": 10, "name": "Rainbow Pro",       "desc": "Сделать 10 Rainbow петов",       "rew": {"gems": 5_500, "boost": ("ultra_lucky", 1)}},
    {"id": "rflush",  "cat": "machines", "diff": "hard", "stat": "rb_leg_13",     "target": 1,  "name": "Royal Flush",       "desc": "Legendary Rainbow с 13% шансом", "rew": {"inv_slots": 20}},
    {"id": "fus_1",   "cat": "machines", "diff": "easy", "stat": "fuses",         "target": 1,  "name": "Mad Scientist",     "desc": "Слить петов в Fusing 1 раз",     "rew": {"gems": 150}},
    {"id": "fus_15",  "cat": "machines", "diff": "med",  "stat": "fuses",         "target": 15, "name": "Frankenstein",      "desc": "Использовать Fusing 15 раз",     "rew": {"gems": 1_800}},
    {"id": "chosen",  "cat": "machines", "diff": "hard", "stat": "fuse_leg",      "target": 1,  "name": "The Chosen One",    "desc": "Получить Legendary из Fusing",   "rew": {"inv_slots": 10}},

    # --- 🔮 УЛУЧШЕНИЯ И ЧАРЫ (7) ---
    {"id": "upg_3",   "cat": "progress", "diff": "easy", "stat": "upgrades_bought", "target": 3,  "name": "Self Improvement", "desc": "Купить 3 улучшения (Forest)",   "rew": {"gems": 300}},
    {"id": "upg_5",   "cat": "progress", "diff": "easy", "stat": "upgrades_bought", "target": 5,  "name": "Big Gains",        "desc": "Купить 5 улучшений (Forest)",   "rew": {"gems": 1_000}},
    {"id": "upg_10",  "cat": "progress", "diff": "med",  "stat": "upgrades_bought", "target": 10, "name": "Perfection",       "desc": "Купить 10 улучшений (Forest)",  "rew": {"gems": 2_500, "boost": ("triple_damage", 1)}},
    {"id": "enc_1",   "cat": "progress", "diff": "easy", "stat": "enchants",        "target": 1,  "name": "Wizard",           "desc": "Зачаровать пета 1 раз",         "rew": {"gems": 500}},
    {"id": "ench_10", "cat": "progress", "diff": "med",  "stat": "enchants",        "target": 15, "name": "Enchanter",        "desc": "Зачаровать петов 15 раз",       "rew": {"gems": 4_500}},
    {"id": "bmagic",  "cat": "progress", "diff": "hard", "stat": "ench_unique",     "target": 1,  "name": "Black Magic",      "desc": "Выбить Unique-чару в крутке",   "rew": {"gems": 9_000, "boost": ("ultra_lucky", 1)}},
    {"id": "plz_1",   "cat": "progress", "diff": "easy", "stat": "plaza_deals",     "target": 3,  "name": "Merchant Soul",    "desc": "Совершить 3 сделки на Плазе",   "rew": {"gems": 2_500}},

    # --- 🌍 МИРЫ И ОСОБЫЕ (8) ---
    {"id": "w_exp",   "cat": "worlds", "diff": "easy",   "stat": "spawn_biomes",   "target": 5, "name": "Explorer",          "desc": "Открыть 5 биомов Spawn",       "rew": {"coins": 40_000}},
    {"id": "w_spwn",  "cat": "worlds", "diff": "med",    "stat": "spawn_biomes",   "target": 9, "name": "Spawn Master",      "desc": "Открыть все 9 биомов Spawn",   "rew": {"coins": 4_000_000}},
    {"id": "w_gate",  "cat": "worlds", "diff": "hard",   "stat": "dominus_gate",   "target": 1, "name": "The Forsaken Gate", "desc": "Открыть Dominus Gate",         "rew": {"gems": 15_000, "boost": ("ultra_lucky", 2)}},
    {"id": "fant_1",  "cat": "worlds", "diff": "hard",   "stat": "fantasy",        "target": 1, "name": "Fantasy World!",    "desc": "Открыть Fantasy World",        "rew": {"pet": "ach_dragon", "fcoins": 40_000}},
    {"id": "w_fant",  "cat": "worlds", "diff": "hard",   "stat": "fantasy_biomes", "target": 5, "name": "Island Hopper",     "desc": "Открыть 5 островов Fantasy",   "rew": {"fcoins": 2_000_000, "inv_slots": 15}},
    {"id": "w_hgate", "cat": "worlds", "diff": "hard",   "stat": "heaven_gate",    "target": 1, "name": "Stairway to Heaven","desc": "Открыть Heaven Gate",          "rew": {"fcoins": 12_000_000, "boost": ("ultra_lucky", 2)}},
    {"id": "w_fant7", "cat": "worlds", "diff": "insane", "stat": "fantasy_biomes", "target": 7, "name": "Fantasy Master",    "desc": "Открыть все 7 островов Fantasy","rew": {"gems": 25_000, "inv_slots": 20}},
    {"id": "huge_1",  "cat": "worlds", "diff": "insane", "stat": "huges",          "target": 1, "name": "Huge Hunter",       "desc": "Выбить 1 Huge Cat",            "rew": {"gems": 45_000, "equip_slots": 1}},
]

ACH_MAP: Dict[str, Dict[str, Any]] = {a["id"]: a for a in ACHIEVEMENTS}


def fmt_ach_reward(ach: Dict[str, Any]) -> str:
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


INITIAL_UPDATE_LOGS: List[Tuple[str, str, str]] = [
    (
        "v1.0",
        "Релиз: Spawn & Fantasy I-II",
        "• Два мира: Spawn World (9 биомов + Dominus Gate) и Fantasy World (5 островов до Haunted Island).\n"
        "• 22 яйца + Golden (x9), живой пересчёт шансов, ?? для Mythical/Huge, Auto-Delete и фоновый Auto Hatch.\n"
        "• Машины: Golden (3x), Rainbow (7x), Fusing, Upgrades и Enchanting Circle.\n"
        "• Exclusive Shop (3 волны) и 11 геймпассов за Stars и Diamonds.\n"
        "• Фарм, босс-сундуки, Серверный Босс, 50 достижений, квесты, топы и P2P-трейд.",
    ),
    (
        "v1.1",
        "Fantasy III (Hell & Heaven), Trading Plaza + RAP, Fusing 2.0 и Ребаланс",
        "• Завершён Fantasy World: открыты Hell Island (Hell Chest, мифик Empyrean Dragon), Heaven Gate (500K 💎) и Heaven Island (Giant Heaven Chest, мифик Angelus).\n"
        "• Открыта Trading Plaza (/plaza): стенды игроков за Diamonds (комиссия 3%) и расчёт RAP по 20 последним сделкам.\n"
        "• Traveling Merchant (/merchant): заходит раз в час на 10 мин со скидками на редких петов и бусты.\n"
        "• Free Gifts (/gifts): 6 ежедневных подарков по таймерам (от 5 мин до 3 ч) с шансом на Huge Cat.\n"
        "• Волна 4 Exclusive Shop (Heaven): Gargoyle Dragon, Valkyrie и Wyvern of Hades.\n"
        "• Реворк Fusing 2.0 (ручная корзина 3-12 петов, фикс багоюза) и глубокий ребаланс фарма, гемов и цен геймпассов.",
    ),
]


def fmt_egg_chance(pet_id: str, ch: float) -> str:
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
    rar = PETS.get(pet_id, {}).get("rar", "basic")
    if rar == "huge":
        return "???"
    return fmt_num(real_power)


def parse_pet_enchants(raw: Any) -> List[str]:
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
