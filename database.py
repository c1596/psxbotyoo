"""Асинхронная SQLite-база (aiosqlite) для PSX Bot v2.3 (Канон 2021)."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import aiosqlite

import config
from data_world import INITIAL_UPDATE_LOGS, PETS

DEFAULT_SETTINGS: Dict[str, str] = {
    "visits": "0",
    "maintenance": "0",
    "abuse_dur_min": "15",
    "srv_luck_mult": "1", "srv_luck_until": "0",
    "srv_coins_mult": "1", "srv_coins_until": "0",
    "srv_gems_mult": "1", "srv_gems_until": "0",
    "enchant_cost_gems": "10000",
}


def today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self.settings: Dict[str, str] = dict(DEFAULT_SETTINGS)

    async def init(self) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute("PRAGMA journal_mode=WAL")
            await conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT DEFAULT '',
                    full_name TEXT DEFAULT '',
                    coins INTEGER DEFAULT 1000,
                    fantasy_coins INTEGER DEFAULT 0,
                    diamonds INTEGER DEFAULT 100,
                    total_earned INTEGER DEFAULT 0,
                    team_power_cached INTEGER DEFAULT 2,
                    current_biome TEXT DEFAULT 'town',
                    unlocked_biomes_json TEXT DEFAULT '["town"]',
                    dominus_gate INTEGER DEFAULT 0,
                    fantasy_unlocked INTEGER DEFAULT 0,
                    upgrades_json TEXT DEFAULT '{}',
                    gamepasses_json TEXT DEFAULT '[]',
                    auto_delete_json TEXT DEFAULT '[]',
                    target_hp_json TEXT DEFAULT '{}',
                    stats_json TEXT DEFAULT '{}',
                    achievements_json TEXT DEFAULT '[]',
                    magma_hp INTEGER DEFAULT 200000000,
                    afk_biome TEXT DEFAULT '',
                    afk_started_at INTEGER DEFAULT 0,
                    last_rank_claim INTEGER DEFAULT 0,
                    last_vip_claim INTEGER DEFAULT 0,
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
                    reward_gems INTEGER DEFAULT 12000,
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
            u_cols = {r[1] for r in await (await conn.execute("PRAGMA table_info(users)")).fetchall()}
            for col_name, col_def in (
                ("fantasy_coins", "INTEGER DEFAULT 0"),
                ("team_power_cached", "INTEGER DEFAULT 2"),
                ("fantasy_unlocked", "INTEGER DEFAULT 0"),
                ("gamepasses_json", "TEXT DEFAULT '[]'"),
                ("target_hp_json", "TEXT DEFAULT '{}'"),
                ("stats_json", "TEXT DEFAULT '{}'"),
                ("achievements_json", "TEXT DEFAULT '[]'"),
                ("last_vip_claim", "INTEGER DEFAULT 0"),
            ):
                if col_name not in u_cols:
                    await conn.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")

            p_cols = {r[1] for r in await (await conn.execute("PRAGMA table_info(user_pets)")).fetchall()}
            if "enchant" not in p_cols:
                await conn.execute("ALTER TABLE user_pets ADD COLUMN enchant TEXT DEFAULT ''")

            for k, v in DEFAULT_SETTINGS.items():
                await conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

            # Убираем устаревшие настройки Shiny и ивентовых яиц
            await conn.execute(
                "DELETE FROM settings WHERE key IN ('stock_huge_active', 'lim_egg_active', 'shiny_base_pct', 'srv_shiny_mult', 'srv_shiny_until')"
            )

            await conn.execute(
                "INSERT OR IGNORE INTO promo_codes (code, rew_kind, rew_val, max_uses, used_count, active) "
                "VALUES ('SPAWN2021', 'diamonds', 2500, 0, 0, 1)"
            )
            await conn.execute(
                "INSERT OR IGNORE INTO promo_codes (code, rew_kind, rew_val, max_uses, used_count, active) "
                "VALUES ('FANTASY20', 'diamonds', 8000, 0, 0, 1)"
            )

            await conn.execute("DELETE FROM update_logs WHERE version IN ('v2.0', 'v2.1', 'v2.2', 'v2.3')")
            now_ts = int(time.time())
            for ver, title, body in INITIAL_UPDATE_LOGS:
                await conn.execute(
                    "INSERT OR REPLACE INTO update_logs (version, title, body, created_at) "
                    "VALUES (?, ?, ?, COALESCE((SELECT created_at FROM update_logs WHERE version = ?), ?))",
                    (ver, title, body, ver, now_ts),
                )

            await conn.commit()
        await self.reload_settings()

    async def wipe_database(self) -> None:
        """Полный сброс игровых данных для бета-теста (промокоды сохраняются, логи сбрасываются к v1.0)."""
        async with aiosqlite.connect(self.path) as conn:
            for tbl in (
                "users",
                "user_pets",
                "pet_collection",
                "pet_exists",
                "user_boosts",
                "daily_quests_progress",
                "server_boss",
                "server_boss_hits",
                "promo_uses",
                "update_logs",
                "admin_logs",
                "settings",
            ):
                await conn.execute(f"DELETE FROM {tbl}")
            await conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('user_pets', 'server_boss', 'update_logs', 'admin_logs')")
            await conn.execute("UPDATE promo_codes SET used_count = 0")
            for k, v in DEFAULT_SETTINGS.items():
                await conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, v))
            now_ts = int(time.time())
            for ver, title, body in INITIAL_UPDATE_LOGS:
                await conn.execute(
                    "INSERT OR REPLACE INTO update_logs (version, title, body, created_at) VALUES (?, ?, ?, ?)",
                    (ver, title, body, now_ts),
                )
            await conn.commit()
        await self.reload_settings()

    async def wipe_database(self) -> None:
        """Полный сброс игровых данных для бета-теста (update_logs и промокоды сохраняются)."""
        async with aiosqlite.connect(self.path) as conn:
            for tbl in (
                "users",
                "user_pets",
                "pet_collection",
                "pet_exists",
                "user_boosts",
                "daily_quests_progress",
                "server_boss",
                "server_boss_hits",
                "promo_uses",
                "admin_logs",
                "settings",
            ):
                await conn.execute(f"DELETE FROM {tbl}")
            await conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('user_pets', 'server_boss', 'admin_logs')")
            await conn.execute("UPDATE promo_codes SET used_count = 0")
            for k, v in DEFAULT_SETTINGS.items():
                await conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, v))
            await conn.commit()
        await self.reload_settings()

    async def reload_settings(self) -> None:
        async with aiosqlite.connect(self.path) as conn:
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
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, sval))
            await conn.commit()

    async def inc_setting(self, key: str, delta: int = 1) -> int:
        nxt = self.cfg_int(key) + int(delta)
        await self.set_setting(key, nxt)
        return nxt

    # -------------------- ИСТОРИЯ ОБНОВЛЕНИЙ (/updatelog) --------------------

    async def list_update_logs(self) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            rows = await (await conn.execute("SELECT * FROM update_logs ORDER BY id DESC")).fetchall()
            return [dict(r) for r in rows]

    async def get_update_log(self, log_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute("SELECT * FROM update_logs WHERE id = ?", (log_id,))).fetchone()
            return dict(r) if r else None

    async def add_update_log(self, version: str, title: str, body: str) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "INSERT OR REPLACE INTO update_logs (version, title, body, created_at) VALUES (?, ?, ?, ?)",
                (version.strip()[:24], title.strip()[:80], body.strip()[:2000], int(time.time())),
            )
            await conn.commit()

    # -------------------- ПОЛЬЗОВАТЕЛИ --------------------

    async def ensure_user(self, uid: int, username: str = "", full_name: str = "") -> Tuple[Dict[str, Any], bool]:
        now = int(time.time())
        uname = (username or "").strip()
        fname = (full_name or "Player").strip()[:48]
        async with aiosqlite.connect(self.path) as conn:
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
                "INSERT INTO users (user_id, username, full_name, coins, fantasy_coins, diamonds, team_power_cached, magma_hp, is_admin, created_at) "
                "VALUES (?, ?, ?, 1000, 0, 100, 2, ?, ?, ?)",
                (uid, uname, fname, config.MAGMA_CHEST_MAX_HP, is_adm, now),
            )
            await conn.execute(
                "INSERT INTO user_pets (user_id, pet_id, tier, is_shiny, is_locked, equipped, enchant, serial_num, created_at) "
                "VALUES (?, 'cat', 'normal', 0, 0, 1, '', 0, ?)",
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
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,))).fetchone()
            return dict(r) if r else None

    async def find_user(self, query: str) -> Optional[Dict[str, Any]]:
        q = (query or "").strip()
        if not q:
            return None
        async with aiosqlite.connect(self.path) as conn:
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
        async with aiosqlite.connect(self.path) as conn:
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
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(f"UPDATE users SET {cols} WHERE user_id = ?", [*fields.values(), uid])
            await conn.commit()

    async def add_currency(self, uid: int, coins: int = 0, fantasy_coins: int = 0, diamonds: int = 0, earned: int = 0) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "UPDATE users SET coins = MAX(0, coins + ?), fantasy_coins = MAX(0, fantasy_coins + ?), "
                "diamonds = MAX(0, diamonds + ?), total_earned = MAX(0, total_earned + ?) WHERE user_id = ?",
                (int(coins), int(fantasy_coins), int(diamonds), max(0, int(earned)), uid),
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
        async with aiosqlite.connect(self.path) as conn:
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
        async with aiosqlite.connect(self.path) as conn:
            rows = await (await conn.execute(
                "SELECT stat_key, val, claimed FROM daily_quests_progress WHERE day_key = ? AND user_id = ?",
                (dkey, uid),
            )).fetchall()
        return {str(r[0]): (int(r[1] or 0), bool(r[2])) for r in rows}

    async def mark_daily_quest_claimed(self, uid: int, stat_key: str) -> None:
        dkey = today_key()
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "INSERT INTO daily_quests_progress (day_key, user_id, stat_key, val, claimed) VALUES (?, ?, ?, 0, 1) "
                "ON CONFLICT(day_key, user_id, stat_key) DO UPDATE SET claimed = 1",
                (dkey, uid, stat_key),
            )
            await conn.commit()

    # -------------------- ПИТОМЦЫ --------------------

    async def get_pets(self, uid: int, only_equipped: bool = False) -> List[Dict[str, Any]]:
        q = "SELECT * FROM user_pets WHERE user_id = ?"
        if only_equipped:
            q += " AND equipped = 1"
        q += " ORDER BY id DESC"
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            return [dict(r) for r in await (await conn.execute(q, (uid,))).fetchall()]

    async def get_pet(self, uid: int, inst_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute("SELECT * FROM user_pets WHERE id = ? AND user_id = ?", (inst_id, uid))).fetchone()
            return dict(r) if r else None

    async def add_pet(
        self, uid: int, pet_id: str, tier: str = "normal", is_shiny: int = 0, equipped: int = 0, enchant: str = ""
    ) -> Tuple[int, int]:
        meta = PETS.get(pet_id)
        if not meta:
            return 0, 0
        now = int(time.time())
        rar = meta["rar"]
        # В 2021 году Shiny не существовало; Exclusive и Huge всегда Normal (если не админ-редкость)
        eff_enchant = enchant or str(meta.get("fixed_enchants") or "")
        serial = 0
        async with aiosqlite.connect(self.path) as conn:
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
                "INSERT INTO user_pets (user_id, pet_id, tier, is_shiny, is_locked, equipped, enchant, serial_num, created_at) "
                "VALUES (?, ?, ?, 0, ?, ?, ?, ?, ?)",
                (uid, pet_id, tier, 1 if rar in ("huge", "exclusive") else 0, int(equipped), eff_enchant, serial, now),
            )
            iid = int(cur.lastrowid)
            await conn.execute("INSERT OR IGNORE INTO pet_collection (user_id, entry_key) VALUES (?, ?)", (uid, f"{pet_id}:{tier}"))
            await conn.commit()
        if rar == "huge":
            await self.inc_stat_and_quest(uid, "huges", 1)
        return iid, serial

    async def set_pet_enchant(self, uid: int, inst_id: int, enchant_str: str) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute("UPDATE user_pets SET enchant = ? WHERE id = ? AND user_id = ?", (enchant_str, inst_id, uid))
            await conn.commit()

    async def delete_pets(self, uid: int, inst_ids: List[int]) -> int:
        ids = [int(x) for x in inst_ids if int(x) > 0]
        if not ids:
            return 0
        ph = ",".join("?" for _ in ids)
        async with aiosqlite.connect(self.path) as conn:
            cur = await conn.execute(
                f"DELETE FROM user_pets WHERE user_id = ? AND id IN ({ph}) AND is_locked = 0 AND equipped = 0",
                [uid, *ids],
            )
            await conn.commit()
            return int(cur.rowcount or 0)

    async def set_equipped_ids(self, uid: int, inst_ids: List[int]) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute("UPDATE user_pets SET equipped = 0 WHERE user_id = ?", (uid,))
            if inst_ids:
                ph = ",".join("?" for _ in inst_ids)
                await conn.execute(f"UPDATE user_pets SET equipped = 1 WHERE user_id = ? AND id IN ({ph})", [uid, *inst_ids])
            await conn.commit()

    async def toggle_pet_lock(self, uid: int, inst_id: int) -> Tuple[bool, int]:
        async with aiosqlite.connect(self.path) as conn:
            r = await (await conn.execute("SELECT is_locked FROM user_pets WHERE id = ? AND user_id = ?", (inst_id, uid))).fetchone()
            if not r:
                return False, 0
            nxt = 0 if int(r[0] or 0) else 1
            await conn.execute("UPDATE user_pets SET is_locked = ? WHERE id = ? AND user_id = ?", (nxt, inst_id, uid))
            await conn.commit()
            return True, nxt

    async def execute_p2p_trade(
        self, u1: int, p1_ids: List[int], g1: int, u2: int, p2_ids: List[int], g2: int
    ) -> Tuple[bool, str]:
        g1, g2 = max(0, int(g1)), max(0, int(g2))
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            r1 = await (await conn.execute("SELECT diamonds FROM users WHERE user_id = ?", (u1,))).fetchone()
            r2 = await (await conn.execute("SELECT diamonds FROM users WHERE user_id = ?", (u2,))).fetchone()
            if not r1 or not r2 or int(r1["diamonds"]) < g1 or int(r2["diamonds"]) < g2:
                return False, "У одного из игроков не хватает гемов."
            for owner, pids in ((u1, p1_ids), (u2, p2_ids)):
                for pid in pids:
                    pr = await (await conn.execute(
                        "SELECT id, user_id, equipped, is_locked FROM user_pets WHERE id = ?", (pid,)
                    )).fetchone()
                    if not pr or int(pr["user_id"]) != owner or int(pr["equipped"]) or int(pr["is_locked"]):
                        return False, "Один из питомцев уже недоступен."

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
            return True, "Обмен завершён."

    async def get_collection_entries(self, uid: int) -> Set[str]:
        async with aiosqlite.connect(self.path) as conn:
            rows = await (await conn.execute("SELECT entry_key FROM pet_collection WHERE user_id = ?", (uid,))).fetchall()
            return {str(r[0]) for r in rows}

    async def get_exist_count(self, pet_id: str, tier: str = "normal") -> int:
        async with aiosqlite.connect(self.path) as conn:
            r = await (await conn.execute("SELECT total_count FROM pet_exists WHERE pet_key = ?", (f"{pet_id}:{tier}",))).fetchone()
            return int(r[0]) if r else 0

    # -------------------- БУСТЫ --------------------

    async def get_boosts(self, uid: int) -> Dict[str, Dict[str, int]]:
        async with aiosqlite.connect(self.path) as conn:
            rows = await (await conn.execute("SELECT boost_key, qty, active_until FROM user_boosts WHERE user_id = ?", (uid,))).fetchall()
        return {str(r[0]): {"qty": int(r[1] or 0), "active_until": int(r[2] or 0)} for r in rows}

    async def add_boost(self, uid: int, boost_key: str, delta: int = 1) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "INSERT INTO user_boosts (user_id, boost_key, qty, active_until) VALUES (?, ?, MAX(0, ?), 0) "
                "ON CONFLICT(user_id, boost_key) DO UPDATE SET qty = MAX(0, qty + ?)",
                (uid, boost_key, int(delta), int(delta)),
            )
            await conn.commit()

    async def activate_boost(self, uid: int, boost_key: str, dur_sec: int) -> Tuple[bool, str]:
        now = int(time.time())
        async with aiosqlite.connect(self.path) as conn:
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
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute(
                "SELECT * FROM server_boss WHERE active = 1 AND cur_hp > 0 AND expires_at > ? ORDER BY id DESC LIMIT 1",
                (now,),
            )).fetchone()
            return dict(r) if r else None

    async def spawn_server_boss(self, name: str, max_hp: int, reward_gems: int = 12_000, huge_id: str = "huge_cat", dur_min: int = 30) -> int:
        now = int(time.time())
        async with aiosqlite.connect(self.path) as conn:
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
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            rows = await (await conn.execute(
                "SELECT h.user_id, h.damage, h.last_hit_at, u.full_name "
                "FROM server_boss_hits h LEFT JOIN users u ON h.user_id = u.user_id "
                "WHERE h.boss_id = ? ORDER BY h.damage DESC LIMIT ?",
                (boss_id, limit),
            )).fetchall()
            return [dict(r) for r in rows]

    # -------------------- ПРОМОКОДЫ, ТОПЫ И ЛОГИ --------------------

    async def redeem_promo(self, uid: int, code: str) -> Tuple[bool, str]:
        clean = (code or "").strip().upper()
        if not clean:
            return False, "Введите промокод."
        async with aiosqlite.connect(self.path) as conn:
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
            else:
                await conn.execute("UPDATE users SET diamonds = diamonds + ? WHERE user_id = ?", (val, uid))
                lbl = f"+{val:,} 💎"
            await conn.commit()
            return True, f"Промокод {p['code']}: {lbl}"

    async def create_promo(self, code: str, kind: str, val: int, max_uses: int = 0) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "INSERT OR REPLACE INTO promo_codes (code, rew_kind, rew_val, max_uses, used_count, active) VALUES (?, ?, ?, ?, 0, 1)",
                (code.strip().upper(), kind, int(val), int(max_uses)),
            )
            await conn.commit()

    async def toggle_promo(self, code: str) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute("UPDATE promo_codes SET active = CASE WHEN active = 1 THEN 0 ELSE 1 END WHERE code = ?", (code,))
            await conn.commit()

    async def delete_promo(self, code: str) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute("DELETE FROM promo_codes WHERE code = ?", (code,))
            await conn.commit()

    async def list_promos(self) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            return [dict(r) for r in await (await conn.execute("SELECT * FROM promo_codes ORDER BY code ASC")).fetchall()]

    async def get_top_users(self, mode: str = "coins", limit: int = 10) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.path) as conn:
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
                return [dict(r) for r in rows]
            col_map = {
                "coins": "coins",
                "diamonds": "diamonds",
                "power": "team_power_cached",
                "fantasy": "fantasy_coins",
            }
            col = col_map.get(mode, "coins")
            rows = await (await conn.execute(
                f"SELECT user_id, full_name, gamepasses_json, {col} AS val FROM users WHERE is_banned = 0 ORDER BY {col} DESC LIMIT ?",
                (limit,),
            )).fetchall()
            return [dict(r) for r in rows]

    async def log_admin(self, admin_id: int, action: str) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "INSERT INTO admin_logs (admin_id, action, created_at) VALUES (?, ?, ?)",
                (admin_id, action[:240], int(time.time())),
            )
            await conn.execute("DELETE FROM admin_logs WHERE id NOT IN (SELECT id FROM admin_logs ORDER BY id DESC LIMIT 100)")
            await conn.commit()

    async def get_admin_logs(self, limit: int = 15) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            return [dict(r) for r in await (await conn.execute("SELECT * FROM admin_logs ORDER BY id DESC LIMIT ?", (limit,))).fetchall()]

    async def get_all_active_uids(self) -> List[int]:
        async with aiosqlite.connect(self.path) as conn:
            rows = await (await conn.execute("SELECT user_id FROM users WHERE is_banned = 0")).fetchall()
            return [int(r[0]) for r in rows]

    async def get_global_stats(self) -> Dict[str, int]:
        async with aiosqlite.connect(self.path) as conn:
            u_cnt = (await (await conn.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
            p_cnt = (await (await conn.execute("SELECT COUNT(*) FROM user_pets")).fetchone())[0]
            h_cnt = (await (await conn.execute("SELECT COUNT(*) FROM user_pets WHERE pet_id LIKE 'huge_%'")).fetchone())[0]
            f_cnt = (await (await conn.execute("SELECT COUNT(*) FROM users WHERE fantasy_unlocked = 1")).fetchone())[0]
        return {"users": int(u_cnt or 0), "pets": int(p_cnt or 0), "huges": int(h_cnt or 0), "fantasy_users": int(f_cnt or 0)}


db = Database(config.DB_PATH)
