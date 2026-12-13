"""🏛 Trading Plaza + 📊 RAP (/plaza), 🕵️‍♂️ Traveling Merchant (/merchant) и 🎁 Free Gifts (/gifts)."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Union

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import config
from data_world import (
    BOOSTS_META,
    ENCHANTS,
    FREE_GIFTS_SCHEDULE,
    PETS,
    RARITIES,
    TIERS,
    fmt_left,
    fmt_num,
    fmt_pet_power_display,
    parse_pet_enchants,
)
from database import db
from engine import (
    calc_pet_power,
    calc_top4_stat_avg,
    fmt_pet_name,
    get_player_bonuses,
    sync_team_power_cache,
    touch_player,
)
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()


class PlazaFSM(StatesGroup):
    enter_price = State()


def _fmt_lot_pet_short(lot: Dict[str, Any]) -> str:
    m = PETS.get(str(lot["pet_id"]), {"name": str(lot["pet_id"]), "rar": "basic"})
    r_ico = RARITIES.get(m["rar"], RARITIES["basic"])["ico"]
    t_ico = TIERS.get(str(lot["tier"]), TIERS["normal"])["ico"]
    sn = f" #{int(lot['serial_num']):04d}" if int(lot.get("serial_num") or 0) > 0 else ""
    return f"{r_ico}{t_ico} {m['name']}{sn}".strip()


# -------------------- 🏛 TRADING PLAZA + 📊 RAP --------------------

async def render_plaza_home(
    target: Union[Message, CallbackQuery],
    uid: int,
    flt: str = "all",
    page: int = 0,
) -> None:
    if flt not in ("all", "ex", "myth", "cheap", "mine"):
        flt = "all"
    u = await db.get_user(uid)
    per = 6
    lots, tot = await db.list_plaza_lots(flt, uid, page, per)
    tp = max(1, (tot + per - 1) // per)
    page = max(0, min(page, tp - 1))

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []

    for lot in lots:
        rap = await db.get_pet_rap(str(lot["pet_id"]), str(lot["tier"]))
        rap_s = fmt_num(rap) if rap else "нет"
        is_mine = int(lot["seller_id"]) == uid
        t_rows.append([
            rt_bold(_fmt_lot_pet_short(lot)),
            f"{fmt_num(lot['price_gems'])}💎",
            f"RAP: {rap_s}",
        ])
        pm = PETS.get(str(lot["pet_id"]), {"name": str(lot["pet_id"])})
        buf.append(btn_cb(
            f"{'• ' if is_mine else ''}{pm['name'][:10]} ({fmt_num(lot['price_gems'])})",
            f"plz:v:{lot['lot_id']}:{flt}:{page}",
            style="success" if is_mine else "primary",
        ))
        if len(buf) == 2:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))
    if not t_rows:
        t_rows.append(["Стенды пусты", "-", "-"])

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"plz:f:{flt}:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp} ({tot})", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"plz:f:{flt}:{page + 1}"))

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🏛 Trading Plaza (комиссия {config.PLAZA_FEE_PCT}%)")),
        blk_paragraph(f"Баланс: 💎 {fmt_num(u['diamonds'])} | Лимит стенда: {config.PLAZA_MAX_LOTS_PER_USER} лотов"),
        blk_buttons([
            btn_cb("Все", "plz:f:all:0", style="primary" if flt == "all" else None),
            btn_cb("Ex/Huge", "plz:f:ex:0", style="danger" if flt == "ex" else None),
            btn_cb("Mythical", "plz:f:myth:0", style="danger" if flt == "myth" else None),
        ]),
        blk_buttons([
            btn_cb("Дешевле", "plz:f:cheap:0", style="success" if flt == "cheap" else None),
            btn_cb("Мои лоты", "plz:f:mine:0", style="primary" if flt == "mine" else None),
            btn_cb("🤝 P2P Трейд", "tr:home"),
        ]),
        blk_table(t_rows, headers=["Питомец", "Цена", "RAP"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([
            btn_cb("➕ Выставить пета", "plz:sell:0", style="success"),
            btn_cb("К фарму", "farm:home"),
        ]),
    ]
    await send_rich_screen(target, blocks)


async def render_plaza_lot_detail(
    target: Union[Message, CallbackQuery],
    uid: int,
    lot_id: int,
    flt: str = "all",
    back_page: int = 0,
) -> None:
    lot = await db.get_plaza_lot(lot_id)
    if not lot:
        await render_plaza_home(target, uid, flt, back_page)
        return
    u = await db.get_user(uid)
    pid = str(lot["pet_id"])
    tier = str(lot["tier"])
    meta = PETS.get(pid, {"name": pid, "rar": "basic", "power": 1})
    rar = RARITIES.get(meta["rar"], RARITIES["basic"])
    t_meta = TIERS.get(tier, TIERS["normal"])
    rap = await db.get_pet_rap(pid, tier)
    eks = parse_pet_enchants(lot.get("enchant"))
    ench_s = ", ".join(f"{ENCHANTS[k]['ico']} {ENCHANTS[k]['name']}" for k in eks) if eks else "Нет"

    base_pw = int(meta["power"]) if meta["rar"] == "exclusive" else int(round(meta["power"] * t_meta["mult"]))
    pw_s = fmt_pet_power_display(pid, base_pw)
    is_mine = int(lot["seller_id"]) == uid

    rows = [
        [rt_bold("Питомец"), _fmt_lot_pet_short(lot)],
        [rt_bold("Редкость / Тир"), f"{rar['ico']} {rar['name']} | {t_meta['name']}"],
        [rt_bold("Баз. сила"), pw_s],
        [rt_bold("Чары"), ench_s],
        [rt_bold("Цена / RAP"), f"💎 {fmt_num(lot['price_gems'])} | RAP: {fmt_num(rap) + '💎' if rap else 'нет сделок'}"],
        [rt_bold("Продавец"), str(lot.get("seller_name") or lot["seller_id"])[:22]],
    ]
    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🏛 Лот #{lot_id}")),
        blk_paragraph(f"Ваш баланс: 💎 {fmt_num(u['diamonds'])}"),
        blk_table(rows),
    ]
    if is_mine:
        blocks.append(blk_buttons([
            btn_cb("Снять со стенда", f"plz:can:{lot_id}:{flt}:{back_page}", style="danger"),
        ]))
    else:
        can_buy = int(u["diamonds"]) >= int(lot["price_gems"])
        blocks.append(blk_buttons([
            btn_cb(
                f"Купить за {fmt_num(lot['price_gems'])} 💎",
                f"plz:buy:{lot_id}:{flt}:{back_page}",
                style="success" if can_buy else None,
            ),
        ]))
    blocks.append(blk_buttons([btn_cb("Назад на Плазу", f"plz:f:{flt}:{back_page}")]))
    await send_rich_screen(target, blocks)


async def render_plaza_sell_picker(target: Union[Message, CallbackQuery], uid: int, page: int = 0) -> None:
    all_pets = await db.get_pets(uid)
    top4_avg = calc_top4_stat_avg(all_pets)
    avail = [
        p for p in all_pets
        if int(p["equipped"]) == 0 and int(p["is_locked"]) == 0 and not p.get("plaza_lot_id")
    ]
    avail.sort(key=lambda p: calc_pet_power(p, top4_avg), reverse=True)

    per = 7
    tp = max(1, (len(avail) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = avail[page * per : (page + 1) * per]

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for p in chunk:
        pw = calc_pet_power(p, top4_avg)
        t_rows.append([rt_bold(fmt_pet_name(p)), (fmt_pet_power_display(p["pet_id"], pw), "right")])
        pm = PETS.get(p["pet_id"], {"name": p["pet_id"]})
        buf.append(btn_cb(pm["name"][:12], f"plz:spick:{p['id']}", style="primary"))
        if len(buf) == 3:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))
    if not t_rows:
        t_rows.append(["Нет свободных петов (снимите с команды и 🔒)", "-"])

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"plz:sell:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"plz:sell:{page + 1}"))

    await send_rich_screen(target, [
        blk_paragraph(rt_bold("➕ Выставить питомца на Trading Plaza")),
        blk_paragraph(rt_italic(f"Выберите свободного пета (комиссия при продаже: {config.PLAZA_FEE_PCT}%).")),
        blk_table(t_rows, headers=["Питомец", "Сила"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("Назад на Плазу", "plz:home")]),
    ])


@router.message(Command("plaza"))
async def cmd_plaza(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_plaza_home(m, m.from_user.id, "all", 0)


@router.callback_query(F.data == "plz:home")
async def cb_plz_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_plaza_home(cb, cb.from_user.id, "all", 0)
    await cb.answer()


@router.callback_query(F.data.startswith("plz:f:"))
async def cb_plz_f(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, flt, p_s = cb.data.split(":")
    await render_plaza_home(cb, cb.from_user.id, flt, int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("plz:v:"))
async def cb_plz_v(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, lid_s, flt, p_s = cb.data.split(":")
    await render_plaza_lot_detail(cb, cb.from_user.id, int(lid_s), flt, int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("plz:sell:"))
async def cb_plz_sell(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_plaza_sell_picker(cb, cb.from_user.id, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("plz:spick:"))
async def cb_plz_spick(cb: CallbackQuery, state: FSMContext) -> None:
    touch_player(cb.from_user.id)
    iid = int(cb.data.split(":")[2])
    p = await db.get_pet(cb.from_user.id, iid)
    if not p or int(p["equipped"]) or int(p["is_locked"]) or p.get("plaza_lot_id"):
        await cb.answer("Питомец недоступен для выставления.", show_alert=True)
        return
    rap = await db.get_pet_rap(str(p["pet_id"]), str(p["tier"]))
    rap_hint = f" (текущий RAP: {fmt_num(rap)}💎)" if rap else ""
    await state.set_state(PlazaFSM.enter_price)
    await state.update_data(inst_id=iid)
    await cb.message.answer(
        f"🏛 Введите цену в 💎 Diamonds для <b>{fmt_pet_name(p)}</b>{rap_hint}\n"
        f"(от 100 до 500 000 000, комиссия {config.PLAZA_FEE_PCT}%):",
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(PlazaFSM.enter_price)
async def fsm_plz_price(m: Message, state: FSMContext) -> None:
    data = await state.get_data()
    iid = int(data.get("inst_id", 0))
    await state.clear()
    raw = (m.text or "").replace(" ", "").replace(",", "").strip().lower()
    try:
        if raw.endswith("k"):
            price = int(float(raw[:-1]) * 1_000)
        elif raw.endswith("m"):
            price = int(float(raw[:-1]) * 1_000_000)
        else:
            price = int(raw)
    except ValueError:
        await m.answer("Введите число (например: 25000 или 1.5m).")
        return
    ok, msg = await db.create_plaza_lot(m.from_user.id, iid, price)
    await m.answer(msg)
    await render_plaza_home(m, m.from_user.id, "mine", 0)


@router.callback_query(F.data.startswith("plz:can:"))
async def cb_plz_can(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, lid_s, flt, p_s = cb.data.split(":")
    ok, msg = await db.cancel_plaza_lot(cb.from_user.id, int(lid_s))
    await cb.answer(msg, show_alert=not ok)
    await render_plaza_home(cb, cb.from_user.id, flt, int(p_s))


@router.callback_query(F.data.startswith("plz:buy:"))
async def cb_plz_buy(cb: CallbackQuery, bot: Bot) -> None:
    touch_player(cb.from_user.id)
    _, _, lid_s, flt, p_s = cb.data.split(":")
    uid = cb.from_user.id
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    if len(all_pets) >= bon["inv_cap"]:
        await cb.answer(f"Инвентарь полон ({len(all_pets)}/{bon['inv_cap']}).", show_alert=True)
        return

    ok, msg, info = await db.buy_plaza_lot(uid, int(lid_s))
    await cb.answer(msg, show_alert=True)
    if ok and info:
        await sync_team_power_cache(uid)
        await sync_team_power_cache(info["seller_id"])
        pm = PETS.get(info["pet_id"], {"name": info["pet_id"]})
        t_lbl = TIERS.get(info["tier"], TIERS["normal"])["ico"]
        try:
            await bot.send_message(
                info["seller_id"],
                f"🏛 <b>Продажа на Trading Plaza!</b>\n"
                f"Куплен {t_lbl} {pm['name']} за <b>{fmt_num(info['price'])} 💎</b> "
                f"(вам начислено <b>+{fmt_num(info['payout'])} 💎</b> с учётом комиссии {config.PLAZA_FEE_PCT}%).",
                parse_mode="HTML",
            )
        except Exception:
            pass
    await render_plaza_home(cb, uid, flt, int(p_s))


# -------------------- 🕵️‍♂️ TRAVELING MERCHANT (/merchant) --------------------

async def render_merchant_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    visit, wait_sec = await db.get_or_spawn_merchant(force=False)
    if not visit:
        await send_rich_screen(target, [
            blk_paragraph(rt_bold("🕵️‍♂️ Traveling Merchant")),
            blk_paragraph(f"Торговец сейчас в пути. Следующий визит через: {fmt_left(wait_sec)}."),
            blk_buttons([
                btn_cb("🔄 Проверить", "mrc:home", style="primary"),
                btn_cb("К фарму", "farm:home"),
            ]),
        ])
        return

    vid = int(visit["id"])
    left = max(0, int(visit["ends_at"]) - int(time.time()))
    buys = await db.get_merchant_user_buys(vid, uid)

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for lot in visit.get("lots") or []:
        sl = int(lot["slot"])
        lim = int(lot["limit"])
        used = buys.get(sl, 0)
        price = int(lot["price"])
        if lot["kind"] == "boost":
            bm = BOOSTS_META.get(str(lot["boost_key"]), {"ico": "🧪", "name": str(lot["boost_key"])})
            nm = f"{bm['ico']} {bm['name']} x{lot['qty']}"
            short = f"{bm['name'].split()[0]} x{lot['qty']}"
        else:
            pid = str(lot["pet_id"])
            tier = str(lot["tier"])
            pm = PETS.get(pid, {"name": pid, "rar": "basic"})
            t_ico = TIERS.get(tier, TIERS["normal"])["ico"]
            nm = f"{RARITIES[pm['rar']]['ico']}{t_ico} {pm['name']}".strip()
            short = f"{t_ico}{pm['name'][:10]}".strip()

        t_rows.append([rt_bold(nm), f"{fmt_num(price)}💎", f"{used}/{lim}"])
        if used < lim:
            buf.append(btn_cb(
                f"{short} ({fmt_num(price)}💎)",
                f"mrc:buy:{vid}:{sl}",
                style="success" if int(u["diamonds"]) >= price else "primary",
            ))
        else:
            buf.append(btn_cb(f"✅ {short}", "noop"))
        if len(buf) == 2:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))

    await send_rich_screen(target, [
        blk_paragraph(rt_bold(f"🕵️‍♂️ Traveling Merchant (уйдёт через {fmt_left(left)})")),
        blk_paragraph(f"Ваш баланс: 💎 {fmt_num(u['diamonds'])}"),
        blk_table(t_rows, headers=["Товар", "Цена", "Куплено"]),
        *btn_rows,
        blk_buttons([btn_cb("🔄 Обновить", "mrc:home"), btn_cb("К фарму", "farm:home")]),
    ])


@router.message(Command("merchant"))
async def cmd_merchant(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_merchant_screen(m, m.from_user.id)


@router.callback_query(F.data == "mrc:home")
async def cb_mrc_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_merchant_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("mrc:buy:"))
async def cb_mrc_buy(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, vid_s, sl_s = cb.data.split(":")
    uid = cb.from_user.id
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    if len(all_pets) >= bon["inv_cap"]:
        await cb.answer(f"Инвентарь полон ({len(all_pets)}/{bon['inv_cap']}).", show_alert=True)
        return
    ok, msg = await db.buy_merchant_lot(uid, int(vid_s), int(sl_s))
    await cb.answer(msg, show_alert=True)
    await render_merchant_screen(cb, uid)


# -------------------- 🎁 FREE GIFTS (/gifts) --------------------

async def render_gifts_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    started_at, claimed = await db.get_free_gifts_state(uid)
    elapsed = max(0, int(time.time()) - started_at)

    t_rows = []
    ready_btns: List[Dict[str, Any]] = []
    for idx, wait_s, rew_g, rew_b, lbl in FREE_GIFTS_SCHEDULE:
        if idx in claimed:
            st = "✅ Собран"
        elif elapsed >= wait_s:
            st = "🎁 Готов!"
            ready_btns.append(btn_cb(f"🎁 Забрать #{idx}", f"gft:cl:{idx}", style="success"))
        else:
            st = f"⏳ {fmt_left(wait_s - elapsed)}"
        t_rows.append([rt_bold(f"#{idx} ({lbl})"), f"+{fmt_num(rew_g)}💎 +{rew_b}🧪", st])

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🎁 Free Gifts ({len(claimed)}/{len(FREE_GIFTS_SCHEDULE)} сегодня)")),
        blk_paragraph(rt_italic("Таймер запускается при первом входе за день и обновляется в 00:00 UTC.")),
        blk_table(t_rows, headers=["Подарок", "Награда", "Статус"]),
    ]
    for i in range(0, len(ready_btns), 2):
        blocks.append(blk_buttons(ready_btns[i : i + 2]))
    blocks.append(blk_buttons([
        btn_cb("🔄 Обновить", "gft:home", style="primary"),
        btn_cb("К фарму", "farm:home"),
    ]))
    await send_rich_screen(target, blocks)


@router.message(Command("gifts", "freegifts"))
async def cmd_gifts(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_gifts_screen(m, m.from_user.id)


@router.callback_query(F.data == "gft:home")
async def cb_gft_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_gifts_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("gft:cl:"))
async def cb_gft_cl(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    idx = int(cb.data.split(":")[2])
    _, msg = await db.claim_free_gift(cb.from_user.id, idx)
    await cb.answer(msg, show_alert=True)
    await render_gifts_screen(cb, cb.from_user.id)
