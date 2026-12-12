"""5 машин PSX v2.0: Golden (Shop), Upgrades (Forest), Fusing (Beach), Rainbow (Mine) и 🔮 Enchanting Circle (Fantasy)."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any, Dict, List, Optional, Union

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from data_world import ENCHANTS, MACHINE_ODDS, PETS, TIERS, UPGRADES_META, fmt_num
from database import db
from engine import (
    calc_best_regular_power,
    calc_pet_power,
    fmt_pet_name,
    has_gp,
    parse_json_dict,
    parse_json_list,
    roll_pet_enchant,
    run_fusing_machine,
    run_tier_machine,
    sync_team_power_cache,
    touch_player,
)
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()


async def render_machines_hub(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    tp = has_gp(u, "teleport")
    fant_on = int(u.get("fantasy_unlocked") or 0) == 1

    blocks = [
        blk_paragraph(rt_bold("🏭 МАШИНЫ SPAWN & FANTASY WORLD")),
        blk_paragraph(f"Баланс: {fmt_num(u['diamonds'])} 💎 Diamonds" + (" • 📡 Teleport: все машины открыты!" if tp else "")),
        blk_table([
            [rt_bold("🌟 Golden Machine"), "Shop", "✅ Доступна (×3 силы)"],
            [rt_bold("⬆️ Upgrades"), "🌲 Forest", "✅ Доступна" if ("forest" in unlocked or tp) else "🔒 Forest / 📡 TP"],
            [rt_bold("🧬 Fusing Machine"), "🏖 Beach", "✅ Доступна" + (" (-50%)" if tp else "") if ("beach" in unlocked or tp) else "🔒 Beach / 📡 TP"],
            [rt_bold("🌈 Rainbow Machine"), "⛏ Mine", "✅ Доступна (×7 силы)" if ("mine" in unlocked or tp) else "🔒 Mine / 📡 TP"],
            [rt_bold("🔮 Enchanting Circle"), "✨ Fantasy", "✅ 13 чар + Авторолл" if (fant_on or tp) else "🔒 Fantasy / 📡 TP"],
        ], headers=["Машина", "Локация", "Статус"]),
        blk_buttons([
            btn_cb("🌟 Golden", "mch:tier:normal", style="primary"),
            btn_cb("⬆️ Upgrades", "mch:upg", style="success"),
            btn_cb("🧬 Fusing", "mch:fuse"),
        ]),
        blk_buttons([
            btn_cb("🌈 Rainbow", "mch:tier:golden", style="danger"),
            btn_cb("🔮 Enchanting Circle", "mch:ench:0", style="primary"),
        ]),
    ]
    await send_rich_screen(target, blocks)


# -------------------- 🌟 GOLDEN & 🌈 RAINBOW --------------------

async def render_tier_machine_picker(target: Union[Message, CallbackQuery], uid: int, from_tier: str) -> None:
    all_pets = await db.get_pets(uid)
    free = [
        p for p in all_pets
        if p["tier"] == from_tier and int(p["equipped"]) == 0 and int(p["is_locked"]) == 0
    ]
    cnt_map = Counter(p["pet_id"] for p in free)
    title = "🌟 GOLDEN MACHINE (Shop)" if from_tier == "normal" else "🌈 RAINBOW MACHINE (Mine)"
    desc = (
        "1–6 свободных обычных копий (13%..100%) ➔ 🌟 Golden (×3 силы)!"
        if from_tier == "normal"
        else "1–6 свободных Golden копий (13%..100%) ➔ 🌈 Rainbow (×7 силы)!"
    )

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for pid, cnt in cnt_map.most_common(9):
        m = PETS.get(pid)
        if not m:
            continue
        best_n = min(6, cnt)
        t_rows.append([rt_bold(f"{m['ico']} {m['name']}"), f"{cnt} шт.", f"до {MACHINE_ODDS[best_n]}%"])
        buf.append(btn_cb(f"{m['ico']} {m['name'][:11]} ({cnt})", f"mch:pick:{from_tier}:{pid}", style="success" if cnt >= 6 else "primary"))
        if len(buf) == 3:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))
    if not t_rows:
        t_rows.append(["Нет свободных копий", "0", "Снимите с команды / 🔒"])

    blocks = [
        blk_paragraph(rt_bold(title)),
        blk_paragraph(rt_italic(desc)),
        blk_table(t_rows, headers=["Питомец", "Свободно", "Макс. шанс"]),
        *btn_rows,
        blk_buttons([btn_cb("🔙 К машинам", "mch:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_tier_machine_confirm(target: Union[Message, CallbackQuery], uid: int, from_tier: str, pet_id: str) -> None:
    all_pets = await db.get_pets(uid)
    cnt = sum(
        1 for p in all_pets
        if p["pet_id"] == pet_id and p["tier"] == from_tier and int(p["equipped"]) == 0 and int(p["is_locked"]) == 0
    )
    m = PETS.get(pet_id)
    if not m or cnt <= 0:
        await render_tier_machine_picker(target, uid, from_tier)
        return
    gem_per = 120 if from_tier == "normal" else 500
    t_rows = [
        [f"{n} копий", f"{MACHINE_ODDS[n]}%", f"{fmt_num(gem_per * n)} 💎"]
        for n in range(1, min(6, cnt) + 1)
    ]
    btns = [
        btn_cb(f"{n} шт ({MACHINE_ODDS[n]}%)", f"mch:run:{from_tier}:{pet_id}:{n}", style="success" if n == 6 else "primary")
        for n in range(1, min(6, cnt) + 1)
    ]
    blocks = [
        blk_paragraph(rt_bold(f"{'🌟 Golden' if from_tier == 'normal' else '🌈 Rainbow'} — {m['ico']} {m['name']} (в наличии: {cnt})")),
        blk_table(t_rows, headers=["Кол-во", "Шанс", "Цена"]),
        blk_buttons(btns[:3]),
    ]
    if len(btns) > 3:
        blocks.append(blk_buttons(btns[3:]))
    blocks.append(blk_buttons([btn_cb("🔙 Назад", f"mch:tier:{from_tier}")]))
    await send_rich_screen(target, blocks)


# -------------------- 🧬 FUSING MACHINE --------------------

async def render_fusing_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    tp = has_gp(u, "teleport")
    all_pets = await db.get_pets(uid)
    free_cnt = sum(
        1 for p in all_pets
        if int(p["equipped"]) == 0 and int(p["is_locked"]) == 0 and PETS.get(p["pet_id"], {}).get("rar") not in ("huge", "exclusive")
    )
    c3 = max(100, (250 * 3) // 2) if tp else 250 * 3
    c6 = max(100, (250 * 6) // 2) if tp else 250 * 6
    c12 = max(100, (250 * 12) // 2) if tp else 250 * 12

    blocks = [
        blk_paragraph(rt_bold("🧬 FUSING MACHINE (🏖 Beach)")),
        blk_paragraph(f"Сливает самых слабых свободных петов (доступно: {free_cnt} шт.) в 1 более сильного!" + (" 📡 Скидка -50%!" if tp else "")),
        blk_table([
            [rt_bold("3 пета"), "Сила ~x2.5", f"{fmt_num(c3)} 💎"],
            [rt_bold("6 петов"), "Сила ~x4.0 (40% 🌟 Golden)", f"{fmt_num(c6)} 💎"],
            [rt_bold("12 петов"), "Сила ~x7.2 (40% 🌟 Golden)", f"{fmt_num(c12)} 💎"],
        ], headers=["Слияние", "Результат", "Цена"]),
        blk_buttons([
            btn_cb("🧬 Слить 3", "mch:fgo:3", style="primary"),
            btn_cb("🧬 Слить 6", "mch:fgo:6", style="success"),
            btn_cb("🧬 Слить 12", "mch:fgo:12", style="danger"),
        ]),
        blk_buttons([btn_cb("🔙 К машинам", "mch:home")]),
    ]
    await send_rich_screen(target, blocks)


# -------------------- 🔮 ENCHANTING CIRCLE (13 ЧАР + АВТОРОЛЛ ДО [UNIQUE]) --------------------

async def render_enchant_picker(target: Union[Message, CallbackQuery], uid: int, page: int = 0) -> None:
    u = await db.get_user(uid)
    if int(u.get("fantasy_unlocked") or 0) != 1 and not has_gp(u, "teleport"):
        await send_rich_screen(target, [
            blk_paragraph(rt_bold("🔮 ENCHANTING CIRCLE (✨ Fantasy World)")),
            blk_paragraph("🔒 Откройте ✨ Fantasy World (в «🗺 Миры и Биомы») или купите 📡 Teleport Gamepass!"),
            blk_buttons([
                btn_cb("🗺 Fantasy World", "biomes:world:fantasy", style="danger"),
                btn_cb("🎫 Геймпассы", "gp:home", style="primary"),
            ]),
            blk_buttons([btn_cb("🔙 К машинам", "mch:home")]),
        ])
        return

    all_pets = await db.get_pets(uid)
    best_reg = calc_best_regular_power(all_pets)
    all_pets.sort(key=lambda p: (int(p["equipped"]), calc_pet_power(p, best_reg)), reverse=True)
    cost = max(1000, db.cfg_int("enchant_cost_gems"))

    per = 7
    tp = max(1, (len(all_pets) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = all_pets[page * per : (page + 1) * per]

    t_rows = []
    btn_buf: List[Dict[str, Any]] = []
    btn_rows: List[Dict[str, Any]] = []
    for p in chunk:
        ek = str(p.get("enchant") or "")
        e_lbl = f"{ENCHANTS[ek]['ico']} {ENCHANTS[ek]['name']}" if ek in ENCHANTS else "—"
        t_rows.append([rt_bold(fmt_pet_name(p)), e_lbl])
        pm = PETS.get(p["pet_id"], {"ico": "🐾", "name": p["pet_id"]})
        btn_buf.append(btn_cb(f"{'✅' if p['equipped'] else ''}{pm['ico']} {pm['name'][:10]}", f"mch:ench_p:{p['id']}", style="primary"))
        if len(btn_buf) == 3:
            btn_rows.append(blk_buttons(btn_buf))
            btn_buf = []
    if btn_buf:
        btn_rows.append(blk_buttons(btn_buf))

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"mch:ench:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"mch:ench:{page + 1}"))

    blocks = [
        blk_paragraph(rt_bold(f"🔮 ENCHANTING CIRCLE — {fmt_num(u['diamonds'])} 💎 (1 крутка: {fmt_num(cost)}💎)")),
        blk_paragraph(rt_italic("Выберите питомца для зачарования (можно крутить по 1 или автороллить до [UNIQUE]!).")),
        blk_table(t_rows, headers=["Питомец", "Текущий энчант"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("📋 Все 13 чар", "mch:elist:0"), btn_cb("🔙 К машинам", "mch:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_enchant_pet_screen(
    target: Union[Message, CallbackQuery],
    uid: int,
    inst_id: int,
    last_log: Optional[str] = None,
) -> None:
    u = await db.get_user(uid)
    p = await db.get_pet(uid, inst_id)
    if not p:
        await render_enchant_picker(target, uid, 0)
        return
    all_pets = await db.get_pets(uid)
    best_reg = calc_best_regular_power(all_pets)
    pw = calc_pet_power(p, best_reg)
    cost = max(1000, db.cfg_int("enchant_cost_gems"))
    ek = str(p.get("enchant") or "")
    em = ENCHANTS.get(ek)

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🔮 ЗАЧАРОВАНИЕ — {fmt_pet_name(p)}")),
    ]
    if last_log:
        blocks.append(blk_paragraph(rt_italic(last_log)))
    blocks.append(blk_table([
        [rt_bold("⚡ Сила пета"), fmt_num(pw)],
        [rt_bold("🔮 Текущий энчант"), f"{em['ico']} {em['name']} — {em['desc']}" if em else "Нет"],
        [rt_bold("💎 Баланс / Цена"), f"{fmt_num(u['diamonds'])} 💎  •  {fmt_num(cost)} 💎 за крутку"],
        [rt_bold("✨ [UNIQUE] чары"), "✨ Glittering (1.8%) • 🧲 Magnet (1.4%) • 👑 Royalty (0.8%)"],
    ]))
    blocks.append(blk_buttons([
        btn_cb(f"🔮 Крутить ×1 ({fmt_num(cost)}💎)", f"mch:eroll:{inst_id}:0", style="primary"),
        btn_cb("✨ Авторолл до [UNIQUE]", f"mch:eroll:{inst_id}:1", style="danger"),
    ]))
    blocks.append(blk_buttons([
        btn_cb("📋 Все 13 чар", f"mch:elist:{inst_id}"),
        btn_cb("🔙 К списку петов", "mch:ench:0"),
    ]))
    await send_rich_screen(target, blocks)


async def render_enchant_list(target: Union[Message, CallbackQuery], back_inst_id: int = 0) -> None:
    t_rows = [
        [rt_bold(f"{m['ico']} {m['name']}"), m["desc"], (f"{m['w']:g}%", "right")]
        for m in ENCHANTS.values()
    ]
    back_cb = f"mch:ench_p:{back_inst_id}" if back_inst_id > 0 else "mch:ench:0"
    await send_rich_screen(target, [
        blk_paragraph(rt_bold("📋 ВСЕ 13 ЭНЧАНТОВ ENCHANTING CIRCLE")),
        blk_table(t_rows, headers=["Энчант", "Эффект", "Шанс"]),
        blk_buttons([btn_cb("🔙 Назад", back_cb, style="primary")]),
    ])


# -------------------- ⬆️ UPGRADES (FOREST) --------------------

async def render_upgrades_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    if "forest" not in set(parse_json_list(u.get("unlocked_biomes_json"))) and not has_gp(u, "teleport"):
        await send_rich_screen(target, [
            blk_paragraph(rt_bold("⬆️ UPGRADES (🌲 Forest)")),
            blk_paragraph("🔒 Сначала откройте биом 🌲 Forest за 10 000 💰 (или купите 📡 Teleport)!"),
            blk_buttons([btn_cb("🗺 Открыть Forest", "biomes:world:spawn", style="primary"), btn_cb("🔙 К машинам", "mch:home")]),
        ])
        return

    up = parse_json_dict(u.get("upgrades_json"))
    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for k, meta in UPGRADES_META.items():
        lv = up.get(k, 0)
        mx = meta["max"]
        if lv >= mx:
            cost_s = "✅ MAX"
        else:
            c = meta["costs"][lv]
            cost_s = f"{fmt_num(c)} 💎"
            buf.append(btn_cb(
                f"{meta['name'].split()[0]} L.{lv + 1} ({fmt_num(c)}💎)",
                f"mch:ubuy:{k}",
                style="success" if int(u["diamonds"]) >= c else None,
            ))
            if len(buf) == 2:
                btn_rows.append(blk_buttons(buf))
                buf = []
        t_rows.append([rt_bold(meta["name"]), f"{lv}/{mx}", cost_s])
    if buf:
        btn_rows.append(blk_buttons(buf))

    blocks = [
        blk_paragraph(rt_bold(f"⬆️ UPGRADES (🌲 Forest) — {fmt_num(u['diamonds'])} 💎")),
        blk_table(t_rows, headers=["Улучшение", "Ур.", "Цена"]),
        *btn_rows,
        blk_buttons([btn_cb("🔙 К машинам", "mch:home")]),
    ]
    await send_rich_screen(target, blocks)


# -------------------- ОБРАБОТЧИКИ --------------------

@router.message(F.text == "🏭 Машины")
@router.message(Command("machines", "enchant"))
async def msg_machines(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    if "enchant" in (m.text or "").lower():
        await render_enchant_picker(m, m.from_user.id, 0)
    else:
        await render_machines_hub(m, m.from_user.id)


@router.callback_query(F.data == "mch:home")
async def cb_mch_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_machines_hub(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("mch:tier:"))
async def cb_mch_tier(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_tier_machine_picker(cb, cb.from_user.id, cb.data.split(":")[2])
    await cb.answer()


@router.callback_query(F.data.startswith("mch:pick:"))
async def cb_mch_pick(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, ft, pid = cb.data.split(":")
    await render_tier_machine_confirm(cb, cb.from_user.id, ft, pid)
    await cb.answer()


@router.callback_query(F.data.startswith("mch:run:"))
async def cb_mch_run(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, ft, pid, n_s = cb.data.split(":")
    _, msg = await run_tier_machine(cb.from_user.id, pid, ft, int(n_s))
    await cb.answer(msg, show_alert=True)
    await render_tier_machine_picker(cb, cb.from_user.id, ft)


@router.callback_query(F.data == "mch:fuse")
async def cb_mch_fuse(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_fusing_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("mch:fgo:"))
async def cb_mch_fgo(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, msg = await run_fusing_machine(cb.from_user.id, int(cb.data.split(":")[2]))
    await cb.answer(msg, show_alert=True)
    await render_fusing_screen(cb, cb.from_user.id)


@router.callback_query(F.data.startswith("mch:ench:"))
async def cb_mch_ench(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_enchant_picker(cb, cb.from_user.id, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("mch:ench_p:"))
async def cb_mch_ench_p(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_enchant_pet_screen(cb, cb.from_user.id, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("mch:eroll:"))
async def cb_mch_eroll(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, auto_s = cb.data.split(":")
    iid = int(iid_s)
    ok, msg = await roll_pet_enchant(cb.from_user.id, iid, auto_unique=(auto_s == "1"))
    await cb.answer(msg, show_alert=bool(not ok or auto_s == "1" or "[UNIQUE]" in msg))
    await render_enchant_pet_screen(cb, cb.from_user.id, iid, last_log=msg if ok else None)


@router.callback_query(F.data.startswith("mch:elist:"))
async def cb_mch_elist(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_enchant_list(cb, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data == "mch:upg")
async def cb_mch_upg(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_upgrades_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("mch:ubuy:"))
async def cb_mch_ubuy(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    k = cb.data.split(":")[2]
    meta = UPGRADES_META.get(k)
    if not meta:
        return
    uid = cb.from_user.id
    u = await db.get_user(uid)
    up = parse_json_dict(u.get("upgrades_json"))
    lv = up.get(k, 0)
    if lv >= meta["max"]:
        await cb.answer("Уже MAX!")
        return
    cost = meta["costs"][lv]
    if int(u["diamonds"]) < cost:
        await cb.answer(f"Нужно {fmt_num(cost)} 💎!", show_alert=True)
        return
    up[k] = lv + 1
    await db.add_currency(uid, diamonds=-cost)
    await db.update_user(uid, upgrades_json=json.dumps(up))
    await sync_team_power_cache(uid)
    await cb.answer(f"✅ {meta['name']} ➔ Уровень {lv + 1}!", show_alert=True)
    await render_upgrades_screen(cb, uid)
