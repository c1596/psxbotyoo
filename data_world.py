"""Игровые данные PSX Bot v1.2 — Хардкор-ребаланс 2.0 + Tech World Часть 1 (Space & Steampunk)."""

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

# 4 каноничных тира: Normal (1x), Golden (3x), Rainbow (7x), Dark Matter (20x)
TIERS: Dict[str, Dict[str, Any]] = {
    "normal":      {"name": "Обычный",     "ico": "",   "mult": 1.0},
    "golden":      {"name": "Golden",      "ico": "🌟", "mult": 3.0},
    "rainbow":     {"name": "Rainbow",     "ico": "🌈", "mult": 7.0},
    "dark_matter": {"name": "Dark Matter", "ico": "🟣", "mult": 20.0},
}

MACHINE_ODDS: Dict[int, int] = {1: 13, 2: 29, 3: 47, 4: 63, 5: 88, 6: 100}
GOLDEN_MACHINE_COSTS: Dict[int, int] = {1: 250, 2: 400, 3: 600, 4: 800, 5: 1000, 6: 1250}
RAINBOW_MACHINE_COSTS: Dict[int, int] = {1: 400, 2: 700, 3: 1050, 4: 1400, 5: 1750, 6: 2250}

# Dark Matter Machine (100% шанс, таймер зависит от кол-ва Rainbow копий 1..6; адаптировано под TG)
DM_MACHINE_TIMES: Dict[int, int] = {
    1: 24 * 3600,   # 24 часа
    2: 16 * 3600,   # 16 часов
    3: 10 * 3600,   # 10 часов
    4:  5 * 3600,   # 5 часов
    5:  2 * 3600,   # 2 часа
    6:      1800,   # 30 минут
}
DM_MACHINE_COSTS: Dict[int, int] = {
    1: 15_000,
    2: 18_000,
    3: 22_000,
    4: 28_000,
    5: 35_000,
    6: 45_000,
}

# Цены Fusing Machine 2.0 (подкручены под ребаланс)
FUSING_COST_SPAWN = 2_500
FUSING_COST_FANTASY = 35_000
FUSING_COST_TECH = 85_000
FUSING_COST_GEMS = FUSING_COST_SPAWN

DOMINUS_GATE_COST_GEMS = 100_000
HEAVEN_GATE_COST_GEMS = 500_000
FANTASY_CANNON_COST_COINS = 1_200_000_000
TECH_ENTRY_COST_FCOINS = 3_500_000_000
ENCHANT_ROLL_COST_GEMS = 10_000

# 13 каноничных Геймпассов (+ Magic Eggs и Super Magnet из эпохи Tech World!)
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
    "super_magnet": {
        "name": "Super Magnet", "ico": "🧲", "stars": 120, "gems": 950_000, "req": None,
        "desc": "Автосбор всех Лутбэгов в фарме +15% к их дропу!",
    },
    "vip": {
        "name": "VIP", "ico": "👑", "stars": 150, "gems": 1_000_000, "req": None,
        "desc": "VIP сундук (4ч), тег [VIP], +20% 💎 и 8 слотов Dark Matter Machine",
    },
    "lucky": {
        "name": "Lucky", "ico": "🍀", "stars": 150, "gems": 1_200_000, "req": None,
        "desc": "+0.75 (x1.75) к удаче в яйцах, складывается с бустами",
    },
    "triple_eggs": {
        "name": "Triple Eggs", "ico": "🥚", "stars": 250, "gems": 1_800_000, "req": None,
        "desc": "Открытие x3 яиц за раз (вручную и в Auto Hatch)",
    },
    "magic_eggs": {
        "name": "Magic Eggs", "ico": "✨", "stars": 300, "gems": 2_800_000, "req": None,
        "desc": "Шанс сразу вылупить 🌟 Golden (8%) или 🌈 Rainbow (1.5%) из обычных яиц!",
    },
    "equip_15": {
        "name": "15 Pets Equipped", "ico": "🔥", "stars": 500, "gems": 4_500_000, "req": "equip_8",
        "desc": "+7 слотов команды (нужен 8 Pets Equipped)",
    },
}

# Exclusive Shop 2021 (Волны 1-5: Release..Tech Space!)
EXCLUSIVE_SHOP: Dict[str, Dict[str, Any]] = {
    "ex_doge": {
        "name": "Doge", "ico": "🐕", "wave": "Release (U0)", "stars": 100, "gems": 280_000,
        "req_flag": "biome:mine", "req_lbl": "Mine", "enchants": "teamwork", "desc": "800 dmg | Teamwork",
    },
    "ex_chest_mimic": {
        "name": "Chest Mimic", "ico": "📦", "wave": "Release (U0)", "stars": 150, "gems": 450_000,
        "req_flag": "biome:mine", "req_lbl": "Mine", "enchants": "chest_3", "desc": "4K dmg | Chest Breaker III",
    },
    "ex_dominus_astra": {
        "name": "Dominus Astra", "ico": "🌌", "wave": "Release (U0)", "stars": 450, "gems": 1_400_000,
        "req_flag": "biome:volcano", "req_lbl": "Volcano", "enchants": "coins_5", "desc": "17.5K dmg | Coins V",
    },
    "ex_blobfish": {
        "name": "Blobfish", "ico": "🐡", "wave": "Fantasy (U1)", "stars": 100, "gems": 400_000,
        "req_flag": "fantasy", "req_lbl": "Fantasy World", "enchants": "charm", "desc": "32.5K dmg | Charm",
    },
    "ex_electric_slime": {
        "name": "Electric Slime", "ico": "⚡", "wave": "Fantasy (U1)", "stars": 180, "gems": 750_000,
        "req_flag": "fantasy", "req_lbl": "Fantasy World", "enchants": "glittering,chest_3", "desc": "75K dmg | Glittering, Chest Breaker III",
    },
    "ex_galaxy_dragon": {
        "name": "Galaxy Dragon", "ico": "🐉", "wave": "Fantasy (U1)", "stars": 420, "gems": 1_800_000,
        "req_flag": "fantasy", "req_lbl": "Fantasy World", "enchants": "magnet,fcoins_5", "desc": "275K dmg | Magnet, Fantasy Coins V",
    },
    "ex_guest_noob": {
        "name": "Guest Noob", "ico": "🧱", "wave": "Fantasy II (U2)", "stars": 110, "gems": 550_000,
        "req_flag": "biome:haunted", "req_lbl": "Haunted Island", "enchants": "charm,str_2", "desc": "65K dmg | Charm, Strength II",
    },
    "ex_mushroom_king": {
        "name": "Mushroom King", "ico": "🍄", "wave": "Fantasy II (U2)", "stars": 200, "gems": 1_050_000,
        "req_flag": "biome:haunted", "req_lbl": "Haunted Island", "enchants": "glittering,chest_3", "desc": "275K dmg | Glittering, Chest Breaker III",
    },
    "ex_storm_wolf": {
        "name": "Storm Wolf", "ico": "🐺", "wave": "Fantasy II (U2)", "stars": 500, "gems": 2_600_000,
        "req_flag": "biome:haunted", "req_lbl": "Haunted Island", "enchants": "royalty,magnet,charm", "desc": "1.5M dmg | Royalty, Magnet, Charm",
    },
    "ex_gargoyle": {
        "name": "Gargoyle Dragon", "ico": "🦇", "wave": "Heaven (U3)", "stars": 260, "gems": 1_600_000,
        "req_flag": "heaven_gate", "req_lbl": "Heaven Gate", "enchants": "glittering,teamwork", "desc": "2.8M dmg | Glittering, Teamwork",
    },
    "ex_valkyrie": {
        "name": "Valkyrie", "ico": "⚔️", "wave": "Heaven (U3)", "stars": 350, "gems": 2_200_000,
        "req_flag": "heaven_gate", "req_lbl": "Heaven Gate", "enchants": "royalty,chest_3", "desc": "4.2M dmg | Royalty, Chest Breaker III",
    },
    "ex_wyvern": {
        "name": "Wyvern of Hades", "ico": "🔥", "wave": "Heaven (U3)", "stars": 550, "gems": 3_500_000,
        "req_flag": "heaven_gate", "req_lbl": "Heaven Gate", "enchants": "royalty,super_teamwork,magnet", "desc": "6.5M dmg | Royalty, Super Teamwork, Magnet",
    },
    # Волна 5: Tech World (Space & Steampunk)
    "ex_nebula_dragon": {
        "name": "Nebula Dragon", "ico": "🛸", "wave": "Tech (U6)", "stars": 420, "gems": 4_200_000,
        "req_flag": "tech", "req_lbl": "Tech World", "enchants": "royalty,tcoins_5", "desc": "55M dmg | Royalty, Tech Coins V",
    },
    "ex_astro_cat": {
        "name": "Astro Cat", "ico": "👩‍🚀", "wave": "Tech (U6)", "stars": 600, "gems": 6_500_000,
        "req_flag": "biome:steampunk", "req_lbl": "Steampunk", "enchants": "royalty,super_teamwork,tcoins_5", "desc": "140M dmg | Royalty, Super Teamwork, Tech Coins V",
    },
}

