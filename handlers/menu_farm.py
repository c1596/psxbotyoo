"""Главное меню v1.2: 3 мира (Spawn/Fantasy/Tech ч.1), Лутбэги, КД боссов, Стартер, Топы, 57 достижений."""

from __future__ import annotations

import json
import random
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, KeyboardButton, Message, ReplyKeyboardMarkup

import config
from data_world import (
    ACHIEVEMENTS,
    ACH_CATEGORIES,
    ACH_DIFFICULTIES,
    BIOME_MAP,
    BOOSTS_META,
    DAILY_QUESTS,
    DOMINUS_GATE_COST_GEMS,
    FANTASY_BIOMES,
    FANTASY_CANNON_COST_COINS,
    FANTASY_ORDER,
    HEAVEN_GATE_COST_GEMS,
    PETS,
    SPAWN_BIOMES,
    SPAWN_ORDER,
    TECH_BIOMES,
    TECH_ENTRY_COST_FCOINS,
    TECH_ORDER,
    fmt_ach_reward,
    fmt_left,
    fmt_num,
    get_rank_for_score,
)
from database import db
from engine import (
    GOLDEN_SURPRISE_READY,
    LOOTBAGS_PENDING,
    calc_team_power,
    claim_achievement,
    claim_afk_farm,
    claim_all_achievements,
    claim_daily_quest,
    claim_golden_surprise_chest,
    claim_starter_step,
    collect_lootbags,
    get_ach_passive_bonuses,
    get_ach_progress_val,
    get_boss_cd_left,
    get_macro_challenge,
    get_player_bonuses,
    get_safe_cd_left,
    get_active_huge_event,
    get_server_boosts,
    get_starter_step_status,
    get_user_power_cap,
    has_gp,
    hit_biome_boss_chest,
    hit_biome_target,
    hit_server_boss,
    parse_json_dict,
    parse_json_list,
    solve_macro_challenge,
    sync_team_power_cache,
    touch_player,
)
from rich_ui import (
    blk_buttons,
    blk_paragraph,
    blk_table,
    btn_cb,
    make_hp_bar,
    rt_bold,
    rt_italic,
    send_rich_screen,
)

router = Router()


class PromoFSM(StatesGroup):
    waiting_code = State()


def main_reply_kb(is_admin: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(text="⛏ Фармить"), KeyboardButton(text="🥚 Яйца")],
        [KeyboardButton(text="🐾 Инвентарь"), KeyboardButton(text="🏭 Машины")],
        [KeyboardButton(text="🗺 Миры и Биомы"), KeyboardButton(text="🏆 Топы и Ранги")],
        [KeyboardButton(text="🛒 Магазин"), KeyboardButton(text="🏛 Плаза и Трейд")],
        [KeyboardButton(text="🧪 Бусты / Квесты"), KeyboardButton(text="👤 Профиль")],
    ]
    if is_admin:
        rows.append([KeyboardButton(text="⚙️ Админка")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True, input_field_placeholder="Pet Simulator X v1.2")


async def _server_banner_blocks() -> Tuple[List[Dict[str, Any]], bool]:
    srv = get_server_boosts()
    tags: List[str] = []
    if srv["luck"] > 1.0:
        tags.append(f"Luck +{srv['luck'] - 1.0:g} ({fmt_left(srv['luck_left'])})")
    if srv["coins"] > 1.0:
        tags.append(f"Coins x{srv['coins']:g} ({fmt_left(srv['coins_left'])})")
    if srv["gems"] > 1.0:
        tags.append(f"Gems x{srv['gems']:g} ({fmt_left(srv['gems_left'])})")
    if srv["dmg"] > 1.0:
        tags.append(f"⚔️DMG x{srv['dmg']:g} ({fmt_left(srv['dmg_left'])})")
    if srv["lbag"] > 1.0:
        tags.append(f"🎒LBag x{srv['lbag']:g}")
    if srv["magic"]:
        tags.append("✨Free Magic")
    if srv["eggdisc"]:
        tags.append("💸Яйца -50%")
    if srv["nocd"]:
        tags.append("⚡No-CD")
    ev_h = get_active_huge_event()
    if ev_h:
        _stk = f" {ev_h['left']}/{ev_h['total']}" if ev_h["total"] > 0 else ""
        tags.append(f"👑{ev_h['huge_name']} в {ev_h['egg_name']}{_stk} ({fmt_left(ev_h['time_left'])})")
    sboss = await db.get_active_server_boss()
    if sboss:
        pct = round((int(sboss["cur_hp"]) / max(1, int(sboss["max_hp"]))) * 100, 1)
        tags.append(f"Босс {sboss['name']} ({pct}%)")

    visit, _ = await db.get_or_spawn_merchant(force=False)
    merch_on = bool(visit)
    if visit:
        m_left = max(0, int(visit["ends_at"]) - int(time.time()))
        tags.append(f"🕵️‍♂️ Торговец ({fmt_left(m_left)})")

    if not tags:
        return [], merch_on
    return [blk_paragraph(rt_bold("Активно: "), " | ".join(tags))], merch_on


@router.message(CommandStart())
async def cmd_start(m: Message, state: FSMContext) -> None:
    await state.clear()
    uid = m.from_user.id
    touch_player(uid)
    u, is_new = await db.ensure_user(uid, m.from_user.username or "", m.from_user.full_name or "")
    await db.inc_setting("visits", 1)
    await db.get_free_gifts_state(uid)

    # Привязка реферальной ссылки `/start ref_<id>` для новых игроков
    ref_note = ""
    parts = (m.text or "").split(maxsplit=1)
    if is_new and len(parts) == 2 and parts[1].strip().startswith("ref_"):
        raw_rid = parts[1].strip()[4:]
        if raw_rid.isdigit():
            if await db.register_referral(uid, int(raw_rid)):
                ref_note = "\n🤝 Вы пришли по приглашению! Откройте 🌲 Forest и получите +2 500 💎!"

    is_adm = await db.is_admin(uid)
    pwr = await sync_team_power_cache(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    ref_act = await db.get_ref_active_count(uid)
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets, ref_active=ref_act)
    cur_b = BIOME_MAP.get(u["current_biome"], BIOME_MAP["town"])
    rk, _ = get_rank_for_score(int(u["total_earned"]))
    vip_s = "[VIP] " if bon["has_vip"] else ""
    banners, merch_on = await _server_banner_blocks()
    strk = await db.get_daily_streak_info(uid)

    blocks = [
        *banners,
        blk_paragraph(rt_bold(f"Pet Simulator X ({config.BOT_VERSION} — Space & Steampunk)")),
        blk_paragraph(
            f"{vip_s}{u['full_name']}"
            + ("\nВыданы стартовый Cat, 1 000 Coins, 100 Diamonds и буст Triple Coins." if is_new else "")
            + ref_note
        ),
        blk_table([
            [rt_bold("Локация"), f"{cur_b['ico']} {cur_b['name']}"],
            [rt_bold("Валюты"), f"💰 {fmt_num(u['coins'])} | 🌟 {fmt_num(u['fantasy_coins'])} | ⚙️ {fmt_num(u.get('tech_coins') or 0)}"],
            [rt_bold("Diamonds"), f"💎 {fmt_num(u['diamonds'])}"],
            [rt_bold("Сила / Ранг"), f"⚡ {fmt_num(pwr)} ({sum(1 for p in all_pets if p['equipped'] and not p.get('plaza_lot_id'))}/{bon['equip_slots']}) | {rk['ico']} {rk['name']}"],
        ]),
        blk_buttons([
            btn_cb("⛏ Фармить", "farm:home", style="success"),
            btn_cb("🥚 Яйца", "eggs:tab:spawn:0", style="primary"),
            btn_cb("🏛 Плаза", "plz:home", style="danger"),
        ]),
        blk_buttons([
            btn_cb(f"🔥 Вход{' ●' if strk['can_claim'] else ''}", "strk:home", style="success" if strk["can_claim"] else None),
            btn_cb("🏦 Банк", "bnk:home", style="primary"),
            btn_cb("🤝 Друзья", "ref:home"),
        ]),
        blk_buttons([
            btn_cb("🎁 Free Gifts", "gft:home"),
            btn_cb("🕵️‍♂️ Торговец", "mrc:home", style="danger" if merch_on else None),
            btn_cb("📰 Обновления", "ulog:list"),
        ]),
    ]
    await send_rich_screen(m, blocks, reply_kb=main_reply_kb(is_adm), force_new=True)


# -------------------- /updatelog --------------------

async def render_update_logs_list(target: Union[Message, CallbackQuery]) -> None:
    logs = await db.list_update_logs()
    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for row in logs[:12]:
        t_rows.append([rt_bold(str(row["version"])), str(row["title"])[:38]])
        buf.append(btn_cb(str(row["version"]), f"ulog:v:{row['id']}", style="primary"))
        if len(buf) == 3:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))
    if not t_rows:
        t_rows.append(["-", "История пуста"])

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"📰 История обновлений (текущая: {config.BOT_VERSION})")),
        blk_table(t_rows, headers=["Версия", "Описание"]),
        *btn_rows,
        blk_buttons([btn_cb("К фарму", "farm:home"), btn_cb("Профиль", "gp:prof")]),
    ]
    await send_rich_screen(target, blocks)


