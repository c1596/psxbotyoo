"""Точка входа PSX Bot v1.2 — Space & Steampunk (Tech World ч.1, Dark Matter, Банк, Рефералы, 3-5 мс SQLite)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware, Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    PreCheckoutQuery,
    TelegramObject,
)

import config
from data_world import PETS
from database import db
from engine import touch_player
from handlers import admin, eggs, gamepasses, inventory, machines, menu_farm, plaza_events, tech_bank_ref, trade
from rich_ui import close_http_session

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("psx.bot")


class AccessAndActivityMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        if isinstance(event, PreCheckoutQuery) or (isinstance(event, Message) and event.successful_payment):
            return await handler(event, data)

        tg_user = data.get("event_from_user") or getattr(event, "from_user", None)
        if tg_user and not tg_user.is_bot:
            uid = tg_user.id
            touch_player(uid)
            is_adm = await db.is_admin(uid)
            if not is_adm:
                u = await db.get_user(uid)
                if u and int(u.get("is_banned") or 0) == 1:
                    if isinstance(event, Message):
                        await event.answer("Ваш аккаунт заблокирован.")
                    elif isinstance(event, CallbackQuery):
                        await event.answer("Аккаунт заблокирован.", show_alert=True)
                    return None
                if db.cfg_int("maintenance") == 1:
                    if isinstance(event, Message):
                        await event.answer("Техработы. Попробуйте чуть позже.")
                    elif isinstance(event, CallbackQuery):
                        await event.answer("Техработы, попробуйте чуть позже.", show_alert=True)
                    return None
        return await handler(event, data)


async def _dm_notify_loop(bot: Bot) -> None:
    """Фоновый цикл раз в 45 сек: отправляет ЛС, когда созрел питомец в Dark Matter Machine."""
    while True:
        try:
            await asyncio.sleep(45)
            ready_rows = await db.pop_ready_dm_notifications()
            for row in ready_rows:
                uid = int(row["user_id"])
                pid = str(row["pet_id"])
                pname = PETS.get(pid, {"name": pid})["name"]
                kb = InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="🟣 Забрать в Dark Matter Machine", callback_data="dm:home"),
                ]])
                try:
                    await bot.send_message(
                        uid,
                        f"🔔🟣 <b>Dark Matter готов!</b>\n"
                        f"Ваш питомец <b>{pname}</b> (сила ×20) созрел в Dark Matter Machine.\n"
                        f"Откройте /dm или нажмите кнопку ниже, чтобы забрать его!",
                        reply_markup=kb,
                    )
                except Exception:
                    pass
        except asyncio.CancelledError:
            return
        except Exception as exc:
            logger.debug("DM notify loop error: %s", exc)


async def main() -> None:
    if not config.BOT_TOKEN or "ВСТАВЬ_СЮДА" in config.BOT_TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN.")

    await db.init()

    bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.update.outer_middleware(AccessAndActivityMiddleware())

    dp.include_router(menu_farm.router)
    dp.include_router(tech_bank_ref.router)
    dp.include_router(plaza_events.router)
    dp.include_router(eggs.router)
    dp.include_router(inventory.router)
    dp.include_router(machines.router)
    dp.include_router(gamepasses.router)
    dp.include_router(trade.router)
    dp.include_router(admin.router)

    @dp.callback_query(F.data == "noop")
    async def cb_noop(cb: CallbackQuery) -> None:
        await cb.answer()

    await bot.set_my_commands([
        BotCommand(command="start",        description="Главное меню PSX v1.2"),
        BotCommand(command="farm",         description="Фарм, Лутбэги и Боссы"),
        BotCommand(command="eggs",         description="Магазин яиц (Spawn / Fantasy / Tech)"),
        BotCommand(command="inv",          description="Инвентарь"),
        BotCommand(command="machines",     description="Машины (Golden / Rainbow / Fusing / DM)"),
        BotCommand(command="dm",           description="🟣 Dark Matter Machine (сила x20)"),
        BotCommand(command="bank",         description="🏦 Банк (хранилище петов и 💎)"),
        BotCommand(command="biomes",       description="3 мира и 20 биомов (до Steampunk)"),
        BotCommand(command="plaza",        description="Trading Plaza + RAP"),
        BotCommand(command="merchant",     description="Traveling Merchant"),
        BotCommand(command="gifts",        description="Free Gifts (6 подарков дня)"),
        BotCommand(command="daily",        description="🔥 Ежедневный вход (7 дней)"),
        BotCommand(command="ref",          description="🤝 Рефералы и Friends Boost"),
        BotCommand(command="top",          description="Топы и ранги"),
        BotCommand(command="shop",         description="13 Геймпассов и Exclusive Shop"),
        BotCommand(command="trade",        description="P2P обмен с игроками"),
        BotCommand(command="achievements", description="57 достижений по категориям"),
        BotCommand(command="quests",       description="Квесты и бусты"),
        BotCommand(command="updatelog",    description="История обновлений"),
        BotCommand(command="profile",      description="Профиль"),
    ])

    dm_task = asyncio.create_task(_dm_notify_loop(bot))
    me = await bot.get_me()
    logger.info("PSX Bot @%s (%s) запущен | Rich UI: %s", me.username, config.BOT_VERSION, config.USE_RICH_MESSAGES)

    try:
        await dp.start_polling(bot)
    finally:
        dm_task.cancel()
        try:
            await dm_task
        except asyncio.CancelledError:
            pass
        await db.close()
        await close_http_session()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
