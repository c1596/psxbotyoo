"""Точка входа PSX Bot v2.0 — Spawn & Fantasy World I–II (aiogram 3 + Rich UI + ⭐ Stars)."""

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
from handlers import admin, eggs, gamepasses, inventory, machines, menu_farm, trade
from rich_ui import close_http_session

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("psx.bot")


class AccessAndActivityMiddleware(BaseMiddleware):
    """Учитывает онлайн, блокирует забаненных и проверяет режим 🛠 техработ."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        # Оплаты Stars (PreCheckoutQuery / successful_payment) пропускаем без блокировки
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
                        await event.answer("🚫 Ваш аккаунт заблокирован.")
                    elif isinstance(event, CallbackQuery):
                        await event.answer("🚫 Вы заблокированы.", show_alert=True)
                    return None
                if db.cfg_int("maintenance") == 1:
                    if isinstance(event, Message):
                        await event.answer("Техработы. Попробуйте чуть позже.")
                    elif isinstance(event, CallbackQuery):
                        await event.answer("🛠 Идут техработы, попробуйте чуть позже!", show_alert=True)
                    return None
        return await handler(event, data)


async def main() -> None:
    if not config.BOT_TOKEN or "ВСТАВЬ_СЮДА" in config.BOT_TOKEN:
        raise RuntimeError(
            "❌ Не задан BOT_TOKEN!\n"
            "Проверь файл `.env` (локально) или вкладку «Переменные» на bothost.ru."
        )

    await db.init()

    bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.update.outer_middleware(AccessAndActivityMiddleware())

    dp.include_router(menu_farm.router)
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
        BotCommand(command="start",      description="Главное меню"),
        BotCommand(command="farm",       description="Фарм и боссы"),
        BotCommand(command="eggs",       description="Яйца (Spawn, Fantasy, Golden, Limited)"),
        BotCommand(command="inv",        description="Инвентарь, фильтры и Equip Best"),
        BotCommand(command="machines",   description="Golden, Fusing, Rainbow, Upgrades"),
        BotCommand(command="enchant",    description="Зачарование питомцев"),
        BotCommand(command="biomes",     description="Миры и биомы"),
        BotCommand(command="top",        description="Топы и ранги"),
        BotCommand(command="gamepasses", description="Геймпассы"),
        BotCommand(command="trade",      description="Обмен с игроками"),
        BotCommand(command="quests",     description="Квесты и достижения"),
        BotCommand(command="profile",    description="Профиль"),
    ])

    me = await bot.get_me()
    logger.info(
        "🐾 PSX Bot @%s (%s — Spawn + Fantasy I–II) запущен! Rich UI: %s",
        me.username,
        config.BOT_VERSION,
        config.USE_RICH_MESSAGES,
    )

    try:
        await dp.start_polling(bot)
    finally:
        await close_http_session()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
