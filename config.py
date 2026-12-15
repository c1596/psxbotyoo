"""Конфигурация PSX Bot v1.2 (Space & Steampunk — Tech World Часть 1)."""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent

BOT_TOKEN: str = (os.getenv("BOT_TOKEN") or "").strip()

_raw_owner = (os.getenv("OWNER_ID") or "0").strip()
OWNER_ID: int = int(_raw_owner) if _raw_owner.isdigit() else 0

DB_PATH: str = (os.getenv("DB_PATH") or str(BASE_DIR / "psx_game.db")).strip()
USE_RICH_MESSAGES: bool = (os.getenv("USE_RICH_MESSAGES", "1").strip().lower() not in ("0", "false", "no"))

BOT_VERSION = "v1.2"
AFK_MAX_MINUTES = 20
RANK_REWARD_COOLDOWN_SEC = 6 * 3600
VIP_CHEST_COOLDOWN_SEC = 4 * 3600
FARM_CLICK_CD_SEC = 0.85
SAFE_CLICK_CD_SEC = 10.0
FUSE_CD_SEC = 3.0

# КД открытия яиц (вручную и в фоновом Auto Hatch)
EGG_HATCH_CD_NORMAL = 3.0
EGG_HATCH_CD_SKIP = 1.2
AUTO_HATCH_MAX_MINUTES = 30

# Торговая Плаза, Странствующий Торговец и мягкий анти-макрос
PLAZA_FEE_PCT = 3
PLAZA_MAX_LOTS_PER_USER = 8
MERCHANT_DURATION_SEC = 600
MERCHANT_INTERVAL_SEC = 3600
MACRO_CHECK_CLICKS = 45

# Dark Matter Machine (слоты очереди и цена ускорения)
DM_SLOTS_BASE = 6
DM_SLOTS_VIP = 8
DM_SKIP_GEMS_PER_HOUR = 4_000
DM_SKIP_MIN_GEMS = 5_000

# Респавн-таймеры Босс-сундуков локаций (сек) — фикс бесконечного фарма зелек!
BOSS_RESPAWN_CD_SEC = {
    "magma":     5 * 60,
    "ancient":   10 * 60,
    "haunted":   10 * 60,
    "hell":      15 * 60,
    "heaven":    15 * 60,
    "tech":      20 * 60,
    "steampunk": 20 * 60,
}

# Усиленные HP босс-сундуков локаций (Хардкор-ребаланс 2.0 + Tech World)
MAGMA_CHEST_MAX_HP = 420_000_000
ANCIENT_CHEST_MAX_HP = 5_500_000_000
HAUNTED_CHEST_MAX_HP = 95_000_000_000
HELL_CHEST_MAX_HP = 300_000_000_000
HEAVEN_CHEST_MAX_HP = 1_200_000_000_000
TECH_CHEST_MAX_HP = 4_000_000_000_000
STEAMPUNK_CHEST_MAX_HP = 35_000_000_000_000
