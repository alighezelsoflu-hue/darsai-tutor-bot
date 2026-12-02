from modules import metrics  # first: it notes when the process started

import asyncio
import hmac
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from telegram import BotCommand, Update
from telegram.error import TelegramError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

import config
from config import BOT_NAME, SECRET_PATH, TOKEN, WEBHOOK_SECRET_TOKEN, WEBHOOK_URL
from modules.alerts import (
    blip_text, connection_blips, init_sentry, is_connection_blip, register_alert_handlers, scrub_console_logs,
    start_alerts, stop_alerts,
)
from modules import broadcast
from modules.ai import ai_callback_handler, close_http_client, open_http_client, register_ai_handlers
from modules.db import close_pool
from modules.math.math import register_math_handlers
from modules.i18n import detect_language, t
from modules.migrations import migrate
from modules.privacy import drop_kept_usage
from modules.stats import register_stats_handlers
from modules.ui.announce import CAMPAIGN as TOPIC_NOTICES
from modules.ui.core import Screen
from modules.ui.home import home_view
from modules.ui.miniapp import bind as bind_miniapp, setup_menu_buttons
from modules.ui.router import register_fallback_handlers, register_ui_handlers
from modules.webapp import CompressPages, router as webapp_router

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
# httpx logs every request URL at INFO, and Telegram URLs contain the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("darsai")
# No secret (the bot token is in every Telegram API URL) may reach the console, which is Render's log.
scrub_console_logs()
# Before anything else can fail. Off while SENTRY_DSN is empty. Alerts to the admins start with the bot.
init_sentry()

if not TOKEN:
    raise RuntimeError("Missing TELEGRAM_BOT_TOKEN environment variable.")
if not WEBHOOK_URL:
    raise RuntimeError("Missing WEBHOOK_URL environment variable.")

WEBHOOK_PATH = SECRET_PATH.strip("/") if SECRET_PATH else "darsai-webhook"
FULL_WEBHOOK_URL = f"{WEBHOOK_URL.rstrip('/')}/{WEBHOOK_PATH}"
SECRET_HEADER = "X-Telegram-Bot-Api-Secret-Token"

# Handle updates concurrently so one slow AI answer does not hold up every other student.
telegram_app = Application.builder().token(TOKEN).concurrent_updates(True).build()


