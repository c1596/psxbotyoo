"""6 машин PSX v1.2: Golden, Rainbow, Fusing 2.0, Upgrades, Enchanting Circle и 🟣 Dark Matter Machine."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any, Dict, List, Optional, Union

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from data_world import (
    ENCHANTS,
    FUSING_COST_FANTASY,
    FUSING_COST_SPAWN,
    FUSING_COST_TECH,
    GOLDEN_MACHINE_COSTS,
    MACHINE_ODDS,
    PETS,
    RAINBOW_MACHINE_COSTS,
    TIERS,
    UPGRADES_META,
    fmt_num,
    fmt_pet_power_display,
    parse_pet_enchants,
)
from database import db
from engine import (
    calc_pet_power,
    calc_top4_stat_avg,
    fmt_pet_name,
    get_fusing_cost_for_pets,
    get_user_power_cap,
    has_gp,
    parse_json_dict,
    parse_json_list,
    pick_quick_fuse_ids,
    roll_pet_enchant,
    run_fusing_machine_v2,
    run_tier_machine,
    sync_team_power_cache,
    touch_player,
)
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()

FUSE_BASKETS: Dict[int, List[int]] = {}


async def render_machines_hub(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    tp = has_gp(u, "teleport")
    fant_on = int(u.get("fantasy_unlocked") or 0) == 1
    dm_ok = ("dark_tech" in unlocked) or tp
    dm_jobs = await db.list_dm_jobs(uid)

    blocks = [
        blk_paragraph(rt_bold("🏭 Машины")),
        blk_paragraph(f"Баланс: 💎 {fmt_num(u['diamonds'])}" + (" | Teleport активен" if tp else "")),
        blk_table([
            [rt_bold("Golden Machine"), "Shop", "Доступна (3x, 250-1250💎)"],
            [rt_bold("Upgrades"), "Forest", "Доступна" if ("forest" in unlocked or tp) else "🔒 Forest"],
            [rt_bold("Fusing 2.0"), "Beach", "3-12 петов (2.5K/35K/85K💎)" if ("beach" in unlocked or tp) else "🔒 Beach"],
            [rt_bold("Rainbow Machine"), "Mine", "Доступна (7x, 400-2250💎)" if ("mine" in unlocked or tp) else "🔒 Mine"],
            [rt_bold("Enchanting Circle"), "Fantasy", "Вручную (10K💎)" if (fant_on or tp) else "🔒 Fantasy"],
            [rt_bold("🟣 Dark Matter"), "Dark Tech", f"x20 ({len(dm_jobs)} в очереди)" if dm_ok else "🔒 Dark Tech"],
        ], headers=["Машина", "Локация", "Статус"]),
        blk_buttons([
            btn_cb("🌟 Golden", "mch:tier:normal", style="primary"),
            btn_cb("⬆️ Upgrades", "mch:upg", style="success"),
            btn_cb("🧬 Fusing 2.0", "mch:fuse:0"),
        ]),
        blk_buttons([
            btn_cb("🌈 Rainbow", "mch:tier:golden", style="danger"),
            btn_cb("🔮 Enchanting", "mch:ench:0", style="primary"),
            btn_cb("🟣 Dark Matter", "dm:home", style="danger" if dm_ok else None),
        ]),
    ]
    await send_rich_screen(target, blocks)


async def render_tier_machine_picker(target: Union[Message, CallbackQuery], uid: int, from_tier: str) -> None:
    all_pets = await db.get_pets(uid)
    free = [
        p for p in all_pets
        if p["tier"] == from_tier
        and int(p["equipped"]) == 0
        and int(p["is_locked"]) == 0
        and not p.get("plaza_lot_id")
        and int(p.get("in_bank") or 0) == 0
        and PETS.get(p["pet_id"], {}).get("rar") not in ("exclusive", "huge")
    ]
    cnt_map = Counter(p["pet_id"] for p in free)
    title = "Golden Machine (3x)" if from_tier == "normal" else "Rainbow Machine (7x)"
    desc = "1-6 одинаковых стат-петов (13%..100%). Exclusive, Huge, Банк и Плаза не участвуют."

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for pid, cnt in cnt_map.most_common(9):
        m = PETS.get(pid)
        if not m:
            continue
        best_n = min(6, cnt)
        t_rows.append([rt_bold(m["name"]), f"{cnt} шт.", f"до {MACHINE_ODDS[best_n]}%"])
        buf.append(btn_cb(f"{m['name'][:11]} ({cnt})", f"mch:pick:{from_tier}:{pid}", style="success" if cnt >= 6 else "primary"))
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
        blk_buttons([btn_cb("Назад", "mch:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_tier_machine_confirm(target: Union[Message, CallbackQuery], uid: int, from_tier: str, pet_id: str) -> None:
    all_pets = await db.get_pets(uid)
    cnt = sum(
        1 for p in all_pets
        if p["pet_id"] == pet_id and p["tier"] == from_tier
        and int(p["equipped"]) == 0 and int(p["is_locked"]) == 0
        and not p.get("plaza_lot_id") and int(p.get("in_bank") or 0) == 0
    )
    m = PETS.get(pet_id)
    if not m or cnt <= 0 or m["rar"] in ("exclusive", "huge"):
        await render_tier_machine_picker(target, uid, from_tier)
        return
    costs_map = GOLDEN_MACHINE_COSTS if from_tier == "normal" else RAINBOW_MACHINE_COSTS
    t_rows = [
        [f"{n} шт.", f"{MACHINE_ODDS[n]}%", f"{fmt_num(costs_map[n])} 💎"]
        for n in range(1, min(6, cnt) + 1)
    ]
    btns = [
        btn_cb(f"{n} шт ({MACHINE_ODDS[n]}%)", f"mch:run:{from_tier}:{pet_id}:{n}", style="success" if n == 6 else "primary")
        for n in range(1, min(6, cnt) + 1)
    ]
    blocks = [
        blk_paragraph(rt_bold(f"{'Golden' if from_tier == 'normal' else 'Rainbow'} | {m['name']} (есть: {cnt})")),
        blk_table(t_rows, headers=["Кол-во", "Шанс", "Цена"]),
        blk_buttons(btns[:3]),
    ]
    if len(btns) > 3:
        blocks.append(blk_buttons(btns[3:]))
    blocks.append(blk_buttons([btn_cb("Назад", f"mch:tier:{from_tier}")]))
    await send_rich_screen(target, blocks)


async def render_fusing_screen(
    target: Union[Message, CallbackQuery],
    uid: int,
    page: int = 0,
    last_log: Optional[str] = None,
) -> None:
    u = await db.get_user(uid)
    if not has_gp(u, "teleport") and "beach" not in set(parse_json_list(u.get("unlocked_biomes_json"))):
        await send_rich_screen(target, [
            blk_paragraph(rt_bold("🧬 Fusing Machine 2.0 (Beach)")),
            blk_paragraph("Откройте биом Beach (75K 💰) или купите Teleport."),
            blk_buttons([btn_cb("Открыть Beach", "biomes:world:spawn", style="primary"), btn_cb("Назад", "mch:home")]),
        ])
        return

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
    eligible.sort(
        key=lambda p: float(PETS[p["pet_id"]]["power"]) * TIERS.get(p["tier"], TIERS["normal"])["mult"],
        reverse=True,
    )
    elig_by_id = {int(p["id"]): p for p in eligible}

    basket = [iid for iid in FUSE_BASKETS.get(uid, []) if iid in elig_by_id][:12]
    FUSE_BASKETS[uid] = basket
    sel_pets = [elig_by_id[iid] for iid in basket]
    sel_set = set(basket)

    cost = get_fusing_cost_for_pets(sel_pets) if sel_pets else FUSING_COST_SPAWN
    per = 6
    tp = max(1, (len(eligible) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = eligible[page * per : (page + 1) * per]

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for p in chunk:
        iid = int(p["id"])
        on = iid in sel_set
        base_pw = int(round(PETS[p["pet_id"]]["power"] * TIERS.get(p["tier"], TIERS["normal"])["mult"]))
        t_rows.append([
            rt_bold(f"{'☑️ ' if on else '⬜ '}{fmt_pet_name(p)}"),
            (fmt_num(base_pw), "right"),
        ])
        pm = PETS[p["pet_id"]]
        t_ico = TIERS.get(p["tier"], TIERS["normal"])["ico"]
        buf.append(btn_cb(
            f"{'☑️' if on else '+'}{t_ico}{pm['name'][:9]}",
            f"mch:ftog:{iid}:{page}",
            style="success" if on else None,
        ))
        if len(buf) == 3:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))
    if not t_rows:
        t_rows.append(["Нет свободных петов (Basic-Legendary)", "-"])

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"mch:fuse:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"mch:fuse:{page + 1}"))

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🧬 Fusing Machine 2.0 | Корзина: {len(basket)}/12")),
        blk_paragraph(
            f"Баланс: 💎 {fmt_num(u['diamonds'])} | Цена: {fmt_num(FUSING_COST_SPAWN)}/{fmt_num(FUSING_COST_FANTASY)}/{fmt_num(FUSING_COST_TECH)}💎"
        ),
        blk_paragraph(rt_italic("Положите 3-12 свободных петов (без Dark Matter). Результат — сюрприз из открытых биомов.")),
    ]
    if last_log:
        blocks.append(blk_paragraph(rt_bold(last_log)))

    blocks.append(blk_table(t_rows, headers=["Питомец (свободный)", "Баз. сила"]))
    blocks.extend(btn_rows)
    blocks.append(blk_buttons(nav))
    blocks.append(blk_buttons([
        btn_cb("⚡ 6 одинаковых", f"mch:fq:same6:{page}", style="primary"),
        btn_cb("⚡ 12 слабых", f"mch:fq:trash12:{page}", style="primary"),
        btn_cb("🧹 Сброс", f"mch:fclr:{page}"),
    ]))

    if 3 <= len(basket) <= 12:
        can_pay = int(u["diamonds"]) >= cost
        blocks.append(blk_buttons([
            btn_cb(f"🧬 СЛИТЬ ({len(basket)} шт. — {fmt_num(cost)}💎)", "mch:fexec", style="danger" if can_pay else None),
        ]))
    else:
        blocks.append(blk_buttons([btn_cb(f"Выберите от 3 до 12 петов ({len(basket)}/3)", "noop")]))

    blocks.append(blk_buttons([btn_cb("Назад", "mch:home")]))
    await send_rich_screen(target, blocks)


async def render_enchant_picker(target: Union[Message, CallbackQuery], uid: int, page: int = 0) -> None:
    u = await db.get_user(uid)
    if int(u.get("fantasy_unlocked") or 0) != 1 and not has_gp(u, "teleport"):
        await send_rich_screen(target, [
            blk_paragraph(rt_bold("Enchanting Circle (Fantasy)")),
            blk_paragraph("Откройте Fantasy World или купите Teleport."),
            blk_buttons([
                btn_cb("Fantasy World", "biomes:world:fantasy", style="danger"),
                btn_cb("Магазин", "gp:home", style="primary"),
            ]),
            blk_buttons([btn_cb("Назад", "mch:home")]),
        ])
        return

    all_pets = await db.get_pets(uid)
    cap = get_user_power_cap(u)
    top4_avg = calc_top4_stat_avg(all_pets, power_cap=cap)
    eligible = [
        p for p in all_pets
        if not p.get("plaza_lot_id") and int(p.get("in_bank") or 0) == 0
        and PETS.get(p["pet_id"], {}).get("rar") not in ("mythical", "exclusive", "huge")
    ]
    eligible.sort(key=lambda p: (int(p["equipped"]), calc_pet_power(p, top4_avg, power_cap=cap)), reverse=True)
    cost = max(1000, db.cfg_int("enchant_cost_gems"))

    per = 7
    tp = max(1, (len(eligible) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = eligible[page * per : (page + 1) * per]

    t_rows = []
    btn_buf: List[Dict[str, Any]] = []
    btn_rows: List[Dict[str, Any]] = []
    for p in chunk:
        eks = parse_pet_enchants(p.get("enchant"))
        e_lbl = ", ".join(ENCHANTS[k]["name"] for k in eks) if eks else "-"
        t_rows.append([rt_bold(fmt_pet_name(p)), e_lbl])
        pm = PETS.get(p["pet_id"], {"name": p["pet_id"]})
        btn_buf.append(btn_cb(f"{'• ' if p['equipped'] else ''}{pm['name'][:11]}", f"mch:ench_p:{p['id']}", style="primary"))
        if len(btn_buf) == 3:
            btn_rows.append(blk_buttons(btn_buf))
            btn_buf = []
    if btn_buf:
        btn_rows.append(blk_buttons(btn_buf))
    if not t_rows:
        t_rows.append(["Нет подходящих петов", "-"])

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"mch:ench:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"mch:ench:{page + 1}"))

    blocks = [
        blk_paragraph(rt_bold(f"Enchanting Circle ({fmt_num(u['diamonds'])} 💎 | {fmt_num(cost)}💎/крутка)")),
        blk_paragraph(rt_italic("Только вручную (1-2 чары). Доступны чары Tech Coins III/V! Mythical/Ex/Huge не перероллятся.")),
        blk_table(t_rows, headers=["Питомец", "Чары"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("Список чар", "mch:elist:0"), btn_cb("Назад", "mch:home")]),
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
    if not p or p.get("plaza_lot_id") or int(p.get("in_bank") or 0) == 1:
        await render_enchant_picker(target, uid, 0)
        return
    meta = PETS.get(p["pet_id"], {"rar": "basic"})
    if meta["rar"] in ("mythical", "exclusive", "huge"):
        await render_enchant_picker(target, uid, 0)
        return

    all_pets = await db.get_pets(uid)
    cap = get_user_power_cap(u)
    top4_avg = calc_top4_stat_avg(all_pets, power_cap=cap)
    pw = calc_pet_power(p, top4_avg, power_cap=cap)
    cost = max(1000, db.cfg_int("enchant_cost_gems"))
    eks = parse_pet_enchants(p.get("enchant"))
    cur_e = ", ".join(f"{ENCHANTS[k]['ico']} {ENCHANTS[k]['name']}" for k in eks) if eks else "Нет"

    blocks: List[Dict[str, Any]] = [blk_paragraph(rt_bold(f"Энчант | {fmt_pet_name(p)}"))]
    if last_log:
        blocks.append(blk_paragraph(rt_italic(last_log)))
    blocks.append(blk_table([
        [rt_bold("Сила"), fmt_pet_power_display(p["pet_id"], pw)],
        [rt_bold("Текущие чары"), cur_e],
        [rt_bold("Баланс / Цена"), f"💎 {fmt_num(u['diamonds'])} | {fmt_num(cost)}💎 за крутку"],
        [rt_bold("Unique чары"), "Super Teamwork, Glittering, Magnet, Royalty"],
    ]))
    blocks.append(blk_buttons([
        btn_cb(f"🔮 Зачаровать ({fmt_num(cost)}💎)", f"mch:eroll:{inst_id}", style="primary"),
    ]))
    blocks.append(blk_buttons([
        btn_cb("Список чар", f"mch:elist:{inst_id}"),
        btn_cb("К списку петов", "mch:ench:0"),
    ]))
    await send_rich_screen(target, blocks)


async def render_enchant_list(target: Union[Message, CallbackQuery], back_inst_id: int = 0) -> None:
    rollable = [m for m in ENCHANTS.values() if m.get("rollable")]
    t_rows = [[rt_bold(f"{m['ico']} {m['name']}"), m["desc"]] for m in rollable]
    back_cb = f"mch:ench_p:{back_inst_id}" if back_inst_id > 0 else "mch:ench:0"
    await send_rich_screen(target, [
        blk_paragraph(rt_bold("Список энчантов")),
        blk_table(t_rows, headers=["Энчант", "Эффект"]),
        blk_buttons([btn_cb("Назад", back_cb, style="primary")]),
    ])


async def render_upgrades_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    if "forest" not in set(parse_json_list(u.get("unlocked_biomes_json"))) and not has_gp(u, "teleport"):
        await send_rich_screen(target, [
            blk_paragraph(rt_bold("Улучшения (Forest)")),
            blk_paragraph("Откройте Forest (10K 💰) или купите Teleport."),
            blk_buttons([btn_cb("Открыть Forest", "biomes:world:spawn", style="primary"), btn_cb("Назад", "mch:home")]),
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
            cost_s = "MAX"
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
        blk_paragraph(rt_bold(f"Улучшения (💎 {fmt_num(u['diamonds'])})")),
        blk_table(t_rows, headers=["Улучшение", "Ур.", "Цена"]),
        *btn_rows,
        blk_buttons([btn_cb("Назад", "mch:home")]),
    ]
    await send_rich_screen(target, blocks)


@router.message(F.text == "🏭 Машины")
@router.message(Command("machines", "enchant", "fuse"))
async def msg_machines(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    txt = (m.text or "").lower()
    if "enchant" in txt:
        await render_enchant_picker(m, m.from_user.id, 0)
    elif "fuse" in txt:
        await render_fusing_screen(m, m.from_user.id, 0)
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
async def cb_mch_fuse_compat(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_fusing_screen(cb, cb.from_user.id, 0)
    await cb.answer()


@router.callback_query(F.data.startswith("mch:fuse:"))
async def cb_mch_fuse_page(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_fusing_screen(cb, cb.from_user.id, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("mch:ftog:"))
async def cb_mch_ftog(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, p_s = cb.data.split(":")
    uid, iid = cb.from_user.id, int(iid_s)
    basket = FUSE_BASKETS.setdefault(uid, [])
    if iid in basket:
        basket.remove(iid)
    else:
        if len(basket) >= 12:
            await cb.answer("Максимум 12 питомцев в корзине.", show_alert=True)
            return
        basket.append(iid)
    await render_fusing_screen(cb, uid, int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("mch:fq:"))
async def cb_mch_fq(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, mode, p_s = cb.data.split(":")
    uid = cb.from_user.id
    ids = await pick_quick_fuse_ids(uid, mode)
    if len(ids) < 3:
        await cb.answer("Недостаточно подходящих свободных питомцев.", show_alert=True)
        return
    FUSE_BASKETS[uid] = ids
    await cb.answer(f"Выбрано {len(ids)} петов")
    await render_fusing_screen(cb, uid, int(p_s))


@router.callback_query(F.data.startswith("mch:fclr:"))
async def cb_mch_fclr(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    FUSE_BASKETS.pop(cb.from_user.id, None)
    await cb.answer("Корзина очищена")
    await render_fusing_screen(cb, cb.from_user.id, int(cb.data.split(":")[2]))


@router.callback_query(F.data == "mch:fexec")
async def cb_mch_fexec(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    basket = list(FUSE_BASKETS.get(uid, []))
    ok, msg = await run_fusing_machine_v2(uid, basket)
    if ok:
        FUSE_BASKETS.pop(uid, None)
    await cb.answer(msg, show_alert=True)
    await render_fusing_screen(cb, uid, 0, last_log=msg if ok else None)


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
    iid = int(cb.data.split(":")[2])
    ok, msg = await roll_pet_enchant(cb.from_user.id, iid)
    await cb.answer(msg, show_alert=not ok)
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
        await cb.answer("Уже MAX")
        return
    cost = meta["costs"][lv]
    if int(u["diamonds"]) < cost:
        await cb.answer(f"Нужно {fmt_num(cost)} 💎.", show_alert=True)
        return
    up[k] = lv + 1
    await db.add_currency(uid, diamonds=-cost)
    await db.update_user(uid, upgrades_json=json.dumps(up))
    await sync_team_power_cache(uid)
    await cb.answer(f"{meta['name']} -> ур. {lv + 1}", show_alert=True)
    await render_upgrades_screen(cb, uid)
