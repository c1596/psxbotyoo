"""Расширенная Админ-панель PSX v2.2 (Admin Abuse, Игроки, Промо, /updatelog, Бэкап и Сброс БД)."""

from __future__ import annotations

import asyncio
import json
import random
import sqlite3
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Union

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, FSInputFile, Message

import config
from data_world import ALL_HUGE_IDS, BIOMES, BOOSTS_META, EXCLUSIVE_SHOP, GAMEPASSES, PETS, TIERS, fmt_left, fmt_num
from database import db
from engine import (
    get_online_uids,
    get_playing_count,
    get_server_boosts,
    has_gp,
    parse_json_list,
    reset_runtime_caches,
    sync_team_power_cache,
)
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()


class AdminFSM(StatesGroup):
    find_user = State()
    custom_cur = State()
    new_promo = State()
    new_ulog = State()
    broadcast_all = State()
    announce_online = State()
    edit_setting = State()


async def render_admin_home(target: Union[Message, CallbackQuery], uid: int) -> None:
    st = await db.get_global_stats()
    srv = get_server_boosts()
    sboss = await db.get_active_server_boss()
    maint = db.cfg_int("maintenance") == 1
    role = "Владелец" if uid == config.OWNER_ID else "Админ"

    blocks = [
        blk_paragraph(rt_bold(f"Админка {config.BOT_VERSION} ({role})")),
        blk_table([
            [rt_bold("Онлайн / Визиты"), f"{get_playing_count()} (10м) | {db.cfg_int('visits'):,}"],
            [rt_bold("Игроки / Fantasy"), f"{st['users']} | {st['fantasy_users']} в Fantasy"],
            [rt_bold("Петы / Huge"), f"{st['pets']:,} | {st['huges']:,} Huge"],
            [rt_bold("Бусты сервера"), f"🍀x{srv['luck']:g} | 💰x{srv['coins']:g} | 💎x{srv['gems']:g} | ✨x{srv['shiny']:g}"],
            [rt_bold("Серверный Босс"), f"{sboss['name']} ({fmt_num(sboss['cur_hp'])})" if sboss else "Нет"],
            [rt_bold("Техработы"), "Включены" if maint else "Выключены"],
        ]),
        blk_buttons([
            btn_cb("⚡ Admin Abuse", "adm:abuse", style="danger"),
            btn_cb("👥 Игроки", "adm:users:0", style="success"),
        ]),
        blk_buttons([
            btn_cb("🔍 Найти игрока", "adm:ufind", style="primary"),
            btn_cb("🎟 Промокоды", "adm:promos"),
        ]),
        blk_buttons([
            btn_cb("⚙️ Система / БД / Логи", "adm:sys", style="primary"),
        ]),
    ]
    await send_rich_screen(target, blocks)


# -------------------- ADMIN ABUSE --------------------

async def render_adm_abuse(target: Union[Message, CallbackQuery]) -> None:
    srv = get_server_boosts()
    dur = max(5, db.cfg_int("abuse_dur_min"))
    onl = get_playing_count()
    sboss = await db.get_active_server_boss()

    blocks = [
        blk_paragraph(rt_bold(f"Admin Abuse (онлайн: {onl} | {dur}м)")),
        blk_table([
            [rt_bold("Luck / Shiny"), f"+{srv['luck'] - 1.0:g} ({fmt_left(srv['luck_left'])}) | x{srv['shiny']:g} ({fmt_left(srv['shiny_left'])})"],
            [rt_bold("Coins / Gems"), f"x{srv['coins']:g} ({fmt_left(srv['coins_left'])}) | x{srv['gems']:g} ({fmt_left(srv['gems_left'])})"],
            [rt_bold("Босс"), f"{sboss['name']} ({fmt_num(sboss['cur_hp'])})" if sboss else "Нет"],
        ]),
        blk_buttons([
            btn_cb(f"{'• ' if dur == m else ''}{m}м", f"adm:adur:{m}", style="primary" if dur == m else None)
            for m in (5, 15, 30, 60)
        ]),
        blk_buttons([
            btn_cb("Luck +2", "adm:sb:luck:3", style="success"),
            btn_cb("Luck +4", "adm:sb:luck:5", style="danger"),
            btn_cb("Shiny x5", "adm:sb:shiny:5", style="primary"),
        ]),
        blk_buttons([
            btn_cb("Coins x3", "adm:sb:coins:3", style="success"),
            btn_cb("Gems x3", "adm:sb:gems:3", style="primary"),
            btn_cb("Комбо x3", "adm:sb:all:3", style="danger"),
        ]),
        blk_buttons([
            btn_cb("+15K💎 онлайн", "adm:odrop:gems:15000", style="primary"),
            btn_cb("+2 буста онлайн", "adm:odrop:boosts:2", style="success"),
            btn_cb("Huge 1 счастл.", "adm:odrop:huge1:1", style="danger"),
        ]),
        blk_buttons([
            btn_cb("Босс 50M HP", "adm:sboss:spawn", style="danger"),
            btn_cb("Босс 2.5B HP", "adm:sboss:ancient", style="danger"),
            btn_cb("Босс 50B HP", "adm:sboss:haunted", style="danger"),
        ]),
        blk_buttons([
            btn_cb("Анонс онлайну", "adm:oann", style="primary"),
            btn_cb("Сброс бустов", "adm:sb:clear:0"),
            btn_cb("Назад", "adm:home"),
        ]),
    ]
    await send_rich_screen(target, blocks)


