"""Конфигурация PSX Bot v2.3 (Канон 2021: Release + Fantasy I-II)."""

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

BOT_VERSION = "v1.0"
AFK_MAX_MINUTES = 20
RANK_REWARD_COOLDOWN_SEC = 6 * 3600
VIP_CHEST_COOLDOWN_SEC = 4 * 3600
FARM_CLICK_CD_SEC = 0.80
SAFE_CLICK_CD_SEC = 10.0
EGG_HATCH_CD_NORMAL = 3.0
EGG_HATCH_CD_SKIP = 1.2
AUTO_HATCH_MAX_MINUTES = 30

# Каноничные HP гигантских сундуков PSX 2021 (Update 0 - Update 2)
MAGMA_CHEST_MAX_HP = 200_000_000
ANCIENT_CHEST_MAX_HP = 1_000_000_000
HAUNTED_CHEST_MAX_HP = 12_500_000_000
