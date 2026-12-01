"""📚 The Mini App in the chat. While MINIAPP_FOR_EVERYONE is off, it is for testers only: the admins
(ADMIN_USER_IDS) and MINIAPP_TESTER_IDS (miniapp.allowed). Everyone else keeps the default menu button and gets no
reply to /app.

- setup_menu_buttons(): at startup. For everyone: the bot's default menu button opens the app. For testers only:
  the default menu button is reset (in case it was on before), and each tester's chat gets a "📚 DarsAI" menu
  button (setChatMenuButton per chat). A tester who never started the bot is only logged.
- /app: sets the student's menu button too, and sends 📚 Open the app plus "❌ It didn't open", so an app that
  never loads is counted as well (route app:x).
- close_for(): someone who opens the app but may not use it (a tester taken out of MINIAPP_TESTER_IDS) gets the
  default menu button back.
- handoff(): until step 4, the app's tools (🧑‍🏫 Ask the tutor, 🧮 Solve, 📈 Plot) open in the student's private
  chat, through the same screens as the buttons (Screen.direct). ▶️ Continue and 📐 Math work in the app since
  step 3. bind() says which Application sends them and on which event loop it runs
  (run_local.py serves the app from another thread).

The page and its API are in modules/webapp.py and modules/app_views.py; the measurements in modules/miniapp.py.
"""

import asyncio
import logging
from types import SimpleNamespace
from typing import List, Optional

from telegram import InlineKeyboardButton, MenuButtonDefault, MenuButtonWebApp, Update, WebAppInfo
from telegram.constants import ChatType
from telegram.error import BadRequest, Forbidden, TelegramError
from telegram.ext import ContextTypes

import config
from modules.i18n import t
from modules.miniapp import allowed, record_failure
from modules.miniapp import testers as testers  # re-exported: the ui used to define it

from . import tools
from .core import Screen, student_language

logger = logging.getLogger(__name__)


def app_url() -> str:
    """The page's address, or "" when the Mini App is off (Telegram only opens HTTPS pages)."""
    url = config.MINIAPP_URL
    return url if url.startswith("https://") else ""


def menu_button(lang: str) -> MenuButtonWebApp:
    return MenuButtonWebApp(text=t(lang, "app.menu_button"), web_app=WebAppInfo(url=app_url()))


async def set_menu_button(bot, user_id: int, lang: str) -> bool:
    try:
        await bot.set_chat_menu_button(chat_id=user_id, menu_button=menu_button(lang))
        return True
    except TelegramError as error:
        # E.g. the tester hasn't started the bot yet: /app sets it later.
        logger.warning("Could not set the 📚 menu button for tester %s: %s", user_id, error)
        return False


async def setup_menu_buttons(bot) -> List[int]:
    """At startup: the 📚 menu button for everyone, or for every tester. Returns the testers it was set for."""
    if not app_url():
        if config.MINIAPP_URL:
            logger.warning("MINIAPP_URL must start with https:// (Telegram only opens HTTPS pages); the 📚 button is off.")
        return []
    try:
        # The bot's default menu button (chats without their own): the app for everyone, else Telegram's default.
        everyone = config.MINIAPP_FOR_EVERYONE
        await bot.set_chat_menu_button(menu_button=menu_button("en") if everyone else MenuButtonDefault())
        if everyone:
            logger.info("📚 Mini App at %s: menu button set for everyone (MINIAPP_FOR_EVERYONE).", app_url())
            return []
    except TelegramError as error:
        logger.warning("Could not set the bot's default menu button: %s", error)
    done = []
    for user_id in sorted(testers()):
        lang = await asyncio.to_thread(student_language, user_id, None)
        if await set_menu_button(bot, user_id, lang):
            done.append(user_id)
    logger.info("📚 Mini App at %s: menu button set for %d of %d tester(s).", app_url(), len(done), len(testers()))
    return done