# -------------------- ИГРОКИ --------------------

async def render_adm_users_list(target: Union[Message, CallbackQuery], page: int = 0) -> None:
    per = 7
    rows_db, tot = await db.list_users_page(page, per)
    tp = max(1, (tot + per - 1) // per)
    page = max(0, min(page, tp - 1))

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for u in rows_db:
        uid = int(u["user_id"])
        nm = str(u.get("full_name") or uid)[:14]
        flag = "🚫" if u["is_banned"] else ("⚙️" if u["is_admin"] else "")
        t_rows.append([rt_bold(f"{flag}{nm}"), f"⚡{fmt_num(u['team_power_cached'])}", f"💎{fmt_num(u['diamonds'])}"])
        buf.append(btn_cb(f"{flag}{nm[:10]}", f"adm:u:{uid}"))
        if len(buf) == 3:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"adm:users:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp} ({tot})", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"adm:users:{page + 1}"))

    await send_rich_screen(target, [
        blk_paragraph(rt_bold(f"Игроки ({tot})")),
        blk_table(t_rows, headers=["Игрок", "Сила", "Гемы"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("Поиск", "adm:ufind", style="primary"), btn_cb("Назад", "adm:home")]),
    ])


async def render_adm_user_card(target: Union[Message, CallbackQuery], tuid: int, viewer_uid: int) -> None:
    u = await db.get_user(tuid)
    if not u:
        await send_rich_screen(target, [blk_paragraph("Игрок не найден."), blk_buttons([btn_cb("Назад", "adm:home")])])
        return
    all_pets = await db.get_pets(tuid)
    huges = sum(1 for p in all_pets if p["pet_id"].startswith("huge_"))
    gps = parse_json_list(u.get("gamepasses_json"))
    is_owner = viewer_uid == config.OWNER_ID

    blocks = [
        blk_paragraph(rt_bold(f"{u['full_name']} (@{u.get('username') or '-'}) | ID {tuid}")),
        blk_table([
            [rt_bold("Баланс"), f"💰 {fmt_num(u['coins'])} | 🌟 {fmt_num(u['fantasy_coins'])} | 💎 {fmt_num(u['diamonds'])}"],
            [rt_bold("Сила / Петы"), f"{fmt_num(u['team_power_cached'])} | {len(all_pets)} шт. (Huge: {huges})"],
            [rt_bold("GP / Fantasy"), f"{len(gps)}/11 | {'Открыт' if u.get('fantasy_unlocked') else 'Закрыт'}"],
            [rt_bold("Статус"), f"{'Админ' if u['is_admin'] else 'Игрок'} | {'Бан' if u['is_banned'] else 'Активен'}"],
        ]),
        blk_buttons([
            btn_cb("+10M💰", f"adm:ug:{tuid}:coins:10000000", style="success"),
            btn_cb("+1B💰", f"adm:ug:{tuid}:coins:1000000000", style="success"),
            btn_cb("+10M🌟", f"adm:ug:{tuid}:fcoins:10000000", style="primary"),
        ]),
        blk_buttons([
            btn_cb("+100K💎", f"adm:ug:{tuid}:gems:100000", style="primary"),
            btn_cb("+1M💎", f"adm:ug:{tuid}:gems:1000000", style="danger"),
            btn_cb("Своя сумма", f"adm:ucur:{tuid}"),
        ]),
        blk_buttons([
            btn_cb("Выдать пета", f"adm:upetm:{tuid}", style="danger"),
            btn_cb("Геймпассы (11)", f"adm:ugp:{tuid}", style="primary"),
        ]),
        blk_buttons([
            btn_cb("Открыть все миры", f"adm:uunlock:{tuid}", style="success"),
            btn_cb("+5 всех бустов", f"adm:uboost:{tuid}"),
        ]),
    ]
    ctrl = [btn_cb("Разбанить" if u["is_banned"] else "Забанить", f"adm:uban:{tuid}", style="danger")]
    if is_owner and tuid != config.OWNER_ID:
        ctrl.append(btn_cb("Снять админа" if u["is_admin"] else "Дать админа", f"adm:uadm:{tuid}", style="primary"))
    ctrl.append(btn_cb("К списку", "adm:users:0"))
    blocks.append(blk_buttons(ctrl))
    await send_rich_screen(target, blocks)


