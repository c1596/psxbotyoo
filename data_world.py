"""Игровые данные PSX Bot v2.2 (Spawn World + Fantasy World I-II, канон 2021)."""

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
    "normal":  {"name": "Обычный", "ico": "",   "mult": 1.0},
    "golden":  {"name": "Golden",  "ico": "🌟", "mult": 2.5},
    "rainbow": {"name": "Rainbow", "ico": "🌈", "mult": 5.5},
}

MACHINE_ODDS: Dict[int, int] = {1: 13, 2: 29, 3: 47, 4: 63, 5: 88, 6: 100}

DOMINUS_GATE_COST_GEMS = 100_000
FANTASY_CANNON_COST_COINS = 250_000_000
ENCHANT_ROLL_COST_GEMS = 10_000

GAMEPASSES: Dict[str, Dict[str, Any]] = {
    "pet_storage": {
        "name": "Pet Storage", "ico": "🎒", "stars": 35, "gems": 25_000, "req": None,
        "desc": "+100 мест в инвентаре",
    },
    "egg_skip": {
        "name": "Egg Opening Skip", "ico": "⚡", "stars": 50, "gems": 45_000, "req": None,
        "desc": "Открывает x8 яиц вместе с Triple Eggs",
    },
    "auto_hatch": {
        "name": "Auto Hatch", "ico": "🤖", "stars": 60, "gems": 65_000, "req": None,
        "desc": "Открытие x10 и x25 яиц за раз",
    },
    "teleport": {
        "name": "Teleport", "ico": "📡", "stars": 75, "gems": 50_000, "req": None,
        "desc": "Доступ к машинам из любой зоны, скидка 50% на Fusing",
    },
    "hoverboard": {
        "name": "Hoverboard", "ico": "🛹", "stars": 95, "gems": 75_000, "req": None,
        "desc": "+35% доход AFK и +12% к силе команды",
    },
    "equip_8": {
        "name": "8 Pets Equipped", "ico": "🐾", "stars": 130, "gems": 110_000, "req": None,
        "desc": "+4 слота команды",
    },
    "super_storage": {
        "name": "Super Pet Storage", "ico": "🎒", "stars": 150, "gems": 140_000, "req": None,
        "desc": "+500 мест в инвентаре",
    },
    "vip": {
        "name": "VIP", "ico": "👑", "stars": 150, "gems": 150_000, "req": None,
        "desc": "VIP сундук (раз в 4ч), тег [VIP] и +20% гемов",
    },
    "lucky": {
        "name": "Lucky", "ico": "🍀", "stars": 150, "gems": 160_000, "req": None,
        "desc": "+0.75 (x1.75) к удаче в яйцах, складывается с бустами",
    },
    "triple_eggs": {
        "name": "Triple Eggs", "ico": "🥚", "stars": 250, "gems": 220_000, "req": None,
        "desc": "Открытие x3 яиц за раз (x8 с Egg Skip)",
    },
    "equip_15": {
        "name": "15 Pets Equipped", "ico": "🔥", "stars": 500, "gems": 650_000, "req": "equip_8",
        "desc": "+7 слотов команды (нужен 8 Pets Equipped)",
    },
}

# Каноничный Exclusive Shop PSX 2021 (Release Update 0 + Fantasy Update 1)
# Покупаются за ⭐ Telegram Stars ИЛИ 💎 Diamonds, выдаются с родным энчантом
EXCLUSIVE_SHOP: Dict[str, Dict[str, Any]] = {
    "ex_doge": {
        "name": "Doge", "ico": "🐕", "update": "Release", "stars": 100, "gems": 120_000,
        "enchant": "teamwork", "desc": "Энчант Teamwork (+12% урон команде), Companion",
    },
    "ex_chest_mimic": {
        "name": "Chest Mimic", "ico": "📦", "update": "Release", "stars": 150, "gems": 200_000,
        "enchant": "chest_3", "desc": "Энчант Chest Breaker III (+55% по босс-сундукам), Companion",
    },
    "ex_dominus_astra": {
        "name": "Dominus Astra", "ico": "🌌", "update": "Release", "stars": 500, "gems": 750_000,
        "enchant": "coins_5", "desc": "Энчант Coins V (+50% Coins), сильный Companion",
    },
    "ex_blobfish": {
        "name": "Blobfish", "ico": "🐡", "update": "Fantasy", "stars": 110, "gems": 150_000,
        "enchant": "charm", "desc": "Энчант Charm (+15% сила, монеты и гемы), Companion",
    },
    "ex_electric_slime": {
        "name": "Electric Slime", "ico": "⚡", "update": "Fantasy", "stars": 180, "gems": 280_000,
        "enchant": "glittering", "desc": "Энчант Glittering [UNIQUE], Companion",
    },
    "ex_galaxy_dragon": {
        "name": "Galaxy Dragon", "ico": "🐉", "update": "Fantasy", "stars": 450, "gems": 700_000,
        "enchant": "magnet", "desc": "Энчант Magnet [UNIQUE], сильный Companion",
    },
}

