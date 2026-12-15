"""Магазин PSX v1.2: 13 Геймпассов (+ Magic Eggs / Super Magnet) и 5 волн Exclusive Shop (14 петов)."""

from __future__ import annotations

from typing import Any, Dict, List, Union

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, LabeledPrice, Message, PreCheckoutQuery

from data_world import ENCHANTS, EXCLUSIVE_SHOP, GAMEPASSES, PETS, fmt_num, parse_pet_enchants
from database import db
from engine import (
    check_exclusive_gem_req,
    get_player_bonuses,
    has_gp,
    parse_json_list,
    sync_team_power_cache,
    touch_player,
)
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()

GP_KEYS: List[str] = list(GAMEPASSES.keys())
EX_KEYS: List[str] = list(EXCLUSIVE_SHOP.keys())


async def render_gamepasses_shop(target: Union[Message, CallbackQuery], uid: int, page: int = 0) -> None:
    u = await db.get_user(uid)
    owned = set(parse_json_list((u or {}).get("gamepasses_json")))

    per = 6
    tp = max(1, (len(GP_KEYS) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = GP_KEYS[page * per : (page + 1) * per]

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []

    for gk in chunk:
        m = GAMEPASSES[gk]
        is_o = gk in owned
        price_s = "Куплен" if is_o else f"⭐ {m['stars']} / 💎 {fmt_num(m['gems'])}"
        t_rows.append([rt_bold(f"{m['ico']} {m['name']}"), price_s])
        buf.append(btn_cb(
            f"{'✅ ' if is_o else ''}{m['name'][:13]}",
            f"gp:v:{gk}:{page}",
            style="success" if is_o else "primary",
        ))
        if len(buf) == 2:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"gp:p:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"gp:p:{page + 1}"))

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🛒 Магазин | Геймпассы ({len(owned)}/{len(GP_KEYS)})")),
        blk_paragraph(f"Баланс: 💎 {fmt_num(u['diamonds'])} | Оплата за ⭐ Stars или 💎"),
        blk_buttons([
            btn_cb(f"🎫 Геймпассы ({len(GP_KEYS)})", "shop:tab:gp:0", style="primary"),
            btn_cb(f"🩷 Exclusive Shop ({len(EX_KEYS)})", "shop:tab:ex:0"),
        ]),
        blk_table(t_rows, headers=["Геймпасс", "Цена (⭐ / 💎)"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("К фарму", "farm:home"), btn_cb("Профиль", "gp:prof")]),
    ]
    await send_rich_screen(target, blocks)


async def render_gamepass_detail(target: Union[Message, CallbackQuery], uid: int, gp_key: str, back_page: int = 0) -> None:
    m = GAMEPASSES.get(gp_key)
    if not m:
        await render_gamepasses_shop(target, uid, back_page)
        return
    u = await db.get_user(uid)
    is_o = has_gp(u, gp_key)
    req_k = m.get("req")
    req_ok = (not req_k) or has_gp(u, req_k)
    req_lbl = f"Нужен {GAMEPASSES[req_k]['name']}" if req_k else "Нет"

    rows = [
        [rt_bold("Геймпасс"), f"{m['ico']} {m['name']}"],
        [rt_bold("Эффект"), m["desc"]],
        [rt_bold("Условие"), "Выполнено" if req_ok else f"🔒 {req_lbl}"],
        [rt_bold("Stars"), f"⭐ {m['stars']} Telegram Stars"],
        [rt_bold("Diamonds"), f"💎 {fmt_num(m['gems'])} (есть {fmt_num(u['diamonds'])})"],
        [rt_bold("Статус"), "Куплен" if is_o else "Не куплен"],
    ]

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"{m['ico']} {m['name']}")),
        blk_table(rows),
    ]
    if not is_o:
        if req_ok:
            blocks.append(blk_buttons([
                btn_cb(f"⭐ Купить ({m['stars']})", f"gp:buys:{gp_key}", style="danger"),
                btn_cb(f"💎 Купить ({fmt_num(m['gems'])})", f"gp:buyg:{gp_key}:{back_page}", style="success"),
            ]))
        else:
            blocks.append(blk_paragraph(rt_italic(f"Сначала купите {req_lbl}.")))
    blocks.append(blk_buttons([btn_cb("Назад", f"gp:p:{back_page}")]))
    await send_rich_screen(target, blocks)


