"""Игровой движок PSX Bot v2.1."""

from __future__ import annotations

import json
import random
import time
from typing import Any, Dict, List, Optional, Tuple

import aiosqlite

import config
from data_world import (
    ACHIEVEMENTS,
    BIOME_MAP,
    BOOSTS_META,
    DAILY_QUESTS,
    EGG_MAP,
    ENCHANTS,
    MACHINE_ODDS,
    PETS,
    RARITIES,
    TIERS,
    fmt_num,
)
from database import db

LAST_ACTIVE_TS: Dict[int, float] = {}
FARM_CLICK_TS: Dict[int, float] = {}
FARM_VOLLEY_TS: Dict[int, float] = {}
SAFE_CLICK_TS: Dict[int, float] = {}
GOLDEN_SURPRISE_READY: Dict[int, str] = {}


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


def get_server_boosts() -> Dict[str, Any]:
    now = int(time.time())
    lu = db.cfg_int("srv_luck_until")
    cu = db.cfg_int("srv_coins_until")
    gu = db.cfg_int("srv_gems_until")
    su = db.cfg_int("srv_shiny_until")
    return {
        "luck":       max(1.0, db.cfg_float("srv_luck_mult")) if lu > now else 1.0,
        "luck_left":  max(0, lu - now),
        "coins":      max(1.0, db.cfg_float("srv_coins_mult")) if cu > now else 1.0,
        "coins_left": max(0, cu - now),
        "gems":       max(1.0, db.cfg_float("srv_gems_mult")) if gu > now else 1.0,
        "gems_left":  max(0, gu - now),
        "shiny":      max(1.0, db.cfg_float("srv_shiny_mult")) if su > now else 1.0,
        "shiny_left": max(0, su - now),
    }


def get_equipped_enchant_totals(all_pets: List[Dict[str, Any]]) -> Dict[str, Any]:
    coins_pct = 0.0
    fcoins_pct = 0.0
    gems_pct = 0.0
    chest_pct = 0.0
    team_pct = 0.0
    glitter_cnt = 0

    for p in all_pets:
        if int(p.get("equipped") or 0) != 1:
            continue
        ek = str(p.get("enchant") or "")
        em = ENCHANTS.get(ek)
        if not em:
            continue
        coins_pct += float(em.get("coins_pct", 0))
        fcoins_pct += float(em.get("fcoins_pct", 0))
        gems_pct += float(em.get("gems_pct", 0))
        chest_pct += float(em.get("chest_pct", 0))
        team_pct += float(em.get("team_pct", 0))
        if em.get("glitter"):
            glitter_cnt += 1

    return {
        "coins_mult":  1.0 + min(2.0, coins_pct / 100.0),
        "fcoins_mult": 1.0 + min(2.0, fcoins_pct / 100.0),
        "gems_mult":   1.0 + min(1.8, gems_pct / 100.0),
        "chest_mult":  1.0 + min(2.5, chest_pct / 100.0),
        "team_mult":   1.0 + min(1.2, team_pct / 100.0),
        "glitter_cnt": min(4, glitter_cnt),
    }


