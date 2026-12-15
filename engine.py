"""Игровой движок PSX Bot v1.2 — Хардкор-ребаланс 2.0, Лутбэги, Dark Matter, Magic Eggs и Tech World."""

from __future__ import annotations

import asyncio
import json
import random
import time
from typing import Any, Dict, List, Optional, Tuple

import aiosqlite

import config
from data_world import (
    ACHIEVEMENTS,
    ACH_MAP,
    BIOME_MAP,
    BOOSTS_META,
    DAILY_QUESTS,
    EGGS,
    EGG_MAP,
    ENCHANTS,
    EXCLUSIVE_SHOP,
    FANTASY_ORDER,
    FUSING_COST_FANTASY,
    FUSING_COST_SPAWN,
    FUSING_COST_TECH,
    GOLDEN_MACHINE_COSTS,
    MACHINE_ODDS,
    PETS,
    RAINBOW_MACHINE_COSTS,
    RARITIES,
    SPAWN_ORDER,
    STARTER_STEPS,
    TECH_ORDER,
    TIERS,
    fmt_ach_reward,
    fmt_left,
    fmt_num,
    parse_pet_enchants,
)
from database import db

# RAM-состояния онлайна, КД, Лутбэгов, Auto Hatch и мягкого анти-макроса
LAST_ACTIVE_TS: Dict[int, float] = {}
FARM_CLICK_TS: Dict[int, float] = {}
FARM_VOLLEY_TS: Dict[int, float] = {}
SAFE_CLICK_TS: Dict[int, float] = {}
FUSE_CLICK_TS: Dict[int, float] = {}
GOLDEN_SURPRISE_READY: Dict[int, str] = {}
LOOTBAGS_PENDING: Dict[int, List[Dict[str, Any]]] = {}
EGG_HATCH_TS: Dict[int, float] = {}
AUTO_HATCH_TASKS: Dict[int, Dict[str, Any]] = {}

MACRO_STREAK: Dict[int, Dict[str, Any]] = {}
MACRO_PENDING: Dict[int, Dict[str, Any]] = {}

_MACRO_ICONS: Tuple[Tuple[str, str], ...] = (
    ("cat",   "🐱 Кот"),
    ("dog",   "🐶 Пёс"),
    ("bunny", "🐰 Кролик"),
    ("fox",   "🦊 Лиса"),
    ("bear",  "🐻 Медведь"),
    ("drag",  "🐉 Дракон"),
)

# Кэш принадлежности питомцев к мирам/биомам
_PET_EGG_BIOMES: Dict[str, List[Tuple[str, str]]] = {}
for _egg in EGGS:
    for _pid, _ in _egg["drops"]:
        _PET_EGG_BIOMES.setdefault(_pid, []).append((_egg["world"], _egg["biome"]))


def reset_runtime_caches() -> None:
    FARM_CLICK_TS.clear()
    FARM_VOLLEY_TS.clear()
    SAFE_CLICK_TS.clear()
    FUSE_CLICK_TS.clear()
    GOLDEN_SURPRISE_READY.clear()
    LOOTBAGS_PENDING.clear()
    EGG_HATCH_TS.clear()
    MACRO_STREAK.clear()
    MACRO_PENDING.clear()
    for st in list(AUTO_HATCH_TASKS.values()):
        st["manual_stop"] = True
        t = st.get("task")
        if t is not None and not t.done():
            t.cancel()
    AUTO_HATCH_TASKS.clear()


def touch_player(uid: int) -> None:
    LAST_ACTIVE_TS[int(uid)] = time.monotonic()


def get_playing_count() -> int:
    now = time.monotonic()
    stale = [u for u, ts in LAST_ACTIVE_TS.items() if (now - ts) > 600.0]
    for u in stale:
        LAST_ACTIVE_TS.pop(u, None)
    return len(LAST_ACTIVE_TS)


def get_online_uids() -> List[int]:
    now = time.monotonic()
    return [u for u, ts in list(LAST_ACTIVE_TS.items()) if (now - ts) <= 600.0]


def get_safe_cd_left(uid: int) -> float:
    return max(0.0, config.SAFE_CLICK_CD_SEC - (time.monotonic() - SAFE_CLICK_TS.get(uid, 0.0)))


def parse_json_list(raw: Any) -> List[str]:
    try:
        arr = json.loads(raw or "[]") if isinstance(raw, str) else (raw or [])
        return [str(x) for x in arr] if isinstance(arr, list) else []
    except Exception:
        return []


def parse_json_dict(raw: Any) -> Dict[str, int]:
    try:
        d = json.loads(raw or "{}") if isinstance(raw, str) else (raw or {})
        return {str(k): int(v) for k, v in d.items()} if isinstance(d, dict) else {}
    except Exception:
        return {}


def has_gp(u: Optional[Dict[str, Any]], gp_key: str) -> bool:
    if not u:
        return False
    return gp_key in parse_json_list(u.get("gamepasses_json"))


def get_boss_cd_left(u: Optional[Dict[str, Any]], boss_key: str) -> int:
    """Возвращает оставшееся время респавна Босс-сундука в секундах (0 = готов к бою)."""
    if not u:
        return 0
    cd_map = parse_json_dict(u.get("boss_cd_json"))
    until = int(cd_map.get(boss_key, 0))
    return max(0, until - int(time.time()))


def get_user_power_cap(u: Optional[Dict[str, Any]]) -> Optional[int]:
    """
    Анти-буст новичков (защита от покупки хай-тир петов за 100💎 на Плазе):
      • Spawn World (без Fantasy): кап базовой силы стат-пета = 250 000 (выше RB Domortuus).
      • Fantasy World (без Tech):  кап базовой силы стат-пета = 150 000 000 (выше RB Angelus).
      • Tech World:                без ограничений.
    """
    if not u:
        return 250_000
    if int(u.get("tech_unlocked") or 0) == 1:
        return None
    if int(u.get("fantasy_unlocked") or 0) == 1:
        return 150_000_000
    return 250_000


def check_exclusive_gem_req(u: Optional[Dict[str, Any]], ex_id: str) -> Tuple[bool, str]:
    """Проверяет привязку волны Exclusive Shop к прогрессу игрока при покупке за 💎 Diamonds."""
    meta = EXCLUSIVE_SHOP.get(ex_id)
    if not meta:
        return False, "Питомец не найден."
    req = str(meta.get("req_flag") or "")
    lbl = str(meta.get("req_lbl") or req)
    if not req or not u:
        return True, ""
    if req.startswith("biome:"):
        bid = req.split(":", 1)[1]
        unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
        if bid not in unlocked:
            return False, f"Для покупки за 💎 сначала откройте локацию {lbl}."
        return True, ""
    if req == "fantasy":
        if int(u.get("fantasy_unlocked") or 0) != 1:
            return False, f"Для покупки за 💎 сначала откройте {lbl}."
        return True, ""
    if req == "heaven_gate":
        if int(u.get("heaven_gate") or 0) != 1:
            return False, f"Для покупки за 💎 сначала откройте {lbl}."
        return True, ""
    if req == "tech":
        if int(u.get("tech_unlocked") or 0) != 1:
            return False, f"Для покупки за 💎 сначала откройте {lbl}."
        return True, ""
    return True, ""


# -------------------- МЯГКИЙ АНТИ-МАКРОС --------------------

def get_macro_challenge(uid: int) -> Optional[Dict[str, Any]]:
    ch = MACRO_PENDING.get(uid)
    if not ch:
        return None
    if (time.monotonic() - float(ch.get("ts", 0.0))) > 600.0:
        MACRO_PENDING.pop(uid, None)
        return None
    return ch


def _spawn_macro_challenge(uid: int) -> Dict[str, Any]:
    choices = random.sample(_MACRO_ICONS, 3)
    ans_key, ans_lbl = random.choice(choices)
    ch = {
        "answer": ans_key,
        "answer_lbl": ans_lbl,
        "choices": choices,
        "ts": time.monotonic(),
    }
    MACRO_PENDING[uid] = ch
    return ch


def solve_macro_challenge(uid: int, chosen_key: str) -> Tuple[bool, str]:
    ch = MACRO_PENDING.get(uid)
    if not ch:
        return True, "Проверка уже пройдена."
    if chosen_key == ch["answer"]:
        MACRO_PENDING.pop(uid, None)
        MACRO_STREAK[uid] = {"cnt": 0, "last": time.monotonic()}
        return True, "Проверка пройдена, можно фармить дальше."
    _spawn_macro_challenge(uid)
    return False, "Неверная кнопка! Выберите правильную иконку."


def _record_farm_click_and_check_macro(uid: int, now_m: float) -> bool:
    st = MACRO_STREAK.get(uid)
    if not st or (now_m - float(st.get("last", 0.0))) > 14.0:
        MACRO_STREAK[uid] = {"cnt": 1, "last": now_m}
        return False
    cnt = int(st.get("cnt", 0)) + 1
    st["cnt"] = cnt
    st["last"] = now_m
    if cnt >= int(getattr(config, "MACRO_CHECK_CLICKS", 45)):
        _spawn_macro_challenge(uid)
        MACRO_STREAK[uid] = {"cnt": 0, "last": now_m}
        return True
    return False


# -------------------- СЕРВЕРНЫЕ БУСТЫ, ЧАРЫ И БОНУСЫ ИГРОКА --------------------

def get_server_boosts() -> Dict[str, Any]:
    now = int(time.time())
    lu = db.cfg_int("srv_luck_until")
    cu = db.cfg_int("srv_coins_until")
    gu = db.cfg_int("srv_gems_until")
    du = db.cfg_int("srv_dmg_until")
    lbu = db.cfg_int("srv_lbag_until")
    mgu = db.cfg_int("srv_magic_until")
    edu = db.cfg_int("srv_eggdisc_until")
    ncu = db.cfg_int("srv_nocd_until")
    return {
        "luck":         max(1.0, db.cfg_float("srv_luck_mult")) if lu > now else 1.0,
        "luck_left":    max(0, lu - now),
        "coins":        max(1.0, db.cfg_float("srv_coins_mult")) if cu > now else 1.0,
        "coins_left":   max(0, cu - now),
        "gems":         max(1.0, db.cfg_float("srv_gems_mult")) if gu > now else 1.0,
        "gems_left":    max(0, gu - now),
        "dmg":          max(1.0, db.cfg_float("srv_dmg_mult")) if du > now else 1.0,
        "dmg_left":     max(0, du - now),
        "lbag":         max(1.0, db.cfg_float("srv_lbag_mult")) if lbu > now else 1.0,
        "lbag_left":    max(0, lbu - now),
        "magic":        mgu > now,
        "magic_left":   max(0, mgu - now),
        "eggdisc":      edu > now,
        "eggdisc_left": max(0, edu - now),
        "nocd":         ncu > now,
        "nocd_left":    max(0, ncu - now),
    }


