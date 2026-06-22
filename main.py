"""
MeTi v2 – Persian AI Friend for Telegram
Main Application Entry Point

Requires: Python 3.11+
"""

import sys

# ── Enforce Python 3.11+ at the very start ──
if sys.version_info < (3, 11):
    print(f"❌ MeTi requires Python 3.11 or higher.")
    print(f"   You are running: Python {sys.version}")
    print()
    print("   Solutions:")
    print("   1. Install Python 3.12: https://python.org/downloads/")
    print("   2. Use: python3.12 main.py")
    print("   3. Or:  ./run.sh  (auto-detects correct version)")
    sys.exit(1)

import asyncio
import logging
import re

logger = logging.getLogger("meti")

# Telegram token regex — same as aiogram's own validation
_TOKEN_RE = re.compile(r"^\d+:[A-Za-z0-9_-]+$")


async def on_startup(bot) -> None:
    from config import settings
    from database.session import init_db

    logger.info("🚀 MeTi v2 is starting up...")
    logger.info(f"   Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")

    await init_db()
    logger.info("✅ Database initialized")

    me = await bot.get_me()
    logger.info(f"✅ Bot: @{me.username} (ID: {me.id})")
    logger.info(f"✅ Thinker: {settings.THINKER_MODEL}")
    logger.info(f"✅ Responders: {settings.effective_responder_models[:3]}")
    logger.info(f"✅ API Keys: {len(settings.OPENROUTER_API_KEYS)}")
    logger.info(f"✅ Admins: {settings.ADMIN_IDS}")

    features = {
        "Memory": settings.FEATURE_MEMORY,
        "Tasks": settings.FEATURE_TASKS,
        "Friendship": settings.FEATURE_FRIENDSHIP,
        "Groups": settings.FEATURE_GROUP_ENGINE,
        "Presence": settings.FEATURE_PRESENCE,
        "Social Learning": settings.FEATURE_SOCIAL_LEARNING,
    }
    for name, enabled in features.items():
        logger.info(f"   {'✅' if enabled else '❌'} {name}")


async def on_shutdown(bot) -> None:
    logger.info("🔴 MeTi is shutting down...")
    await bot.session.close()


def _validate_token_early(token: str) -> None:
    """Validate bot token BEFORE passing to aiogram.Bot() to avoid cryptic errors."""
    if not token:
        print("❌ BOT_TOKEN is empty.")
        sys.exit(1)
    if not _TOKEN_RE.match(token):
        print(f"❌ BOT_TOKEN format invalid: '{token[:20]}...'")
        print(f"   Expected: 123456789:ABCDefgh_ijklMNOP-qrstuv")
        print(f"   Get a valid token from @BotFather on Telegram.")
        sys.exit(1)


async def main() -> None:
    # ── Setup Wizard ──
    from setup_wizard import needs_setup, run_wizard
    if needs_setup():
        success = run_wizard()
        if not success:
            sys.exit(1)

    # ── Load Configuration (validates BOT_TOKEN + API_KEY) ──
    from config import load_settings
    settings_obj = load_settings()

    # ── Logging ──
    from utils.logging_config import setup_logging
    setup_logging()

    # ── Extra token validation before Bot() ──
    _validate_token_early(settings_obj.BOT_TOKEN)

    # ── Create Bot ──
    from aiogram import Bot, Dispatcher
    from aiogram.client.default import DefaultBotProperties
    from aiogram.enums import ParseMode
    from aiogram.fsm.storage.memory import MemoryStorage

    try:
        bot = Bot(
            token=settings_obj.BOT_TOKEN,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
    except Exception as e:
        print(f"❌ Failed to create Telegram Bot: {e}")
        print(f"   Check your BOT_TOKEN in .env")
        sys.exit(1)

    # ── Dispatcher ──
    dp = Dispatcher(storage=MemoryStorage())
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    # ── Middlewares ──
    from bot.middlewares import UserMiddleware, RateLimitMiddleware, ForceJoinMiddleware
    dp.message.middleware(RateLimitMiddleware())
    dp.message.middleware(ForceJoinMiddleware(bot))
    dp.message.middleware(UserMiddleware())
    dp.callback_query.middleware(UserMiddleware())

    # ── Routers ──
    from bot.handlers import all_routers
    for router in all_routers:
        dp.include_router(router)
        logger.info(f"✅ Router: {router.name}")

    # ── Scheduler ──
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from core.scheduler import ReminderScheduler

    scheduler = AsyncIOScheduler(timezone=settings_obj.SCHEDULER_TIMEZONE)
    reminder_scheduler = ReminderScheduler(bot)
    scheduler.add_job(
        reminder_scheduler.check_and_send_reminders,
        "interval", minutes=1,
        id="reminder_check", name="Reminder check",
    )
    scheduler.start()
    logger.info("✅ Scheduler started")

    # ── Start ──
    logger.info("🟢 MeTi v2 is now running!")
    try:
        await dp.start_polling(
            bot,
            allowed_updates=["message", "callback_query", "chat_member"],
        )
    finally:
        scheduler.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
