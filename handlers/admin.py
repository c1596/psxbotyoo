"""Админ-панель PSX v1.1: Admin Abuse, Торговец, Логи игроков, Игроки, Промо, /updatelog, Бэкап и Сброс БД."""

from __future__ import annotations

import asyncio
import json
import random
import sqlite3
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, FSInputFile, Message

import config
from data_world import ALL_HUGE_IDS, BIOMES, BOOSTS_META, EXCLUSIVE_SHOP, GAMEPASSES, PETS, fmt_left, fmt_num
from database import db
from engine import (
    _roll_enchants_for_pet,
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
    upload_db = State()


async def render_admin_home(target: Union[Message, CallbackQuery], uid: int) -> None:
    st = await db.get_global_stats()
    srv = get_server_boosts()
    sboss = await db.get_active_server_boss()
    visit, _ = await db.get_or_spawn_merchant(force=False)
    maint = db.cfg_int("maintenance") == 1
    role = "Владелец" if uid == config.OWNER_ID else "Админ"

    blocks = [
        blk_paragraph(rt_bold(f"Админка {config.BOT_VERSION} ({role})")),
        blk_table([
            [rt_bold("Онлайн / Визиты"), f"{get_playing_count()} (10м) | {db.cfg_int('visits'):,}"],
            [rt_bold("Игроки / Fantasy"), f"{st['users']} | {st['fantasy_users']} в Fantasy"],
            [rt_bold("Петы / Huge / Плаза"), f"{st['pets']:,} | {st['huges']:,} Huge | {st.get('plaza_lots', 0)} лотов"],
            [rt_bold("Бусты сервера"), f"🍀x{srv['luck']:g} | 💰x{srv['coins']:g} | 💎x{srv['gems']:g}"],
            [rt_bold("Босс / Торговец"), f"{sboss['name'][:14] if sboss else 'Нет'} | {'🟢 Тут' if visit else '⚪️ Нет'}"],
            [rt_bold("Техработы"), "Включены" if maint else "Выключены"],
        ]),
        blk_buttons([
            btn_cb("⚡ Admin Abuse", "adm:abuse", style="danger"),
            btn_cb("👥 Игроки", "adm:users:0", style="success"),
        ]),
        blk_buttons([
            btn_cb("🔍 Найти игрока", "adm:ufind", style="primary"),
            btn_cb("📊 Логи игроков", "adm:plogs:all", style="primary"),
        ]),
        blk_buttons([
            btn_cb("🎟 Промокоды", "adm:promos"),
            btn_cb("⚙️ Система / БД", "adm:sys"),
        ]),
    ]
    await send_rich_screen(target, blocks)


async def render_adm_abuse(target: Union[Message, CallbackQuery]) -> None:
    srv = get_server_boosts()
    dur = max(5, db.cfg_int("abuse_dur_min"))
    onl = get_playing_count()
    sboss = await db.get_active_server_boss()
    visit, wait_s = await db.get_or_spawn_merchant(force=False)
    mrc_s = f"🟢 Тут ({fmt_left(int(visit['ends_at']) - int(time.time()))})" if visit else f"через {fmt_left(wait_s)}"

    blocks = [
        blk_paragraph(rt_bold(f"Admin Abuse (онлайн: {onl} | {dur}м)")),
        blk_table([
            [rt_bold("Luck"), f"+{srv['luck'] - 1.0:g} ({fmt_left(srv['luck_left'])})"],
            [rt_bold("Coins / Gems"), f"x{srv['coins']:g} ({fmt_left(srv['coins_left'])}) | x{srv['gems']:g} ({fmt_left(srv['gems_left'])})"],
            [rt_bold("Босс / Торговец"), f"{sboss['name'][:14] if sboss else 'Нет'} | {mrc_s}"],
        ]),
        blk_buttons([
            btn_cb(f"{'• ' if dur == m else ''}{m}м", f"adm:adur:{m}", style="primary" if dur == m else None)
            for m in (5, 15, 30, 60)
        ]),
        blk_buttons([
            btn_cb("Luck +2", "adm:sb:luck:3", style="success"),
            btn_cb("Luck +4", "adm:sb:luck:5", style="danger"),
            btn_cb("Coins x3", "adm:sb:coins:3", style="primary"),
        ]),
        blk_buttons([
            btn_cb("Gems x2", "adm:sb:gems:2", style="primary"),
            btn_cb("Комбо x3", "adm:sb:all:3", style="danger"),
            btn_cb("Сброс бустов", "adm:sb:clear:0"),
        ]),
        blk_buttons([
            btn_cb("+5K💎 онлайн", "adm:odrop:gems:5000", style="primary"),
            btn_cb("+2 буста онлайн", "adm:odrop:boosts:2", style="success"),
            btn_cb("Huge Cat 1 счастл.", "adm:odrop:huge1:1", style="danger"),
        ]),
        blk_buttons([
            btn_cb("Босс 50M HP", "adm:sboss:spawn", style="danger"),
            btn_cb("Босс 15B HP", "adm:sboss:haunted", style="danger"),
            btn_cb("Босс 120B HP", "adm:sboss:heaven", style="danger"),
        ]),
        blk_buttons([
            btn_cb("🕵️‍♂️ Призвать Торговца", "adm:mrc_spawn", style="success"),
            btn_cb("Анонс онлайну", "adm:oann", style="primary"),
        ]),
        blk_buttons([btn_cb("Назад", "adm:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_adm_player_logs(
    target: Union[Message, CallbackQuery],
    flt: str = "all",
    only_uid: Optional[int] = None,
) -> None:
    ev_type = None if flt == "all" else flt
    rows_db = await db.get_player_logs(uid=only_uid, event_type=ev_type, limit=14)
    t_rows = []
    for r in rows_db:
        dt = datetime.fromtimestamp(int(r["created_at"])).strftime("%d.%m %H:%M")
        who = str(r.get("full_name") or r["user_id"])[:12]
        t_rows.append([dt, rt_bold(f"[{r['event_type']}] {who}"), str(r["details"])[:46]])
    if not t_rows:
        t_rows.append(["-", "-", "Событий пока нет"])

    title = f"📊 Логи игрока {only_uid}" if only_uid else f"📊 Логи игроков ({flt})"
    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(title)),
    ]
    if not only_uid:
        blocks.append(blk_buttons([
            btn_cb("Все", "adm:plogs:all", style="primary" if flt == "all" else None),
            btn_cb("🛡 Макросы", "adm:plogs:macro", style="danger" if flt == "macro" else None),
            btn_cb("🏛 Плаза", "adm:plogs:plaza", style="success" if flt == "plaza" else None),
        ]))
        blocks.append(blk_buttons([
            btn_cb("🧬 Fusing", "adm:plogs:fuse", style="primary" if flt == "fuse" else None),
            btn_cb("👑 Huge", "adm:plogs:huge", style="danger" if flt == "huge" else None),
            btn_cb("🗺 Биомы", "adm:plogs:biome", style="primary" if flt == "biome" else None),
        ]))
    blocks.append(blk_table(t_rows, headers=["Время", "Игрок", "Событие"]))
    if only_uid:
        blocks.append(blk_buttons([btn_cb("Назад к игроку", f"adm:u:{only_uid}", style="primary")]))
    else:
        blocks.append(blk_buttons([btn_cb("🔄 Обновить", f"adm:plogs:{flt}"), btn_cb("Назад", "adm:home")]))
    await send_rich_screen(target, blocks)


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
            [rt_bold("GP / Миры"), f"{len(gps)}/11 | Fantasy: {'да' if u.get('fantasy_unlocked') else 'нет'} | HeavenGate: {'да' if u.get('heaven_gate') else 'нет'}"],
            [rt_bold("Статус"), f"{'Админ' if u['is_admin'] else 'Игрок'} | {'Бан' if u['is_banned'] else 'Активен'}"],
        ]),
        blk_buttons([
            btn_cb("+10M💰", f"adm:ug:{tuid}:coins:10000000", style="success"),
            btn_cb("+1B💰", f"adm:ug:{tuid}:coins:1000000000", style="success"),
            btn_cb("+50M🌟", f"adm:ug:{tuid}:fcoins:50000000", style="primary"),
        ]),
        blk_buttons([
            btn_cb("+100K💎", f"adm:ug:{tuid}:gems:100000", style="primary"),
            btn_cb("+1M💎", f"adm:ug:{tuid}:gems:1000000", style="danger"),
            btn_cb("Своя сумма", f"adm:ucur:{tuid}"),
        ]),
        blk_buttons([
            btn_cb("Выдать пета", f"adm:upetm:{tuid}", style="danger"),
            btn_cb("Геймпассы (11)", f"adm:ugp:{tuid}", style="primary"),
            btn_cb("📊 Логи игрока", f"adm:plogu:{tuid}"),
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
        blk_paragraph(rt_italic("v1.1: OG Huge Cat, Exclusive Shop (Волны 1-4) и топ мифики Hell/Heaven.")),
        blk_buttons([
            btn_cb("Huge Cat", f"adm:upet:{tuid}:huge_cat:normal", style="danger"),
            btn_cb("Wyvern (6.5M)", f"adm:upet:{tuid}:ex_wyvern:normal", style="primary"),
        ]),
        blk_buttons([
            btn_cb("Storm Wolf", f"adm:upet:{tuid}:ex_storm_wolf:normal", style="primary"),
            btn_cb("Valkyrie", f"adm:upet:{tuid}:ex_valkyrie:normal", style="primary"),
            btn_cb("Gargoyle", f"adm:upet:{tuid}:ex_gargoyle:normal", style="success"),
        ]),
        blk_buttons([
            btn_cb("RB Phantom Wolf", f"adm:upet:{tuid}:phantom_wolf:rainbow", style="primary"),
            btn_cb("RB Empyrean Drg", f"adm:upet:{tuid}:empyrean_dragon:rainbow", style="danger"),
            btn_cb("RB Angelus", f"adm:upet:{tuid}:angelus:rainbow", style="danger"),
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
            btn_cb("📰 + Апдейт-лог", "adm:ulog_new", style="primary"),
        ]),
    ]
    if uid == config.OWNER_ID:
        rows_btns.append(blk_buttons([
            btn_cb("💾 Скачать БД", "adm:backup", style="success"),
            btn_cb("📤 Загрузить БД", "adm:upload_db", style="primary"),
        ]))
        rows_btns.append(blk_buttons([
            btn_cb("🗑 Сбросить БД (бета)", "adm:wipe_ask", style="danger"),
        ]))
    rows_btns.append(blk_buttons([btn_cb("Назад", "adm:home")]))

    await send_rich_screen(target, [
        blk_paragraph(rt_bold("Система, настройки и логи")),
        blk_table(log_rows, headers=["Время", "Действие"]),
        *rows_btns,
    ])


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


@router.callback_query(F.data == "adm:mrc_spawn")
async def cb_adm_mrc_spawn(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.get_or_spawn_merchant(force=True)
    await db.log_admin(cb.from_user.id, "Призвал Traveling Merchant на 10 мин")
    await cb.answer("🕵️‍♂️ Торговец призван на 10 минут!", show_alert=True)
    await render_adm_abuse(cb)


@router.callback_query(F.data.startswith("adm:plogs:"))
async def cb_adm_plogs(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_player_logs(cb, cb.data.split(":")[2], None)
    await cb.answer()


@router.callback_query(F.data.startswith("adm:plogu:"))
async def cb_adm_plogu(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_player_logs(cb, "all", int(cb.data.split(":")[2]))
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
        for k in ("srv_luck_until", "srv_coins_until", "srv_gems_until"):
            await db.set_setting(k, 0)
        await db.log_admin(cb.from_user.id, "Сбросил серверные бусты")
    elif kind == "all":
        for k in ("luck", "coins", "gems"):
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
    if preset == "heaven":
        nm, hp, rg = "Heaven Seraph Chest", 120_000_000_000, 18_000
    elif preset == "haunted":
        nm, hp, rg = "Haunted Overlord", 15_000_000_000, 12_000
    else:
        nm, hp, rg = "Giant Diamond Chest", 50_000_000, 5_000
    bid = await db.spawn_server_boss(nm, hp, rg, "huge_cat", dur)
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
    parts = cb.data.split(":")
    tuid, pid, tier = int(parts[2]), parts[3], parts[4]
    if pid not in PETS:
        await cb.answer("Питомец не найден.", show_alert=True)
        return
    ench = EXCLUSIVE_SHOP[pid]["enchants"] if pid in EXCLUSIVE_SHOP else ""
    if PETS[pid]["rar"] == "mythical":
        ench = _roll_enchants_for_pet("mythical")
    _, sn = await db.add_pet(tuid, pid, tier, is_shiny=0, enchant=ench)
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
    await db.update_user(
        tuid,
        unlocked_biomes_json=json.dumps(all_bids),
        dominus_gate=1,
        heaven_gate=1,
        fantasy_unlocked=1,
    )
    await db.log_admin(cb.from_user.id, f"Открыл все 16 биомов и врата игроку {tuid}")
    await cb.answer("Открыты все 16 биомов, Dominus Gate, Heaven Gate и Fantasy World", show_alert=True)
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
        await m.answer("Формат: <code>PSX2026 diamonds 5000 0</code>", parse_mode="HTML")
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
        "Введите запись для /updatelog в формате:\n<code>v1.2 | Заголовок | Текст изменений</code>",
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
        await m.answer("Формат: <code>v1.2 | Заголовок | Текст изменений</code>", parse_mode="HTML")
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
        v = int((m.text or "").strip())
        if v <= 0:
            raise ValueError
    except ValueError:
        await m.answer("Нужно положительное целое число.")
        return
    await db.set_setting(sk, str(v))
    await db.log_admin(m.from_user.id, f"Изменил {sk} -> {v}")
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
        blk_paragraph("Будут удалены все игроки, питомцы, балансы, Плаза, Exist-счётчики, бусты и логи. История обновлений и промокоды сохранятся."),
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
def _validate_and_replace_db_sync(src_tmp_path: str, dst_db_path: str) -> tuple:
    """
    Проверяет загруженный файл (заголовок SQLite, PRAGMA integrity_check, таблицы)
    и безопасно заменяет рабочую базу данных без повреждения WAL.
    Возвращает (users_count, pets_count).
    """
    import os as _os
    import shutil as _shutil

    src_p = Path(src_tmp_path)
    dst_p = Path(dst_db_path)
    if not src_p.is_file() or src_p.stat().st_size < 1024:
        raise ValueError("Файл слишком маленький или не существует.")

    with src_p.open("rb") as fh:
        if fh.read(16) != b"SQLite format 3\x00":
            raise ValueError("Это не файл SQLite (отсутствует заголовок SQLite format 3).")

    # Проверяем целостность и наличие обязательных таблиц PSX
    chk_conn = sqlite3.connect(str(src_p))
    try:
        ic = chk_conn.execute("PRAGMA integrity_check").fetchone()
        if not ic or ic[0] != "ok":
            raise ValueError(f"База повреждена (integrity_check: {ic}).")
        tables = {
            r[0] for r in chk_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if not {"users", "user_pets", "settings"}.issubset(tables):
            raise ValueError("В файле отсутствуют таблицы PSX (users / user_pets / settings).")
        u_cnt = int(chk_conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] or 0)
        p_cnt = int(chk_conn.execute("SELECT COUNT(*) FROM user_pets").fetchone()[0] or 0)
    finally:
        chk_conn.close()

    dst_p.parent.mkdir(parents=True, exist_ok=True)
    # Сохраняем страховочную копию текущей БД (если она валидна)
    if dst_p.is_file() and dst_p.stat().st_size >= 1024:
        try:
            with dst_p.open("rb") as fh:
                if fh.read(16) == b"SQLite format 3\x00":
                    _shutil.copy2(str(dst_p), str(dst_p.with_name(f"{dst_p.stem}_before_upload.db")))
        except Exception:
            pass

    # Собираем чистый файл-копию в ту же директорию через sqlite3.backup (без WAL-хвостов)
    staging_p = dst_p.with_name(f".{dst_p.name}.staging_{int(time.time())}")
    s_conn = sqlite3.connect(str(src_p))
    d_conn = sqlite3.connect(str(staging_p))
    try:
        s_conn.backup(d_conn)
    finally:
        d_conn.close()
        s_conn.close()

    for sfx in ("-wal", "-shm"):
        side = Path(f"{dst_db_path}{sfx}")
        if side.exists():
            try:
                side.unlink()
            except Exception:
                pass

    _os.replace(str(staging_p), str(dst_p))

    for sfx in ("-wal", "-shm"):
        side = Path(f"{dst_db_path}{sfx}")
        if side.exists():
            try:
                side.unlink()
            except Exception:
                pass

    return u_cnt, p_cnt


@router.callback_query(F.data == "adm:upload_db")
async def cb_adm_upload_db(cb: CallbackQuery, state: FSMContext) -> None:
    if cb.from_user.id != config.OWNER_ID:
        await cb.answer("Только для владельца.", show_alert=True)
        return
    await state.set_state(AdminFSM.upload_db)
    await cb.message.answer(
        "📤 <b>Отправьте файл базы данных (.db)</b> прямо сюда как документ (например, <code>psx_game_v1_1.db</code> или <code>psx_game.db</code>).\n"
        "Бот проверит целостность и безопасно заменит БД.\n"
        "Для отмены напишите <code>/cancel</code>.",
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(AdminFSM.upload_db)
async def fsm_adm_upload_db(m: Message, bot: Bot, state: FSMContext) -> None:
    if m.from_user.id != config.OWNER_ID:
        await state.clear()
        return

    if m.text and m.text.strip().lower() in ("/cancel", "отмена", "cancel"):
        await state.clear()
        await m.answer("❌ Загрузка БД отменена.")
        return

    if not m.document:
        await m.answer("⚠️ Пришлите именно файл-документ <code>.db</code> (или напишите <code>/cancel</code>).", parse_mode="HTML")
        return

    fname = (m.document.file_name or "").lower()
    if not fname.endswith((".db", ".sqlite", ".sqlite3")):
        await m.answer("⚠️ Нужен файл с расширением <code>.db</code> / <code>.sqlite</code>.", parse_mode="HTML")
        return

    await state.clear()
    status_msg = await m.answer("⏳ Скачиваю и проверяю базу данных...")
    tmp_in = Path(tempfile.gettempdir()) / f"psx_tg_upload_{int(time.time())}.db"

    try:
        await bot.download(m.document, destination=str(tmp_in))
        u_cnt, p_cnt = await asyncio.to_thread(_validate_and_replace_db_sync, str(tmp_in), config.DB_PATH)

        from handlers.trade import ACTIVE_TRADES
        ACTIVE_TRADES.clear()
        reset_runtime_caches()

        await db.init()
        await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
        await db.log_admin(m.from_user.id, f"Загрузил БД через Telegram ({u_cnt} игроков, {p_cnt} петов)")

        await status_msg.edit_text(
            f"✅ <b>База данных успешно загружена и проверена!</b>\n"
            f"👥 Игроков: <b>{u_cnt}</b> | 🐾 Питомцев: <b>{p_cnt}</b>\n"
            f"Настройки и таблицы v1.1 обновлены автоматически.",
            parse_mode="HTML",
        )
        await render_admin_home(m, m.from_user.id)
    except Exception as exc:
        await status_msg.edit_text(f"❌ Не удалось загрузить БД: <code>{exc}</code>", parse_mode="HTML")
    finally:
        if tmp_in.exists():
            try:
                tmp_in.unlink()
            except Exception:
                pass
