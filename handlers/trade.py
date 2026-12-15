"""Безопасный P2P-трейд v1.2 + обработка кнопки главного меню «🏛 Плаза и Трейд»."""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Union

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from data_world import PETS, fmt_num, fmt_pet_power_display
from database import db
from engine import (
    calc_pet_power,
    calc_top4_stat_avg,
    fmt_pet_name,
    get_user_power_cap,
    sync_team_power_cache,
    touch_player,
)
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()

ACTIVE_TRADES: Dict[str, Dict[str, Any]] = {}


class TradeFSM(StatesGroup):
    enter_target = State()
    enter_gems = State()


def _cleanup_old_trades() -> None:
    now = time.time()
    for tid, tr in list(ACTIVE_TRADES.items()):
        if (now - float(tr.get("ts", 0))) > 900.0:
            ACTIVE_TRADES.pop(tid, None)


def _side_of(tr: Dict[str, Any], uid: int) -> int:
    if uid == tr["u1"]:
        return 1
    if uid == tr["u2"]:
        return 2
    return 0


async def _format_offer_text(owner_uid: int, pet_ids: List[int], gems: int) -> str:
    parts: List[str] = []
    for iid in pet_ids:
        p = await db.get_pet(owner_uid, iid)
        parts.append(fmt_pet_name(p) if p else f"#{iid}")
    if gems > 0:
        parts.append(f"💎 {fmt_num(gems)}")
    return ", ".join(parts) if parts else "Пусто"


