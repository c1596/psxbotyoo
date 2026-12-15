"""Мега Админ-панель PSX v1.2+: 4-вкладочный Admin Abuse, Конструктор Ивентов Хуга, Модерация Плазы, Экономика и Загрузка БД."""

from __future__ import annotations

import asyncio
import json
import os
import random
import shutil
import sqlite3
import string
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
from data_world import (
    ALL_HUGE_IDS,
    BIOMES,
    BOOSTS_META,
    EGGS,
    EGG_MAP,
    EVENT_HUGE_IDS,
    EXCLUSIVE_SHOP,
    GAMEPASSES,
    PETS,
    TIERS,
    fmt_left,
    fmt_num,
)
from database import db
from engine import (
    _roll_enchants_for_pet,
    fmt_pet_name,
    get_active_huge_event,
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
    custom_pet = State()
    new_promo = State()
    new_ulog = State()
    broadcast_all = State()
    announce_online = State()
    edit_setting = State()
    upload_db = State()
    ev_huge_chance = State()
    mass_custom_drop = State()
    custom_boss = State()


# -------------------- 📊 ГЛАВНАЯ АДМИНКИ --------------------

async def render_admin_home(target: Union[Message, CallbackQuery], uid: int) -> None:
    st = await db.get_global_stats()
    srv = get_server_boosts()
    ev = get_active_huge_event()
    sboss = await db.get_active_server_boss()
    visit, _ = await db.get_or_spawn_merchant(force=False)
    maint = db.cfg_int("maintenance") == 1
    role = "Владелец" if uid == config.OWNER_ID else "Админ"

    ev_s = f"🟢 {ev['huge_name']} ({ev['chance']:g}% в {ev['egg_name'][:10]})" if ev else "⚪️ Выкл"
    b_tags = []
    if srv["luck"] > 1: b_tags.append(f"🍀x{srv['luck']:g}")
    if srv["coins"] > 1: b_tags.append(f"💰x{srv['coins']:g}")
    if srv["gems"] > 1: b_tags.append(f"💎x{srv['gems']:g}")
    if srv["dmg"] > 1: b_tags.append(f"⚔️x{srv['dmg']:g}")
    if srv["lbag"] > 1: b_tags.append(f"🎒x{srv['lbag']:g}")
    if srv["magic"]: b_tags.append("✨Magic")
    if srv["eggdisc"]: b_tags.append("💸-50%")
    if srv["nocd"]: b_tags.append("⚡NoCD")

    blocks = [
        blk_paragraph(rt_bold(f"⚙️ Админка {config.BOT_VERSION} ({role})")),
        blk_table([
            [rt_bold("Онлайн / Визиты"), f"{get_playing_count()} (10м) | {db.cfg_int('visits'):,}"],
            [rt_bold("Игроки / Миры"), f"{st['users']} | Fant: {st['fantasy_users']} | Tech: {st.get('tech_users', 0)}"],
            [rt_bold("Петы / Huge / DM"), f"{st['pets']:,} | {st['huges']:,} Huge | {st.get('dm_jobs', 0)} в DM"],
            [rt_bold("Бусты сервера"), " ".join(b_tags) if b_tags else "нет"],
            [rt_bold("🥚 Ивент Хуга"), ev_s],
            [rt_bold("Босс / Торг / Плаза"), f"{sboss['name'][:11] if sboss else 'Нет'} | {'🟢' if visit else '⚪️'} | {st.get('plaza_lots', 0)} лот."],
            [rt_bold("Техработы"), "🔴 ВКЛ" if maint else "🟢 ВЫКЛ"],
        ]),
        blk_buttons([
            btn_cb("⚡ Admin Abuse", "adm:ab:boosts", style="danger"),
            btn_cb("🥚 Ивент Хуга", "adm:ab:hugeev", style="primary"),
        ]),
        blk_buttons([
            btn_cb("👥 Игроки", "adm:users:0", style="success"),
            btn_cb("🔍 Найти игрока", "adm:ufind", style="primary"),
            btn_cb("📊 Логи игроков", "adm:plogs:all"),
        ]),
        blk_buttons([
            btn_cb("📈 Экономика", "adm:eco", style="primary"),
            btn_cb("🏛 Плаза (Мод.)", "adm:plzmod:0"),
            btn_cb("🎟 Промокоды", "adm:promos"),
        ]),
        blk_buttons([
            btn_cb("⚙️ Система / БД / Загрузка .db", "adm:sys", style="success"),
        ]),
    ]
    await send_rich_screen(target, blocks)


# -------------------- ⚡ ADMIN ABUSE (4 ВКЛАДКИ) --------------------

def _abuse_nav_row(tab: str) -> Dict[str, Any]:
    return blk_buttons([
        btn_cb("⚡ Бусты", "adm:ab:boosts", style="danger" if tab == "boosts" else None),
        btn_cb("🥚 Ивент Хуга", "adm:ab:hugeev", style="primary" if tab == "hugeev" else None),
        btn_cb("🌧 Раздачи", "adm:ab:drops", style="success" if tab == "drops" else None),
        btn_cb("👹 Боссы/Мир", "adm:ab:world", style="primary" if tab == "world" else None),
    ])


async def render_adm_abuse(target: Union[Message, CallbackQuery], tab: str = "boosts") -> None:
    if tab not in ("boosts", "hugeev", "drops", "world"):
        tab = "boosts"
    srv = get_server_boosts()
    dur = max(5, db.cfg_int("abuse_dur_min"))
    onl = get_playing_count()

    if tab == "hugeev":
        await render_adm_huge_event(target)
        return

    if tab == "drops":
        scope = db.cfg_str("ab_drop_scope") or "online"
        all_cnt = len(await db.get_all_active_uids())
        tgt_lbl = f"🟢 Онлайн ({onl})" if scope == "online" else f"🌍 ВСЕ ({all_cnt})"
        blocks = [
            blk_paragraph(rt_bold(f"🌧 Admin Abuse — Раздачи ({tgt_lbl})")),
            _abuse_nav_row("drops"),
            blk_buttons([
                btn_cb(f"{'• ' if scope == 'online' else ''}🟢 Онлайн ({onl})", "adm:dscope:online", style="success" if scope == "online" else None),
                btn_cb(f"{'• ' if scope == 'all' else ''}🌍 Все игроки ({all_cnt})", "adm:dscope:all", style="danger" if scope == "all" else None),
            ]),
            blk_buttons([
                btn_cb("+10K💎", "adm:odrop:gems:10000", style="primary"),
                btn_cb("+50K💎", "adm:odrop:gems:50000", style="primary"),
                btn_cb("+250K💎", "adm:odrop:gems:250000", style="danger"),
            ]),
            blk_buttons([
                btn_cb("+100M💰", "adm:odrop:coins:100000000", style="success"),
                btn_cb("+50M🌟", "adm:odrop:fcoins:50000000", style="primary"),
                btn_cb("+5M⚙️", "adm:odrop:tcoins:5000000", style="success"),
            ]),
            blk_buttons([
                btn_cb("+2 буста", "adm:odrop:boosts:2", style="success"),
                btn_cb("+3 всех бустов", "adm:odrop:allboosts:3", style="danger"),
                btn_cb("✏️ Своя валюта", "adm:odrop_custom", style="primary"),
            ]),
            blk_buttons([
                btn_cb("👑 Huge 1 счастл.", "adm:odrop:huge1:1", style="danger"),
                btn_cb("👑 Huge 3 счастл.", "adm:odrop:huge3:3", style="danger"),
            ]),
            blk_buttons([
                btn_cb("🟣 Готовы ВСЕ DM!", "adm:dm_finish_all", style="primary"),
                btn_cb("🔄 Сброс КД боссов", "adm:boss_cd_all", style="success"),
            ]),
            blk_buttons([
                btn_cb("🎟 Флеш-промокод (15K💎/10шт)", "adm:flash_promo", style="danger"),
                btn_cb("🔙 В Админку", "adm:home"),
            ]),
        ]
        await send_rich_screen(target, blocks)
        return

    if tab == "world":
        sboss = await db.get_active_server_boss()
        visit, wait_s = await db.get_or_spawn_merchant(force=False)
        mrc_s = f"🟢 Тут ({fmt_left(int(visit['ends_at']) - int(time.time()))})" if visit else f"через {fmt_left(wait_s)}"
        blocks = [
            blk_paragraph(rt_bold(f"👹 Admin Abuse — Боссы, Торговец и Анонсы ({dur}м)")),
            _abuse_nav_row("world"),
            blk_table([
                [rt_bold("Серверный Босс"), f"{sboss['name']} ({fmt_num(sboss['cur_hp'])})" if sboss else "Нет"],
                [rt_bold("Торговец"), mrc_s],
                [rt_bold("Онлайн (10м)"), f"{onl} игроков"],
            ]),
            blk_buttons([
                btn_cb("Босс 50M", "adm:sboss:spawn", style="danger"),
                btn_cb("Босс 120B", "adm:sboss:heaven", style="danger"),
                btn_cb("Босс 3T", "adm:sboss:tech", style="danger"),
            ]),
            blk_buttons([
                btn_cb("Босс 25T (Гига)", "adm:sboss:giga", style="danger"),
                btn_cb("✏️ Свой Босс", "adm:sboss_custom", style="primary"),
                btn_cb("💥 Убить Босса", "adm:sboss_kill"),
            ]),
            blk_buttons([
                btn_cb("🕵️‍♂️ Торговец (10м)", "adm:mrc_spawn", style="success"),
                btn_cb("💎 VIP-Торговец -50%", "adm:mrc_vip", style="danger"),
                btn_cb("⏹ Убрать", "adm:mrc_stop"),
            ]),
            blk_buttons([
                btn_cb("📢 Анонс онлайну", "adm:oann", style="primary"),
                btn_cb("📢 Рассылка ВСЕМ", "adm:bcall", style="danger"),
            ]),
            blk_buttons([btn_cb("🔙 В Админку", "adm:home")]),
        ]
        await send_rich_screen(target, blocks)
        return

    # tab == "boosts"
    blocks = [
        blk_paragraph(rt_bold(f"⚡ Admin Abuse — Серверные Бусты и Режимы (онлайн: {onl} | {dur}м)")),
        _abuse_nav_row("boosts"),
        blk_table([
            [rt_bold("Luck / Damage"), f"+{srv['luck'] - 1.0:g} ({fmt_left(srv['luck_left'])}) | x{srv['dmg']:g} ({fmt_left(srv['dmg_left'])})"],
            [rt_bold("Coins / Gems"), f"x{srv['coins']:g} ({fmt_left(srv['coins_left'])}) | x{srv['gems']:g} ({fmt_left(srv['gems_left'])})"],
            [rt_bold("Режимы"), f"🎒x{srv['lbag']:g} | ✨{'ВКЛ' if srv['magic'] else 'выкл'} | 💸-50%:{'ВКЛ' if srv['eggdisc'] else 'выкл'} | ⚡NoCD:{'ВКЛ' if srv['nocd'] else 'выкл'}"],
        ]),
        blk_buttons([
            btn_cb(f"{'• ' if dur == m else ''}{m}м", f"adm:adur:{m}", style="primary" if dur == m else None)
            for m in (5, 15, 30, 60, 180)
        ]),
        blk_buttons([
            btn_cb("🍀 Luck +2", "adm:sb:luck:3", style="success"),
            btn_cb("🍀 Luck +4", "adm:sb:luck:5", style="primary"),
            btn_cb("🍀 Luck +9", "adm:sb:luck:10", style="danger"),
        ]),
        blk_buttons([
            btn_cb("💰 Coins x3", "adm:sb:coins:3", style="success"),
            btn_cb("💰 Coins x5", "adm:sb:coins:5", style="danger"),
            btn_cb("💎 Gems x3", "adm:sb:gems:3", style="primary"),
        ]),
        blk_buttons([
            btn_cb("⚔️ DMG x2", "adm:sb:dmg:2", style="primary"),
            btn_cb("⚔️ DMG x5", "adm:sb:dmg:5", style="danger"),
            btn_cb("🎒 LBag x3", "adm:sb:lbag:3", style="success"),
        ]),
        blk_buttons([
            btn_cb("✨ Free Magic Eggs", "adm:sb:magic:1", style="primary"),
            btn_cb("💸 Яйца -50%", "adm:sb:eggdisc:1", style="success"),
            btn_cb("⚡ No-CD Party", "adm:sb:nocd:1", style="danger"),
        ]),
        blk_buttons([
            btn_cb("🔥 МЕГА-КОМБО ВСЁ", "adm:sb:mega:1", style="danger"),
            btn_cb("⏹ Сброс бустов", "adm:sb:clear:0"),
            btn_cb("🔙 В Админку", "adm:home"),
        ]),
    ]
    await send_rich_screen(target, blocks)


# -------------------- 🥚 КОНСТРУКТОР ИВЕНТОВ НА ХЬЮГОВ В ЯЙЦАХ --------------------

async def render_adm_huge_event(target: Union[Message, CallbackQuery]) -> None:
    ev = get_active_huge_event()
    sel_h = db.cfg_str("ev_huge_id")
    if sel_h not in PETS:
        sel_h = "huge_cat"
    sel_egg = db.cfg_str("ev_huge_egg") or "any"
    egg_lbl = "🌍 ВСЕ ЯЙЦА" if sel_egg == "any" else EGG_MAP.get(sel_egg, {"name": sel_egg})["name"]
    sel_ch = max(0.001, db.cfg_float("ev_huge_chance") or 0.05)
    sel_tot = db.cfg_int("ev_huge_total")
    sel_left = db.cfg_int("ev_huge_left")
    tot_lbl = f"{sel_left}/{sel_tot} шт." if sel_tot > 0 else "∞ Безлимит"
    dur = max(5, db.cfg_int("abuse_dur_min"))

    status_s = f"🟢 АКТИВЕН ({fmt_left(ev['time_left'])})" if ev else "⚪️ Выключен"
    blocks = [
        blk_paragraph(rt_bold("🥚 Конструктор Ивентов на Хьюгов в яйцах")),
        _abuse_nav_row("hugeev"),
        blk_table([
            [rt_bold("Статус"), status_s],
            [rt_bold("👑 Huge"), f"{PETS[sel_h]['ico']} {PETS[sel_h]['name']}"],
            [rt_bold("🥚 Яйцо"), egg_lbl],
            [rt_bold("🎲 Шанс / Тираж"), f"{sel_ch:g}% (с уд. до x2) | {tot_lbl}"],
        ]),
        blk_paragraph(rt_italic("1. Выберите Хьюга для спавна в ивенте:")),
        blk_buttons([
            btn_cb(f"{'• ' if sel_h == h else ''}{PETS[h]['ico']}{PETS[h]['name'].replace('Huge ', '')}", f"adm:evh:{h}", style="primary" if sel_h == h else None)
            for h in EVENT_HUGE_IDS[:3]
        ]),
        blk_buttons([
            btn_cb(f"{'• ' if sel_h == h else ''}{PETS[h]['ico']}{PETS[h]['name'].replace('Huge ', '')}", f"adm:evh:{h}", style="primary" if sel_h == h else None)
            for h in EVENT_HUGE_IDS[3:6]
        ]),
        blk_buttons([
            btn_cb("🌍 Во ВСЕХ яйцах", "adm:evegg:any", style="success" if sel_egg == "any" else None),
            btn_cb("🥚 Выбрать яйцо (30)", "adm:eveggpick:0", style="primary" if sel_egg != "any" else None),
        ]),
        blk_buttons([
            btn_cb("0.01%", "adm:evch:0.01"),
            btn_cb("0.05%", "adm:evch:0.05"),
            btn_cb("0.1%", "adm:evch:0.1"),
            btn_cb("0.5%", "adm:evch:0.5"),
            btn_cb("1%", "adm:evch:1"),
            btn_cb("✏️ %", "adm:evch_fsm", style="primary"),
        ]),
        blk_buttons([
            btn_cb("∞ Лимит", "adm:evstk:0", style="primary" if sel_tot == 0 else None),
            btn_cb("5 шт", "adm:evstk:5", style="primary" if sel_tot == 5 else None),
            btn_cb("10 шт", "adm:evstk:10", style="primary" if sel_tot == 10 else None),
            btn_cb("25 шт", "adm:evstk:25", style="primary" if sel_tot == 25 else None),
            btn_cb("50 шт", "adm:evstk:50", style="primary" if sel_tot == 50 else None),
        ]),
        blk_buttons([
            btn_cb(f"▶️ СТАРТ ({dur}м)", f"adm:evgo:{dur}", style="success"),
            btn_cb("▶️ СТАРТ (1ч)", "adm:evgo:60", style="success"),
            btn_cb("▶️ СТАРТ (24ч)", "adm:evgo:1440", style="primary"),
        ]),
        blk_buttons([
            btn_cb("⏹ ОСТАНОВИТЬ ИВЕНТ", "adm:evstop", style="danger"),
            btn_cb("🔙 В Админку", "adm:home"),
        ]),
    ]
    await send_rich_screen(target, blocks)


async def render_adm_egg_picker(target: Union[Message, CallbackQuery], page: int = 0) -> None:
    per = 9
    tp = max(1, (len(EGGS) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = EGGS[page * per : (page + 1) * per]

    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for e in chunk:
        buf.append(btn_cb(f"{e['ico']} {e['name'].replace(' Egg', '')}", f"adm:evegg:{e['id']}", style="primary"))
        if len(buf) == 3:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"adm:eveggpick:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"adm:eveggpick:{page + 1}"))

    await send_rich_screen(target, [
        blk_paragraph(rt_bold("🥚 Выберите яйцо для Ивента на Huge:")),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("🌍 Во ВСЕХ яйцах", "adm:evegg:any", style="success"), btn_cb("🔙 Назад", "adm:ab:hugeev")]),
    ])


# -------------------- 📈 ЭКОНОМИКА И 🏛 МОДЕРАЦИЯ ПЛАЗЫ --------------------

async def render_adm_economy(target: Union[Message, CallbackQuery]) -> None:
    eco = await db.get_economy_snapshot()
    h_rows = [
        [rt_bold(PETS.get(pid, {"name": pid})["name"]), f"{cnt:,} шт."]
        for pid, cnt in eco["huges_breakdown"]
    ] or [["Нет Huge", "0"]]

    await send_rich_screen(target, [
        blk_paragraph(rt_bold("📈 Сводка экономики сервера")),
        blk_table([
            [rt_bold("Активных игроков"), f"{eco['users']:,}"],
            [rt_bold("💰 Coins / 🌟 Fantasy"), f"{fmt_num(eco['coins'])} | {fmt_num(eco['fcoins'])}"],
            [rt_bold("⚙️ Tech Coins"), fmt_num(eco["tcoins"])],
            [rt_bold("💎 На руках / в Банках"), f"{fmt_num(eco['gems_hand'])} | {fmt_num(eco['gems_bank'])}"],
            [rt_bold("🟣 DM петов / в Банках"), f"{eco['dm_pets']:,} | {eco['pets_bank']:,}"],
        ]),
        blk_table(h_rows, headers=["Вид Huge", "Кол-во на сервере"]),
        blk_buttons([btn_cb("🔄 Обновить", "adm:eco", style="primary"), btn_cb("🔙 В Админку", "adm:home")]),
    ])


async def render_adm_plaza_mod(target: Union[Message, CallbackQuery], page: int = 0) -> None:
    per = 6
    lots, tot = await db.list_plaza_lots("all", 0, page, per)
    tp = max(1, (tot + per - 1) // per)
    page = max(0, min(page, tp - 1))

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    for lot in lots:
        pm = PETS.get(str(lot["pet_id"]), {"name": str(lot["pet_id"])})
        t_rows.append([
            rt_bold(f"#{lot['lot_id']} {pm['name'][:12]}"),
            f"{fmt_num(lot['price_gems'])}💎",
            str(lot.get("seller_name") or lot["seller_id"])[:11],
        ])
        btn_rows.append(blk_buttons([
            btn_cb(f"🗑 Снять лот #{lot['lot_id']} ({pm['name'][:10]})", f"adm:plzdel:{lot['lot_id']}:{page}", style="danger"),
        ]))
    if not t_rows:
        t_rows.append(["Плаза пуста", "-", "-"])

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"adm:plzmod:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp} ({tot})", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"adm:plzmod:{page + 1}"))

    await send_rich_screen(target, [
        blk_paragraph(rt_bold(f"🏛 Модерация Trading Plaza ({tot} лотов)")),
        blk_table(t_rows, headers=["Лот", "Цена", "Продавец"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("🔙 В Админку", "adm:home")]),
    ])