def help_text() -> str:
    return (
        f"{BOT_NAME} help 📚\n\n"
        "Tip: you don't need commands. Tap /start and use the buttons.\n\n"
        "Main commands:\n"
        "/start - open the main menu\n"
        "/math - open the math menu\n"
        "/mathhelp - math command guide\n"
        "/level high_school - set your level\n"
        "/lesson high_school quadratics - get a lesson\n"
        "/math_tutor high_school algebra explain equations\n"
        "/solve 2x + 5 = 17\n"
        "/practice high_school algebra\n"
        "/quiz university calculus\n"
        "/check answer - check last practice answer\n"
        "/plot y=x^2 range -5 5\n"
        "/progress - show progress\n"
        "/aihelp - AI tools\n"
        "/newchat - clear general AI chat memory\n"
        "/privacy - what the bot saves about you, and deleting it\n\n"
        "Tutor languages:\n"
        "/math_tutor fa high_school quadratics explain quadratic formula"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user or not update.effective_chat:
        return
    _, markup = await home_view(await Screen.load(update, context))
    await update.message.reply_text(help_text(), reply_markup=markup)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    if is_connection_blip(context.error):
        # A moment without Telegram, or its flood control: the library retries, or the next update works. One
        # WARNING line without a traceback, so no alert, and no "something went wrong" for the student (that
        # message would most likely fail too). Only NETWORK_ALERT_THRESHOLD of them within
        # NETWORK_ALERT_WINDOW_MINUTES are an ERROR, and so one alert.
        count, unreachable = connection_blips.note()
        minutes, what = config.NETWORK_ALERT_WINDOW_MINUTES, blip_text(context.error)
        logger.warning("Telegram connection blip: %s (%d in the last %d min)", what, count, minutes)
        if unreachable:
            logger.error("Telegram unreachable: %d connection errors in the last %d min (last: %s)", count, minutes, what)
        return
    logger.error("Error while handling an update", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        # The language from Telegram only: the database may be what failed.
        lang = detect_language(update.effective_user.language_code if update.effective_user else None)
        try:
            await update.effective_message.reply_text(t(lang, "error.generic"))
        except Exception:
            logger.warning("Could not send the error message to the user.")


async def setup_bot_commands() -> None:
    """Telegram's "/" menu shows /start, /help and /privacy. Every other command still works when typed.

    /privacy must be in the menu: Telegram's "Privacy Policy" in the bot's profile opens it only then.
    """
    for language_code in (None, "fa"):
        lang = language_code or "en"
        commands = [
            BotCommand("start", t(lang, "command.start")),
            BotCommand("help", t(lang, "command.help")),
            BotCommand("privacy", t(lang, "command.privacy")),
        ]
        await telegram_app.bot.set_my_commands(commands, language_code=language_code)


async def setup_bot_descriptions() -> None:
    """The description (an empty chat, before Start) and short description (profile, shared links).

    Only changed when the text differs, and a failure is only logged: it must not stop the bot.
    """
    bot = telegram_app.bot
    for language_code in (None, "fa"):  # None: everyone whose Telegram isn't in Persian
        lang = language_code or "en"
        description = t(lang, "bot.description", bot=BOT_NAME)
        short_description = t(lang, "bot.short_description", bot=BOT_NAME)
        try:
            if (await bot.get_my_description(language_code=language_code)).description != description:
                await bot.set_my_description(description, language_code=language_code)
            current = await bot.get_my_short_description(language_code=language_code)
            if current.short_description != short_description:
                await bot.set_my_short_description(short_description, language_code=language_code)
        except TelegramError as error:
            logger.warning("Could not set the bot's %s description: %s", lang, error)


def register_handlers() -> None:
    register_stats_handlers(telegram_app)  # includes the activity tracker, which runs before everything else
    register_ui_handlers(telegram_app)
    telegram_app.add_handler(CommandHandler("help", help_command))
    register_ai_handlers(telegram_app)
    register_math_handlers(telegram_app)
    register_alert_handlers(telegram_app)
    telegram_app.add_handler(CallbackQueryHandler(ai_callback_handler, pattern=r"^ai:"))
    register_fallback_handlers(telegram_app)  # last: answers buttons nothing above knows
    telegram_app.add_error_handler(error_handler)


register_handlers()
bind_miniapp(telegram_app)  # the bot the Mini App's hand-offs use (lifespan adds its event loop)


def init_databases() -> None:
    """Blocking. Bring the database schema up to date at startup (modules/migrations.py), then remove the
    past days' tutor-message counts that Delete my data kept for the daily limit (modules/privacy.py).
    """
    migrate()
    drop_kept_usage()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await asyncio.to_thread(init_databases)
    await open_http_client()  # one connection pool for every AI call
    await telegram_app.initialize()
    await start_alerts(telegram_app.bot)
    await telegram_app.start()
    await setup_bot_commands()
    await setup_bot_descriptions()
    bind_miniapp(telegram_app, asyncio.get_running_loop())
    await setup_menu_buttons(telegram_app.bot)  # 📚 Mini App: testers, or everyone with MINIAPP_FOR_EVERYONE
    await telegram_app.bot.set_webhook(
        url=FULL_WEBHOOK_URL,
        allowed_updates=Update.ALL_TYPES,
        secret_token=WEBHOOK_SECRET_TOKEN,
    )
    logger.info("%s webhook registered.", BOT_NAME)
    await broadcast.resume(telegram_app.bot, [TOPIC_NOTICES])  # an /announce an admin confirmed before a restart
    logger.info("Started in %.1f s: %s.", metrics.uptime_seconds(), metrics.describe())
    try:
        yield
    finally:
        await broadcast.stop()  # what was claimed and never tried goes back in the queue
        await stop_alerts()  # alerts still being sent
        await telegram_app.stop()
        await telegram_app.shutdown()
        await close_http_client()
        await asyncio.to_thread(close_pool)


api = FastAPI(title=f"{BOT_NAME} Telegram Tutor Bot", lifespan=lifespan)
api.include_router(webapp_router)  # the Mini App: /app and /api/... (modules/webapp.py)
api.add_middleware(CompressPages)  # gzip for the Mini App's files and API answers (not the fonts or the webhook)


@api.get("/")
async def root():
    return {
        "status": "ok",
        "bot": BOT_NAME,
        "product": "AI tutor MVP",
        "mvp_modules": ["ai", "math", "plot"],
        "future_modules": ["physics", "chemistry", "biology", "data_science"],
    }


@api.get("/health")
async def health():
    return {"status": "healthy", "bot": BOT_NAME}


@api.post(f"/{WEBHOOK_PATH}")
async def telegram_webhook(request: Request):
    received_secret = request.headers.get(SECRET_HEADER, "")
    if not hmac.compare_digest(received_secret.encode(), WEBHOOK_SECRET_TOKEN.encode()):
        raise HTTPException(status_code=403, detail="Forbidden")
    try:
        data = await request.json()
        update = Update.de_json(data, telegram_app.bot)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid update")
    if update is not None:
        # Queue it and answer Telegram right away; slow AI replies must not hold the request open.
        await telegram_app.update_queue.put(update)
    return {"ok": True}