# Энчанты (+ Tech Coins III и Tech Coins V для отдельной фарм-команды Tech World!)
ENCHANTS: Dict[str, Dict[str, Any]] = {
    "coins_3":        {"name": "Coins III",         "ico": "💰", "w": 13.0, "unique": False, "rollable": True,  "coins_pct": 40,  "desc": "+40% Coins"},
    "coins_5":        {"name": "Coins V",           "ico": "💰", "w": 5.5,  "unique": False, "rollable": True,  "coins_pct": 80,  "desc": "+80% Coins"},
    "fcoins_3":       {"name": "Fantasy Coins III", "ico": "🌟", "w": 12.0, "unique": False, "rollable": True,  "fcoins_pct": 40, "desc": "+40% Fantasy Coins"},
    "fcoins_5":       {"name": "Fantasy Coins V",   "ico": "🌟", "w": 5.0,  "unique": False, "rollable": True,  "fcoins_pct": 80, "desc": "+80% Fantasy Coins"},
    "tcoins_3":       {"name": "Tech Coins III",    "ico": "⚙️", "w": 11.0, "unique": False, "rollable": True,  "tcoins_pct": 40, "desc": "+40% Tech Coins"},
    "tcoins_5":       {"name": "Tech Coins V",      "ico": "⚙️", "w": 4.8,  "unique": False, "rollable": True,  "tcoins_pct": 80, "desc": "+80% Tech Coins"},
    "gems_3":         {"name": "Diamonds III",      "ico": "💎", "w": 11.0, "unique": False, "rollable": True,  "gems_pct": 25,   "desc": "+25% Diamonds"},
    "gems_5":         {"name": "Diamonds V",        "ico": "💎", "w": 4.5,  "unique": False, "rollable": True,  "gems_pct": 50,   "desc": "+50% Diamonds"},
    "str_2":          {"name": "Strength II",       "ico": "⚔️", "w": 0.0,  "unique": False, "rollable": False, "dmg_pct": 25,    "desc": "+25% сила пета"},
    "str_3":          {"name": "Strength III",      "ico": "⚔️", "w": 11.0, "unique": False, "rollable": True,  "dmg_pct": 45,    "desc": "+45% сила пета"},
    "str_5":          {"name": "Strength V",        "ico": "⚔️", "w": 4.8,  "unique": False, "rollable": True,  "dmg_pct": 85,    "desc": "+85% сила пета"},
    "chest_3":        {"name": "Chest Breaker III", "ico": "💥", "w": 5.5,  "unique": False, "rollable": True,  "chest_pct": 65,  "desc": "+65% урон по босс-сундукам"},
    "teamwork":       {"name": "Teamwork",          "ico": "🤝", "w": 4.5,  "unique": False, "rollable": True,  "team_pct": 12,   "desc": "+12% урон команде"},
    "charm":          {"name": "Charm",             "ico": "🍀", "w": 3.0,  "unique": False, "rollable": True,  "dmg_pct": 10, "coins_pct": 10, "fcoins_pct": 10, "tcoins_pct": 10, "gems_pct": 10, "desc": "+10% урон и все валюты"},
    "super_teamwork": {"name": "Super Teamwork",    "ico": "🔥", "w": 1.8,  "unique": True,  "rollable": True,  "team_pct": 25,   "desc": "[UNIQUE] +25% урон команде (кап +120%)"},
    "glittering":     {"name": "Glittering",        "ico": "✨", "w": 1.6,  "unique": True,  "rollable": True,  "gems_pct": 35, "glitter": True, "desc": "[UNIQUE] +35% гемов и бонус с ударов"},
    "magnet":         {"name": "Magnet",            "ico": "🧲", "w": 1.4,  "unique": True,  "rollable": True,  "coins_pct": 20, "fcoins_pct": 20, "tcoins_pct": 20, "gems_pct": 20, "desc": "[UNIQUE] +20% ко всем валютам"},
    "royalty":        {"name": "Royalty",           "ico": "👑", "w": 1.0,  "unique": True,  "rollable": True,  "dmg_pct": 85, "gems_pct": 60, "desc": "[UNIQUE] +85% сила и +60% Diamonds"},
    "best_friend":    {"name": "Best Friend",       "ico": "💛", "w": 0.0,  "unique": True,  "rollable": False, "desc": "Сила = 100% среднего топ-4 стат-петов инвентаря"},
}

