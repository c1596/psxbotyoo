"""🟣 Dark Matter Machine (/dm), 🏦 Bank (/bank), 🤝 Рефералка (/ref) и 🔥 Daily Streak (/daily)."""

from __future__ import annotations

import math
import time
from collections import Counter
from typing import Any, Dict, List, Union

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import config
from data_world import (
    BANK_TIERS,
    BOOSTS_META,
    DAILY_STREAK_REWARDS,
    DM_MACHINE_COSTS,
    DM_MACHINE_TIMES,
    PETS,
    REF_MILESTONES,
    fmt_left,
    fmt_num,
    fmt_pet_power_display,
)
from database import db
from engine import (
    calc_pet_power,
    calc_top4_stat_avg,
    claim_dark_matter_job,
    fmt_pet_name,
    get_player_bonuses,
    get_user_power_cap,
    has_gp,
    parse_json_list,
    start_dark_matter_job,
    sync_team_power_cache,
    touch_player,
)
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()


class BankFSM(StatesGroup):
    dep_gems = State()
    wdr_gems = State()


def _parse_amount(raw: str) -> int:
    s = (raw or "").replace(" ", "").replace(",", "").strip().lower()
    if s.endswith("m"):
        return int(float(s[:-1]) * 1_000_000)
    if s.endswith("k"):
        return int(float(s[:-1]) * 1_000)
    return int(s)


# ==============================================================================
# 1. 🟣 DARK MATTER MACHINE (/dm)
# ==============================================================================

async def render_dm_home(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    if "dark_tech" not in unlocked and not has_gp(u, "teleport"):
        await send_rich_screen(target, [
            blk_paragraph(rt_bold("🟣 Dark Matter Machine (Dark Tech)")),
            blk_paragraph("🔒 Откройте локацию 🟣 Dark Tech в 🤖 Tech World (или купите 📡 Teleport)."),
            blk_buttons([
                btn_cb("🤖 Tech World", "biomes:world:tech", style="primary"),
                btn_cb("🔙 К машинам", "mch:home"),
            ]),
        ])
        return

    jobs = await db.list_dm_jobs(uid)
    max_slots = config.DM_SLOTS_VIP if has_gp(u, "vip") else config.DM_SLOTS_BASE
    now = int(time.time())

    # Свободные Rainbow-петы игрока
    all_pets = await db.get_pets(uid)
    rb_free = [
        p for p in all_pets
        if p["tier"] == "rainbow"
        and int(p["equipped"]) == 0
        and int(p["is_locked"]) == 0
        and not p.get("plaza_lot_id")
        and int(p.get("in_bank") or 0) == 0
        and PETS.get(p["pet_id"], {}).get("rar") not in ("exclusive", "huge")
    ]
    rb_cnt = Counter(str(p["pet_id"]) for p in rb_free)

    q_rows = []
    q_btns: List[Dict[str, Any]] = []
    for j in jobs:
        jid = int(j["id"])
        pm = PETS.get(str(j["pet_id"]), {"name": str(j["pet_id"])})
        left = max(0, int(j["finish_at"]) - now)
        if left <= 0:
            q_rows.append([rt_bold(f"🟣 {pm['name']}"), "✅ ГОТОВ!"])
            q_btns.append(btn_cb(f"🎁 Забрать {pm['name'][:11]}", f"dm:claim:{jid}", style="success"))
        else:
            hrs = max(1, int(math.ceil(left / 3600.0)))
            sc = max(config.DM_SKIP_MIN_GEMS, hrs * config.DM_SKIP_GEMS_PER_HOUR)
            q_rows.append([rt_bold(f"🟣 {pm['name']}"), f"⏳ {fmt_left(left)}"])
            q_btns.append(btn_cb(f"⚡ {pm['name'][:9]} ({fmt_num(sc)}💎)", f"dm:skip:{jid}", style="primary"))
    if not q_rows:
        q_rows.append(["Очередь пуста", "Загрузите Rainbow пета ниже"])

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🟣 Dark Matter Machine ({len(jobs)}/{max_slots} слотов)")),
        blk_paragraph(f"Баланс: 💎 {fmt_num(u['diamonds'])} | Сила Dark Matter = x20 базы (энчанты перероллятся!)"),
        blk_table(q_rows, headers=["Слот очереди", "Статус"]),
    ]
    for i in range(0, len(q_btns), 2):
        blocks.append(blk_buttons(q_btns[i : i + 2]))

    # Доступные Rainbow для загрузки
    pick_rows = []
    pick_btns: List[Dict[str, Any]] = []
    for pid, cnt in rb_cnt.most_common(6):
        pm = PETS.get(pid, {"name": pid})
        best_n = min(6, cnt)
        pick_rows.append([rt_bold(f"🌈 {pm['name']}"), f"{cnt} шт.", f"от {fmt_left(DM_MACHINE_TIMES[best_n])}"])
        pick_btns.append(btn_cb(f"➕ {pm['name'][:11]} ({cnt})", f"dm:pick:{pid}", style="danger"))
    if pick_rows:
        blocks.append(blk_table(pick_rows, headers=["Свободные Rainbow", "Кол-во", "Мин. время"]))
        for i in range(0, len(pick_btns), 2):
            blocks.append(blk_buttons(pick_btns[i : i + 2]))
    else:
        blocks.append(blk_paragraph(rt_italic("Нет свободных 🌈 Rainbow петов (снимите с команды и 🔒 замка).")))

    blocks.append(blk_buttons([btn_cb("🔄 Обновить", "dm:home"), btn_cb("🔙 К машинам", "mch:home")]))
    await send_rich_screen(target, blocks)