def get_active_huge_event() -> Optional[Dict[str, Any]]:
    """Возвращает активный ивент на спавн Хьюга в выбранном яйце (или во всех яйцах), либо None."""
    now = int(time.time())
    if db.cfg_int("ev_huge_active") != 1:
        return None
    until = db.cfg_int("ev_huge_until")
    if until <= now:
        return None
    total = db.cfg_int("ev_huge_total")
    left = db.cfg_int("ev_huge_left")
    if total > 0 and left <= 0:
        return None
    hid = db.cfg_str("ev_huge_id")
    if hid not in PETS:
        hid = "huge_cat"
    egg_id = db.cfg_str("ev_huge_egg") or "any"
    if egg_id != "any" and egg_id not in EGG_MAP:
        egg_id = "any"
    chance = max(0.001, min(50.0, db.cfg_float("ev_huge_chance")))
    return {
        "huge_id": hid,
        "huge_name": PETS[hid]["name"],
        "huge_ico": PETS[hid]["ico"],
        "egg_id": egg_id,
        "egg_name": "Все яйца" if egg_id == "any" else EGG_MAP[egg_id]["name"],
        "chance": chance,
        "total": total,
        "left": left,
        "time_left": max(0, until - now),
    }



def _roll_enchants_for_pet(rar: str) -> str:
    roll_keys = [k for k, m in ENCHANTS.items() if m.get("rollable")]
    roll_w = [ENCHANTS[k]["w"] for k in roll_keys]
    uniq_keys = [k for k in roll_keys if ENCHANTS[k].get("unique")]
    uniq_w = [ENCHANTS[k]["w"] for k in uniq_keys]

    picked: List[str] = []
    if rar == "mythical":
        if uniq_keys:
            picked.append(random.choices(uniq_keys, weights=uniq_w, k=1)[0])
        while len(picked) < 3:
            c = random.choices(roll_keys, weights=roll_w, k=1)[0]
            if c not in picked:
                picked.append(c)
        return ",".join(picked)

    cnt = 2 if random.random() < 0.45 else 1
    while len(picked) < cnt:
        c = random.choices(roll_keys, weights=roll_w, k=1)[0]
        if c not in picked:
            picked.append(c)
    return ",".join(picked)


def get_equipped_enchant_totals(all_pets: List[Dict[str, Any]]) -> Dict[str, Any]:
    coins_pct = 0.0
    fcoins_pct = 0.0
    tcoins_pct = 0.0
    gems_pct = 0.0
    chest_pct = 0.0
    team_pct = 0.0
    glitter_cnt = 0

    for p in all_pets:
        if int(p.get("equipped") or 0) != 1 or p.get("plaza_lot_id") or int(p.get("in_bank") or 0) == 1:
            continue
        for ek in parse_pet_enchants(p.get("enchant")):
            em = ENCHANTS.get(ek)
            if not em:
                continue
            coins_pct += float(em.get("coins_pct", 0))
            fcoins_pct += float(em.get("fcoins_pct", 0))
            tcoins_pct += float(em.get("tcoins_pct", 0))
            gems_pct += float(em.get("gems_pct", 0))
            chest_pct += float(em.get("chest_pct", 0))
            team_pct += float(em.get("team_pct", 0))
            if em.get("glitter"):
                glitter_cnt += 1

    return {
        "coins_mult":  1.0 + min(2.20, coins_pct / 100.0),
        "fcoins_mult": 1.0 + min(2.20, fcoins_pct / 100.0),
        "tcoins_mult": 1.0 + min(2.20, tcoins_pct / 100.0),
        "gems_mult":   1.0 + min(1.20, gems_pct / 100.0),
        "chest_mult":  1.0 + min(2.20, chest_pct / 100.0),
        "team_mult":   1.0 + min(1.20, team_pct / 100.0),
        "glitter_cnt": min(4, glitter_cnt),
    }


def get_ach_passive_bonuses(u: Optional[Dict[str, Any]]) -> Tuple[int, int]:
    if not u:
        return 0, 0
    done = set(parse_json_list(u.get("achievements_json")))
    inv_b, eq_b = 0, 0
    for ak in done:
        ach = ACH_MAP.get(ak)
        if not ach:
            continue
        rew = ach.get("rew") or {}
        inv_b += int(rew.get("inv_slots", 0))
        eq_b += int(rew.get("equip_slots", 0))
    return inv_b, eq_b


def get_player_bonuses(
    u: Dict[str, Any],
    boosts_map: Dict[str, Dict[str, int]],
    col_cnt: int,
    all_pets: Optional[List[Dict[str, Any]]] = None,
    ref_active: int = 0,
) -> Dict[str, Any]:
    now = int(time.time())
    up = parse_json_dict(u.get("upgrades_json"))
    gps = set(parse_json_list(u.get("gamepasses_json")))
    ref_cl = set(parse_json_list(u.get("ref_claimed_json")))
    srv = get_server_boosts()
    ench = get_equipped_enchant_totals(all_pets or [])

    eq_slots = 4 + up.get("equip_slots", 0) + (1 if col_cnt >= 15 else 0) + (1 if col_cnt >= 115 else 0)
    if "equip_8" in gps:
        eq_slots += 4
    if "equip_15" in gps:
        eq_slots += 7
    if "ref_10" in ref_cl:
        eq_slots += 1

    inv_cap = 50 + up.get("inv_space", 0) * 50 + (50 if col_cnt >= 40 else 0)
    if "pet_storage" in gps:
        inv_cap += 100
    if "super_storage" in gps:
        inv_cap += 500
    ach_inv, ach_eq = get_ach_passive_bonuses(u)
    inv_cap += ach_inv
    eq_slots += ach_eq

    # Friends Boost: +5% ко всем монетам за каждого активного друга (до +50%)
    friends_mult = 1.0 + min(0.50, max(0, int(ref_active)) * 0.05)

    dmg_mult = (1.0 + up.get("pet_dmg", 0) * 0.12) * (1.10 if "hoverboard" in gps else 1.0) * ench["team_mult"] * srv["dmg"]
    gems_mult = (1.0 + up.get("more_gems", 0) * 0.15) * (1.20 if "vip" in gps else 1.0) * ench["gems_mult"] * srv["gems"]
    coins_mult = 1.0 * ench["coins_mult"] * srv["coins"] * friends_mult
    fcoins_mult = 1.0 * ench["fcoins_mult"] * srv["coins"] * friends_mult
    tcoins_mult = 1.0 * ench["tcoins_mult"] * srv["coins"] * friends_mult
    crit_chance = 0.07 + up.get("crit_chance", 0) * 0.04
    afk_mult = 1.35 if "hoverboard" in gps else 1.0

    # Аддитивная удача
    luck_mult = 1.0
    luck_mult += up.get("egg_luck", 0) * 0.12
    if col_cnt >= 75:
        luck_mult += 0.25
    if "lucky" in gps:
        luck_mult += 0.75
    if srv["luck"] > 1.0:
        luck_mult += (srv["luck"] - 1.0)

    max_hatch = 3 if "triple_eggs" in gps else 1
    hatch_cd = float(config.EGG_HATCH_CD_SKIP if "egg_skip" in gps else config.EGG_HATCH_CD_NORMAL)

    active_b: List[str] = []
    if boosts_map.get("triple_coins", {}).get("active_until", 0) > now:
        coins_mult *= 3.0
        fcoins_mult *= 3.0
        tcoins_mult *= 3.0
        active_b.append("Coins x3")
    if boosts_map.get("triple_damage", {}).get("active_until", 0) > now:
        dmg_mult *= 3.0
        active_b.append("Урон x3")
    if boosts_map.get("super_lucky", {}).get("active_until", 0) > now:
        luck_mult += 1.0
        active_b.append("Luck +1.0")
    if boosts_map.get("ultra_lucky", {}).get("active_until", 0) > now:
        luck_mult += 2.0
        active_b.append("Ultra +2.0")

    return {
        "equip_slots": eq_slots,
        "inv_cap": inv_cap,
        "dmg_mult": dmg_mult,
        "luck_mult": round(luck_mult, 2),
        "gems_mult": gems_mult,
        "coins_mult": coins_mult,
        "fcoins_mult": fcoins_mult,
        "tcoins_mult": tcoins_mult,
        "friends_mult": friends_mult,
        "chest_mult": ench["chest_mult"],
        "glitter_cnt": ench["glitter_cnt"],
        "crit_chance": min(0.50, crit_chance),
        "afk_mult": afk_mult,
        "max_hatch": max_hatch,
        "hatch_cd": hatch_cd,
        "has_teleport": "teleport" in gps,
        "has_vip": "vip" in gps,
        "has_auto_hatch": "auto_hatch" in gps,
        "has_triple": "triple_eggs" in gps,
        "has_skip": "egg_skip" in gps,
        "has_magic_eggs": ("magic_eggs" in gps) or srv["magic"],
        "egg_disc": 0.5 if srv["eggdisc"] else 1.0,
        "has_super_magnet": "super_magnet" in gps,
        "dm_slots": config.DM_SLOTS_VIP if "vip" in gps else config.DM_SLOTS_BASE,
        "active_boosts": active_b,
        "upgrades": up,
        "gamepasses": gps,
    }


def calc_egg_effective_chances(drops: List[Tuple[str, float]], luck_mult: float) -> List[Tuple[str, float]]:
    bonus = max(0.0, float(luck_mult) - 1.0)
    raw: List[Tuple[str, float]] = []
    for pid, base_w in drops:
        rar = PETS.get(pid, {}).get("rar", "basic")
        if rar == "basic":
            m = 1.0
        elif rar == "rare":
            m = 1.0 + bonus * 0.35
        elif rar == "epic":
            m = 1.0 + bonus * 0.75
        elif rar in ("legendary", "mythical"):
            m = 1.0 + bonus
        elif rar == "huge":
            m = min(2.5, 1.0 + bonus * 0.35)
        else:
            m = 1.0
        raw.append((pid, float(base_w) * m))
    tot = sum(w for _, w in raw)
    if tot <= 0:
        return list(drops)
    return [(pid, (w / tot) * 100.0) for pid, w in raw]