# 20 биомов: 9 Spawn + 7 Fantasy + 4 Tech World (Часть 1).
# Хардкор-ребаланс 2.0: переход между зонами после Beach требует ~35-55 сломов, а не 1-2 сейфа!
BIOMES: List[Dict[str, Any]] = [
    # --- МИР 1: SPAWN WORLD (💰 Coins) ---
    {
        "id": "town", "world": "spawn", "cur": "coins", "name": "Town", "ico": "🏡", "cost": 0,
        "facility": "Shop, Golden, Bank, Ranks",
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
            {"name": "Лесные монеты", "hp": 220,   "rew": 160,   "gems": 2},
            {"name": "Лесной ящик",   "hp": 980,   "rew": 700,   "gems": 6},
            {"name": "Лесной сейф",   "hp": 4_200, "rew": 2_600, "gems": 14},
        ],
    },
    {
        "id": "beach", "world": "spawn", "cur": "coins", "name": "Beach", "ico": "🏖", "cost": 75_000,
        "facility": "Fusing Machine 2.0",
        "targets": [
            {"name": "Ракушки",      "hp": 1_850,  "rew": 800,    "gems": 5},
            {"name": "Пляжный ящик", "hp": 8_600,  "rew": 3_500,  "gems": 14},
            {"name": "Пляжный сейф", "hp": 38_000, "rew": 12_000, "gems": 32},
        ],
    },
    {
        "id": "mine", "world": "spawn", "cur": "coins", "name": "Mine", "ico": "⛏", "cost": 400_000,
        "facility": "Rainbow Machine",
        "targets": [
            {"name": "Самородки",     "hp": 10_500,  "rew": 2_800,  "gems": 12},
            {"name": "Вагонетка",     "hp": 48_000,  "rew": 12_500, "gems": 28},
            {"name": "Кристал. сейф", "hp": 210_000, "rew": 42_000, "gems": 65},
        ],
    },
    {
        "id": "winter", "world": "spawn", "cur": "coins", "name": "Winter", "ico": "❄️", "cost": 1_500_000,
        "facility": "Snow и Ice Eggs",
        "targets": [
            {"name": "Снежные монеты", "hp": 45_000,  "rew": 11_500,  "gems": 24},
            {"name": "Зимний ящик",    "hp": 210_000, "rew": 52_000,  "gems": 58},
            {"name": "Зимний сейф",    "hp": 920_000, "rew": 175_000, "gems": 130},
        ],
    },
    {
        "id": "glacier", "world": "spawn", "cur": "coins", "name": "Glacier", "ico": "🧊", "cost": 6_500_000,
        "facility": "Пушка в Tech World",
        "targets": [
            {"name": "Льдинки",      "hp": 150_000,   "rew": 42_000,  "gems": 48},
            {"name": "Ледяной ящик", "hp": 720_000,   "rew": 190_000, "gems": 110},
            {"name": "Ледяной сейф", "hp": 3_100_000, "rew": 640_000, "gems": 250},
        ],
    },
    {
        "id": "desert", "world": "spawn", "cur": "coins", "name": "Desert", "ico": "🏜", "cost": 25_000_000,
        "facility": "Cactus и Spiked Eggs",
        "targets": [
            {"name": "Песчаные монеты", "hp": 420_000,   "rew": 155_000,   "gems": 85},
            {"name": "Ящик Фараона",    "hp": 1_950_000, "rew": 700_000,   "gems": 195},
            {"name": "Сейф Пирамиды",   "hp": 8_500_000, "rew": 2_400_000, "gems": 440},
        ],
    },
    {
        "id": "volcano", "world": "spawn", "cur": "coins", "name": "Volcano", "ico": "🌋", "cost": 95_000_000,
        "facility": "Magma Chest (420M HP, КД 5м)",
        "boss_chest": {"key": "magma", "name": "Magma Chest", "hp": 420_000_000, "rew": 45_000_000, "gems": 1_800},
        "targets": [
            {"name": "Лавовые монеты", "hp": 1_200_000,  "rew": 620_000,   "gems": 150},
            {"name": "Обсидиан. ящик", "hp": 5_600_000,  "rew": 2_800_000, "gems": 340},
            {"name": "Сейф Вулкана",   "hp": 24_000_000, "rew": 9_500_000, "gems": 740},
        ],
    },
    {
        "id": "cave", "world": "spawn", "cur": "coins", "name": "Cave", "ico": "🕳", "cost": 400_000_000,
        "facility": "Портал в Fantasy World",
        "targets": [
            {"name": "Пещерные монеты", "hp": 3_200_000,  "rew": 2_200_000,  "gems": 250},
            {"name": "Древний ящик",    "hp": 15_000_000, "rew": 10_000_000, "gems": 550},
            {"name": "Древний сейф",    "hp": 65_000_000, "rew": 34_000_000, "gems": 1_150},
        ],
    },
    # --- МИР 2: ✨ FANTASY WORLD (🌟 Fantasy Coins) ---
    {
        "id": "enchanted", "world": "fantasy", "cur": "fantasy_coins", "name": "Enchanted Forest", "ico": "✨", "cost": 0,
        "facility": "Enchanting Circle (10K 💎)",
        "targets": [
            {"name": "Волшебные монеты", "hp": 8_500_000,   "rew": 650,    "gems": 420},
            {"name": "Сундук Леса",      "hp": 40_000_000,  "rew": 3_000,  "gems": 840},
            {"name": "Сейф Фей",         "hp": 170_000_000, "rew": 10_000, "gems": 1_550},
        ],
    },
    {
        "id": "ancient", "world": "fantasy", "cur": "fantasy_coins", "name": "Ancient Island", "ico": "🏛", "cost": 250_000,
        "facility": "Ancient Chest (5.5B HP, КД 10м)",
        "boss_chest": {"key": "ancient", "name": "Ancient Chest", "hp": 5_500_000_000, "rew": 160_000, "gems": 3_200},
        "targets": [
            {"name": "Древние монеты",  "hp": 28_000_000,  "rew": 3_400,  "gems": 600},
            {"name": "Реликтовый ящик", "hp": 130_000_000, "rew": 15_500, "gems": 1_200},
            {"name": "Сейф Руин",       "hp": 560_000_000, "rew": 52_000, "gems": 2_150},
        ],
    },
    {
        "id": "samurai", "world": "fantasy", "cur": "fantasy_coins", "name": "Samurai Island", "ico": "⛩", "cost": 1_600_000,
        "facility": "Samurai Egg",
        "targets": [
            {"name": "Монеты Самурая", "hp": 95_000_000,    "rew": 18_000,  "gems": 820},
            {"name": "Ящик Катаны",    "hp": 440_000_000,   "rew": 82_000,  "gems": 1_650},
            {"name": "Сейф Сёгуна",    "hp": 1_900_000_000, "rew": 280_000, "gems": 2_900},
        ],
    },
    {
        "id": "candy", "world": "fantasy", "cur": "fantasy_coins", "name": "Candy Island", "ico": "🍬", "cost": 9_500_000,
        "facility": "Rainbow Egg",
        "targets": [
            {"name": "Конфетные монеты", "hp": 320_000_000,   "rew": 95_000,    "gems": 1_050},
            {"name": "Карамельный ящик", "hp": 1_500_000_000, "rew": 430_000,   "gems": 2_100},
            {"name": "Сахарный сейф",    "hp": 6_400_000_000, "rew": 1_450_000, "gems": 3_600},
        ],
    },
    {
        "id": "haunted", "world": "fantasy", "cur": "fantasy_coins", "name": "Haunted Island", "ico": "👻", "cost": 55_000_000,
        "facility": "Haunted Chest (95B HP, КД 10м)",
        "boss_chest": {"key": "haunted", "name": "Haunted Chest", "hp": 95_000_000_000, "rew": 18_000_000, "gems": 5_500},
        "targets": [
            {"name": "Призрачные монеты", "hp": 1_050_000_000,  "rew": 420_000,   "gems": 1_300},
            {"name": "Старый ящик",       "hp": 4_900_000_000,  "rew": 1_900_000, "gems": 2_600},
            {"name": "Проклятый сейф",    "hp": 21_000_000_000, "rew": 6_400_000, "gems": 4_400},
        ],
    },
    {
        "id": "hell", "world": "fantasy", "cur": "fantasy_coins", "name": "Hell Island", "ico": "🔥", "cost": 260_000_000,
        "facility": "Hell Chest (300B HP, КД 15м)",
        "boss_chest": {"key": "hell", "name": "Hell Chest", "hp": 300_000_000_000, "rew": 60_000_000, "gems": 8_000},
        "targets": [
            {"name": "Адские монеты", "hp": 3_400_000_000,  "rew": 1_400_000,  "gems": 1_750},
            {"name": "Огненный ящик", "hp": 16_000_000_000, "rew": 6_500_000,  "gems": 3_500},
            {"name": "Адский сейф",   "hp": 68_000_000_000, "rew": 22_000_000, "gems": 5_800},
        ],
    },
    {
        "id": "heaven", "world": "fantasy", "cur": "fantasy_coins", "name": "Heaven Island", "ico": "☁️", "cost": 950_000_000,
        "facility": "Giant Heaven Chest (1.2T HP, КД 15м)",
        "boss_chest": {"key": "heaven", "name": "Giant Heaven Chest", "hp": 1_200_000_000_000, "rew": 190_000_000, "gems": 12_500},
        "targets": [
            {"name": "Небесные монеты", "hp": 11_000_000_000,  "rew": 4_500_000,  "gems": 2_400},
            {"name": "Облачный ящик",   "hp": 52_000_000_000,  "rew": 20_000_000, "gems": 4_800},
            {"name": "Небесный сейф",   "hp": 220_000_000_000, "rew": 68_000_000, "gems": 8_000},
        ],
    },
    # --- МИР 3: 🤖 TECH WORLD — ЧАСТЬ 1: SPACE & STEAMPUNK (⚙️ Tech Coins) ---
    {
        "id": "tech_entry", "world": "tech", "cur": "tech_coins", "name": "Tech Entry", "ico": "🚀", "cost": 0,
        "facility": "Giant Tech Chest (4T HP, КД 20м)",
        "boss_chest": {"key": "tech", "name": "Giant Tech Chest", "hp": 4_000_000_000_000, "rew": 95_000, "gems": 18_000},
        "targets": [
            {"name": "Энерго-кучка", "hp": 18_000_000_000,  "rew": 850,    "gems": 3_200},
            {"name": "Техно-ящик",   "hp": 85_000_000_000,  "rew": 4_000,  "gems": 6_200},
            {"name": "Кибер-сейф",   "hp": 360_000_000_000, "rew": 14_000, "gems": 10_500},
        ],
    },
    {
        "id": "tech_city", "world": "tech", "cur": "tech_coins", "name": "Tech City", "ico": "🏙", "cost": 450_000,
        "facility": "Titanium Egg",
        "targets": [
            {"name": "Неон-монеты",  "hp": 65_000_000_000,    "rew": 6_500,   "gems": 3_800},
            {"name": "Сервер-ящик",  "hp": 310_000_000_000,   "rew": 30_000,  "gems": 7_400},
            {"name": "Сейф Сити",    "hp": 1_300_000_000_000, "rew": 105_000, "gems": 12_500},
        ],
    },
    {
        "id": "dark_tech", "world": "tech", "cur": "tech_coins", "name": "Dark Tech", "ico": "🟣", "cost": 3_200_000,
        "facility": "🟣 Dark Matter Machine (20x!)",
        "targets": [
            {"name": "Тёмные чипы",   "hp": 220_000_000_000,   "rew": 42_000,  "gems": 4_500},
            {"name": "Плазма-ящик",   "hp": 1_000_000_000_000, "rew": 195_000, "gems": 8_800},
            {"name": "Тёмный сейф",   "hp": 4_200_000_000_000, "rew": 680_000, "gems": 14_500},
        ],
    },
    {
        "id": "steampunk", "world": "tech", "cur": "tech_coins", "name": "Steampunk", "ico": "⚙️", "cost": 22_000_000,
        "facility": "Steampunk Chest (35T HP, КД 20м)",
        "boss_chest": {"key": "steampunk", "name": "Giant Steampunk Chest", "hp": 35_000_000_000_000, "rew": 28_000_000, "gems": 25_000},
        "targets": [
            {"name": "Шестерёнки",     "hp": 750_000_000_000,    "rew": 260_000,   "gems": 5_400},
            {"name": "Паровой ящик",   "hp": 3_500_000_000_000,  "rew": 1_200_000, "gems": 10_500},
            {"name": "Стимпанк-сейф",  "hp": 15_000_000_000_000, "rew": 4_200_000, "gems": 17_500},
        ],
    },
]