async def render_update_log_detail(target: Union[Message, CallbackQuery], log_id: int) -> None:
    row = await db.get_update_log(log_id)
    if not row:
        await render_update_logs_list(target)
        return
    dt = datetime.fromtimestamp(int(row["created_at"])).strftime("%d.%m.%Y") if row.get("created_at") else ""
    blocks = [
        blk_paragraph(rt_bold(f"📰 {row['version']} - {row['title']}")),
        blk_paragraph(rt_italic(dt)) if dt else blk_paragraph(""),
        blk_paragraph(str(row["body"])),
        blk_buttons([btn_cb("Все версии", "ulog:list", style="primary"), btn_cb("К фарму", "farm:home")]),
    ]
    await send_rich_screen(target, blocks)


@router.message(Command("updatelog", "updates", "changelog"))
async def cmd_updatelog(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_update_logs_list(m)


@router.callback_query(F.data == "ulog:list")
async def cb_ulog_list(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_update_logs_list(cb)
    await cb.answer()


@router.callback_query(F.data.startswith("ulog:v:"))
async def cb_ulog_view(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_update_log_detail(cb, int(cb.data.split(":")[2]))
    await cb.answer()


# -------------------- ФАРМ + ЛУТБЭГИ + КД БОССОВ + СТАРТЕР + АНТИ-МАКРОС --------------------

async def render_macro_screen(target: Union[Message, CallbackQuery], uid: int, note: str = "") -> None:
    ch = get_macro_challenge(uid)
    if not ch:
        await render_farm_screen(target, uid)
        return
    btns = [btn_cb(lbl, f"farm:macro:{k}", style="primary") for k, lbl in ch["choices"]]
    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold("🛡 Проверка активности")),
        blk_paragraph(f"Нажмите кнопку: {ch['answer_lbl']}, чтобы продолжить фарм."),
    ]
    if note:
        blocks.append(blk_paragraph(rt_italic(note)))
    blocks.append(blk_buttons(btns))
    await send_rich_screen(target, blocks)


async def render_farm_screen(
    target: Union[Message, CallbackQuery],
    uid: int,
    last_log: Optional[str] = None,
) -> None:
    if get_macro_challenge(uid):
        await render_macro_screen(target, uid)
        return

    u = await db.get_user(uid)
    b_id = u["current_biome"] if u["current_biome"] in BIOME_MAP else "town"
    biome = BIOME_MAP[b_id]
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    ref_act = await db.get_ref_active_count(uid)
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets, ref_active=ref_act)
    pwr, _ = calc_team_power(all_pets, bon["dmg_mult"], power_cap=get_user_power_cap(u))
    hp_map = parse_json_dict(u.get("target_hp_json"))

    cur_k = str(biome["cur"])
    cur_ico = "⚙️" if cur_k == "tech_coins" else ("🌟" if cur_k == "fantasy_coins" else "💰")
    cur_bal = int(u.get(cur_k) or 0)
    boosts_s = ", ".join(bon["active_boosts"]) if bon["active_boosts"] else "нет"
    afk_on = bool(u.get("afk_biome") and int(u.get("afk_started_at") or 0) > 0)
    afk_sec = (int(time.time()) - int(u["afk_started_at"])) if afk_on else 0
    safe_cd = get_safe_cd_left(uid)
    banners, merch_on = await _server_banner_blocks()

    info_rows = [
        [rt_bold("Биом"), f"{biome['ico']} {biome['name']}"],
        [rt_bold("Баланс"), f"{fmt_num(cur_bal)} {cur_ico} | {fmt_num(u['diamonds'])} 💎"],
        [rt_bold("Сила"), f"{fmt_num(pwr)} | Крит {int(bon['crit_chance'] * 100)}% | Бусты: {boosts_s}"],
    ]
    boss_cd = 0
    if biome.get("boss_chest"):
        bc = biome["boss_chest"]
        boss_cd = get_boss_cd_left(u, str(bc["key"]))
        if boss_cd > 0:
            info_rows.append([rt_bold(bc["name"]), f"⏳ Респавн через {fmt_left(boss_cd)}"])
        else:
            bhp = int(hp_map.get(f"boss:{bc['key']}", bc["hp"]))
            if bhp <= 0 or bhp > bc["hp"]:
                bhp = bc["hp"]
            info_rows.append([rt_bold(bc["name"]), f"{make_hp_bar(bhp, bc['hp'], 5)} {fmt_num(bhp)}/{fmt_num(bc['hp'])}"])
    if afk_on:
        ab = BIOME_MAP.get(u["afk_biome"], biome)
        info_rows.append([rt_bold("AFK"), f"{ab['name']} ({fmt_left(min(afk_sec, config.AFK_MAX_MINUTES * 60))}/{config.AFK_MAX_MINUTES}м)"])

    blocks: List[Dict[str, Any]] = [
        *banners,
        blk_paragraph(rt_bold(f"⛏ Фарм | {biome['ico']} {biome['name']}")),
    ]

    # 🧭 Стартовая цепочка новичка (показывается, пока не пройдены все 5 шагов)
    st_step = get_starter_step_status(u, all_pets)
    if st_step:
        blocks.append(blk_paragraph(
            rt_bold(f"🧭 Шаг {st_step['idx'] + 1}/{st_step['total']}: "),
            f"{st_step['title']} ({st_step['have']}/{st_step['target']}) — награда +{fmt_num(st_step['coins'])}💰 +{fmt_num(st_step['gems'])}💎",
        ))
        if st_step["ready"]:
            blocks.append(blk_buttons([btn_cb(f"🎁 Забрать награду шага {st_step['idx'] + 1}", "farm:starter", style="success")]))

    if last_log:
        blocks.append(blk_paragraph(rt_italic(last_log)))
    blocks.append(blk_table(info_rows))

    tgt_rows = []
    for idx, t in enumerate(biome["targets"]):
        chp = int(hp_map.get(f"{b_id}:{idx}", t["hp"]))
        if chp <= 0 or chp > t["hp"]:
            chp = t["hp"]
        t_name = f"{t['name']} (КД 10с)" if idx == 2 else t["name"]
        tgt_rows.append([
            rt_bold(t_name),
            f"{make_hp_bar(chp, t['hp'], 5)} {fmt_num(chp)}",
            f"+{fmt_num(t['rew'])}{cur_ico} / +{fmt_num(t['gems'])}💎",
        ])
    blocks.append(blk_table(tgt_rows, headers=["Цель", "HP", "Награда"]))

    # 🎒 Несобранные Лутбэги (у владельцев Super Magnet собираются автоматически!)
    pending_bags = LOOTBAGS_PENDING.get(uid) or []
    if pending_bags:
        ico_str = "".join(b["ico"] for b in pending_bags[:5])
        blocks.append(blk_buttons([
            btn_cb(f"🎒 Собрать Лутбэги ({len(pending_bags)}): {ico_str}", "farm:lbags", style="success"),
        ]))

    if GOLDEN_SURPRISE_READY.get(uid) == b_id:
        blocks.append(blk_buttons([
            btn_cb("✨ Золотой сундук (x2.5 лут)", f"farm:gold:{b_id}", style="danger"),
        ]))

    safe_btn_lbl = f"🔐 Сейф ({int(safe_cd) + 1}с)" if safe_cd > 0.1 else "🔐 Сейф"
    blocks.append(blk_buttons([
        btn_cb("🪙 Монеты", f"farm:hit:{b_id}:0:1", style="success"),
        btn_cb("📦 Ящик", f"farm:hit:{b_id}:1:1", style="primary"),
        btn_cb(safe_btn_lbl, f"farm:hit:{b_id}:2:1", style="danger" if safe_cd <= 0.1 else None),
    ]))
    blocks.append(blk_buttons([
        btn_cb("Залп x5 (Ящик)", f"farm:hit:{b_id}:1:5", style="primary"),
        btn_cb("Залп x5 (Сейф)", f"farm:hit:{b_id}:2:5", style="danger" if safe_cd <= 0.1 else None),
    ]))

    extra_row: List[Dict[str, Any]] = []
    if biome.get("boss_chest"):
        b_lbl = f"⏳ {biome['boss_chest']['name'][:12]} ({fmt_left(boss_cd)})" if boss_cd > 0 else f"💥 {biome['boss_chest']['name'][:16]}"
        extra_row.append(btn_cb(b_lbl, f"farm:boss:{b_id}", style="danger" if boss_cd <= 0 else None))
    sboss = await db.get_active_server_boss()
    if sboss:
        extra_row.append(btn_cb("👹 Серверный Босс", "sboss:view", style="danger"))
    if merch_on:
        extra_row.append(btn_cb("🕵️‍♂️ Торговец", "mrc:home", style="success"))
    if extra_row:
        blocks.append(blk_buttons(extra_row[:3]))

    if afk_on:
        blocks.append(blk_buttons([
            btn_cb("Забрать AFK", "farm:afk_claim", style="success"),
            btn_cb("Сменить биом", f"biomes:world:{biome['world']}"),
        ]))
    else:
        blocks.append(blk_buttons([
            btn_cb(f"Старт AFK ({config.AFK_MAX_MINUTES}м)", f"farm:afk_start:{b_id}", style="success"),
            btn_cb("Сменить биом", f"biomes:world:{biome['world']}"),
        ]))

    await send_rich_screen(target, blocks)