ENCHANTS: Dict[str, Dict[str, Any]] = {
    "coins_3":    {"name": "Coins III",         "ico": "💰", "w": 15.5, "unique": False, "coins_pct": 22,  "desc": "+22% Coins"},
    "coins_5":    {"name": "Coins V",           "ico": "💰", "w": 7.0,  "unique": False, "coins_pct": 50,  "desc": "+50% Coins"},
    "fcoins_3":   {"name": "Fantasy Coins III", "ico": "🌟", "w": 14.5, "unique": False, "fcoins_pct": 22, "desc": "+22% Fantasy Coins"},
    "fcoins_5":   {"name": "Fantasy Coins V",   "ico": "🌟", "w": 6.5,  "unique": False, "fcoins_pct": 50, "desc": "+50% Fantasy Coins"},
    "gems_3":     {"name": "Diamonds III",      "ico": "💎", "w": 13.5, "unique": False, "gems_pct": 20,   "desc": "+20% Diamonds"},
    "gems_5":     {"name": "Diamonds V",        "ico": "💎", "w": 6.0,  "unique": False, "gems_pct": 42,   "desc": "+42% Diamonds"},
    "str_3":      {"name": "Strength III",      "ico": "⚔️", "w": 13.5, "unique": False, "dmg_pct": 22,    "desc": "+22% сила пета"},
    "str_5":      {"name": "Strength V",        "ico": "⚔️", "w": 6.0,  "unique": False, "dmg_pct": 48,    "desc": "+48% сила пета"},
    "chest_3":    {"name": "Chest Breaker III", "ico": "💥", "w": 6.0,  "unique": False, "chest_pct": 55,  "desc": "+55% урон по босс-сундукам"},
    "teamwork":   {"name": "Teamwork",          "ico": "🤝", "w": 5.0,  "unique": False, "team_pct": 12,   "desc": "+12% урон всей команде"},
    "charm":      {"name": "Charm",             "ico": "🍀", "w": 2.5,  "unique": False, "dmg_pct": 15, "coins_pct": 15, "fcoins_pct": 15, "gems_pct": 15, "desc": "+15% сила, монеты и гемы"},
    "glittering": {"name": "Glittering",        "ico": "✨", "w": 1.8,  "unique": True,  "gems_pct": 35, "glitter": True, "desc": "[UNIQUE] +35% гемов и бонус с ударов"},
    "magnet":     {"name": "Magnet",            "ico": "🧲", "w": 1.4,  "unique": True,  "coins_pct": 28, "fcoins_pct": 28, "gems_pct": 24, "desc": "[UNIQUE] +28% монет и +24% гемов"},
    "royalty":    {"name": "Royalty",           "ico": "👑", "w": 0.8,  "unique": True,  "dmg_pct": 60, "gems_pct": 50, "desc": "[UNIQUE] +60% сила и +50% гемов"},
}