def get_player_bonuses(
    u: Dict[str, Any],
    boosts_map: Dict[str, Dict[str, int]],
    col_cnt: int,
    all_pets: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    now = int(time.time())
    up = parse_json_dict(u.get("upgrades_json"))
    gps = set(parse_json_list(u.get("gamepasses_json")))
    srv = get_server_boosts()
    ench = get_equipped_enchant_totals(all_pets or [])

    eq_slots = 4 + up.get("equip_slots", 0) + (1 if col_cnt >= 15 else 0)
    if "equip_8" in gps:
        eq_slots += 4
    if "equip_15" in gps:
        eq_slots += 7

    inv_cap = 50 + up.get("inv_space", 0) * 50 + (50 if col_cnt >= 35 else 0)
    if "pet_storage" in gps:
        inv_cap += 100
    if "super_storage" in gps:
        inv_cap += 500

    dmg_mult = (1.0 + up.get("pet_dmg", 0) * 0.10) * (1.10 if "hoverboard" in gps else 1.0) * ench["team_mult"]
    luck_mult = (1.0 + up.get("egg_luck", 0) * 0.12) * (1.20 if col_cnt >= 65 else 1.0) * (1.75 if "lucky" in gps else 1.0) * srv["luck"]
    gems_mult = (1.0 + up.get("more_gems", 0) * 0.15) * (1.20 if "vip" in gps else 1.0) * ench["gems_mult"] * srv["gems"]
    coins_mult = 1.0 * ench["coins_mult"] * srv["coins"]
    fcoins_mult = 1.0 * ench["fcoins_mult"] * srv["coins"]
    crit_chance = 0.06 + up.get("crit_chance", 0) * 0.04
    afk_mult = 1.30 if "hoverboard" in gps else 1.0

    max_hatch = 1
    if "triple_eggs" in gps:
        max_hatch = 8 if "egg_skip" in gps else 3
    if "auto_hatch" in gps:
        max_hatch = max(max_hatch, 25)

    active_b: List[str] = []
    if boosts_map.get("triple_coins", {}).get("active_until", 0) > now:
        coins_mult *= 2.5
        fcoins_mult *= 2.5
        active_b.append("Coins x2.5")
    if boosts_map.get("triple_damage", {}).get("active_until", 0) > now:
        dmg_mult *= 2.5
        active_b.append("Урон x2.5")
    if boosts_map.get("super_lucky", {}).get("active_until", 0) > now:
        luck_mult *= 1.75
        active_b.append("Удача x1.75")
    if boosts_map.get("ultra_lucky", {}).get("active_until", 0) > now:
        luck_mult *= 2.5
        active_b.append("Ультра x2.5")

    return {
        "equip_slots": eq_slots,
        "inv_cap": inv_cap,
        "dmg_mult": dmg_mult,
        "luck_mult": luck_mult,
        "gems_mult": gems_mult,
        "coins_mult": coins_mult,
        "fcoins_mult": fcoins_mult,
        "chest_mult": ench["chest_mult"],
        "glitter_cnt": ench["glitter_cnt"],
        "crit_chance": min(0.45, crit_chance),
        "afk_mult": afk_mult,
        "max_hatch": max_hatch,
        "has_teleport": "teleport" in gps,
        "has_vip": "vip" in gps,
        "has_auto_hatch": "auto_hatch" in gps,
        "has_triple": "triple_eggs" in gps,
        "has_skip": "egg_skip" in gps,
        "active_boosts": active_b,
        "upgrades": up,
        "gamepasses": gps,
    }


def calc_best_regular_power(all_pets: List[Dict[str, Any]]) -> int:
    best = 2
    for p in all_pets:
        meta = PETS.get(p["pet_id"])
        if not meta or meta["rar"] in ("huge", "exclusive"):
            continue
        t_m = TIERS.get(p["tier"], TIERS["normal"])["mult"]
        sh_m = 1.25 if int(p.get("is_shiny") or 0) else 1.0
        ek = str(p.get("enchant") or "")
        e_dmg = 1.0 + float((ENCHANTS.get(ek) or {}).get("dmg_pct", 0)) / 100.0
        pw = int(round(meta["power"] * t_m * sh_m * e_dmg))
        if pw > best:
            best = pw
    return best


def calc_pet_power(p: Dict[str, Any], best_reg_power: int) -> int:
    meta = PETS.get(p["pet_id"])
    if not meta:
        return 1
    t_m = TIERS.get(p["tier"], TIERS["normal"])["mult"]
    sh_m = 1.25 if int(p.get("is_shiny") or 0) else 1.0
    ek = str(p.get("enchant") or "")
    e_dmg = 1.0 + float((ENCHANTS.get(ek) or {}).get("dmg_pct", 0)) / 100.0

    if meta["rar"] in ("huge", "exclusive"):
        bf = float(meta.get("bf_mult", 1.08))
        tier_extra = 1.15 if p["tier"] == "rainbow" else (1.07 if p["tier"] == "golden" else 1.0)
        return max(10, int(round(best_reg_power * bf * tier_extra * (1.12 if sh_m > 1.0 else 1.0) * e_dmg)))
    return max(1, int(round(meta["power"] * t_m * sh_m * e_dmg)))


def calc_team_power(all_pets: List[Dict[str, Any]], dmg_mult: float = 1.0) -> Tuple[int, int]:
    best_reg = calc_best_regular_power(all_pets)
    eq = [p for p in all_pets if int(p.get("equipped") or 0) == 1]
    raw = sum(calc_pet_power(p, best_reg) for p in eq)
    return max(1, int(round(raw * dmg_mult))), best_reg


async def sync_team_power_cache(uid: int) -> int:
    u = await db.get_user(uid)
    if not u:
        return 1
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])
    await db.update_user(uid, team_power_cached=pwr)
    return pwr