def calc_top4_stat_avg(all_pets: List[Dict[str, Any]], power_cap: Optional[int] = None) -> int:
    """Средняя базовая сила 4 сильнейших стат-петов (с учётом анти-буст капа мира)."""
    powers: List[int] = []
    for p in all_pets:
        if p.get("plaza_lot_id") or int(p.get("in_bank") or 0) == 1:
            continue
        meta = PETS.get(p["pet_id"])
        if not meta or meta["rar"] == "huge":
            continue
        t_m = TIERS.get(p["tier"], TIERS["normal"])["mult"]
        if meta["rar"] == "exclusive":
            pw = int(meta["power"])
        else:
            pw = int(round(meta["power"] * t_m))
            if power_cap is not None and pw > power_cap:
                pw = power_cap
        powers.append(max(1, pw))
    if not powers:
        return 2
    powers.sort(reverse=True)
    top4 = powers[:4]
    return max(2, int(round(sum(top4) / len(top4))))


def calc_pet_power(p: Dict[str, Any], top4_avg: int, power_cap: Optional[int] = None) -> int:
    meta = PETS.get(p["pet_id"])
    if not meta:
        return 1

    e_dmg_pct = 0.0
    for ek in parse_pet_enchants(p.get("enchant")):
        em = ENCHANTS.get(ek)
        if em:
            e_dmg_pct += float(em.get("dmg_pct", 0))
    e_dmg_mult = 1.0 + (e_dmg_pct / 100.0)

    if meta["rar"] == "huge":
        return max(2, int(round(top4_avg * 1.0 * e_dmg_mult)))
    if meta["rar"] == "exclusive":
        return max(1, int(round(meta["power"] * e_dmg_mult)))

    t_m = TIERS.get(p["tier"], TIERS["normal"])["mult"]
    base_pw = int(round(meta["power"] * t_m))
    if power_cap is not None and base_pw > power_cap:
        base_pw = power_cap
    return max(1, int(round(base_pw * e_dmg_mult)))


def calc_team_power(
    all_pets: List[Dict[str, Any]],
    dmg_mult: float = 1.0,
    power_cap: Optional[int] = None,
) -> Tuple[int, int]:
    top4_avg = calc_top4_stat_avg(all_pets, power_cap=power_cap)
    eq = [
        p for p in all_pets
        if int(p.get("equipped") or 0) == 1 and not p.get("plaza_lot_id") and int(p.get("in_bank") or 0) == 0
    ]
    raw = sum(calc_pet_power(p, top4_avg, power_cap=power_cap) for p in eq)
    return max(1, int(round(raw * dmg_mult))), top4_avg


async def sync_team_power_cache(uid: int) -> int:
    u = await db.get_user(uid)
    if not u:
        return 1
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    pwr, _ = calc_team_power(all_pets, bon["dmg_mult"], power_cap=get_user_power_cap(u))
    await db.update_user(uid, team_power_cached=pwr)
    return pwr


def fmt_pet_name(p: Dict[str, Any]) -> str:
    meta = PETS.get(p["pet_id"], {"name": p["pet_id"], "ico": "🐾", "rar": "basic"})
    t_ico = TIERS.get(p["tier"], TIERS["normal"])["ico"]
    r_ico = RARITIES.get(meta["rar"], RARITIES["basic"])["ico"]
    sn = f" #{int(p['serial_num']):04d}" if int(p.get("serial_num") or 0) > 0 else ""
    lck = " 🔒" if int(p.get("is_locked") or 0) else ""
    plz = " 🏷" if p.get("plaza_lot_id") else ""
    bnk = " 🏦" if int(p.get("in_bank") or 0) == 1 else ""
    eks = parse_pet_enchants(p.get("enchant"))
    e_tag = f" [{''.join(ENCHANTS[k]['ico'] for k in eks)}]" if eks else ""
    return f"{r_ico}{t_ico} {meta['name']}{sn}{e_tag}{lck}{plz}{bnk}"


async def equip_best_team(uid: int) -> Tuple[int, int]:
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    cap = get_user_power_cap(u)
    top4_avg = calc_top4_stat_avg(all_pets, power_cap=cap)
    avail = [p for p in all_pets if not p.get("plaza_lot_id") and int(p.get("in_bank") or 0) == 0]
    ranked = sorted(avail, key=lambda p: calc_pet_power(p, top4_avg, power_cap=cap), reverse=True)
    chosen = [int(p["id"]) for p in ranked[: bon["equip_slots"]]]
    await db.set_equipped_ids(uid, chosen)
    pwr = await sync_team_power_cache(uid)
    return len(chosen), pwr


# -------------------- 🎒 ЛУТБЭГИ (АКТИВНЫЙ ФАРМ + SUPER MAGNET) --------------------

def _make_lootbag(biome: Dict[str, Any], bon: Dict[str, Any]) -> Dict[str, Any]:
    """Генерирует Лутбэг (Basic / Rare / Epic / Legendary) по текущему биому игрока."""
    roll = random.random() * 100.0
    if roll < 2.0:
        tier, ico, mult, b_ch = "Legendary", "🟡", 5.0, 0.35
    elif roll < 10.0:
        tier, ico, mult, b_ch = "Epic", "🟣", 2.6, 0.12
    elif roll < 35.0:
        tier, ico, mult, b_ch = "Rare", "🔵", 1.6, 0.0
    else:
        tier, ico, mult, b_ch = "Basic", "🎒", 1.0, 0.0

    mid_t = biome["targets"][1]
    cur_k = biome["cur"]
    cur_mult = bon["tcoins_mult"] if cur_k == "tech_coins" else (bon["fcoins_mult"] if cur_k == "fantasy_coins" else bon["coins_mult"])
    cur_ico = "⚙️" if cur_k == "tech_coins" else ("🌟" if cur_k == "fantasy_coins" else "💰")

    mag_bonus = 1.15 if bon["has_super_magnet"] else 1.0
    rew_amt = max(10, int(round(mid_t["rew"] * 0.45 * mult * cur_mult * mag_bonus)))
    gems_amt = max(2, int(round(mid_t["gems"] * 0.65 * mult * bon["gems_mult"] * mag_bonus)))
    boost_key = random.choice(list(BOOSTS_META.keys())) if (b_ch > 0 and random.random() < b_ch) else ""
    return {
        "tier": tier,
        "ico": ico,
        "cur": cur_k,
        "cur_ico": cur_ico,
        "rew": rew_amt,
        "gems": gems_amt,
        "boost": boost_key,
    }


async def _grant_lootbag(uid: int, bag: Dict[str, Any]) -> None:
    cur_k = str(bag["cur"])
    rew = int(bag["rew"])
    gems = int(bag["gems"])
    if cur_k == "tech_coins":
        await db.add_currency(uid, tech_coins=rew, diamonds=gems, earned=rew * 5000)
    elif cur_k == "fantasy_coins":
        await db.add_currency(uid, fantasy_coins=rew, diamonds=gems, earned=rew * 1000)
    else:
        await db.add_currency(uid, coins=rew, diamonds=gems, earned=rew)
    if bag.get("boost"):
        await db.add_boost(uid, str(bag["boost"]), 1)


async def collect_lootbags(uid: int) -> Tuple[bool, str]:
    """Собирает все накопленные Лутбэги на экране фарма."""
    bags = LOOTBAGS_PENDING.pop(uid, [])
    if not bags:
        return False, "Нет несобранных Лутбэгов."
    tot_c = tot_fc = tot_tc = tot_g = 0
    boosts_got: List[str] = []
    for b in bags:
        await _grant_lootbag(uid, b)
        if b["cur"] == "tech_coins":
            tot_tc += int(b["rew"])
        elif b["cur"] == "fantasy_coins":
            tot_fc += int(b["rew"])
        else:
            tot_c += int(b["rew"])
        tot_g += int(b["gems"])
        if b.get("boost"):
            boosts_got.append(BOOSTS_META[b["boost"]]["ico"])
    await db.inc_stat_and_quest(uid, "lootbags", len(bags))

    parts: List[str] = []
    if tot_c:
        parts.append(f"+{fmt_num(tot_c)}💰")
    if tot_fc:
        parts.append(f"+{fmt_num(tot_fc)}🌟")
    if tot_tc:
        parts.append(f"+{fmt_num(tot_tc)}⚙️")
    if tot_g:
        parts.append(f"+{fmt_num(tot_g)}💎")
    if boosts_got:
        parts.append("🧪" + "".join(boosts_got))
    return True, f"🎒 Собрано Лутбэгов ({len(bags)}): " + " ".join(parts)


# -------------------- ФАРМ v1.2 (ЗАЛП x5, ЛУТБЭГИ, КД БОССОВ, АНТИ-МАКРОС) --------------------

def _cur_ico_and_mult(cur_k: str, bon: Dict[str, Any]) -> Tuple[str, float]:
    if cur_k == "tech_coins":
        return "⚙️", float(bon["tcoins_mult"])
    if cur_k == "fantasy_coins":
        return "🌟", float(bon["fcoins_mult"])
    return "💰", float(bon["coins_mult"])


async def _add_world_currency(uid: int, cur_k: str, amt: int, gems: int) -> None:
    if cur_k == "tech_coins":
        await db.add_currency(uid, tech_coins=amt, diamonds=gems, earned=amt * 5000)
    elif cur_k == "fantasy_coins":
        await db.add_currency(uid, fantasy_coins=amt, diamonds=gems, earned=amt * 1000)
    else:
        await db.add_currency(uid, coins=amt, diamonds=gems, earned=amt)