async def app_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/app: testers only, in a private chat. Anyone else gets no reply (like the admin commands)."""
    message, user, chat = update.effective_message, update.effective_user, update.effective_chat
    if not message or not user or not chat:
        return
    if not allowed(user.id) or chat.type != ChatType.PRIVATE:
        logger.info("Ignored /app from user id %s in a %s chat (testers only, in a private chat).", user.id, chat.type)
        return
    screen = await Screen.load(update, context)
    if not app_url():
        await message.reply_text(screen.t("app.unavailable"))
        return
    await set_menu_button(context.bot, user.id, screen.lang)
    s = screen
    markup = s.keyboard([
        [InlineKeyboardButton(s.t("btn.app_open"), web_app=WebAppInfo(url=app_url()))],
        [s.button(s.t("btn.app_failed"), "app", "x")],
    ])
    await message.reply_text(s.t("app.command"), reply_markup=markup)


async def app_route(screen: Screen, args: List[str]) -> None:
    """app:x: "❌ It didn't open"."""
    if args[:1] == ["x"] and allowed(screen.user_id):
        await asyncio.to_thread(record_failure, screen.user_id)
        await screen.answer(screen.t("toast.app_failed"))
    else:
        await screen.answer(screen.t("toast.expired"))


# ------------------------------------------------------------
# From the app to the chat
# ------------------------------------------------------------

# What the app may open in the chat, and the screen each one shows there (topic: 📘 Learn's lesson, for the tutor).
HANDOFFS = {
    "tutor": lambda screen, topic: tools.tutor_route(screen, [topic] if topic else []),
    "solve": lambda screen, topic: tools.solve_route(screen, []),
    "plot": lambda screen, topic: tools.plot_route(screen, []),
}

_application = None
_loop: Optional[asyncio.AbstractEventLoop] = None


class HandoffFailed(Exception):
    """The chat couldn't get the screen. code: "chat" (the student hasn't started the bot, or blocked it),
    "telegram" (anything else), "unavailable" (no bot in this process)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def bind(application, loop: Optional[asyncio.AbstractEventLoop] = None) -> None:
    """The Application whose bot the app's requests use, and the event loop it runs on (None: the caller's)."""
    global _application, _loop
    _application, _loop = application, loop


def application():
    return _application


async def on_bot_loop(coroutine):
    """Run a coroutine that uses the bot on the bot's event loop (run_local.py serves the app from another thread)."""
    loop = _loop
    try:
        current = asyncio.get_running_loop()
    except RuntimeError:
        current = None
    if loop is None or loop is current or loop.is_closed():
        return await coroutine
    return await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(coroutine, loop))


async def handoff(user_id: int, action: str, lang: str, topic: str = "") -> None:
    """Show one of HANDOFFS in the student's private chat. Raises HandoffFailed."""
    if _application is None:
        raise HandoffFailed("unavailable")
    show = HANDOFFS[action]

    async def run():
        screen = Screen.direct(SimpleNamespace(bot=_application.bot, application=_application), user_id, lang)
        try:
            await show(screen, topic)
        except (Forbidden, BadRequest) as error:
            # Blocked, or never started: the bot can't write first ("Chat not found" when it never had an update).
            if isinstance(error, Forbidden) or "chat not found" in str(error).lower():
                logger.info("Could not hand %s over to the chat of user %s: %s", action, user_id, error)
                raise HandoffFailed("chat")
            logger.warning("Could not hand %s over to the chat of user %s: %s", action, user_id, error)
            raise HandoffFailed("telegram")
        except TelegramError as error:
            logger.warning("Could not hand %s over to the chat of user %s: %s", action, user_id, error)
            raise HandoffFailed("telegram")

    await on_bot_loop(run())


async def close_for(user_id: int) -> None:
    """Give the default menu button back to someone who may not use the app. A failure is only logged."""
    if _application is None:
        return

    async def run():
        try:
            await _application.bot.set_chat_menu_button(chat_id=user_id, menu_button=MenuButtonDefault())
            logger.info("Removed the 📚 menu button of user %s (not a Mini App tester).", user_id)
        except TelegramError as error:
            logger.warning("Could not remove the 📚 menu button of user %s: %s", user_id, error)

    await on_bot_loop(run())