def fmt_pet_name(p: Dict[str, Any]) -> str:
    meta = PETS.get(p["pet_id"], {"name": p["pet_id"], "ico": "🐾", "rar": "basic"})
    t_ico = TIERS.get(p["tier"], TIERS["normal"])["ico"]
    r_ico = RARITIES.get(meta["rar"], RARITIES["basic"])["ico"]
    sh = " ✨" if int(p.get("is_shiny") or 0) else ""
    sn = f" #{int(p['serial_num']):04d}" if int(p.get("serial_num") or 0) > 0 else ""
    lck = " 🔒" if int(p.get("is_locked") or 0) else ""
    ek = str(p.get("enchant") or "")
    e_tag = f" [{ENCHANTS[ek]['ico']}]" if ek in ENCHANTS else ""
    return f"{r_ico}{t_ico} {meta['name']}{sh}{sn}{e_tag}{lck}"


async def equip_best_team(uid: int) -> Tuple[int, int]:
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    best_reg = calc_best_regular_power(all_pets)
    ranked = sorted(all_pets, key=lambda p: calc_pet_power(p, best_reg), reverse=True)
    chosen = [int(p["id"]) for p in ranked[: bon["equip_slots"]]]
    await db.set_equipped_ids(uid, chosen)
    pwr = await sync_team_power_cache(uid)
    return len(chosen), pwr


# -------------------- ФАРМ (С КД 10 СЕК НА СЕЙФЫ) --------------------

async def hit_biome_target(uid: int, biome_id: str, target_idx: int, hits: int = 1) -> Tuple[bool, str, Dict[str, Any]]:
    now_m = time.monotonic()
    hits = 5 if hits >= 5 else 1

    # Отдельный КД 10 секунд на сейфы (индекс 2)
    if target_idx == 2:
        safe_left = config.SAFE_CLICK_CD_SEC - (now_m - SAFE_CLICK_TS.get(uid, 0.0))
        if safe_left > 0:
            return False, f"Сейф на перезарядке: {safe_left:.1f}с", {}

    if hits == 5:
        cd = 3.5
        if (now_m - FARM_VOLLEY_TS.get(uid, 0.0)) < cd:
            left = cd - (now_m - FARM_VOLLEY_TS.get(uid, 0.0))
            return False, f"Залп ×5 перезаряжается: {left:.1f}с", {}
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

    # Фиксируем таймеры только после валидации
    if target_idx == 2:
        SAFE_CLICK_TS[uid] = now_m
    if hits == 5:
        FARM_VOLLEY_TS[uid] = now_m
    else:
        FARM_CLICK_TS[uid] = now_m

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    team_pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])

    hp_map = parse_json_dict(u.get("target_hp_json"))
    hp_key = f"{biome_id}:{target_idx}"
    max_hp = int(tgt["hp"])
    cur_hp = int(hp_map.get(hp_key, max_hp))
    if cur_hp <= 0 or cur_hp > max_hp:
        cur_hp = max_hp

    cur_mult = bon["fcoins_mult"] if biome["cur"] == "fantasy_coins" else bon["coins_mult"]
    cur_ico = "🌟" if biome["cur"] == "fantasy_coins" else "💰"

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
        dmg = max(1, int(round(team_pwr * (1.8 if is_crit else 1.0) * random.uniform(0.92, 1.08))))
        tot_dmg += dmg

        if bon["glitter_cnt"] > 0 and random.random() < (0.08 * bon["glitter_cnt"]):
            gl_g = max(1, int(round(tgt["gems"] * 0.25 * bon["gems_mult"])))
            tot_gems += gl_g

        if dmg >= cur_hp:
            breaks += 1
            tot_cur += max(2, int(round(tgt["rew"] * cur_mult * random.uniform(0.93, 1.07))))
            tot_gems += max(1, int(round(tgt["gems"] * bon["gems_mult"] * random.uniform(0.88, 1.10))))
            cur_hp = max_hp

            if target_idx == 2 and random.random() < 0.08:
                bk = random.choice(list(BOOSTS_META.keys()))
                await db.add_boost(uid, bk, 1)
                extra.append(f"Выпал буст: {BOOSTS_META[bk]['name']}")

            if biome_id == "mine" and target_idx == 2 and random.random() < (0.00008 * min(2.0, bon["luck_mult"])):
                _, sn = await db.add_pet(uid, "huge_crystal_dog", "normal", is_shiny=1 if random.random() < 0.03 else 0)
                extra.append(f"Выпал Huge Crystal Dog #{sn:04d}")

            if uid not in GOLDEN_SURPRISE_READY and random.random() < 0.05:
                GOLDEN_SURPRISE_READY[uid] = biome_id
                extra.append("Появился Золотой сундук (x3 лут)")
        else:
            cur_hp -= dmg
            frac = min(0.4, dmg / max(1, max_hp))
            tot_cur += max(1, int(round(tgt["rew"] * frac * 0.12 * cur_mult)))

    hp_map[hp_key] = cur_hp
    await db.update_user(uid, target_hp_json=json.dumps(hp_map), team_power_cached=team_pwr)

    if biome["cur"] == "fantasy_coins":
        await db.add_currency(uid, fantasy_coins=tot_cur, diamonds=tot_gems, earned=tot_cur * 1000)
    else:
        await db.add_currency(uid, coins=tot_cur, diamonds=tot_gems, earned=tot_cur)

    if breaks > 0:
        await db.inc_stat_and_quest(uid, "breaks", breaks)

    crit_s = f" (крит x{crits})" if crits else ""
    if breaks > 0:
        msg = f"{tgt['name']} сломан ({breaks}x){crit_s}"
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
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    cur_mult = bon["fcoins_mult"] if biome["cur"] == "fantasy_coins" else bon["coins_mult"]
    cur_ico = "🌟" if biome["cur"] == "fantasy_coins" else "💰"

    rew = max(25, int(round(safe_t["rew"] * 3.0 * cur_mult)))
    gems = max(8, int(round(safe_t["gems"] * 2.5 * bon["gems_mult"])))
    bk = random.choice(list(BOOSTS_META.keys()))
    await db.add_boost(uid, bk, 1)
    if biome["cur"] == "fantasy_coins":
        await db.add_currency(uid, fantasy_coins=rew, diamonds=gems, earned=rew * 1000)
    else:
        await db.add_currency(uid, coins=rew, diamonds=gems, earned=rew)
    await db.inc_stat_and_quest(uid, "breaks", 1)

    return True, f"Золотой сундук: +{fmt_num(rew)}{cur_ico}, +{fmt_num(gems)}💎 и {BOOSTS_META[bk]['name']}", {
        "rew": rew, "cur_ico": cur_ico, "gems": gems, "boost": BOOSTS_META[bk]["name"],
    }