BIOME_MAP: Dict[str, Dict[str, Any]] = {b["id"]: b for b in BIOMES}
SPAWN_BIOMES: List[Dict[str, Any]] = [b for b in BIOMES if b["world"] == "spawn"]
FANTASY_BIOMES: List[Dict[str, Any]] = [b for b in BIOMES if b["world"] == "fantasy"]
TECH_BIOMES: List[Dict[str, Any]] = [b for b in BIOMES if b["world"] == "tech"]
SPAWN_ORDER: List[str] = [b["id"] for b in SPAWN_BIOMES]
FANTASY_ORDER: List[str] = [b["id"] for b in FANTASY_BIOMES]
TECH_ORDER: List[str] = [b["id"] for b in TECH_BIOMES]

# Все питомцы: Spawn + Fantasy I-III + Tech World Part 1 (сглаженная кривая 16M -> 195M!)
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
    # Fantasy I-III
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
    "hell_chick":        {"name": "Hell Chick",        "rar": "basic",     "ico": "🐥", "power": 1_900_000},
    "hell_bat":          {"name": "Hell Bat",          "rar": "rare",      "ico": "🦇", "power": 2_600_000},
    "hell_spider":       {"name": "Hell Spider",       "rar": "epic",      "ico": "🕷", "power": 3_500_000},
    "immortuus":         {"name": "Immortuus",         "rar": "legendary", "ico": "💀", "power": 4_500_000},
    "grim_reaper":       {"name": "Grim Reaper",       "rar": "legendary", "ico": "☠️", "power": 5_400_000},
    "empyrean_dragon":   {"name": "Empyrean Dragon",   "rar": "mythical",  "ico": "🔥", "power": 7_200_000},
    "angel_cat":         {"name": "Angel Cat",         "rar": "basic",     "ico": "🐱", "power": 4_200_000},
    "angel_dog":         {"name": "Angel Dog",         "rar": "rare",      "ico": "🐶", "power": 5_600_000},
    "pegasus":           {"name": "Pegasus",           "rar": "epic",      "ico": "🦄", "power": 7_400_000},
    "empyrean_stallion": {"name": "Empyrean Stallion", "rar": "legendary", "ico": "🐴", "power": 9_800_000},
    "angelus":           {"name": "Angelus",           "rar": "mythical",  "ico": "👼", "power": 13_500_000},
    # --- NEW v1.2: TECH WORLD PART 1 (Space & Steampunk — плавная кривая силы!) ---
    # Metal Egg
    "cyborg_cat":        {"name": "Cyborg Cat",        "rar": "basic",     "ico": "🤖", "power": 16_000_000},
    "cyborg_dog":        {"name": "Cyborg Dog",        "rar": "rare",      "ico": "🦾", "power": 21_000_000},
    "cyborg_bunny":      {"name": "Cyborg Bunny",      "rar": "epic",      "ico": "🐰", "power": 27_000_000},
    "cyborg_dragon":     {"name": "Cyborg Dragon",     "rar": "legendary", "ico": "🐉", "power": 35_000_000},
    # Tech Egg
    "meebo_ship":        {"name": "Meebo Spaceship",   "rar": "basic",     "ico": "🛸", "power": 22_000_000},
    "techno_cat":        {"name": "Techno Cat",        "rar": "rare",      "ico": "🐱", "power": 29_000_000},
    "robort":            {"name": "Robort",            "rar": "epic",      "ico": "🤖", "power": 38_000_000},
    "cyber_fox":         {"name": "Cyber Fox",         "rar": "legendary", "ico": "🦊", "power": 48_000_000},
    "a36":               {"name": "A-36",              "rar": "mythical",  "ico": "🛰", "power": 62_000_000},
    # Titanium Egg (Tech City)
    "metal_cat":         {"name": "Metal Cat",         "rar": "basic",     "ico": "🐱", "power": 36_000_000},
    "metal_dog":         {"name": "Metal Dog",         "rar": "rare",      "ico": "🐶", "power": 47_000_000},
    "titanium_bull":     {"name": "Titanium Bull",     "rar": "epic",      "ico": "🐂", "power": 60_000_000},
    "steel_griffin":     {"name": "Steel Griffin",     "rar": "legendary", "ico": "🦅", "power": 78_000_000},
    "m2_prototype":      {"name": "M-2 PROTOTYPE",     "rar": "mythical",  "ico": "⚡", "power": 102_000_000},
    # Dark Tech Egg (Dark Tech)
    "dark_fox":          {"name": "Dark Tech Fox",     "rar": "basic",     "ico": "🦊", "power": 62_000_000},
    "cyber_wolf":        {"name": "Cyber Wolf",        "rar": "rare",      "ico": "🐺", "power": 80_000_000},
    "plasma_hound":      {"name": "Plasma Hound",      "rar": "epic",      "ico": "🟣", "power": 104_000_000},
    "plasma_dragon":     {"name": "Plasma Dragon",     "rar": "legendary", "ico": "🐉", "power": 132_000_000},
    "m6_prototype":      {"name": "M-6 PROTOTYPE",     "rar": "mythical",  "ico": "🔮", "power": 170_000_000},
    # Steampunk & Mechanical Eggs (Steampunk)
    "steampunk_cat":     {"name": "Steampunk Cat",     "rar": "basic",     "ico": "🐱", "power": 98_000_000},
    "steampunk_dog":     {"name": "Steampunk Dog",     "rar": "rare",      "ico": "🐶", "power": 128_000_000},
    "clockwork_croc":    {"name": "Clockwork Croc",    "rar": "epic",      "ico": "🐊", "power": 165_000_000},
    "steampunk_octo":    {"name": "Steampunk Octopus", "rar": "legendary", "ico": "🐙", "power": 210_000_000},
    "gear_spider":       {"name": "Gear Spider",       "rar": "epic",      "ico": "🕷", "power": 185_000_000},
    "dom_cyborg":        {"name": "Dominus Cyborg",    "rar": "legendary", "ico": "⚙️", "power": 245_000_000},
    "blimp_dragon":      {"name": "Blimp Dragon",      "rar": "mythical",  "ico": "🎈", "power": 320_000_000},
    # Exclusive Shop (Волны 1-5) + Наградные эксклюзивы
    "ach_dragon":        {"name": "Achievement Dragon","rar": "exclusive", "ico": "🏅", "power": 25_000},
    "ref_cat":           {"name": "Referral Cat",      "rar": "exclusive", "ico": "🤝", "power": 120_000},
    "streak_fox":        {"name": "Streak Fox",        "rar": "exclusive", "ico": "🔥", "power": 350_000},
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
    "ex_nebula_dragon":  {"name": "Nebula Dragon",     "rar": "exclusive", "ico": "🛸", "power": 55_000_000},
    "ex_astro_cat":      {"name": "Astro Cat",         "rar": "exclusive", "ico": "👩‍🚀", "power": 140_000_000},
    # OG Huge Cat + ивентовые Huge (падают ТОЛЬКО при активном ивенте из Админки)
    "huge_cat":          {"name": "Huge Cat",          "rar": "huge",      "ico": "🐱", "power": 100, "fixed_enchants": "best_friend,str_5"},
    "huge_hell_rock":    {"name": "Huge Hell Rock",    "rar": "huge",      "ico": "🌋", "power": 100, "fixed_enchants": "best_friend,str_5"},
    "huge_pegasus":      {"name": "Huge Pegasus",      "rar": "huge",      "ico": "🦄", "power": 100, "fixed_enchants": "best_friend,str_5"},
    "huge_pumpkin_cat":  {"name": "Huge Pumpkin Cat",  "rar": "huge",      "ico": "🎃", "power": 100, "fixed_enchants": "best_friend,str_5"},
    "huge_festive_cat":  {"name": "Huge Festive Cat",  "rar": "huge",      "ico": "🎅", "power": 100, "fixed_enchants": "best_friend,str_5"},
    "huge_cyber_cat":    {"name": "Huge Cyber Cat",    "rar": "huge",      "ico": "🤖", "power": 100, "fixed_enchants": "best_friend,str_5"},
}