async def render_adm_user_pets_menu(target: Union[Message, CallbackQuery], tuid: int) -> None:
    blocks = [
        blk_paragraph(rt_bold(f"Выдача питомца игроку {tuid}")),
        blk_paragraph(rt_italic("Только актуальные постоянные Huge, Exclusive Shop 2021 и топ-мифики:")),
        blk_buttons([
            btn_cb("Huge Cat", f"adm:upet:{tuid}:huge_cat:normal:0", style="danger"),
            btn_cb("Huge Crystal Dog", f"adm:upet:{tuid}:huge_crystal_dog:normal:0", style="primary"),
            btn_cb("RB Huge Cat", f"adm:upet:{tuid}:huge_cat:rainbow:0", style="danger"),
        ]),
        blk_buttons([
            btn_cb("Dominus Astra", f"adm:upet:{tuid}:ex_dominus_astra:normal:0", style="primary"),
            btn_cb("Galaxy Dragon", f"adm:upet:{tuid}:ex_galaxy_dragon:normal:0", style="primary"),
            btn_cb("Chest Mimic", f"adm:upet:{tuid}:ex_chest_mimic:normal:0", style="success"),
        ]),
        blk_buttons([
            btn_cb("RB Domortuus", f"adm:upet:{tuid}:domortuus:rainbow:0", style="success"),
            btn_cb("RB Phantom Wolf", f"adm:upet:{tuid}:phantom_wolf:rainbow:0", style="primary"),
        ]),
        blk_buttons([btn_cb("Назад", f"adm:u:{tuid}")]),
    ]
    await send_rich_screen(target, blocks)


async def render_adm_user_gp_menu(target: Union[Message, CallbackQuery], tuid: int) -> None:
    u = await db.get_user(tuid)
    owned = set(parse_json_list((u or {}).get("gamepasses_json")))
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for gk, m in GAMEPASSES.items():
        on = gk in owned
        buf.append(btn_cb(f"{'✅ ' if on else '+ '}{m['name'][:12]}", f"adm:ugpt:{tuid}:{gk}", style="success" if on else None))
        if len(buf) == 2:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))

    await send_rich_screen(target, [
        blk_paragraph(rt_bold(f"Геймпассы игрока {tuid} ({len(owned)}/{len(GAMEPASSES)})")),
        *btn_rows,
        blk_buttons([btn_cb("Выдать все 11", f"adm:ugpall:{tuid}", style="danger"), btn_cb("Назад", f"adm:u:{tuid}")]),
    ])


# -------------------- ПРОМОКОДЫ И СИСТЕМА (В Т.Ч. СБРОС БД И /updatelog) --------------------

async def render_adm_promos(target: Union[Message, CallbackQuery]) -> None:
    promos = await db.list_promos()
    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    for p in promos[:10]:
        st = "🟢" if p["active"] else "🔴"
        lim = f"{p['used_count']}/{p['max_uses']}" if p["max_uses"] > 0 else f"{p['used_count']}/∞"
        t_rows.append([rt_bold(f"{st} {p['code']}"), f"{fmt_num(p['rew_val'])} {p['rew_kind'][:4]}", lim])
        btn_rows.append(blk_buttons([
            btn_cb(f"{'Выкл' if p['active'] else 'Вкл'} {p['code']}", f"adm:ptgl:{p['code']}"),
            btn_cb(f"Удалить {p['code']}", f"adm:pdel:{p['code']}", style="danger"),
        ]))
    if not t_rows:
        t_rows.append(["Нет промокодов", "-", "-"])

    await send_rich_screen(target, [
        blk_paragraph(rt_bold("Промокоды")),
        blk_table(t_rows, headers=["Код", "Награда", "Исп."]),
        *btn_rows[:5],
        blk_buttons([btn_cb("Создать промокод", "adm:pnew", style="success"), btn_cb("Назад", "adm:home")]),
    ])


