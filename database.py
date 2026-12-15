"""Быстрая асинхронная SQLite-база (aiosqlite, 3-5 мс) для PSX Bot v1.2."""

from __future__ import annotations

import asyncio
import json
import math
import random
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import aiosqlite

import config
from data_world import (
    BANK_TIERS,
    BOOSTS_META,
    DAILY_STREAK_REWARDS,
    DM_MACHINE_COSTS,
    DM_MACHINE_TIMES,
    FREE_GIFTS_SCHEDULE,
    INITIAL_UPDATE_LOGS,
    PETS,
    REF_MILESTONES,
    TIERS,
)

DEFAULT_SETTINGS: Dict[str, str] = {
    "visits": "0",
    "maintenance": "0",
    "abuse_dur_min": "15",
    "srv_luck_mult": "1", "srv_luck_until": "0",
    "srv_coins_mult": "1", "srv_coins_until": "0",
    "srv_gems_mult": "1", "srv_gems_until": "0",
    "enchant_cost_gems": "10000",
    "merchant_auto": "1",
    "srv_dmg_mult": "1", "srv_dmg_until": "0",
    "srv_lbag_mult": "1", "srv_lbag_until": "0",
    "srv_magic_until": "0",
    "srv_eggdisc_until": "0",
    "srv_nocd_until": "0",
    "ev_huge_active": "0",
    "ev_huge_id": "huge_cat",
    "ev_huge_egg": "any",
    "ev_huge_chance": "0.05",
    "ev_huge_total": "0",
    "ev_huge_left": "0",
    "ev_huge_until": "0",
    "ab_drop_scope": "online",
}