ALL_HUGE_IDS: Tuple[str, ...] = ("huge_cat",)
EVENT_HUGE_IDS: Tuple[str, ...] = (
    "huge_cat", "huge_hell_rock", "huge_pegasus",
    "huge_pumpkin_cat", "huge_festive_cat", "huge_cyber_cat",
)

# 30 яиц (17 Spawn + 7 Fantasy + 6 Tech World Part 1)
EGGS: List[Dict[str, Any]] = [
    {"id": "cracked",        "world": "spawn",   "cur": "coins",         "name": "Cracked Egg",    "ico": "🥚", "biome": "town",       "cost": 300,           "drops": [("cat", 50.0), ("dog", 35.0), ("bunny", 14.9985), ("huge_cat", 0.0015)]},
    {"id": "spotted",        "world": "spawn",   "cur": "coins",         "name": "Spotted Egg",    "ico": "🐣", "biome": "town",       "cost": 1_000,         "drops": [("bunny", 45.0), ("chick", 32.0), ("dalmatian", 18.0), ("corgi", 4.9985), ("huge_cat", 0.0015)]},
    {"id": "wood",           "world": "spawn",   "cur": "coins",         "name": "Wood Egg",       "ico": "🪵", "biome": "forest",     "cost": 5_000,         "drops": [("squirrel", 48.0), ("piggy", 34.0), ("deer", 14.0), ("fox", 4.0)]},
    {"id": "grass",          "world": "spawn",   "cur": "coins",         "name": "Grass Egg",      "ico": "🌿", "biome": "forest",     "cost": 15_000,        "drops": [("deer", 45.0), ("raccoon", 33.0), ("owl", 17.5), ("bear", 4.5)]},
    {"id": "beachball",      "world": "spawn",   "cur": "coins",         "name": "Beachball Egg",  "ico": "🏖", "biome": "beach",      "cost": 50_000,        "drops": [("crab", 50.0), ("turtle", 34.0), ("ducky", 16.0)]},
    {"id": "coconut",        "world": "spawn",   "cur": "coins",         "name": "Coconut Egg",    "ico": "🥥", "biome": "beach",      "cost": 150_000,       "drops": [("turtle", 44.0), ("shark", 34.0), ("monkey", 17.5), ("parrot", 4.5)]},
    {"id": "rock",           "world": "spawn",   "cur": "coins",         "name": "Rock Egg",       "ico": "🪨", "biome": "mine",       "cost": 350_000,       "drops": [("bat", 50.0), ("mole", 34.0), ("golem", 16.0)]},
    {"id": "geode",          "world": "spawn",   "cur": "coins",         "name": "Geode Egg",      "ico": "💎", "biome": "mine",       "cost": 900_000,       "drops": [("golem", 43.0), ("geode_cat", 35.0), ("crystal_fox", 17.5), ("amethyst_dragon", 4.5)]},
    {"id": "snow",           "world": "spawn",   "cur": "coins",         "name": "Snow Egg",       "ico": "⛄", "biome": "winter",     "cost": 2_200_000,     "drops": [("penguin", 50.0), ("snow_cat", 34.0), ("polar_bear", 16.0)]},
    {"id": "ice",            "world": "spawn",   "cur": "coins",         "name": "Ice Egg",        "ico": "❄️", "biome": "winter",     "cost": 5_000_000,     "drops": [("polar_bear", 44.0), ("arctic_fox", 34.0), ("husky", 17.5), ("ice_griffin", 4.5)]},
    {"id": "icicle",         "world": "spawn",   "cur": "coins",         "name": "Icicle Egg",     "ico": "🧊", "biome": "glacier",    "cost": 11_000_000,    "drops": [("walrus", 50.0), ("icicle_dog", 34.0), ("frost_wolf", 16.0)]},
    {"id": "yeti",           "world": "spawn",   "cur": "coins",         "name": "Yeti Egg",       "ico": "🏔", "biome": "glacier",    "cost": 24_000_000,    "drops": [("frost_wolf", 44.0), ("snow_leopard", 34.0), ("yeti", 17.5), ("glacier_dragon", 4.5)]},
    {"id": "cactus",         "world": "spawn",   "cur": "coins",         "name": "Cactus Egg",     "ico": "🌵", "biome": "desert",     "cost": 45_000_000,    "drops": [("camel", 50.0), ("scorpion", 34.0), ("desert_cat", 16.0)]},
    {"id": "spiked",         "world": "spawn",   "cur": "coins",         "name": "Spiked Egg",     "ico": "🏜", "biome": "desert",     "cost": 95_000_000,    "drops": [("desert_cat", 44.0), ("cobra", 34.0), ("anubis", 17.5), ("sphinx", 4.5)]},
    {"id": "obsidian",       "world": "spawn",   "cur": "coins",         "name": "Obsidian Egg",   "ico": "🖤", "biome": "volcano",    "cost": 180_000_000,   "drops": [("fire_slime", 50.0), ("lava_dog", 34.0), ("obsidian_cat", 16.0)]},
    {"id": "magma",          "world": "spawn",   "cur": "coins",         "name": "Magma Egg",      "ico": "🌋", "biome": "volcano",    "cost": 380_000_000,   "drops": [("magma_fox", 46.0), ("inferno_hound", 36.0), ("phoenix", 16.5), ("hell_dragon", 1.5)]},
    {"id": "dominus",        "world": "spawn",   "cur": "coins",         "name": "Dominus Egg",    "ico": "👑", "biome": "dominus",    "cost": 1_000_000_000, "drops": [("dom_infernus", 43.0), ("dom_frigidus", 43.0), ("dom_empyreus", 13.0), ("domortuus", 0.997), ("huge_cat", 0.003)]},
    {"id": "enchanted_egg",  "world": "fantasy", "cur": "fantasy_coins", "name": "Enchanted Egg",  "ico": "✨", "biome": "enchanted",  "cost": 7_500,         "drops": [("froggy", 46.0), ("cyclops", 31.0), ("enchanted_cat", 17.0), ("peacock", 5.2), ("fairy", 0.8)]},
    {"id": "relic_egg",      "world": "fantasy", "cur": "fantasy_coins", "name": "Relic Egg",      "ico": "🏛", "biome": "ancient",    "cost": 45_000,        "drops": [("goblin", 46.0), ("crocodile", 31.0), ("dino", 17.0), ("king_cobra", 5.2), ("ancient_sphinx", 0.8)]},
    {"id": "samurai_egg",    "world": "fantasy", "cur": "fantasy_coins", "name": "Samurai Egg",    "ico": "⛩", "biome": "samurai",    "cost": 180_000,       "drops": [("panda", 46.0), ("axolotl", 31.0), ("white_tiger", 17.0), ("samurai_bull", 5.2), ("samurai_dragon", 0.8)]},
    {"id": "rainbow_egg",    "world": "fantasy", "cur": "fantasy_coins", "name": "Rainbow Egg",    "ico": "🌈", "biome": "candy",      "cost": 850_000,       "drops": [("cc_lamb", 47.0), ("rainbow_fish", 31.0), ("cupcake", 16.5), ("unicorn", 4.8), ("rainbow_dragon", 0.7)]},
    {"id": "haunted_egg",    "world": "fantasy", "cur": "fantasy_coins", "name": "Haunted Egg",    "ico": "👻", "biome": "haunted",    "cost": 3_200_000,     "drops": [("skele", 54.0), ("ghost", 22.0), ("reaper", 21.0), ("willow_wisp", 2.2), ("shadow_griffin", 0.55), ("agony", 0.20), ("phantom_wolf", 0.05)]},
    {"id": "hell_egg",       "world": "fantasy", "cur": "fantasy_coins", "name": "Hell Egg",       "ico": "🔥", "biome": "hell",       "cost": 9_000_000,     "drops": [("hell_chick", 50.0), ("hell_bat", 27.0), ("hell_spider", 18.0), ("immortuus", 3.6), ("grim_reaper", 1.32), ("empyrean_dragon", 0.08)]},
    {"id": "heaven_egg",     "world": "fantasy", "cur": "fantasy_coins", "name": "Heaven Egg",     "ico": "☁️", "biome": "heaven",     "cost": 25_000_000,    "drops": [("angel_cat", 52.0), ("angel_dog", 27.0), ("pegasus", 17.5), ("empyrean_stallion", 3.43), ("angelus", 0.07)]},
    # Tech World Part 1 (6 яиц, ⚙️ Tech Coins)
    {"id": "metal_egg",      "world": "tech",    "cur": "tech_coins",    "name": "Metal Egg",      "ico": "🤖", "biome": "tech_entry", "cost": 18_000,        "drops": [("cyborg_cat", 50.0), ("cyborg_dog", 31.0), ("cyborg_bunny", 15.5), ("cyborg_dragon", 3.5)]},
    {"id": "tech_egg",       "world": "tech",    "cur": "tech_coins",    "name": "Tech Egg",       "ico": "💻", "biome": "tech_entry", "cost": 95_000,        "drops": [("meebo_ship", 47.0), ("techno_cat", 30.0), ("robort", 18.0), ("cyber_fox", 4.92), ("a36", 0.08)]},
    {"id": "titanium_egg",   "world": "tech",    "cur": "tech_coins",    "name": "Titanium Egg",   "ico": "🛡", "biome": "tech_city",  "cost": 420_000,       "drops": [("metal_cat", 48.0), ("metal_dog", 29.0), ("titanium_bull", 18.0), ("steel_griffin", 4.93), ("m2_prototype", 0.07)]},
    {"id": "dark_tech_egg",  "world": "tech",    "cur": "tech_coins",    "name": "Dark Tech Egg",  "ico": "🟣", "biome": "dark_tech",  "cost": 1_800_000,     "drops": [("dark_fox", 48.0), ("cyber_wolf", 29.0), ("plasma_hound", 18.0), ("plasma_dragon", 4.93), ("m6_prototype", 0.07)]},
    {"id": "steampunk_egg",  "world": "tech",    "cur": "tech_coins",    "name": "Steampunk Egg",  "ico": "⚙️", "biome": "steampunk",  "cost": 7_500_000,     "drops": [("steampunk_cat", 48.0), ("steampunk_dog", 29.0), ("clockwork_croc", 18.0), ("steampunk_octo", 4.94), ("blimp_dragon", 0.06)]},
    {"id": "mechanical_egg", "world": "tech",    "cur": "tech_coins",    "name": "Mechanical Egg", "ico": "🔧", "biome": "steampunk",  "cost": 20_000_000,    "drops": [("clockwork_croc", 45.0), ("gear_spider", 34.0), ("steampunk_octo", 15.0), ("dom_cyborg", 5.91), ("blimp_dragon", 0.09)]},
]