async def render_adm_system(target: Union[Message, CallbackQuery], uid: int) -> None:
    maint = db.cfg_int("maintenance") == 1
    logs = await db.get_admin_logs(8)
    log_rows = [
        [datetime.fromtimestamp(int(l["created_at"])).strftime("%d.%m %H:%M"), str(l["action"])[:42]]
        for l in logs
    ] or [["-", "Лог пуст"]]

    rows_btns = [
        blk_buttons([
            btn_cb("Выкл техработы" if maint else "Вкл техработы", "adm:maint", style="success" if maint else "danger"),
            btn_cb("Рассылка всем", "adm:bcall", style="primary"),
        ]),
        blk_buttons([
            btn_cb(f"Цена чар ({fmt_num(db.cfg_int('enchant_cost_gems'))}💎)", "adm:set:enchant_cost_gems"),
            btn_cb(f"Shiny ({db.cfg_str('shiny_base_pct')}%)", "adm:set:shiny_base_pct"),
        ]),
        blk_buttons([
            btn_cb("📰 + Апдейт-лог", "adm:ulog_new", style="primary"),
        ]),
    ]
    if uid == config.OWNER_ID:
        rows_btns.append(blk_buttons([
            btn_cb("💾 Скачать БД", "adm:backup", style="success"),
            btn_cb("🗑 Сбросить БД (бета)", "adm:wipe_ask", style="danger"),
        ]))
    rows_btns.append(blk_buttons([btn_cb("Назад", "adm:home")]))

    await send_rich_screen(target, [
        blk_paragraph(rt_bold("Система, настройки и логи")),
        blk_table(log_rows, headers=["Время", "Действие"]),
        *rows_btns,
    ])


# -------------------- ОБРАБОТЧИКИ --------------------