async def hit_biome_boss_chest(uid: int, biome_id: str) -> Tuple[bool, str, Dict[str, Any]]:
    u = await db.get_user(uid)
    biome = BIOME_MAP.get(biome_id)
    if not u or not biome or not biome.get("boss_chest"):
        return False, "В этой зоне нет босс-сундука.", {}
    if biome_id not in set(parse_json_list(u.get("unlocked_biomes_json"))):
        return False, "Этот биом закрыт.", {}

    now_m = time.monotonic()
    if (now_m - FARM_CLICK_TS.get(uid, 0.0)) < config.FARM_CLICK_CD_SEC:
        return False, "Подождите секунду.", {}
    FARM_CLICK_TS[uid] = now_m

    bc = biome["boss_chest"]
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    team_pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])

    hp_map = parse_json_dict(u.get("target_hp_json"))
    bkey = f"boss:{bc['key']}"
    max_hp = int(bc["hp"])
    cur_hp = int(hp_map.get(bkey, max_hp))
    if cur_hp <= 0 or cur_hp > max_hp:
        cur_hp = max_hp

    is_crit = random.random() < bon["crit_chance"]
    dmg = max(100, int(round(team_pwr * bon["chest_mult"] * (1.8 if is_crit else 1.0) * random.uniform(0.95, 1.08))))
    new_hp = max(0, cur_hp - dmg)

    cur_mult = bon["fcoins_mult"] if biome["cur"] == "fantasy_coins" else bon["coins_mult"]
    cur_ico = "🌟" if biome["cur"] == "fantasy_coins" else "💰"
    frac = min(1.0, dmg / max(1, max_hp))
    rew_hit = max(50, int(round(bc["rew"] * frac * 0.15 * cur_mult)))
    gems_hit = max(15, int(round(bc["gems"] * frac * 0.15 * bon["gems_mult"])))

    broken = False
    extra: List[str] = []
    if new_hp <= 0:
        broken = True
        new_hp = max_hp
        rew_hit += int(round(bc["rew"] * cur_mult))
        gems_hit += int(round(bc["gems"] * bon["gems_mult"]))
        bk = random.choice(list(BOOSTS_META.keys()))
        await db.add_boost(uid, bk, 1)
        await db.inc_stat_and_quest(uid, "bosses", 1)
        extra.append(f"{bc['name']} сломан, выпал буст {BOOSTS_META[bk]['name']}")
        if bc["key"] == "magma" and random.random() < (0.0003 * min(2.0, bon["luck_mult"])):
            _, sn = await db.add_pet(uid, "huge_crystal_dog", "normal")
            extra.append(f"Выпал Huge Crystal Dog #{sn:04d}")

    hp_map[bkey] = new_hp
    upd: Dict[str, Any] = {"target_hp_json": json.dumps(hp_map), "team_power_cached": team_pwr}
    if bc["key"] == "magma":
        upd["magma_hp"] = new_hp
    await db.update_user(uid, **upd)

    if biome["cur"] == "fantasy_coins":
        await db.add_currency(uid, fantasy_coins=rew_hit, diamonds=gems_hit, earned=rew_hit * 1000)
    else:
        await db.add_currency(uid, coins=rew_hit, diamonds=gems_hit, earned=rew_hit)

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
    team_pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])

    async with aiosqlite.connect(db.path) as conn:
        conn.row_factory = aiosqlite.Row
        hr = await (await conn.execute(
            "SELECT damage, last_hit_at FROM server_boss_hits WHERE boss_id = ? AND user_id = ?", (bid, uid)
        )).fetchone()
        if hr and (now - int(hr["last_hit_at"] or 0)) < 10:
            return False, f"Перезарядка: {10 - (now - int(hr['last_hit_at']))}с", {}

        is_crit = random.random() < bon["crit_chance"]
        dmg = max(100, int(round(team_pwr * bon["chest_mult"] * (1.8 if is_crit else 1.0) * random.uniform(0.95, 1.10))))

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
    hit_gems = max(35, int(round(120 * bon["gems_mult"])))
    await db.add_currency(uid, diamonds=hit_gems)

    killed = new_hp <= 0
    rewards_info = ""
    if killed:
        top = await db.get_server_boss_top(bid, 50)
        base_g = int(boss["reward_gems"] or 8_000)
        hid = str(boss.get("huge_id") or "huge_crystal_dog")
        huge_winners: List[str] = []
        for rank, row in enumerate(top, 1):
            puid = int(row["user_id"])
            mult = 1.8 if rank == 1 else (1.4 if rank == 2 else (1.15 if rank == 3 else 0.5))
            await db.add_currency(puid, diamonds=int(base_g * mult))
            await db.add_boost(puid, random.choice(list(BOOSTS_META.keys())), 1)
            ch = 0.02 if rank == 1 else (0.01 if rank <= 3 else 0.004)
            if hid in PETS and random.random() < ch:
                _, sn = await db.add_pet(puid, hid, "normal")
                huge_winners.append(f"{row.get('full_name') or puid} (#{sn:04d})")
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
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    team_pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])

    cur_mult = bon["fcoins_mult"] if biome["cur"] == "fantasy_coins" else bon["coins_mult"]
    cur_ico = "🌟" if biome["cur"] == "fantasy_coins" else "💰"
    eff = max(0.25, min(1.5, team_pwr / max(1, mid_tgt["hp"])))
    ticks = mins * 1.8 * bon["afk_mult"]

    rew = max(10, int(round(mid_tgt["rew"] * eff * ticks * cur_mult)))
    gems = max(2, int(round(mid_tgt["gems"] * eff * ticks * bon["gems_mult"])))

    await db.update_user(uid, afk_biome="", afk_started_at=0)
    if biome["cur"] == "fantasy_coins":
        await db.add_currency(uid, fantasy_coins=rew, diamonds=gems, earned=rew * 1000)
    else:
        await db.add_currency(uid, coins=rew, diamonds=gems, earned=rew)

    return True, f"AFK ({mins:.1f}м) собран", {
        "mins": mins, "biome": biome["name"], "rew": rew, "cur_ico": cur_ico, "gems": gems,
    }