EGG_MAP: Dict[str, Dict[str, Any]] = {e["id"]: e for e in EGGS}

# Дефицит зелек: 1 буст на рангах Noob..Hacker, 2 на Impossible
RANKS: List[Dict[str, Any]] = [
    {"k": "noob",       "name": "Noob",       "ico": "🟤", "need": 0,               "coins": 300,         "gems": 50,     "boosts": 1},
    {"k": "starter",    "name": "Starter",    "ico": "⚪️", "need": 30_000,          "coins": 4_000,       "gems": 140,    "boosts": 1},
    {"k": "pro",        "name": "Pro",        "ico": "🟢", "need": 600_000,         "coins": 55_000,      "gems": 450,    "boosts": 1},
    {"k": "master",     "name": "Master",     "ico": "🔵", "need": 20_000_000,      "coins": 1_000_000,   "gems": 1_600,  "boosts": 1},
    {"k": "godlike",    "name": "Godlike",    "ico": "🟣", "need": 350_000_000,     "coins": 14_000_000,  "gems": 4_800,  "boosts": 1},
    {"k": "hacker",     "name": "Hacker",     "ico": "🔴", "need": 5_000_000_000,   "coins": 110_000_000, "gems": 12_000, "boosts": 1},
    {"k": "impossible", "name": "Impossible", "ico": "👑", "need": 80_000_000_000,  "coins": 800_000_000, "gems": 28_000, "boosts": 2},
]

UPGRADES_META: Dict[str, Dict[str, Any]] = {
    "equip_slots": {"name": "🐾 Слоты команды", "max": 4, "costs": [2_500, 12_000, 50_000, 180_000],        "desc": "+1 слот команды"},
    "inv_space":   {"name": "🎒 Инвентарь",     "max": 4, "costs": [1_200, 6_000, 25_000, 80_000],          "desc": "+50 мест в инвентаре"},
    "pet_dmg":     {"name": "⚔️ Урон петов",    "max": 5, "costs": [1_500, 7_500, 28_000, 85_000, 240_000], "desc": "+12% урона за уровень"},
    "egg_luck":    {"name": "🍀 Удача яиц",     "max": 5, "costs": [1_800, 9_000, 35_000, 100_000, 280_000],"desc": "+0.12 удачи за уровень"},
    "more_gems":   {"name": "💎 Больше гемов",  "max": 5, "costs": [1_500, 7_500, 28_000, 85_000, 240_000], "desc": "+15% гемов за слом целей"},
    "crit_chance": {"name": "💥 Шанс крита",    "max": 5, "costs": [2_000, 10_000, 40_000, 120_000, 300_000],"desc": "+4% шанс крита x1.9"},
}

# Дефицит зелек: 10 минут на боевые и 12/10 мин на удачу
BOOSTS_META: Dict[str, Dict[str, Any]] = {
    "triple_coins":  {"name": "Triple Coins",  "ico": "💰", "dur_sec": 10 * 60, "desc": "x3 монет (10м)"},
    "triple_damage": {"name": "Triple Damage", "ico": "⚔️", "dur_sec": 10 * 60, "desc": "x3 урон команды (10м)"},
    "super_lucky":   {"name": "Super Lucky",   "ico": "🍀", "dur_sec": 12 * 60, "desc": "+1.0 (x2) к удаче (12м)"},
    "ultra_lucky":   {"name": "Ultra Lucky",   "ico": "🌟", "dur_sec": 10 * 60, "desc": "+2.0 (x3) к удаче (10м)"},
}

COLLECTION_MILESTONES: List[Tuple[int, str, str]] = [
    (15,  "slot", "+1 слот команды"),
    (40,  "inv",  "+50 мест инвентаря"),
    (75,  "luck", "+0.25 удачи в яйцах"),
    (115, "slot2","+1 слот команды (всего +2)"),
]