async def hit_biome_target(uid: int, biome_id: str, target_idx: int, hits: int = 1) -> Tuple[bool, str, Dict[str, Any]]:
    if get_macro_challenge(uid):
        return False, "Пройдите проверку фарма на экране.", {"macro": True}

    now_m = time.monotonic()
    hits = 5 if hits >= 5 else 1

    if target_idx == 2:
        _sc_lim = 1.0 if get_server_boosts()["nocd"] else config.SAFE_CLICK_CD_SEC
        safe_left = _sc_lim - (now_m - SAFE_CLICK_TS.get(uid, 0.0))
        if safe_left > 0:
            return False, f"Сейф на перезарядке: {safe_left:.1f}с", {}

    if hits == 5:
        cd = 3.2
        if (now_m - FARM_VOLLEY_TS.get(uid, 0.0)) < cd:
            left = cd - (now_m - FARM_VOLLEY_TS.get(uid, 0.0))
            return False, f"Залп x5 перезаряжается: {left:.1f}с", {}
    else:
        if (now_m - FARM_CLICK_TS.get(uid, 0.0)) < config.FARM_CLICK_CD_SEC:
            return False, "Слишком быстро, подождите секунду.", {}

    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден.", {}
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    biome = BIOME_MAP.get(biome_id)
    if not biome or biome_id not in unlocked:
        return False, "Этот биом ещё закрыт.", {}

    targets = biome["targets"]
    if not (0 <= target_idx < len(targets)):
        return False, "Цель не найдена.", {}
    tgt = targets[target_idx]

    if _record_farm_click_and_check_macro(uid, now_m):
        await db.log_player(uid, "macro", f"Триггер анти-макроса в {biome_id} (подряд {config.MACRO_CHECK_CLICKS} кликов)")
        return False, "Проверка активности: выберите нужную иконку на экране.", {"macro": True}

    if target_idx == 2:
        SAFE_CLICK_TS[uid] = now_m
    if hits == 5:
        FARM_VOLLEY_TS[uid] = now_m
    else:
        FARM_CLICK_TS[uid] = now_m

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    ref_act = await db.get_ref_active_count(uid)
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets, ref_active=ref_act)
    team_pwr, _ = calc_team_power(all_pets, bon["dmg_mult"], power_cap=get_user_power_cap(u))

    hp_map = parse_json_dict(u.get("target_hp_json"))
    hp_key = f"{biome_id}:{target_idx}"
    max_hp = int(tgt["hp"])
    cur_hp = int(hp_map.get(hp_key, max_hp))
    if cur_hp <= 0 or cur_hp > max_hp:
        cur_hp = max_hp

    cur_k = str(biome["cur"])
    cur_ico, cur_mult = _cur_ico_and_mult(cur_k, bon)

    tot_dmg = 0
    tot_cur = 0
    tot_gems = 0
    breaks = 0
    crits = 0
    extra: List[str] = []

    for _ in range(hits):
        is_crit = random.random() < bon["crit_chance"]
        if is_crit:
            crits += 1
        dmg = max(1, int(round(team_pwr * (1.9 if is_crit else 1.0) * random.uniform(0.93, 1.08))))
        dealt = min(cur_hp, dmg)
        tot_dmg += dealt

        if bon["glitter_cnt"] > 0 and random.random() < (0.06 * bon["glitter_cnt"]):
            gl_g = max(1, int(round(tgt["gems"] * 0.15 * bon["gems_mult"])))
            tot_gems += gl_g

        if dmg >= cur_hp:
            breaks = 1
            tot_cur += max(3, int(round(tgt["rew"] * cur_mult * random.uniform(0.93, 1.07))))
            tot_gems += max(1, int(round(tgt["gems"] * bon["gems_mult"] * random.uniform(0.90, 1.10))))
            cur_hp = max_hp

            # Дефицит зелек: на сейфах 2.5% шанс буста (вместо 8%)
            if target_idx == 2 and random.random() < 0.025:
                bk = random.choice(list(BOOSTS_META.keys()))
                await db.add_boost(uid, bk, 1)
                extra.append(f"Выпал буст: {BOOSTS_META[bk]['name']}")

            # 🎒 Лутбэг за активный слом цели (14% обычные / 28% сейф)
            lbag_ch = min(0.85, (0.28 if target_idx == 2 else 0.14) * get_server_boosts()["lbag"])
            if random.random() < lbag_ch:
                bag = _make_lootbag(biome, bon)
                if bon["has_super_magnet"]:
                    await _grant_lootbag(uid, bag)
                    await db.inc_stat_and_quest(uid, "lootbags", 1)
                    b_s = f" +🧪" if bag["boost"] else ""
                    extra.append(f"🧲 {bag['ico']}{bag['tier']} (+{fmt_num(bag['rew'])}{bag['cur_ico']}, +{fmt_num(bag['gems'])}💎{b_s})")
                else:
                    q = LOOTBAGS_PENDING.setdefault(uid, [])
                    if len(q) < 5:
                        q.append(bag)
                        extra.append(f"{bag['ico']} Выпал {bag['tier']} Лутбэг!")

            if uid not in GOLDEN_SURPRISE_READY and random.random() < 0.04:
                GOLDEN_SURPRISE_READY[uid] = biome_id
                extra.append("Появился Золотой сундук (x2.5 лут)")
            break
        else:
            cur_hp -= dmg
            frac = min(0.35, dmg / max(1, max_hp))
            tot_cur += max(1, int(round(tgt["rew"] * frac * 0.12 * cur_mult)))

    hp_map[hp_key] = cur_hp
    await db.update_user(uid, target_hp_json=json.dumps(hp_map), team_power_cached=team_pwr)
    await _add_world_currency(uid, cur_k, tot_cur, tot_gems)

    if breaks > 0:
        await db.inc_stat_and_quest(uid, "breaks", breaks)
        if 0 <= target_idx <= 2:
            t_sk = ("coins_broken", "crates_broken", "safes_broken")[target_idx]
            await db.inc_stat_and_quest(uid, t_sk, breaks)

    crit_s = f" (крит x{crits})" if crits else ""
    if breaks > 0:
        msg = f"{tgt['name']} сломан{crit_s}"
    else:
        pct = round((cur_hp / max_hp) * 100, 1)
        msg = f"Удар -{fmt_num(tot_dmg)}{crit_s}, осталось {fmt_num(cur_hp)} HP ({pct}%)"

    return True, msg, {
        "dmg": tot_dmg,
        "cur_amt": tot_cur,
        "cur_ico": cur_ico,
        "gems": tot_gems,
        "breaks": breaks,
        "extra": extra,
    }


async def claim_golden_surprise_chest(uid: int, biome_id: str) -> Tuple[bool, str, Dict[str, Any]]:
    if GOLDEN_SURPRISE_READY.get(uid) != biome_id:
        return False, "Золотой сундук уже собран.", {}
    GOLDEN_SURPRISE_READY.pop(uid, None)
    u = await db.get_user(uid)
    biome = BIOME_MAP.get(biome_id, BIOME_MAP["town"])
    safe_t = biome["targets"][2]
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    ref_act = await db.get_ref_active_count(uid)
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets, ref_active=ref_act)
    cur_k = str(biome["cur"])
    cur_ico, cur_mult = _cur_ico_and_mult(cur_k, bon)

    rew = max(35, int(round(safe_t["rew"] * 2.5 * cur_mult)))
    gems = max(8, int(round(safe_t["gems"] * 2.0 * bon["gems_mult"])))
    boost_txt = ""
    if random.random() < 0.35:
        bk = random.choice(list(BOOSTS_META.keys()))
        await db.add_boost(uid, bk, 1)
        boost_txt = f" и {BOOSTS_META[bk]['name']}"

    await _add_world_currency(uid, cur_k, rew, gems)
    await db.inc_stat_and_quest(uid, "breaks", 1)
    return True, f"Золотой сундук: +{fmt_num(rew)}{cur_ico}, +{fmt_num(gems)}💎{boost_txt}", {
        "rew": rew, "cur_ico": cur_ico, "gems": gems,
    }


async def hit_biome_boss_chest(uid: int, biome_id: str) -> Tuple[bool, str, Dict[str, Any]]:
    """Босс-сундук локации с респавн-таймером (5-20м), анти-макросом и 25% шансом буста."""
    if get_macro_challenge(uid):
        return False, "Пройдите проверку фарма на экране.", {"macro": True}
    u = await db.get_user(uid)
    biome = BIOME_MAP.get(biome_id)
    if not u or not biome or not biome.get("boss_chest"):
        return False, "В этой зоне нет босс-сундука.", {}
    if biome_id not in set(parse_json_list(u.get("unlocked_biomes_json"))):
        return False, "Этот биом закрыт.", {}

    bc = biome["boss_chest"]
    cd_left = 0 if get_server_boosts()["nocd"] else get_boss_cd_left(u, str(bc["key"]))
    if cd_left > 0:
        return False, f"⏳ {bc['name']} восстанавливается: ещё {fmt_left(cd_left)}.", {}

    now_m = time.monotonic()
    if (now_m - FARM_CLICK_TS.get(uid, 0.0)) < config.FARM_CLICK_CD_SEC:
        return False, "Подождите секунду.", {}

    if _record_farm_click_and_check_macro(uid, now_m):
        await db.log_player(uid, "macro", f"Триггер анти-макроса на боссе {bc['name']} ({config.MACRO_CHECK_CLICKS} кликов)")
        return False, "Проверка активности: выберите нужную иконку на экране.", {"macro": True}

    FARM_CLICK_TS[uid] = now_m

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    ref_act = await db.get_ref_active_count(uid)
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets, ref_active=ref_act)
    team_pwr, _ = calc_team_power(all_pets, bon["dmg_mult"], power_cap=get_user_power_cap(u))

    hp_map = parse_json_dict(u.get("target_hp_json"))
    bkey = f"boss:{bc['key']}"
    max_hp = int(bc["hp"])
    cur_hp = int(hp_map.get(bkey, max_hp))
    if cur_hp <= 0 or cur_hp > max_hp:
        cur_hp = max_hp

    is_crit = random.random() < bon["crit_chance"]
    dmg = max(120, int(round(team_pwr * bon["chest_mult"] * (1.9 if is_crit else 1.0) * random.uniform(0.95, 1.08))))
    new_hp = max(0, cur_hp - dmg)

    cur_k = str(biome["cur"])
    cur_ico, cur_mult = _cur_ico_and_mult(cur_k, bon)
    frac = min(1.0, dmg / max(1, max_hp))
    rew_hit = max(40, int(round(bc["rew"] * frac * 0.14 * cur_mult)))
    gems_hit = max(5, int(round(bc["gems"] * frac * 0.14 * bon["gems_mult"])))

    broken = False
    extra: List[str] = []
    cd_map = parse_json_dict(u.get("boss_cd_json"))
    if new_hp <= 0:
        broken = True
        new_hp = max_hp
        rew_hit += int(round(bc["rew"] * cur_mult))
        gems_hit += int(round(bc["gems"] * bon["gems_mult"]))
        resp_s = int(config.BOSS_RESPAWN_CD_SEC.get(str(bc["key"]), 600))
        cd_map[str(bc["key"])] = int(time.time()) + resp_s
        await db.inc_stat_and_quest(uid, "bosses", 1)
        if random.random() < 0.25:
            bk = random.choice(list(BOOSTS_META.keys()))
            await db.add_boost(uid, bk, 1)
            extra.append(f"Выпал буст {BOOSTS_META[bk]['name']}")
        extra.append(f"Респавн через {fmt_left(resp_s)}")
        await db.log_player(uid, "boss", f"Сломал {bc['name']} (+{fmt_num(rew_hit)}{cur_ico}, +{fmt_num(gems_hit)}💎)")

    hp_map[bkey] = new_hp
    upd: Dict[str, Any] = {
        "target_hp_json": json.dumps(hp_map),
        "boss_cd_json": json.dumps(cd_map),
        "team_power_cached": team_pwr,
    }
    if bc["key"] == "magma":
        upd["magma_hp"] = new_hp
    await db.update_user(uid, **upd)
    await _add_world_currency(uid, cur_k, rew_hit, gems_hit)

    return True, (f"{bc['name']} сломан" if broken else f"Удар по {bc['name']}: -{fmt_num(dmg)}"), {
        "dmg": dmg, "hp_left": new_hp, "max_hp": max_hp, "broken": broken,
        "rew": rew_hit, "cur_ico": cur_ico, "gems": gems_hit, "extra": extra,
    }