# -------------------- ЯЙЦА, МАШИНЫ И ENCHANTING CIRCLE --------------------

async def hatch_egg(uid: int, egg_id: str, golden: bool = False, qty: int = 1) -> Tuple[bool, str, Dict[str, Any]]:
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден.", {}
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    srv = get_server_boosts()

    qty = max(1, min(bon["max_hatch"], int(qty)))
    if len(all_pets) >= bon["inv_cap"]:
        return False, f"Инвентарь полон ({len(all_pets)}/{bon['inv_cap']}).", {}

    shiny_ch = min(0.25, (db.cfg_float("shiny_base_pct") / 100.0) * srv["shiny"])

    if egg_id == "limited_exclusive":
        now = int(time.time())
        if db.cfg_int("lim_egg_active") != 1 or db.cfg_int("lim_egg_until") <= now:
            return False, "Лимитированное яйцо сейчас закрыто.", {}
        unit_price = max(1, db.cfg_int("lim_egg_price"))
        tot_cost = unit_price * qty
        if int(u["diamonds"]) < tot_cost:
            return False, f"Нужно {fmt_num(tot_cost)} 💎.", {}
        await db.add_currency(uid, diamonds=-tot_cost)

        huge_id = db.cfg_str("lim_egg_huge")
        if huge_id not in PETS:
            huge_id = "huge_pegasus"
        pool = [
            ("ex_storm_cat",   "normal",  52.0),
            ("ex_nebula_dog",  "normal",  34.47),
            ("ex_galaxy_drag", "normal",  13.0),
            (huge_id,          "normal",   0.50),
            (huge_id,          "rainbow",  0.03),
        ]
        results: List[Dict[str, Any]] = []
        huge_hits: List[str] = []
        weights = [w for _, _, w in pool]
        for _ in range(qty):
            pid, tr, _ = random.choices(pool, weights=weights, k=1)[0]
            sh = 1 if random.random() < max(0.03, shiny_ch) else 0
            _, sn = await db.add_pet(uid, pid, tr, is_shiny=sh)
            results.append({"pet_id": pid, "tier": tr, "shiny": sh, "serial": sn, "deleted": False})
            if PETS[pid]["rar"] == "huge":
                huge_hits.append(f"{TIERS[tr]['ico']} {PETS[pid]['name']} #{sn:04d}".strip())
        await db.inc_stat_and_quest(uid, "hatches", qty)
        return True, f"Открыто {db.cfg_str('lim_egg_name')} x{qty}", {"results": results, "huges": huge_hits, "deleted": 0}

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

    unit_cost = egg["cost"] * (9 if golden else 1)
    tot_cost = unit_cost * qty
    cur_field = "fantasy_coins" if egg["cur"] == "fantasy_coins" else "coins"
    cur_ico = "🌟" if cur_field == "fantasy_coins" else "💰"
    if int(u.get(cur_field) or 0) < tot_cost:
        return False, f"Нужно {fmt_num(tot_cost)} {cur_ico}.", {}

    if cur_field == "fantasy_coins":
        await db.add_currency(uid, fantasy_coins=-tot_cost)
    else:
        await db.add_currency(uid, coins=-tot_cost)

    auto_del = set(parse_json_list(u.get("auto_delete_json")))
    tier = "golden" if golden else "normal"

    w_pool: List[Tuple[str, float]] = []
    for pid, base_w in egg["drops"]:
        rar = PETS[pid]["rar"]
        if rar == "huge":
            mult = min(2.0, bon["luck_mult"])
        elif rar in ("epic", "legendary", "mythical"):
            mult = bon["luck_mult"]
        else:
            mult = 1.0
        w_pool.append((pid, base_w * mult))
    pids = [x[0] for x in w_pool]
    weights = [x[1] for x in w_pool]

    stock_on = db.cfg_int("stock_huge_active") == 1 and db.cfg_int("stock_huge_left") > 0
    stock_pid = db.cfg_str("stock_huge_id")
    stock_ch = min(0.05, db.cfg_float("stock_huge_chance"))

    results = []
    huge_hits = []
    del_cnt = 0

    for _ in range(qty):
        picked_pid = random.choices(pids, weights=weights, k=1)[0]
        if stock_on and stock_pid in PETS and db.cfg_int("stock_huge_left") > 0:
            if (random.random() * 100.0) < (stock_ch * min(2.0, bon["luck_mult"])):
                picked_pid = stock_pid
                await db.set_setting("stock_huge_left", max(0, db.cfg_int("stock_huge_left") - 1))

        rar = PETS[picked_pid]["rar"]
        sh = 1 if random.random() < shiny_ch else 0
        should_del = (rar in auto_del) and (rar not in ("mythical", "exclusive", "huge")) and (sh == 0)
        if should_del:
            del_cnt += 1
            results.append({"pet_id": picked_pid, "tier": tier, "shiny": 0, "serial": 0, "deleted": True})
        else:
            init_ench = ""
            if egg["world"] == "fantasy" and random.random() < 0.20:
                ek_pool = list(ENCHANTS.keys())
                ew = [ENCHANTS[k]["w"] for k in ek_pool]
                init_ench = random.choices(ek_pool, weights=ew, k=1)[0]
            _, sn = await db.add_pet(uid, picked_pid, tier, is_shiny=sh, enchant=init_ench)
            results.append({"pet_id": picked_pid, "tier": tier, "shiny": sh, "serial": sn, "deleted": False})
            if rar == "huge":
                huge_hits.append(f"{TIERS[tier]['ico']} {PETS[picked_pid]['name']} #{sn:04d}".strip())

    await db.inc_stat_and_quest(uid, "hatches", qty)
    return True, f"Открыто {egg['name']}{' (Golden)' if golden else ''} x{qty}", {
        "results": results, "huges": huge_hits, "deleted": del_cnt,
    }


