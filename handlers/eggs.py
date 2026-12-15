"""Магазин яиц v1.2: Spawn, Fantasy, 🤖 Tech World (6 яиц), ✨ Magic Eggs и фоновый Auto Hatch."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Union

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from data_world import (
    fmt_left,
    BIOME_MAP,
    EGG_MAP,
    EGGS,
    PETS,
    RARITIES,
    TIERS,
    fmt_egg_chance,
    fmt_num,
    fmt_pet_power_display,
)
from database import db
from engine import (
    calc_egg_effective_chances,
    get_active_huge_event,
    get_auto_hatch_info,
    get_player_bonuses,
    hatch_egg,
    parse_json_list,
    start_auto_hatch,
    stop_auto_hatch,
    touch_player,
)
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()


def _normalize_egg_tab(tab: str) -> str:
    aliases = {"normal": "spawn", "golden": "spawn_g", "limited": "spawn"}
    t = aliases.get(tab, tab)
    return t if t in ("spawn", "spawn_g", "fantasy", "fantasy_g", "tech", "tech_g") else "spawn"


def _auto_hatch_status_block(uid: int) -> Optional[Dict[str, Any]]:
    st = get_auto_hatch_info(uid)
    if not st:
        return None
    ename = EGG_MAP.get(str(st["egg_id"]), {}).get("name", str(st["egg_id"]))
    g_s = "Golden " if st.get("golden") else ""
    return blk_paragraph(
        rt_bold("🤖 Auto Hatch активен: "),
        f"{g_s}{ename} x{st['qty']} (КД {st['cd']:g}с) | Открыто: {st['hatched']}",
    )


def _build_hatch_qty_buttons(
    uid: int,
    egg_id: str,
    golden: bool,
    unit_cost: int,
    cur_ico: str,
    bon: Dict[str, Any],
    back_page: int,
) -> List[Dict[str, Any]]:
    g_flag = "1" if golden else "0"
    row1 = [btn_cb(f"x1 ({fmt_num(unit_cost)}{cur_ico})", f"eggs:hatch:{egg_id}:{g_flag}:1:{back_page}", style="success")]
    if bon["has_triple"]:
        row1.append(btn_cb(f"x3 ({fmt_num(unit_cost * 3)})", f"eggs:hatch:{egg_id}:{g_flag}:3:{back_page}", style="primary"))
    rows = [blk_buttons(row1)]

    ah = get_auto_hatch_info(uid)
    if ah:
        rows.append(blk_buttons([
            btn_cb(f"⏹ Стоп Auto Hatch ({ah['hatched']})", f"eggs:autostop:{egg_id}:{g_flag}:{back_page}", style="danger"),
            btn_cb("🔄 Обновить", f"eggs:v:{egg_id}:{g_flag}:{back_page}"),
        ]))
    elif bon["has_auto_hatch"]:
        cd_s = f"{bon['hatch_cd']:g}с"
        auto_row = [btn_cb(f"🤖 Auto x1 ({cd_s})", f"eggs:autostart:{egg_id}:{g_flag}:1:{back_page}", style="primary")]
        if bon["has_triple"]:
            auto_row.append(btn_cb(f"🤖 Auto x3 ({cd_s})", f"eggs:autostart:{egg_id}:{g_flag}:3:{back_page}", style="danger"))
        rows.append(blk_buttons(auto_row))
    return rows


async def render_eggs_list(
    target: Union[Message, CallbackQuery],
    uid: int,
    tab: str = "spawn",
    page: int = 0,
    last_note: Optional[str] = None,
) -> None:
    tab = _normalize_egg_tab(tab)
    u = await db.get_user(uid)
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    dom_on = int(u.get("dominus_gate") or 0) == 1
    fant_on = int(u.get("fantasy_unlocked") or 0) == 1
    tech_on = int(u.get("tech_unlocked") or 0) == 1
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)

    tab_titles = {
        "spawn":     "Spawn World",
        "spawn_g":   "Spawn World (Golden x9)",
        "fantasy":   "Fantasy World (7 яиц)",
        "fantasy_g": "Fantasy World (Golden x9)",
        "tech":      "🤖 Tech World (6 яиц)",
        "tech_g":    "🤖 Tech World (Golden x9)",
    }

    magic_tag = " | ✨ Magic Eggs" if bon["has_magic_eggs"] else ""
    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🥚 Яйца | {tab_titles[tab]}")),
        blk_paragraph(
            f"💰 {fmt_num(u['coins'])} | 🌟 {fmt_num(u['fantasy_coins'])} | ⚙️ {fmt_num(u.get('tech_coins') or 0)} | 🍀 x{bon['luck_mult']:g}{magic_tag}"
        ),
    ]
    ev_h = get_active_huge_event()
    if ev_h:
        _stk = f" | Тираж: {ev_h['left']}/{ev_h['total']}" if ev_h["total"] > 0 else ""
        blocks.append(blk_paragraph(rt_bold("🚨 ИВЕНТ HUGE: "), f"{ev_h['huge_ico']} {ev_h['huge_name']} в {ev_h['egg_name']}{_stk} ({fmt_left(ev_h['time_left'])})"))
    ah_blk = _auto_hatch_status_block(uid)
    if ah_blk:
        blocks.append(ah_blk)
        blocks.append(blk_buttons([btn_cb("⏹ Стоп Auto Hatch", f"eggs:autostoplist:{tab}:{page}", style="danger")]))
    if last_note:
        blocks.append(blk_paragraph(rt_italic(last_note)))

    blocks.append(blk_buttons([
        btn_cb("Spawn", "eggs:tab:spawn:0", style="primary" if tab == "spawn" else None),
        btn_cb("Gold S", "eggs:tab:spawn_g:0", style="primary" if tab == "spawn_g" else None),
        btn_cb("🩷 Exclusive", "shop:tab:ex:0", style="primary"),
    ]))
    blocks.append(blk_buttons([
        btn_cb(f"Fantasy{' 🔒' if not fant_on else ''}", "eggs:tab:fantasy:0", style="danger" if not fant_on else ("success" if tab == "fantasy" else None)),
        btn_cb(f"Gold F{' 🔒' if not fant_on else ''}", "eggs:tab:fantasy_g:0", style="danger" if not fant_on else ("success" if tab == "fantasy_g" else None)),
    ]))
    blocks.append(blk_buttons([
        btn_cb(f"🤖 Tech{' 🔒' if not tech_on else ''}", "eggs:tab:tech:0", style="danger" if not tech_on else ("success" if tab == "tech" else None)),
        btn_cb(f"🌟 Gold T{' 🔒' if not tech_on else ''}", "eggs:tab:tech_g:0", style="danger" if not tech_on else ("success" if tab == "tech_g" else None)),
    ]))

    if tab in ("fantasy", "fantasy_g") and not fant_on:
        blocks.append(blk_paragraph("Откройте Fantasy World в меню миров (после Cave)."))
        blocks.append(blk_buttons([btn_cb("Открыть Fantasy", "biomes:world:fantasy", style="danger")]))
    elif tab in ("tech", "tech_g") and not tech_on:
        blocks.append(blk_paragraph("Откройте 🤖 Tech World в меню миров (после ☁️ Heaven Island)."))
        blocks.append(blk_buttons([btn_cb("🚀 Открыть Tech World", "biomes:world:tech", style="danger")]))
    else:
        world_f = "tech" if tab.startswith("tech") else ("fantasy" if tab.startswith("fantasy") else "spawn")
        is_gold = tab.endswith("_g")
        cur_ico = "⚙️" if world_f == "tech" else ("🌟" if world_f == "fantasy" else "💰")
        pool = [e for e in EGGS if e["world"] == world_f]
        per = 6
        tp = max(1, (len(pool) + per - 1) // per)
        page = max(0, min(page, tp - 1))
        chunk = pool[page * per : (page + 1) * per]

        t_rows = []
        btn_buf: List[Dict[str, Any]] = []
        btn_rows: List[Dict[str, Any]] = []
        for e in chunk:
            ok_b = dom_on if e["biome"] == "dominus" else (e["biome"] in unlocked)
            cost = max(1, int(round(e["cost"] * (9 if is_gold else 1) * float(bon.get("egg_disc", 1.0)))))
            b_lbl = "Gate" if e["biome"] == "dominus" else BIOME_MAP[e["biome"]]["name"].split()[0]
            t_rows.append([
                rt_bold(f"{'🌟 ' if is_gold else ''}{e['name']}"),
                f"{fmt_num(cost)} {cur_ico}",
                "Открыто" if ok_b else f"🔒 {b_lbl}",
            ])
            btn_buf.append(btn_cb(
                f"{'' if ok_b else '🔒 '}{e['name'].replace(' Egg', '')}",
                f"eggs:v:{e['id']}:{'1' if is_gold else '0'}:{page}",
                style="success" if ok_b else "danger",
            ))
            if len(btn_buf) == 3:
                btn_rows.append(blk_buttons(btn_buf))
                btn_buf = []
        if btn_buf:
            btn_rows.append(blk_buttons(btn_buf))

        blocks.append(blk_table(t_rows, headers=["Яйцо", "Цена", "Доступ"]))
        blocks.extend(btn_rows)
        if tp > 1:
            nav: List[Dict[str, Any]] = []
            if page > 0:
                nav.append(btn_cb("⬅️", f"eggs:tab:{tab}:{page - 1}"))
            nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
            if page < tp - 1:
                nav.append(btn_cb("➡️", f"eggs:tab:{tab}:{page + 1}"))
            blocks.append(blk_buttons(nav))

    auto_del = parse_json_list(u.get("auto_delete_json"))
    blocks.append(blk_buttons([
        btn_cb(f"Auto-Delete ({len(auto_del)})", "eggs:autodel"),
        btn_cb("К фарму", "farm:home"),
    ]))
    await send_rich_screen(target, blocks)


async def render_egg_detail(
    target: Union[Message, CallbackQuery],
    uid: int,
    egg_id: str,
    golden: bool,
    back_page: int = 0,
    hatch_summary: Optional[Dict[str, Any]] = None,
) -> None:
    egg = EGG_MAP.get(egg_id)
    if not egg:
        await render_eggs_list(target, uid, "spawn", 0)
        return
    u = await db.get_user(uid)
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    dom_on = int(u.get("dominus_gate") or 0) == 1
    ok_b = dom_on if egg["biome"] == "dominus" else (egg["biome"] in unlocked)

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    cost = max(1, int(round(egg["cost"] * (9 if golden else 1) * float(bon.get("egg_disc", 1.0)))))
    cur_k = str(egg["cur"])
    cur_ico = "⚙️" if cur_k == "tech_coins" else ("🌟" if cur_k == "fantasy_coins" else "💰")
    cur_bal = int(u.get(cur_k) or 0)

    eff_drops = calc_egg_effective_chances(egg["drops"], bon["luck_mult"])

    t_rows = []
    for pid, eff_ch in eff_drops:
        m = PETS[pid]
        r_ico = RARITIES[m["rar"]]["ico"]
        raw_pw = int(round(m["power"] * (TIERS["golden"]["mult"] if golden else 1.0)))
        pw_s = fmt_pet_power_display(pid, raw_pw)
        ch_s = fmt_egg_chance(pid, eff_ch)
        t_rows.append([rt_bold(f"{r_ico} {m['name']}"), pw_s, (ch_s, "right")])

    luck_tag = f" | 🍀 x{bon['luck_mult']:g}" + (" | ✨ Magic" if (not golden and bon["has_magic_eggs"]) else "")
    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"{'Golden ' if golden else ''}{egg['name']} ({fmt_num(cost)} {cur_ico})")),
        blk_paragraph(f"Баланс: {fmt_num(cur_bal)} {cur_ico} | Места: {len(all_pets)}/{bon['inv_cap']} | КД {bon['hatch_cd']:g}с{luck_tag}"),
    ]
    ev_h = get_active_huge_event()
    if ev_h and (ev_h["egg_id"] == "any" or ev_h["egg_id"] == egg_id):
        _stk = f" ({ev_h['left']}/{ev_h['total']} ост.)" if ev_h["total"] > 0 else ""
        blocks.append(blk_paragraph(rt_bold("🚨 ИВЕНТ В ЭТОМ ЯЙЦЕ: "), f"{ev_h['huge_ico']} {ev_h['huge_name']} — шанс ??{_stk} ({fmt_left(ev_h['time_left'])})"))
    ah_blk = _auto_hatch_status_block(uid)
    if ah_blk:
        blocks.append(ah_blk)
    blocks.append(blk_table(t_rows, headers=["Питомец", "Сила", "Шанс"]))

    if hatch_summary:
        counts: Dict[str, int] = {}
        for item in hatch_summary["results"]:
            m = PETS[item["pet_id"]]
            lbl = (
                f"{RARITIES[m['rar']]['ico']}{TIERS[item['tier']]['ico']} {m['name']}"
                f"{' (удал.)' if item['deleted'] else ''}"
            )
            counts[lbl] = counts.get(lbl, 0) + 1
        blocks.append(blk_paragraph(rt_bold("Выпало: "), ", ".join(f"{k} x{v}" for k, v in counts.items())))
        if hatch_summary.get("huges"):
            blocks.append(blk_paragraph(rt_bold("HUGE: "), ", ".join(hatch_summary["huges"])))

    if ok_b:
        blocks.extend(_build_hatch_qty_buttons(uid, egg_id, golden, cost, cur_ico, bon, back_page))
    else:
        need_lbl = "Dominus Gate" if egg["biome"] == "dominus" else BIOME_MAP[egg["biome"]]["name"]
        blocks.append(blk_buttons([
            btn_cb(f"🔒 Нужен биом {need_lbl}", f"biomes:world:{egg['world']}", style="danger"),
        ]))

    if egg["world"] == "tech":
        back_tab = "tech_g" if golden else "tech"
    elif egg["world"] == "fantasy":
        back_tab = "fantasy_g" if golden else "fantasy"
    else:
        back_tab = "spawn_g" if golden else "spawn"

    blocks.append(blk_buttons([
        btn_cb("Назад", f"eggs:tab:{back_tab}:{back_page}"),
        btn_cb("Инвентарь", "inv:f:all:0"),
    ]))
    await send_rich_screen(target, blocks)


async def render_autodel_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    cur = set(parse_json_list(u.get("auto_delete_json")))
    t_rows = []
    btns: List[Dict[str, Any]] = []
    for rk in ("basic", "rare", "epic", "legendary"):
        r = RARITIES[rk]
        on = rk in cur
        t_rows.append([rt_bold(f"{r['ico']} {r['name']}"), "Удаляется" if on else "Остаётся"])
        btns.append(btn_cb(f"{r['name']}: {'вкл' if on else 'выкл'}", f"eggs:adt:{rk}", style="danger" if on else "success"))

    blocks = [
        blk_paragraph(rt_bold("Auto-Delete")),
        blk_paragraph(rt_italic("Mythical, Exclusive, Huge и проки Magic Eggs не автоудаляются.")),
        blk_table(t_rows, headers=["Редкость", "Статус"]),
        blk_buttons(btns[:2]),
        blk_buttons(btns[2:]),
        blk_buttons([btn_cb("Назад", "eggs:tab:spawn:0", style="primary")]),
    ]
    await send_rich_screen(target, blocks)


@router.message(F.text == "🥚 Яйца")
@router.message(Command("eggs"))
async def msg_eggs(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    u = await db.get_user(m.from_user.id)
    w = BIOME_MAP.get(u["current_biome"], BIOME_MAP["town"])["world"]
    tab = "tech" if w == "tech" else ("fantasy" if w == "fantasy" else "spawn")
    await render_eggs_list(m, m.from_user.id, tab, 0)


@router.callback_query(F.data.startswith("eggs:tab:"))
async def cb_eggs_tab(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, tab, p_s = cb.data.split(":")
    await render_eggs_list(cb, cb.from_user.id, tab, int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("eggs:v:"))
async def cb_eggs_view(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, eid, g_s, p_s = cb.data.split(":")
    await render_egg_detail(cb, cb.from_user.id, eid, g_s == "1", int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("eggs:hatch:"))
async def cb_eggs_hatch(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    parts = cb.data.split(":")
    eid, g_s, qty = parts[2], parts[3], int(parts[4])
    back_p = int(parts[5]) if len(parts) > 5 else 0
    ok, msg, res = await hatch_egg(cb.from_user.id, eid, g_s == "1", qty)
    if not ok:
        await cb.answer(msg, show_alert=False)
        return
    await render_egg_detail(cb, cb.from_user.id, eid, g_s == "1", back_p, hatch_summary=res)
    await cb.answer("Выпал Huge Cat!" if res.get("huges") else msg, show_alert=bool(res.get("huges")))


@router.callback_query(F.data.startswith("eggs:autostart:"))
async def cb_eggs_autostart(cb: CallbackQuery, bot: Bot) -> None:
    touch_player(cb.from_user.id)
    parts = cb.data.split(":")
    eid, g_s, qty, back_p = parts[2], parts[3], int(parts[4]), int(parts[5])
    ok, msg = await start_auto_hatch(cb.from_user.id, eid, g_s == "1", qty, bot, cb.message.chat.id)
    await cb.answer(msg, show_alert=not ok)
    await render_egg_detail(cb, cb.from_user.id, eid, g_s == "1", back_p)


@router.callback_query(F.data.startswith("eggs:autostop:"))
async def cb_eggs_autostop(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    parts = cb.data.split(":")
    eid, g_s, back_p = parts[2], parts[3], int(parts[4])
    _, msg = stop_auto_hatch(cb.from_user.id)
    await cb.answer(msg, show_alert=True)
    await render_egg_detail(cb, cb.from_user.id, eid, g_s == "1", back_p)


@router.callback_query(F.data.startswith("eggs:autostoplist:"))
async def cb_eggs_autostoplist(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, tab, p_s = cb.data.split(":")
    _, msg = stop_auto_hatch(cb.from_user.id)
    await cb.answer(msg, show_alert=True)
    await render_eggs_list(cb, cb.from_user.id, tab, int(p_s))


@router.callback_query(F.data == "eggs:autodel")
async def cb_eggs_autodel(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_autodel_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("eggs:adt:"))
async def cb_eggs_adt(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    rk = cb.data.split(":")[2]
    u = await db.get_user(cb.from_user.id)
    cur = set(parse_json_list(u.get("auto_delete_json")))
    if rk in cur:
        cur.remove(rk)
    else:
        cur.add(rk)
    await db.update_user(cb.from_user.id, auto_delete_json=json.dumps(sorted(cur)))
    await render_autodel_screen(cb, cb.from_user.id)
    await cb.answer("Сохранено")