async def render_dm_pick(target: Union[Message, CallbackQuery], uid: int, pet_id: str) -> None:
    all_pets = await db.get_pets(uid)
    cnt = sum(
        1 for p in all_pets
        if p["pet_id"] == pet_id and p["tier"] == "rainbow"
        and int(p["equipped"]) == 0 and int(p["is_locked"]) == 0
        and not p.get("plaza_lot_id") and int(p.get("in_bank") or 0) == 0
    )
    pm = PETS.get(pet_id)
    if not pm or cnt <= 0:
        await render_dm_home(target, uid)
        return

    t_rows = [
        [f"{n}x Rainbow", fmt_left(DM_MACHINE_TIMES[n]), f"{fmt_num(DM_MACHINE_COSTS[n])} 💎"]
        for n in range(1, min(6, cnt) + 1)
    ]
    btns = [
        btn_cb(f"{n}x ({fmt_left(DM_MACHINE_TIMES[n])})", f"dm:start:{pet_id}:{n}", style="success" if n == 6 else "primary")
        for n in range(1, min(6, cnt) + 1)
    ]
    blocks = [
        blk_paragraph(rt_bold(f"🟣 Загрузка Dark Matter | 🌈 {pm['name']} (есть: {cnt})")),
        blk_paragraph(rt_italic("100% шанс! Чем больше Rainbow копий загрузить, тем быстрее созреет Dark Matter.")),
        blk_table(t_rows, headers=["Копии", "Таймер", "Цена"]),
        blk_buttons(btns[:3]),
    ]
    if len(btns) > 3:
        blocks.append(blk_buttons(btns[3:]))
    blocks.append(blk_buttons([btn_cb("🔙 Назад", "dm:home")]))
    await send_rich_screen(target, blocks)