BIOMES: List[Dict[str, Any]] = [
    # Spawn World (Coins)
    {
        "id": "town", "world": "spawn", "cur": "coins", "name": "Town", "ico": "🏡", "cost": 0,
        "facility": "Shop, Golden, Ranks, VIP",
        "targets": [
            {"name": "Кучка монет", "hp": 12,  "rew": 24,  "gems": 1},
            {"name": "Ящик",        "hp": 55,  "rew": 110, "gems": 3},
            {"name": "Сейф",        "hp": 220, "rew": 460, "gems": 9},
        ],
    },
    {
        "id": "forest", "world": "spawn", "cur": "coins", "name": "Forest", "ico": "🌲", "cost": 10_000,
        "facility": "Upgrades",
        "targets": [
            {"name": "Лесные монеты", "hp": 180,   "rew": 270,   "gems": 4},
            {"name": "Лесной ящик",   "hp": 840,   "rew": 1_350, "gems": 11},
            {"name": "Лесной сейф",   "hp": 3_400, "rew": 5_800, "gems": 32},
        ],
    },
    {
        "id": "beach", "world": "spawn", "cur": "coins", "name": "Beach", "ico": "🏖", "cost": 75_000,
        "facility": "Fusing Machine",
        "targets": [
            {"name": "Ракушки",      "hp": 1_450,  "rew": 2_150,  "gems": 13},
            {"name": "Пляжный ящик", "hp": 6_800,  "rew": 10_800, "gems": 38},
            {"name": "Пляжный сейф", "hp": 27_000, "rew": 46_000, "gems": 105},
        ],
    },
    {
        "id": "mine", "world": "spawn", "cur": "coins", "name": "Mine", "ico": "⛏", "cost": 400_000,
        "facility": "Rainbow Machine",
        "targets": [
            {"name": "Самородки",     "hp": 8_200,   "rew": 13_500,  "gems": 42},
            {"name": "Вагонетка",     "hp": 38_000,  "rew": 70_000,  "gems": 115},
            {"name": "Кристал. сейф", "hp": 155_000, "rew": 300_000, "gems": 330},
        ],
    },
    {
        "id": "winter", "world": "spawn", "cur": "coins", "name": "Winter", "ico": "❄️", "cost": 1_250_000,
        "facility": "Зимняя локация",
        "targets": [
            {"name": "Снежные монеты", "hp": 38_000,  "rew": 82_000,    "gems": 105},
            {"name": "Зимний ящик",    "hp": 175_000, "rew": 410_000,   "gems": 280},
            {"name": "Зимний сейф",    "hp": 720_000, "rew": 1_800_000, "gems": 780},
        ],
    },
    {
        "id": "glacier", "world": "spawn", "cur": "coins", "name": "Glacier", "ico": "🧊", "cost": 5_500_000,
        "facility": "Ледник",
        "targets": [
            {"name": "Льдинки",      "hp": 165_000,   "rew": 520_000,    "gems": 230},
            {"name": "Ледяной ящик", "hp": 760_000,   "rew": 2_700_000,  "gems": 620},
            {"name": "Ледяной сейф", "hp": 3_100_000, "rew": 11_500_000, "gems": 1_700},
        ],
    },
    {
        "id": "desert", "world": "spawn", "cur": "coins", "name": "Desert", "ico": "🏜", "cost": 16_500_000,
        "facility": "Пирамиды",
        "targets": [
            {"name": "Песчаные монеты", "hp": 660_000,    "rew": 3_100_000,  "gems": 480},
            {"name": "Ящик Фараона",    "hp": 2_900_000,  "rew": 16_000_000, "gems": 1_300},
            {"name": "Сейф Пирамиды",   "hp": 12_000_000, "rew": 68_000_000, "gems": 3_400},
        ],
    },
    {
        "id": "volcano", "world": "spawn", "cur": "coins", "name": "Volcano", "ico": "🌋", "cost": 50_000_000,
        "facility": "Magma Chest",
        "boss_chest": {"key": "magma", "name": "Magma Chest", "hp": 100_000_000, "rew": 230_000_000, "gems": 10_000},
        "targets": [
            {"name": "Лавовые монеты", "hp": 2_500_000,  "rew": 15_500_000,  "gems": 1_050},
            {"name": "Обсидиан. ящик", "hp": 11_500_000, "rew": 80_000_000,  "gems": 2_800},
            {"name": "Сейф Вулкана",   "hp": 48_000_000, "rew": 330_000_000, "gems": 7_200},
        ],
    },
    {
        "id": "cave", "world": "spawn", "cur": "coins", "name": "Cave", "ico": "🕳", "cost": 250_000_000,
        "facility": "Пушка в Fantasy World",
        "targets": [
            {"name": "Пещерные монеты", "hp": 6_400_000,   "rew": 70_000_000,    "gems": 2_200},
            {"name": "Древний ящик",    "hp": 29_000_000,  "rew": 360_000_000,   "gems": 5_600},
            {"name": "Древний сейф",    "hp": 120_000_000, "rew": 1_550_000_000, "gems": 14_000},
        ],
    },
    # Fantasy World I & II (Fantasy Coins)
    {
        "id": "enchanted", "world": "fantasy", "cur": "fantasy_coins", "name": "Enchanted Forest", "ico": "✨", "cost": 0,
        "facility": "Enchanting Circle",
        "targets": [
            {"name": "Волшебные монеты", "hp": 12_500_000,  "rew": 6_000,   "gems": 3_000},
            {"name": "Сундук Леса",      "hp": 58_000_000,  "rew": 28_500,  "gems": 7_500},
            {"name": "Сейф Фей",         "hp": 235_000_000, "rew": 115_000, "gems": 19_000},
        ],
    },
    {
        "id": "ancient", "world": "fantasy", "cur": "fantasy_coins", "name": "Ancient Island", "ico": "🏛", "cost": 250_000,
        "facility": "Ancient Chest",
        "boss_chest": {"key": "ancient", "name": "Ancient Chest", "hp": 1_500_000_000, "rew": 940_000, "gems": 24_000},
        "targets": [
            {"name": "Древние монеты",  "hp": 31_000_000,  "rew": 46_000,  "gems": 4_600},
            {"name": "Реликтовый ящик", "hp": 145_000_000, "rew": 225_000, "gems": 11_500},
            {"name": "Сейф Руин",       "hp": 590_000_000, "rew": 940_000, "gems": 28_000},
        ],
    },
    {
        "id": "samurai", "world": "fantasy", "cur": "fantasy_coins", "name": "Samurai Island", "ico": "⛩", "cost": 2_500_000,
        "facility": "Остров Самураев",
        "targets": [
            {"name": "Монеты Самурая", "hp": 86_000_000,    "rew": 240_000,   "gems": 7_000},
            {"name": "Ящик Катаны",    "hp": 400_000_000,   "rew": 1_200_000, "gems": 17_500},
            {"name": "Сейф Сёгуна",    "hp": 1_650_000_000, "rew": 4_800_000, "gems": 42_000},
        ],
    },
    {
        "id": "candy", "world": "fantasy", "cur": "fantasy_coins", "name": "Candy Island", "ico": "🍬", "cost": 15_000_000,
        "facility": "Rainbow Egg",
        "targets": [
            {"name": "Конфетные монеты", "hp": 235_000_000,   "rew": 1_100_000,  "gems": 10_200},
            {"name": "Карамельный ящик", "hp": 1_080_000_000, "rew": 5_400_000,  "gems": 25_000},
            {"name": "Сахарный сейф",    "hp": 4_300_000_000, "rew": 22_500_000, "gems": 58_000},
        ],
    },
    {
        "id": "haunted", "world": "fantasy", "cur": "fantasy_coins", "name": "Haunted Island", "ico": "👻", "cost": 65_000_000,
        "facility": "Haunted Chest",
        "boss_chest": {"key": "haunted", "name": "Haunted Chest", "hp": 36_000_000_000, "rew": 90_000_000, "gems": 70_000},
        "targets": [
            {"name": "Призрачные монеты", "hp": 680_000_000,    "rew": 5_400_000,   "gems": 14_500},
            {"name": "Старый ящик",       "hp": 3_100_000_000,  "rew": 28_000_000,  "gems": 36_000},
            {"name": "Проклятый сейф",    "hp": 12_500_000_000, "rew": 120_000_000, "gems": 85_000},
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
    "cat":              {"name": "Cat",              "rar": "basic",     "ico": "🐱", "power": 2},
    "dog":              {"name": "Dog",              "rar": "basic",     "ico": "🐶", "power": 3},
    "bunny":            {"name": "Bunny",            "rar": "basic",     "ico": "🐰", "power": 5},
    "chick":            {"name": "Chick",            "rar": "rare",      "ico": "🐥", "power": 8},
    "dalmatian":        {"name": "Dalmatian",        "rar": "rare",      "ico": "🐕", "power": 13},
    "corgi":            {"name": "Corgi",            "rar": "epic",      "ico": "🦊", "power": 20},
    # Forest
    "squirrel":         {"name": "Squirrel",         "rar": "basic",     "ico": "🐿", "power": 28},
    "piggy":            {"name": "Piggy",            "rar": "basic",     "ico": "🐷", "power": 38},
    "deer":             {"name": "Deer",             "rar": "rare",      "ico": "🦌", "power": 55},
    "fox":              {"name": "Forest Fox",       "rar": "epic",      "ico": "🦊", "power": 82},
    "raccoon":          {"name": "Raccoon",          "rar": "rare",      "ico": "🦝", "power": 98},
    "owl":              {"name": "Forest Owl",       "rar": "epic",      "ico": "🦉", "power": 145},
    "bear":             {"name": "Grizzly Bear",     "rar": "legendary", "ico": "🐻", "power": 260},
    # Beach
    "crab":             {"name": "Crab",             "rar": "basic",     "ico": "🦀", "power": 300},
    "turtle":           {"name": "Sea Turtle",       "rar": "rare",      "ico": "🐢", "power": 420},
    "ducky":            {"name": "Rubber Ducky",     "rar": "epic",      "ico": "🦆", "power": 610},
    "shark":            {"name": "Baby Shark",       "rar": "rare",      "ico": "🦈", "power": 820},
    "monkey":           {"name": "Beach Monkey",     "rar": "epic",      "ico": "🐒", "power": 1_200},
    "parrot":           {"name": "Tropical Parrot",  "rar": "legendary", "ico": "🦜", "power": 2_150},
    # Mine
    "bat":              {"name": "Cave Bat",         "rar": "basic",     "ico": "🦇", "power": 2_500},
    "mole":             {"name": "Miner Mole",       "rar": "rare",      "ico": "🐹", "power": 3_600},
    "golem":            {"name": "Rock Golem",       "rar": "epic",      "ico": "🪨", "power": 5_400},
    "geode_cat":        {"name": "Geode Cat",        "rar": "rare",      "ico": "💎", "power": 7_400},
    "crystal_fox":      {"name": "Crystal Fox",      "rar": "epic",      "ico": "🔷", "power": 11_200},
    "amethyst_dragon":  {"name": "Amethyst Dragon",  "rar": "legendary", "ico": "🐉", "power": 20_000},
    # Winter
    "penguin":          {"name": "Penguin",          "rar": "basic",     "ico": "🐧", "power": 23_000},
    "snow_cat":         {"name": "Snow Cat",         "rar": "rare",      "ico": "🐱", "power": 32_000},
    "polar_bear":       {"name": "Polar Bear",       "rar": "epic",      "ico": "🐻‍❄️", "power": 48_000},
    "arctic_fox":       {"name": "Arctic Fox",       "rar": "rare",      "ico": "🦊", "power": 64_000},
    "husky":            {"name": "Frost Husky",      "rar": "epic",      "ico": "🐺", "power": 96_000},
    "ice_griffin":      {"name": "Ice Griffin",      "rar": "legendary", "ico": "🦅", "power": 165_000},
    # Glacier
    "walrus":           {"name": "Walrus",           "rar": "basic",     "ico": "🦭", "power": 185_000},
    "icicle_dog":       {"name": "Icicle Dog",       "rar": "rare",      "ico": "🐶", "power": 265_000},
    "frost_wolf":       {"name": "Frost Wolf",       "rar": "epic",      "ico": "🐺", "power": 395_000},
    "snow_leopard":     {"name": "Snow Leopard",     "rar": "rare",      "ico": "🐆", "power": 520_000},
    "yeti":             {"name": "Yeti",             "rar": "epic",      "ico": "🦍", "power": 760_000},
    "glacier_dragon":   {"name": "Glacier Dragon",   "rar": "legendary", "ico": "🐲", "power": 1_300_000},
    # Desert
    "camel":            {"name": "Camel",            "rar": "basic",     "ico": "🐪", "power": 1_450_000},
    "scorpion":         {"name": "Scorpion",         "rar": "rare",      "ico": "🦂", "power": 2_050_000},
    "desert_cat":       {"name": "Desert Cat",       "rar": "epic",      "ico": "🐱", "power": 3_050_000},
    "cobra":            {"name": "Royal Cobra",      "rar": "rare",      "ico": "🐍", "power": 4_000_000},
    "anubis":           {"name": "Anubis Jackal",    "rar": "epic",      "ico": "🐺", "power": 6_000_000},
    "sphinx":           {"name": "Golden Sphinx",    "rar": "legendary", "ico": "🦁", "power": 10_200_000},
    # Volcano
    "fire_slime":       {"name": "Fire Slime",       "rar": "basic",     "ico": "🔥", "power": 11_500_000},
    "lava_dog":         {"name": "Lava Dog",         "rar": "rare",      "ico": "🐶", "power": 16_000_000},
    "obsidian_cat":     {"name": "Obsidian Cat",     "rar": "epic",      "ico": "🐈‍⬛", "power": 23_000_000},
    "magma_fox":        {"name": "Magma Fox",        "rar": "rare",      "ico": "🦊", "power": 31_000_000},
    "inferno_hound":    {"name": "Inferno Hound",    "rar": "epic",      "ico": "🐺", "power": 45_000_000},
    "phoenix":          {"name": "Volcano Phoenix",  "rar": "legendary", "ico": "🐦‍🔥", "power": 74_000_000},
    "hell_dragon":      {"name": "Hellfire Dragon",  "rar": "mythical",  "ico": "🐉", "power": 145_000_000},
    # Dominus Egg (100% канон PSX 2021: Infernus, Frigidus, Empyreus, Domortuus)
    "dom_infernus":     {"name": "Dominus Infernus", "rar": "epic",      "ico": "🔥", "power": 92_000_000},
    "dom_frigidus":     {"name": "Dominus Frigidus", "rar": "epic",      "ico": "💠", "power": 96_000_000},
    "dom_empyreus":     {"name": "Dominus Empyreus", "rar": "legendary", "ico": "⚜️", "power": 185_000_000},
    "domortuus":        {"name": "Domortuus",        "rar": "mythical",  "ico": "💀", "power": 420_000_000},
    # Fantasy I - Enchanted
    "froggy":           {"name": "Froggy",           "rar": "basic",     "ico": "🐸", "power": 150_000_000},
    "cyclops":          {"name": "Cyclops",          "rar": "rare",      "ico": "👁", "power": 220_000_000},
    "enchanted_cat":    {"name": "Enchanted Cat",    "rar": "epic",      "ico": "🐱", "power": 330_000_000},
    "peacock":          {"name": "Peacock",          "rar": "legendary", "ico": "🦚", "power": 540_000_000},
    "fairy":            {"name": "Fairy",            "rar": "mythical",  "ico": "🧚", "power": 920_000_000},
    # Fantasy I - Ancient
    "goblin":           {"name": "Goblin",           "rar": "basic",     "ico": "👺", "power": 390_000_000},
    "crocodile":        {"name": "Crocodile",        "rar": "rare",      "ico": "🐊", "power": 570_000_000},
    "dino":             {"name": "Dino",             "rar": "epic",      "ico": "🦖", "power": 860_000_000},
    "king_cobra":       {"name": "King Cobra",       "rar": "legendary", "ico": "🐍", "power": 1_400_000_000},
    "ancient_sphinx":   {"name": "Ancient Sphinx",   "rar": "mythical",  "ico": "🦁", "power": 2_400_000_000},
    # Fantasy I - Samurai
    "panda":            {"name": "Panda",            "rar": "basic",     "ico": "🐼", "power": 1_050_000_000},
    "axolotl":          {"name": "Axolotl",          "rar": "rare",      "ico": "🦎", "power": 1_550_000_000},
    "white_tiger":      {"name": "White Tiger",      "rar": "epic",      "ico": "🐯", "power": 2_350_000_000},
    "samurai_bull":     {"name": "Samurai Bull",     "rar": "legendary", "ico": "🐂", "power": 3_900_000_000},
    "samurai_dragon":   {"name": "Samurai Dragon",   "rar": "mythical",  "ico": "🐲", "power": 6_800_000_000},
    # Fantasy II - Candy
    "cc_lamb":          {"name": "Cotton Candy Lamb","rar": "basic",     "ico": "🐑", "power": 2_900_000_000},
    "rainbow_fish":     {"name": "Rainbow Fish",     "rar": "rare",      "ico": "🐠", "power": 4_300_000_000},
    "cupcake":          {"name": "Cupcake",          "rar": "epic",      "ico": "🧁", "power": 6_600_000_000},
    "unicorn":          {"name": "Unicorn",          "rar": "legendary", "ico": "🦄", "power": 11_000_000_000},
    "rainbow_dragon":   {"name": "Rainbow Dragon",   "rar": "mythical",  "ico": "🌈", "power": 19_000_000_000},
    # Fantasy II - Haunted (канон 2021: Agony и Phantom Wolf)
    "skele":            {"name": "Skele",            "rar": "basic",     "ico": "💀", "power": 8_000_000_000},
    "ghost":            {"name": "Ghost",            "rar": "rare",      "ico": "👻", "power": 12_000_000_000},
    "reaper":           {"name": "Reaper",           "rar": "epic",      "ico": "☠️", "power": 18_500_000_000},
    "willow_wisp":      {"name": "Willow Wisp",      "rar": "legendary", "ico": "🕯", "power": 30_000_000_000},
    "shadow_griffin":   {"name": "Shadow Griffin",   "rar": "legendary", "ico": "🦅", "power": 43_000_000_000},
    "agony":            {"name": "Agony",            "rar": "mythical",  "ico": "😈", "power": 68_000_000_000},
    "phantom_wolf":     {"name": "Phantom Wolf",     "rar": "mythical",  "ico": "🐺", "power": 108_000_000_000},
    # Exclusive Shop (Release Update 0 + Fantasy Update 1) + Achievement Dragon
    "ach_dragon":       {"name": "Achievement Dragon","rar": "exclusive","ico": "🏅", "power": 50, "bf_mult": 0.85},
    "ex_doge":          {"name": "Doge",             "rar": "exclusive", "ico": "🐕", "power": 50, "bf_mult": 0.84},
    "ex_chest_mimic":   {"name": "Chest Mimic",      "rar": "exclusive", "ico": "📦", "power": 50, "bf_mult": 0.88},
    "ex_dominus_astra": {"name": "Dominus Astra",    "rar": "exclusive", "ico": "🌌", "power": 50, "bf_mult": 0.96},
    "ex_blobfish":      {"name": "Blobfish",         "rar": "exclusive", "ico": "🐡", "power": 50, "bf_mult": 0.86},
    "ex_electric_slime":{"name": "Electric Slime",   "rar": "exclusive", "ico": "⚡", "power": 50, "bf_mult": 0.90},
    "ex_galaxy_dragon": {"name": "Galaxy Dragon",    "rar": "exclusive", "ico": "🐉", "power": 50, "bf_mult": 0.98},
    # Только постоянные нужные Хуги (сезонные ивентовые хуги убраны до будущих ивентов)
    "huge_cat":         {"name": "Huge Cat",         "rar": "huge",      "ico": "🐱", "power": 100, "bf_mult": 1.15, "perm": True},
    "huge_crystal_dog": {"name": "Huge Crystal Dog", "rar": "huge",      "ico": "💎", "power": 100, "bf_mult": 1.18, "perm": True},
}

ALL_HUGE_IDS: Tuple[str, ...] = ("huge_cat", "huge_crystal_dog")

# Удерживаем адекватный масштаб чисел (2 -> ~5.4M у обычного Phantom Wolf)
for _pid, _pm in PETS.items():
    if _pm["rar"] not in ("huge", "exclusive") and _pm["power"] >= 1_000_000:
        _pm["power"] = max(55_000, int(_pm["power"] // 20))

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
    {"id": "dominus",   "world": "spawn", "cur": "coins", "name": "Dominus Egg",   "ico": "👑", "biome": "dominus", "cost": 1_000_000_000, "drops": [("dom_infernus", 43.0), ("dom_frigidus", 43.0), ("dom_empyreus", 13.0), ("domortuus", 0.99), ("huge_cat", 0.01)]},
    {"id": "enchanted_egg", "world": "fantasy", "cur": "fantasy_coins", "name": "Enchanted Egg", "ico": "✨", "biome": "enchanted", "cost": 7_500,     "drops": [("froggy", 46.0), ("cyclops", 31.0), ("enchanted_cat", 17.0), ("peacock", 5.2), ("fairy", 0.8)]},
    {"id": "relic_egg",     "world": "fantasy", "cur": "fantasy_coins", "name": "Relic Egg",     "ico": "🏛", "biome": "ancient",   "cost": 95_000,    "drops": [("goblin", 46.0), ("crocodile", 31.0), ("dino", 17.0), ("king_cobra", 5.2), ("ancient_sphinx", 0.8)]},
    {"id": "samurai_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Samurai Egg",   "ico": "⛩", "biome": "samurai",   "cost": 235_000,   "drops": [("panda", 46.0), ("axolotl", 31.0), ("white_tiger", 17.0), ("samurai_bull", 5.2), ("samurai_dragon", 0.8)]},
    {"id": "rainbow_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Rainbow Egg",   "ico": "🌈", "biome": "candy",     "cost": 1_000_000, "drops": [("cc_lamb", 47.0), ("rainbow_fish", 31.0), ("cupcake", 16.5), ("unicorn", 4.8), ("rainbow_dragon", 0.7)]},
    {"id": "haunted_egg",   "world": "fantasy", "cur": "fantasy_coins", "name": "Haunted Egg",   "ico": "👻", "biome": "haunted",   "cost": 3_500_000, "drops": [("skele", 54.0), ("ghost", 22.0), ("reaper", 21.0), ("willow_wisp", 2.2), ("shadow_griffin", 0.55), ("agony", 0.19), ("phantom_wolf", 0.06)]},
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

ACHIEVEMENTS: List[Tuple[str, str, int, str, int, int, Optional[str]]] = [
    ("brk_25",   "breaks",   25,  "Сломать 25 целей",          1_600,  1, None),
    ("brk_200",  "breaks",  200,  "Сломать 200 целей",         7_500,  2, None),
    ("egg_30",   "hatches",  30,  "Вылупить 30 яиц",           2_000,  1, None),
    ("egg_250",  "hatches", 250,  "Вылупить 250 яиц",         12_000,  2, None),
    ("gold_5",   "goldens",   5,  "Сделать 5 Golden петов",    4_000,  1, None),
    ("rb_3",     "rainbows",  3,  "Сделать 3 Rainbow петов",  12_500,  2, None),
    ("ench_10",  "enchants", 10,  "Зачаровать петов 10 раз",  16_000,  2, None),
    ("boss_3",   "bosses",    3,  "Разбить 3 босс-сундука",   20_000,  2, None),
    ("fant_1",   "fantasy",   1,  "Открыть Fantasy World",    26_000,  3, "ach_dragon"),
    ("huge_1",   "huges",     1,  "Выбить 1 Huge-питомца",    45_000,  3, None),
]

DAILY_QUESTS: List[Tuple[str, str, int, str, int, int]] = [
    ("dq_brk",  "breaks",  25, "Сломать 25 целей",           2_400, 1),
    ("dq_egg",  "hatches", 20, "Вылупить 20 яиц",            3_000, 1),
    ("dq_mch",  "goldens",  2, "Сделать 2 Golden/Rainbow",   4_000, 1),
    ("dq_boss", "sboss",    3, "Ударить Серверного Босса 3x", 5_000, 1),
]

INITIAL_UPDATE_LOGS: List[Tuple[str, str, str]] = [
    (
        "v1.0",
        "Релиз: Spawn World",
        "• Запущен первый мир (9 биомов от Town до Cave + Dominus Gate).\n"
        "• 17 яиц + Golden версии (x9), Auto-Delete и Pet Collection.\n"
        "• Машины: Golden, Fusing, Rainbow и Upgrades.\n"
        "• Magma Chest, AFK-фарм, Rank Rewards и Бусты.",
    ),
    (
        "v2.0",
        "Fantasy World I-II, Геймпассы, Чары и Трейд",
        "• Добавлен Fantasy World I и II (5 островов до Haunted Island и 5 новых яиц).\n"
        "• Enchanting Circle (13 чар, вкл. Glittering, Magnet, Royalty + авторолл).\n"
        "• 11 Геймпассов за Telegram Stars и Diamonds.\n"
        "• Живой фарм с HP-барами, Залп x5, Серверный Босс, Квесты, Достижения и P2P-трейд.\n"
        "• Топы по Монетам, Гемам и Силе команды.",
    ),
    (
        "v2.1",
        "Ребаланс и скрытые шансы",
        "• КД 10 секунд на сейфы.\n"
        "• Скрытые шансы редких питомцев в яйцах (?, ??, ???, ????).\n"
        "• Пересчёт силы петов без квадриллионов и снижение шансов на Huge.\n"
        "• Зачистка текстов и приведение Haunted Egg к канону PSX 2021.",
    ),
    (
        "v2.2",
        "Exclusive Shop 2021, Аддитивная удача и Апдейт-логи",
        "• Каноничный Exclusive Shop (Doge, Chest Mimic, Dominus Astra, Blobfish, Electric Slime, Galaxy Dragon) за Stars и Diamonds.\n"
        "• Dominus Egg приведён к канону PSX 2021 (Infernus, Frigidus, Empyreus, Domortuus).\n"
        "• Аддитивная удача (x1.75 + x2 = x2.75) и живое обновление процентов в таблице яиц.\n"
        "• Скрытая сила у Exclusive (???) и Huge (????), красные кнопки на закрытые яйца.\n"
        "• Убраны сезонные ивентовые хуги (оставлены постоянные Huge Cat и Huge Crystal Dog).\n"
        "• Баланс в золотую середину, добавлены /updatelog и сброс БД для бета-теста.",
    ),
]


def fmt_egg_chance(pet_id: str, ch: float) -> str:
    """Скрывает шансы редких петов как в PSX: ?, ??, ???, ????. Остальным показывает живой %."""
    rar = PETS.get(pet_id, {}).get("rar", "basic")
    if rar == "huge":
        return "????"
    if rar == "exclusive":
        return "???"
    if rar == "mythical":
        return "??"
    if rar == "legendary":
        return "?"
    return f"{ch:.1f}%".replace(".0%", "%")


def fmt_pet_power_display(pet_id: str, real_power: int) -> str:
    """Скрывает силу у Exclusive (???) и Huge (????), остальным показывает число."""
    rar = PETS.get(pet_id, {}).get("rar", "basic")
    if rar == "huge":
        return "????"
    if rar == "exclusive":
        return "???"
    return fmt_num(real_power)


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