async def hit_server_boss(uid: int) -> Tuple[bool, str, Dict[str, Any]]:
    boss = await db.get_active_server_boss()
    if not boss:
        return False, "Активного Серверного Босса сейчас нет.", {}
    now = int(time.time())
    bid = int(boss["id"])

    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    team_pwr, _ = calc_team_power(all_pets, bon["dmg_mult"], power_cap=get_user_power_cap(u))

    async with db.connect() as conn:
        conn.row_factory = aiosqlite.Row
        hr = await (await conn.execute(
            "SELECT damage, last_hit_at FROM server_boss_hits WHERE boss_id = ? AND user_id = ?", (bid, uid)
        )).fetchone()
        if hr and (now - int(hr["last_hit_at"] or 0)) < 10:
            return False, f"Перезарядка: {10 - (now - int(hr['last_hit_at']))}с", {}

        is_crit = random.random() < bon["crit_chance"]
        dmg = max(100, int(round(team_pwr * bon["chest_mult"] * (1.9 if is_crit else 1.0) * random.uniform(0.95, 1.10))))

        br = await (await conn.execute("SELECT cur_hp, active FROM server_boss WHERE id = ?", (bid,))).fetchone()
        if not br or not int(br["active"]) or int(br["cur_hp"]) <= 0:
            return False, "Босс уже повержен.", {}

        new_hp = max(0, int(br["cur_hp"]) - dmg)
        await conn.execute(
            "INSERT INTO server_boss_hits (boss_id, user_id, damage, last_hit_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(boss_id, user_id) DO UPDATE SET damage = damage + excluded.damage, last_hit_at = excluded.last_hit_at",
            (bid, uid, dmg, now),
        )
        await conn.execute("UPDATE server_boss SET cur_hp = ?, active = CASE WHEN ? <= 0 THEN 0 ELSE 1 END WHERE id = ?", (new_hp, new_hp, bid))
        await conn.commit()

    await db.inc_stat_and_quest(uid, "sboss", 1)
    hit_gems = max(20, int(round(65 * bon["gems_mult"])))
    await db.add_currency(uid, diamonds=hit_gems)

    killed = new_hp <= 0
    rewards_info = ""
    if killed:
        top = await db.get_server_boss_top(bid, 50)
        base_g = int(boss["reward_gems"] or 8_000)
        hid = str(boss.get("huge_id") or "huge_cat")
        if hid not in PETS:
            hid = "huge_cat"
        huge_winners: List[str] = []
        for rank, row in enumerate(top, 1):
            puid = int(row["user_id"])
            mult = 1.8 if rank == 1 else (1.4 if rank == 2 else (1.15 if rank == 3 else 0.5))
            await db.add_currency(puid, diamonds=int(base_g * mult))
            await db.add_boost(puid, random.choice(list(BOOSTS_META.keys())), 1)
            ch = 0.01 if rank == 1 else (0.005 if rank <= 3 else 0.0015)
            if random.random() < ch:
                _, sn = await db.add_pet(puid, hid, "normal")
                huge_winners.append(f"{row.get('full_name') or puid} (#{sn:04d})")
                await db.log_player(puid, "huge", f"Выбил {PETS[hid]['name']} #{sn:04d} с Серверного Босса")
        rewards_info = f"Босс повержен. Награды получили {len(top)} игроков." + (f" Huge: {', '.join(huge_winners)}" if huge_winners else "")

    return True, (rewards_info if killed else f"Удар -{fmt_num(dmg)}{' (крит)' if is_crit else ''}, +{fmt_num(hit_gems)}💎"), {
        "dmg": dmg, "hp_left": new_hp, "killed": killed, "gems": hit_gems,
    }


async def claim_afk_farm(uid: int) -> Tuple[bool, str, Dict[str, Any]]:
    u = await db.get_user(uid)
    if not u or not u.get("afk_biome") or int(u.get("afk_started_at") or 0) <= 0:
        return False, "AFK-фарм не запущен.", {}
    now = int(time.time())
    elapsed = max(0, now - int(u["afk_started_at"]))
    if elapsed < 30:
        return False, f"Подождите хотя бы 30с (прошло {elapsed}с).", {}

    mins = min(float(config.AFK_MAX_MINUTES), elapsed / 60.0)
    b_id = str(u["afk_biome"])
    biome = BIOME_MAP.get(b_id, BIOME_MAP["town"])
    mid_tgt = biome["targets"][1]

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    ref_act = await db.get_ref_active_count(uid)
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets, ref_active=ref_act)
    team_pwr, _ = calc_team_power(all_pets, bon["dmg_mult"], power_cap=get_user_power_cap(u))

    cur_k = str(biome["cur"])
    cur_ico, cur_mult = _cur_ico_and_mult(cur_k, bon)
    eff = max(0.25, min(1.35, team_pwr / max(1, mid_tgt["hp"])))
    ticks = mins * 1.45 * bon["afk_mult"]

    rew = max(12, int(round(mid_tgt["rew"] * eff * ticks * cur_mult)))
    gems = max(2, int(round(mid_tgt["gems"] * eff * ticks * bon["gems_mult"])))

    await db.update_user(uid, afk_biome="", afk_started_at=0)
    await _add_world_currency(uid, cur_k, rew, gems)

    return True, f"AFK ({mins:.1f}м) собран", {
        "mins": mins, "biome": biome["name"], "rew": rew, "cur_ico": cur_ico, "gems": gems,
    }


# -------------------- ЯЙЦА (MAGIC EGGS + TECH WORLD) И ФОНОВЫЙ AUTO HATCH --------------------

async def hatch_egg(
    uid: int,
    egg_id: str,
    golden: bool = False,
    qty: int = 1,
    bypass_cd: bool = False,
) -> Tuple[bool, str, Dict[str, Any]]:
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден.", {}
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)

    now_m = time.monotonic()
    hatch_cd = float(bon["hatch_cd"])
    if not bypass_cd:
        left_cd = hatch_cd - (now_m - EGG_HATCH_TS.get(uid, 0.0))
        if left_cd > 0.05:
            return False, f"Перезарядка открытия: {left_cd:.1f}с", {}

    qty = max(1, min(bon["max_hatch"], int(qty)))
    if len(all_pets) >= bon["inv_cap"]:
        return False, f"Инвентарь полон ({len(all_pets)}/{bon['inv_cap']}).", {}

    egg = EGG_MAP.get(egg_id)
    if not egg:
        return False, "Яйцо не найдено.", {}
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    if egg["biome"] == "dominus":
        if int(u.get("dominus_gate") or 0) != 1:
            return False, "Сначала откройте Dominus Gate (100K 💎).", {}
    elif egg["biome"] not in unlocked:
        b_nm = BIOME_MAP.get(egg["biome"], {}).get("name", egg["biome"])
        return False, f"Сначала откройте {b_nm}.", {}

    unit_cost = max(1, int(round(egg["cost"] * (9 if golden else 1) * float(bon.get("egg_disc", 1.0)))))
    tot_cost = unit_cost * qty
    cur_k = str(egg["cur"])
    cur_ico = "⚙️" if cur_k == "tech_coins" else ("🌟" if cur_k == "fantasy_coins" else "💰")
    if int(u.get(cur_k) or 0) < tot_cost:
        return False, f"Нужно {fmt_num(tot_cost)} {cur_ico}.", {}

    if not bypass_cd:
        EGG_HATCH_TS[uid] = now_m

    if cur_k == "tech_coins":
        await db.add_currency(uid, tech_coins=-tot_cost)
    elif cur_k == "fantasy_coins":
        await db.add_currency(uid, fantasy_coins=-tot_cost)
    else:
        await db.add_currency(uid, coins=-tot_cost)

    auto_del = set(parse_json_list(u.get("auto_delete_json")))
    base_tier = "golden" if golden else "normal"
    magic_on = (not golden) and bool(bon["has_magic_eggs"])

    eff_drops = calc_egg_effective_chances(egg["drops"], bon["luck_mult"])
    pids = [x[0] for x in eff_drops]
    weights = [x[1] for x in eff_drops]

    results = []
    huge_hits = []
    del_cnt = 0

    ev_huge = get_active_huge_event()
    ev_applies = bool(ev_huge and (ev_huge['egg_id'] == 'any' or ev_huge['egg_id'] == egg_id))
    for _ in range(qty):
        picked_pid = random.choices(pids, weights=weights, k=1)[0]
        if ev_applies and ev_huge:
            _ev_tot = int(ev_huge['total'])
            _ev_ok = (_ev_tot <= 0) or (db.cfg_int('ev_huge_left') > 0)
            if _ev_ok and (random.random() * 100.0) < (float(ev_huge['chance']) * min(2.0, bon['luck_mult'])):
                picked_pid = str(ev_huge['huge_id'])
                if _ev_tot > 0:
                    await db.set_setting('ev_huge_left', max(0, db.cfg_int('ev_huge_left') - 1))
        rar = PETS[picked_pid]["rar"]
        tier = base_tier
        # ✨ Magic Eggs: шанс сразу получить Rainbow (1.5%) или Golden (8%) из обычного яйца
        if magic_on and rar not in ("huge", "exclusive"):
            mr = random.random()
            if mr < 0.015:
                tier = "rainbow"
            elif mr < 0.095:
                tier = "golden"

        should_del = (rar in auto_del) and (rar not in ("mythical", "exclusive", "huge")) and (tier == base_tier)
        if should_del:
            del_cnt += 1
            results.append({"pet_id": picked_pid, "tier": tier, "serial": 0, "deleted": True})
        else:
            if rar == "huge":
                init_ench = str(PETS[picked_pid].get("fixed_enchants") or "best_friend,str_5")
            elif rar == "mythical":
                init_ench = _roll_enchants_for_pet("mythical")
            elif egg["world"] in ("fantasy", "tech") and random.random() < 0.25:
                init_ench = _roll_enchants_for_pet(rar)
            else:
                init_ench = ""

            _, sn = await db.add_pet(uid, picked_pid, tier, is_shiny=0, enchant=init_ench)
            results.append({"pet_id": picked_pid, "tier": tier, "serial": sn, "deleted": False})
            if rar == "huge":
                huge_hits.append(f"{TIERS[tier]['ico']} {PETS[picked_pid]['name']} #{sn:04d}".strip())
                await db.log_player(uid, "huge", f"Вылупил {PETS[picked_pid]['name']} #{sn:04d} из {egg['name']}")
            elif rar == "mythical":
                await db.log_player(uid, "myth", f"Вылупил {tier} {PETS[picked_pid]['name']} из {egg['name']}")

    rar_hits = {PETS[item["pet_id"]]["rar"] for item in results if item.get("pet_id") in PETS}
    for rk, sk in (("rare", "hatch_rare"), ("epic", "hatch_epic"), ("legendary", "hatch_leg"), ("mythical", "hatch_myth")):
        if rk in rar_hits:
            await db.inc_stat_and_quest(uid, sk, 1)
    await db.inc_stat_and_quest(uid, "hatches", qty)
    return True, f"Открыто {egg['name']}{' (Golden)' if golden else ''} x{qty}", {
        "results": results, "huges": huge_hits, "deleted": del_cnt,
    }


