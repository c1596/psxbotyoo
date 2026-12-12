"""Главное меню v2.0, Фарм с HP-барами и Залпом ×5, Серверный Босс, 2 мира, Топы, Квесты, Достижения и VIP."""

from __future__ import annotations

import json
import random
import time
from typing import Any, Dict, List, Optional, Union

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, KeyboardButton, Message, ReplyKeyboardMarkup

import config
from data_world import (
    ACHIEVEMENTS,
    BIOME_MAP,
    BOOSTS_META,
    DAILY_QUESTS,
    DOMINUS_GATE_COST_GEMS,
    FANTASY_BIOMES,
    FANTASY_CANNON_COST_COINS,
    FANTASY_ORDER,
    PETS,
    SPAWN_BIOMES,
    SPAWN_ORDER,
    fmt_left,
    fmt_num,
    get_rank_for_score,
)
from database import db
from engine import (
    GOLDEN_SURPRISE_READY,
    calc_team_power,
    claim_achievement,
    claim_afk_farm,
    claim_daily_quest,
    claim_golden_surprise_chest,
    get_player_bonuses,
    get_server_boosts,
    has_gp,
    hit_biome_boss_chest,
    hit_biome_target,
    hit_server_boss,
    parse_json_dict,
    parse_json_list,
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
        [KeyboardButton(text="🎫 Геймпассы"), KeyboardButton(text="🤝 Трейд")],
        [KeyboardButton(text="🧪 Бусты / Квесты"), KeyboardButton(text="👤 Профиль")],
    ]
    if is_admin:
        rows.append([KeyboardButton(text="⚙️ Админка")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True, input_field_placeholder="🐾 Pet Simulator X v2.0 — Spawn & Fantasy")


async def _server_banner_blocks() -> List[Dict[str, Any]]:
    srv = get_server_boosts()
    tags: List[str] = []
    if srv["luck"] > 1.0:
        tags.append(f"🍀 Luck x{srv['luck']:g} ({fmt_left(srv['luck_left'])})")
    if srv["coins"] > 1.0:
        tags.append(f"💰 Coins x{srv['coins']:g} ({fmt_left(srv['coins_left'])})")
    if srv["gems"] > 1.0:
        tags.append(f"💎 Gems x{srv['gems']:g} ({fmt_left(srv['gems_left'])})")
    if srv["shiny"] > 1.0:
        tags.append(f"✨ Shiny x{srv['shiny']:g} ({fmt_left(srv['shiny_left'])})")
    now = int(time.time())
    if db.cfg_int("lim_egg_active") == 1 and db.cfg_int("lim_egg_until") > now:
        tags.append(f"🩷 {db.cfg_str('lim_egg_name')} ({fmt_left(db.cfg_int('lim_egg_until') - now)})")
    if db.cfg_int("stock_huge_active") == 1 and db.cfg_int("stock_huge_left") > 0:
        tags.append(f"⏳ Stock Huge: {db.cfg_int('stock_huge_left')}/{db.cfg_int('stock_huge_total')}")
    sboss = await db.get_active_server_boss()
    if sboss:
        pct = round((int(sboss["cur_hp"]) / max(1, int(sboss["max_hp"]))) * 100, 1)
        tags.append(f"👹 {sboss['name']} ({pct}%)")
    if not tags:
        return []
    return [blk_paragraph(rt_bold("⚡ ИВЕНТ СЕРВЕРА: "), " • ".join(tags))]


# -------------------- /start --------------------

@router.message(CommandStart())
async def cmd_start(m: Message, state: FSMContext) -> None:
    await state.clear()
    uid = m.from_user.id
    touch_player(uid)
    u, is_new = await db.ensure_user(uid, m.from_user.username or "", m.from_user.full_name or "")
    await db.inc_setting("visits", 1)
    is_adm = await db.is_admin(uid)
    pwr = await sync_team_power_cache(uid)

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    cur_b = BIOME_MAP.get(u["current_biome"], BIOME_MAP["town"])
    rk, _ = get_rank_for_score(int(u["total_earned"]))
    vip_s = "[VIP] " if bon["has_vip"] else ""

    blocks = [
        *(await _server_banner_blocks()),
        blk_paragraph(rt_bold(f"🐾 Pet Simulator X ({config.BOT_VERSION}) — Spawn & Fantasy I–II")),
        blk_paragraph(
            f"Привет, {vip_s}{u['full_name']}! Ломай цели с реальным HP, бей Серверных Боссов, "
            "открывай ✨ Fantasy World, чаруй петов и собирай ",
            rt_bold("👑 Huge-питомцев"),
            "!" if not is_new else "!\n🎁 Стартовый набор: 🐱 Cat, 1 000 💰, 100 💎 и буст Triple Coins!",
        ),
        blk_table([
            [rt_bold("📍 Локация"), f"{cur_b['ico']} {cur_b['name']} ({'✨ Fantasy' if cur_b['world'] == 'fantasy' else '🌍 Spawn'})"],
            [rt_bold("💰 / 🌟 / 💎"), f"{fmt_num(u['coins'])}💰 • {fmt_num(u['fantasy_coins'])}🌟 • {fmt_num(u['diamonds'])}💎"],
            [rt_bold("⚡ Сила команды"), f"{fmt_num(pwr)} ({sum(1 for p in all_pets if p['equipped'])}/{bon['equip_slots']} петов)"],
            [rt_bold("🏆 Ранг / 🎫 GP"), f"{rk['ico']} {rk['name']} • {len(bon['gamepasses'])}/11 геймпассов"],
        ]),
        blk_buttons([
            btn_cb("⛏ Фармить", "farm:home", style="success"),
            btn_cb("🥚 Яйца", "eggs:tab:spawn:0", style="primary"),
            btn_cb("🎫 Геймпассы", "gp:home", style="danger"),
        ]),
        blk_buttons([
            btn_cb("🗺 Миры (14 зон)", "biomes:world:spawn"),
            btn_cb("🏆 Топы (💰/💎/⚡)", "lb:power"),
        ]),
    ]
    await send_rich_screen(m, blocks, reply_kb=main_reply_kb(is_adm), force_new=True)


# -------------------- ⛏ ФАРМ БИОМА + ЗОЛОТОЙ СУНДУК + БОССЫ + AFK --------------------

async def render_farm_screen(
    target: Union[Message, CallbackQuery],
    uid: int,
    last_log: Optional[str] = None,
) -> None:
    u = await db.get_user(uid)
    b_id = u["current_biome"] if u["current_biome"] in BIOME_MAP else "town"
    biome = BIOME_MAP[b_id]
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])
    hp_map = parse_json_dict(u.get("target_hp_json"))

    cur_ico = "🌟" if biome["cur"] == "fantasy_coins" else "💰"
    cur_bal = int(u["fantasy_coins"]) if biome["cur"] == "fantasy_coins" else int(u["coins"])
    boosts_s = " ".join(bon["active_boosts"]) if bon["active_boosts"] else "нет"
    afk_on = bool(u.get("afk_biome") and int(u.get("afk_started_at") or 0) > 0)
    afk_sec = (int(time.time()) - int(u["afk_started_at"])) if afk_on else 0

    info_rows = [
        [rt_bold("📍 Биом"), f"{biome['ico']} {biome['name']} ({'✨ Fantasy' if biome['world'] == 'fantasy' else '🌍 Spawn'})"],
        [rt_bold(f"{cur_ico} / 💎 Баланс"), f"{fmt_num(cur_bal)} {cur_ico}  •  {fmt_num(u['diamonds'])} 💎"],
        [rt_bold("⚡ Сила / 💥 Крит"), f"{fmt_num(pwr)} • Крит {int(bon['crit_chance'] * 100)}% • Бусты: {boosts_s}"],
    ]
    if biome.get("boss_chest"):
        bc = biome["boss_chest"]
        bhp = int(hp_map.get(f"boss:{bc['key']}", bc["hp"]))
        if bhp <= 0 or bhp > bc["hp"]:
            bhp = bc["hp"]
        info_rows.append([rt_bold(bc["name"]), f"{make_hp_bar(bhp, bc['hp'], 5)} {fmt_num(bhp)}/{fmt_num(bc['hp'])}"])
    if afk_on:
        ab = BIOME_MAP.get(u["afk_biome"], biome)
        info_rows.append([rt_bold("⚡ AFK-фарм"), f"{ab['ico']} {ab['name']} ({fmt_left(min(afk_sec, config.AFK_MAX_MINUTES * 60))}/{config.AFK_MAX_MINUTES}м)"])

    blocks: List[Dict[str, Any]] = [
        *(await _server_banner_blocks()),
        blk_paragraph(rt_bold(f"⛏ ФАРМ — {biome['ico']} {biome['name']}")),
    ]
    if last_log:
        blocks.append(blk_paragraph(rt_italic(last_log)))
    blocks.append(blk_table(info_rows))

    # Таблица 3 целей с живыми HP-барами
    tgt_rows = []
    for idx, t in enumerate(biome["targets"]):
        chp = int(hp_map.get(f"{b_id}:{idx}", t["hp"]))
        if chp <= 0 or chp > t["hp"]:
            chp = t["hp"]
        tgt_rows.append([
            rt_bold(t["name"]),
            f"{make_hp_bar(chp, t['hp'], 5)} {fmt_num(chp)}",
            f"+{fmt_num(t['rew'])}{cur_ico} / +{fmt_num(t['gems'])}💎",
        ])
    blocks.append(blk_table(tgt_rows, headers=["Цель", "Ост. HP", "За слом"]))

    if GOLDEN_SURPRISE_READY.get(uid) == b_id:
        blocks.append(blk_buttons([
            btn_cb("✨ РАЗБИТЬ ЗОЛОТОЙ СУНДУК (x4 ЛУТ + 🧪)!", f"farm:gold:{b_id}", style="danger"),
        ]))

    blocks.append(blk_buttons([
        btn_cb("🪙 Монеты", f"farm:hit:{b_id}:0:1", style="success"),
        btn_cb("📦 Ящик", f"farm:hit:{b_id}:1:1", style="primary"),
        btn_cb("🔐 Сейф", f"farm:hit:{b_id}:2:1", style="danger"),
    ]))
    blocks.append(blk_buttons([
        btn_cb("⚡ Залп ×5 (Ящик)", f"farm:hit:{b_id}:1:5", style="primary"),
        btn_cb("⚡ Залп ×5 (Сейф)", f"farm:hit:{b_id}:2:5", style="danger"),
    ]))

    extra_row: List[Dict[str, Any]] = []
    if biome.get("boss_chest"):
        extra_row.append(btn_cb(f"💥 {biome['boss_chest']['name'][:16]}", f"farm:boss:{b_id}", style="danger"))
    sboss = await db.get_active_server_boss()
    if sboss:
        extra_row.append(btn_cb("👹 Серверный Босс!", "sboss:view", style="danger"))
    if extra_row:
        blocks.append(blk_buttons(extra_row))

    if afk_on:
        blocks.append(blk_buttons([
            btn_cb("🎁 Забрать AFK лут", "farm:afk_claim", style="success"),
            btn_cb("🗺 Сменить биом", f"biomes:world:{biome['world']}"),
        ]))
    else:
        blocks.append(blk_buttons([
            btn_cb(f"⚡ Старт AFK ({config.AFK_MAX_MINUTES}м)", f"farm:afk_start:{b_id}", style="success"),
            btn_cb("🗺 Сменить биом", f"biomes:world:{biome['world']}"),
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


@router.callback_query(F.data.startswith("farm:hit:"))
async def cb_farm_hit(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, b_id, idx_s, hits_s = cb.data.split(":")
    ok, msg, res = await hit_biome_target(cb.from_user.id, b_id, int(idx_s), int(hits_s))
    if not ok:
        await cb.answer(msg, show_alert=False)
        return
    ex_s = (" • " + " ".join(res["extra"])) if res.get("extra") else ""
    log = f"{msg} +{fmt_num(res['cur_amt'])}{res['cur_ico']}" + (f" +{fmt_num(res['gems'])}💎" if res["gems"] else "") + ex_s
    await render_farm_screen(cb, cb.from_user.id, last_log=log)
    await cb.answer(f"+{fmt_num(res['cur_amt'])}{res['cur_ico']}" + (f" +{fmt_num(res['gems'])}💎" if res["gems"] else ""), show_alert=bool(res.get("extra")))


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
        await cb.answer(msg, show_alert=False)
        return
    ex_s = (" • " + " ".join(res["extra"])) if res.get("extra") else ""
    log = f"{msg} • +{fmt_num(res['rew'])}{res['cur_ico']}, +{fmt_num(res['gems'])}💎{ex_s}"
    await render_farm_screen(cb, cb.from_user.id, last_log=log)
    await cb.answer(msg, show_alert=bool(res.get("broken")))


@router.callback_query(F.data.startswith("farm:afk_start:"))
async def cb_afk_start(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    b_id = cb.data.split(":")[2]
    await db.update_user(cb.from_user.id, afk_biome=b_id, afk_started_at=int(time.time()))
    await render_farm_screen(cb, cb.from_user.id, last_log=f"⚡ AFK-фарм запущен (до {config.AFK_MAX_MINUTES} мин)!")
    await cb.answer("⚡ AFK-фарм запущен!")


@router.callback_query(F.data == "farm:afk_claim")
async def cb_afk_claim(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    ok, msg, res = await claim_afk_farm(cb.from_user.id)
    if not ok:
        await cb.answer(msg, show_alert=True)
        return
    log = f"{msg} +{fmt_num(res['rew'])}{res['cur_ico']}, +{fmt_num(res['gems'])}💎"
    await render_farm_screen(cb, cb.from_user.id, last_log=log)
    await cb.answer(log, show_alert=True)


# -------------------- 👹 СЕРВЕРНЫЙ БОСС-СУНДУК --------------------

async def render_server_boss(target: Union[Message, CallbackQuery], uid: int, last_log: str = "") -> None:
    boss = await db.get_active_server_boss()
    if not boss:
        await send_rich_screen(target, [
            blk_paragraph(rt_bold("👹 СЕРВЕРНЫЙ БОСС-СУНДУК")),
            blk_paragraph(rt_italic("Сейчас активного Серверного Босса нет — следи за ивентами!")),
            blk_buttons([btn_cb("⛏ К фарму", "farm:home", style="primary")]),
        ])
        return
    now = int(time.time())
    left = max(0, int(boss["expires_at"]) - now)
    top = await db.get_server_boss_top(int(boss["id"]), 5)
    hname = PETS.get(str(boss["huge_id"]), {}).get("name", "Huge")

    t_rows = [
        [rt_bold("❤️ HP Босса"), f"{make_hp_bar(boss['cur_hp'], boss['max_hp'], 7)} {fmt_num(boss['cur_hp'])}/{fmt_num(boss['max_hp'])}"],
        [rt_bold("⏳ Осталось"), fmt_left(left)],
        [rt_bold("🎁 Пул наград"), f"Топ-1: {fmt_num(boss['reward_gems'] * 2)}💎 + шанс 👑 {hname}"],
    ]
    top_rows = [
        [f"#{i}", str(r.get("full_name") or r["user_id"])[:16], (fmt_num(r["damage"]), "right")]
        for i, r in enumerate(top, 1)
    ] or [["—", "Ударь первым!", "0"]]

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"👹 {boss['name']}")),
    ]
    if last_log:
        blocks.append(blk_paragraph(rt_italic(last_log)))
    blocks.extend([
        blk_table(t_rows),
        blk_table(top_rows, headers=["#", "Игрок", "Урон"]),
        blk_buttons([
            btn_cb("⚔️ Ударить Босса! (КД 8с)", "sboss:hit", style="danger"),
            btn_cb("🔄 Обновить", "sboss:view"),
        ]),
        blk_buttons([btn_cb("⛏ К фарму", "farm:home", style="primary")]),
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


# -------------------- 🗺 МИРЫ И БИОМЫ (SPAWN + FANTASY WORLD I & II) --------------------

async def render_biomes_screen(target: Union[Message, CallbackQuery], uid: int, world: str = "spawn") -> None:
    u = await db.get_user(uid)
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    cur_b = str(u.get("current_biome") or "town")
    dom_on = int(u.get("dominus_gate") or 0) == 1
    fant_on = int(u.get("fantasy_unlocked") or 0) == 1

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold("🗺 МИРЫ И БИОМЫ — " + ("✨ FANTASY WORLD I–II" if world == "fantasy" else "🌍 SPAWN WORLD"))),
        blk_paragraph(f"💰 {fmt_num(u['coins'])} • 🌟 {fmt_num(u['fantasy_coins'])} • 💎 {fmt_num(u['diamonds'])}"),
        blk_buttons([
            btn_cb("🌍 Мир 1: Spawn (9)", "biomes:world:spawn", style="primary" if world == "spawn" else None),
            btn_cb(f"✨ Мир 2: Fantasy (5){' 🔒' if not fant_on else ''}", "biomes:world:fantasy", style="danger" if world == "fantasy" else None),
        ]),
    ]

    if world == "fantasy" and not fant_on:
        has_cave = "cave" in unlocked
        blocks.append(blk_table([
            [rt_bold("🚀 Пушка в Fantasy World"), f"{fmt_num(FANTASY_CANNON_COST_COINS)} 💰 Coins"],
            [rt_bold("📋 Условие"), "✅ Биом Cave открыт!" if has_cave else "🔒 Сначала откройте 🕳 Cave (250M 💰)"],
            [rt_bold("✨ Что внутри"), "5 островов (до Haunted Island), 🔮 Enchanting Circle и 5 яиц!"],
        ]))
        blocks.append(blk_buttons([
            btn_cb(f"🚀 Открыть Fantasy World ({fmt_num(FANTASY_CANNON_COST_COINS)}💰)", "biomes:unlock_fant", style="success" if has_cave else None),
        ]))
    else:
        blist = FANTASY_BIOMES if world == "fantasy" else SPAWN_BIOMES
        cur_ico = "🌟" if world == "fantasy" else "💰"
        t_rows = []
        btn_rows: List[Dict[str, Any]] = []
        buf: List[Dict[str, Any]] = []
        for b in blist:
            bid = b["id"]
            is_u = bid in unlocked
            is_cur = bid == cur_b
            st = "✅ Здесь" if is_cur else ("🟢 Открыт" if is_u else f"🔒 {fmt_num(b['cost'])}{cur_ico}")
            t_rows.append([rt_bold(f"{b['ico']} {b['name']}"), st, b["facility"][:25]])
            if is_u:
                buf.append(btn_cb(f"{'✅ ' if is_cur else ''}{b['ico']} {b['name'].split()[0]}", f"biomes:go:{bid}", style="success" if is_cur else None))
            else:
                buf.append(btn_cb(f"🔓 {b['name'].split()[0]} ({fmt_num(b['cost'])})", f"biomes:buy:{bid}", style="primary"))
            if len(buf) == 3:
                btn_rows.append(blk_buttons(buf))
                buf = []
        if buf:
            btn_rows.append(blk_buttons(buf))

        if world == "spawn":
            t_rows.append([
                rt_bold("👑 Dominus Gate"),
                "✅ Открыты" if dom_on else f"🔒 {fmt_num(DOMINUS_GATE_COST_GEMS)}💎",
                "Dominus Egg (1B 💰)",
            ])

        blocks.append(blk_table(t_rows, headers=["Биом", "Статус", "Объект"]))
        blocks.extend(btn_rows)
        if world == "spawn" and not dom_on:
            blocks.append(blk_buttons([btn_cb(f"👑 Открыть Dominus Gate ({fmt_num(DOMINUS_GATE_COST_GEMS)}💎)", "biomes:dom", style="danger")]))

    blocks.append(blk_buttons([btn_cb("⛏ К фарму", "farm:home", style="success")]))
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
        await cb.answer("Сначала купите этот биом!", show_alert=True)
        return
    await db.update_user(cb.from_user.id, current_biome=bid)
    await render_farm_screen(cb, cb.from_user.id, last_log=f"📍 Вы перешли в {BIOME_MAP[bid]['ico']} {BIOME_MAP[bid]['name']}!")
    await cb.answer(f"📍 {BIOME_MAP[bid]['name']}")


@router.callback_query(F.data.startswith("biomes:buy:"))
async def cb_biomes_buy(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    bid = cb.data.split(":")[2]
    b = BIOME_MAP.get(bid)
    if not b:
        return
    u = await db.get_user(cb.from_user.id)
    unlocked = parse_json_list(u.get("unlocked_biomes_json"))
    if bid in unlocked:
        await db.update_user(cb.from_user.id, current_biome=bid)
        await render_biomes_screen(cb, cb.from_user.id, b["world"])
        await cb.answer("Уже открыт!")
        return

    order = FANTASY_ORDER if b["world"] == "fantasy" else SPAWN_ORDER
    idx = order.index(bid)
    if idx > 0 and order[idx - 1] not in unlocked:
        prev_b = BIOME_MAP[order[idx - 1]]
        await cb.answer(f"🔒 Сначала откройте {prev_b['ico']} {prev_b['name']}!", show_alert=True)
        return

    cur_field = "fantasy_coins" if b["cur"] == "fantasy_coins" else "coins"
    cur_ico = "🌟" if cur_field == "fantasy_coins" else "💰"
    if int(u.get(cur_field) or 0) < b["cost"]:
        await cb.answer(f"Не хватает {fmt_num(b['cost'])} {cur_ico}!", show_alert=True)
        return

    unlocked.append(bid)
    if cur_field == "fantasy_coins":
        await db.add_currency(cb.from_user.id, fantasy_coins=-b["cost"])
    else:
        await db.add_currency(cb.from_user.id, coins=-b["cost"])
    await db.update_user(cb.from_user.id, unlocked_biomes_json=json.dumps(unlocked), current_biome=bid)
    await cb.answer(f"🎉 Биом {b['ico']} {b['name']} открыт!", show_alert=True)
    await render_biomes_screen(cb, cb.from_user.id, b["world"])


@router.callback_query(F.data == "biomes:unlock_fant")
async def cb_biomes_unlock_fant(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    u = await db.get_user(uid)
    if int(u.get("fantasy_unlocked") or 0) == 1:
        await render_biomes_screen(cb, uid, "fantasy")
        await cb.answer("Fantasy World уже открыт!")
        return
    unlocked = parse_json_list(u.get("unlocked_biomes_json"))
    if "cave" not in unlocked:
        await cb.answer("🔒 Сначала откройте финальный биом 🕳 Cave!", show_alert=True)
        return
    if int(u["coins"]) < FANTASY_CANNON_COST_COINS:
        await cb.answer(f"Нужно {fmt_num(FANTASY_CANNON_COST_COINS)} 💰 Coins!", show_alert=True)
        return
    if "enchanted" not in unlocked:
        unlocked.append("enchanted")
    await db.add_currency(uid, coins=-FANTASY_CANNON_COST_COINS)
    await db.update_user(uid, fantasy_unlocked=1, unlocked_biomes_json=json.dumps(unlocked), current_biome="enchanted")
    await db.inc_stat_and_quest(uid, "fantasy", 1)
    await cb.answer("🚀✨ ДОБРО ПОЖАЛОВАТЬ В FANTASY WORLD! Забери Achievement Dragon в Достижениях!", show_alert=True)
    await render_biomes_screen(cb, uid, "fantasy")


@router.callback_query(F.data == "biomes:dom")
async def cb_biomes_dom(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    u = await db.get_user(cb.from_user.id)
    if int(u.get("dominus_gate") or 0) == 1:
        await cb.answer("Уже открыты!")
        return
    if int(u["diamonds"]) < DOMINUS_GATE_COST_GEMS:
        await cb.answer(f"Нужно {fmt_num(DOMINUS_GATE_COST_GEMS)} 💎!", show_alert=True)
        return
    await db.add_currency(cb.from_user.id, diamonds=-DOMINUS_GATE_COST_GEMS)
    await db.update_user(cb.from_user.id, dominus_gate=1)
    await cb.answer("👑 Dominus Gate открыты! В магазине яиц доступен Dominus Egg!", show_alert=True)
    await render_biomes_screen(cb, cb.from_user.id, "spawn")


# -------------------- 🏆 ТОПЫ (МОНЕТЫ / ГЕМЫ / СИЛА / FANTASY / ХУГИ) И РАНГИ --------------------

async def render_leaderboard(target: Union[Message, CallbackQuery], mode: str = "power") -> None:
    titles = {
        "coins":    ("💰 ТОП-10 ПО МОНЕТАМ", "💰"),
        "diamonds": ("💎 ТОП-10 ПО ГЕМАМ", "💎"),
        "power":    ("⚡ ТОП-10 ПО СИЛЕ КОМАНДЫ", "⚡"),
        "fantasy":  ("🌟 ТОП-10 FANTASY COINS", "🌟"),
        "huges":    ("👑 ТОП-10 ПО HUGE-ПЕТАМ", "👑"),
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
        t_rows.append(["—", "Пока пусто", "0"])

    blocks = [
        blk_paragraph(rt_bold(title)),
        blk_table(t_rows, headers=["#", "Игрок", "Значение"]),
        blk_buttons([
            btn_cb("💰 По монетам", "lb:coins", style="success" if mode == "coins" else None),
            btn_cb("💎 По гемам", "lb:diamonds", style="primary" if mode == "diamonds" else None),
            btn_cb("⚡ По силе", "lb:power", style="danger" if mode == "power" else None),
        ]),
        blk_buttons([
            btn_cb("🌟 Fantasy", "lb:fantasy", style="primary" if mode == "fantasy" else None),
            btn_cb("👑 Хуги", "lb:huges", style="primary" if mode == "huges" else None),
            btn_cb("🎁 Ранги", "rank:home"),
        ]),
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
        [rt_bold("🏆 Текущий ранг"), f"{cur_r['ico']} {cur_r['name']}"],
        [rt_bold("🎯 След. ранг"), f"{nxt_r['ico']} {nxt_r['name']} ({fmt_num(nxt_r['need'])})" if nxt_r else "👑 MAX RANK!"],
        [rt_bold("🎁 Rank Chest (6ч)"), f"+{fmt_num(cur_r['coins'])}💰 • +{fmt_num(cur_r['gems'])}💎 • +{cur_r['boosts']} 🧪"],
        [rt_bold("⏳ Статус Rank Chest"), "🟢 ГОТОВ!" if cd_left <= 0 else f"⏳ {fmt_left(cd_left)}"],
        [rt_bold("👑 VIP Сундук (4ч)"), ("🟢 ГОТОВ!" if vip_cd <= 0 else f"⏳ {fmt_left(vip_cd)}") if vip_on else "🔒 Нужен 👑 VIP Gamepass"],
    ]
    blocks = [
        blk_paragraph(rt_bold("🏆 РАНГИ, VIP-ЗОНА И ЛИДЕРБОРДЫ")),
        blk_table(info_rows),
        blk_buttons([
            btn_cb("🎁 Забрать Rank Chest" if cd_left <= 0 else f"⏳ Rank ({fmt_left(cd_left)})", "rank:claim", style="success" if cd_left <= 0 else None),
            btn_cb("👑 VIP Сундук" if vip_on else "🔒 Купить VIP", "rank:vip" if vip_on else "gp:home", style="danger" if (vip_on and vip_cd <= 0) else None),
        ]),
        blk_buttons([
            btn_cb("💰 Топ Монет", "lb:coins", style="primary"),
            btn_cb("💎 Топ Гемов", "lb:diamonds", style="primary"),
            btn_cb("⚡ Топ Силы", "lb:power", style="danger"),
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
        await cb.answer(f"⏳ Rank Chest будет готов через {fmt_left(cd_left)}!", show_alert=True)
        return
    cur_r, _ = get_rank_for_score(int(u.get("total_earned") or 0))
    await db.update_user(uid, last_rank_claim=now)
    await db.add_currency(uid, coins=cur_r["coins"], diamonds=cur_r["gems"], earned=cur_r["coins"])
    got_b: List[str] = []
    for _ in range(cur_r["boosts"]):
        bk = random.choice(list(BOOSTS_META.keys()))
        await db.add_boost(uid, bk, 1)
        got_b.append(BOOSTS_META[bk]["ico"])
    await cb.answer(f"🎁 Rank Reward: +{fmt_num(cur_r['coins'])}💰, +{fmt_num(cur_r['gems'])}💎, бусты {' '.join(got_b)}!", show_alert=True)
    await render_rank_screen(cb, uid)


@router.callback_query(F.data == "rank:vip")
async def cb_rank_vip(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    u = await db.get_user(uid)
    if not has_gp(u, "vip"):
        await cb.answer("👑 Нужен VIP Gamepass!", show_alert=True)
        return
    now = int(time.time())
    cd = (int(u.get("last_vip_claim") or 0) + config.VIP_CHEST_COOLDOWN_SEC) - now
    if cd > 0:
        await cb.answer(f"⏳ VIP Сундук будет готов через {fmt_left(cd)}!", show_alert=True)
        return
    gems_w = 18_000
    await db.update_user(uid, last_vip_claim=now)
    await db.add_currency(uid, diamonds=gems_w)
    bk1 = random.choice(list(BOOSTS_META.keys()))
    bk2 = random.choice(list(BOOSTS_META.keys()))
    await db.add_boost(uid, bk1, 1)
    await db.add_boost(uid, bk2, 1)
    await cb.answer(f"👑 VIP Сундук: +{fmt_num(gems_w)}💎 + 2 буста ({BOOSTS_META[bk1]['ico']}{BOOSTS_META[bk2]['ico']})!", show_alert=True)
    await render_rank_screen(cb, uid)


# -------------------- 🧪 БУСТЫ, ☀️ ЕЖЕДНЕВНЫЕ КВЕСТЫ И 🏅 ДОСТИЖЕНИЯ --------------------

async def render_boosts_hub(target: Union[Message, CallbackQuery], uid: int, tab: str = "boosts") -> None:
    blocks: List[Dict[str, Any]] = [
        blk_buttons([
            btn_cb("🧪 Бусты", "bkq:tab:boosts", style="primary" if tab == "boosts" else None),
            btn_cb("☀️ Квесты", "bkq:tab:quests", style="success" if tab == "quests" else None),
            btn_cb("🏅 Достижения", "bkq:tab:ach", style="danger" if tab == "ach" else None),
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
            t_rows.append([rt_bold(f"{meta['ico']} {meta['name']}"), f"{st['qty']} шт.", f"🟢 {fmt_left(left)}" if left > 0 else "⚪️ выкл"])
            b_btns.append(btn_cb(f"{meta['ico']} {meta['name'].split()[0]} ({st['qty']})", f"boost:use:{bk}", style="success" if st["qty"] > 0 else None))
        blocks.insert(0, blk_paragraph(rt_bold("🧪 БУСТЫ ИГРОКА")))
        blocks.append(blk_table(t_rows, headers=["Буст", "Запас", "Таймер"]))
        blocks.append(blk_buttons(b_btns[:2]))
        blocks.append(blk_buttons(b_btns[2:]))

    elif tab == "quests":
        qst = await db.get_daily_quests_state(uid)
        t_rows = []
        q_btns: List[Dict[str, Any]] = []
        for qk, sk, tgt, title, rg, rb in DAILY_QUESTS:
            val, cl = qst.get(sk, (0, False))
            st = "✅ Сдан" if cl else ("🎁 Готов!" if val >= tgt else f"{val}/{tgt}")
            t_rows.append([rt_bold(title), st, f"+{fmt_num(rg)}💎 +{rb}🧪"])
            if (not cl) and val >= tgt:
                q_btns.append(btn_cb(f"🎁 Сдать: {title[:16]}", f"bkq:qcl:{qk}", style="success"))
        blocks.insert(0, blk_paragraph(rt_bold("☀️ ЕЖЕДНЕВНЫЕ КВЕСТЫ (сброс 00:00 UTC)")))
        blocks.append(blk_table(t_rows, headers=["Задание", "Статус", "Награда"]))
        if q_btns:
            blocks.append(blk_buttons(q_btns[:2]))
            if len(q_btns) > 2:
                blocks.append(blk_buttons(q_btns[2:]))

    else:
        u = await db.get_user(uid)
        done = set(parse_json_list(u.get("achievements_json")))
        stats = parse_json_dict(u.get("stats_json"))
        t_rows = []
        a_btns: List[Dict[str, Any]] = []
        for ak, sk, tgt, title, rg, rb, pid in ACHIEVEMENTS:
            have = 1 if (sk == "fantasy" and int(u.get("fantasy_unlocked") or 0) == 1) else int(stats.get(sk, 0))
            is_d = ak in done
            st = "✅" if is_d else ("🎁 Готово!" if have >= tgt else f"{min(have, tgt)}/{tgt}")
            rew_s = f"+{fmt_num(rg)}💎" + (" +🏅Пет" if pid else f" +{rb}🧪")
            t_rows.append([rt_bold(title), st, rew_s])
            if (not is_d) and have >= tgt:
                a_btns.append(btn_cb(f"🏅 Забрать: {title[:15]}", f"bkq:acl:{ak}", style="success"))
        blocks.insert(0, blk_paragraph(rt_bold(f"🏅 ДОСТИЖЕНИЯ ({len(done)}/{len(ACHIEVEMENTS)})")))
        blocks.append(blk_table(t_rows, headers=["Достижение", "Прогресс", "Награда"]))
        if a_btns:
            blocks.append(blk_buttons(a_btns[:2]))

    blocks.append(blk_buttons([btn_cb("⛏ К фарму", "farm:home")]))
    await send_rich_screen(target, blocks)


@router.message(F.text == "🧪 Бусты / Квесты")
@router.message(Command("boosts", "quests"))
async def msg_bkq(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_boosts_hub(m, m.from_user.id, "quests" if "quests" in (m.text or "") else "boosts")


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


@router.callback_query(F.data.startswith("bkq:acl:"))
async def cb_bkq_acl(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, msg = await claim_achievement(cb.from_user.id, cb.data.split(":")[2])
    await cb.answer(msg, show_alert=True)
    await render_boosts_hub(cb, cb.from_user.id, "ach")


# -------------------- 👤 ПРОФИЛЬ И ПРОМОКОДЫ --------------------

async def render_profile_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    pwr = await sync_team_power_cache(uid)
    huges = sum(1 for p in all_pets if p["pet_id"].startswith("huge_"))
    rk, _ = get_rank_for_score(int(u["total_earned"]))
    vip_tag = "[VIP] " if bon["has_vip"] else ""

    blocks = [
        blk_paragraph(rt_bold(f"👤 ПРОФИЛЬ — {vip_tag}{u['full_name']}")),
        blk_table([
            [rt_bold("🏆 Ранг"), f"{rk['ico']} {rk['name']}"],
            [rt_bold("💰 Coins / 🌟 Fantasy"), f"{fmt_num(u['coins'])} 💰  •  {fmt_num(u['fantasy_coins'])} 🌟"],
            [rt_bold("💎 Diamonds"), fmt_num(u["diamonds"])],
            [rt_bold("⚡ Сила команды"), f"{fmt_num(pwr)} ({sum(1 for p in all_pets if p['equipped'])}/{bon['equip_slots']} петов)"],
            [rt_bold("🐾 Петы / 👑 Huge"), f"{len(all_pets)}/{bon['inv_cap']}  •  👑 {huges} Huge"],
            [rt_bold("🎫 Геймпассы / 📖 Индекс"), f"{len(bon['gamepasses'])}/11  •  {col_cnt} открыто"],
        ]),
        blk_buttons([
            btn_cb("🎟 Промокод", "promo:ask", style="primary"),
            btn_cb("🎫 Геймпассы", "gp:home", style="danger"),
            btn_cb("📖 Индекс", "idx:0"),
        ]),
        blk_buttons([
            btn_cb("☀️ Квесты", "bkq:tab:quests", style="success"),
            btn_cb("🏅 Достижения", "bkq:tab:ach"),
            btn_cb("🎁 Ранги", "rank:home"),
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


@router.callback_query(F.data == "promo:ask")
async def cb_promo_ask(cb: CallbackQuery, state: FSMContext) -> None:
    touch_player(cb.from_user.id)
    await state.set_state(PromoFSM.waiting_code)
    await cb.message.answer("🎟 Введите промокод (например, <code>SPAWN2021</code> или <code>FANTASY20</code>):", parse_mode="HTML")
    await cb.answer()


@router.message(Command("promo"))
async def cmd_promo(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    parts = (m.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await state.set_state(PromoFSM.waiting_code)
        await m.answer("🎟 Введите промокод (например, <code>SPAWN2021</code>):", parse_mode="HTML")
        return
    _, msg = await db.redeem_promo(m.from_user.id, parts[1])
    await m.answer(msg)


@router.message(PromoFSM.waiting_code)
async def fsm_promo_code(m: Message, state: FSMContext) -> None:
    await state.clear()
    _, msg = await db.redeem_promo(m.from_user.id, m.text or "")
    await m.answer(msg)
