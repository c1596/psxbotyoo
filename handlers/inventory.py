"""Инвентарь v1.2: поддержка 🟣 Dark Matter, 🏦 Банк, 🏛 Плаза, RAP и анти-буст кап силы."""

from __future__ import annotations

from typing import Any, Dict, List, Union

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from data_world import (
    COLLECTION_MILESTONES,
    ENCHANTS,
    PETS,
    RARITIES,
    TIERS,
    fmt_num,
    fmt_pet_power_display,
    parse_pet_enchants,
)
from database import db
from engine import (
    calc_pet_power,
    calc_team_power,
    calc_top4_stat_avg,
    equip_best_team,
    fmt_pet_name,
    get_player_bonuses,
    get_user_power_cap,
    sync_team_power_cache,
    touch_player,
)
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()


async def render_inventory(target: Union[Message, CallbackQuery], uid: int, flt: str = "all", page: int = 0) -> None:
    if flt not in ("all", "eq", "huge", "dm", "ench"):
        flt = "all"
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    cap = get_user_power_cap(u)
    team_pwr, top4_avg = calc_team_power(all_pets, bon["dmg_mult"], power_cap=cap)

    filtered = list(all_pets)
    if flt == "eq":
        filtered = [p for p in filtered if int(p["equipped"]) == 1 and not p.get("plaza_lot_id")]
    elif flt == "huge":
        filtered = [p for p in filtered if PETS.get(p["pet_id"], {}).get("rar") in ("huge", "exclusive")]
    elif flt == "dm":
        filtered = [p for p in filtered if str(p.get("tier") or "") == "dark_matter"]
    elif flt == "ench":
        filtered = [p for p in filtered if bool(parse_pet_enchants(p.get("enchant")))]

    filtered.sort(key=lambda p: (int(p["equipped"]), calc_pet_power(p, top4_avg, power_cap=cap)), reverse=True)
    per = 7
    tp = max(1, (len(filtered) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = filtered[page * per : (page + 1) * per]

    t_rows = []
    p_btns: List[Dict[str, Any]] = []
    btn_rows: List[Dict[str, Any]] = []
    for p in chunk:
        pw = calc_pet_power(p, top4_avg, power_cap=cap)
        pw_disp = fmt_pet_power_display(p["pet_id"], pw)
        if p.get("plaza_lot_id"):
            st = "🏷 Плаза"
        elif int(p["equipped"]):
            st = "Команда"
        elif int(p["is_locked"]):
            st = "🔒"
        else:
            st = "-"
        t_rows.append([rt_bold(fmt_pet_name(p)), (pw_disp, "right"), st])
        pm = PETS.get(p["pet_id"], {"ico": "🐾", "name": p["pet_id"]})
        p_btns.append(btn_cb(
            f"{'• ' if p['equipped'] else ('🏷 ' if p.get('plaza_lot_id') else '')}{pm['name'][:11]}",
            f"inv:v:{p['id']}:{flt}:{page}",
        ))
        if len(p_btns) == 3:
            btn_rows.append(blk_buttons(p_btns))
            p_btns = []
    if p_btns:
        btn_rows.append(blk_buttons(p_btns))
    if not t_rows:
        t_rows.append(["Пусто", "-", "-"])

    eq_cnt = sum(1 for p in all_pets if int(p["equipped"]) == 1 and not p.get("plaza_lot_id"))
    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🐾 Инвентарь ({len(all_pets)}/{bon['inv_cap']})")),
        blk_paragraph(f"Сила команды: {fmt_num(team_pwr)} ({eq_cnt}/{bon['equip_slots']})"),
        blk_buttons([
            btn_cb("Все", "inv:f:all:0", style="primary" if flt == "all" else None),
            btn_cb("Команда", "inv:f:eq:0", style="success" if flt == "eq" else None),
            btn_cb("🟣 DM", "inv:f:dm:0", style="danger" if flt == "dm" else None),
            btn_cb("Ex/Huge", "inv:f:huge:0", style="danger" if flt == "huge" else None),
        ]),
        blk_table(t_rows, headers=["Питомец", "Сила", "Статус"]),
        *btn_rows,
    ]
    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"inv:f:{flt}:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"inv:f:{flt}:{page + 1}"))
    blocks.append(blk_buttons(nav))
    blocks.append(blk_buttons([
        btn_cb("Equip Best", "inv:best", style="success"),
        btn_cb("Удалить слабых", "inv:delweak", style="danger"),
    ]))
    blocks.append(blk_buttons([
        btn_cb("🏦 Банк", "bnk:home", style="primary"),
        btn_cb("📖 Индекс", "idx:0"),
        btn_cb("Чары", "inv:f:ench:0", style="primary" if flt == "ench" else None),
    ]))
    await send_rich_screen(target, blocks)


async def render_pet_detail(
    target: Union[Message, CallbackQuery],
    uid: int,
    inst_id: int,
    flt: str = "all",
    back_page: int = 0,
) -> None:
    p = await db.get_pet(uid, inst_id)
    if not p or int(p.get("in_bank") or 0) == 1:
        await render_inventory(target, uid, flt, back_page)
        return
    u = await db.get_user(uid)
    cap = get_user_power_cap(u)
    all_pets = await db.get_pets(uid)
    top4_avg = calc_top4_stat_avg(all_pets, power_cap=cap)
    pw = calc_pet_power(p, top4_avg, power_cap=cap)
    uncapped_pw = calc_pet_power(p, calc_top4_stat_avg(all_pets, power_cap=None), power_cap=None)

    meta = PETS.get(p["pet_id"], {"name": p["pet_id"], "ico": "🐾", "rar": "basic", "power": 1})
    rar = RARITIES[meta["rar"]]
    tier = TIERS.get(p["tier"], TIERS["normal"])
    on_plaza = bool(p.get("plaza_lot_id"))

    eks = parse_pet_enchants(p.get("enchant"))
    ench_txt = ", ".join(f"{ENCHANTS[k]['ico']} {ENCHANTS[k]['name']}" for k in eks) if eks else "Нет"

    pw_disp = fmt_pet_power_display(p["pet_id"], pw)
    if meta["rar"] == "huge":
        pw_disp += " (Best Friend: 100% топ-4)"
    elif cap is not None and uncapped_pw > pw:
        pw_disp += f" (кап мира; полн. {fmt_num(uncapped_pw)})"

    rap = await db.get_pet_rap(str(p["pet_id"]), str(p["tier"]))
    status_s = (
        f"🏷 На Плазе ({fmt_num(p.get('plaza_price') or 0)}💎)"
        if on_plaza else
        f"{'В команде' if p['equipped'] else 'В инвентаре'} | {'🔒 Замок' if p['is_locked'] else 'Открыт'}"
    )

    rows = [
        [rt_bold("Питомец"), fmt_pet_name(p)],
        [rt_bold("Редкость"), f"{rar['ico']} {rar['name']} | {tier['name']}"],
        [rt_bold("Сила"), pw_disp],
        [rt_bold("Чары"), ench_txt],
        [rt_bold("RAP (Плаза)"), f"{fmt_num(rap)} 💎" if rap else "нет сделок"],
        [rt_bold("Статус"), status_s],
    ]
    if meta["rar"] in ("huge", "exclusive"):
        ex = await db.get_exist_count(p["pet_id"], p["tier"])
        rows.append([rt_bold("Exist"), f"{ex:,} (№{int(p['serial_num']):04d})"])

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold("Питомец")),
        blk_table(rows),
    ]
    if on_plaza:
        blocks.append(blk_buttons([
            btn_cb("🏛 Открыть лот на Плазе", f"plz:v:{p['plaza_lot_id']}:mine:0", style="primary"),
        ]))
    else:
        can_enchant = meta["rar"] not in ("mythical", "exclusive", "huge")
        act_row1 = [
            btn_cb("Снять" if p["equipped"] else "Надеть", f"inv:eq:{inst_id}:{flt}:{back_page}", style="success" if not p["equipped"] else "primary"),
        ]
        if can_enchant:
            act_row1.append(btn_cb("Зачаровать", f"mch:ench_p:{inst_id}", style="primary"))
        blocks.append(blk_buttons(act_row1))

        act_row2 = [btn_cb("Снять замок" if p["is_locked"] else "Замок", f"inv:lck:{inst_id}:{flt}:{back_page}")]
        if not p["equipped"]:
            act_row2.append(btn_cb("🏦 В Банк", f"inv:bank:{inst_id}:{flt}:{back_page}", style="primary"))
        if not p["equipped"] and not p["is_locked"]:
            act_row2.append(btn_cb("🏛 На Плазу", f"plz:spick:{inst_id}", style="primary"))
        blocks.append(blk_buttons(act_row2))
        if not p["equipped"] and not p["is_locked"]:
            blocks.append(blk_buttons([btn_cb("🗑 Удалить", f"inv:del:{inst_id}:{flt}:{back_page}", style="danger")]))

    blocks.append(blk_buttons([btn_cb("Назад", f"inv:f:{flt}:{back_page}")]))
    await send_rich_screen(target, blocks)