@router.message(Command("dm", "darkmatter"))
async def cmd_dm(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_dm_home(m, m.from_user.id)


@router.callback_query(F.data == "dm:home")
async def cb_dm_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_dm_home(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("dm:pick:"))
async def cb_dm_pick(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_dm_pick(cb, cb.from_user.id, cb.data.split(":")[2])
    await cb.answer()


@router.callback_query(F.data.startswith("dm:start:"))
async def cb_dm_start(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, pid, n_s = cb.data.split(":")
    ok, msg = await start_dark_matter_job(cb.from_user.id, pid, int(n_s))
    await cb.answer(msg, show_alert=True)
    await render_dm_home(cb, cb.from_user.id)


@router.callback_query(F.data.startswith("dm:skip:"))
async def cb_dm_skip(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    ok, msg = await db.skip_dm_job(cb.from_user.id, int(cb.data.split(":")[2]))
    await cb.answer(msg, show_alert=True)
    await render_dm_home(cb, cb.from_user.id)


@router.callback_query(F.data.startswith("dm:claim:"))
async def cb_dm_claim(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    ok, msg = await claim_dark_matter_job(cb.from_user.id, int(cb.data.split(":")[2]))
    await cb.answer(msg, show_alert=True)
    await render_dm_home(cb, cb.from_user.id)


# ==============================================================================
# 2. 🏦 BANK (/bank — хранилище петов и гемов, уровни Tier 1–8)
# ==============================================================================

async def render_bank_home(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    b = await db.get_bank(uid)
    tier = int(b["tier"])
    nxt = BANK_TIERS.get(tier + 1)

    if tier <= 0:
        c1 = BANK_TIERS[1]["cost"]
        await send_rich_screen(target, [
            blk_paragraph(rt_bold("🏦 Банк PSX (Хранилище)")),
            blk_paragraph(f"Надёжное хранилище для редких петов и 💎 Diamonds (баланс: {fmt_num(u['diamonds'])} 💎)."),
            blk_table([
                [rt_bold("Tier 1"), f"{BANK_TIERS[1]['pets']} петов | до {fmt_num(BANK_TIERS[1]['gems'])} 💎", f"{fmt_num(c1)} 💎"],
                [rt_bold("Tier 8 (MAX)"), f"{BANK_TIERS[8]['pets']} петов | до {fmt_num(BANK_TIERS[8]['gems'])} 💎", "Апгрейд"],
            ], headers=["Уровень", "Вместимость", "Цена"]),
            blk_buttons([
                btn_cb(f"🏦 Открыть Банк ({fmt_num(c1)}💎)", "bnk:upg", style="success" if int(u["diamonds"]) >= c1 else "primary"),
            ]),
            blk_buttons([btn_cb("К фарму", "farm:home"), btn_cb("Профиль", "gp:prof")]),
        ])
        return

    rows = [
        [rt_bold("Уровень Банка"), f"Tier {tier}/8"],
        [rt_bold("💎 Гемы в Банке"), f"{fmt_num(b['gems'])} / {fmt_num(b['max_gems'])} 💎"],
        [rt_bold("🐾 Петы в Банке"), f"{b['pet_cnt']} / {b['max_pets']} шт."],
        [rt_bold("💎 На руках"), fmt_num(u["diamonds"])],
    ]
    if nxt:
        rows.append([rt_bold(f"Апгрейд Tier {tier + 1}"), f"{nxt['pets']} петов / {fmt_num(nxt['gems'])}💎 ({fmt_num(nxt['cost'])}💎)"])

    blocks = [
        blk_paragraph(rt_bold(f"🏦 Банк — Tier {tier}")),
        blk_table(rows),
        blk_buttons([
            btn_cb("➕ Положить 💎", "bnk:depg", style="success"),
            btn_cb("➖ Снять 💎", "bnk:wdrg", style="primary"),
        ]),
        blk_buttons([
            btn_cb("📥 Положить пета", "bnk:depp:0", style="primary"),
            btn_cb(f"📤 Забрать пета ({b['pet_cnt']})", "bnk:wdrp:0", style="success" if b["pet_cnt"] > 0 else None),
        ]),
    ]
    if nxt:
        blocks.append(blk_buttons([
            btn_cb(f"⬆️ Улучшить до Tier {tier + 1} ({fmt_num(nxt['cost'])}💎)", "bnk:upg", style="danger" if int(u["diamonds"]) >= nxt["cost"] else None),
        ]))
    blocks.append(blk_buttons([btn_cb("К фарму", "farm:home"), btn_cb("Профиль", "gp:prof")]))
    await send_rich_screen(target, blocks)


async def render_bank_pet_picker(target: Union[Message, CallbackQuery], uid: int, mode: str, page: int = 0) -> None:
    u = await db.get_user(uid)
    cap = get_user_power_cap(u)
    if mode == "dep":
        all_p = await db.get_pets(uid)
        top4 = calc_top4_stat_avg(all_p, power_cap=cap)
        pool = [p for p in all_p if int(p["equipped"]) == 0 and not p.get("plaza_lot_id")]
        title = "📥 Положить пета в Банк"
        cb_act = "bnk:depdo"
        cb_pg = "bnk:depp"
    else:
        pool = await db.get_bank_pets(uid)
        top4 = calc_top4_stat_avg(await db.get_pets(uid), power_cap=cap)
        title = "📤 Забрать пета из Банка"
        cb_act = "bnk:wdrdo"
        cb_pg = "bnk:wdrp"

    pool.sort(key=lambda p: calc_pet_power(p, top4, power_cap=cap), reverse=True)
    per = 7
    tp = max(1, (len(pool) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = pool[page * per : (page + 1) * per]

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for p in chunk:
        pw = calc_pet_power(p, top4, power_cap=cap)
        t_rows.append([rt_bold(fmt_pet_name(p)), (fmt_pet_power_display(p["pet_id"], pw), "right")])
        pm = PETS.get(p["pet_id"], {"name": p["pet_id"]})
        buf.append(btn_cb(pm["name"][:12], f"{cb_act}:{p['id']}:{page}", style="primary"))
        if len(buf) == 3:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))
    if not t_rows:
        t_rows.append(["Пусто", "-"])

    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"{cb_pg}:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"{cb_pg}:{page + 1}"))

    await send_rich_screen(target, [
        blk_paragraph(rt_bold(title)),
        blk_table(t_rows, headers=["Питомец", "Сила"]),
        *btn_rows,
        blk_buttons(nav),
        blk_buttons([btn_cb("🔙 В Банк", "bnk:home")]),
    ])


@router.message(Command("bank"))
async def cmd_bank(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_bank_home(m, m.from_user.id)


@router.callback_query(F.data == "bnk:home")
async def cb_bnk_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_bank_home(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data == "bnk:upg")
async def cb_bnk_upg(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, msg = await db.upgrade_bank(cb.from_user.id)
    await cb.answer(msg, show_alert=True)
    await render_bank_home(cb, cb.from_user.id)


@router.callback_query(F.data == "bnk:depg")
async def cb_bnk_depg(cb: CallbackQuery, state: FSMContext) -> None:
    touch_player(cb.from_user.id)
    u = await db.get_user(cb.from_user.id)
    await state.set_state(BankFSM.dep_gems)
    await cb.message.answer(f"🏦 Сколько 💎 положить в Банк? (на руках: {fmt_num(u['diamonds'])}💎; можно писать 50k / 1m):")
    await cb.answer()


@router.message(BankFSM.dep_gems)
async def fsm_bnk_depg(m: Message, state: FSMContext) -> None:
    await state.clear()
    try:
        amt = _parse_amount(m.text or "")
    except ValueError:
        await m.answer("Введите целое число (например: 50000 или 1m).")
        return
    _, msg = await db.bank_deposit_gems(m.from_user.id, amt)
    await m.answer(msg)
    await render_bank_home(m, m.from_user.id)


@router.callback_query(F.data == "bnk:wdrg")
async def cb_bnk_wdrg(cb: CallbackQuery, state: FSMContext) -> None:
    touch_player(cb.from_user.id)
    b = await db.get_bank(cb.from_user.id)
    await state.set_state(BankFSM.wdr_gems)
    await cb.message.answer(f"🏦 Сколько 💎 снять из Банка? (в Банке: {fmt_num(b['gems'])}💎):")
    await cb.answer()


@router.message(BankFSM.wdr_gems)
async def fsm_bnk_wdrg(m: Message, state: FSMContext) -> None:
    await state.clear()
    try:
        amt = _parse_amount(m.text or "")
    except ValueError:
        await m.answer("Введите целое число.")
        return
    _, msg = await db.bank_withdraw_gems(m.from_user.id, amt)
    await m.answer(msg)
    await render_bank_home(m, m.from_user.id)


@router.callback_query(F.data.startswith("bnk:depp:"))
async def cb_bnk_depp(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_bank_pet_picker(cb, cb.from_user.id, "dep", int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("bnk:wdrp:"))
async def cb_bnk_wdrp(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_bank_pet_picker(cb, cb.from_user.id, "wdr", int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data.startswith("bnk:depdo:"))
async def cb_bnk_depdo(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, p_s = cb.data.split(":")
    ok, msg = await db.bank_deposit_pet(cb.from_user.id, int(iid_s))
    if ok:
        await sync_team_power_cache(cb.from_user.id)
    await cb.answer(msg, show_alert=not ok)
    await render_bank_pet_picker(cb, cb.from_user.id, "dep", int(p_s))


@router.callback_query(F.data.startswith("bnk:wdrdo:"))
async def cb_bnk_wdrdo(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, p_s = cb.data.split(":")
    uid = cb.from_user.id
    u = await db.get_user(uid)
    all_p = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt, all_p)
    ok, msg = await db.bank_withdraw_pet(uid, int(iid_s), inv_cap=bon["inv_cap"])
    await cb.answer(msg, show_alert=not ok)
    await render_bank_pet_picker(cb, uid, "wdr", int(p_s))


# ==============================================================================
# 3. 🤝 РЕФЕРАЛЬНАЯ СИСТЕМА + FRIENDS BOOST (/ref)
# ==============================================================================

async def render_ref_screen(target: Union[Message, CallbackQuery], uid: int, bot: Bot) -> None:
    s = await db.get_ref_summary(uid)
    me = await bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{uid}"

    t_rows = []
    cl_btns: List[Dict[str, Any]] = []
    for mkey, need, title, rew in REF_MILESTONES:
        if mkey in s["claimed"]:
            st = "✅ Забрано"
        elif s["active"] >= need:
            st = "🎁 Готово!"
            cl_btns.append(btn_cb(f"🎁 Забрать ({need} др.)", f"ref:cl:{mkey}", style="success"))
        else:
            st = f"{s['active']}/{need}"
        r_parts = []
        if rew.get("gems"):
            r_parts.append(f"+{fmt_num(rew['gems'])}💎")
        if rew.get("boost"):
            bk, bq = rew["boost"]
            r_parts.append(f"+{bq}{BOOSTS_META[bk]['ico']}")
        if rew.get("pet"):
            r_parts.append("🤝Ref Cat")
        if rew.get("equip_slots"):
            r_parts.append("+1🐾 слот")
        t_rows.append([rt_bold(title), st, " ".join(r_parts)])

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold("🤝 Рефералы и Friends Boost")),
        blk_paragraph(f"Приглашено: {s['total']} | Активных (открыли 🌲 Forest): {s['active']} | Friends Boost: +{s['boost_pct']}% монет!"),
        blk_paragraph(rt_italic("Друг получает +2 500💎, а вы +3 000💎 и +5% к монетам навсегда (до +50%), когда друг откроет Forest!")),
        blk_paragraph(rt_bold("Ваша ссылка: "), link),
        blk_table(t_rows, headers=["Веха", "Прогресс", "Награда"]),
    ]
    if cl_btns:
        blocks.append(blk_buttons(cl_btns[:2]))
        if len(cl_btns) > 2:
            blocks.append(blk_buttons(cl_btns[2:]))
    blocks.append(blk_buttons([btn_cb("К фарму", "farm:home"), btn_cb("Профиль", "gp:prof")]))
    await send_rich_screen(target, blocks)


@router.message(Command("ref", "invite"))
async def cmd_ref(m: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_ref_screen(m, m.from_user.id, bot)


@router.callback_query(F.data == "ref:home")
async def cb_ref_home(cb: CallbackQuery, bot: Bot) -> None:
    touch_player(cb.from_user.id)
    await render_ref_screen(cb, cb.from_user.id, bot)
    await cb.answer()


@router.callback_query(F.data.startswith("ref:cl:"))
async def cb_ref_cl(cb: CallbackQuery, bot: Bot) -> None:
    touch_player(cb.from_user.id)
    ok, msg = await db.claim_ref_milestone(cb.from_user.id, cb.data.split(":")[2])
    if ok:
        await sync_team_power_cache(cb.from_user.id)
    await cb.answer(msg, show_alert=True)
    await render_ref_screen(cb, cb.from_user.id, bot)


# ==============================================================================
# 4. 🔥 7-ДНЕВНЫЙ DAILY LOGIN STREAK (/daily)
# ==============================================================================

async def render_daily_streak_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    info = await db.get_daily_streak_info(uid)
    cur_d = int(info["day"])
    can_cl = bool(info["can_claim"])
    nxt_d = int(info["next_day"])

    t_rows = []
    for item in DAILY_STREAK_REWARDS:
        d = int(item["day"])
        if d <= cur_d and not (can_cl and nxt_d == 1):
            st = "✅"
        elif can_cl and d == nxt_d:
            st = "🎁 Доступно!"
        else:
            st = "🔒"
        t_rows.append([rt_bold(f"День {d}"), item["lbl"], st])

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🔥 Ежедневный вход (Серия: {cur_d}/7)")),
        blk_paragraph(rt_italic("Заходите каждый день подряд! На 7-й день выдаётся эксклюзивный 🔥 Streak Fox.")),
        blk_table(t_rows, headers=["День", "Награда", "Статус"]),
    ]
    if can_cl:
        blocks.append(blk_buttons([btn_cb(f"🎁 Забрать День {nxt_d}", "strk:cl", style="success")]))
    else:
        blocks.append(blk_buttons([btn_cb("✅ Награда за сегодня получена", "noop")]))
    blocks.append(blk_buttons([btn_cb("🎁 Free Gifts", "gft:home", style="primary"), btn_cb("К фарму", "farm:home")]))
    await send_rich_screen(target, blocks)


@router.message(Command("daily", "streak"))
async def cmd_daily(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_daily_streak_screen(m, m.from_user.id)


@router.callback_query(F.data == "strk:home")
async def cb_strk_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_daily_streak_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data == "strk:cl")
async def cb_strk_cl(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, msg = await db.claim_daily_streak(cb.from_user.id)
    await cb.answer(msg, show_alert=True)
    await render_daily_streak_screen(cb, cb.from_user.id)