async def run_tier_machine(uid: int, pet_id: str, from_tier: str, count: int) -> Tuple[bool, str]:
    count = max(1, min(6, int(count)))
    to_tier = "golden" if from_tier == "normal" else "rainbow"
    u = await db.get_user(uid)
    if to_tier == "rainbow" and not has_gp(u, "teleport"):
        if "mine" not in set(parse_json_list((u or {}).get("unlocked_biomes_json"))):
            return False, "Rainbow Machine в Mine. Откройте Mine или купите Teleport."

    all_pets = await db.get_pets(uid)
    cands = [
        p for p in all_pets
        if p["pet_id"] == pet_id and p["tier"] == from_tier and int(p["is_locked"]) == 0 and int(p["equipped"]) == 0
    ]
    if len(cands) < count:
        return False, f"Нужно {count} свободных копий (есть {len(cands)})."

    gem_cost = (120 if from_tier == "normal" else 500) * count
    if int(u["diamonds"]) < gem_cost:
        return False, f"Нужно {fmt_num(gem_cost)} 💎."

    chosen_ids = [int(p["id"]) for p in cands[:count]]
    had_shiny = any(int(p["is_shiny"]) == 1 for p in cands[:count])
    await db.add_currency(uid, diamonds=-gem_cost)
    await db.delete_pets(uid, chosen_ids)

    chance = MACHINE_ODDS[count]
    meta = PETS[pet_id]
    if (random.random() * 100.0) < chance:
        sh = 1 if (had_shiny or random.random() < 0.015) else 0
        await db.add_pet(uid, pet_id, to_tier, is_shiny=sh)
        await db.inc_stat_and_quest(uid, "goldens" if to_tier == "golden" else "rainbows", 1)
        if to_tier == "rainbow":
            await db.inc_stat_and_quest(uid, "goldens", 1)
        t_lbl = TIERS[to_tier]["name"]
        return True, f"Успех ({chance}%): получен {t_lbl} {meta['name']}{' ✨' if sh else ''}"
    return False, f"Неудача ({chance}%), копии сгорели."