@router.message(F.text == "⛏ Фармить")
@router.message(Command("farm"))
async def msg_farm(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_farm_screen(m, m.from_user.id)


@router.callback_query(F.data == "farm:home")
async def cb_farm_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_farm_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data == "farm:starter")
async def cb_farm_starter(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    ok, msg = await claim_starter_step(cb.from_user.id)
    await cb.answer(msg, show_alert=True)
    await render_farm_screen(cb, cb.from_user.id, last_log=msg if ok else None)


@router.callback_query(F.data == "farm:lbags")
async def cb_farm_lbags(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    ok, msg = await collect_lootbags(cb.from_user.id)
    await cb.answer(msg, show_alert=True)
    await render_farm_screen(cb, cb.from_user.id, last_log=msg if ok else None)


@router.callback_query(F.data.startswith("farm:macro:"))
async def cb_farm_macro(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    chosen = cb.data.split(":")[2]
    ok, msg = solve_macro_challenge(cb.from_user.id, chosen)
    await cb.answer(msg, show_alert=not ok)
    if ok:
        await render_farm_screen(cb, cb.from_user.id, last_log="Проверка пройдена.")
    else:
        await render_macro_screen(cb, cb.from_user.id, note=msg)


@router.callback_query(F.data.startswith("farm:hit:"))
async def cb_farm_hit(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, b_id, idx_s, hits_s = cb.data.split(":")
    ok, msg, res = await hit_biome_target(cb.from_user.id, b_id, int(idx_s), int(hits_s))
    if not ok:
        if res.get("macro"):
            await render_macro_screen(cb, cb.from_user.id)
        await cb.answer(msg, show_alert=False)
        return
    ex_s = (" | " + "; ".join(res["extra"])) if res.get("extra") else ""
    log = f"{msg} | +{fmt_num(res['cur_amt'])}{res['cur_ico']}" + (f" +{fmt_num(res['gems'])}💎" if res["gems"] else "") + ex_s
    await render_farm_screen(cb, cb.from_user.id, last_log=log)
    await cb.answer(f"+{fmt_num(res['cur_amt'])}{res['cur_ico']}" + (f" +{fmt_num(res['gems'])}💎" if res["gems"] else ""), show_alert=False)


@router.callback_query(F.data.startswith("farm:gold:"))
async def cb_farm_gold(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    b_id = cb.data.split(":")[2]
    ok, msg, _ = await claim_golden_surprise_chest(cb.from_user.id, b_id)
    await cb.answer(msg, show_alert=True)
    await render_farm_screen(cb, cb.from_user.id, last_log=msg if ok else None)


@router.callback_query(F.data.startswith("farm:boss:"))
async def cb_farm_boss(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    b_id = cb.data.split(":")[2]
    ok, msg, res = await hit_biome_boss_chest(cb.from_user.id, b_id)
    if not ok:
        if res.get("macro"):
            await render_macro_screen(cb, cb.from_user.id)
        await cb.answer(msg, show_alert=False)
        return
    ex_s = (" | " + "; ".join(res["extra"])) if res.get("extra") else ""
    log = f"{msg} | +{fmt_num(res['rew'])}{res['cur_ico']}, +{fmt_num(res['gems'])}💎{ex_s}"
    await render_farm_screen(cb, cb.from_user.id, last_log=log)
    await cb.answer(msg, show_alert=bool(res.get("broken")))


@router.callback_query(F.data.startswith("farm:afk_start:"))
async def cb_afk_start(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    b_id = cb.data.split(":")[2]
    await db.update_user(cb.from_user.id, afk_biome=b_id, afk_started_at=int(time.time()))
    await render_farm_screen(cb, cb.from_user.id, last_log=f"AFK-фарм запущен (до {config.AFK_MAX_MINUTES}м).")
    await cb.answer("AFK запущен")


@router.callback_query(F.data == "farm:afk_claim")
async def cb_afk_claim(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    ok, msg, res = await claim_afk_farm(cb.from_user.id)
    if not ok:
        await cb.answer(msg, show_alert=True)
        return
    log = f"{msg}: +{fmt_num(res['rew'])}{res['cur_ico']}, +{fmt_num(res['gems'])}💎"
    await render_farm_screen(cb, cb.from_user.id, last_log=log)
    await cb.answer(log, show_alert=True)


# -------------------- СЕРВЕРНЫЙ БОСС --------------------

async def render_server_boss(target: Union[Message, CallbackQuery], uid: int, last_log: str = "") -> None:
    boss = await db.get_active_server_boss()
    if not boss:
        await send_rich_screen(target, [
            blk_paragraph(rt_bold("Серверный Босс")),
            blk_paragraph(rt_italic("Сейчас активного босса нет.")),
            blk_buttons([btn_cb("К фарму", "farm:home", style="primary")]),
        ])
        return
    now = int(time.time())
    left = max(0, int(boss["expires_at"]) - now)
    top = await db.get_server_boss_top(int(boss["id"]), 5)
    hname = PETS.get(str(boss["huge_id"]), {}).get("name", "Huge Cat")

    t_rows = [
        [rt_bold("HP"), f"{make_hp_bar(boss['cur_hp'], boss['max_hp'], 7)} {fmt_num(boss['cur_hp'])}/{fmt_num(boss['max_hp'])}"],
        [rt_bold("Осталось"), fmt_left(left)],
        [rt_bold("Награда"), f"Топ-1: {fmt_num(int(boss['reward_gems'] * 1.8))}💎, шанс на {hname}"],
    ]
    top_rows = [
        [f"#{i}", str(r.get("full_name") or r["user_id"])[:16], (fmt_num(r["damage"]), "right")]
        for i, r in enumerate(top, 1)
    ] or [["-", "Пока нет ударов", "0"]]

    blocks: List[Dict[str, Any]] = [blk_paragraph(rt_bold(f"👹 {boss['name']}"))]
    if last_log:
        blocks.append(blk_paragraph(rt_italic(last_log)))
    blocks.extend([
        blk_table(t_rows),
        blk_table(top_rows, headers=["#", "Игрок", "Урон"]),
        blk_buttons([
            btn_cb("Ударить (КД 10с)", "sboss:hit", style="danger"),
            btn_cb("Обновить", "sboss:view"),
        ]),
        blk_buttons([btn_cb("К фарму", "farm:home", style="primary")]),
    ])
    await send_rich_screen(target, blocks)


@router.callback_query(F.data == "sboss:view")
async def cb_sboss_view(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_server_boss(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data == "sboss:hit")
async def cb_sboss_hit(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    ok, msg, res = await hit_server_boss(cb.from_user.id)
    await cb.answer(msg, show_alert=bool(not ok or res.get("killed")))
    await render_server_boss(cb, cb.from_user.id, last_log=msg if ok else "")


# -------------------- 3 МИРА И БИОМЫ (SPAWN / FANTASY / TECH Ч.1) --------------------

async def render_biomes_screen(target: Union[Message, CallbackQuery], uid: int, world: str = "spawn") -> None:
    if world not in ("spawn", "fantasy", "tech"):
        world = "spawn"
    u = await db.get_user(uid)
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    cur_b = str(u.get("current_biome") or "town")
    dom_on = int(u.get("dominus_gate") or 0) == 1
    hgate_on = int(u.get("heaven_gate") or 0) == 1
    fant_on = int(u.get("fantasy_unlocked") or 0) == 1
    tech_on = int(u.get("tech_unlocked") or 0) == 1

    w_lbl = {"spawn": "Spawn World", "fantasy": "Fantasy World", "tech": "🤖 Tech World (ч.1)"}[world]
    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🗺 Миры | {w_lbl}")),
        blk_paragraph(
            f"💰 {fmt_num(u['coins'])} | 🌟 {fmt_num(u['fantasy_coins'])} | ⚙️ {fmt_num(u.get('tech_coins') or 0)} | 💎 {fmt_num(u['diamonds'])}"
        ),
        blk_buttons([
            btn_cb("Spawn (9)", "biomes:world:spawn", style="primary" if world == "spawn" else None),
            btn_cb(f"Fantasy (7){' 🔒' if not fant_on else ''}", "biomes:world:fantasy", style="danger" if world == "fantasy" else None),
            btn_cb(f"🤖 Tech (4){' 🔒' if not tech_on else ''}", "biomes:world:tech", style="success" if world == "tech" else None),
        ]),
    ]

    if world == "fantasy" and not fant_on:
        has_cave = "cave" in unlocked
        blocks.append(blk_table([
            [rt_bold("Пушка в Fantasy"), f"{fmt_num(FANTASY_CANNON_COST_COINS)} 💰"],
            [rt_bold("Условие"), "Cave открыт" if has_cave else "Нужно открыть Cave"],
            [rt_bold("Острова"), "Enchanted, Ancient, Samurai, Candy, Haunted, Hell, Heaven"],
        ]))
        blocks.append(blk_buttons([
            btn_cb(f"Открыть Fantasy ({fmt_num(FANTASY_CANNON_COST_COINS)}💰)", "biomes:unlock_fant", style="success" if has_cave else "danger"),
        ]))
    elif world == "tech" and not tech_on:
        has_heaven = "heaven" in unlocked
        blocks.append(blk_table([
            [rt_bold("🚀 Вход в Tech World"), f"{fmt_num(TECH_ENTRY_COST_FCOINS)} 🌟 Fantasy Coins"],
            [rt_bold("Условие"), "Heaven Island открыт" if has_heaven else "Нужно открыть ☁️ Heaven Island"],
            [rt_bold("Что внутри ч.1"), "Tech Entry, Tech City, Dark Tech (🟣 Dark Matter!), Steampunk"],
        ]))
        blocks.append(blk_buttons([
            btn_cb(f"🚀 Открыть Tech World ({fmt_num(TECH_ENTRY_COST_FCOINS)}🌟)", "biomes:unlock_tech", style="success" if has_heaven else "danger"),
        ]))
    else:
        blist = TECH_BIOMES if world == "tech" else (FANTASY_BIOMES if world == "fantasy" else SPAWN_BIOMES)
        cur_ico = "⚙️" if world == "tech" else ("🌟" if world == "fantasy" else "💰")
        t_rows = []
        btn_rows: List[Dict[str, Any]] = []
        buf: List[Dict[str, Any]] = []
        for b in blist:
            bid = b["id"]
            is_u = bid in unlocked
            is_cur = bid == cur_b
            st = "Здесь" if is_cur else ("Открыт" if is_u else f"🔒 {fmt_num(b['cost'])}{cur_ico}")
            t_rows.append([rt_bold(f"{b['ico']} {b['name']}"), st, b["facility"][:26]])
            short_nm = b["name"][:11]
            if is_u:
                buf.append(btn_cb(f"{'• ' if is_cur else ''}{short_nm}", f"biomes:go:{bid}", style="success" if is_cur else None))
            else:
                buf.append(btn_cb(f"🔒 {short_nm} ({fmt_num(b['cost'])})", f"biomes:buy:{bid}", style="danger"))
            if len(buf) == 3:
                btn_rows.append(blk_buttons(buf))
                buf = []
        if buf:
            btn_rows.append(blk_buttons(buf))

        if world == "spawn":
            t_rows.append([rt_bold("👑 Dominus Gate"), "Открыты" if dom_on else f"🔒 {fmt_num(DOMINUS_GATE_COST_GEMS)}💎", "Dominus Egg (1B 💰)"])
        elif world == "fantasy":
            t_rows.append([rt_bold("☁️ Heaven Gate"), "Открыты" if hgate_on else f"🔒 {fmt_num(HEAVEN_GATE_COST_GEMS)}💎", "Нужен для Heaven Island"])

        blocks.append(blk_table(t_rows, headers=["Биом", "Статус", "Объект"]))
        blocks.extend(btn_rows)
        if world == "spawn" and not dom_on:
            blocks.append(blk_buttons([btn_cb(f"Открыть Dominus Gate ({fmt_num(DOMINUS_GATE_COST_GEMS)}💎)", "biomes:dom", style="danger")]))
        if world == "fantasy" and not hgate_on:
            blocks.append(blk_buttons([btn_cb(f"☁️ Открыть Heaven Gate ({fmt_num(HEAVEN_GATE_COST_GEMS)}💎)", "biomes:hgate", style="danger")]))

    blocks.append(blk_buttons([btn_cb("К фарму", "farm:home", style="success")]))
    await send_rich_screen(target, blocks)


@router.message(F.text == "🗺 Миры и Биомы")
@router.message(Command("biomes", "worlds"))
async def msg_biomes(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    u = await db.get_user(m.from_user.id)
    w = BIOME_MAP.get(u["current_biome"], BIOME_MAP["town"])["world"]
    await render_biomes_screen(m, m.from_user.id, w)


@router.callback_query(F.data.startswith("biomes:world:"))
async def cb_biomes_world(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_biomes_screen(cb, cb.from_user.id, cb.data.split(":")[2])
    await cb.answer()


@router.callback_query(F.data == "biomes:home")
async def cb_biomes_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_biomes_screen(cb, cb.from_user.id, "spawn")
    await cb.answer()


@router.callback_query(F.data.startswith("biomes:go:"))
async def cb_biomes_go(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    bid = cb.data.split(":")[2]
    u = await db.get_user(cb.from_user.id)
    if bid not in set(parse_json_list(u.get("unlocked_biomes_json"))):
        await cb.answer("Сначала купите этот биом.", show_alert=True)
        return
    await db.update_user(cb.from_user.id, current_biome=bid)
    await render_farm_screen(cb, cb.from_user.id, last_log=f"Переход в {BIOME_MAP[bid]['name']}.")
    await cb.answer(BIOME_MAP[bid]["name"])


@router.callback_query(F.data.startswith("biomes:buy:"))
async def cb_biomes_buy(cb: CallbackQuery, bot: Bot) -> None:
    touch_player(cb.from_user.id)
    bid = cb.data.split(":")[2]
    b = BIOME_MAP.get(bid)
    if not b:
        return
    uid = cb.from_user.id
    u = await db.get_user(uid)
    unlocked = parse_json_list(u.get("unlocked_biomes_json"))
    if bid in unlocked:
        await db.update_user(uid, current_biome=bid)
        await render_biomes_screen(cb, uid, b["world"])
        await cb.answer("Уже открыт")
        return

    order = TECH_ORDER if b["world"] == "tech" else (FANTASY_ORDER if b["world"] == "fantasy" else SPAWN_ORDER)
    idx = order.index(bid)
    if idx > 0 and order[idx - 1] not in unlocked:
        prev_b = BIOME_MAP[order[idx - 1]]
        await cb.answer(f"Сначала откройте {prev_b['name']}.", show_alert=True)
        return

    if bid == "heaven" and int(u.get("heaven_gate") or 0) != 1:
        await cb.answer(f"Сначала откройте ☁️ Heaven Gate ({fmt_num(HEAVEN_GATE_COST_GEMS)} 💎).", show_alert=True)
        return

    cur_k = str(b["cur"])
    cur_ico = "⚙️" if cur_k == "tech_coins" else ("🌟" if cur_k == "fantasy_coins" else "💰")
    if int(u.get(cur_k) or 0) < b["cost"]:
        await cb.answer(f"Не хватает {fmt_num(b['cost'])} {cur_ico}.", show_alert=True)
        return

    unlocked.append(bid)
    if cur_k == "tech_coins":
        await db.add_currency(uid, tech_coins=-b["cost"])
    elif cur_k == "fantasy_coins":
        await db.add_currency(uid, fantasy_coins=-b["cost"])
    else:
        await db.add_currency(uid, coins=-b["cost"])
    await db.update_user(uid, unlocked_biomes_json=json.dumps(unlocked), current_biome=bid)
    await db.log_player(uid, "biome", f"Открыл биом {b['name']}")

    # Активация реферала при открытии Forest!
    ref_msg = ""
    if bid == "forest":
        referrer_id = await db.activate_referral_if_needed(uid)
        if referrer_id:
            ref_msg = " (+2 500💎 бонус приглашения!)"
            try:
                await bot.send_message(
                    referrer_id,
                    f"🤝 <b>Ваш друг {u['full_name']} открыл 🌲 Forest!</b>\nВам начислено <b>+3 000 💎</b> и <b>+5% Friends Boost</b>!",
                    parse_mode="HTML",
                )
            except Exception:
                pass

    await cb.answer(f"Открыт биом {b['name']}{ref_msg}", show_alert=True)
    await render_biomes_screen(cb, uid, b["world"])


@router.callback_query(F.data == "biomes:unlock_fant")
async def cb_biomes_unlock_fant(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    u = await db.get_user(uid)
    if int(u.get("fantasy_unlocked") or 0) == 1:
        await render_biomes_screen(cb, uid, "fantasy")
        await cb.answer("Уже открыт")
        return
    unlocked = parse_json_list(u.get("unlocked_biomes_json"))
    if "cave" not in unlocked:
        await cb.answer("Сначала откройте Cave.", show_alert=True)
        return
    if int(u["coins"]) < FANTASY_CANNON_COST_COINS:
        await cb.answer(f"Нужно {fmt_num(FANTASY_CANNON_COST_COINS)} 💰.", show_alert=True)
        return
    if "enchanted" not in unlocked:
        unlocked.append("enchanted")
    await db.add_currency(uid, coins=-FANTASY_CANNON_COST_COINS)
    await db.update_user(uid, fantasy_unlocked=1, unlocked_biomes_json=json.dumps(unlocked), current_biome="enchanted")
    await db.inc_stat_and_quest(uid, "fantasy", 1)
    await sync_team_power_cache(uid)
    await db.log_player(uid, "biome", "Открыл Fantasy World")
    await cb.answer("Fantasy World открыт!", show_alert=True)
    await render_biomes_screen(cb, uid, "fantasy")


@router.callback_query(F.data == "biomes:unlock_tech")
async def cb_biomes_unlock_tech(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    u = await db.get_user(uid)
    if int(u.get("tech_unlocked") or 0) == 1:
        await render_biomes_screen(cb, uid, "tech")
        await cb.answer("Уже открыт")
        return
    unlocked = parse_json_list(u.get("unlocked_biomes_json"))
    if "heaven" not in unlocked:
        await cb.answer("Сначала откройте ☁️ Heaven Island.", show_alert=True)
        return
    if int(u.get("fantasy_coins") or 0) < TECH_ENTRY_COST_FCOINS:
        await cb.answer(f"Нужно {fmt_num(TECH_ENTRY_COST_FCOINS)} 🌟 Fantasy Coins.", show_alert=True)
        return
    if "tech_entry" not in unlocked:
        unlocked.append("tech_entry")
    await db.add_currency(uid, fantasy_coins=-TECH_ENTRY_COST_FCOINS)
    await db.update_user(uid, tech_unlocked=1, unlocked_biomes_json=json.dumps(unlocked), current_biome="tech_entry")
    await db.inc_stat_and_quest(uid, "tech", 1)
    await sync_team_power_cache(uid)
    await db.log_player(uid, "biome", "Открыл 🤖 Tech World")
    await cb.answer("🚀🤖 Добро пожаловать в Tech World!", show_alert=True)
    await render_biomes_screen(cb, uid, "tech")


@router.callback_query(F.data == "biomes:dom")
async def cb_biomes_dom(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    u = await db.get_user(uid)
    if int(u.get("dominus_gate") or 0) == 1:
        await cb.answer("Уже открыты")
        return
    if int(u["diamonds"]) < DOMINUS_GATE_COST_GEMS:
        await cb.answer(f"Нужно {fmt_num(DOMINUS_GATE_COST_GEMS)} 💎.", show_alert=True)
        return
    await db.add_currency(uid, diamonds=-DOMINUS_GATE_COST_GEMS)
    await db.update_user(uid, dominus_gate=1)
    await db.log_player(uid, "biome", "Открыл Dominus Gate (100K 💎)")
    await cb.answer("Dominus Gate открыты.", show_alert=True)
    await render_biomes_screen(cb, uid, "spawn")


@router.callback_query(F.data == "biomes:hgate")
async def cb_biomes_hgate(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    u = await db.get_user(uid)
    if int(u.get("heaven_gate") or 0) == 1:
        await cb.answer("Уже открыты")
        return
    if "hell" not in set(parse_json_list(u.get("unlocked_biomes_json"))):
        await cb.answer("Сначала откройте 🔥 Hell Island.", show_alert=True)
        return
    if int(u["diamonds"]) < HEAVEN_GATE_COST_GEMS:
        await cb.answer(f"Нужно {fmt_num(HEAVEN_GATE_COST_GEMS)} 💎.", show_alert=True)
        return
    await db.add_currency(uid, diamonds=-HEAVEN_GATE_COST_GEMS)
    await db.update_user(uid, heaven_gate=1)
    await db.log_player(uid, "biome", "Открыл Heaven Gate (500K 💎)")
    await cb.answer("☁️ Heaven Gate открыты!", show_alert=True)
    await render_biomes_screen(cb, uid, "fantasy")


# -------------------- ТОПЫ (вкл. ⚙️ Tech Coins) И РАНГИ --------------------

async def render_leaderboard(target: Union[Message, CallbackQuery], mode: str = "power") -> None:
    titles = {
        "coins":    ("Топ-10 по монетам", "💰"),
        "diamonds": ("Топ-10 по гемам", "💎"),
        "power":    ("Топ-10 по силе", "⚡"),
        "fantasy":  ("Топ-10 Fantasy Coins", "🌟"),
        "tech":     ("Топ-10 Tech Coins", "⚙️"),
        "huges":    ("Топ-10 по Huge", "👑"),
    }
    title, unit = titles.get(mode, titles["power"])
    rows_db = await db.get_top_users(mode, 10)
    meds = ["🥇", "🥈", "🥉"]
    t_rows = []
    for i, r in enumerate(rows_db, 1):
        m = meds[i - 1] if i <= 3 else f"#{i}"
        vip = "[VIP] " if "vip" in parse_json_list(r.get("gamepasses_json")) else ""
        nm = f"{vip}{str(r.get('full_name') or r['user_id'])}"[:20]
        t_rows.append([rt_bold(m), nm, (f"{fmt_num(r['val'])} {unit}", "right")])
    if not t_rows:
        t_rows.append(["-", "Пока пусто", "0"])

    blocks = [
        blk_paragraph(rt_bold(f"🏆 {title}")),
        blk_table(t_rows, headers=["#", "Игрок", "Результат"]),
        blk_buttons([
            btn_cb("Монеты", "lb:coins", style="success" if mode == "coins" else None),
            btn_cb("Гемы", "lb:diamonds", style="primary" if mode == "diamonds" else None),
            btn_cb("Сила", "lb:power", style="danger" if mode == "power" else None),
        ]),
        blk_buttons([
            btn_cb("Fantasy", "lb:fantasy", style="primary" if mode == "fantasy" else None),
            btn_cb("⚙️ Tech", "lb:tech", style="success" if mode == "tech" else None),
            btn_cb("Huge", "lb:huges", style="primary" if mode == "huges" else None),
        ]),
        blk_buttons([btn_cb("🎁 Ранги и VIP", "rank:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_rank_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    earned = int(u.get("total_earned") or 0)
    cur_r, nxt_r = get_rank_for_score(earned)
    now = int(time.time())
    cd_left = max(0, (int(u.get("last_rank_claim") or 0) + config.RANK_REWARD_COOLDOWN_SEC) - now)
    vip_on = has_gp(u, "vip")
    vip_cd = max(0, (int(u.get("last_vip_claim") or 0) + config.VIP_CHEST_COOLDOWN_SEC) - now)

    info_rows = [
        [rt_bold("Ранг"), f"{cur_r['ico']} {cur_r['name']}"],
        [rt_bold("Следующий"), f"{nxt_r['ico']} {nxt_r['name']} ({fmt_num(nxt_r['need'])})" if nxt_r else "Максимальный"],
        [rt_bold("Rank Chest (6ч)"), f"+{fmt_num(cur_r['coins'])}💰 | +{fmt_num(cur_r['gems'])}💎 | +{cur_r['boosts']} буст"],
        [rt_bold("Статус"), "Готов" if cd_left <= 0 else fmt_left(cd_left)],
        [rt_bold("VIP сундук (4ч)"), ("Готов (2.5K💎)" if vip_cd <= 0 else fmt_left(vip_cd)) if vip_on else "Нужен VIP"],
    ]
    blocks = [
        blk_paragraph(rt_bold("🏆 Ранги и сундуки")),
        blk_table(info_rows),
        blk_buttons([
            btn_cb("Забрать Rank" if cd_left <= 0 else f"Rank ({fmt_left(cd_left)})", "rank:claim", style="success" if cd_left <= 0 else None),
            btn_cb("VIP сундук" if vip_on else "Купить VIP", "rank:vip" if vip_on else "gp:home", style="danger" if (vip_on and vip_cd <= 0) else None),
        ]),
        blk_buttons([
            btn_cb("Топ Монет", "lb:coins", style="primary"),
            btn_cb("Топ Гемов", "lb:diamonds", style="primary"),
            btn_cb("Топ Силы", "lb:power", style="danger"),
        ]),
    ]
    await send_rich_screen(target, blocks)


@router.message(F.text == "🏆 Топы и Ранги")
@router.message(Command("top", "ranks"))
async def msg_top_ranks(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await sync_team_power_cache(m.from_user.id)
    await render_leaderboard(m, "power")


@router.callback_query(F.data.startswith("lb:"))
async def cb_lb(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_leaderboard(cb, cb.data.split(":")[1])
    await cb.answer()


@router.callback_query(F.data == "rank:home")
async def cb_rank_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_rank_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data == "rank:claim")
async def cb_rank_claim(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    u = await db.get_user(uid)
    now = int(time.time())
    cd_left = (int(u.get("last_rank_claim") or 0) + config.RANK_REWARD_COOLDOWN_SEC) - now
    if cd_left > 0:
        await cb.answer(f"Готов через {fmt_left(cd_left)}", show_alert=True)
        return
    cur_r, _ = get_rank_for_score(int(u.get("total_earned") or 0))
    await db.update_user(uid, last_rank_claim=now)
    await db.add_currency(uid, coins=cur_r["coins"], diamonds=cur_r["gems"], earned=cur_r["coins"])
    for _ in range(cur_r["boosts"]):
        await db.add_boost(uid, random.choice(list(BOOSTS_META.keys())), 1)
    await cb.answer(f"Получено: +{fmt_num(cur_r['coins'])}💰, +{fmt_num(cur_r['gems'])}💎, +{cur_r['boosts']} буст", show_alert=True)
    await render_rank_screen(cb, uid)


@router.callback_query(F.data == "rank:vip")
async def cb_rank_vip(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    u = await db.get_user(uid)
    if not has_gp(u, "vip"):
        await cb.answer("Нужен VIP Gamepass.", show_alert=True)
        return
    now = int(time.time())
    cd = (int(u.get("last_vip_claim") or 0) + config.VIP_CHEST_COOLDOWN_SEC) - now
    if cd > 0:
        await cb.answer(f"Готов через {fmt_left(cd)}", show_alert=True)
        return
    gems_w = 2_500
    await db.update_user(uid, last_vip_claim=now)
    await db.add_currency(uid, diamonds=gems_w)
    await db.add_boost(uid, random.choice(list(BOOSTS_META.keys())), 1)
    await cb.answer(f"VIP сундук: +{fmt_num(gems_w)}💎 и +1 буст", show_alert=True)
    await render_rank_screen(cb, uid)


# -------------------- БУСТЫ, КВЕСТЫ И 57 ДОСТИЖЕНИЙ --------------------

async def render_achievements_screen(
    target: Union[Message, CallbackQuery],
    uid: int,
    cat: str = "eggs",
    page: int = 0,
) -> None:
    valid_cats = [k for k, _ in ACH_CATEGORIES]
    if cat not in valid_cats:
        cat = "eggs"

    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    done = set(parse_json_list(u.get("achievements_json")))
    inv_b, eq_b = get_ach_passive_bonuses(u)

    ready_by_cat: Dict[str, int] = {k: 0 for k in valid_cats}
    total_ready = 0
    for ach in ACHIEVEMENTS:
        if ach["id"] not in done and get_ach_progress_val(u, ach["stat"], all_pets) >= int(ach["target"]):
            ready_by_cat[ach["cat"]] += 1
            total_ready += 1

    cat_items = [a for a in ACHIEVEMENTS if a["cat"] == cat]
    per = 7
    tp = max(1, (len(cat_items) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = cat_items[page * per : (page + 1) * per]

    t_rows = []
    claim_btns: List[Dict[str, Any]] = []
    for ach in chunk:
        aid = ach["id"]
        is_d = aid in done
        have = get_ach_progress_val(u, ach["stat"], all_pets)
        tgt = int(ach["target"])
        d_ico, d_lbl = ACH_DIFFICULTIES.get(ach["diff"], ("🔵", "Easy"))
        st = "✅" if is_d else ("🎁" if have >= tgt else f"{min(have, tgt)}/{tgt}")
        t_rows.append([
            rt_bold(f"{d_ico} {ach['name']} ({d_lbl})"),
            st,
            fmt_ach_reward(ach),
        ])
        if (not is_d) and have >= tgt:
            claim_btns.append(btn_cb(f"🎁 {ach['name'][:16]}", f"ach:cl:{aid}:{cat}:{page}", style="success"))

    bonus_parts: List[str] = []
    if inv_b:
        bonus_parts.append(f"+{inv_b}🎒 инв.")
    if eq_b:
        bonus_parts.append(f"+{eq_b}🐾 слот")
    bonus_line = (" | Бонусы: " + ", ".join(bonus_parts)) if bonus_parts else ""
    cat_title = dict(ACH_CATEGORIES).get(cat, cat)

    cat_btns = [
        btn_cb(
            f"{lbl}{' ●' if ready_by_cat[k] > 0 else ''}",
            f"ach:cat:{k}:0",
            style="primary" if k == cat else ("success" if ready_by_cat[k] > 0 else None),
        )
        for k, lbl in ACH_CATEGORIES
    ]

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🏅 Достижения ({len(done)}/{len(ACHIEVEMENTS)}) | {cat_title}")),
        blk_paragraph(f"Готово к сбору: {total_ready}{bonus_line}"),
        blk_buttons([
            btn_cb("Бусты", "bkq:tab:boosts"),
            btn_cb("Квесты", "bkq:tab:quests"),
            btn_cb("Достижения", "ach:cat:eggs:0", style="danger"),
        ]),
        blk_buttons(cat_btns[:3]),
        blk_buttons(cat_btns[3:]),
        blk_table(t_rows, headers=["Достижение", "Прогресс", "Награда"]),
    ]

    if total_ready > 0:
        blocks.append(blk_buttons([
            btn_cb(f"🎁 Забрать все готовые ({total_ready})", f"ach:clall:{cat}:{page}", style="success"),
        ]))
    if claim_btns:
        blocks.append(blk_buttons(claim_btns[:2]))
        if len(claim_btns) > 2:
            blocks.append(blk_buttons(claim_btns[2:4]))

    if tp > 1:
        nav: List[Dict[str, Any]] = []
        if page > 0:
            nav.append(btn_cb("⬅️", f"ach:cat:{cat}:{page - 1}"))
        nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
        if page < tp - 1:
            nav.append(btn_cb("➡️", f"ach:cat:{cat}:{page + 1}"))
        blocks.append(blk_buttons(nav))

    blocks.append(blk_buttons([btn_cb("К фарму", "farm:home"), btn_cb("Профиль", "gp:prof")]))
    await send_rich_screen(target, blocks)


async def render_boosts_hub(target: Union[Message, CallbackQuery], uid: int, tab: str = "boosts") -> None:
    if tab == "ach":
        await render_achievements_screen(target, uid, "eggs", 0)
        return

    blocks: List[Dict[str, Any]] = [
        blk_buttons([
            btn_cb("Бусты", "bkq:tab:boosts", style="primary" if tab == "boosts" else None),
            btn_cb("Квесты", "bkq:tab:quests", style="success" if tab == "quests" else None),
            btn_cb("Достижения", "ach:cat:eggs:0"),
        ])
    ]

    if tab == "boosts":
        bmap = await db.get_boosts(uid)
        now = int(time.time())
        t_rows = []
        b_btns: List[Dict[str, Any]] = []
        for bk, meta in BOOSTS_META.items():
            st = bmap.get(bk, {"qty": 0, "active_until": 0})
            left = max(0, st["active_until"] - now)
            t_rows.append([rt_bold(meta["name"]), f"{st['qty']} шт.", fmt_left(left) if left > 0 else "выкл"])
            b_btns.append(btn_cb(f"{meta['name'].split()[0]} ({st['qty']})", f"boost:use:{bk}", style="success" if st["qty"] > 0 else None))
        blocks.insert(0, blk_paragraph(rt_bold("🧪 Бусты (боевые по 10м, удача аддитивна)")))
        blocks.append(blk_table(t_rows, headers=["Буст", "Запас", "Таймер"]))
        blocks.append(blk_buttons(b_btns[:2]))
        blocks.append(blk_buttons(b_btns[2:]))
    else:
        qst = await db.get_daily_quests_state(uid)
        t_rows = []
        q_btns: List[Dict[str, Any]] = []
        for qk, sk, tgt, title, rg, rb in DAILY_QUESTS:
            val, cl = qst.get(sk, (0, False))
            st = "Сдан" if cl else ("Готов" if val >= tgt else f"{val}/{tgt}")
            b_s = f" +{rb}🧪" if rb > 0 else ""
            t_rows.append([rt_bold(title), st, f"+{fmt_num(rg)}💎{b_s}"])
            if (not cl) and val >= tgt:
                q_btns.append(btn_cb(f"Сдать: {title[:16]}", f"bkq:qcl:{qk}", style="success"))
        blocks.insert(0, blk_paragraph(rt_bold("Квесты дня")))
        blocks.append(blk_table(t_rows, headers=["Задание", "Статус", "Награда"]))
        if q_btns:
            blocks.append(blk_buttons(q_btns[:2]))
            if len(q_btns) > 2:
                blocks.append(blk_buttons(q_btns[2:]))

    blocks.append(blk_buttons([
        btn_cb("🔥 Daily Streak", "strk:home", style="danger"),
        btn_cb("🎁 Free Gifts", "gft:home", style="success"),
        btn_cb("К фарму", "farm:home"),
    ]))
    await send_rich_screen(target, blocks)


@router.message(F.text == "🧪 Бусты / Квесты")
@router.message(Command("boosts", "quests"))
async def msg_bkq(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_boosts_hub(m, m.from_user.id, "quests" if "quests" in (m.text or "") else "boosts")


@router.message(Command("achievements", "ach"))
async def cmd_achievements(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_achievements_screen(m, m.from_user.id, "eggs", 0)


@router.callback_query(F.data.startswith("bkq:tab:"))
async def cb_bkq_tab(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_boosts_hub(cb, cb.from_user.id, cb.data.split(":")[2])
    await cb.answer()


@router.callback_query(F.data.startswith("boost:use:"))
async def cb_boost_use(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    bk = cb.data.split(":")[2]
    meta = BOOSTS_META.get(bk)
    if not meta:
        return
    ok, msg = await db.activate_boost(cb.from_user.id, bk, meta["dur_sec"])
    await cb.answer(msg, show_alert=not ok)
    await render_boosts_hub(cb, cb.from_user.id, "boosts")


@router.callback_query(F.data.startswith("bkq:qcl:"))
async def cb_bkq_qcl(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, msg = await claim_daily_quest(cb.from_user.id, cb.data.split(":")[2])
    await cb.answer(msg, show_alert=True)
    await render_boosts_hub(cb, cb.from_user.id, "quests")


@router.callback_query(F.data.startswith("ach:cat:"))
async def cb_ach_cat(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, cat, p_s = cb.data.split(":")
    await render_achievements_screen(cb, cb.from_user.id, cat, int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("ach:cl:"))
async def cb_ach_claim_one(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, aid, cat, p_s = cb.data.split(":")
    _, msg = await claim_achievement(cb.from_user.id, aid)
    await cb.answer(msg, show_alert=True)
    await render_achievements_screen(cb, cb.from_user.id, cat, int(p_s))


@router.callback_query(F.data.startswith("ach:clall:"))
async def cb_ach_claim_all(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, cat, p_s = cb.data.split(":")
    _, msg = await claim_all_achievements(cb.from_user.id, None)
    await cb.answer(msg, show_alert=True)
    await render_achievements_screen(cb, cb.from_user.id, cat, int(p_s))


@router.callback_query(F.data.startswith("bkq:acl:"))
async def cb_bkq_acl(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, msg = await claim_achievement(cb.from_user.id, cb.data.split(":")[2])
    await cb.answer(msg, show_alert=True)
    await render_achievements_screen(cb, cb.from_user.id, "eggs", 0)


# -------------------- ПРОФИЛЬ, УВЕДОМЛЕНИЯ И ПРОМОКОДЫ --------------------

async def render_profile_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    ref_s = await db.get_ref_summary(uid)
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets, ref_active=ref_s["active"])
    pwr = await sync_team_power_cache(uid)
    huges = sum(1 for p in all_pets if p["pet_id"].startswith("huge_"))
    rk, _ = get_rank_for_score(int(u["total_earned"]))
    vip_tag = "[VIP] " if bon["has_vip"] else ""
    notif_on = int(u.get("notify_enabled") if u.get("notify_enabled") is not None else 1) == 1

    blocks = [
        blk_paragraph(rt_bold(f"👤 {vip_tag}{u['full_name']}")),
        blk_table([
            [rt_bold("Ранг"), f"{rk['ico']} {rk['name']}"],
            [rt_bold("Валюты"), f"💰 {fmt_num(u['coins'])} | 🌟 {fmt_num(u['fantasy_coins'])} | ⚙️ {fmt_num(u.get('tech_coins') or 0)}"],
            [rt_bold("Diamonds"), f"💎 {fmt_num(u['diamonds'])}"],
            [rt_bold("Сила команды"), f"{fmt_num(pwr)} ({sum(1 for p in all_pets if p['equipped'] and not p.get('plaza_lot_id'))}/{bon['equip_slots']})"],
            [rt_bold("Питомцы / Друзья"), f"{len(all_pets)}/{bon['inv_cap']} (Huge: {huges}) | Friends +{ref_s['boost_pct']}%"],
            [rt_bold("Удача / GP / Индекс"), f"🍀 x{bon['luck_mult']:g} | {len(bon['gamepasses'])}/13 | {col_cnt}"],
        ]),
        blk_buttons([
            btn_cb("🏦 Банк", "bnk:home", style="primary"),
            btn_cb("🤝 Рефералы", "ref:home", style="success"),
            btn_cb("🔥 Daily Streak", "strk:home", style="danger"),
        ]),
        blk_buttons([
            btn_cb("Промокод", "promo:ask", style="primary"),
            btn_cb("🎁 Free Gifts", "gft:home"),
            btn_cb("🔔 Увед.: " + ("ВКЛ" if notif_on else "ВЫКЛ"), "prof:notif"),
        ]),
        blk_buttons([
            btn_cb("🏅 Достижения", "ach:cat:eggs:0"),
            btn_cb("📖 Индекс", "idx:0"),
            btn_cb("📰 Обновления", "ulog:list"),
        ]),
    ]
    await send_rich_screen(target, blocks)


@router.message(F.text == "👤 Профиль")
@router.message(Command("profile"))
async def msg_profile(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_profile_screen(m, m.from_user.id)


@router.callback_query(F.data == "prof:notif")
async def cb_prof_notif(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    u = await db.get_user(cb.from_user.id)
    cur = int(u.get("notify_enabled") if u.get("notify_enabled") is not None else 1)
    nxt = 0 if cur == 1 else 1
    await db.update_user(cb.from_user.id, notify_enabled=nxt)
    await cb.answer("🔔 Уведомления (Dark Matter) ВКЛЮЧЕНЫ" if nxt else "🔕 Уведомления выключены")
    await render_profile_screen(cb, cb.from_user.id)


@router.callback_query(F.data == "promo:ask")
async def cb_promo_ask(cb: CallbackQuery, state: FSMContext) -> None:
    touch_player(cb.from_user.id)
    await state.set_state(PromoFSM.waiting_code)
    await cb.message.answer("Введите промокод:")
    await cb.answer()


@router.message(Command("promo"))
async def cmd_promo(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    parts = (m.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await state.set_state(PromoFSM.waiting_code)
        await m.answer("Введите промокод:")
        return
    _, msg = await db.redeem_promo(m.from_user.id, parts[1])
    await m.answer(msg)


@router.message(PromoFSM.waiting_code)
async def fsm_promo_code(m: Message, state: FSMContext) -> None:
    await state.clear()
    _, msg = await db.redeem_promo(m.from_user.id, m.text or "")
    await m.answer(msg)