@router.message(F.text == "⚙️ Админка")
@router.message(Command("admin"))
async def msg_admin(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    await render_admin_home(m, m.from_user.id)


@router.callback_query(F.data == "adm:home")
async def cb_adm_home(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_admin_home(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data == "adm:abuse")
async def cb_adm_abuse(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_abuse(cb)
    await cb.answer()


@router.callback_query(F.data.startswith("adm:adur:"))
async def cb_adm_adur(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.set_setting("abuse_dur_min", cb.data.split(":")[2])
    await render_adm_abuse(cb)
    await cb.answer()


@router.callback_query(F.data.startswith("adm:sb:"))
async def cb_adm_sb(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, kind, val = cb.data.split(":")
    dur = max(5, db.cfg_int("abuse_dur_min"))
    until = int(time.time()) + dur * 60
    if kind == "clear":
        for k in ("srv_luck_until", "srv_coins_until", "srv_gems_until", "srv_shiny_until"):
            await db.set_setting(k, 0)
        await db.log_admin(cb.from_user.id, "Сбросил серверные бусты")
    elif kind == "all":
        for k in ("luck", "coins", "gems", "shiny"):
            await db.set_setting(f"srv_{k}_mult", val)
            await db.set_setting(f"srv_{k}_until", until)
        await db.log_admin(cb.from_user.id, f"Комбо бустов x{val} на {dur}м")
    else:
        await db.set_setting(f"srv_{kind}_mult", val)
        await db.set_setting(f"srv_{kind}_until", until)
        await db.log_admin(cb.from_user.id, f"Буст {kind} x{val} на {dur}м")
    await cb.answer(f"Бусты обновлены ({dur}м)")
    await render_adm_abuse(cb)


@router.callback_query(F.data.startswith("adm:odrop:"))
async def cb_adm_odrop(cb: CallbackQuery, bot: Bot) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, kind, val_s = cb.data.split(":")
    val = int(val_s)
    uids = get_online_uids()
    if cb.from_user.id not in uids:
        uids.append(cb.from_user.id)

    if kind == "huge1":
        lucky_uid = random.choice(uids)
        hid = random.choice(ALL_HUGE_IDS)
        _, sn = await db.add_pet(lucky_uid, hid, "normal")
        lu = await db.get_user(lucky_uid)
        lnm = (lu or {}).get("full_name", str(lucky_uid))
        try:
            await bot.send_message(lucky_uid, f"Вы получили <b>{PETS[hid]['name']} #{sn:04d}</b> из раздачи.", parse_mode="HTML")
        except Exception:
            pass
        await db.log_admin(cb.from_user.id, f"Разыграл {PETS[hid]['name']} онлайну -> {lnm}")
        await cb.answer(f"{PETS[hid]['name']} достался {lnm}", show_alert=True)
        await render_adm_abuse(cb)
        return

    for puid in uids:
        if kind == "gems":
            await db.add_currency(puid, diamonds=val)
            txt = f"+{fmt_num(val)} 💎"
        else:
            for _ in range(val):
                await db.add_boost(puid, random.choice(list(BOOSTS_META.keys())), 1)
            txt = f"+{val} бустов"
        try:
            await bot.send_message(puid, f"Раздача онлайну: <b>{txt}</b>", parse_mode="HTML")
        except Exception:
            pass
    await db.log_admin(cb.from_user.id, f"Раздача онлайну ({len(uids)}): {kind} x{val}")
    await cb.answer(f"Выдано {len(uids)} игрокам", show_alert=True)
    await render_adm_abuse(cb)


@router.callback_query(F.data.startswith("adm:sboss:"))
async def cb_adm_sboss(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    preset = cb.data.split(":")[2]
    dur = max(15, db.cfg_int("abuse_dur_min"))
    if preset == "ancient":
        nm, hp, rg, hid = "Ancient Relic Boss", 2_500_000_000, 18_000, "huge_cat"
    elif preset == "haunted":
        nm, hp, rg, hid = "Haunted Overlord", 50_000_000_000, 32_000, "huge_crystal_dog"
    else:
        nm, hp, rg, hid = "Giant Diamond Chest", 50_000_000, 10_000, "huge_crystal_dog"
    bid = await db.spawn_server_boss(nm, hp, rg, hid, dur)
    await db.log_admin(cb.from_user.id, f"Заспавнил Босса #{bid}: {nm}")
    await cb.answer(f"Босс {nm} на {dur}м", show_alert=True)
    await render_adm_abuse(cb)


@router.callback_query(F.data == "adm:oann")
async def cb_adm_oann(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await state.set_state(AdminFSM.announce_online)
    await cb.message.answer("Введите текст объявления для игроков онлайн (10м):")
    await cb.answer()


@router.message(AdminFSM.announce_online)
async def fsm_adm_oann(m: Message, bot: Bot, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    txt = (m.text or "").strip()
    if not txt:
        return
    uids = get_online_uids()
    ok = 0
    for puid in uids:
        try:
            await bot.send_message(puid, f"<b>Объявление:</b>\n{txt}", parse_mode="HTML")
            ok += 1
            await asyncio.sleep(0.03)
        except Exception:
            pass
    await m.answer(f"Доставлено онлайну: {ok}/{len(uids)}")


# -------------------- ИГРОКИ --------------------

@router.callback_query(F.data.startswith("adm:users:"))
async def cb_adm_users(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_users_list(cb, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data == "adm:ufind")
async def cb_adm_ufind(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await state.set_state(AdminFSM.find_user)
    await cb.message.answer("Введите user_id, @username или имя игрока:")
    await cb.answer()


@router.message(AdminFSM.find_user)
async def fsm_adm_ufind(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    u = await db.find_user(m.text or "")
    if not u:
        await m.answer("Игрок не найден.")
        return
    await render_adm_user_card(m, int(u["user_id"]), m.from_user.id)


@router.callback_query(F.data.startswith("adm:u:"))
async def cb_adm_u(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_user_card(cb, int(cb.data.split(":")[2]), cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("adm:ug:"))
async def cb_adm_ug(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, uid_s, cur, val_s = cb.data.split(":")
    tuid, val = int(uid_s), int(val_s)
    if cur == "coins":
        await db.add_currency(tuid, coins=val)
    elif cur == "fcoins":
        await db.add_currency(tuid, fantasy_coins=val)
    else:
        await db.add_currency(tuid, diamonds=val)
    await db.log_admin(cb.from_user.id, f"Выдал {tuid}: +{fmt_num(val)} {cur}")
    await cb.answer("Выдано")
    await render_adm_user_card(cb, tuid, cb.from_user.id)


@router.callback_query(F.data.startswith("adm:ucur:"))
async def cb_adm_ucur(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    tuid = int(cb.data.split(":")[2])
    await state.set_state(AdminFSM.custom_cur)
    await state.update_data(tuid=tuid)
    await cb.message.answer(
        f"Для игрока <code>{tuid}</code> введите: <code>ВАЛЮТА СУММА</code>\n"
        "Валюты: <code>coins</code>, <code>fcoins</code>, <code>gems</code> (можно с минусом).",
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(AdminFSM.custom_cur)
async def fsm_adm_ucur(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    tuid = int((await state.get_data()).get("tuid", 0))
    await state.clear()
    parts = (m.text or "").split()
    try:
        cur = parts[0].lower()
        val = int(parts[1])
    except Exception:
        await m.answer("Формат: <code>gems 250000</code>", parse_mode="HTML")
        return
    if cur == "coins":
        await db.add_currency(tuid, coins=val)
    elif cur in ("fcoins", "fantasy"):
        await db.add_currency(tuid, fantasy_coins=val)
    else:
        await db.add_currency(tuid, diamonds=val)
    await db.log_admin(m.from_user.id, f"Баланс {tuid}: {cur} {val:+d}")
    await render_adm_user_card(m, tuid, m.from_user.id)


@router.callback_query(F.data.startswith("adm:upetm:"))
async def cb_adm_upetm(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_user_pets_menu(cb, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("adm:upet:"))
async def cb_adm_upet(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, uid_s, pid, tier, sh_s = cb.data.split(":")
    tuid = int(uid_s)
    ench = EXCLUSIVE_SHOP[pid]["enchant"] if pid in EXCLUSIVE_SHOP else ""
    _, sn = await db.add_pet(tuid, pid, tier, is_shiny=int(sh_s), enchant=ench)
    await sync_team_power_cache(tuid)
    await db.log_admin(cb.from_user.id, f"Выдал {tuid} пета {tier} {pid}")
    await cb.answer(f"Выдан {PETS[pid]['name']}{' #' + str(sn) if sn else ''}", show_alert=True)
    await render_adm_user_pets_menu(cb, tuid)


@router.callback_query(F.data.startswith("adm:ugp:"))
async def cb_adm_ugp(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_user_gp_menu(cb, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("adm:ugpt:"))
async def cb_adm_ugpt(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, uid_s, gk = cb.data.split(":")
    tuid = int(uid_s)
    u = await db.get_user(tuid)
    if has_gp(u, gk):
        await db.revoke_gamepass(tuid, gk)
        await db.log_admin(cb.from_user.id, f"Забрал GP {gk} у {tuid}")
    else:
        await db.grant_gamepass(tuid, gk)
        await db.log_admin(cb.from_user.id, f"Выдал GP {gk} игроку {tuid}")
    await sync_team_power_cache(tuid)
    await render_adm_user_gp_menu(cb, tuid)
    await cb.answer("Обновлено")


@router.callback_query(F.data.startswith("adm:ugpall:"))
async def cb_adm_ugpall(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    tuid = int(cb.data.split(":")[2])
    await db.update_user(tuid, gamepasses_json=json.dumps(sorted(GAMEPASSES.keys())))
    await sync_team_power_cache(tuid)
    await db.log_admin(cb.from_user.id, f"Выдал все 11 GP игроку {tuid}")
    await cb.answer("Выданы все 11 геймпассов", show_alert=True)
    await render_adm_user_gp_menu(cb, tuid)


@router.callback_query(F.data.startswith("adm:uunlock:"))
async def cb_adm_uunlock(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    tuid = int(cb.data.split(":")[2])
    all_bids = [b["id"] for b in BIOMES]
    await db.update_user(tuid, unlocked_biomes_json=json.dumps(all_bids), dominus_gate=1, fantasy_unlocked=1)
    await db.log_admin(cb.from_user.id, f"Открыл все миры игроку {tuid}")
    await cb.answer("Открыты все 14 биомов, Dominus Gate и Fantasy World", show_alert=True)
    await render_adm_user_card(cb, tuid, cb.from_user.id)


@router.callback_query(F.data.startswith("adm:uboost:"))
async def cb_adm_uboost(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    tuid = int(cb.data.split(":")[2])
    for bk in BOOSTS_META:
        await db.add_boost(tuid, bk, 5)
    await cb.answer("Выдано по +5 каждого буста", show_alert=True)
    await render_adm_user_card(cb, tuid, cb.from_user.id)


@router.callback_query(F.data.startswith("adm:uban:"))
async def cb_adm_uban(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    tuid = int(cb.data.split(":")[2])
    if tuid == config.OWNER_ID:
        await cb.answer("Нельзя забанить владельца.", show_alert=True)
        return
    u = await db.get_user(tuid)
    if u:
        nxt = 0 if u["is_banned"] else 1
        await db.update_user(tuid, is_banned=nxt)
        await db.log_admin(cb.from_user.id, f"{'Забанил' if nxt else 'Разбанил'} {tuid}")
    await render_adm_user_card(cb, tuid, cb.from_user.id)
    await cb.answer("Обновлено")


@router.callback_query(F.data.startswith("adm:uadm:"))
async def cb_adm_uadm(cb: CallbackQuery) -> None:
    if cb.from_user.id != config.OWNER_ID:
        await cb.answer("Только владелец может назначать админов.", show_alert=True)
        return
    tuid = int(cb.data.split(":")[2])
    u = await db.get_user(tuid)
    if u:
        nxt = 0 if u["is_admin"] else 1
        await db.update_user(tuid, is_admin=nxt)
        await db.log_admin(cb.from_user.id, f"{'Назначил админом' if nxt else 'Снял админа'} {tuid}")
    await render_adm_user_card(cb, tuid, cb.from_user.id)
    await cb.answer("Права обновлены")


# -------------------- ПРОМОКОДЫ, СИСТЕМА, /updatelog, БЭКАП И СБРОС БД --------------------

@router.callback_query(F.data == "adm:promos")
async def cb_adm_promos(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_promos(cb)
    await cb.answer()


@router.callback_query(F.data.startswith("adm:ptgl:"))
async def cb_adm_ptgl(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.toggle_promo(cb.data.split(":")[2])
    await render_adm_promos(cb)
    await cb.answer("Переключено")


@router.callback_query(F.data.startswith("adm:pdel:"))
async def cb_adm_pdel(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.delete_promo(cb.data.split(":")[2])
    await render_adm_promos(cb)
    await cb.answer("Удалено")


@router.callback_query(F.data == "adm:pnew")
async def cb_adm_pnew(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await state.set_state(AdminFSM.new_promo)
    await cb.message.answer(
        "Введите: <code>КОД ВАЛЮТА СУММА ЛИМИТ</code>\n"
        "Валюты: <code>coins</code>, <code>fantasy_coins</code>, <code>diamonds</code> (лимит 0 = безлимит).",
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(AdminFSM.new_promo)
async def fsm_adm_pnew(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    parts = (m.text or "").split()
    try:
        code = parts[0].upper()
        kind = parts[1].lower()
        if kind not in ("coins", "fantasy_coins", "diamonds"):
            kind = "diamonds"
        val = int(parts[2])
        lim = int(parts[3]) if len(parts) > 3 else 0
    except Exception:
        await m.answer("Формат: <code>PSX2026 diamonds 10000 0</code>", parse_mode="HTML")
        return
    await db.create_promo(code, kind, val, lim)
    await db.log_admin(m.from_user.id, f"Создал промокод {code} ({val} {kind})")
    await render_adm_promos(m)


@router.callback_query(F.data == "adm:sys")
async def cb_adm_sys(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_system(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data == "adm:ulog_new")
async def cb_adm_ulog_new(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await state.set_state(AdminFSM.new_ulog)
    await cb.message.answer(
        "Введите запись для /updatelog в формате:\n<code>v2.3 | Заголовок | Текст изменений</code>",
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(AdminFSM.new_ulog)
async def fsm_adm_ulog_new(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    parts = [x.strip() for x in (m.text or "").split("|", 2)]
    if len(parts) < 3 or not parts[0] or not parts[2]:
        await m.answer("Формат: <code>v2.3 | Заголовок | Текст изменений</code>", parse_mode="HTML")
        return
    await db.add_update_log(parts[0], parts[1], parts[2])
    await db.log_admin(m.from_user.id, f"Добавил апдейт-лог {parts[0]}")
    await m.answer(f"Запись {parts[0]} добавлена в /updatelog.")
    await render_adm_system(m, m.from_user.id)


@router.callback_query(F.data == "adm:maint")
async def cb_adm_maint(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    nxt = 0 if db.cfg_int("maintenance") == 1 else 1
    await db.set_setting("maintenance", nxt)
    await db.log_admin(cb.from_user.id, f"Техработы: {'ВКЛ' if nxt else 'ВЫКЛ'}")
    await cb.answer("Техработы включены" if nxt else "Техработы выключены", show_alert=True)
    await render_adm_system(cb, cb.from_user.id)


@router.callback_query(F.data.startswith("adm:set:"))
async def cb_adm_set(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    sk = cb.data.split(":")[2]
    await state.set_state(AdminFSM.edit_setting)
    await state.update_data(sk=sk)
    await cb.message.answer(f"Новое число для <code>{sk}</code> (сейчас: <code>{db.cfg_str(sk)}</code>):", parse_mode="HTML")
    await cb.answer()


@router.message(AdminFSM.edit_setting)
async def fsm_adm_set(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    sk = str((await state.get_data()).get("sk") or "")
    await state.clear()
    try:
        v = float((m.text or "").replace(",", ".").strip())
        if v <= 0:
            raise ValueError
    except ValueError:
        await m.answer("Нужно положительное число.")
        return
    val_str = str(int(v)) if sk == "enchant_cost_gems" else str(v)
    await db.set_setting(sk, val_str)
    await db.log_admin(m.from_user.id, f"Изменил {sk} -> {val_str}")
    await render_adm_system(m, m.from_user.id)


def _create_sqlite_backup_sync(src_path: str, dst_path: str) -> None:
    src = sqlite3.connect(src_path)
    dst = sqlite3.connect(dst_path)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


@router.callback_query(F.data == "adm:backup")
async def cb_adm_backup(cb: CallbackQuery) -> None:
    if cb.from_user.id != config.OWNER_ID:
        await cb.answer("Только для владельца.", show_alert=True)
        return
    await cb.answer("Готовлю бэкап...")
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    tmp_path = Path(tempfile.gettempdir()) / f"psx_backup_{ts}.db"
    try:
        await asyncio.to_thread(_create_sqlite_backup_sync, config.DB_PATH, str(tmp_path))
        await cb.message.answer_document(FSInputFile(str(tmp_path)), caption=f"Бэкап БД PSX {config.BOT_VERSION} ({ts})")
        await db.log_admin(cb.from_user.id, "Скачал бэкап БД")
    except Exception as exc:
        await cb.message.answer(f"Ошибка бэкапа: {exc}")
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass


@router.callback_query(F.data == "adm:wipe_ask")
async def cb_adm_wipe_ask(cb: CallbackQuery) -> None:
    if cb.from_user.id != config.OWNER_ID:
        await cb.answer("Только для владельца.", show_alert=True)
        return
    await send_rich_screen(cb, [
        blk_paragraph(rt_bold("Подтверждение сброса БД")),
        blk_paragraph("Будут удалены все игроки, питомцы, балансы, Exist-счётчики, бусты и боссы. История обновлений и промокоды сохранятся."),
        blk_buttons([
            btn_cb("Подтвердить полный сброс", "adm:wipe_confirm", style="danger"),
            btn_cb("Отмена", "adm:sys", style="primary"),
        ]),
    ])
    await cb.answer()


@router.callback_query(F.data == "adm:wipe_confirm")
async def cb_adm_wipe_confirm(cb: CallbackQuery) -> None:
    if cb.from_user.id != config.OWNER_ID:
        await cb.answer("Только для владельца.", show_alert=True)
        return
    from handlers.trade import ACTIVE_TRADES
    ACTIVE_TRADES.clear()
    reset_runtime_caches()
    await db.wipe_database()
    await db.ensure_user(cb.from_user.id, cb.from_user.username or "", cb.from_user.full_name or "")
    await db.log_admin(cb.from_user.id, "Выполнил полный сброс БД (бета-вайп)")
    await cb.answer("База данных полностью сброшена.", show_alert=True)
    await render_admin_home(cb, cb.from_user.id)


@router.callback_query(F.data == "adm:bcall")
async def cb_adm_bcall(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await state.set_state(AdminFSM.broadcast_all)
    await cb.message.answer("Введите текст рассылки всем игрокам:")
    await cb.answer()


@router.message(AdminFSM.broadcast_all)
async def fsm_adm_bcall(m: Message, bot: Bot, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    txt = (m.text or "").strip()
    if not txt:
        return
    uids = await db.get_all_active_uids()
    ok = 0
    for puid in uids:
        try:
            await bot.send_message(puid, txt, parse_mode="HTML")
            ok += 1
            await asyncio.sleep(0.03)
        except Exception:
            pass
    await db.log_admin(m.from_user.id, f"Рассылка всем ({ok}/{len(uids)})")
    await m.answer(f"Доставлено: {ok}/{len(uids)}")