async def render_collection_screen(target: Union[Message, CallbackQuery], uid: int, page: int = 0) -> None:
    entries = await db.get_collection_entries(uid)
    total_cnt = len(entries)
    all_pids = list(PETS.keys())
    per = 10
    tp = max(1, (len(all_pids) + per - 1) // per)
    page = max(0, min(page, tp - 1))

    t_rows = []
    for pid in all_pids[page * per : (page + 1) * per]:
        m = PETS[pid]
        marks = (
            f"{'✅' if f'{pid}:normal' in entries else '⬜'}"
            f"{'🌟' if f'{pid}:golden' in entries else '⬜'}"
            f"{'🌈' if f'{pid}:rainbow' in entries else '⬜'}"
            f"{'🟣' if f'{pid}:dark_matter' in entries else '⬜'}"
        )
        t_rows.append([rt_bold(f"{RARITIES[m['rar']]['ico']} {m['name']}"), marks])

    m_lines = [f"{'✅' if total_cnt >= need else '🔒'} {need}: {desc}" for need, _, desc in COLLECTION_MILESTONES]
    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"idx:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"idx:{page + 1}"))

    blocks = [
        blk_paragraph(rt_bold(f"📖 Коллекция ({total_cnt})")),
        blk_paragraph(rt_italic(" | ".join(m_lines))),
        blk_table(t_rows, headers=["Питомец", "N / G / RB / DM"]),
        blk_buttons(nav),
        blk_buttons([btn_cb("Инвентарь", "inv:f:all:0", style="primary")]),
    ]
    await send_rich_screen(target, blocks)


@router.message(F.text == "🐾 Инвентарь")
@router.message(Command("inv", "pets"))
async def msg_inv(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_inventory(m, m.from_user.id, "all", 0)


@router.callback_query(F.data.startswith("inv:p:"))
async def cb_inv_p_compat(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_inventory(cb, cb.from_user.id, "all", int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("inv:f:"))
async def cb_inv_f(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, flt, p_s = cb.data.split(":")
    await render_inventory(cb, cb.from_user.id, flt, int(p_s))
    await cb.answer()


@router.callback_query(F.data == "inv:best")
async def cb_inv_best(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    cnt, pwr = await equip_best_team(cb.from_user.id)
    await cb.answer(f"Надето {cnt} петов, сила: {fmt_num(pwr)}", show_alert=False)
    await render_inventory(cb, cb.from_user.id, "all", 0)


@router.callback_query(F.data == "inv:delweak")
async def cb_inv_delweak(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    all_pets = await db.get_pets(uid)
    to_del = [
        int(p["id"]) for p in all_pets
        if int(p["equipped"]) == 0
        and int(p["is_locked"]) == 0
        and not p.get("plaza_lot_id")
        and int(p.get("in_bank") or 0) == 0
        and str(p.get("tier") or "normal") != "dark_matter"
        and not parse_pet_enchants(p.get("enchant"))
        and PETS.get(p["pet_id"], {}).get("rar") in ("basic", "rare", "epic")
    ]
    if not to_del:
        await cb.answer("Нет лишних Basic/Rare/Epic петов без чар.", show_alert=True)
        return
    cnt = await db.delete_pets(uid, to_del)
    await cb.answer(f"Удалено {cnt} слабых петов", show_alert=True)
    await render_inventory(cb, uid, "all", 0)


@router.callback_query(F.data.startswith("inv:v:"))
async def cb_inv_v(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    parts = cb.data.split(":")
    iid = int(parts[2])
    flt = parts[3] if len(parts) >= 5 else "all"
    page = int(parts[4]) if len(parts) >= 5 else int(parts[3])
    await render_pet_detail(cb, cb.from_user.id, iid, flt, page)
    await cb.answer()


@router.callback_query(F.data.startswith("inv:bank:"))
async def cb_inv_bank(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, flt, p_s = cb.data.split(":")
    ok, msg = await db.bank_deposit_pet(cb.from_user.id, int(iid_s))
    if ok:
        await sync_team_power_cache(cb.from_user.id)
    await cb.answer(msg, show_alert=not ok)
    await render_inventory(cb, cb.from_user.id, flt, int(p_s))


@router.callback_query(F.data.startswith("inv:lck:"))
async def cb_inv_lck(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, flt, p_s = cb.data.split(":")
    p = await db.get_pet(cb.from_user.id, int(iid_s))
    if p and p.get("plaza_lot_id"):
        await cb.answer("Сначала снимите питомца со стенда Плазы.", show_alert=True)
        return
    ok, val = await db.toggle_pet_lock(cb.from_user.id, int(iid_s))
    await cb.answer("Замок включён" if val else "Замок снят" if ok else "Не найден")
    await render_pet_detail(cb, cb.from_user.id, int(iid_s), flt, int(p_s))


@router.callback_query(F.data.startswith("inv:eq:"))
async def cb_inv_eq(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, flt, p_s = cb.data.split(":")
    uid, iid = cb.from_user.id, int(iid_s)
    p = await db.get_pet(uid, iid)
    if p and (p.get("plaza_lot_id") or int(p.get("in_bank") or 0) == 1):
        await cb.answer("Нельзя надеть питомца, пока он на Плазе или в Банке.", show_alert=True)
        return
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    eq_ids = [int(x["id"]) for x in all_pets if int(x["equipped"]) == 1 and not x.get("plaza_lot_id")]
    if iid in eq_ids:
        eq_ids.remove(iid)
    else:
        if len(eq_ids) >= bon["equip_slots"]:
            await cb.answer(f"Все слоты заняты ({bon['equip_slots']}/{bon['equip_slots']}).", show_alert=True)
            return
        eq_ids.append(iid)
    await db.set_equipped_ids(uid, eq_ids)
    await sync_team_power_cache(uid)
    await render_pet_detail(cb, uid, iid, flt, int(p_s))
    await cb.answer("Команда обновлена")


@router.callback_query(F.data.startswith("inv:del:"))
async def cb_inv_del(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, flt, p_s = cb.data.split(":")
    cnt = await db.delete_pets(cb.from_user.id, [int(iid_s)])
    await cb.answer("Удалён" if cnt else "Нельзя удалить надетого, под замком, в Банке или на Плазе.", show_alert=not cnt)
    await render_inventory(cb, cb.from_user.id, flt, int(p_s))


@router.callback_query(F.data.startswith("idx:"))
async def cb_idx(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_collection_screen(cb, cb.from_user.id, int(cb.data.split(":")[1]))
    await cb.answer()