# Free Gifts: 3 буста за весь день (в #3, #5, #6) вместо 10
FREE_GIFTS_SCHEDULE: List[Tuple[int, int, int, int, str]] = [
    (1,   300,   250, 0, "5 мин"),
    (2,   900,   600, 0, "15 мин"),
    (3,  1800, 1_200, 1, "30 мин"),
    (4,  3600, 2_400, 0, "1 час"),
    (5,  7200, 4_200, 1, "2 часа"),
    (6, 10800, 7_500, 1, "3 часа (+шанс Huge Cat)"),
]

DAILY_QUESTS: List[Tuple[str, str, int, str, int, int]] = [
    ("dq_brk",  "breaks",  35, "Сломать 35 целей",           900, 0),
    ("dq_egg",  "hatches", 25, "Вылупить 25 яиц",          1_200, 1),
    ("dq_mch",  "goldens",  2, "Сделать 2 Golden/Rainbow", 1_600, 0),
    ("dq_boss", "sboss",    3, "Ударить Серверного Босса", 2_000, 1),
]

# 🏦 Bank Tiers 1..8 (хранилище петов и гемов БЕЗ абузных процентов!)
BANK_TIERS: Dict[int, Dict[str, Any]] = {
    1: {"cost": 10_000,     "pets": 25,  "gems": 1_000_000},
    2: {"cost": 45_000,     "pets": 50,  "gems": 5_000_000},
    3: {"cost": 120_000,    "pets": 85,  "gems": 15_000_000},
    4: {"cost": 300_000,    "pets": 130, "gems": 40_000_000},
    5: {"cost": 700_000,    "pets": 180, "gems": 100_000_000},
    6: {"cost": 1_500_000,  "pets": 240, "gems": 250_000_000},
    7: {"cost": 3_000_000,  "pets": 320, "gems": 600_000_000},
    8: {"cost": 6_000_000,  "pets": 450, "gems": 1_500_000_000},
}

# 🤝 Вехи реферальной системы (друг засчитывается после открытия Forest)
REF_MILESTONES: List[Tuple[str, int, str, Dict[str, Any]]] = [
    ("ref_1",  1,  "1 друг (открыл Forest)",   {"gems": 5_000,  "boost": ("triple_coins", 1)}),
    ("ref_3",  3,  "3 активных друга",         {"gems": 18_000, "boost": ("super_lucky", 2)}),
    ("ref_5",  5,  "5 активных друзей",        {"gems": 45_000, "pet": "ref_cat"}),
    ("ref_10", 10, "10 активных друзей",       {"gems": 120_000, "equip_slots": 1, "boost": ("ultra_lucky", 2)}),
]

# 🔥 7-дневный Daily Login Streak (удержание игроков!)
DAILY_STREAK_REWARDS: List[Dict[str, Any]] = [
    {"day": 1, "gems": 500,    "boost": None,                 "pet": None,         "lbl": "+500💎"},
    {"day": 2, "gems": 1_200,  "boost": ("triple_coins", 1),  "pet": None,         "lbl": "+1.2K💎 +💰x3"},
    {"day": 3, "gems": 2_500,  "boost": ("super_lucky", 1),   "pet": None,         "lbl": "+2.5K💎 +🍀"},
    {"day": 4, "gems": 4_500,  "boost": ("triple_damage", 1), "pet": None,         "lbl": "+4.5K💎 +⚔️x3"},
    {"day": 5, "gems": 7_500,  "boost": ("ultra_lucky", 1),   "pet": None,         "lbl": "+7.5K💎 +🌟"},
    {"day": 6, "gems": 12_000, "boost": ("super_lucky", 2),   "pet": None,         "lbl": "+12K💎 +2🍀"},
    {"day": 7, "gems": 25_000, "boost": ("ultra_lucky", 2),   "pet": "streak_fox", "lbl": "+25K💎 +2🌟 +🔥Streak Fox"},
]

# 🧭 Стартовая цепочка новичка (5 быстрых шагов, чтобы не уходили через 2 минуты)
STARTER_STEPS: List[Dict[str, Any]] = [
    {"idx": 0, "stat": "breaks",       "target": 3, "title": "Сломай 3 цели в Town",       "coins": 800,   "gems": 150},
    {"idx": 1, "stat": "hatches",      "target": 2, "title": "Открой 2 яйца в Egg Shop",   "coins": 2_000, "gems": 250},
    {"idx": 2, "stat": "spawn_biomes", "target": 2, "title": "Открой биом 🌲 Forest",      "coins": 5_000, "gems": 500},
    {"idx": 3, "stat": "goldens",      "target": 1, "title": "Сделай 1 Golden в машине",   "coins": 15_000,"gems": 1_000},
    {"idx": 4, "stat": "spawn_biomes", "target": 3, "title": "Открой 🏖 Beach и Fusing",   "coins": 40_000,"gems": 2_000},
]

