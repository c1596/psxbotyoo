"""Магазин яиц v2.0: Spawn World, Fantasy World I–II, Golden (×9), Limited Exclusive и Auto-Delete."""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional, Union

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from data_world import BIOME_MAP, EGG_MAP, EGGS, PETS, RARITIES, TIERS, fmt_left, fmt_num
from database import db
from engine import get_player_bonuses, hatch_egg, parse_json_list, touch_player
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()


def _normalize_egg_tab(tab: str) -> str:
    """Нормализует алиасы вкладок яиц для обратной совместимости."""
    aliases = {"normal": "spawn", "golden": "spawn_g"}
    t = aliases.get(tab, tab)
    return t if t in ("spawn", "spawn_g", "fantasy", "fantasy_g", "limited") else "spawn"


def _build_hatch_qty_buttons(
    egg_id: str,
    golden: bool,
    unit_cost: int,
    cur_ico: str,
    bon: Dict[str, Any],
    back_page: int,
) -> List[Dict[str, Any]]:
    """Собирает ряды кнопок открытия (x1 / x3 / x8 / x10 / x25) в зависимости от купленных Геймпассов."""
    g_flag = "1" if golden else "0"
    row1 = [btn_cb(f"🥚 x1 ({fmt_num(unit_cost)}{cur_ico})", f"eggs:hatch:{egg_id}:{g_flag}:1:{back_page}", style="success")]
    if bon["has_triple"]:
        row1.append(btn_cb(f"x3 ({fmt_num(unit_cost * 3)})", f"eggs:hatch:{egg_id}:{g_flag}:3:{back_page}", style="primary"))
    if bon["has_triple"] and bon["has_skip"]:
        row1.append(btn_cb(f"⚡ x8 ({fmt_num(unit_cost * 8)})", f"eggs:hatch:{egg_id}:{g_flag}:8:{back_page}", style="danger"))

    rows = [blk_buttons(row1)]
    if bon["has_auto_hatch"]:
        rows.append(blk_buttons([
            btn_cb(f"🤖 Auto x10 ({fmt_num(unit_cost * 10)})", f"eggs:hatch:{egg_id}:{g_flag}:10:{back_page}", style="primary"),
            btn_cb(f"🤖 Auto x25 ({fmt_num(unit_cost * 25)})", f"eggs:hatch:{egg_id}:{g_flag}:25:{back_page}", style="danger"),
        ]))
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
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    now = int(time.time())
    lim_on = db.cfg_int("lim_egg_active") == 1 and db.cfg_int("lim_egg_until") > now
    stk_on = db.cfg_int("stock_huge_active") == 1 and db.cfg_int("stock_huge_left") > 0

    tab_titles = {
        "spawn":     "🌍 Spawn World — Обычные",
        "spawn_g":   "🌟 Spawn World — Golden (×9)",
        "fantasy":   "✨ Fantasy I–II — Обычные",
        "fantasy_g": "🌟 Fantasy I–II — Golden (×9)",
        "limited":   "🩷 Limited Exclusive Egg",
    }

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🥚 EGG SHOP — {tab_titles[tab]}")),
        blk_paragraph(
            f"💰 {fmt_num(u['coins'])} • 🌟 {fmt_num(u['fantasy_coins'])} • 💎 {fmt_num(u['diamonds'])} "
            f"• 🍀 x{bon['luck_mult']:.2f} • Макс. за раз: x{bon['max_hatch']}"
        ),
    ]
    if stk_on:
        sh_id = db.cfg_str("stock_huge_id")
        sh_nm = PETS.get(sh_id, {}).get("name", sh_id)
        blocks.append(blk_paragraph(
            rt_bold("⏳ ТИРАЖНЫЙ HUGE АКТИВЕН: "),
            f"👑 {sh_nm} — осталось {db.cfg_int('stock_huge_left')}/{db.cfg_int('stock_huge_total')} (падает из ЛЮБОГО яйца!)",
        ))
    if last_note:
        blocks.append(blk_paragraph(rt_italic(last_note)))

    blocks.append(blk_buttons([
        btn_cb("🌍 Spawn", "eggs:tab:spawn:0", style="primary" if tab == "spawn" else None),
        btn_cb("🌟 Gold S", "eggs:tab:spawn_g:0", style="primary" if tab == "spawn_g" else None),
        btn_cb(f"🩷 Lim{' 🟢' if lim_on else ''}", "eggs:tab:limited:0", style="danger" if tab == "limited" else None),
    ]))
    blocks.append(blk_buttons([
        btn_cb(f"✨ Fantasy{' 🔒' if not fant_on else ''}", "eggs:tab:fantasy:0", style="success" if tab == "fantasy" else None),
        btn_cb(f"🌟 Gold F{' 🔒' if not fant_on else ''}", "eggs:tab:fantasy_g:0", style="success" if tab == "fantasy_g" else None),
    ]))

    if tab == "limited":
        if not lim_on:
            blocks.append(blk_paragraph(rt_italic("⏳ Лимитированное Exclusive Egg сейчас закрыто. Следи за ивентами сервера!")))
        else:
            ename = db.cfg_str("lim_egg_name")
            price = max(1, db.cfg_int("lim_egg_price"))
            huge_id = db.cfg_str("lim_egg_huge")
            h_meta = PETS.get(huge_id, PETS["huge_pegasus"])
            ex_n = await db.get_exist_count(huge_id, "normal")
            ex_rb = await db.get_exist_count(huge_id, "rainbow")
            left = db.cfg_int("lim_egg_until") - now
            blocks.append(blk_table([
                [rt_bold("🩷 Яйцо"), f"{ename} (⏳ {fmt_left(left)})"],
                [rt_bold("💎 Цена"), f"{fmt_num(price)} 💎 Diamonds"],
                [rt_bold("👑 Limited Huge"), f"{h_meta['ico']} {h_meta['name']} (1.9% • Exist: {ex_n})"],
                [rt_bold("🌈 Rainbow Huge"), f"🌈{h_meta['ico']} {h_meta['name']} (0.1% • Exist: {ex_rb})"],
                [rt_bold("🩷 Exclusive"), "Storm Cat (50%) • Nebula Dog (35%) • Galaxy Dominus (13%)"],
            ]))
            blocks.extend(_build_hatch_qty_buttons("limited_exclusive", False, price, "💎", bon, 0))
    elif tab in ("fantasy", "fantasy_g") and not fant_on:
        blocks.append(blk_paragraph("🔒 Сначала откройте ✨ Fantasy World через Пушку в 🗺 Миры и Биомы (250M 💰 после Cave)!"))
        blocks.append(blk_buttons([btn_cb("🗺 Открыть Fantasy World", "biomes:world:fantasy", style="danger")]))
    else:
        world_f = "fantasy" if tab.startswith("fantasy") else "spawn"
        is_gold = tab.endswith("_g")
        cur_ico = "🌟" if world_f == "fantasy" else "💰"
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
            cost = e["cost"] * (9 if is_gold else 1)
            b_lbl = "👑 Gate" if e["biome"] == "dominus" else BIOME_MAP[e["biome"]]["name"].split()[0]
            t_rows.append([
                rt_bold(f"{'🌟' if is_gold else ''}{e['ico']} {e['name']}"),
                f"{fmt_num(cost)} {cur_ico}",
                "✅" if ok_b else f"🔒 {b_lbl}",
            ])
            btn_buf.append(btn_cb(
                f"{e['ico']} {e['name'].replace(' Egg', '')}",
                f"eggs:v:{e['id']}:{'1' if is_gold else '0'}:{page}",
                style="success" if ok_b else None,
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
                nav.append(btn_cb("⬅️ Назад", f"eggs:tab:{tab}:{page - 1}"))
            nav.append(btn_cb(f"Стр. {page + 1}/{tp}", "noop"))
            if page < tp - 1:
                nav.append(btn_cb("Вперёд ➡️", f"eggs:tab:{tab}:{page + 1}"))
            blocks.append(blk_buttons(nav))

    auto_del = parse_json_list(u.get("auto_delete_json"))
    if not bon["has_triple"] or not bon["has_auto_hatch"]:
        blocks.append(blk_paragraph(rt_italic("💡 Совет: купи 🥚 Triple Eggs (x3/x8) или 🤖 Auto Hatch (x10/x25) в 🎫 Геймпассах!")))
    blocks.append(blk_buttons([
        btn_cb(f"🗑 Auto-Delete ({len(auto_del)})", "eggs:autodel"),
        btn_cb("🎫 Геймпассы", "gp:home", style="danger"),
        btn_cb("⛏ К фарму", "farm:home"),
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
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    cost = egg["cost"] * (9 if golden else 1)
    cur_ico = "🌟" if egg["cur"] == "fantasy_coins" else "💰"
    cur_bal = int(u["fantasy_coins"]) if egg["cur"] == "fantasy_coins" else int(u["coins"])

    t_rows = []
    for pid, ch in egg["drops"]:
        m = PETS[pid]
        r_ico = RARITIES[m["rar"]]["ico"]
        pw_s = "Best Friend" if m["rar"] == "huge" else fmt_num(m["power"] * (3 if golden else 1))
        t_rows.append([rt_bold(f"{r_ico}{m['ico']} {m['name']}"), f"⚡ {pw_s}", (f"{ch:g}%", "right")])

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"{'🌟 GOLDEN ' if golden else ''}{egg['ico']} {egg['name']} — {fmt_num(cost)} {cur_ico}")),
        blk_paragraph(f"Баланс: {fmt_num(cur_bal)} {cur_ico} • 🍀 Удача: x{bon['luck_mult']:.2f} • Инвентарь: {len(all_pets)}/{bon['inv_cap']}"),
        blk_table(t_rows, headers=["Питомец", "Сила", "Шанс"]),
    ]

    if hatch_summary:
        counts: Dict[str, int] = {}
        for item in hatch_summary["results"]:
            m = PETS[item["pet_id"]]
            lbl = (
                f"{RARITIES[m['rar']]['ico']}{TIERS[item['tier']]['ico']}{m['ico']} {m['name']}"
                f"{' ✨' if item['shiny'] else ''}{' (🗑)' if item['deleted'] else ''}"
            )
            counts[lbl] = counts.get(lbl, 0) + 1
        blocks.append(blk_paragraph(rt_bold("🎉 Выпало: "), ", ".join(f"{k} ×{v}" for k, v in counts.items())))
        if hatch_summary.get("huges"):
            blocks.append(blk_paragraph(rt_bold("🚨👑 HUGE DROP: "), ", ".join(hatch_summary["huges"])))

    blocks.extend(_build_hatch_qty_buttons(egg_id, golden, cost, cur_ico, bon, back_page))

    back_tab = ("fantasy_g" if golden else "fantasy") if egg["world"] == "fantasy" else ("spawn_g" if golden else "spawn")
    blocks.append(blk_buttons([
        btn_cb("🔙 К списку яиц", f"eggs:tab:{back_tab}:{back_page}"),
        btn_cb("🐾 Инвентарь", "inv:f:all:0"),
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
        t_rows.append([rt_bold(f"{r['ico']} {r['name']}"), "🗑 Автоудаляется" if on else "✅ Сохраняется"])
        btns.append(btn_cb(f"{'🗑' if on else '✅'} {r['name']}", f"eggs:adt:{rk}", style="danger" if on else "success"))

    blocks = [
        blk_paragraph(rt_bold("🗑 НАСТРОЙКА AUTO-DELETE")),
        blk_paragraph(rt_italic("Mythical, Exclusive, Huge и ✨ Shiny НИКОГДА не автоудаляются!")),
        blk_table(t_rows, headers=["Редкость", "Статус"]),
        blk_buttons(btns[:2]),
        blk_buttons(btns[2:]),
        blk_buttons([btn_cb("🔙 К яйцам", "eggs:tab:spawn:0", style="primary")]),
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
    await render_eggs_list(m, m.from_user.id, "fantasy" if w == "fantasy" else "spawn", 0)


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
        await cb.answer(msg, show_alert=True)
        return
    if eid == "limited_exclusive":
        counts: Dict[str, int] = {}
        for x in res["results"]:
            m = PETS[x["pet_id"]]
            k = f"{TIERS[x['tier']]['ico']}{m['ico']}{m['name']}{'✨' if x['shiny'] else ''}"
            counts[k] = counts.get(k, 0) + 1
        got_s = ", ".join(f"{k} ×{v}" for k, v in counts.items())
        note = f"🩷 Выпало: {got_s}" + (f" • 🚨 HUGE: {', '.join(res['huges'])}" if res.get("huges") else "")
        await cb.answer("👑 LIMITED HUGE!" if res.get("huges") else msg, show_alert=True)
        await render_eggs_list(cb, cb.from_user.id, "limited", 0, last_note=note)
        return
    await render_egg_detail(cb, cb.from_user.id, eid, g_s == "1", back_p, hatch_summary=res)
    await cb.answer("👑 HUGE DROP!" if res.get("huges") else msg, show_alert=bool(res.get("huges")))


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
    await cb.answer("Сохранено!")