# -------------------- 📊 ЛОГИ И 👥 КАРТОЧКА ИГРОКА (РАСШИРЕННАЯ) --------------------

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
    blocks: List[Dict[str, Any]] = [blk_paragraph(rt_bold(title))]
    if not only_uid:
        blocks.append(blk_buttons([
            btn_cb("Все", "adm:plogs:all", style="primary" if flt == "all" else None),
            btn_cb("🛡 Макросы", "adm:plogs:macro", style="danger" if flt == "macro" else None),
            btn_cb("🏛 Плаза", "adm:plogs:plaza", style="success" if flt == "plaza" else None),
        ]))
        blocks.append(blk_buttons([
            btn_cb("🧬 Fusing", "adm:plogs:fuse", style="primary" if flt == "fuse" else None),
            btn_cb("🟣 DM", "adm:plogs:dm", style="primary" if flt == "dm" else None),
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
    all_pets = await db.get_pets(tuid, include_bank=True)
    huges = sum(1 for p in all_pets if p["pet_id"].startswith("huge_"))
    gps = parse_json_list(u.get("gamepasses_json"))
    bnk = await db.get_bank(tuid)
    dm_cnt = len(await db.list_dm_jobs(tuid))
    is_owner = viewer_uid == config.OWNER_ID

    blocks = [
        blk_paragraph(rt_bold(f"{u['full_name']} (@{u.get('username') or '-'}) | ID {tuid}")),
        blk_table([
            [rt_bold("Монеты"), f"💰 {fmt_num(u['coins'])} | 🌟 {fmt_num(u['fantasy_coins'])} | ⚙️ {fmt_num(u.get('tech_coins') or 0)}"],
            [rt_bold("Diamonds / Банк"), f"💎 {fmt_num(u['diamonds'])} | 🏦 T{bnk['tier']}: {fmt_num(bnk['gems'])}💎 ({bnk['pet_cnt']}п)"],
            [rt_bold("Сила / Петы / DM"), f"{fmt_num(u['team_power_cached'])} | {len(all_pets)} шт. (Huge: {huges}) | DM: {dm_cnt}"],
            [rt_bold("GP / Миры"), f"{len(gps)}/{len(GAMEPASSES)} | Fant: {'да' if u.get('fantasy_unlocked') else 'нет'} | Tech: {'да' if u.get('tech_unlocked') else 'нет'}"],
            [rt_bold("Статус"), f"{'Админ' if u['is_admin'] else 'Игрок'} | {'Бан' if u['is_banned'] else 'Активен'}"],
        ]),
        blk_buttons([
            btn_cb("+1B💰", f"adm:ug:{tuid}:coins:1000000000", style="success"),
            btn_cb("+500M🌟", f"adm:ug:{tuid}:fcoins:500000000", style="primary"),
            btn_cb("+50M⚙️", f"adm:ug:{tuid}:tcoins:50000000", style="success"),
        ]),
        blk_buttons([
            btn_cb("+100K💎", f"adm:ug:{tuid}:gems:100000", style="primary"),
            btn_cb("+1M💎", f"adm:ug:{tuid}:gems:1000000", style="danger"),
            btn_cb("✏️ Своя сумма", f"adm:ucur:{tuid}"),
        ]),
        blk_buttons([
            btn_cb("🎁 Выдать пета", f"adm:upetm:{tuid}", style="danger"),
            btn_cb("🐾 Инв. игрока", f"adm:uinv:{tuid}:0", style="primary"),
            btn_cb(f"🎫 GP ({len(GAMEPASSES)})", f"adm:ugp:{tuid}"),
        ]),
        blk_buttons([
            btn_cb("🟣 Финиш DM", f"adm:udm:{tuid}", style="primary"),
            btn_cb("🔄 Сброс КД", f"adm:ucd:{tuid}", style="success"),
            btn_cb("📊 Логи", f"adm:plogu:{tuid}"),
        ]),
        blk_buttons([
            btn_cb("🗺 Открыть 20 биомов", f"adm:uunlock:{tuid}", style="success"),
            btn_cb("+5 всех бустов", f"adm:uboost:{tuid}"),
        ]),
    ]
    ctrl = [btn_cb("Разбанить" if u["is_banned"] else "Забанить", f"adm:uban:{tuid}", style="danger")]
    if is_owner and tuid != config.OWNER_ID:
        ctrl.append(btn_cb("Снять админа" if u["is_admin"] else "Дать админа", f"adm:uadm:{tuid}", style="primary"))
    ctrl.append(btn_cb("К списку", "adm:users:0"))
    blocks.append(blk_buttons(ctrl))
    await send_rich_screen(target, blocks)


async def render_adm_user_inv(target: Union[Message, CallbackQuery], tuid: int, page: int = 0) -> None:
    pets = await db.get_pets(tuid, include_bank=True)
    per = 6
    tp = max(1, (len(pets) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = pets[page * per : (page + 1) * per]

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    for p in chunk:
        t_rows.append([rt_bold(f"#{p['id']} {fmt_pet_name(p)}"), str(p["tier"])])
        btn_rows.append(blk_buttons([
            btn_cb(f"🗑 Удалить #{p['id']} ({PETS.get(p['pet_id'], {'name': p['pet_id']})['name'][:11]})", f"adm:updel:{tuid}:{p['id']}:{page}", style="danger"),
        ]))
    if not t_rows:
        t_rows.append(["Нет питомцев", "-"])

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"adm:uinv:{tuid}:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp} ({len(pets)})", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"adm:uinv:{tuid}:{page + 1}"))

    await send_rich_screen(target, [
        blk_paragraph(rt_bold(f"🐾 Питомцы игрока {tuid} ({len(pets)} шт., включая Банк)")),
        blk_table(t_rows, headers=["Питомец", "Тир"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("🔙 К игроку", f"adm:u:{tuid}", style="primary")]),
    ])


async def render_adm_user_pets_menu(target: Union[Message, CallbackQuery], tuid: int) -> None:
    blocks = [
        blk_paragraph(rt_bold(f"Выдача питомца игроку {tuid}")),
        blk_paragraph(rt_italic("Быстрая выдача Хьюгов, Exclusive Shop и Dark Matter, либо свой pet_id:")),
        blk_buttons([
            btn_cb("🐱 Huge Cat", f"adm:upet:{tuid}:huge_cat:normal", style="danger"),
            btn_cb("🤖 Huge Cyber", f"adm:upet:{tuid}:huge_cyber_cat:normal", style="danger"),
            btn_cb("🦄 Huge Pegasus", f"adm:upet:{tuid}:huge_pegasus:normal", style="danger"),
        ]),
        blk_buttons([
            btn_cb("👩‍🚀 Astro Cat", f"adm:upet:{tuid}:ex_astro_cat:normal", style="primary"),
            btn_cb("🛸 Nebula Drg", f"adm:upet:{tuid}:ex_nebula_dragon:normal", style="primary"),
            btn_cb("🔥 Wyvern", f"adm:upet:{tuid}:ex_wyvern:normal", style="primary"),
        ]),
        blk_buttons([
            btn_cb("🟣 DM M-6 Proto", f"adm:upet:{tuid}:m6_prototype:dark_matter", style="danger"),
            btn_cb("🟣 DM Blimp Drg", f"adm:upet:{tuid}:blimp_dragon:dark_matter", style="danger"),
        ]),
        blk_buttons([
            btn_cb("✏️ Выдать любой pet_id", f"adm:upet_fsm:{tuid}", style="success"),
            btn_cb("Назад", f"adm:u:{tuid}"),
        ]),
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
        blk_buttons([btn_cb(f"Выдать все {len(GAMEPASSES)}", f"adm:ugpall:{tuid}", style="danger"), btn_cb("Назад", f"adm:u:{tuid}")]),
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


# ==============================================================================
# ОБРАБОТЧИКИ АДМИН-ПАНЕЛИ И ADMIN ABUSE
# ==============================================================================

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
async def cb_adm_abuse_compat(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_abuse(cb, "boosts")
    await cb.answer()


@router.callback_query(F.data.startswith("adm:ab:"))
async def cb_adm_ab_tab(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_abuse(cb, cb.data.split(":")[2])
    await cb.answer()


@router.callback_query(F.data == "adm:eco")
async def cb_adm_eco(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_economy(cb)
    await cb.answer()


@router.callback_query(F.data.startswith("adm:plzmod:"))
async def cb_adm_plzmod(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_plaza_mod(cb, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("adm:plzdel:"))
async def cb_adm_plzdel(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, lid_s, p_s = cb.data.split(":")
    ok, msg = await db.admin_force_cancel_plaza_lot(int(lid_s))
    if ok:
        await db.log_admin(cb.from_user.id, f"Снял лот Плазы #{lid_s}")
    await cb.answer(msg, show_alert=True)
    await render_adm_plaza_mod(cb, int(p_s))


@router.callback_query(F.data.startswith("adm:adur:"))
async def cb_adm_adur(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.set_setting("abuse_dur_min", cb.data.split(":")[2])
    await render_adm_abuse(cb, "boosts")
    await cb.answer()


@router.callback_query(F.data.startswith("adm:sb:"))
async def cb_adm_sb(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, kind, val = cb.data.split(":")
    dur = max(5, db.cfg_int("abuse_dur_min"))
    until = int(time.time()) + dur * 60

    if kind == "clear":
        for k in (
            "srv_luck_until", "srv_coins_until", "srv_gems_until",
            "srv_dmg_until", "srv_lbag_until", "srv_magic_until",
            "srv_eggdisc_until", "srv_nocd_until",
        ):
            await db.set_setting(k, 0)
        await db.log_admin(cb.from_user.id, "Сбросил все серверные бусты и режимы")
    elif kind == "mega":
        await db.set_setting("srv_luck_mult", "5"); await db.set_setting("srv_luck_until", until)
        await db.set_setting("srv_coins_mult", "3"); await db.set_setting("srv_coins_until", until)
        await db.set_setting("srv_gems_mult", "3"); await db.set_setting("srv_gems_until", until)
        await db.set_setting("srv_dmg_mult", "3"); await db.set_setting("srv_dmg_until", until)
        await db.set_setting("srv_lbag_mult", "3"); await db.set_setting("srv_lbag_until", until)
        await db.set_setting("srv_magic_until", until)
        await db.set_setting("srv_eggdisc_until", until)
        await db.set_setting("srv_nocd_until", until)
        await db.log_admin(cb.from_user.id, f"Запустил МЕГА-КОМБО ВСЁ на {dur}м")
    elif kind in ("magic", "eggdisc", "nocd"):
        await db.set_setting(f"srv_{kind}_until", until)
        await db.log_admin(cb.from_user.id, f"Включил режим {kind} на {dur}м")
    else:
        await db.set_setting(f"srv_{kind}_mult", val)
        await db.set_setting(f"srv_{kind}_until", until)
        await db.log_admin(cb.from_user.id, f"Буст {kind} x{val} на {dur}м")

    await cb.answer(f"Обновлено ({dur}м)")
    await render_adm_abuse(cb, "boosts")


# -------------------- ОБРАБОТЧИКИ КОНСТРУКТОРА ИВЕНТОВ ХУГА --------------------

@router.callback_query(F.data.startswith("adm:evh:"))
async def cb_adm_evh(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.set_setting("ev_huge_id", cb.data.split(":")[2])
    await render_adm_huge_event(cb)
    await cb.answer("Huge выбран")


@router.callback_query(F.data.startswith("adm:eveggpick:"))
async def cb_adm_eveggpick(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_egg_picker(cb, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("adm:evegg:"))
async def cb_adm_evegg(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.set_setting("ev_huge_egg", cb.data.split(":")[2])
    await render_adm_huge_event(cb)
    await cb.answer("Яйцо выбрано")


@router.callback_query(F.data.startswith("adm:evch:"))
async def cb_adm_evch(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.set_setting("ev_huge_chance", cb.data.split(":")[2])
    await render_adm_huge_event(cb)
    await cb.answer(f"Шанс: {cb.data.split(':')[2]}%")


@router.callback_query(F.data == "adm:evch_fsm")
async def cb_adm_evch_fsm(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await state.set_state(AdminFSM.ev_huge_chance)
    await cb.message.answer("Введите свой шанс выпадения Huge в % (например: <code>0.02</code>, <code>0.25</code> или <code>2.5</code>):", parse_mode="HTML")
    await cb.answer()


@router.message(AdminFSM.ev_huge_chance)
async def fsm_adm_evch(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    try:
        v = float((m.text or "").replace(",", ".").replace("%", "").strip())
        if v <= 0 or v > 50:
            raise ValueError
    except ValueError:
        await m.answer("Нужно число от 0.001 до 50.")
        return
    await db.set_setting("ev_huge_chance", str(v))
    await render_adm_huge_event(m)


@router.callback_query(F.data.startswith("adm:evstk:"))
async def cb_adm_evstk(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    val = cb.data.split(":")[2]
    await db.set_setting("ev_huge_total", val)
    await db.set_setting("ev_huge_left", val)
    await render_adm_huge_event(cb)
    await cb.answer(f"Тираж: {'Безлимит' if val == '0' else val + ' шт.'}")


@router.callback_query(F.data.startswith("adm:evgo:"))
async def cb_adm_evgo(cb: CallbackQuery, bot: Bot) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    mins = max(5, int(cb.data.split(":")[2]))
    until = int(time.time()) + mins * 60
    tot = db.cfg_int("ev_huge_total")
    await db.set_setting("ev_huge_left", tot)
    await db.set_setting("ev_huge_until", until)
    await db.set_setting("ev_huge_active", 1)

    ev = get_active_huge_event()
    if ev:
        stk_s = f" (тираж {ev['total']} шт.)" if ev["total"] > 0 else ""
        await db.log_admin(cb.from_user.id, f"Запустил Ивент Huge: {ev['huge_name']} {ev['chance']:g}% в {ev['egg_name']} на {mins}м")
        for puid in get_online_uids():
            try:
                await bot.send_message(
                    puid,
                    f"🚨👑 <b>ИВЕНТ НА HUGE ЗАПУЩЕН ({fmt_left(mins * 60)})!</b>\n"
                    f"В <b>{ev['egg_name']}</b> теперь спавнится <b>{ev['huge_ico']} {ev['huge_name']}</b>{stk_s}!\n"
                    f"Успей вылупить в /eggs!",
                    parse_mode="HTML",
                )
            except Exception:
                pass
    await cb.answer(f"🥚 Ивент на Huge запущен на {fmt_left(mins * 60)}!", show_alert=True)
    await render_adm_huge_event(cb)


@router.callback_query(F.data == "adm:evstop")
async def cb_adm_evstop(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.set_setting("ev_huge_active", 0)
    await db.set_setting("ev_huge_until", 0)
    await db.log_admin(cb.from_user.id, "Остановил Ивент на Huge")
    await cb.answer("⏹ Ивент остановлен.")
    await render_adm_huge_event(cb)


# -------------------- ОБРАБОТЧИКИ РАЗДАЧ, БОССОВ И ТОРГОВЦА --------------------

@router.callback_query(F.data.startswith("adm:dscope:"))
async def cb_adm_dscope(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.set_setting("ab_drop_scope", cb.data.split(":")[2])
    await render_adm_abuse(cb, "drops")
    await cb.answer()


async def _get_drop_targets(viewer_uid: int) -> List[int]:
    if (db.cfg_str("ab_drop_scope") or "online") == "all":
        return await db.get_all_active_uids()
    uids = get_online_uids()
    if viewer_uid not in uids:
        uids.append(viewer_uid)
    return uids


@router.callback_query(F.data.startswith("adm:odrop:"))
async def cb_adm_odrop(cb: CallbackQuery, bot: Bot) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, kind, val_s = cb.data.split(":")
    val = int(val_s)
    uids = await _get_drop_targets(cb.from_user.id)
    if not uids:
        await cb.answer("Нет получателей.", show_alert=True)
        return

    if kind in ("huge1", "huge3"):
        winners_n = min(len(uids), 3 if kind == "huge3" else 1)
        chosen = random.sample(uids, winners_n)
        names = []
        for luid in chosen:
            hid = random.choice(EVENT_HUGE_IDS)
            _, sn = await db.add_pet(luid, hid, "normal")
            lu = await db.get_user(luid)
            nm = (lu or {}).get("full_name", str(luid))
            names.append(f"{nm} ({PETS[hid]['name']} #{sn:04d})")
            try:
                await bot.send_message(luid, f"🎉👑 <b>Вы выиграли {PETS[hid]['name']} #{sn:04d}</b> в раздаче!", parse_mode="HTML")
            except Exception:
                pass
        await db.log_admin(cb.from_user.id, f"Розыгрыш Huge ({winners_n}): {', '.join(names)[:160]}")
        await cb.answer(f"Победители: {', '.join(names)}"[:195], show_alert=True)
        await render_adm_abuse(cb, "drops")
        return

    for puid in uids:
        if kind == "gems":
            await db.add_currency(puid, diamonds=val)
            txt = f"+{fmt_num(val)} 💎"
        elif kind == "coins":
            await db.add_currency(puid, coins=val)
            txt = f"+{fmt_num(val)} 💰"
        elif kind == "fcoins":
            await db.add_currency(puid, fantasy_coins=val)
            txt = f"+{fmt_num(val)} 🌟"
        elif kind == "tcoins":
            await db.add_currency(puid, tech_coins=val)
            txt = f"+{fmt_num(val)} ⚙️"
        elif kind == "allboosts":
            for bk in BOOSTS_META:
                await db.add_boost(puid, bk, val)
            txt = f"+{val} каждого буста"
        else:
            for _ in range(val):
                await db.add_boost(puid, random.choice(list(BOOSTS_META.keys())), 1)
            txt = f"+{val} бустов"
        try:
            await bot.send_message(puid, f"⚡🌧 <b>Раздача от Администрации:</b> {txt}", parse_mode="HTML")
        except Exception:
            pass
    await db.log_admin(cb.from_user.id, f"Раздача ({len(uids)} чел.): {kind} x{val}")
    await cb.answer(f"Выдано {len(uids)} игрокам!", show_alert=True)
    await render_adm_abuse(cb, "drops")


@router.callback_query(F.data == "adm:odrop_custom")
async def cb_adm_odrop_custom(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await state.set_state(AdminFSM.mass_custom_drop)
    await cb.message.answer(
        "Введите раздачу: <code>ВАЛЮТА СУММА</code>\n"
        "Валюты: <code>coins</code>, <code>fcoins</code>, <code>tcoins</code>, <code>gems</code>\n"
        "Пример: <code>gems 75000</code>",
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(AdminFSM.mass_custom_drop)
async def fsm_adm_odrop_custom(m: Message, bot: Bot, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    parts = (m.text or "").split()
    try:
        cur = parts[0].lower()
        val = int(parts[1])
        if val <= 0:
            raise ValueError
    except Exception:
        await m.answer("Формат: <code>gems 75000</code>", parse_mode="HTML")
        return
    uids = await _get_drop_targets(m.from_user.id)
    for puid in uids:
        if cur == "coins":
            await db.add_currency(puid, coins=val); lbl = f"+{fmt_num(val)} 💰"
        elif cur in ("fcoins", "fantasy"):
            await db.add_currency(puid, fantasy_coins=val); lbl = f"+{fmt_num(val)} 🌟"
        elif cur in ("tcoins", "tech"):
            await db.add_currency(puid, tech_coins=val); lbl = f"+{fmt_num(val)} ⚙️"
        else:
            await db.add_currency(puid, diamonds=val); lbl = f"+{fmt_num(val)} 💎"
        try:
            await bot.send_message(puid, f"⚡🌧 <b>Раздача от Администрации:</b> {lbl}", parse_mode="HTML")
        except Exception:
            pass
    await db.log_admin(m.from_user.id, f"Кастомная раздача ({len(uids)}): {cur} {val}")
    await m.answer(f"✅ Выдано {len(uids)} игрокам!")
    await render_adm_abuse(m, "drops")


@router.callback_query(F.data == "adm:dm_finish_all")
async def cb_adm_dm_finish_all(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    cnt = await db.finish_all_dm_jobs()
    await db.log_admin(cb.from_user.id, f"Завершил все DM очереди ({cnt} слотов)")
    await cb.answer(f"🟣 Мгновенно завершено DM-слотов: {cnt}!", show_alert=True)
    await render_adm_abuse(cb, "drops")


@router.callback_query(F.data == "adm:boss_cd_all")
async def cb_adm_boss_cd_all(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    cnt = await db.reset_all_boss_cds()
    await db.log_admin(cb.from_user.id, f"Сбросил КД всех босс-сундуков ({cnt} игроков)")
    await cb.answer(f"🔄 Сброшены КД боссов у {cnt} игроков!", show_alert=True)
    await render_adm_abuse(cb, "drops")


@router.callback_query(F.data == "adm:flash_promo")
async def cb_adm_flash_promo(cb: CallbackQuery, bot: Bot) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    code = "ABUSE" + "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
    await db.create_promo(code, "diamonds", 15_000, 10)
    await db.log_admin(cb.from_user.id, f"Создал флеш-промокод {code} (15K💎, 10 исп.)")
    for puid in get_online_uids():
        try:
            await bot.send_message(
                puid,
                f"⚡🎟 <b>ФЛЕШ-ПРОМОКОД (только 10 активаций!):</b>\n<code>/promo {code}</code> — награда <b>+15 000 💎</b>!",
                parse_mode="HTML",
            )
        except Exception:
            pass
    await cb.answer(f"🎟 Создан и разослан онлайну: {code} (15K💎 / 10 шт.)", show_alert=True)
    await render_adm_abuse(cb, "drops")


@router.callback_query(F.data == "adm:mrc_spawn")
async def cb_adm_mrc_spawn(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.get_or_spawn_merchant(force=True)
    await db.log_admin(cb.from_user.id, "Призвал Traveling Merchant на 10 мин")
    await cb.answer("🕵️‍♂️ Торговец призван на 10 минут!", show_alert=True)
    await render_adm_abuse(cb, "world")


@router.callback_query(F.data == "adm:mrc_vip")
async def cb_adm_mrc_vip(cb: CallbackQuery, bot: Bot) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.spawn_vip_merchant(50)
    await db.log_admin(cb.from_user.id, "Призвал VIP-Торговца (-50%) на 15 мин")
    for puid in get_online_uids():
        try:
            await bot.send_message(puid, "💎🕵️‍♂️ <b>Прибыл VIP Traveling Merchant со скидкой -50% на 15 мин!</b> Откройте /merchant!", parse_mode="HTML")
        except Exception:
            pass
    await cb.answer("💎 VIP-Торговец (-50%) призван на 15 мин!", show_alert=True)
    await render_adm_abuse(cb, "world")


@router.callback_query(F.data == "adm:mrc_stop")
async def cb_adm_mrc_stop(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.close_merchant()
    await cb.answer("Торговец убран.")
    await render_adm_abuse(cb, "world")


@router.callback_query(F.data.startswith("adm:sboss:"))
async def cb_adm_sboss(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    preset = cb.data.split(":")[2]
    dur = max(15, db.cfg_int("abuse_dur_min"))
    if preset == "giga":
        nm, hp, rg = "Giga Dark Matter Overlord", 25_000_000_000_000, 40_000
    elif preset == "tech":
        nm, hp, rg = "Cyber Steampunk Titan", 3_000_000_000_000, 24_000
    elif preset == "heaven":
        nm, hp, rg = "Heaven Seraph Chest", 120_000_000_000, 16_000
    else:
        nm, hp, rg = "Giant Diamond Chest", 50_000_000, 5_000
    bid = await db.spawn_server_boss(nm, hp, rg, "huge_cat", dur)
    await db.log_admin(cb.from_user.id, f"Заспавнил Босса #{bid}: {nm}")
    await cb.answer(f"Босс {nm} на {dur}м", show_alert=True)
    await render_adm_abuse(cb, "world")


@router.callback_query(F.data == "adm:sboss_custom")
async def cb_adm_sboss_custom(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await state.set_state(AdminFSM.custom_boss)
    await cb.message.answer(
        "Введите параметры Босса через <code>|</code>:\n"
        "<code>Имя | HP | Гемы | HugeID</code>\n"
        "Пример: <code>Admin Cyber Chest | 500000000000 | 30000 | huge_cyber_cat</code>",
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(AdminFSM.custom_boss)
async def fsm_adm_sboss_custom(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    parts = [x.strip() for x in (m.text or "").split("|")]
    try:
        nm = parts[0][:40]
        hp = int(parts[1].replace(" ", ""))
        rg = int(parts[2].replace(" ", ""))
        hid = parts[3] if len(parts) > 3 and parts[3] in PETS else "huge_cat"
        if hp <= 0 or rg < 0:
            raise ValueError
    except Exception:
        await m.answer("Формат: <code>Имя | HP | Гемы | HugeID</code>", parse_mode="HTML")
        return
    dur = max(15, db.cfg_int("abuse_dur_min"))
    bid = await db.spawn_server_boss(nm, hp, rg, hid, dur)
    await db.log_admin(m.from_user.id, f"Кастомный Босс #{bid}: {nm} ({fmt_num(hp)} HP)")
    await m.answer(f"👹 Заспавнен {nm} ({fmt_num(hp)} HP, {fmt_num(rg)}💎, {PETS[hid]['name']})!")
    await render_adm_abuse(m, "world")


@router.callback_query(F.data == "adm:sboss_kill")
async def cb_adm_sboss_kill(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    ok = await db.kill_active_server_boss()
    await cb.answer("Босс убран." if ok else "Активного босса нет.")
    await render_adm_abuse(cb, "world")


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


# -------------------- ИГРОКИ, ЛОГИ, ИНВЕНТАРЬ И ПРОМО --------------------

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


@router.callback_query(F.data.startswith("adm:uinv:"))
async def cb_adm_uinv(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, uid_s, p_s = cb.data.split(":")
    await render_adm_user_inv(cb, int(uid_s), int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("adm:updel:"))
async def cb_adm_updel(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, uid_s, iid_s, p_s = cb.data.split(":")
    tuid = int(uid_s)
    ok = await db.admin_force_delete_pet(tuid, int(iid_s))
    if ok:
        await sync_team_power_cache(tuid)
        await db.log_admin(cb.from_user.id, f"Удалил пета #{iid_s} у игрока {tuid}")
    await cb.answer("Удалён" if ok else "Не найден")
    await render_adm_user_inv(cb, tuid, int(p_s))


@router.callback_query(F.data.startswith("adm:udm:"))
async def cb_adm_udm(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    tuid = int(cb.data.split(":")[2])
    cnt = await db.finish_user_dm_jobs(tuid)
    await cb.answer(f"🟣 Завершено DM-слотов: {cnt}", show_alert=True)
    await render_adm_user_card(cb, tuid, cb.from_user.id)


@router.callback_query(F.data.startswith("adm:ucd:"))
async def cb_adm_ucd(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    tuid = int(cb.data.split(":")[2])
    await db.reset_user_cds(tuid)
    await cb.answer("🔄 КД боссов, ранга и VIP сброшены!", show_alert=True)
    await render_adm_user_card(cb, tuid, cb.from_user.id)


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
    elif cur == "tcoins":
        await db.add_currency(tuid, tech_coins=val)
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
        "Валюты: <code>coins</code>, <code>fcoins</code>, <code>tcoins</code>, <code>gems</code> (можно с минусом).",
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
        await m.answer("Формат: <code>tcoins 5000000</code>", parse_mode="HTML")
        return
    if cur == "coins":
        await db.add_currency(tuid, coins=val)
    elif cur in ("fcoins", "fantasy"):
        await db.add_currency(tuid, fantasy_coins=val)
    elif cur in ("tcoins", "tech"):
        await db.add_currency(tuid, tech_coins=val)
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


@router.callback_query(F.data.startswith("adm:upet_fsm:"))
async def cb_adm_upet_fsm(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    tuid = int(cb.data.split(":")[2])
    await state.set_state(AdminFSM.custom_pet)
    await state.update_data(tuid=tuid)
    await cb.message.answer(
        f"Для игрока <code>{tuid}</code> введите: <code>pet_id tier</code>\n"
        "Тиры: <code>normal</code>, <code>golden</code>, <code>rainbow</code>, <code>dark_matter</code>\n"
        "Пример: <code>blimp_dragon dark_matter</code> или <code>huge_cyber_cat normal</code>",
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(AdminFSM.custom_pet)
async def fsm_adm_upet(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    tuid = int((await state.get_data()).get("tuid", 0))
    await state.clear()
    parts = (m.text or "").split()
    pid = parts[0].strip() if parts else ""
    tier = parts[1].strip() if len(parts) > 1 else "normal"
    if pid not in PETS or tier not in TIERS:
        await m.answer("❌ Неверный pet_id или tier (normal / golden / rainbow / dark_matter).")
        return
    ench = EXCLUSIVE_SHOP[pid]["enchants"] if pid in EXCLUSIVE_SHOP else ""
    if PETS[pid]["rar"] == "mythical":
        ench = _roll_enchants_for_pet("mythical")
    _, sn = await db.add_pet(tuid, pid, tier, is_shiny=0, enchant=ench)
    await sync_team_power_cache(tuid)
    await db.log_admin(m.from_user.id, f"Выдал {tuid} пета {tier} {pid}")
    await m.answer(f"✅ Выдан {tier} {PETS[pid]['name']}{' #' + str(sn) if sn else ''}!")
    await render_adm_user_card(m, tuid, m.from_user.id)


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
    await cb.answer(f"Выдан {tier} {PETS[pid]['name']}{' #' + str(sn) if sn else ''}", show_alert=True)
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
    await db.log_admin(cb.from_user.id, f"Выдал все {len(GAMEPASSES)} GP игроку {tuid}")
    await cb.answer(f"Выданы все {len(GAMEPASSES)} геймпассов", show_alert=True)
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
        tech_unlocked=1,
    )
    await sync_team_power_cache(tuid)
    await db.log_admin(cb.from_user.id, f"Открыл все {len(all_bids)} биомов и 3 мира игроку {tuid}")
    await cb.answer(f"Открыты все {len(all_bids)} биомов, врата и Tech World!", show_alert=True)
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
        "Валюты: <code>coins</code>, <code>fantasy_coins</code>, <code>tech_coins</code>, <code>diamonds</code> (лимит 0 = безлимит).",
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
        if kind not in ("coins", "fantasy_coins", "tech_coins", "diamonds"):
            kind = "diamonds"
        val = int(parts[2])
        lim = int(parts[3]) if len(parts) > 3 else 0
    except Exception:
        await m.answer("Формат: <code>TECH2026 diamonds 7500 0</code>", parse_mode="HTML")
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
        "Введите запись для /updatelog в формате:\n<code>v1.3 | Заголовок | Текст изменений</code>",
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
        await m.answer("Формат: <code>v1.3 | Заголовок | Текст изменений</code>", parse_mode="HTML")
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


def _validate_and_replace_db_sync(src_tmp_path: str, dst_db_path: str) -> tuple:
    src_p = Path(src_tmp_path)
    dst_p = Path(dst_db_path)
    if not src_p.is_file() or src_p.stat().st_size < 1024:
        raise ValueError("Файл слишком маленький или не существует.")
    with src_p.open("rb") as fh:
        if fh.read(16) != b"SQLite format 3\x00":
            raise ValueError("Это не файл SQLite (отсутствует заголовок SQLite format 3).")

    chk_conn = sqlite3.connect(str(src_p))
    try:
        ic = chk_conn.execute("PRAGMA integrity_check").fetchone()
        if not ic or ic[0] != "ok":
            raise ValueError(f"База повреждена (integrity_check: {ic}).")
        tables = {r[0] for r in chk_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if not {"users", "user_pets", "settings"}.issubset(tables):
            raise ValueError("В файле отсутствуют таблицы PSX (users / user_pets / settings).")
        u_cnt = int(chk_conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] or 0)
        p_cnt = int(chk_conn.execute("SELECT COUNT(*) FROM user_pets").fetchone()[0] or 0)
    finally:
        chk_conn.close()

    dst_p.parent.mkdir(parents=True, exist_ok=True)
    if dst_p.is_file() and dst_p.stat().st_size >= 1024:
        try:
            with dst_p.open("rb") as fh:
                if fh.read(16) == b"SQLite format 3\x00":
                    shutil.copy2(str(dst_p), str(dst_p.with_name(f"{dst_p.stem}_before_upload.db")))
        except Exception:
            pass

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

    os.replace(str(staging_p), str(dst_p))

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
        "📤 <b>Отправьте файл базы данных (.db)</b> прямо сюда как документ.\n"
        "Бот проверит целостность и безопасно заменит БД (для отмены: <code>/cancel</code>).",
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
        await m.answer("Загрузка БД отменена.")
        return
    if not m.document or not (m.document.file_name or "").lower().endswith((".db", ".sqlite", ".sqlite3")):
        await m.answer("Пришлите файл-документ <code>.db</code> (или напишите <code>/cancel</code>).", parse_mode="HTML")
        return

    await state.clear()
    status_msg = await m.answer("⏳ Скачиваю и проверяю базу данных...")
    tmp_in = Path(tempfile.gettempdir()) / f"psx_tg_upload_{int(time.time())}.db"

    try:
        await bot.download(m.document, destination=str(tmp_in))
        await db.close()
        u_cnt, p_cnt = await asyncio.to_thread(_validate_and_replace_db_sync, str(tmp_in), config.DB_PATH)

        from handlers.trade import ACTIVE_TRADES
        ACTIVE_TRADES.clear()
        reset_runtime_caches()

        await db.init()
        await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
        await db.log_admin(m.from_user.id, f"Загрузил БД через Telegram ({u_cnt} игроков, {p_cnt} петов)")

        await status_msg.edit_text(
            f"✅ <b>База данных успешно загружена!</b>\n"
            f"👥 Игроков: <b>{u_cnt}</b> | 🐾 Питомцев: <b>{p_cnt}</b>\n"
            f"Таблицы и колонки v1.2 применены автоматически.",
            parse_mode="HTML",
        )
        await render_admin_home(m, m.from_user.id)
    except Exception as exc:
        await db.init()
        await status_msg.edit_text(f"❌ Не удалось загрузить БД: <code>{exc}</code>", parse_mode="HTML")
    finally:
        if tmp_in.exists():
            try:
                tmp_in.unlink()
            except Exception:
                pass


@router.callback_query(F.data == "adm:wipe_ask")
async def cb_adm_wipe_ask(cb: CallbackQuery) -> None:
    if cb.from_user.id != config.OWNER_ID:
        await cb.answer("Только для владельца.", show_alert=True)
        return
    await send_rich_screen(cb, [
        blk_paragraph(rt_bold("Подтверждение сброса БД")),
        blk_paragraph("Будут удалены все игроки, питомцы, балансы, Плаза, Банки, Dark Matter, рефералы и логи. История обновлений и промокоды сохранятся."),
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
