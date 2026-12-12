"""Конфигурация PSX Bot v2.0 (Spawn World + Fantasy World I & II)."""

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

BOT_VERSION = "v2.0"
AFK_MAX_MINUTES = 20
RANK_REWARD_COOLDOWN_SEC = 6 * 3600
VIP_CHEST_COOLDOWN_SEC = 4 * 3600
FARM_CLICK_CD_SEC = 0.75

# Здоровье личных Босс-сундуков локаций
MAGMA_CHEST_MAX_HP = 180_000_000
ANCIENT_CHEST_MAX_HP = 600_000_000_000
HAUNTED_CHEST_MAX_HP = 25_000_000_000_000
