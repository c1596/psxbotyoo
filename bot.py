"""Точка входа PSX Bot v1.1 (Spawn + полный Fantasy I-III, Trading Plaza + RAP, Торговец, Free Gifts)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware, Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, CallbackQuery, Message, PreCheckoutQuery, TelegramObject

import config
from database import db
from engine import touch_player
from handlers import admin, eggs, gamepasses, inventory, machines, menu_farm, plaza_events, trade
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


async def main() -> None:
    if not config.BOT_TOKEN or "ВСТАВЬ_СЮДА" in config.BOT_TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN.")

    await db.init()

    bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.update.outer_middleware(AccessAndActivityMiddleware())

    dp.include_router(menu_farm.router)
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
        BotCommand(command="start",        description="Главное меню"),
        BotCommand(command="farm",         description="Фарм и боссы"),
        BotCommand(command="eggs",         description="Магазин яиц"),
        BotCommand(command="inv",          description="Инвентарь"),
        BotCommand(command="machines",     description="Машины (Golden/Rainbow/Fusing)"),
        BotCommand(command="fuse",         description="Fusing Machine 2.0"),
        BotCommand(command="enchant",      description="Enchanting Circle"),
        BotCommand(command="biomes",       description="Миры и биомы (до Heaven Island)"),
        BotCommand(command="plaza",        description="Trading Plaza + RAP"),
        BotCommand(command="merchant",     description="Traveling Merchant"),
        BotCommand(command="gifts",        description="Free Gifts (6 подарков дня)"),
        BotCommand(command="top",          description="Топы и ранги"),
        BotCommand(command="shop",         description="Геймпассы и Exclusive Shop"),
        BotCommand(command="trade",        description="P2P обмен с игроками"),
        BotCommand(command="achievements", description="53 достижения по категориям"),
        BotCommand(command="quests",       description="Квесты и бусты"),
        BotCommand(command="updatelog",    description="История обновлений"),
        BotCommand(command="profile",      description="Профиль"),
    ])

    me = await bot.get_me()
    logger.info("PSX Bot @%s (%s) запущен | Rich UI: %s", me.username, config.BOT_VERSION, config.USE_RICH_MESSAGES)

    try:
        await dp.start_polling(bot)
    finally:
        await close_http_session()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