async def render_trade_hub(target: Union[Message, CallbackQuery], uid: int) -> None:
    _cleanup_old_trades()
    my_trs = [(tid, tr) for tid, tr in ACTIVE_TRADES.items() if uid in (tr["u1"], tr["u2"])]
    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    for tid, tr in my_trs[:5]:
        other = tr["n2"] if uid == tr["u1"] else tr["n1"]
        st = "Открыт" if tr["accepted"] else "Ожидает"
        t_rows.append([rt_bold(f"#{tid}"), other[:16], st])
        btn_rows.append(blk_buttons([btn_cb(f"Открыть #{tid} ({other[:12]})", f"tr:room:{tid}", style="primary")]))
    if not t_rows:
        t_rows.append(["-", "Нет активных сделок", "-"])

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold("🤝 P2P Трейд")),
        blk_paragraph(rt_italic("Прямой обмен питомцами и гемами. Надетые, под замком, в Банке и на Плазе петы скрыты.")),
        blk_table(t_rows, headers=["ID", "Партнёр", "Статус"]),
        *btn_rows,
        blk_buttons([
            btn_cb("➕ Новый трейд", "tr:new", style="success"),
            btn_cb("🏛 Trading Plaza", "plz:home", style="primary"),
        ]),
        blk_buttons([btn_cb("🔄 Обновить", "tr:home"), btn_cb("К фарму", "farm:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_trade_room(target: Union[Message, CallbackQuery], uid: int, tid: str) -> None:
    tr = ACTIVE_TRADES.get(tid)
    if not tr or _side_of(tr, uid) == 0:
        await render_trade_hub(target, uid)
        return
    if not tr["accepted"]:
        is_inv = uid == tr["u1"]
        blocks = [
            blk_paragraph(rt_bold(f"Трейд #{tid}")),
            blk_table([
                [rt_bold("От кого"), tr["n1"]],
                [rt_bold("Кому"), tr["n2"]],
                [rt_bold("Статус"), "Ожидает принятия"],
            ]),
            blk_buttons(
                [btn_cb("Отменить", f"tr:can:{tid}", style="danger"), btn_cb("Обновить", f"tr:room:{tid}")]
                if is_inv else
                [btn_cb("Принять", f"tr:acc:{tid}", style="success"), btn_cb("Отклонить", f"tr:can:{tid}", style="danger")]
            ),
        ]
        await send_rich_screen(target, blocks)
        return

    s = _side_of(tr, uid)
    off1 = await _format_offer_text(tr["u1"], tr["p1"], tr["g1"])
    off2 = await _format_offer_text(tr["u2"], tr["p2"], tr["g2"])
    st1 = "Готов" if tr["ok1"] else "Выбирает"
    st2 = "Готов" if tr["ok2"] else "Выбирает"
    my_ok = tr["ok1"] if s == 1 else tr["ok2"]

    blocks = [
        blk_paragraph(rt_bold(f"Трейд #{tid}")),
        blk_paragraph(rt_italic("При изменении предложения готовность сбрасывается.")),
        blk_table([
            [rt_bold(tr["n1"][:14]), off1, st1],
            [rt_bold(tr["n2"][:14]), off2, st2],
        ], headers=["Игрок", "Предложение", "Статус"]),
        blk_buttons([
            btn_cb("Выбрать петов", f"tr:pick:{tid}:0", style="primary"),
            btn_cb("Указать гемы", f"tr:gems:{tid}"),
        ]),
        blk_buttons([
            btn_cb("Снять готовность" if my_ok else "Подтвердить обмен", f"tr:ok:{tid}", style="success" if not my_ok else "primary"),
            btn_cb("Обновить", f"tr:room:{tid}"),
        ]),
        blk_buttons([btn_cb("Отменить трейд", f"tr:can:{tid}", style="danger")]),
    ]
    await send_rich_screen(target, blocks)


async def render_trade_pet_picker(target: Union[Message, CallbackQuery], uid: int, tid: str, page: int = 0) -> None:
    tr = ACTIVE_TRADES.get(tid)
    s = _side_of(tr, uid) if tr else 0
    if not tr or s == 0:
        await render_trade_hub(target, uid)
        return
    u = await db.get_user(uid)
    cap = get_user_power_cap(u)
    chosen: List[int] = tr["p1"] if s == 1 else tr["p2"]
    all_pets = await db.get_pets(uid)
    top4_avg = calc_top4_stat_avg(all_pets, power_cap=cap)
    avail = [
        p for p in all_pets
        if int(p["equipped"]) == 0 and int(p["is_locked"]) == 0 and not p.get("plaza_lot_id") and int(p.get("in_bank") or 0) == 0
    ]
    avail.sort(key=lambda p: calc_pet_power(p, top4_avg, power_cap=cap), reverse=True)

    per = 7
    tp = max(1, (len(avail) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = avail[page * per : (page + 1) * per]

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for p in chunk:
        iid = int(p["id"])
        is_sel = iid in chosen
        pw = calc_pet_power(p, top4_avg, power_cap=cap)
        t_rows.append([rt_bold(f"{'☑️ ' if is_sel else '⬜ '}{fmt_pet_name(p)}"), (fmt_pet_power_display(p["pet_id"], pw), "right")])
        pm = PETS.get(p["pet_id"], {"name": p["pet_id"]})
        buf.append(btn_cb(f"{'☑️' if is_sel else '+'} {pm['name'][:10]}", f"tr:tp:{tid}:{iid}:{page}", style="success" if is_sel else None))
        if len(buf) == 3:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))
    if not t_rows:
        t_rows.append(["Нет свободных петов", "-"])

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"tr:pick:{tid}:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"tr:pick:{tid}:{page + 1}"))

    await send_rich_screen(target, [
        blk_paragraph(rt_bold(f"Петы в трейд #{tid} ({len(chosen)}/6)")),
        blk_table(t_rows, headers=["Питомец", "Сила"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("Назад в трейд", f"tr:room:{tid}", style="primary")]),
    ])


@router.message(F.text == "🏛 Плаза и Трейд")
async def msg_plaza_and_trade(m: Message, state: FSMContext) -> None:
    from handlers.plaza_events import render_plaza_home
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_plaza_home(m, m.from_user.id, "all", 0)


@router.message(F.text == "🤝 Трейд")
@router.message(Command("trade"))
async def msg_trade(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_trade_hub(m, m.from_user.id)


@router.callback_query(F.data == "tr:home")
async def cb_tr_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_trade_hub(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data == "tr:new")
async def cb_tr_new(cb: CallbackQuery, state: FSMContext) -> None:
    touch_player(cb.from_user.id)
    await state.set_state(TradeFSM.enter_target)
    await cb.message.answer("Введите user_id или @username игрока:")
    await cb.answer()


@router.message(TradeFSM.enter_target)
async def fsm_tr_target(m: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    uid = m.from_user.id
    touch_player(uid)
    opp = await db.find_user(m.text or "")
    if not opp:
        await m.answer("Игрок не найден.")
        return
    ouid = int(opp["user_id"])
    if ouid == uid:
        await m.answer("Нельзя торговать с самим собой.")
        return
    me = await db.get_user(uid)
    _cleanup_old_trades()
    tid = uuid.uuid4().hex[:6]
    tr = {
        "u1": uid, "n1": str(me["full_name"] or uid),
        "u2": ouid, "n2": str(opp["full_name"] or ouid),
        "p1": [], "p2": [], "g1": 0, "g2": 0,
        "ok1": False, "ok2": False, "accepted": False, "ts": time.time(),
    }
    ACTIVE_TRADES[tid] = tr
    try:
        await bot.send_message(ouid, f"Трейд #{tid} от <b>{tr['n1']}</b>. Откройте /trade чтобы принять.", parse_mode="HTML")
    except Exception:
        pass
    await render_trade_room(m, uid, tid)


@router.callback_query(F.data.startswith("tr:room:"))
async def cb_tr_room(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_trade_room(cb, cb.from_user.id, cb.data.split(":")[2])
    await cb.answer()


@router.callback_query(F.data.startswith("tr:acc:"))
async def cb_tr_acc(cb: CallbackQuery, bot: Bot) -> None:
    touch_player(cb.from_user.id)
    tid = cb.data.split(":")[2]
    tr = ACTIVE_TRADES.get(tid)
    if not tr or cb.from_user.id != tr["u2"]:
        await cb.answer("Приглашение устарело.", show_alert=True)
        return
    tr["accepted"] = True
    tr["ts"] = time.time()
    try:
        await bot.send_message(tr["u1"], f"<b>{tr['n2']}</b> принял трейд #{tid}. Нажмите «Обновить».", parse_mode="HTML")
    except Exception:
        pass
    await render_trade_room(cb, cb.from_user.id, tid)
    await cb.answer("Трейд открыт")


@router.callback_query(F.data.startswith("tr:pick:"))
async def cb_tr_pick(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, tid, p_s = cb.data.split(":")
    await render_trade_pet_picker(cb, cb.from_user.id, tid, int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("tr:tp:"))
async def cb_tr_tp(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, tid, iid_s, p_s = cb.data.split(":")
    tr = ACTIVE_TRADES.get(tid)
    s = _side_of(tr, cb.from_user.id) if tr else 0
    if not tr or s == 0:
        await cb.answer("Трейд закрыт.")
        return
    lst: List[int] = tr["p1"] if s == 1 else tr["p2"]
    iid = int(iid_s)
    if iid in lst:
        lst.remove(iid)
    else:
        if len(lst) >= 6:
            await cb.answer("Максимум 6 питомцев.", show_alert=True)
            return
        lst.append(iid)
    tr["ok1"] = False
    tr["ok2"] = False
    tr["ts"] = time.time()
    await render_trade_pet_picker(cb, cb.from_user.id, tid, int(p_s))
    await cb.answer("Обновлено")


@router.callback_query(F.data.startswith("tr:gems:"))
async def cb_tr_gems(cb: CallbackQuery, state: FSMContext) -> None:
    touch_player(cb.from_user.id)
    tid = cb.data.split(":")[2]
    tr = ACTIVE_TRADES.get(tid)
    if not tr or _side_of(tr, cb.from_user.id) == 0:
        await cb.answer("Трейд закрыт.")
        return
    u = await db.get_user(cb.from_user.id)
    await state.set_state(TradeFSM.enter_gems)
    await state.update_data(tid=tid)
    await cb.message.answer(f"Сколько Diamonds добавить в трейд #{tid}? (есть {fmt_num(u['diamonds'])}💎, 0 чтобы убрать):")
    await cb.answer()


@router.message(TradeFSM.enter_gems)
async def fsm_tr_gems(m: Message, state: FSMContext) -> None:
    data = await state.get_data()
    tid = str(data.get("tid") or "")
    await state.clear()
    tr = ACTIVE_TRADES.get(tid)
    uid = m.from_user.id
    s = _side_of(tr, uid) if tr else 0
    if not tr or s == 0:
        await m.answer("Трейд уже закрыт.")
        return
    try:
        amt = max(0, int((m.text or "").replace(" ", "").strip()))
    except ValueError:
        await m.answer("Введите целое число.")
        return
    u = await db.get_user(uid)
    if amt > int(u["diamonds"]):
        await m.answer(f"У вас только {fmt_num(u['diamonds'])} 💎.")
        return
    if s == 1:
        tr["g1"] = amt
    else:
        tr["g2"] = amt
    tr["ok1"] = False
    tr["ok2"] = False
    tr["ts"] = time.time()
    await render_trade_room(m, uid, tid)


@router.callback_query(F.data.startswith("tr:ok:"))
async def cb_tr_ok(cb: CallbackQuery, bot: Bot) -> None:
    touch_player(cb.from_user.id)
    tid = cb.data.split(":")[2]
    tr = ACTIVE_TRADES.get(tid)
    uid = cb.from_user.id
    s = _side_of(tr, uid) if tr else 0
    if not tr or s == 0:
        await cb.answer("Трейд уже закрыт.")
        return
    if s == 1:
        tr["ok1"] = not tr["ok1"]
    else:
        tr["ok2"] = not tr["ok2"]

    if tr["ok1"] and tr["ok2"]:
        ACTIVE_TRADES.pop(tid, None)
        ok, msg = await db.execute_p2p_trade(tr["u1"], tr["p1"], tr["g1"], tr["u2"], tr["p2"], tr["g2"])
        if ok:
            await sync_team_power_cache(tr["u1"])
            await sync_team_power_cache(tr["u2"])
        other = tr["u2"] if s == 1 else tr["u1"]
        try:
            await bot.send_message(other, f"Трейд #{tid}: {msg}", parse_mode="HTML")
        except Exception:
            pass
        await cb.answer(msg, show_alert=True)
        await render_trade_hub(cb, uid)
        return

    other = tr["u2"] if s == 1 else tr["u1"]
    my_name = tr["n1"] if s == 1 else tr["n2"]
    if (s == 1 and tr["ok1"]) or (s == 2 and tr["ok2"]):
        try:
            await bot.send_message(other, f"<b>{my_name}</b> подтвердил трейд #{tid}. Нажмите «Обновить».", parse_mode="HTML")
        except Exception:
            pass
    await render_trade_room(cb, uid, tid)
    await cb.answer("Обновлено")


@router.callback_query(F.data.startswith("tr:can:"))
async def cb_tr_can(cb: CallbackQuery, bot: Bot) -> None:
    touch_player(cb.from_user.id)
    tid = cb.data.split(":")[2]
    tr = ACTIVE_TRADES.pop(tid, None)
    if tr:
        other = tr["u2"] if cb.from_user.id == tr["u1"] else tr["u1"]
        try:
            await bot.send_message(other, f"Трейд #{tid} отменён.", parse_mode="HTML")
        except Exception:
            pass
    await cb.answer("Трейд отменён")
    await render_trade_hub(cb, cb.from_user.id)