async def run_fusing_machine(uid: int, count: int = 3) -> Tuple[bool, str]:
    u = await db.get_user(uid)
    if not has_gp(u, "teleport") and "beach" not in set(parse_json_list((u or {}).get("unlocked_biomes_json"))):
        return False, "Fusing Machine в Beach. Откройте Beach или купите Teleport."
    count = 12 if count >= 12 else (6 if count >= 6 else 3)
    gem_cost = 250 * count
    if has_gp(u, "teleport"):
        gem_cost = max(100, gem_cost // 2)
    if int(u["diamonds"]) < gem_cost:
        return False, f"Нужно {fmt_num(gem_cost)} 💎."

    all_pets = await db.get_pets(uid)
    pool = [
        p for p in all_pets
        if int(p["equipped"]) == 0 and int(p["is_locked"]) == 0 and PETS.get(p["pet_id"], {}).get("rar") not in ("huge", "exclusive")
    ]
    if len(pool) < count:
        return False, f"Нужно минимум {count} свободных петов (есть {len(pool)})."

    best_reg = calc_best_regular_power(all_pets)
    pool.sort(key=lambda p: calc_pet_power(p, best_reg))
    sacrificed = pool[:count]
    avg_p = sum(calc_pet_power(p, best_reg) for p in sacrificed) / count
    target_power = avg_p * (2.2 if count == 3 else (3.5 if count == 6 else 6.0))

    fant_on = int(u.get("fantasy_unlocked") or 0) == 1
    cap_power = PETS["phantom_wolf"]["power"] if fant_on else PETS["dom_astra"]["power"]
    reg_cat = [
        (pid, meta) for pid, meta in PETS.items()
        if meta["rar"] not in ("huge", "exclusive") and meta["power"] <= cap_power
    ]
    res_tier = "golden" if (count >= 6 and random.random() < 0.35) else "normal"
    t_m = TIERS[res_tier]["mult"]
    best_pid = min(reg_cat, key=lambda kv: abs((kv[1]["power"] * t_m) - target_power))[0]

    await db.add_currency(uid, diamonds=-gem_cost)
    await db.delete_pets(uid, [int(p["id"]) for p in sacrificed])
    await db.add_pet(uid, best_pid, res_tier, is_shiny=1 if random.random() < 0.015 else 0)
    m = PETS[best_pid]
    return True, f"Fusing ({count}) -> {TIERS[res_tier]['ico']} {m['name']} ({fmt_num(m['power'] * t_m)})"


async def roll_pet_enchant(uid: int, inst_id: int, auto_unique: bool = False) -> Tuple[bool, str]:
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден."
    if int(u.get("fantasy_unlocked") or 0) != 1 and not has_gp(u, "teleport"):
        return False, "Enchanting Circle в Fantasy World (или нужен Teleport)."
    pet = await db.get_pet(uid, inst_id)
    if not pet:
        return False, "Питомец не найден."

    cost = max(1000, db.cfg_int("enchant_cost_gems"))
    gems_avail = int(u["diamonds"])
    if gems_avail < cost:
        return False, f"Нужно {fmt_num(cost)} 💎."

    keys = list(ENCHANTS.keys())
    weights = [ENCHANTS[k]["w"] for k in keys]

    max_rolls = min(100, gems_avail // cost) if auto_unique else 1
    spent_rolls = 0
    picked = ""
    hit_unique = False
    for _ in range(max_rolls):
        spent_rolls += 1
        picked = random.choices(keys, weights=weights, k=1)[0]
        if ENCHANTS[picked]["unique"]:
            hit_unique = True
            break

    tot_cost = spent_rolls * cost
    await db.add_currency(uid, diamonds=-tot_cost)
    await db.set_pet_enchant(uid, inst_id, picked)
    await db.inc_stat_and_quest(uid, "enchants", spent_rolls)
    await sync_team_power_cache(uid)

    em = ENCHANTS[picked]
    if auto_unique:
        if hit_unique:
            return True, f"Выпал {em['name']} за {spent_rolls} круток ({fmt_num(tot_cost)}💎): {em['desc']}"
        return True, f"Гемы закончились ({spent_rolls} круток). Оставлен: {em['name']}."
    return True, f"Выпал энчант: {em['name']} ({em['desc']})"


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
    return True, f"Квест «{title}» сдан: +{fmt_num(rew_g)}💎, буст: {', '.join(got_b)}"


async def claim_achievement(uid: int, ach_key: str) -> Tuple[bool, str]:
    spec = next((a for a in ACHIEVEMENTS if a[0] == ach_key), None)
    if not spec:
        return False, "Достижение не найдено."
    _, sk, tgt, title, rew_g, rew_b, pet_id = spec
    u = await db.get_user(uid)
    done = parse_json_list((u or {}).get("achievements_json"))
    if ach_key in done:
        return False, "Уже получено."
    stats = parse_json_dict((u or {}).get("stats_json"))
    have = int(stats.get(sk, 0))
    if sk == "fantasy" and int((u or {}).get("fantasy_unlocked") or 0) == 1:
        have = 1
    if have < tgt:
        return False, f"Прогресс: {have}/{tgt}."

    done.append(ach_key)
    await db.update_user(uid, achievements_json=json.dumps(done))
    await db.add_currency(uid, diamonds=rew_g)
    for _ in range(rew_b):
        await db.add_boost(uid, random.choice(list(BOOSTS_META.keys())), 1)
    pet_note = ""
    if pet_id and pet_id in PETS:
        _, sn = await db.add_pet(uid, pet_id, "normal")
        pet_note = f" + {PETS[pet_id]['name']} #{sn:04d}"
    return True, f"Достижение «{title}»: +{fmt_num(rew_g)}💎, +{rew_b} буст{pet_note}"