def get_auto_hatch_info(uid: int) -> Optional[Dict[str, Any]]:
    st = AUTO_HATCH_TASKS.get(uid)
    if not st:
        return None
    task = st.get("task")
    if task is None or task.done():
        AUTO_HATCH_TASKS.pop(uid, None)
        return None
    return st


def stop_auto_hatch(uid: int) -> Tuple[bool, str]:
    st = AUTO_HATCH_TASKS.pop(uid, None)
    if not st:
        return False, "Автооткрытие не запущено."
    st["manual_stop"] = True
    task = st.get("task")
    if task is not None and not task.done():
        task.cancel()
    hatched = int(st.get("hatched", 0))
    egg_name = EGG_MAP.get(str(st.get("egg_id")), {}).get("name", "яйцо")
    return True, f"Автооткрытие остановлено ({egg_name}, открыто: {hatched})."


async def _auto_hatch_loop(uid: int, st: Dict[str, Any], bot: Any, chat_id: int) -> None:
    egg_id = str(st["egg_id"])
    golden = bool(st["golden"])
    qty = int(st["qty"])
    egg_name = EGG_MAP.get(egg_id, {}).get("name", egg_id)
    max_sec = float(config.AUTO_HATCH_MAX_MINUTES) * 60.0
    started = float(st["started_at"])
    stop_reason = ""
    kept_counts: Dict[str, int] = {}

    try:
        while True:
            if (time.monotonic() - started) >= max_sec:
                stop_reason = f"Достигнут лимит {int(max_sec // 60)} мин."
                break

            u = await db.get_user(uid)
            if not u or int(u.get("is_banned") or 0) == 1:
                stop_reason = "Сессия остановлена."
                break
            if db.cfg_int("maintenance") == 1 and not await db.is_admin(uid):
                stop_reason = "Техработы."
                break

            cd = float(config.EGG_HATCH_CD_SKIP if has_gp(u, "egg_skip") else config.EGG_HATCH_CD_NORMAL)
            st["cd"] = cd

            ok, msg, res = await hatch_egg(uid, egg_id, golden=golden, qty=qty, bypass_cd=True)
            if not ok:
                stop_reason = msg
                break

            st["hatched"] = int(st.get("hatched", 0)) + qty
            for item in res.get("results") or []:
                if item.get("deleted"):
                    st["deleted"] = int(st.get("deleted", 0)) + 1
                    continue
                pm = PETS.get(item["pet_id"], {"name": item["pet_id"]})
                lbl = f"{TIERS[item['tier']]['ico']}{pm['name']}".strip()
                kept_counts[lbl] = kept_counts.get(lbl, 0) + 1

            if res.get("huges"):
                st["huges"] = int(st.get("huges", 0)) + len(res["huges"])
                try:
                    await bot.send_message(
                        chat_id,
                        f"👑 <b>Auto Hatch — HUGE DROP:</b> {', '.join(res['huges'])}!",
                        parse_mode="HTML",
                    )
                except Exception:
                    pass

            await asyncio.sleep(cd)
    except asyncio.CancelledError:
        return
    except Exception:
        stop_reason = "Ошибка автооткрытия."
    finally:
        if AUTO_HATCH_TASKS.get(uid) is st:
            AUTO_HATCH_TASKS.pop(uid, None)
        if not st.get("manual_stop") and stop_reason:
            hatched = int(st.get("hatched", 0))
            deleted = int(st.get("deleted", 0))
            top_got = sorted(kept_counts.items(), key=lambda kv: kv[1], reverse=True)[:5]
            got_line = ("\nСохранено: " + ", ".join(f"{k} x{v}" for k, v in top_got)) if top_got else ""
            del_line = f" (удалено Auto-Delete: {deleted})" if deleted else ""
            try:
                await bot.send_message(
                    chat_id,
                    f"🤖 <b>Auto Hatch завершён</b> ({'Golden ' if golden else ''}{egg_name})\n"
                    f"Открыто: <b>{hatched}</b>{del_line}\n"
                    f"Причина: {stop_reason}{got_line}",
                    parse_mode="HTML",
                )
            except Exception:
                pass


async def start_auto_hatch(
    uid: int,
    egg_id: str,
    golden: bool,
    qty: int,
    bot: Any,
    chat_id: int,
) -> Tuple[bool, str]:
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден."
    if not has_gp(u, "auto_hatch"):
        return False, "Нужен геймпасс Auto Hatch."

    qty = 3 if int(qty) >= 3 else 1
    if qty == 3 and not has_gp(u, "triple_eggs"):
        return False, "Для Auto x3 нужен геймпасс Triple Eggs."

    egg = EGG_MAP.get(egg_id)
    if not egg:
        return False, "Яйцо не найдено."
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    if egg["biome"] == "dominus":
        if int(u.get("dominus_gate") or 0) != 1:
            return False, "Сначала откройте Dominus Gate (100K 💎)."
    elif egg["biome"] not in unlocked:
        b_nm = BIOME_MAP.get(egg["biome"], {}).get("name", egg["biome"])
        return False, f"Сначала откройте {b_nm}."

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    if len(all_pets) >= bon["inv_cap"]:
        return False, f"Инвентарь полон ({len(all_pets)}/{bon['inv_cap']})."

    unit_cost = max(1, int(round(egg["cost"] * (9 if golden else 1) * float(bon.get("egg_disc", 1.0)))))
    tot_cost = unit_cost * qty
    cur_k = str(egg["cur"])
    cur_ico = "⚙️" if cur_k == "tech_coins" else ("🌟" if cur_k == "fantasy_coins" else "💰")
    if int(u.get(cur_k) or 0) < tot_cost:
        return False, f"Нужно минимум {fmt_num(tot_cost)} {cur_ico}."

    old = AUTO_HATCH_TASKS.pop(uid, None)
    if old:
        old["manual_stop"] = True
        ot = old.get("task")
        if ot is not None and not ot.done():
            ot.cancel()

    cd = float(bon["hatch_cd"])
    st: Dict[str, Any] = {
        "egg_id": egg_id,
        "golden": bool(golden),
        "qty": qty,
        "cd": cd,
        "hatched": 0,
        "deleted": 0,
        "huges": 0,
        "started_at": time.monotonic(),
        "manual_stop": False,
        "task": None,
    }
    st["task"] = asyncio.create_task(_auto_hatch_loop(uid, st, bot, chat_id))
    AUTO_HATCH_TASKS[uid] = st
    return True, f"🤖 Auto Hatch запущен: {'Golden ' if golden else ''}{egg['name']} x{qty} (КД {cd:g}с)"


# -------------------- GOLDEN / RAINBOW / DARK MATTER / FUSING 2.0 / ENCHANT --------------------

async def run_tier_machine(uid: int, pet_id: str, from_tier: str, count: int) -> Tuple[bool, str]:
    meta = PETS.get(pet_id)
    if not meta or meta["rar"] in ("exclusive", "huge"):
        return False, "Exclusive и Huge питомцев нельзя улучшать в машинах."

    count = max(1, min(6, int(count)))
    to_tier = "golden" if from_tier == "normal" else "rainbow"
    u = await db.get_user(uid)
    if to_tier == "rainbow" and not has_gp(u, "teleport"):
        if "mine" not in set(parse_json_list((u or {}).get("unlocked_biomes_json"))):
            return False, "Rainbow Machine в Mine. Откройте Mine или купите Teleport."

    all_pets = await db.get_pets(uid)
    cands = [
        p for p in all_pets
        if p["pet_id"] == pet_id
        and p["tier"] == from_tier
        and int(p["is_locked"]) == 0
        and int(p["equipped"]) == 0
        and not p.get("plaza_lot_id")
        and int(p.get("in_bank") or 0) == 0
    ]
    if len(cands) < count:
        return False, f"Нужно {count} свободных копий (есть {len(cands)})."

    gem_cost = GOLDEN_MACHINE_COSTS[count] if from_tier == "normal" else RAINBOW_MACHINE_COSTS[count]
    if int(u["diamonds"]) < gem_cost:
        return False, f"Нужно {fmt_num(gem_cost)} 💎."

    chosen_ids = [int(p["id"]) for p in cands[:count]]
    await db.add_currency(uid, diamonds=-gem_cost)
    await db.delete_pets(uid, chosen_ids)

    chance = MACHINE_ODDS[count]
    if (random.random() * 100.0) < chance:
        init_e = _roll_enchants_for_pet("mythical") if meta["rar"] == "mythical" else ""
        await db.add_pet(uid, pet_id, to_tier, is_shiny=0, enchant=init_e)
        await db.inc_stat_and_quest(uid, "goldens" if to_tier == "golden" else "rainbows", 1)
        if to_tier == "rainbow":
            await db.inc_stat_and_quest(uid, "goldens", 1)
        if count == 1:
            if to_tier == "golden":
                await db.inc_stat_and_quest(uid, "gold_13", 1)
                if meta["rar"] == "legendary":
                    await db.inc_stat_and_quest(uid, "gold_leg_13", 1)
            elif to_tier == "rainbow" and meta["rar"] == "legendary":
                await db.inc_stat_and_quest(uid, "rb_leg_13", 1)
        if meta["rar"] in ("legendary", "mythical"):
            await db.log_player(uid, "machine", f"Скрафтил {to_tier} {meta['name']} ({chance}%)")
        return True, f"Успех ({chance}%): получен {TIERS[to_tier]['name']} {meta['name']}"

    await db.inc_stat_and_quest(uid, "machine_fails", 1)
    return False, f"Неудача ({chance}%), {count} копий сгорели."