# Достижения (57 шт., 5 категорий — добавлены Tech World, Dark Matter и Bank)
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
    {"id": "myt_egg", "cat": "eggs", "diff": "insane", "stat": "hatch_myth", "target": 1,    "name": "Mythical Egg!",  "desc": "Вылупить Mythical пета",  "rew": {"gems": 20_000, "boost": ("ultra_lucky", 1)}},

    # --- ⛏ ФАРМ (13) ---
    {"id": "coin_1",  "cat": "farm", "diff": "ezpz",   "stat": "coins_broken",  "target": 20,   "name": "Coin Collector", "desc": "Сломать 20 кучек монет",   "rew": {"gems": 60}},
    {"id": "coin_2",  "cat": "farm", "diff": "easy",   "stat": "coins_broken",  "target": 250,  "name": "Coin Pro",       "desc": "Сломать 250 кучек монет",  "rew": {"gems": 600, "boost": ("triple_coins", 1)}},
    {"id": "coin_3",  "cat": "farm", "diff": "med",    "stat": "coins_broken",  "target": 1000, "name": "Coin Elite",     "desc": "Сломать 1 000 кучек",      "rew": {"gems": 3_000, "boost": ("triple_coins", 1)}},
    {"id": "crt_1",   "cat": "farm", "diff": "easy",   "stat": "crates_broken", "target": 10,   "name": "Crates I",       "desc": "Сломать 10 ящиков",        "rew": {"gems": 100}},
    {"id": "crt_2",   "cat": "farm", "diff": "easy",   "stat": "crates_broken", "target": 50,   "name": "Crates II",      "desc": "Сломать 50 ящиков",        "rew": {"gems": 500}},
    {"id": "crt_3",   "cat": "farm", "diff": "med",    "stat": "crates_broken", "target": 250,  "name": "Crates III",     "desc": "Сломать 250 ящиков",       "rew": {"gems": 3_200, "boost": ("triple_damage", 1)}},
    {"id": "safe_1",  "cat": "farm", "diff": "easy",   "stat": "safes_broken",  "target": 10,   "name": "Safes I",        "desc": "Сломать 10 сейфов",        "rew": {"gems": 150}},
    {"id": "safe_2",  "cat": "farm", "diff": "med",    "stat": "safes_broken",  "target": 50,   "name": "Safes II",       "desc": "Сломать 50 сейфов",        "rew": {"gems": 700, "boost": ("super_lucky", 1)}},
    {"id": "safe_3",  "cat": "farm", "diff": "hard",   "stat": "safes_broken",  "target": 250,  "name": "Safes III",      "desc": "Сломать 250 сейфов",       "rew": {"gems": 4_500, "inv_slots": 10}},
    {"id": "boss_3",  "cat": "farm", "diff": "easy",   "stat": "bosses",        "target": 3,    "name": "Chests I",       "desc": "Сломать 3 босс-сундука",   "rew": {"gems": 500, "boost": ("triple_damage", 1)}},
    {"id": "chst_2",  "cat": "farm", "diff": "med",    "stat": "bosses",        "target": 15,   "name": "Chests II",      "desc": "Сломать 15 босс-сундуков", "rew": {"gems": 3_500, "boost": ("triple_coins", 1)}},
    {"id": "chst_3",  "cat": "farm", "diff": "hard",   "stat": "bosses",        "target": 50,   "name": "Chests III",     "desc": "Сломать 50 босс-сундуков", "rew": {"gems": 15_000, "inv_slots": 15}},
    {"id": "lbag_25", "cat": "farm", "diff": "med",    "stat": "lootbags",      "target": 25,   "name": "Loot Hunter",    "desc": "Собрать 25 Лутбэгов",      "rew": {"gems": 4_000, "boost": ("super_lucky", 1)}},

    # --- 🏭 МАШИНЫ (15) ---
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
    {"id": "dm_1",    "cat": "machines", "diff": "hard", "stat": "dark_matters",  "target": 1,  "name": "Dark Matter!",      "desc": "Получить 1 Dark Matter пета",    "rew": {"gems": 15_000, "boost": ("ultra_lucky", 1)}},
    {"id": "dm_10",   "cat": "machines", "diff": "insane","stat": "dark_matters", "target": 10, "name": "Void Alchemist",    "desc": "Сделать 10 Dark Matter петов",   "rew": {"gems": 50_000, "inv_slots": 25}},
    {"id": "fus_1",   "cat": "machines", "diff": "easy", "stat": "fuses",         "target": 1,  "name": "Mad Scientist",     "desc": "Слить петов в Fusing 1 раз",     "rew": {"gems": 150}},
    {"id": "fus_15",  "cat": "machines", "diff": "med",  "stat": "fuses",         "target": 15, "name": "Frankenstein",      "desc": "Использовать Fusing 15 раз",     "rew": {"gems": 1_800}},
    {"id": "chosen",  "cat": "machines", "diff": "hard", "stat": "fuse_leg",      "target": 1,  "name": "The Chosen One",    "desc": "Получить Legendary из Fusing",   "rew": {"inv_slots": 10}},

    # --- 🔮 УЛУЧШЕНИЯ (7) ---
    {"id": "upg_3",   "cat": "progress", "diff": "easy", "stat": "upgrades_bought", "target": 3,  "name": "Self Improvement", "desc": "Купить 3 улучшения (Forest)",   "rew": {"gems": 300}},
    {"id": "upg_5",   "cat": "progress", "diff": "easy", "stat": "upgrades_bought", "target": 5,  "name": "Big Gains",        "desc": "Купить 5 улучшений (Forest)",   "rew": {"gems": 1_000}},
    {"id": "upg_10",  "cat": "progress", "diff": "med",  "stat": "upgrades_bought", "target": 10, "name": "Perfection",       "desc": "Купить 10 улучшений (Forest)",  "rew": {"gems": 2_500, "boost": ("triple_damage", 1)}},
    {"id": "enc_1",   "cat": "progress", "diff": "easy", "stat": "enchants",        "target": 1,  "name": "Wizard",           "desc": "Зачаровать пета 1 раз",         "rew": {"gems": 500}},
    {"id": "ench_10", "cat": "progress", "diff": "med",  "stat": "enchants",        "target": 15, "name": "Enchanter",        "desc": "Зачаровать петов 15 раз",       "rew": {"gems": 4_500}},
    {"id": "bmagic",  "cat": "progress", "diff": "hard", "stat": "ench_unique",     "target": 1,  "name": "Black Magic",      "desc": "Выбить Unique-чару в крутке",   "rew": {"gems": 9_000, "boost": ("ultra_lucky", 1)}},
    {"id": "plz_1",   "cat": "progress", "diff": "easy", "stat": "plaza_deals",     "target": 3,  "name": "Merchant Soul",    "desc": "Совершить 3 сделки на Плазе",   "rew": {"gems": 2_500}},

    # --- 🌍 МИРЫ (10) ---
    {"id": "w_exp",   "cat": "worlds", "diff": "easy",   "stat": "spawn_biomes",   "target": 5, "name": "Explorer",          "desc": "Открыть 5 биомов Spawn",       "rew": {"coins": 40_000}},
    {"id": "w_spwn",  "cat": "worlds", "diff": "med",    "stat": "spawn_biomes",   "target": 9, "name": "Spawn Master",      "desc": "Открыть все 9 биомов Spawn",   "rew": {"coins": 4_000_000}},
    {"id": "w_gate",  "cat": "worlds", "diff": "hard",   "stat": "dominus_gate",   "target": 1, "name": "The Forsaken Gate", "desc": "Открыть Dominus Gate",         "rew": {"gems": 15_000, "boost": ("ultra_lucky", 1)}},
    {"id": "fant_1",  "cat": "worlds", "diff": "hard",   "stat": "fantasy",        "target": 1, "name": "Fantasy World!",    "desc": "Открыть Fantasy World",        "rew": {"pet": "ach_dragon", "fcoins": 40_000}},
    {"id": "w_fant",  "cat": "worlds", "diff": "hard",   "stat": "fantasy_biomes", "target": 5, "name": "Island Hopper",     "desc": "Открыть 5 островов Fantasy",   "rew": {"fcoins": 2_000_000, "inv_slots": 15}},
    {"id": "w_hgate", "cat": "worlds", "diff": "hard",   "stat": "heaven_gate",    "target": 1, "name": "Stairway to Heaven","desc": "Открыть Heaven Gate",          "rew": {"fcoins": 12_000_000, "boost": ("ultra_lucky", 1)}},
    {"id": "w_fant7", "cat": "worlds", "diff": "insane", "stat": "fantasy_biomes", "target": 7, "name": "Fantasy Master",    "desc": "Открыть все 7 островов Fantasy","rew": {"gems": 25_000, "inv_slots": 20}},
    {"id": "tech_1",  "cat": "worlds", "diff": "hard",   "stat": "tech",           "target": 1, "name": "Tech World!",       "desc": "Открыть 🤖 Tech World",        "rew": {"gems": 30_000, "tcoins": 25_000}},
    {"id": "w_tech4", "cat": "worlds", "diff": "insane", "stat": "tech_biomes",    "target": 4, "name": "Steampunk Pioneer", "desc": "Открыть все 4 зоны Tech ч.1",  "rew": {"gems": 60_000, "inv_slots": 25}},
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
    if rew.get("tcoins"):
        parts.append(f"+{fmt_num(rew['tcoins'])}⚙️")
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
        "• Exclusive Shop (3 волны) и 11 геймпассов за Stars и Diamonds.",
    ),
    (
        "v1.1",
        "Fantasy III (Hell & Heaven), Trading Plaza + RAP, Fusing 2.0",
        "• Открыты Hell Island, Heaven Gate (500K 💎) и Heaven Island (Giant Heaven Chest, мифик Angelus).\n"
        "• Trading Plaza (/plaza) с комиссией 3% и расчётом RAP, Traveling Merchant (/merchant), Free Gifts (/gifts).\n"
        "• Реворк Fusing 2.0 (ручная корзина 3-12 петов), 4-я волна Exclusive Shop и ребаланс геймпассов.",
    ),
    (
        "v1.2",
        "Space & Steampunk (Tech World ч.1), Dark Matter, Банк, Рефералы и Ребаланс 2.0",
        "• Открыт 3-й мир — 🤖 Tech World Часть 1 (вход из Glacier/Heaven за 3.5B 🌟): Tech Entry, Tech City, Dark Tech и Steampunk!\n"
        "• 6 новых яиц Tech World (+ Golden x9) с мификами A-36, M-2 PROTOTYPE, M-6 PROTOTYPE и Blimp Dragon, плюс валюта ⚙️ Tech Coins и чары Tech Coins III/V.\n"
        "• 🟣 Dark Matter Machine в Dark Tech: 1-6 Rainbow петов на таймер (24ч..30м) -> Dark Matter (сила x20!).\n"
        "• 🏦 Bank (/bank): надёжное хранилище петов и гемов с прокачкой уровней 1-8.\n"
        "• 🎒 Лутбэги в активном фарме + 2 новых геймпасса: ✨ Magic Eggs и 🧲 Super Magnet.\n"
        "• 🤝 Рефералка (/ref) с Friends Boost (+5%/друг), 🔥 7-дневный Daily Streak (/daily) и 🧭 стартовая цепочка новичка.\n"
        "• ⚖️ Хардкор-ребаланс 2.0: респавн-таймеры босс-сундуков (5-20м), дефицит зелек, усложнённый прогресс от Beach до Heaven и ускорение SQLite до 3-5 мс!",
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
