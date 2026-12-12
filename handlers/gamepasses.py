"""Магазин 11 каноничных Геймпассов PSX: покупка за ⭐ Telegram Stars (XTR) ИЛИ 💎 Diamonds."""

from __future__ import annotations

from typing import Any, Dict, List, Union

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, LabeledPrice, Message, PreCheckoutQuery

from data_world import GAMEPASSES, fmt_num
from database import db
from engine import has_gp, parse_json_list, sync_team_power_cache, touch_player
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()

GP_KEYS: List[str] = list(GAMEPASSES.keys())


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
        price_s = "✅ Куплен" if is_o else f"⭐ {m['stars']} / 💎 {fmt_num(m['gems'])}"
        t_rows.append([rt_bold(f"{m['ico']} {m['name']}"), price_s])
        short_nm = m["name"][:13]
        buf.append(btn_cb(
            f"{'✅ ' if is_o else m['ico'] + ' '}{short_nm}",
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
        nav.append(btn_cb("⬅️ Назад", f"gp:p:{page - 1}"))
    nav.append(btn_cb(f"Стр. {page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("Вперёд ➡️", f"gp:p:{page + 1}"))

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🎫 GAMEPASS SHOP ({len(owned)}/{len(GP_KEYS)} куплено)")),
        blk_paragraph(f"Ваш баланс: {fmt_num(u['diamonds'])} 💎 Diamonds • Оплата доступна за ⭐ Telegram Stars ИЛИ 💎!"),
        blk_table(t_rows, headers=["Геймпасс", "Цена (⭐ / 💎)"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("⛏ К фарму", "farm:home"), btn_cb("👤 Профиль", "gp:prof")]),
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
    req_lbl = f"Требуется {GAMEPASSES[req_k]['ico']} {GAMEPASSES[req_k]['name']}" if req_k else "Нет требований"

    rows = [
        [rt_bold("🎫 Геймпасс"), f"{m['ico']} {m['name']}"],
        [rt_bold("📝 Эффект"), m["desc"]],
        [rt_bold("📋 Условие"), ("✅ Выполнено" if req_ok else f"🔒 {req_lbl}")],
        [rt_bold("⭐ Цена (Stars)"), f"{m['stars']} ⭐ Telegram Stars"],
        [rt_bold("💎 Цена (Gems)"), f"{fmt_num(m['gems'])} 💎 (у вас: {fmt_num(u['diamonds'])}💎)"],
        [rt_bold("Статус"), "✅ АКТИВИРОВАН НАВСЕГДА" if is_o else "⚪️ Не куплен"],
    ]

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🎫 {m['ico']} {m['name']}")),
        blk_table(rows),
    ]
    if not is_o:
        if req_ok:
            blocks.append(blk_buttons([
                btn_cb(f"⭐ Купить ({m['stars']} ⭐)", f"gp:buys:{gp_key}", style="danger"),
                btn_cb(f"💎 Купить ({fmt_num(m['gems'])}💎)", f"gp:buyg:{gp_key}:{back_page}", style="success"),
            ]))
        else:
            blocks.append(blk_paragraph(rt_italic(f"🔒 Сначала купите {req_lbl}!")))
    blocks.append(blk_buttons([btn_cb("🔙 Ко всем Геймпассам", f"gp:p:{back_page}")]))
    await send_rich_screen(target, blocks)


@router.message(F.text == "🎫 Геймпассы")
@router.message(Command("gamepasses", "gp"))
async def msg_gp(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_gamepasses_shop(m, m.from_user.id, 0)


@router.callback_query(F.data == "gp:home")
async def cb_gp_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_gamepasses_shop(cb, cb.from_user.id, 0)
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
        await cb.answer("Уже куплен!", show_alert=True)
        return
    req_k = m.get("req")
    if req_k and not has_gp(u, req_k):
        await cb.answer(f"🔒 Сначала купите {GAMEPASSES[req_k]['name']}!", show_alert=True)
        return
    cost = int(m["gems"])
    if int(u["diamonds"]) < cost:
        await cb.answer(f"Недостаточно гемов! Нужно {fmt_num(cost)} 💎 (у вас {fmt_num(u['diamonds'])}💎).", show_alert=True)
        return
    await db.add_currency(uid, diamonds=-cost)
    await db.grant_gamepass(uid, gk)
    await sync_team_power_cache(uid)
    await cb.answer(f"🎉 Куплено: {m['ico']} {m['name']} навсегда!", show_alert=True)
    await render_gamepass_detail(cb, uid, gk, int(p_s))


@router.callback_query(F.data.startswith("gp:buys:"))
async def cb_gp_buy_stars(cb: CallbackQuery, bot: Bot) -> None:
    touch_player(cb.from_user.id)
    gk = cb.data.split(":")[2]
    m = GAMEPASSES.get(gk)
    if not m:
        await cb.answer("Геймпасс не найден.", show_alert=True)
        return
    uid = cb.from_user.id
    u = await db.get_user(uid)
    if has_gp(u, gk):
        await cb.answer("Этот геймпасс уже активирован!", show_alert=True)
        return
    req_k = m.get("req")
    if req_k and not has_gp(u, req_k):
        await cb.answer(f"🔒 Сначала купите {GAMEPASSES[req_k]['name']}!", show_alert=True)
        return

    stars = max(1, int(m["stars"]))
    try:
        await bot.send_invoice(
            chat_id=cb.message.chat.id,
            title=f"{m['ico']} {m['name']} (PSX Gamepass)",
            description=f"{m['desc']} • Выдаётся навсегда сразу после оплаты.",
            payload=f"gp:{gk}:{uid}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label=m["name"], amount=stars)],
        )
        await cb.answer("⭐ Счёт на оплату Telegram Stars отправлен ниже!")
    except Exception as exc:
        await cb.answer(f"Не удалось выставить счёт Stars: {str(exc)[:140]}", show_alert=True)


@router.pre_checkout_query(F.invoice_payload.startswith("gp:"))
async def on_gp_pre_checkout(pcq: PreCheckoutQuery) -> None:
    parts = pcq.invoice_payload.split(":")
    if len(parts) < 3 or parts[1] not in GAMEPASSES:
        await pcq.answer(ok=False, error_message="Товар не найден.")
        return
    gk = parts[1]
    u = await db.get_user(pcq.from_user.id)
    if has_gp(u, gk):
        await pcq.answer(ok=False, error_message="Этот геймпасс уже куплен на вашем аккаунте!")
        return
    req_k = GAMEPASSES[gk].get("req")
    if req_k and not has_gp(u, req_k):
        await pcq.answer(ok=False, error_message=f"Сначала требуется {GAMEPASSES[req_k]['name']}!")
        return
    await pcq.answer(ok=True)


@router.message(F.successful_payment)
async def on_gp_successful_payment(m: Message) -> None:
    sp = m.successful_payment
    if not sp or not sp.invoice_payload.startswith("gp:"):
        return
    parts = sp.invoice_payload.split(":")
    gk = parts[1] if len(parts) >= 2 else ""
    meta = GAMEPASSES.get(gk)
    if not meta:
        return
    uid = m.from_user.id
    await db.ensure_user(uid, m.from_user.username or "", m.from_user.full_name or "")
    await db.grant_gamepass(uid, gk)
    await sync_team_power_cache(uid)
    await db.log_admin(uid, f"Купил Gamepass {meta['name']} за {sp.total_amount} ⭐ Stars")
    await send_rich_screen(m, [
        blk_paragraph(rt_bold(f"🎉⭐ ОПЛАТА ПРОШЛА! {meta['ico']} {meta['name']} АКТИВИРОВАН!")),
        blk_table([
            [rt_bold("🎫 Геймпасс"), f"{meta['ico']} {meta['name']}"],
            [rt_bold("📝 Эффект"), meta["desc"]],
            [rt_bold("⭐ Оплачено"), f"{sp.total_amount} ⭐ Telegram Stars"],
        ]),
        blk_buttons([btn_cb("🎫 В магазин Геймпассов", "gp:home", style="primary"), btn_cb("⛏ К фарму", "farm:home", style="success")]),
    ], force_new=True)