async def start_dark_matter_job(uid: int, pet_id: str, count: int) -> Tuple[bool, str]:
    """Загружает 1-6 Rainbow копий в 🟣 Dark Matter Machine (в Dark Tech или с Teleport)."""
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден."
    if not has_gp(u, "teleport") and "dark_tech" not in set(parse_json_list(u.get("unlocked_biomes_json"))):
        return False, "🔒 Dark Matter Machine находится в 🟣 Dark Tech (откройте локацию или купите Teleport)."
    return await db.start_dm_job(uid, pet_id, count, is_vip=has_gp(u, "vip"))


async def claim_dark_matter_job(uid: int, job_id: int) -> Tuple[bool, str]:
    """Забирает готового 🟣 Dark Matter питомца со свежими энчантами (как в каноне PSX!)."""
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден."
    jobs = await db.list_dm_jobs(uid)
    job = next((j for j in jobs if int(j["id"]) == int(job_id)), None)
    if not job:
        return False, "Слот не найден."
    meta = PETS.get(str(job["pet_id"]), {"rar": "basic"})
    fresh_ench = _roll_enchants_for_pet(meta["rar"])
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    ok, msg = await db.claim_dm_job(uid, job_id, fresh_enchant=fresh_ench, inv_cap=bon["inv_cap"])
    if ok:
        await sync_team_power_cache(uid)
    return ok, msg