def today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def yesterday_key() -> str:
    return (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")


class Database:
    """Асинхронная БД с постоянным соединением, RAM-кэшем и атомарными транзакциями."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.settings: Dict[str, str] = dict(DEFAULT_SETTINGS)
        self._conn: Optional[aiosqlite.Connection] = None
        self._lock: Optional[asyncio.Lock] = None
        self._top_cache: Dict[Tuple[str, int], Tuple[float, List[Dict[str, Any]]]] = {}
        self._rap_cache: Dict[str, Tuple[float, Optional[int]]] = {}

    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    def _clear_read_caches(self) -> None:
        self._top_cache.clear()
        self._rap_cache.clear()

    async def _ensure_conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            conn = await aiosqlite.connect(self.path)
            await conn.execute("PRAGMA journal_mode=WAL")
            await conn.execute("PRAGMA synchronous=NORMAL")
            await conn.execute("PRAGMA temp_store=MEMORY")
            await conn.execute("PRAGMA cache_size=-16000")
            await conn.execute("PRAGMA mmap_size=67108864")
            await conn.execute("PRAGMA busy_timeout=5000")
            self._conn = conn
        return self._conn

    @asynccontextmanager
    async def connect(self):
        """Постоянное переиспользуемое соединение SQLite с защитой asyncio.Lock."""
        async with self._get_lock():
            conn = await self._ensure_conn()
            conn.row_factory = None
            try:
                yield conn
            except Exception:
                try:
                    await conn.rollback()
                except Exception:
                    pass
                raise

    async def close(self) -> None:
        """Безопасно закрывает постоянное соединение (при остановке бота или загрузке новой БД)."""
        self._clear_read_caches()
        async with self._get_lock():
            if self._conn is not None:
                try:
                    await self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except Exception:
                    pass
                try:
                    await self._conn.close()
                except Exception:
                    pass
                self._conn = None

    def _quarantine_corrupted_db_if_needed(self) -> None:
        """Автозащита от повреждённого .db (например, после загрузки через браузер на хостинге)."""
        dbf = Path(self.path)
        dbf.parent.mkdir(parents=True, exist_ok=True)
        if not dbf.exists():
            return
        bad_db = False
        try:
            sz = dbf.stat().st_size
            if sz > 0:
                with dbf.open("rb") as fh:
                    if fh.read(16) != b"SQLite format 3\x00":
                        bad_db = True
            if not bad_db and sz > 0:
                tc = sqlite3.connect(str(dbf))
                try:
                    tc.execute("PRAGMA schema_version").fetchone()
                finally:
                    tc.close()
        except Exception:
            bad_db = True
        if bad_db:
            quarantine = dbf.with_name(f"{dbf.name}.corrupted_{int(time.time())}")
            try:
                dbf.rename(quarantine)
            except Exception:
                try:
                    dbf.unlink()
                except Exception:
                    pass
            for sfx in ("-wal", "-shm"):
                sf = Path(f"{self.path}{sfx}")
                if sf.exists():
                    try:
                        sf.unlink()
                    except Exception:
                        pass

    async def init(self) -> None:
        """Инициализирует/мигрирует схему БД под v1.2 и поднимает постоянное соединение."""
        await self.close()
        self._quarantine_corrupted_db_if_needed()

        async with self.connect() as conn:
            await conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT DEFAULT '',
                    full_name TEXT DEFAULT '',
                    coins INTEGER DEFAULT 1000,
                    fantasy_coins INTEGER DEFAULT 0,
                    tech_coins INTEGER DEFAULT 0,
                    diamonds INTEGER DEFAULT 100,
                    total_earned INTEGER DEFAULT 0,
                    team_power_cached INTEGER DEFAULT 2,
                    current_biome TEXT DEFAULT 'town',
                    unlocked_biomes_json TEXT DEFAULT '["town"]',
                    dominus_gate INTEGER DEFAULT 0,
                    heaven_gate INTEGER DEFAULT 0,
                    fantasy_unlocked INTEGER DEFAULT 0,
                    tech_unlocked INTEGER DEFAULT 0,
                    upgrades_json TEXT DEFAULT '{}',
                    gamepasses_json TEXT DEFAULT '[]',
                    auto_delete_json TEXT DEFAULT '[]',
                    target_hp_json TEXT DEFAULT '{}',
                    boss_cd_json TEXT DEFAULT '{}',
                    stats_json TEXT DEFAULT '{}',
                    achievements_json TEXT DEFAULT '[]',
                    magma_hp INTEGER DEFAULT 420000000,
                    afk_biome TEXT DEFAULT '',
                    afk_started_at INTEGER DEFAULT 0,
                    last_rank_claim INTEGER DEFAULT 0,
                    last_vip_claim INTEGER DEFAULT 0,
                    referred_by INTEGER DEFAULT 0,
                    ref_claimed_json TEXT DEFAULT '[]',
                    streak_day INTEGER DEFAULT 0,
                    streak_last_date TEXT DEFAULT '',
                    starter_step INTEGER DEFAULT 0,
                    notify_enabled INTEGER DEFAULT 1,
                    is_admin INTEGER DEFAULT 0,
                    is_banned INTEGER DEFAULT 0,
                    created_at INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS user_pets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    pet_id TEXT NOT NULL,
                    tier TEXT DEFAULT 'normal',
                    is_shiny INTEGER DEFAULT 0,
                    is_locked INTEGER DEFAULT 0,
                    equipped INTEGER DEFAULT 0,
                    in_bank INTEGER DEFAULT 0,
                    enchant TEXT DEFAULT '',
                    serial_num INTEGER DEFAULT 0,
                    created_at INTEGER DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_user_pets_uid ON user_pets(user_id);

                CREATE TABLE IF NOT EXISTS pet_collection (
                    user_id INTEGER NOT NULL,
                    entry_key TEXT NOT NULL,
                    PRIMARY KEY (user_id, entry_key)
                );

                CREATE TABLE IF NOT EXISTS pet_exists (
                    pet_key TEXT PRIMARY KEY,
                    total_count INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS user_boosts (
                    user_id INTEGER NOT NULL,
                    boost_key TEXT NOT NULL,
                    qty INTEGER DEFAULT 0,
                    active_until INTEGER DEFAULT 0,
                    PRIMARY KEY (user_id, boost_key)
                );

                CREATE TABLE IF NOT EXISTS daily_quests_progress (
                    day_key TEXT NOT NULL,
                    user_id INTEGER NOT NULL,
                    stat_key TEXT NOT NULL,
                    val INTEGER DEFAULT 0,
                    claimed INTEGER DEFAULT 0,
                    PRIMARY KEY (day_key, user_id, stat_key)
                );

                CREATE TABLE IF NOT EXISTS server_boss (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    max_hp INTEGER NOT NULL,
                    cur_hp INTEGER NOT NULL,
                    reward_gems INTEGER DEFAULT 8000,
                    huge_id TEXT DEFAULT 'huge_cat',
                    active INTEGER DEFAULT 1,
                    expires_at INTEGER DEFAULT 0,
                    created_at INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS server_boss_hits (
                    boss_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    damage INTEGER DEFAULT 0,
                    last_hit_at INTEGER DEFAULT 0,
                    PRIMARY KEY (boss_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS plaza_booths (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    seller_id INTEGER NOT NULL,
                    pet_inst_id INTEGER NOT NULL UNIQUE,
                    price_gems INTEGER NOT NULL,
                    created_at INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS plaza_rap_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pet_key TEXT NOT NULL,
                    price_gems INTEGER NOT NULL,
                    created_at INTEGER DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_rap_key ON plaza_rap_log(pet_key);

                CREATE TABLE IF NOT EXISTS merchant_visits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    starts_at INTEGER NOT NULL,
                    ends_at INTEGER NOT NULL,
                    lots_json TEXT DEFAULT '[]',
                    active INTEGER DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS merchant_buys (
                    visit_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    slot_idx INTEGER NOT NULL,
                    qty INTEGER DEFAULT 0,
                    PRIMARY KEY (visit_id, user_id, slot_idx)
                );

                CREATE TABLE IF NOT EXISTS free_gifts_daily (
                    day_key TEXT NOT NULL,
                    user_id INTEGER NOT NULL,
                    started_at INTEGER NOT NULL,
                    claimed_json TEXT DEFAULT '[]',
                    PRIMARY KEY (day_key, user_id)
                );

                CREATE TABLE IF NOT EXISTS dm_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    pet_id TEXT NOT NULL,
                    finish_at INTEGER NOT NULL,
                    created_at INTEGER DEFAULT 0,
                    notified INTEGER DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_dm_uid ON dm_queue(user_id);

                CREATE TABLE IF NOT EXISTS user_banks (
                    user_id INTEGER PRIMARY KEY,
                    tier INTEGER DEFAULT 0,
                    gems INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS referrals (
                    referred_id INTEGER PRIMARY KEY,
                    referrer_id INTEGER NOT NULL,
                    activated INTEGER DEFAULT 0,
                    created_at INTEGER DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_ref_referrer ON referrals(referrer_id);

                CREATE TABLE IF NOT EXISTS player_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    details TEXT NOT NULL,
                    created_at INTEGER DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_plogs_uid ON player_logs(user_id);

                CREATE TABLE IF NOT EXISTS promo_codes (
                    code TEXT PRIMARY KEY,
                    rew_kind TEXT NOT NULL,
                    rew_val INTEGER NOT NULL,
                    max_uses INTEGER DEFAULT 0,
                    used_count INTEGER DEFAULT 0,
                    active INTEGER DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS promo_uses (
                    code TEXT NOT NULL,
                    user_id INTEGER NOT NULL,
                    PRIMARY KEY (code, user_id)
                );

                CREATE TABLE IF NOT EXISTS update_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    version TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    created_at INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS admin_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    admin_id INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    created_at INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            # Автомиграция колонок users (для существующих баз v1.0 / v1.1)
            u_cols = {r[1] for r in await (await conn.execute("PRAGMA table_info(users)")).fetchall()}
            for col_name, col_def in (
                ("fantasy_coins", "INTEGER DEFAULT 0"),
                ("tech_coins", "INTEGER DEFAULT 0"),
                ("team_power_cached", "INTEGER DEFAULT 2"),
                ("fantasy_unlocked", "INTEGER DEFAULT 0"),
                ("heaven_gate", "INTEGER DEFAULT 0"),
                ("tech_unlocked", "INTEGER DEFAULT 0"),
                ("gamepasses_json", "TEXT DEFAULT '[]'"),
                ("target_hp_json", "TEXT DEFAULT '{}'"),
                ("boss_cd_json", "TEXT DEFAULT '{}'"),
                ("stats_json", "TEXT DEFAULT '{}'"),
                ("achievements_json", "TEXT DEFAULT '[]'"),
                ("last_vip_claim", "INTEGER DEFAULT 0"),
                ("referred_by", "INTEGER DEFAULT 0"),
                ("ref_claimed_json", "TEXT DEFAULT '[]'"),
                ("streak_day", "INTEGER DEFAULT 0"),
                ("streak_last_date", "TEXT DEFAULT ''"),
                ("starter_step", "INTEGER DEFAULT 0"),
                ("notify_enabled", "INTEGER DEFAULT 1"),
            ):
                if col_name not in u_cols:
                    await conn.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")

            p_cols = {r[1] for r in await (await conn.execute("PRAGMA table_info(user_pets)")).fetchall()}
            for col_name, col_def in (
                ("enchant", "TEXT DEFAULT ''"),
                ("in_bank", "INTEGER DEFAULT 0"),
            ):
                if col_name not in p_cols:
                    await conn.execute(f"ALTER TABLE user_pets ADD COLUMN {col_name} {col_def}")

            for k, v in DEFAULT_SETTINGS.items():
                await conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

            for code, kind, val in (
                ("SPAWN2021", "diamonds", 1500),
                ("HEAVEN11", "diamonds", 5000),
                ("TECH12", "diamonds", 7500),
            ):
                await conn.execute(
                    "INSERT OR IGNORE INTO promo_codes (code, rew_kind, rew_val, max_uses, used_count, active) "
                    "VALUES (?, ?, ?, 0, 0, 1)",
                    (code, kind, val),
                )

            now_ts = int(time.time())
            for idx, (ver, title, body) in enumerate(INITIAL_UPDATE_LOGS):
                await conn.execute(
                    "INSERT OR REPLACE INTO update_logs (version, title, body, created_at) "
                    "VALUES (?, ?, ?, COALESCE((SELECT created_at FROM update_logs WHERE version = ?), ?))",
                    (ver, title, body, ver, now_ts - (len(INITIAL_UPDATE_LOGS) - idx) * 60),
                )
            await conn.commit()
        await self.reload_settings()

    async def wipe_database(self) -> None:
        """Полный сброс игровых данных (промокоды и актуальная история обновлений сохраняются)."""
        async with self.connect() as conn:
            for tbl in (
                "users",
                "user_pets",
                "pet_collection",
                "pet_exists",
                "user_boosts",
                "daily_quests_progress",
                "server_boss",
                "server_boss_hits",
                "plaza_booths",
                "plaza_rap_log",
                "merchant_visits",
                "merchant_buys",
                "free_gifts_daily",
                "dm_queue",
                "user_banks",
                "referrals",
                "player_logs",
                "promo_uses",
                "admin_logs",
                "settings",
            ):
                await conn.execute(f"DELETE FROM {tbl}")
            await conn.execute(
                "DELETE FROM sqlite_sequence WHERE name IN "
                "('user_pets', 'server_boss', 'plaza_booths', 'plaza_rap_log', 'merchant_visits', 'dm_queue', 'player_logs', 'admin_logs')"
            )
            await conn.execute("UPDATE promo_codes SET used_count = 0")
            for k, v in DEFAULT_SETTINGS.items():
                await conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, v))
            await conn.commit()
        self._clear_read_caches()
        await self.reload_settings()

    async def reload_settings(self) -> None:
        async with self.connect() as conn:
            rows = await (await conn.execute("SELECT key, value FROM settings")).fetchall()
        merged = dict(DEFAULT_SETTINGS)
        for k, v in rows:
            merged[str(k)] = str(v)
        self.settings = merged

    def cfg_str(self, key: str) -> str:
        return str(self.settings.get(key, DEFAULT_SETTINGS.get(key, "")))

    def cfg_int(self, key: str) -> int:
        try:
            return int(float(self.cfg_str(key) or 0))
        except ValueError:
            return 0

    def cfg_float(self, key: str) -> float:
        try:
            return float(self.cfg_str(key) or 0.0)
        except ValueError:
            return 0.0

    async def set_setting(self, key: str, value: Any) -> None:
        sval = str(value)
        self.settings[key] = sval
        async with self.connect() as conn:
            await conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, sval))
            await conn.commit()

    async def inc_setting(self, key: str, delta: int = 1) -> int:
        nxt = self.cfg_int(key) + int(delta)
        await self.set_setting(key, nxt)
        return nxt

    # -------------------- ИСТОРИЯ ОБНОВЛЕНИЙ (/updatelog) --------------------

    async def list_update_logs(self) -> List[Dict[str, Any]]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            rows = await (await conn.execute("SELECT * FROM update_logs ORDER BY id DESC")).fetchall()
            return [dict(r) for r in rows]

    async def get_update_log(self, log_id: int) -> Optional[Dict[str, Any]]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute("SELECT * FROM update_logs WHERE id = ?", (log_id,))).fetchone()
            return dict(r) if r else None

    async def add_update_log(self, version: str, title: str, body: str) -> None:
        async with self.connect() as conn:
            await conn.execute(
                "INSERT OR REPLACE INTO update_logs (version, title, body, created_at) VALUES (?, ?, ?, ?)",
                (version.strip()[:24], title.strip()[:80], body.strip()[:2000], int(time.time())),
            )
            await conn.commit()

    # -------------------- ЖУРНАЛ ДЕЙСТВИЙ ИГРОКОВ (player_logs) --------------------

    async def log_player(self, uid: int, event_type: str, details: str) -> None:
        async with self.connect() as conn:
            await conn.execute(
                "INSERT INTO player_logs (user_id, event_type, details, created_at) VALUES (?, ?, ?, ?)",
                (int(uid), str(event_type)[:24], str(details)[:220], int(time.time())),
            )
            if random.random() < 0.05:
                await conn.execute(
                    "DELETE FROM player_logs WHERE id NOT IN (SELECT id FROM player_logs ORDER BY id DESC LIMIT 3000)"
                )
            await conn.commit()

    async def get_player_logs(
        self, uid: Optional[int] = None, event_type: Optional[str] = None, limit: int = 18
    ) -> List[Dict[str, Any]]:
        conds: List[str] = []
        args: List[Any] = []
        if uid is not None:
            conds.append("l.user_id = ?")
            args.append(int(uid))
        if event_type:
            conds.append("l.event_type = ?")
            args.append(str(event_type))
        where_s = ("WHERE " + " AND ".join(conds)) if conds else ""
        args.append(max(1, min(50, int(limit))))
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            rows = await (await conn.execute(
                f"SELECT l.*, u.full_name FROM player_logs l "
                f"LEFT JOIN users u ON l.user_id = u.user_id "
                f"{where_s} ORDER BY l.id DESC LIMIT ?",
                args,
            )).fetchall()
            return [dict(r) for r in rows]

    # -------------------- ПОЛЬЗОВАТЕЛИ --------------------

    async def ensure_user(self, uid: int, username: str = "", full_name: str = "") -> Tuple[Dict[str, Any], bool]:
        now = int(time.time())
        uname = (username or "").strip()
        fname = (full_name or "Player").strip()[:48]
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            row = await (await conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,))).fetchone()
            if row:
                if row["username"] != uname or row["full_name"] != fname:
                    await conn.execute("UPDATE users SET username = ?, full_name = ? WHERE user_id = ?", (uname, fname, uid))
                    await conn.commit()
                d = dict(row)
                d["username"] = uname
                d["full_name"] = fname
                return d, False

            is_adm = 1 if (config.OWNER_ID and uid == config.OWNER_ID) else 0
            await conn.execute(
                "INSERT INTO users (user_id, username, full_name, coins, fantasy_coins, tech_coins, diamonds, "
                "team_power_cached, magma_hp, is_admin, created_at) "
                "VALUES (?, ?, ?, 1000, 0, 0, 100, 2, ?, ?, ?)",
                (uid, uname, fname, config.MAGMA_CHEST_MAX_HP, is_adm, now),
            )
            await conn.execute(
                "INSERT INTO user_pets (user_id, pet_id, tier, is_shiny, is_locked, equipped, in_bank, enchant, serial_num, created_at) "
                "VALUES (?, 'cat', 'normal', 0, 0, 1, 0, '', 0, ?)",
                (uid, now),
            )
            await conn.execute("INSERT OR IGNORE INTO pet_collection (user_id, entry_key) VALUES (?, 'cat:normal')", (uid,))
            await conn.execute(
                "INSERT OR IGNORE INTO user_boosts (user_id, boost_key, qty, active_until) VALUES (?, 'triple_coins', 1, 0)",
                (uid,),
            )
            await conn.commit()
            fresh = await (await conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,))).fetchone()
            return dict(fresh), True

    async def get_user(self, uid: int) -> Optional[Dict[str, Any]]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,))).fetchone()
            return dict(r) if r else None

    async def find_user(self, query: str) -> Optional[Dict[str, Any]]:
        q = (query or "").strip()
        if not q:
            return None
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            if q.isdigit():
                r = await (await conn.execute("SELECT * FROM users WHERE user_id = ?", (int(q),))).fetchone()
                return dict(r) if r else None
            clean = q.lstrip("@")
            r = await (await conn.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(?) LIMIT 1", (clean,))).fetchone()
            if r:
                return dict(r)
            r = await (await conn.execute("SELECT * FROM users WHERE LOWER(full_name) LIKE LOWER(?) LIMIT 1", (f"%{clean}%",))).fetchone()
            return dict(r) if r else None

    async def list_users_page(self, page: int = 0, per: int = 8) -> Tuple[List[Dict[str, Any]], int]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            tot = (await (await conn.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
            rows = await (await conn.execute(
                "SELECT * FROM users ORDER BY team_power_cached DESC, coins DESC LIMIT ? OFFSET ?",
                (per, max(0, page) * per),
            )).fetchall()
            return [dict(r) for r in rows], int(tot or 0)

    async def update_user(self, uid: int, **fields: Any) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k} = ?" for k in fields)
        async with self.connect() as conn:
            await conn.execute(f"UPDATE users SET {cols} WHERE user_id = ?", [*fields.values(), uid])
            await conn.commit()

    async def add_currency(
        self,
        uid: int,
        coins: int = 0,
        fantasy_coins: int = 0,
        tech_coins: int = 0,
        diamonds: int = 0,
        earned: int = 0,
    ) -> None:
        async with self.connect() as conn:
            await conn.execute(
                "UPDATE users SET coins = MAX(0, coins + ?), fantasy_coins = MAX(0, fantasy_coins + ?), "
                "tech_coins = MAX(0, tech_coins + ?), diamonds = MAX(0, diamonds + ?), "
                "total_earned = MAX(0, total_earned + ?) WHERE user_id = ?",
                (int(coins), int(fantasy_coins), int(tech_coins), int(diamonds), max(0, int(earned)), uid),
            )
            await conn.commit()

    async def is_admin(self, uid: int) -> bool:
        if config.OWNER_ID and uid == config.OWNER_ID:
            return True
        u = await self.get_user(uid)
        return bool(u and int(u.get("is_admin") or 0) == 1)

    async def grant_gamepass(self, uid: int, gp_key: str) -> Tuple[bool, str]:
        u = await self.get_user(uid)
        if not u:
            return False, "Игрок не найден."
        try:
            cur = json.loads(u.get("gamepasses_json") or "[]")
            if not isinstance(cur, list):
                cur = []
        except Exception:
            cur = []
        if gp_key in cur:
            return False, "Этот геймпасс уже куплен."
        cur.append(gp_key)
        await self.update_user(uid, gamepasses_json=json.dumps(sorted(set(cur))))
        return True, "Геймпасс активирован."

    async def revoke_gamepass(self, uid: int, gp_key: str) -> None:
        u = await self.get_user(uid)
        if not u:
            return
        try:
            cur = [x for x in json.loads(u.get("gamepasses_json") or "[]") if x != gp_key]
        except Exception:
            cur = []
        await self.update_user(uid, gamepasses_json=json.dumps(cur))

    async def inc_stat_and_quest(self, uid: int, stat_key: str, delta: int = 1) -> None:
        if delta <= 0:
            return
        dkey = today_key()
        async with self.connect() as conn:
            r = await (await conn.execute("SELECT stats_json FROM users WHERE user_id = ?", (uid,))).fetchone()
            try:
                st = json.loads((r[0] if r else "{}") or "{}")
            except Exception:
                st = {}
            st[stat_key] = int(st.get(stat_key, 0)) + int(delta)
            await conn.execute("UPDATE users SET stats_json = ? WHERE user_id = ?", (json.dumps(st), uid))
            await conn.execute(
                "INSERT INTO daily_quests_progress (day_key, user_id, stat_key, val, claimed) VALUES (?, ?, ?, ?, 0) "
                "ON CONFLICT(day_key, user_id, stat_key) DO UPDATE SET val = val + excluded.val",
                (dkey, uid, stat_key, int(delta)),
            )
            await conn.commit()

    async def get_daily_quests_state(self, uid: int) -> Dict[str, Tuple[int, bool]]:
        dkey = today_key()
        async with self.connect() as conn:
            rows = await (await conn.execute(
                "SELECT stat_key, val, claimed FROM daily_quests_progress WHERE day_key = ? AND user_id = ?",
                (dkey, uid),
            )).fetchall()
        return {str(r[0]): (int(r[1] or 0), bool(r[2])) for r in rows}

    async def mark_daily_quest_claimed(self, uid: int, stat_key: str) -> None:
        dkey = today_key()
        async with self.connect() as conn:
            await conn.execute(
                "INSERT INTO daily_quests_progress (day_key, user_id, stat_key, val, claimed) VALUES (?, ?, ?, 0, 1) "
                "ON CONFLICT(day_key, user_id, stat_key) DO UPDATE SET claimed = 1",
                (dkey, uid, stat_key),
            )
            await conn.commit()

    # -------------------- ПИТОМЦЫ (С ЗАЩИТОЙ PLAZA И BANK) --------------------

    async def get_plaza_pet_ids(self, uid: Optional[int] = None) -> Set[int]:
        async with self.connect() as conn:
            if uid is None:
                rows = await (await conn.execute("SELECT pet_inst_id FROM plaza_booths")).fetchall()
            else:
                rows = await (await conn.execute("SELECT pet_inst_id FROM plaza_booths WHERE seller_id = ?", (uid,))).fetchall()
            return {int(r[0]) for r in rows}

    async def get_pets(self, uid: int, only_equipped: bool = False, include_bank: bool = False) -> List[Dict[str, Any]]:
        q = (
            "SELECT p.*, pb.id AS plaza_lot_id, pb.price_gems AS plaza_price "
            "FROM user_pets p LEFT JOIN plaza_booths pb ON pb.pet_inst_id = p.id "
            "WHERE p.user_id = ?"
        )
        if not include_bank:
            q += " AND COALESCE(p.in_bank, 0) = 0"
        if only_equipped:
            q += " AND p.equipped = 1"
        q += " ORDER BY p.id DESC"
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            return [dict(r) for r in await (await conn.execute(q, (uid,))).fetchall()]

    async def get_pet(self, uid: int, inst_id: int) -> Optional[Dict[str, Any]]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute(
                "SELECT p.*, pb.id AS plaza_lot_id, pb.price_gems AS plaza_price "
                "FROM user_pets p LEFT JOIN plaza_booths pb ON pb.pet_inst_id = p.id "
                "WHERE p.id = ? AND p.user_id = ?",
                (inst_id, uid),
            )).fetchone()
            return dict(r) if r else None

    async def add_pet(
        self, uid: int, pet_id: str, tier: str = "normal", is_shiny: int = 0, equipped: int = 0, enchant: str = ""
    ) -> Tuple[int, int]:
        meta = PETS.get(pet_id)
        if not meta:
            return 0, 0
        now = int(time.time())
        rar = meta["rar"]
        eff_enchant = enchant or str(meta.get("fixed_enchants") or "")
        serial = 0
        async with self.connect() as conn:
            if rar in ("huge", "exclusive"):
                ekey = f"{pet_id}:{tier}"
                await conn.execute(
                    "INSERT INTO pet_exists (pet_key, total_count) VALUES (?, 1) "
                    "ON CONFLICT(pet_key) DO UPDATE SET total_count = total_count + 1",
                    (ekey,),
                )
                r = await (await conn.execute("SELECT total_count FROM pet_exists WHERE pet_key = ?", (ekey,))).fetchone()
                serial = int(r[0]) if r else 1
            cur = await conn.execute(
                "INSERT INTO user_pets (user_id, pet_id, tier, is_shiny, is_locked, equipped, in_bank, enchant, serial_num, created_at) "
                "VALUES (?, ?, ?, 0, ?, ?, 0, ?, ?, ?)",
                (uid, pet_id, tier, 1 if rar in ("huge", "exclusive") else 0, int(equipped), eff_enchant, serial, now),
            )
            iid = int(cur.lastrowid)
            await conn.execute("INSERT OR IGNORE INTO pet_collection (user_id, entry_key) VALUES (?, ?)", (uid, f"{pet_id}:{tier}"))
            await conn.commit()
        if rar == "huge":
            await self.inc_stat_and_quest(uid, "huges", 1)
        return iid, serial

    async def set_pet_enchant(self, uid: int, inst_id: int, enchant_str: str) -> None:
        async with self.connect() as conn:
            await conn.execute(
                "UPDATE user_pets SET enchant = ? WHERE id = ? AND user_id = ? AND COALESCE(in_bank, 0) = 0",
                (enchant_str, inst_id, uid),
            )
            await conn.commit()

    async def delete_pets(self, uid: int, inst_ids: List[int]) -> int:
        ids = [int(x) for x in inst_ids if int(x) > 0]
        if not ids:
            return 0
        ph = ",".join("?" for _ in ids)
        async with self.connect() as conn:
            cur = await conn.execute(
                f"DELETE FROM user_pets WHERE user_id = ? AND id IN ({ph}) "
                f"AND is_locked = 0 AND equipped = 0 AND COALESCE(in_bank, 0) = 0 "
                f"AND id NOT IN (SELECT pet_inst_id FROM plaza_booths)",
                [uid, *ids],
            )
            await conn.commit()
            return int(cur.rowcount or 0)

    async def set_equipped_ids(self, uid: int, inst_ids: List[int]) -> None:
        async with self.connect() as conn:
            await conn.execute("UPDATE user_pets SET equipped = 0 WHERE user_id = ?", (uid,))
            if inst_ids:
                ph = ",".join("?" for _ in inst_ids)
                await conn.execute(
                    f"UPDATE user_pets SET equipped = 1 WHERE user_id = ? AND id IN ({ph}) "
                    f"AND COALESCE(in_bank, 0) = 0 "
                    f"AND id NOT IN (SELECT pet_inst_id FROM plaza_booths)",
                    [uid, *inst_ids],
                )
            await conn.commit()

    async def toggle_pet_lock(self, uid: int, inst_id: int) -> Tuple[bool, int]:
        async with self.connect() as conn:
            r = await (await conn.execute(
                "SELECT is_locked, in_bank FROM user_pets WHERE id = ? AND user_id = ?", (inst_id, uid)
            )).fetchone()
            if not r or int(r[1] or 0) == 1:
                return False, 0
            nxt = 0 if int(r[0] or 0) else 1
            await conn.execute("UPDATE user_pets SET is_locked = ? WHERE id = ? AND user_id = ?", (nxt, inst_id, uid))
            await conn.commit()
            return True, nxt

    async def execute_p2p_trade(
        self, u1: int, p1_ids: List[int], g1: int, u2: int, p2_ids: List[int], g2: int
    ) -> Tuple[bool, str]:
        g1, g2 = max(0, int(g1)), max(0, int(g2))
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            r1 = await (await conn.execute("SELECT diamonds FROM users WHERE user_id = ?", (u1,))).fetchone()
            r2 = await (await conn.execute("SELECT diamonds FROM users WHERE user_id = ?", (u2,))).fetchone()
            if not r1 or not r2 or int(r1["diamonds"]) < g1 or int(r2["diamonds"]) < g2:
                return False, "У одного из игроков не хватает гемов."
            for owner, pids in ((u1, p1_ids), (u2, p2_ids)):
                for pid in pids:
                    pr = await (await conn.execute(
                        "SELECT p.id, p.user_id, p.equipped, p.is_locked, COALESCE(p.in_bank, 0) AS in_bank, pb.id AS lot_id "
                        "FROM user_pets p LEFT JOIN plaza_booths pb ON pb.pet_inst_id = p.id WHERE p.id = ?",
                        (pid,),
                    )).fetchone()
                    if (
                        not pr
                        or int(pr["user_id"]) != owner
                        or int(pr["equipped"])
                        or int(pr["is_locked"])
                        or int(pr["in_bank"])
                        or pr["lot_id"]
                    ):
                        return False, "Один из питомцев уже недоступен (надет, под замком, в банке или на Плазе)."

            if g1 > 0:
                await conn.execute("UPDATE users SET diamonds = diamonds - ? WHERE user_id = ?", (g1, u1))
                await conn.execute("UPDATE users SET diamonds = diamonds + ? WHERE user_id = ?", (g1, u2))
            if g2 > 0:
                await conn.execute("UPDATE users SET diamonds = diamonds - ? WHERE user_id = ?", (g2, u2))
                await conn.execute("UPDATE users SET diamonds = diamonds + ? WHERE user_id = ?", (g2, u1))
            for pid in p1_ids:
                pr = await (await conn.execute("SELECT pet_id, tier FROM user_pets WHERE id = ?", (pid,))).fetchone()
                await conn.execute("UPDATE user_pets SET user_id = ?, equipped = 0 WHERE id = ?", (u2, pid))
                if pr:
                    await conn.execute("INSERT OR IGNORE INTO pet_collection (user_id, entry_key) VALUES (?, ?)", (u2, f"{pr['pet_id']}:{pr['tier']}"))
            for pid in p2_ids:
                pr = await (await conn.execute("SELECT pet_id, tier FROM user_pets WHERE id = ?", (pid,))).fetchone()
                await conn.execute("UPDATE user_pets SET user_id = ?, equipped = 0 WHERE id = ?", (u1, pid))
                if pr:
                    await conn.execute("INSERT OR IGNORE INTO pet_collection (user_id, entry_key) VALUES (?, ?)", (u1, f"{pr['pet_id']}:{pr['tier']}"))
            await conn.commit()
        await self.log_player(u1, "trade", f"Сделка с {u2}: отдал {len(p1_ids)}п/{g1}💎, получил {len(p2_ids)}п/{g2}💎")
        return True, "Обмен завершён."

    async def get_collection_entries(self, uid: int) -> Set[str]:
        async with self.connect() as conn:
            rows = await (await conn.execute("SELECT entry_key FROM pet_collection WHERE user_id = ?", (uid,))).fetchall()
            return {str(r[0]) for r in rows}

    async def get_exist_count(self, pet_id: str, tier: str = "normal") -> int:
        async with self.connect() as conn:
            r = await (await conn.execute("SELECT total_count FROM pet_exists WHERE pet_key = ?", (f"{pet_id}:{tier}",))).fetchone()
            return int(r[0]) if r else 0

    # -------------------- 🟣 DARK MATTER MACHINE (v1.2) --------------------

    async def list_dm_jobs(self, uid: int) -> List[Dict[str, Any]]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            rows = await (await conn.execute(
                "SELECT * FROM dm_queue WHERE user_id = ? ORDER BY finish_at ASC, id ASC", (uid,)
            )).fetchall()
            return [dict(r) for r in rows]

    async def start_dm_job(self, uid: int, pet_id: str, count: int, is_vip: bool = False) -> Tuple[bool, str]:
        """Атомарно загружает 1-6 Rainbow копий в Dark Matter Machine (100% шанс, таймер 24ч..30м)."""
        meta = PETS.get(pet_id)
        if not meta or meta["rar"] in ("exclusive", "huge"):
            return False, "Exclusive и Huge нельзя загружать в Dark Matter Machine."
        count = max(1, min(6, int(count)))
        max_slots = config.DM_SLOTS_VIP if is_vip else config.DM_SLOTS_BASE
        cost = DM_MACHINE_COSTS[count]
        dur = DM_MACHINE_TIMES[count]
        now = int(time.time())

        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            cur_jobs = int((await (await conn.execute("SELECT COUNT(*) FROM dm_queue WHERE user_id = ?", (uid,))).fetchone())[0] or 0)
            if cur_jobs >= max_slots:
                return False, f"Все слоты Dark Matter заняты ({cur_jobs}/{max_slots})."
            u = await (await conn.execute("SELECT diamonds FROM users WHERE user_id = ?", (uid,))).fetchone()
            if not u or int(u["diamonds"]) < cost:
                return False, f"Нужно {cost:,} 💎."

            cands = await (await conn.execute(
                "SELECT id FROM user_pets WHERE user_id = ? AND pet_id = ? AND tier = 'rainbow' "
                "AND equipped = 0 AND is_locked = 0 AND COALESCE(in_bank, 0) = 0 "
                "AND id NOT IN (SELECT pet_inst_id FROM plaza_booths) "
                "ORDER BY id ASC LIMIT ?",
                (uid, pet_id, count),
            )).fetchall()
            if len(cands) < count:
                return False, f"Нужно {count} свободных Rainbow копий (доступно {len(cands)})."

            ids = [int(r["id"]) for r in cands]
            ph = ",".join("?" for _ in ids)
            await conn.execute("UPDATE users SET diamonds = diamonds - ? WHERE user_id = ?", (cost, uid))
            await conn.execute(f"DELETE FROM user_pets WHERE id IN ({ph}) AND user_id = ?", [*ids, uid])
            await conn.execute(
                "INSERT INTO dm_queue (user_id, pet_id, finish_at, created_at, notified) VALUES (?, ?, ?, ?, 0)",
                (uid, pet_id, now + dur, now),
            )
            await conn.commit()

        await self.log_player(uid, "dm", f"Загрузил {count}x RB {meta['name']} в Dark Matter ({dur // 60}м)")
        return True, f"🟣 {meta['name']} загружен в Dark Matter Machine ({count}x RB -> готов через {dur // 60} мин)!"

    async def skip_dm_job(self, uid: int, job_id: int) -> Tuple[bool, str]:
        """Мгновенно завершает таймер слота Dark Matter за 💎 Diamonds."""
        now = int(time.time())
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            j = await (await conn.execute(
                "SELECT * FROM dm_queue WHERE id = ? AND user_id = ?", (job_id, uid)
            )).fetchone()
            if not j:
                return False, "Слот не найден."
            left = max(0, int(j["finish_at"]) - now)
            if left <= 0:
                return False, "Питомец уже готов! Нажмите «Забрать»."
            hrs = max(1, int(math.ceil(left / 3600.0)))
            cost = max(config.DM_SKIP_MIN_GEMS, hrs * config.DM_SKIP_GEMS_PER_HOUR)
            u = await (await conn.execute("SELECT diamonds FROM users WHERE user_id = ?", (uid,))).fetchone()
            if not u or int(u["diamonds"]) < cost:
                return False, f"Для ускорения нужно {cost:,} 💎."
            await conn.execute("UPDATE users SET diamonds = diamonds - ? WHERE user_id = ?", (cost, uid))
            await conn.execute("UPDATE dm_queue SET finish_at = ?, notified = 1 WHERE id = ?", (now, job_id))
            await conn.commit()
        return True, f"⚡ Ускорено за {cost:,} 💎! Теперь можно забрать Dark Matter питомца."

    async def claim_dm_job(self, uid: int, job_id: int, fresh_enchant: str = "", inv_cap: int = 9999) -> Tuple[bool, str]:
        """Забирает готового 🟣 Dark Matter питомца (x20 силы, со свежими энчантами)."""
        now = int(time.time())
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            j = await (await conn.execute(
                "SELECT * FROM dm_queue WHERE id = ? AND user_id = ?", (job_id, uid)
            )).fetchone()
            if not j:
                return False, "Слот не найден."
            if int(j["finish_at"]) > now:
                return False, f"Ещё не готов (осталось {int(j['finish_at']) - now}с)."
            cur_inv = int((await (await conn.execute(
                "SELECT COUNT(*) FROM user_pets WHERE user_id = ? AND COALESCE(in_bank, 0) = 0", (uid,)
            )).fetchone())[0] or 0)
            if cur_inv >= inv_cap:
                return False, f"Инвентарь полон ({cur_inv}/{inv_cap}). Освободите 1 место!"

            pid = str(j["pet_id"])
            await conn.execute("DELETE FROM dm_queue WHERE id = ?", (job_id,))
            await conn.commit()

        await self.add_pet(uid, pid, "dark_matter", is_shiny=0, enchant=fresh_enchant)
        await self.inc_stat_and_quest(uid, "dark_matters", 1)
        m = PETS.get(pid, {"name": pid})
        await self.log_player(uid, "dm", f"Забрал 🟣 Dark Matter {m['name']}")
        return True, f"🟣 Получен Dark Matter {m['name']} (сила x20)!"

    async def pop_ready_dm_notifications(self) -> List[Dict[str, Any]]:
        """Возвращает готовые Dark Matter слоты игроков с включёнными уведомлениями."""
        now = int(time.time())
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            rows = [dict(r) for r in await (await conn.execute(
                "SELECT q.id, q.user_id, q.pet_id FROM dm_queue q "
                "JOIN users u ON u.user_id = q.user_id "
                "WHERE q.finish_at <= ? AND COALESCE(q.notified, 0) = 0 AND COALESCE(u.notify_enabled, 1) = 1 "
                "LIMIT 25",
                (now,),
            )).fetchall()]
            if rows:
                ids = [int(r["id"]) for r in rows]
                ph = ",".join("?" for _ in ids)
                await conn.execute(f"UPDATE dm_queue SET notified = 1 WHERE id IN ({ph})", ids)
                await conn.commit()
            return rows

    # -------------------- 🏦 BANK (ХРАНИЛИЩЕ БЕЗ АБУЗНЫХ ПРОЦЕНТОВ, v1.2) --------------------

    async def get_bank(self, uid: int) -> Dict[str, Any]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute("SELECT tier, gems FROM user_banks WHERE user_id = ?", (uid,))).fetchone()
            pet_cnt = int((await (await conn.execute(
                "SELECT COUNT(*) FROM user_pets WHERE user_id = ? AND COALESCE(in_bank, 0) = 1", (uid,)
            )).fetchone())[0] or 0)
        tier = int(r["tier"]) if r else 0
        gems = int(r["gems"]) if r else 0
        spec = BANK_TIERS.get(tier, {"pets": 0, "gems": 0})
        return {
            "tier": tier,
            "gems": gems,
            "pet_cnt": pet_cnt,
            "max_pets": int(spec["pets"]),
            "max_gems": int(spec["gems"]),
        }

    async def upgrade_bank(self, uid: int) -> Tuple[bool, str]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute("SELECT tier FROM user_banks WHERE user_id = ?", (uid,))).fetchone()
            cur_tier = int(r["tier"]) if r else 0
            nxt_tier = cur_tier + 1
            spec = BANK_TIERS.get(nxt_tier)
            if not spec:
                return False, "Банк уже максимального 8-го уровня!"
            cost = int(spec["cost"])
            u = await (await conn.execute("SELECT diamonds FROM users WHERE user_id = ?", (uid,))).fetchone()
            if not u or int(u["diamonds"]) < cost:
                return False, f"Нужно {cost:,} 💎."
            await conn.execute("UPDATE users SET diamonds = diamonds - ? WHERE user_id = ?", (cost, uid))
            await conn.execute(
                "INSERT INTO user_banks (user_id, tier, gems) VALUES (?, ?, 0) "
                "ON CONFLICT(user_id) DO UPDATE SET tier = excluded.tier",
                (uid, nxt_tier),
            )
            await conn.commit()
        return True, f"🏦 Банк улучшен до Tier {nxt_tier} ({spec['pets']} петов / {spec['gems']:,} 💎)!"

    async def get_bank_pets(self, uid: int) -> List[Dict[str, Any]]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            rows = await (await conn.execute(
                "SELECT * FROM user_pets WHERE user_id = ? AND COALESCE(in_bank, 0) = 1 ORDER BY id DESC", (uid,)
            )).fetchall()
            return [dict(r) for r in rows]

    async def bank_deposit_gems(self, uid: int, amt: int) -> Tuple[bool, str]:
        amt = int(amt)
        if amt <= 0:
            return False, "Введите положительную сумму."
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            b = await (await conn.execute("SELECT tier, gems FROM user_banks WHERE user_id = ?", (uid,))).fetchone()
            if not b or int(b["tier"]) <= 0:
                return False, "Сначала откройте Банк (Tier 1)."
            max_g = int(BANK_TIERS[int(b["tier"])]["gems"])
            cur_g = int(b["gems"])
            if cur_g + amt > max_g:
                return False, f"Превышен лимит хранилища ({max_g:,} 💎). Свободно: {max(0, max_g - cur_g):,} 💎."
            u = await (await conn.execute("SELECT diamonds FROM users WHERE user_id = ?", (uid,))).fetchone()
            if not u or int(u["diamonds"]) < amt:
                return False, "Недостаточно 💎 на руках."
            await conn.execute("UPDATE users SET diamonds = diamonds - ? WHERE user_id = ?", (amt, uid))
            await conn.execute("UPDATE user_banks SET gems = gems + ? WHERE user_id = ?", (amt, uid))
            await conn.commit()
        return True, f"🏦 Вложено в Банк: +{amt:,} 💎."

    async def bank_withdraw_gems(self, uid: int, amt: int) -> Tuple[bool, str]:
        amt = int(amt)
        if amt <= 0:
            return False, "Введите положительную сумму."
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            b = await (await conn.execute("SELECT tier, gems FROM user_banks WHERE user_id = ?", (uid,))).fetchone()
            if not b or int(b["tier"]) <= 0:
                return False, "У вас нет Банка."
            if int(b["gems"]) < amt:
                return False, f"В Банке только {int(b['gems']):,} 💎."
            await conn.execute("UPDATE user_banks SET gems = gems - ? WHERE user_id = ?", (amt, uid))
            await conn.execute("UPDATE users SET diamonds = diamonds + ? WHERE user_id = ?", (amt, uid))
            await conn.commit()
        return True, f"🏦 Снято из Банка: +{amt:,} 💎."

    async def bank_deposit_pet(self, uid: int, inst_id: int) -> Tuple[bool, str]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            b = await (await conn.execute("SELECT tier FROM user_banks WHERE user_id = ?", (uid,))).fetchone()
            if not b or int(b["tier"]) <= 0:
                return False, "Сначала откройте Банк (Tier 1)."
            max_p = int(BANK_TIERS[int(b["tier"])]["pets"])
            cur_p = int((await (await conn.execute(
                "SELECT COUNT(*) FROM user_pets WHERE user_id = ? AND COALESCE(in_bank, 0) = 1", (uid,)
            )).fetchone())[0] or 0)
            if cur_p >= max_p:
                return False, f"Хранилище петов заполнено ({cur_p}/{max_p})."
            pr = await (await conn.execute(
                "SELECT p.*, pb.id AS lot_id FROM user_pets p LEFT JOIN plaza_booths pb ON pb.pet_inst_id = p.id "
                "WHERE p.id = ? AND p.user_id = ?",
                (inst_id, uid),
            )).fetchone()
            if not pr:
                return False, "Питомец не найден."
            if int(pr["in_bank"] or 0) == 1:
                return False, "Питомец уже в Банке."
            if int(pr["equipped"]) == 1:
                return False, "Сначала снимите питомца с команды."
            if pr["lot_id"]:
                return False, "Сначала снимите питомца со стенда Плазы."
            await conn.execute("UPDATE user_pets SET in_bank = 1, equipped = 0 WHERE id = ? AND user_id = ?", (inst_id, uid))
            await conn.commit()
        return True, "🏦 Питомец перенесён в Банк."

    async def bank_withdraw_pet(self, uid: int, inst_id: int, inv_cap: int = 9999) -> Tuple[bool, str]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            cur_inv = int((await (await conn.execute(
                "SELECT COUNT(*) FROM user_pets WHERE user_id = ? AND COALESCE(in_bank, 0) = 0", (uid,)
            )).fetchone())[0] or 0)
            if cur_inv >= inv_cap:
                return False, f"Инвентарь полон ({cur_inv}/{inv_cap})."
            cur = await conn.execute(
                "UPDATE user_pets SET in_bank = 0 WHERE id = ? AND user_id = ? AND COALESCE(in_bank, 0) = 1",
                (inst_id, uid),
            )
            await conn.commit()
            if int(cur.rowcount or 0) <= 0:
                return False, "Питомец не найден в Банке."
        return True, "🐾 Питомец возвращён в Инвентарь."

    # -------------------- 🤝 РЕФЕРАЛЬНАЯ СИСТЕМА И FRIENDS BOOST (v1.2) --------------------

    async def register_referral(self, uid: int, referrer_id: int) -> bool:
        """Привязывает нового игрока к пригласившему (с защитой от саморефа)."""
        uid, referrer_id = int(uid), int(referrer_id)
        if uid <= 0 or referrer_id <= 0 or uid == referrer_id:
            return False
        async with self.connect() as conn:
            ref_exists = await (await conn.execute("SELECT 1 FROM users WHERE user_id = ?", (referrer_id,))).fetchone()
            if not ref_exists:
                return False
            already = await (await conn.execute("SELECT 1 FROM referrals WHERE referred_id = ?", (uid,))).fetchone()
            if already:
                return False
            await conn.execute(
                "INSERT INTO referrals (referred_id, referrer_id, activated, created_at) VALUES (?, ?, 0, ?)",
                (uid, referrer_id, int(time.time())),
            )
            await conn.execute("UPDATE users SET referred_by = ? WHERE user_id = ?", (referrer_id, uid))
            await conn.commit()
        return True

    async def activate_referral_if_needed(self, uid: int) -> Optional[int]:
        """Активирует реферала при открытии Forest. Возвращает referrer_id при первой активации."""
        async with self.connect() as conn:
            r = await (await conn.execute(
                "SELECT referrer_id, activated FROM referrals WHERE referred_id = ?", (uid,)
            )).fetchone()
            if not r or int(r[1] or 0) == 1:
                return None
            referrer_id = int(r[0])
            await conn.execute("UPDATE referrals SET activated = 1 WHERE referred_id = ?", (uid,))
            # Бонус другу за старт (+2 500 💎) и пригласившему (+3 000 💎)
            await conn.execute("UPDATE users SET diamonds = diamonds + 2500 WHERE user_id = ?", (uid,))
            await conn.execute("UPDATE users SET diamonds = diamonds + 3000 WHERE user_id = ?", (referrer_id,))
            await conn.commit()
        await self.log_player(referrer_id, "ref", f"Активирован друг {uid} (+3 000💎)")
        return referrer_id

    async def get_ref_active_count(self, uid: int) -> int:
        async with self.connect() as conn:
            r = await (await conn.execute(
                "SELECT COUNT(*) FROM referrals WHERE referrer_id = ? AND activated = 1", (uid,)
            )).fetchone()
            return int(r[0] or 0) if r else 0

    async def get_ref_summary(self, uid: int) -> Dict[str, Any]:
        async with self.connect() as conn:
            tot = int((await (await conn.execute(
                "SELECT COUNT(*) FROM referrals WHERE referrer_id = ?", (uid,)
            )).fetchone())[0] or 0)
            act = int((await (await conn.execute(
                "SELECT COUNT(*) FROM referrals WHERE referrer_id = ? AND activated = 1", (uid,)
            )).fetchone())[0] or 0)
            ur = await (await conn.execute("SELECT ref_claimed_json FROM users WHERE user_id = ?", (uid,))).fetchone()
        try:
            claimed = set(json.loads((ur[0] if ur else "[]") or "[]"))
        except Exception:
            claimed = set()
        boost_pct = min(50, act * 5)
        return {"total": tot, "active": act, "claimed": claimed, "boost_pct": boost_pct}

    async def claim_ref_milestone(self, uid: int, mkey: str) -> Tuple[bool, str]:
        spec = next((x for x in REF_MILESTONES if x[0] == mkey), None)
        if not spec:
            return False, "Веха не найдена."
        _, need, title, rew = spec
        summary = await self.get_ref_summary(uid)
        if mkey in summary["claimed"]:
            return False, "Награда уже забрана."
        if summary["active"] < need:
            return False, f"Нужно {need} активных друзей (сейчас {summary['active']})."

        claimed = sorted(summary["claimed"] | {mkey})
        await self.update_user(uid, ref_claimed_json=json.dumps(claimed))
        parts: List[str] = []
        if rew.get("gems"):
            await self.add_currency(uid, diamonds=int(rew["gems"]))
            parts.append(f"+{int(rew['gems']):,}💎")
        if rew.get("boost"):
            bk, bq = rew["boost"]
            await self.add_boost(uid, bk, int(bq))
            parts.append(f"+{bq} {BOOSTS_META[bk]['name']}")
        if rew.get("pet") and rew["pet"] in PETS:
            _, sn = await self.add_pet(uid, rew["pet"], "normal", enchant="charm")
            parts.append(f"🤝 {PETS[rew['pet']]['name']} #{sn:04d}")
        if rew.get("equip_slots"):
            parts.append("+1 слот команды навсегда")
        return True, f"🤝 Веха «{title}»: " + ", ".join(parts)

    # -------------------- 🔥 DAILY LOGIN STREAK (7 ДНЕЙ, v1.2) --------------------

    async def get_daily_streak_info(self, uid: int) -> Dict[str, Any]:
        u = await self.get_user(uid)
        if not u:
            return {"day": 0, "can_claim": False, "next_day": 1}
        cur_day = int(u.get("streak_day") or 0)
        last_d = str(u.get("streak_last_date") or "")
        tk = today_key()
        yk = yesterday_key()
        if last_d == tk:
            return {"day": cur_day, "can_claim": False, "next_day": (cur_day % 7) + 1}
        nxt = (cur_day % 7) + 1 if last_d == yk else 1
        return {"day": cur_day if last_d == yk else 0, "can_claim": True, "next_day": nxt}

    async def claim_daily_streak(self, uid: int) -> Tuple[bool, str]:
        info = await self.get_daily_streak_info(uid)
        if not info["can_claim"]:
            return False, "Ежедневная награда за сегодня уже получена! Приходите завтра (00:00 UTC)."
        nxt = int(info["next_day"])
        spec = DAILY_STREAK_REWARDS[max(0, min(6, nxt - 1))]
        await self.update_user(uid, streak_day=nxt, streak_last_date=today_key())

        if spec.get("gems"):
            await self.add_currency(uid, diamonds=int(spec["gems"]))
        if spec.get("boost"):
            bk, bq = spec["boost"]
            await self.add_boost(uid, bk, int(bq))
        if spec.get("pet") and spec["pet"] in PETS:
            await self.add_pet(uid, spec["pet"], "normal", enchant="charm")
        return True, f"🔥 День {nxt}/7 получен: {spec['lbl']}!"

    # -------------------- 🏛 TRADING PLAZA + 📊 RAP (С RAM-КЭШЕМ) --------------------

    async def get_pet_rap(self, pet_id: str, tier: str = "normal") -> Optional[int]:
        pkey = f"{pet_id}:{tier}"
        now_m = time.monotonic()
        cached = self._rap_cache.get(pkey)
        if cached and (now_m - cached[0]) < 20.0:
            return cached[1]
        async with self.connect() as conn:
            rows = await (await conn.execute(
                "SELECT price_gems FROM plaza_rap_log WHERE pet_key = ? ORDER BY id DESC LIMIT 20", (pkey,)
            )).fetchall()
        val = max(1, int(round(sum(int(r[0]) for r in rows) / len(rows)))) if rows else None
        if len(self._rap_cache) > 500:
            self._rap_cache.clear()
        self._rap_cache[pkey] = (now_m, val)
        return val

    async def list_plaza_lots(
        self, flt: str = "all", viewer_uid: int = 0, page: int = 0, per: int = 6
    ) -> Tuple[List[Dict[str, Any]], int]:
        conds: List[str] = []
        args: List[Any] = []
        if flt == "mine":
            conds.append("b.seller_id = ?")
            args.append(int(viewer_uid))
        order_s = "b.price_gems ASC" if flt == "cheap" else "b.id DESC"
        where_s = ("WHERE " + " AND ".join(conds)) if conds else ""

        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            rows = [dict(r) for r in await (await conn.execute(
                f"SELECT b.id AS lot_id, b.seller_id, b.pet_inst_id, b.price_gems, b.created_at, "
                f"p.pet_id, p.tier, p.enchant, p.serial_num, u.full_name AS seller_name "
                f"FROM plaza_booths b "
                f"JOIN user_pets p ON p.id = b.pet_inst_id "
                f"LEFT JOIN users u ON u.user_id = b.seller_id "
                f"{where_s} ORDER BY {order_s}",
                args,
            )).fetchall()]

        if flt == "ex":
            rows = [r for r in rows if PETS.get(r["pet_id"], {}).get("rar") in ("exclusive", "huge")]
        elif flt == "myth":
            rows = [r for r in rows if PETS.get(r["pet_id"], {}).get("rar") == "mythical"]

        tot = len(rows)
        start = max(0, int(page)) * per
        return rows[start : start + per], tot

    async def get_plaza_lot(self, lot_id: int) -> Optional[Dict[str, Any]]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute(
                "SELECT b.id AS lot_id, b.seller_id, b.pet_inst_id, b.price_gems, b.created_at, "
                "p.pet_id, p.tier, p.enchant, p.serial_num, u.full_name AS seller_name "
                "FROM plaza_booths b "
                "JOIN user_pets p ON p.id = b.pet_inst_id "
                "LEFT JOIN users u ON u.user_id = b.seller_id "
                "WHERE b.id = ?",
                (lot_id,),
            )).fetchone()
            return dict(r) if r else None

    async def create_plaza_lot(self, uid: int, pet_inst_id: int, price_gems: int) -> Tuple[bool, str]:
        price = int(price_gems)
        if price < 100 or price > 500_000_000:
            return False, "Цена должна быть от 100 до 500 000 000 💎."
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            cnt_r = await (await conn.execute("SELECT COUNT(*) FROM plaza_booths WHERE seller_id = ?", (uid,))).fetchone()
            if int(cnt_r[0] or 0) >= config.PLAZA_MAX_LOTS_PER_USER:
                return False, f"Максимум {config.PLAZA_MAX_LOTS_PER_USER} лотов на стенде одновременно."
            pr = await (await conn.execute(
                "SELECT p.*, pb.id AS lot_id FROM user_pets p LEFT JOIN plaza_booths pb ON pb.pet_inst_id = p.id "
                "WHERE p.id = ? AND p.user_id = ?",
                (pet_inst_id, uid),
            )).fetchone()
            if not pr:
                return False, "Питомец не найден."
            if int(pr["in_bank"] or 0) == 1:
                return False, "Сначала достаньте питомца из Банка."
            if int(pr["equipped"]) == 1:
                return False, "Сначала снимите питомца с команды."
            if int(pr["is_locked"]) == 1:
                return False, "Сначала снимите замок 🔒 с питомца."
            if pr["lot_id"]:
                return False, "Питомец уже выставлен на Плазе."
            await conn.execute(
                "INSERT INTO plaza_booths (seller_id, pet_inst_id, price_gems, created_at) VALUES (?, ?, ?, ?)",
                (uid, pet_inst_id, price, int(time.time())),
            )
            await conn.commit()
        return True, f"Выставлено на стенд за {price:,} 💎."

    async def cancel_plaza_lot(self, uid: int, lot_id: int) -> Tuple[bool, str]:
        async with self.connect() as conn:
            cur = await conn.execute("DELETE FROM plaza_booths WHERE id = ? AND seller_id = ?", (lot_id, uid))
            await conn.commit()
            if int(cur.rowcount or 0) > 0:
                return True, "Лот снят со стенда."
            return False, "Лот не найден или уже продан."

    async def buy_plaza_lot(self, buyer_uid: int, lot_id: int) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        now = int(time.time())
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            lot = await (await conn.execute(
                "SELECT b.id AS lot_id, b.seller_id, b.pet_inst_id, b.price_gems, p.pet_id, p.tier "
                "FROM plaza_booths b JOIN user_pets p ON p.id = b.pet_inst_id WHERE b.id = ?",
                (lot_id,),
            )).fetchone()
            if not lot:
                return False, "Лот уже куплен или снят.", None
            seller_id = int(lot["seller_id"])
            if seller_id == buyer_uid:
                return False, "Нельзя купить собственный лот.", None
            price = int(lot["price_gems"])
            bu = await (await conn.execute("SELECT diamonds FROM users WHERE user_id = ?", (buyer_uid,))).fetchone()
            if not bu or int(bu["diamonds"]) < price:
                return False, f"Недостаточно гемов (нужно {price:,} 💎).", None

            fee = max(1, int(round(price * (config.PLAZA_FEE_PCT / 100.0))))
            payout = max(0, price - fee)

            await conn.execute("DELETE FROM plaza_booths WHERE id = ?", (lot_id,))
            await conn.execute("UPDATE users SET diamonds = diamonds - ? WHERE user_id = ?", (price, buyer_uid))
            await conn.execute("UPDATE users SET diamonds = diamonds + ? WHERE user_id = ?", (payout, seller_id))
            await conn.execute("UPDATE user_pets SET user_id = ?, equipped = 0, in_bank = 0 WHERE id = ?", (buyer_uid, int(lot["pet_inst_id"])))
            await conn.execute(
                "INSERT OR IGNORE INTO pet_collection (user_id, entry_key) VALUES (?, ?)",
                (buyer_uid, f"{lot['pet_id']}:{lot['tier']}"),
            )
            await conn.execute(
                "INSERT INTO plaza_rap_log (pet_key, price_gems, created_at) VALUES (?, ?, ?)",
                (f"{lot['pet_id']}:{lot['tier']}", price, now),
            )
            await conn.commit()

        self._rap_cache.pop(f"{lot['pet_id']}:{lot['tier']}", None)
        await self.inc_stat_and_quest(buyer_uid, "plaza_deals", 1)
        await self.inc_stat_and_quest(seller_id, "plaza_deals", 1)
        await self.log_player(buyer_uid, "plaza", f"Купил {lot['tier']} {lot['pet_id']} у {seller_id} за {price:,}💎")
        return True, f"Куплено за {price:,} 💎!", {
            "seller_id": seller_id,
            "payout": payout,
            "fee": fee,
            "price": price,
            "pet_id": str(lot["pet_id"]),
            "tier": str(lot["tier"]),
        }

    # -------------------- 🕵️‍♂️ TRAVELING MERCHANT (РЕБАЛАНС ДЕФИЦИТА ЗЕЛЕК + TECH) --------------------

    def _generate_merchant_lots(self) -> List[Dict[str, Any]]:
        mid_pool = [
            ("domortuus", "golden", 24_000),
            ("samurai_dragon", "golden", 68_000),
            ("rainbow_dragon", "normal", 48_000),
            ("agony", "normal", 65_000),
            ("grim_reaper", "normal", 115_000),
            ("cyborg_dragon", "normal", 190_000),
        ]
        top_pool = [
            ("phantom_wolf", "normal", 210_000),
            ("empyrean_dragon", "normal", 360_000),
            ("angelus", "normal", 620_000),
            ("a36", "normal", 920_000),
            ("steel_griffin", "golden", 780_000),
        ]
        p1, p2 = random.sample(mid_pool, 2)
        pt = random.choice(top_pool)
        b_pick = random.choice(list(BOOSTS_META.keys()))
        return [
            {"slot": 0, "kind": "pet", "pet_id": p1[0], "tier": p1[1], "price": p1[2], "limit": 2},
            {"slot": 1, "kind": "pet", "pet_id": p2[0], "tier": p2[1], "price": p2[2], "limit": 2},
            {"slot": 2, "kind": "boost", "boost_key": b_pick, "qty": 2, "price": 25_000, "limit": 1},
            {"slot": 3, "kind": "pet", "pet_id": pt[0], "tier": pt[1], "price": pt[2], "limit": 1},
        ]

    async def get_or_spawn_merchant(self, force: bool = False) -> Tuple[Optional[Dict[str, Any]], int]:
        now = int(time.time())
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            last = await (await conn.execute("SELECT * FROM merchant_visits ORDER BY id DESC LIMIT 1")).fetchone()
            if not force and last and int(last["active"]) == 1 and int(last["ends_at"]) > now:
                d = dict(last)
                d["lots"] = json.loads(d.get("lots_json") or "[]")
                return d, 0

            last_start = int(last["starts_at"]) if last else 0
            next_at = last_start + config.MERCHANT_INTERVAL_SEC
            if force or (self.cfg_int("merchant_auto") == 1 and (not last or now >= next_at)):
                await conn.execute("UPDATE merchant_visits SET active = 0 WHERE active = 1")
                lots = self._generate_merchant_lots()
                cur = await conn.execute(
                    "INSERT INTO merchant_visits (starts_at, ends_at, lots_json, active) VALUES (?, ?, ?, 1)",
                    (now, now + config.MERCHANT_DURATION_SEC, json.dumps(lots, ensure_ascii=False)),
                )
                vid = int(cur.lastrowid)
                await conn.commit()
                return {"id": vid, "starts_at": now, "ends_at": now + config.MERCHANT_DURATION_SEC, "lots": lots, "active": 1}, 0

            return None, max(0, next_at - now)

    async def get_merchant_user_buys(self, visit_id: int, uid: int) -> Dict[int, int]:
        async with self.connect() as conn:
            rows = await (await conn.execute(
                "SELECT slot_idx, qty FROM merchant_buys WHERE visit_id = ? AND user_id = ?", (visit_id, uid)
            )).fetchall()
        return {int(r[0]): int(r[1]) for r in rows}

    async def buy_merchant_lot(self, uid: int, visit_id: int, slot_idx: int) -> Tuple[bool, str]:
        now = int(time.time())
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            v = await (await conn.execute(
                "SELECT * FROM merchant_visits WHERE id = ? AND active = 1 AND ends_at > ?", (visit_id, now)
            )).fetchone()
            if not v:
                return False, "Торговец уже ушёл."
            lots = json.loads(v["lots_json"] or "[]")
            lot = next((x for x in lots if int(x["slot"]) == slot_idx), None)
            if not lot:
                return False, "Лот не найден."

            br = await (await conn.execute(
                "SELECT qty FROM merchant_buys WHERE visit_id = ? AND user_id = ? AND slot_idx = ?",
                (visit_id, uid, slot_idx),
            )).fetchone()
            bought = int(br["qty"]) if br else 0
            if bought >= int(lot["limit"]):
                return False, f"Лимит на этот товар исчерпан ({bought}/{lot['limit']})."

            price = int(lot["price"])
            u = await (await conn.execute("SELECT diamonds FROM users WHERE user_id = ?", (uid,))).fetchone()
            if not u or int(u["diamonds"]) < price:
                return False, f"Нужно {price:,} 💎."

            await conn.execute("UPDATE users SET diamonds = diamonds - ? WHERE user_id = ?", (price, uid))
            await conn.execute(
                "INSERT INTO merchant_buys (visit_id, user_id, slot_idx, qty) VALUES (?, ?, ?, 1) "
                "ON CONFLICT(visit_id, user_id, slot_idx) DO UPDATE SET qty = qty + 1",
                (visit_id, uid, slot_idx),
            )
            await conn.commit()

        if lot["kind"] == "boost":
            bk = str(lot["boost_key"])
            qty = int(lot["qty"])
            await self.add_boost(uid, bk, qty)
            return True, f"Куплено: +{qty} {BOOSTS_META[bk]['name']} за {price:,} 💎."

        pid = str(lot["pet_id"])
        tier = str(lot["tier"])
        await self.add_pet(uid, pid, tier)
        await self.log_player(uid, "merchant", f"Купил {tier} {pid} за {price:,}💎")
        t_lbl = TIERS[tier]["ico"] + " " if TIERS[tier]["ico"] else ""
        return True, f"Куплено: {t_lbl}{PETS[pid]['name']} за {price:,} 💎."

    # -------------------- 🎁 FREE GIFTS --------------------

    async def get_free_gifts_state(self, uid: int) -> Tuple[int, Set[int]]:
        dkey = today_key()
        now = int(time.time())
        async with self.connect() as conn:
            r = await (await conn.execute(
                "SELECT started_at, claimed_json FROM free_gifts_daily WHERE day_key = ? AND user_id = ?", (dkey, uid)
            )).fetchone()
            if r:
                try:
                    cl = {int(x) for x in json.loads(r[1] or "[]")}
                except Exception:
                    cl = set()
                return int(r[0]), cl
            await conn.execute(
                "INSERT INTO free_gifts_daily (day_key, user_id, started_at, claimed_json) VALUES (?, ?, ?, '[]')",
                (dkey, uid, now),
            )
            await conn.commit()
            return now, set()

    async def claim_free_gift(self, uid: int, gift_idx: int) -> Tuple[bool, str]:
        spec = next((g for g in FREE_GIFTS_SCHEDULE if g[0] == gift_idx), None)
        if not spec:
            return False, "Подарок не найден."
        _, wait_s, rew_g, rew_b, _ = spec
        started_at, claimed = await self.get_free_gifts_state(uid)
        if gift_idx in claimed:
            return False, "Этот подарок уже собран сегодня."
        elapsed = int(time.time()) - started_at
        if elapsed < wait_s:
            return False, f"Подарок откроется через {wait_s - elapsed}с."

        claimed.add(gift_idx)
        dkey = today_key()
        async with self.connect() as conn:
            await conn.execute(
                "UPDATE free_gifts_daily SET claimed_json = ? WHERE day_key = ? AND user_id = ?",
                (json.dumps(sorted(claimed)), dkey, uid),
            )
            await conn.commit()

        await self.add_currency(uid, diamonds=rew_g)
        for _ in range(rew_b):
            await self.add_boost(uid, random.choice(list(BOOSTS_META.keys())), 1)

        huge_note = ""
        if gift_idx == 6 and random.random() < 0.001:
            _, sn = await self.add_pet(uid, "huge_cat", "normal")
            huge_note = f" + 👑 Huge Cat #{sn:04d}!"
            await self.log_player(uid, "huge", f"Выбил Huge Cat #{sn:04d} из Free Gift #6")
        b_note = f", +{rew_b} буст" if rew_b > 0 else ""
        return True, f"🎁 Подарок #{gift_idx}: +{rew_g:,}💎{b_note}{huge_note}"

    # -------------------- БУСТЫ --------------------

    async def get_boosts(self, uid: int) -> Dict[str, Dict[str, int]]:
        async with self.connect() as conn:
            rows = await (await conn.execute("SELECT boost_key, qty, active_until FROM user_boosts WHERE user_id = ?", (uid,))).fetchall()
        return {str(r[0]): {"qty": int(r[1] or 0), "active_until": int(r[2] or 0)} for r in rows}

    async def add_boost(self, uid: int, boost_key: str, delta: int = 1) -> None:
        async with self.connect() as conn:
            await conn.execute(
                "INSERT INTO user_boosts (user_id, boost_key, qty, active_until) VALUES (?, ?, MAX(0, ?), 0) "
                "ON CONFLICT(user_id, boost_key) DO UPDATE SET qty = MAX(0, qty + ?)",
                (uid, boost_key, int(delta), int(delta)),
            )
            await conn.commit()

    async def activate_boost(self, uid: int, boost_key: str, dur_sec: int) -> Tuple[bool, str]:
        now = int(time.time())
        async with self.connect() as conn:
            r = await (await conn.execute("SELECT qty, active_until FROM user_boosts WHERE user_id = ? AND boost_key = ?", (uid, boost_key))).fetchone()
            if not r or int(r[0] or 0) <= 0:
                return False, "У вас нет этого буста."
            nxt = max(now, int(r[1] or 0)) + int(dur_sec)
            await conn.execute("UPDATE user_boosts SET qty = qty - 1, active_until = ? WHERE user_id = ? AND boost_key = ?", (nxt, uid, boost_key))
            await conn.commit()
            return True, f"Буст активирован (+{dur_sec // 60}м)."

    # -------------------- СЕРВЕРНЫЙ БОСС --------------------

    async def get_active_server_boss(self) -> Optional[Dict[str, Any]]:
        now = int(time.time())
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute(
                "SELECT * FROM server_boss WHERE active = 1 AND cur_hp > 0 AND expires_at > ? ORDER BY id DESC LIMIT 1",
                (now,),
            )).fetchone()
            return dict(r) if r else None

    async def spawn_server_boss(self, name: str, max_hp: int, reward_gems: int = 8_000, huge_id: str = "huge_cat", dur_min: int = 30) -> int:
        now = int(time.time())
        async with self.connect() as conn:
            await conn.execute("UPDATE server_boss SET active = 0 WHERE active = 1")
            cur = await conn.execute(
                "INSERT INTO server_boss (name, max_hp, cur_hp, reward_gems, huge_id, active, expires_at, created_at) "
                "VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                (name, int(max_hp), int(max_hp), int(reward_gems), huge_id, now + dur_min * 60, now),
            )
            bid = int(cur.lastrowid)
            await conn.commit()
            return bid

    async def get_server_boss_top(self, boss_id: int, limit: int = 5) -> List[Dict[str, Any]]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            rows = await (await conn.execute(
                "SELECT h.user_id, h.damage, h.last_hit_at, u.full_name "
                "FROM server_boss_hits h LEFT JOIN users u ON h.user_id = u.user_id "
                "WHERE h.boss_id = ? ORDER BY h.damage DESC LIMIT ?",
                (boss_id, limit),
            )).fetchall()
            return [dict(r) for r in rows]

    # -------------------- ПРОМОКОДЫ, ТОПЫ (С RAM-КЭШЕМ) И ЛОГИ --------------------

    async def redeem_promo(self, uid: int, code: str) -> Tuple[bool, str]:
        clean = (code or "").strip().upper()
        if not clean:
            return False, "Введите промокод."
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            p = await (await conn.execute("SELECT * FROM promo_codes WHERE UPPER(code) = ? AND active = 1", (clean,))).fetchone()
            if not p:
                return False, "Промокод не найден или выключен."
            if int(p["max_uses"] or 0) > 0 and int(p["used_count"] or 0) >= int(p["max_uses"]):
                return False, "Лимит активаций исчерпан."
            used = await (await conn.execute("SELECT 1 FROM promo_uses WHERE code = ? AND user_id = ?", (p["code"], uid))).fetchone()
            if used:
                return False, "Вы уже активировали этот промокод."
            kind, val = str(p["rew_kind"]), int(p["rew_val"])
            await conn.execute("INSERT INTO promo_uses (code, user_id) VALUES (?, ?)", (p["code"], uid))
            await conn.execute("UPDATE promo_codes SET used_count = used_count + 1 WHERE code = ?", (p["code"],))
            if kind == "coins":
                await conn.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (val, uid))
                lbl = f"+{val:,} 💰"
            elif kind == "fantasy_coins":
                await conn.execute("UPDATE users SET fantasy_coins = fantasy_coins + ? WHERE user_id = ?", (val, uid))
                lbl = f"+{val:,} 🌟"
            elif kind == "tech_coins":
                await conn.execute("UPDATE users SET tech_coins = tech_coins + ? WHERE user_id = ?", (val, uid))
                lbl = f"+{val:,} ⚙️"
            else:
                await conn.execute("UPDATE users SET diamonds = diamonds + ? WHERE user_id = ?", (val, uid))
                lbl = f"+{val:,} 💎"
            await conn.commit()
            return True, f"Промокод {p['code']}: {lbl}"

    async def create_promo(self, code: str, kind: str, val: int, max_uses: int = 0) -> None:
        async with self.connect() as conn:
            await conn.execute(
                "INSERT OR REPLACE INTO promo_codes (code, rew_kind, rew_val, max_uses, used_count, active) VALUES (?, ?, ?, ?, 0, 1)",
                (code.strip().upper(), kind, int(val), int(max_uses)),
            )
            await conn.commit()

    async def toggle_promo(self, code: str) -> None:
        async with self.connect() as conn:
            await conn.execute("UPDATE promo_codes SET active = CASE WHEN active = 1 THEN 0 ELSE 1 END WHERE code = ?", (code,))
            await conn.commit()

    async def delete_promo(self, code: str) -> None:
        async with self.connect() as conn:
            await conn.execute("DELETE FROM promo_codes WHERE code = ?", (code,))
            await conn.commit()

    async def list_promos(self) -> List[Dict[str, Any]]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            return [dict(r) for r in await (await conn.execute("SELECT * FROM promo_codes ORDER BY code ASC")).fetchall()]

    async def get_top_users(self, mode: str = "coins", limit: int = 10) -> List[Dict[str, Any]]:
        ckey = (str(mode), int(limit))
        now_m = time.monotonic()
        cached = self._top_cache.get(ckey)
        if cached and (now_m - cached[0]) < 15.0:
            return cached[1]
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            if mode == "huges":
                rows = await (await conn.execute(
                    """
                    SELECT u.user_id, u.full_name, u.gamepasses_json, COUNT(p.id) AS val
                    FROM users u LEFT JOIN user_pets p ON u.user_id = p.user_id AND p.pet_id LIKE 'huge_%'
                    WHERE u.is_banned = 0
                    GROUP BY u.user_id ORDER BY val DESC, u.team_power_cached DESC LIMIT ?
                    """,
                    (limit,),
                )).fetchall()
                res = [dict(r) for r in rows]
            else:
                col_map = {
                    "coins": "coins",
                    "diamonds": "diamonds",
                    "power": "team_power_cached",
                    "fantasy": "fantasy_coins",
                    "tech": "tech_coins",
                }
                col = col_map.get(mode, "coins")
                rows = await (await conn.execute(
                    f"SELECT user_id, full_name, gamepasses_json, {col} AS val FROM users WHERE is_banned = 0 ORDER BY {col} DESC LIMIT ?",
                    (limit,),
                )).fetchall()
                res = [dict(r) for r in rows]
        self._top_cache[ckey] = (now_m, res)
        return res

    async def log_admin(self, admin_id: int, action: str) -> None:
        async with self.connect() as conn:
            await conn.execute(
                "INSERT INTO admin_logs (admin_id, action, created_at) VALUES (?, ?, ?)",
                (admin_id, action[:240], int(time.time())),
            )
            await conn.execute("DELETE FROM admin_logs WHERE id NOT IN (SELECT id FROM admin_logs ORDER BY id DESC LIMIT 100)")
            await conn.commit()

    async def get_admin_logs(self, limit: int = 15) -> List[Dict[str, Any]]:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            return [dict(r) for r in await (await conn.execute("SELECT * FROM admin_logs ORDER BY id DESC LIMIT ?", (limit,))).fetchall()]

    async def get_all_active_uids(self) -> List[int]:
        async with self.connect() as conn:
            rows = await (await conn.execute("SELECT user_id FROM users WHERE is_banned = 0")).fetchall()
            return [int(r[0]) for r in rows]

    async def get_global_stats(self) -> Dict[str, int]:
        async with self.connect() as conn:
            u_cnt = (await (await conn.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
            p_cnt = (await (await conn.execute("SELECT COUNT(*) FROM user_pets")).fetchone())[0]
            h_cnt = (await (await conn.execute("SELECT COUNT(*) FROM user_pets WHERE pet_id LIKE 'huge_%'")).fetchone())[0]
            f_cnt = (await (await conn.execute("SELECT COUNT(*) FROM users WHERE fantasy_unlocked = 1")).fetchone())[0]
            t_cnt = (await (await conn.execute("SELECT COUNT(*) FROM users WHERE tech_unlocked = 1")).fetchone())[0]
            l_cnt = (await (await conn.execute("SELECT COUNT(*) FROM plaza_booths")).fetchone())[0]
            d_cnt = (await (await conn.execute("SELECT COUNT(*) FROM dm_queue")).fetchone())[0]
        return {
            "users": int(u_cnt or 0),
            "pets": int(p_cnt or 0),
            "huges": int(h_cnt or 0),
            "fantasy_users": int(f_cnt or 0),
            "tech_users": int(t_cnt or 0),
            "plaza_lots": int(l_cnt or 0),
            "dm_jobs": int(d_cnt or 0),
        }


    # -------------------- ⚡ v1.2+ MEGA ADMIN ABUSE И МОДЕРАЦИЯ --------------------

    async def finish_all_dm_jobs(self) -> int:
        """Мгновенно завершает таймеры всех текущих слотов Dark Matter на сервере."""
        now = int(time.time())
        async with self.connect() as conn:
            cur = await conn.execute("UPDATE dm_queue SET finish_at = ? WHERE finish_at > ?", (now, now))
            await conn.commit()
            return int(cur.rowcount or 0)

    async def finish_user_dm_jobs(self, uid: int) -> int:
        """Мгновенно завершает очередь Dark Matter конкретного игрока."""
        now = int(time.time())
        async with self.connect() as conn:
            cur = await conn.execute("UPDATE dm_queue SET finish_at = ? WHERE user_id = ? AND finish_at > ?", (now, uid, now))
            await conn.commit()
            return int(cur.rowcount or 0)

    async def reset_all_boss_cds(self) -> int:
        """Сбрасывает таймеры респавна всех Босс-сундуков у всех игроков."""
        async with self.connect() as conn:
            cur = await conn.execute("UPDATE users SET boss_cd_json = '{}' WHERE boss_cd_json != '{}'")
            await conn.commit()
            return int(cur.rowcount or 0)

    async def reset_user_cds(self, uid: int) -> None:
        """Сбрасывает все КД конкретного игрока (боссы, ранг-сундук, VIP-сундук)."""
        async with self.connect() as conn:
            await conn.execute(
                "UPDATE users SET boss_cd_json = '{}', last_rank_claim = 0, last_vip_claim = 0 WHERE user_id = ?",
                (uid,),
            )
            await conn.commit()

    async def admin_force_cancel_plaza_lot(self, lot_id: int) -> Tuple[bool, str]:
        """Принудительно снимает любой лот с Trading Plaza (модерация)."""
        async with self.connect() as conn:
            cur = await conn.execute("DELETE FROM plaza_booths WHERE id = ?", (int(lot_id),))
            await conn.commit()
            if int(cur.rowcount or 0) > 0:
                return True, f"Лот #{lot_id} принудительно снят со стенда."
            return False, "Лот не найден."

    async def admin_force_delete_pet(self, uid: int, inst_id: int) -> bool:
        """Принудительно удаляет питомца игрока (даже если надет, под замком или в Банке)."""
        async with self.connect() as conn:
            await conn.execute("DELETE FROM plaza_booths WHERE pet_inst_id = ?", (int(inst_id),))
            cur = await conn.execute("DELETE FROM user_pets WHERE id = ? AND user_id = ?", (int(inst_id), int(uid)))
            await conn.commit()
            return int(cur.rowcount or 0) > 0

    async def spawn_vip_merchant(self, disc_pct: int = 50) -> Dict[str, Any]:
        """Призывает усиленного VIP-Торговца со скидкой 50% и топовыми лотами на 15 мин."""
        now = int(time.time())
        lots = self._generate_merchant_lots()
        factor = max(0.2, 1.0 - disc_pct / 100.0)
        for lot in lots:
            lot["price"] = max(1000, int(round(int(lot["price"]) * factor)))
            lot["limit"] = max(2, int(lot["limit"]))
        async with self.connect() as conn:
            await conn.execute("UPDATE merchant_visits SET active = 0 WHERE active = 1")
            cur = await conn.execute(
                "INSERT INTO merchant_visits (starts_at, ends_at, lots_json, active) VALUES (?, ?, ?, 1)",
                (now, now + 900, json.dumps(lots, ensure_ascii=False)),
            )
            vid = int(cur.lastrowid)
            await conn.commit()
        return {"id": vid, "starts_at": now, "ends_at": now + 900, "lots": lots, "active": 1}

    async def close_merchant(self) -> None:
        async with self.connect() as conn:
            await conn.execute("UPDATE merchant_visits SET active = 0 WHERE active = 1")
            await conn.commit()

    async def kill_active_server_boss(self) -> bool:
        async with self.connect() as conn:
            cur = await conn.execute("UPDATE server_boss SET cur_hp = 0, active = 0 WHERE active = 1")
            await conn.commit()
            return int(cur.rowcount or 0) > 0

    async def get_economy_snapshot(self) -> Dict[str, Any]:
        """Сводка всей экономики сервера для Админки."""
        async with self.connect() as conn:
            r = await (await conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(coins), 0), COALESCE(SUM(fantasy_coins), 0), "
                "COALESCE(SUM(tech_coins), 0), COALESCE(SUM(diamonds), 0) FROM users WHERE is_banned = 0"
            )).fetchone()
            bg = int((await (await conn.execute("SELECT COALESCE(SUM(gems), 0) FROM user_banks")).fetchone())[0] or 0)
            bp = int((await (await conn.execute("SELECT COUNT(*) FROM user_pets WHERE COALESCE(in_bank, 0) = 1")).fetchone())[0] or 0)
            dm_pets = int((await (await conn.execute("SELECT COUNT(*) FROM user_pets WHERE tier = 'dark_matter'")).fetchone())[0] or 0)
            huge_rows = await (await conn.execute(
                "SELECT pet_id, COUNT(*) FROM user_pets WHERE pet_id LIKE 'huge_%' GROUP BY pet_id ORDER BY COUNT(*) DESC"
            )).fetchall()
        return {
            "users": int(r[0] or 0),
            "coins": int(r[1] or 0),
            "fcoins": int(r[2] or 0),
            "tcoins": int(r[3] or 0),
            "gems_hand": int(r[4] or 0),
            "gems_bank": bg,
            "pets_bank": bp,
            "dm_pets": dm_pets,
            "huges_breakdown": [(str(x[0]), int(x[1])) for x in huge_rows],
        }


db = Database(config.DB_PATH)