async def render_exclusive_shop(target: Union[Message, CallbackQuery], uid: int, page: int = 0) -> None:
    u = await db.get_user(uid)
    per = 6
    tp = max(1, (len(EX_KEYS) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = EX_KEYS[page * per : (page + 1) * per]

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []

    for ex_id in chunk:
        m = EXCLUSIVE_SHOP[ex_id]
        pw_s = fmt_num(PETS[ex_id]["power"])
        gem_ok, _ = check_exclusive_gem_req(u, ex_id)
        t_rows.append([
            rt_bold(f"🩷 {m['name']} ({pw_s})"),
            m["wave"],
            f"⭐ {m['stars']} / {'💎' if gem_ok else '🔒'} {fmt_num(m['gems'])}",
        ])
        buf.append(btn_cb(f"{m['ico']} {m['name']}", f"ex:v:{ex_id}:{page}", style="primary" if gem_ok else None))
        if len(buf) == 2:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"shop:tab:ex:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"shop:tab:ex:{page + 1}"))

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold("🛒 Exclusive Shop (Волны 1-5)")),
        blk_paragraph(f"Баланс: 💎 {fmt_num(u['diamonds'])} | Покупка за 💎 открывается по мере прогресса биомов"),
        blk_buttons([
            btn_cb(f"🎫 Геймпассы ({len(GP_KEYS)})", "shop:tab:gp:0"),
            btn_cb(f"🩷 Exclusive Shop ({len(EX_KEYS)})", "shop:tab:ex:0", style="danger"),
        ]),
        blk_table(t_rows, headers=["Питомец (Сила)", "Волна", "Цена (⭐ / 💎)"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("К фарму", "farm:home"), btn_cb("Инвентарь", "inv:f:huge:0")]),
    ]
    await send_rich_screen(target, blocks)


async def render_exclusive_detail(target: Union[Message, CallbackQuery], uid: int, ex_id: str, back_page: int = 0) -> None:
    m = EXCLUSIVE_SHOP.get(ex_id)
    if not m or ex_id not in PETS:
        await render_exclusive_shop(target, uid, back_page)
        return
    u = await db.get_user(uid)
    eks = parse_pet_enchants(m["enchants"])
    ench_s = ", ".join(f"{ENCHANTS[k]['ico']} {ENCHANTS[k]['name']}" for k in eks) if eks else "-"
    ex_cnt = await db.get_exist_count(ex_id, "normal")
    base_pw = fmt_num(PETS[ex_id]["power"])
    gem_ok, gem_err = check_exclusive_gem_req(u, ex_id)

    rows = [
        [rt_bold("Питомец"), f"🩷 {m['ico']} {m['name']} ({m['wave']})"],
        [rt_bold("Фикс. сила"), base_pw],
        [rt_bold("Родные чары"), ench_s],
        [rt_bold("Exist"), f"{ex_cnt:,}"],
        [rt_bold("Stars"), f"⭐ {m['stars']} Telegram Stars (доступно сразу)"],
        [rt_bold("Diamonds"), f"💎 {fmt_num(m['gems'])} ({'доступно' if gem_ok else '🔒 ' + m.get('req_lbl', '')})"],
    ]
    buy_btns = [btn_cb(f"⭐ Купить ({m['stars']})", f"ex:buys:{ex_id}", style="danger")]
    if gem_ok:
        buy_btns.append(btn_cb(f"💎 Купить ({fmt_num(m['gems'])})", f"ex:buyg:{ex_id}:{back_page}", style="success"))
    else:
        buy_btns.append(btn_cb(f"🔒 За 💎 ({m.get('req_lbl', '')})", f"ex:buyg:{ex_id}:{back_page}"))

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🩷 {m['name']}")),
        blk_table(rows),
    ]
    if not gem_ok and gem_err:
        blocks.append(blk_paragraph(rt_italic(gem_err)))
    blocks.append(blk_buttons(buy_btns))
    blocks.append(blk_buttons([btn_cb("Назад", f"shop:tab:ex:{back_page}")]))
    await send_rich_screen(target, blocks)