def _get_unlocked_fusing_pool(u: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    dom_on = int(u.get("dominus_gate") or 0) == 1
    fant_on = int(u.get("fantasy_unlocked") or 0) == 1
    tech_on = int(u.get("tech_unlocked") or 0) == 1

    allowed_pids = set()
    for egg in EGGS:
        if egg["world"] == "fantasy" and not fant_on:
            continue
        if egg["world"] == "tech" and not tech_on:
            continue
        if egg["biome"] == "dominus":
            if not dom_on:
                continue
        elif egg["biome"] not in unlocked:
            continue
        for pid, _ in egg["drops"]:
            m = PETS.get(pid)
            if m and m["rar"] not in ("mythical", "exclusive", "huge"):
                allowed_pids.add(pid)

    if not allowed_pids:
        allowed_pids.update(("cat", "dog", "bunny"))
    return [(pid, PETS[pid]) for pid in allowed_pids]


def _pet_world_kind(pet_id: str) -> str:
    worlds = {w for w, _ in _PET_EGG_BIOMES.get(pet_id, [])}
    if "tech" in worlds:
        return "tech"
    if "fantasy" in worlds:
        return "fantasy"
    return "spawn"


def get_fusing_cost_for_pets(pets_list: List[Dict[str, Any]]) -> int:
    kinds = {_pet_world_kind(str(p.get("pet_id") or "")) for p in pets_list}
    if "tech" in kinds:
        return FUSING_COST_TECH
    if "fantasy" in kinds:
        return FUSING_COST_FANTASY
    return FUSING_COST_SPAWN


async def pick_quick_fuse_ids(uid: int, mode: str = "same6") -> List[int]:
    all_pets = await db.get_pets(uid)
    eligible = [
        p for p in all_pets
        if int(p["equipped"]) == 0
        and int(p["is_locked"]) == 0
        and not p.get("plaza_lot_id")
        and int(p.get("in_bank") or 0) == 0
        and str(p.get("tier") or "normal") != "dark_matter"
        and PETS.get(p["pet_id"], {}).get("rar") not in ("mythical", "exclusive", "huge")
    ]
    if len(eligible) < 3:
        return []

    def _base_pw(p: Dict[str, Any]) -> float:
        return float(PETS[p["pet_id"]]["power"]) * TIERS.get(p["tier"], TIERS["normal"])["mult"]

    if mode == "same6":
        grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        for p in eligible:
            grouped.setdefault((str(p["pet_id"]), str(p["tier"])), []).append(p)
        cands = [lst for lst in grouped.values() if len(lst) >= 6]
        if not cands:
            return []
        cands.sort(key=lambda lst: _base_pw(lst[0]))
        return [int(p["id"]) for p in cands[0][:6]]

    trash = [p for p in eligible if PETS[p["pet_id"]]["rar"] in ("basic", "rare")]
    src = trash if len(trash) >= 3 else eligible
    src.sort(key=_base_pw)
    return [int(p["id"]) for p in src[:12]]


async def run_fusing_machine_v2(uid: int, pet_inst_ids: List[int]) -> Tuple[bool, str]:
    """Fusing Machine 2.0 (без предпросмотра, подкрученный коэффициент 0.42..0.28, запрет Dark Matter)."""
    now_m = time.monotonic()
    cd_left = config.FUSE_CD_SEC - (now_m - FUSE_CLICK_TS.get(uid, 0.0))
    if cd_left > 0.05:
        return False, f"Перезарядка Fusing Machine: {cd_left:.1f}с"

    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден."
    if not has_gp(u, "teleport") and "beach" not in set(parse_json_list(u.get("unlocked_biomes_json"))):
        return False, "Fusing Machine в Beach. Откройте Beach или купите Teleport."

    clean_ids = list(dict.fromkeys(int(x) for x in pet_inst_ids if int(x) > 0))
    n = len(clean_ids)
    if n < 3 or n > 12:
        return False, "В корзину Fusing нужно положить от 3 до 12 питомцев."

    all_pets = await db.get_pets(uid)
    by_id = {int(p["id"]): p for p in all_pets}
    sacrificed: List[Dict[str, Any]] = []
    for iid in clean_ids:
        p = by_id.get(iid)
        if not p:
            return False, "Один из выбранных питомцев больше не найден."
        if int(p["equipped"]) == 1 or int(p["is_locked"]) == 1 or p.get("plaza_lot_id") or int(p.get("in_bank") or 0) == 1:
            return False, "Один из питомцев надет, под замком, в Банке или на Плазе."
        if str(p.get("tier") or "normal") == "dark_matter":
            return False, "Dark Matter питомцев нельзя класть в Fusing Machine."
        meta = PETS.get(p["pet_id"])
        if not meta or meta["rar"] in ("mythical", "exclusive", "huge"):
            return False, "Mythical, Exclusive и Huge нельзя класть в Fusing Machine."
        sacrificed.append(p)

    gem_cost = get_fusing_cost_for_pets(sacrificed)
    if int(u["diamonds"]) < gem_cost:
        return False, f"Нужно {fmt_num(gem_cost)} 💎."

    # Подкрученный закон сжатия силы v1.2 (0.42..0.28)
    p_in = sum(
        float(PETS[p["pet_id"]]["power"]) * TIERS.get(p["tier"], TIERS["normal"])["mult"]
        for p in sacrificed
    )
    k_n = 0.42 - ((n - 3) / 9.0) * 0.14
    rand_f = random.uniform(0.90, 1.10)
    overcharge = random.random() < 0.04
    p_out = p_in * k_n * rand_f * (1.12 if overcharge else 1.0)

    hi_tier_cnt = sum(1 for p in sacrificed if p["tier"] in ("golden", "rainbow"))
    if hi_tier_cnt == n:
        res_tier = "rainbow" if (n >= 6 and random.random() < 0.08) else "golden"
    elif n >= 6:
        g_ch = 0.22 if n >= 10 else 0.16
        res_tier = "golden" if random.random() < g_ch else "normal"
    else:
        res_tier = "normal"

    pool = _get_unlocked_fusing_pool(u)
    t_m = TIERS[res_tier]["mult"]
    target_base = max(2.0, p_out / t_m)
    pool_sorted = sorted(pool, key=lambda kv: abs(float(kv[1]["power"]) - target_base))
    top_cands = pool_sorted[: min(3, len(pool_sorted))]
    cand_weights = [0.65, 0.25, 0.10][: len(top_cands)]
    best_pid, m = random.choices(top_cands, weights=cand_weights, k=1)[0]

    init_ench = ""
    if overcharge and int(u.get("fantasy_unlocked") or 0) == 1:
        init_ench = _roll_enchants_for_pet(m["rar"])

    FUSE_CLICK_TS[uid] = now_m
    await db.add_currency(uid, diamonds=-gem_cost)
    await db.delete_pets(uid, clean_ids)
    await db.add_pet(uid, best_pid, res_tier, is_shiny=0, enchant=init_ench)

    await db.inc_stat_and_quest(uid, "fuses", 1)
    if m["rar"] == "legendary":
        await db.inc_stat_and_quest(uid, "fuse_leg", 1)
    await db.log_player(uid, "fuse", f"Слил {n}п ({fmt_num(gem_cost)}💎) -> {res_tier} {m['name']}{' [Overcharge]' if overcharge else ''}")

    t_ico = TIERS[res_tier]["ico"]
    oc_tag = " ⚡ Overcharge!" if overcharge else ""
    res_pw = int(round(m["power"] * t_m))
    return True, f"🧬 Fusing ({n} петов) -> {t_ico} {m['name']} ({fmt_num(res_pw)}){oc_tag}".strip()


async def run_fusing_machine(uid: int, count: int = 3) -> Tuple[bool, str]:
    count = max(3, min(12, int(count)))
    all_pets = await db.get_pets(uid)
    eligible = [
        p for p in all_pets
        if int(p["equipped"]) == 0
        and int(p["is_locked"]) == 0
        and not p.get("plaza_lot_id")
        and int(p.get("in_bank") or 0) == 0
        and str(p.get("tier") or "normal") != "dark_matter"
        and PETS.get(p["pet_id"], {}).get("rar") not in ("mythical", "exclusive", "huge")
    ]
    if len(eligible) < count:
        return False, f"Нужно минимум {count} свободных петов (есть {len(eligible)})."
    eligible.sort(key=lambda p: float(PETS[p["pet_id"]]["power"]) * TIERS.get(p["tier"], TIERS["normal"])["mult"])
    return await run_fusing_machine_v2(uid, [int(p["id"]) for p in eligible[:count]])


async def roll_pet_enchant(uid: int, inst_id: int) -> Tuple[bool, str]:
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден."
    if int(u.get("fantasy_unlocked") or 0) != 1 and not has_gp(u, "teleport"):
        return False, "Enchanting Circle в Fantasy World (или нужен Teleport)."
    pet = await db.get_pet(uid, inst_id)
    if not pet:
        return False, "Питомец не найден."
    if pet.get("plaza_lot_id") or int(pet.get("in_bank") or 0) == 1:
        return False, "Сначала верните питомца в Инвентарь."
    meta = PETS.get(pet["pet_id"])
    if not meta or meta["rar"] in ("mythical", "exclusive", "huge"):
        return False, "Mythical, Exclusive и Huge нельзя переэнчантить."

    cost = max(1000, db.cfg_int("enchant_cost_gems"))
    if int(u["diamonds"]) < cost:
        return False, f"Нужно {fmt_num(cost)} 💎."

    new_ench = _roll_enchants_for_pet(meta["rar"])
    await db.add_currency(uid, diamonds=-cost)
    await db.set_pet_enchant(uid, inst_id, new_ench)
    await db.inc_stat_and_quest(uid, "enchants", 1)
    if any(ENCHANTS[k].get("unique") for k in parse_pet_enchants(new_ench)):
        await db.inc_stat_and_quest(uid, "ench_unique", 1)
    await sync_team_power_cache(uid)

    names = [f"{ENCHANTS[k]['ico']} {ENCHANTS[k]['name']}" for k in parse_pet_enchants(new_ench)]
    return True, f"Выпали чары ({fmt_num(cost)}💎): {', '.join(names)}"


# -------------------- 🧭 СТАРТОВАЯ ЦЕПОЧКА НОВИЧКА (УДЕРЖАНИЕ) --------------------

def get_starter_step_status(u: Dict[str, Any], all_pets: Optional[List[Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    """Возвращает текущий шаг стартовой цепочки новичка (или None, если пройдены все 5 шагов)."""
    step_idx = int(u.get("starter_step") or 0)
    if step_idx >= len(STARTER_STEPS):
        return None
    spec = STARTER_STEPS[step_idx]
    have = get_ach_progress_val(u, spec["stat"], all_pets)
    tgt = int(spec["target"])
    return {
        "idx": step_idx,
        "total": len(STARTER_STEPS),
        "title": spec["title"],
        "have": min(have, tgt),
        "target": tgt,
        "ready": have >= tgt,
        "coins": int(spec["coins"]),
        "gems": int(spec["gems"]),
    }


async def claim_starter_step(uid: int) -> Tuple[bool, str]:
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден."
    all_pets = await db.get_pets(uid)
    st = get_starter_step_status(u, all_pets)
    if not st:
        return False, "Стартовая цепочка уже завершена!"
    if not st["ready"]:
        return False, f"Шаг ещё не выполнен ({st['have']}/{st['target']})."

    nxt = int(st["idx"]) + 1
    await db.update_user(uid, starter_step=nxt)
    await db.add_currency(uid, coins=st["coins"], diamonds=st["gems"], earned=st["coins"])
    done_tag = " 🎉 Стартовый путь завершён!" if nxt >= len(STARTER_STEPS) else ""
    return True, f"🧭 Шаг {nxt}/{len(STARTER_STEPS)}: +{fmt_num(st['coins'])}💰 +{fmt_num(st['gems'])}💎{done_tag}"


# -------------------- КВЕСТЫ И 57 ДОСТИЖЕНИЙ --------------------

async def claim_daily_quest(uid: int, q_key: str) -> Tuple[bool, str]:
    spec = next((q for q in DAILY_QUESTS if q[0] == q_key), None)
    if not spec:
        return False, "Квест не найден."
    _, sk, tgt, title, rew_g, rew_b = spec
    qst = await db.get_daily_quests_state(uid)
    val, claimed = qst.get(sk, (0, False))
    if claimed:
        return False, "Квест уже сдан."
    if val < tgt:
        return False, f"Не выполнено ({val}/{tgt})."
    await db.mark_daily_quest_claimed(uid, sk)
    await db.add_currency(uid, diamonds=rew_g)
    got_b: List[str] = []
    for _ in range(rew_b):
        bk = random.choice(list(BOOSTS_META.keys()))
        await db.add_boost(uid, bk, 1)
        got_b.append(BOOSTS_META[bk]["name"])
    b_txt = f", буст: {', '.join(got_b)}" if got_b else ""
    return True, f"Квест «{title}» сдан: +{fmt_num(rew_g)}💎{b_txt}"


def get_ach_progress_val(u: Dict[str, Any], stat_key: str, all_pets: Optional[List[Dict[str, Any]]] = None) -> int:
    stats = parse_json_dict(u.get("stats_json"))
    if stat_key == "upgrades_bought":
        return sum(parse_json_dict(u.get("upgrades_json")).values())
    if stat_key == "spawn_biomes":
        unl = set(parse_json_list(u.get("unlocked_biomes_json")))
        return sum(1 for b in SPAWN_ORDER if b in unl)
    if stat_key == "fantasy_biomes":
        unl = set(parse_json_list(u.get("unlocked_biomes_json")))
        return sum(1 for b in FANTASY_ORDER if b in unl)
    if stat_key == "tech_biomes":
        unl = set(parse_json_list(u.get("unlocked_biomes_json")))
        return sum(1 for b in TECH_ORDER if b in unl)
    if stat_key == "dominus_gate":
        return 1 if int(u.get("dominus_gate") or 0) == 1 else 0
    if stat_key == "heaven_gate":
        return 1 if int(u.get("heaven_gate") or 0) == 1 else 0
    if stat_key == "fantasy":
        return 1 if int(u.get("fantasy_unlocked") or 0) == 1 else 0
    if stat_key == "tech":
        return 1 if int(u.get("tech_unlocked") or 0) == 1 else 0
    if stat_key == "huges":
        cur_h = sum(1 for p in (all_pets or []) if str(p.get("pet_id", "")).startswith("huge_"))
        return max(int(stats.get("huges", 0)), cur_h)
    return int(stats.get(stat_key, 0))


async def claim_achievement(uid: int, ach_key: str) -> Tuple[bool, str]:
    ach = ACH_MAP.get(ach_key)
    if not ach:
        return False, "Достижение не найдено."
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден."
    done = parse_json_list(u.get("achievements_json"))
    if ach_key in done:
        return False, "Уже получено."

    all_pets = await db.get_pets(uid)
    have = get_ach_progress_val(u, ach["stat"], all_pets)
    tgt = int(ach["target"])
    if have < tgt:
        return False, f"Прогресс: {have}/{tgt}."

    done.append(ach_key)
    await db.update_user(uid, achievements_json=json.dumps(done))

    rew = ach.get("rew") or {}
    c_add = int(rew.get("coins", 0))
    fc_add = int(rew.get("fcoins", 0))
    tc_add = int(rew.get("tcoins", 0))
    g_add = int(rew.get("gems", 0))
    if c_add or fc_add or tc_add or g_add:
        await db.add_currency(uid, coins=c_add, fantasy_coins=fc_add, tech_coins=tc_add, diamonds=g_add)
    if rew.get("boost"):
        bk, bq = rew["boost"]
        await db.add_boost(uid, bk, int(bq))
    if rew.get("pet") and rew["pet"] in PETS:
        await db.add_pet(uid, rew["pet"], "normal", enchant="charm")
    if rew.get("equip_slots") or rew.get("pet"):
        await sync_team_power_cache(uid)

    return True, f"Достижение «{ach['name']}»: {fmt_ach_reward(ach)}"


async def claim_all_achievements(uid: int, cat: Optional[str] = None) -> Tuple[int, str]:
    u = await db.get_user(uid)
    if not u:
        return 0, "Игрок не найден."
    done = set(parse_json_list(u.get("achievements_json")))
    all_pets = await db.get_pets(uid)

    to_claim: List[str] = []
    for ach in ACHIEVEMENTS:
        if cat and ach["cat"] != cat:
            continue
        if ach["id"] in done:
            continue
        if get_ach_progress_val(u, ach["stat"], all_pets) >= int(ach["target"]):
            to_claim.append(ach["id"])

    if not to_claim:
        return 0, "Нет готовых достижений для сбора."

    claimed_cnt = 0
    tot_c = tot_fc = tot_tc = tot_g = tot_inv = tot_eq = tot_b = 0
    got_pets: List[str] = []
    for ak in to_claim:
        ok, _ = await claim_achievement(uid, ak)
        if not ok:
            continue
        claimed_cnt += 1
        rew = ACH_MAP[ak].get("rew") or {}
        tot_c += int(rew.get("coins", 0))
        tot_fc += int(rew.get("fcoins", 0))
        tot_tc += int(rew.get("tcoins", 0))
        tot_g += int(rew.get("gems", 0))
        tot_inv += int(rew.get("inv_slots", 0))
        tot_eq += int(rew.get("equip_slots", 0))
        if rew.get("boost"):
            tot_b += int(rew["boost"][1])
        if rew.get("pet") and rew["pet"] in PETS:
            got_pets.append(PETS[rew["pet"]]["name"])

    parts: List[str] = []
    if tot_c:
        parts.append(f"+{fmt_num(tot_c)}💰")
    if tot_fc:
        parts.append(f"+{fmt_num(tot_fc)}🌟")
    if tot_tc:
        parts.append(f"+{fmt_num(tot_tc)}⚙️")
    if tot_g:
        parts.append(f"+{fmt_num(tot_g)}💎")
    if tot_inv:
        parts.append(f"+{tot_inv}🎒")
    if tot_eq:
        parts.append(f"+{tot_eq}🐾")
    if tot_b:
        parts.append(f"+{tot_b}🧪")
    if got_pets:
        parts.append(", ".join(got_pets))
    return claimed_cnt, f"Собрано достижений ({claimed_cnt}): " + (" ".join(parts) if parts else "готово")