@router.message(F.text.in_({"🛒 Магазин", "🎫 Геймпассы"}))
@router.message(Command("shop", "gamepasses", "gp", "exclusive"))
async def msg_shop(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    if "exclusive" in (m.text or "").lower():
        await render_exclusive_shop(m, m.from_user.id, 0)
    else:
        await render_gamepasses_shop(m, m.from_user.id, 0)


@router.callback_query(F.data == "gp:home")
async def cb_gp_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_gamepasses_shop(cb, cb.from_user.id, 0)
    await cb.answer()


@router.callback_query(F.data.startswith("shop:tab:"))
async def cb_shop_tab(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, tab, p_s = cb.data.split(":")
    if tab == "ex":
        await render_exclusive_shop(cb, cb.from_user.id, int(p_s))
    else:
        await render_gamepasses_shop(cb, cb.from_user.id, int(p_s))
    await cb.answer()


@router.callback_query(F.data == "gp:prof")
async def cb_gp_prof(cb: CallbackQuery) -> None:
    from handlers.menu_farm import render_profile_screen
    touch_player(cb.from_user.id)
    await render_profile_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("gp:p:"))
async def cb_gp_page(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_gamepasses_shop(cb, cb.from_user.id, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("gp:v:"))
async def cb_gp_view(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, gk, p_s = cb.data.split(":")
    await render_gamepass_detail(cb, cb.from_user.id, gk, int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("ex:v:"))
async def cb_ex_view(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    parts = cb.data.split(":")
    await render_exclusive_detail(cb, cb.from_user.id, parts[2], int(parts[3]) if len(parts) > 3 else 0)
    await cb.answer()


@router.callback_query(F.data.startswith("gp:buyg:"))
async def cb_gp_buy_gems(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, gk, p_s = cb.data.split(":")
    m = GAMEPASSES.get(gk)
    if not m:
        await cb.answer("Геймпасс не найден.", show_alert=True)
        return
    uid = cb.from_user.id
    u = await db.get_user(uid)
    if has_gp(u, gk):
        await cb.answer("Уже куплен.", show_alert=True)
        return
    req_k = m.get("req")
    if req_k and not has_gp(u, req_k):
        await cb.answer(f"Сначала купите {GAMEPASSES[req_k]['name']}.", show_alert=True)
        return
    cost = int(m["gems"])
    if int(u["diamonds"]) < cost:
        await cb.answer(f"Нужно {fmt_num(cost)} 💎.", show_alert=True)
        return
    await db.add_currency(uid, diamonds=-cost)
    await db.grant_gamepass(uid, gk)
    await sync_team_power_cache(uid)
    await db.log_player(uid, "shop", f"Купил GP {m['name']} за {fmt_num(cost)}💎")
    await cb.answer(f"Куплено: {m['name']}", show_alert=True)
    await render_gamepass_detail(cb, uid, gk, int(p_s))


@router.callback_query(F.data.startswith("ex:buyg:"))
async def cb_ex_buy_gems(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    parts = cb.data.split(":")
    ex_id = parts[2]
    back_p = int(parts[3]) if len(parts) > 3 else 0
    m = EXCLUSIVE_SHOP.get(ex_id)
    if not m or ex_id not in PETS:
        await cb.answer("Питомец не найден.", show_alert=True)
        return
    uid = cb.from_user.id
    u = await db.get_user(uid)
    gem_ok, gem_err = check_exclusive_gem_req(u, ex_id)
    if not gem_ok:
        await cb.answer(gem_err, show_alert=True)
        return
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_pets)
    if len(all_pets) >= bon["inv_cap"]:
        await cb.answer(f"Инвентарь полон ({len(all_pets)}/{bon['inv_cap']}).", show_alert=True)
        return
    cost = int(m["gems"])
    if int(u["diamonds"]) < cost:
        await cb.answer(f"Нужно {fmt_num(cost)} 💎.", show_alert=True)
        return
    await db.add_currency(uid, diamonds=-cost)
    _, sn = await db.add_pet(uid, ex_id, "normal", enchant=m["enchants"])
    await sync_team_power_cache(uid)
    await db.log_player(uid, "shop", f"Купил Exclusive {m['name']} #{sn:04d} за {fmt_num(cost)}💎")
    await cb.answer(f"Куплен {m['name']} #{sn:04d}", show_alert=True)
    await render_exclusive_detail(cb, uid, ex_id, back_p)


@router.callback_query(F.data.startswith("gp:buys:"))
async def cb_gp_buy_stars(cb: CallbackQuery, bot: Bot) -> None:
    touch_player(cb.from_user.id)
    gk = cb.data.split(":")[2]
    m = GAMEPASSES.get(gk)
    if not m:
        await cb.answer("Товар не найден.", show_alert=True)
        return
    uid = cb.from_user.id
    u = await db.get_user(uid)
    if has_gp(u, gk):
        await cb.answer("Уже куплен.", show_alert=True)
        return
    req_k = m.get("req")
    if req_k and not has_gp(u, req_k):
        await cb.answer(f"Сначала купите {GAMEPASSES[req_k]['name']}.", show_alert=True)
        return
    try:
        await bot.send_invoice(
            chat_id=cb.message.chat.id,
            title=f"{m['ico']} {m['name']}",
            description=m["desc"],
            payload=f"gp:{gk}:{uid}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label=m["name"], amount=max(1, int(m["stars"])))],
        )
        await cb.answer("Счёт Stars отправлен")
    except Exception as exc:
        await cb.answer(f"Ошибка оплаты: {str(exc)[:140]}", show_alert=True)


@router.callback_query(F.data.startswith("ex:buys:"))
async def cb_ex_buy_stars(cb: CallbackQuery, bot: Bot) -> None:
    touch_player(cb.from_user.id)
    ex_id = cb.data.split(":")[2]
    m = EXCLUSIVE_SHOP.get(ex_id)
    if not m or ex_id not in PETS:
        await cb.answer("Питомец не найден.", show_alert=True)
        return
    uid = cb.from_user.id
    try:
        await bot.send_invoice(
            chat_id=cb.message.chat.id,
            title=f"🩷 {m['name']} ({m['wave']})",
            description=m["desc"],
            payload=f"ex:{ex_id}:{uid}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label=m["name"], amount=max(1, int(m["stars"])))],
        )
        await cb.answer("Счёт Stars отправлен")
    except Exception as exc:
        await cb.answer(f"Ошибка оплаты: {str(exc)[:140]}", show_alert=True)


@router.pre_checkout_query(F.invoice_payload.startswith("gp:") | F.invoice_payload.startswith("ex:"))
async def on_shop_pre_checkout(pcq: PreCheckoutQuery) -> None:
    parts = pcq.invoice_payload.split(":")
    if len(parts) < 3:
        await pcq.answer(ok=False, error_message="Товар не найден.")
        return
    kind, key = parts[0], parts[1]
    if kind == "gp":
        if key not in GAMEPASSES:
            await pcq.answer(ok=False, error_message="Геймпасс не найден.")
            return
        u = await db.get_user(pcq.from_user.id)
        if has_gp(u, key):
            await pcq.answer(ok=False, error_message="Геймпасс уже куплен.")
            return
        req_k = GAMEPASSES[key].get("req")
        if req_k and not has_gp(u, req_k):
            await pcq.answer(ok=False, error_message=f"Нужен {GAMEPASSES[req_k]['name']}.")
            return
        await pcq.answer(ok=True)
        return
    if kind == "ex":
        if key not in EXCLUSIVE_SHOP or key not in PETS:
            await pcq.answer(ok=False, error_message="Питомец не найден.")
            return
        await pcq.answer(ok=True)
        return
    await pcq.answer(ok=False, error_message="Неизвестный товар.")


@router.message(F.successful_payment)
async def on_shop_successful_payment(m: Message) -> None:
    sp = m.successful_payment
    if not sp:
        return
    parts = sp.invoice_payload.split(":")
    if len(parts) < 2:
        return
    kind, key = parts[0], parts[1]
    uid = m.from_user.id
    await db.ensure_user(uid, m.from_user.username or "", m.from_user.full_name or "")

    if kind == "gp" and key in GAMEPASSES:
        meta = GAMEPASSES[key]
        await db.grant_gamepass(uid, key)
        await sync_team_power_cache(uid)
        await db.log_admin(uid, f"Купил GP {meta['name']} за {sp.total_amount} Stars")
        await db.log_player(uid, "shop", f"Купил GP {meta['name']} за {sp.total_amount} ⭐")
        await send_rich_screen(m, [
            blk_paragraph(rt_bold(f"Геймпасс {meta['name']} активирован")),
            blk_table([
                [rt_bold("Эффект"), meta["desc"]],
                [rt_bold("Оплачено"), f"⭐ {sp.total_amount}"],
            ]),
            blk_buttons([btn_cb("В магазин", "gp:home", style="primary")]),
        ], force_new=True)
    elif kind == "ex" and key in EXCLUSIVE_SHOP:
        meta = EXCLUSIVE_SHOP[key]
        _, sn = await db.add_pet(uid, key, "normal", enchant=meta["enchants"])
        await sync_team_power_cache(uid)
        await db.log_admin(uid, f"Купил Exclusive {meta['name']} за {sp.total_amount} Stars")
        await db.log_player(uid, "shop", f"Купил Exclusive {meta['name']} за {sp.total_amount} ⭐")
        await send_rich_screen(m, [
            blk_paragraph(rt_bold(f"Получен {meta['name']} #{sn:04d}")),
            blk_table([
                [rt_bold("Фикс. сила"), fmt_num(PETS[key]["power"])],
                [rt_bold("Описание"), meta["desc"]],
                [rt_bold("Оплачено"), f"⭐ {sp.total_amount}"],
            ]),
            blk_buttons([btn_cb("Инвентарь", "inv:f:huge:0", style="success"), btn_cb("Exclusive Shop", "shop:tab:ex:0")]),
        ], force_new=True)
