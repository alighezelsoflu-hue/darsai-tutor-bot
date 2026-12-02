"""/start, the home screen (the course picker) and the Settings screens.

Home: ▶️ Continue (or ▶️ Start for a student with nothing to continue), the course grid, 🎯 Konkur, then
📊 Progress, 💎 Premium and ⚙️ Settings. /start in a private chat asks new students the setup questions
first (ui/setup.py).
"""

import asyncio
from typing import List, Optional, Tuple

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.ext import ContextTypes

from config import BOT_NAME
from modules.ai import clear_history
from modules.i18n import LANGUAGE_NAMES, UI_LANGUAGES, local_digits
from modules.input_mode import clear_input_mode
from modules.math.curriculum import place_label
from modules.math.grades import CHOICES
from modules.math.shared import get_user_place, set_user_grade, set_user_level
from modules.math.topics import LEVEL_ORDER
from modules.miniapp import allowed
from modules.student import get_student, set_language

from . import grade, setup
from .core import Screen, menu_reply_keyboard
from .courses import continue_target, course_grid, hub_view
from .miniapp import app_url
from .practice import topic_name


# ------------------------------------------------------------
# Home
# ------------------------------------------------------------

def app_button(screen: Screen) -> Optional[InlineKeyboardButton]:
    """📚 Open DarsAI (opens the Mini App), for students it is open to (miniapp.allowed), in private chats."""
    url = app_url()
    if not screen.private or not url or not allowed(screen.user_id):
        return None
    return InlineKeyboardButton(screen.t("btn.open_darsai"), web_app=WebAppInfo(url=url))


def home_keyboard(screen: Screen, continuing: bool, topic: str) -> InlineKeyboardMarkup:
    s = screen
    label = s.t("btn.continue_named" if continuing else "btn.start_named", topic=topic_name(s, topic))
    app = app_button(s)
    return s.keyboard(
        ([[app]] if app else [])
        + [[s.button(label, "cont")]]
        + course_grid(s, "c")
        + [[s.button(s.t("btn.progress"), "prog"), s.button(s.t("btn.premium"), "prem"), s.button(s.t("btn.settings"), "set")]]
    )


async def home_view(screen: Screen, hint: bool = False) -> Tuple[str, InlineKeyboardMarkup]:
    """Home, or for a set-up student without a grade, the one-time grade question first (ui/grade.py)."""
    student = await asyncio.to_thread(get_student, screen.user_id)
    if grade.needed(screen, student):
        return grade.question_view(screen, grade.HOME)
    place = await asyncio.to_thread(get_user_place, screen.chat_id, screen.user_id, student)
    continuing, _, topic = await continue_target(screen)
    parts: List[str] = []
    if hint:
        parts.append(screen.t("home.hint"))
    if not screen.private:
        # In a group, say whose menu this is.
        parts.append(f"👤 {screen.user.first_name}")
    key = "home.text" if continuing else "home.text_new"
    parts.append(screen.t(key, bot=BOT_NAME, level=place_label(screen.lang, place)))
    return "\n\n".join(parts), home_keyboard(screen, continuing, topic)


async def home_route(screen: Screen, args: List[str]) -> None:
    # Leaving a tool: typed text no longer goes to the tutor, Solve or Plot.
    await asyncio.to_thread(clear_input_mode, screen.chat_id, screen.user_id)
    text, markup = await home_view(screen)
    await screen.show(text, markup)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    screen = await Screen.load(update, context)
    await asyncio.to_thread(clear_input_mode, screen.chat_id, screen.user_id)
    if screen.private:
        saved = await asyncio.to_thread(get_student, screen.user_id)
        if not saved["setup_done"]:
            app = app_button(screen)
            if app:
                # The app is open to them: the welcome (language, grade, first course) happens there.
                await setup.app_welcome(screen, app)
            else:
                await setup.ask_language(screen)
            return
        await setup.keyboard_brought(screen.user_id, saved["keyboard_version"])
        # A separate message, because one message can't carry both the bottom keyboard and inline buttons.
        await update.effective_message.reply_text(
            screen.t("welcome", bot=BOT_NAME), reply_markup=menu_reply_keyboard(screen.lang)
        )
    text, markup = await home_view(screen)
    await screen.send(text, markup)


async def grade_route(screen: Screen, args: List[str]) -> None:
    """gr:<choice>:<then>: the one-time grade question's answer, then the screen it stood in for."""
    choice = args[0] if args else ""
    if choice not in CHOICES:
        await screen.answer(screen.t("toast.expired"))
        return
    await asyncio.to_thread(set_user_grade, screen.user_id, choice)
    await screen.answer(screen.t("toast.saved"))
    if args[1:2] == [grade.MATH_HUB]:
        await screen.show(*await hub_view(screen, "math"))
    else:
        await screen.show(*await home_view(screen))


# ------------------------------------------------------------
# Settings
# ------------------------------------------------------------

async def show_settings(screen: Screen) -> None:
    place = await asyncio.to_thread(get_user_place, screen.chat_id, screen.user_id)
    s = screen
    text = s.t("settings.text", language=LANGUAGE_NAMES[s.lang], level=place_label(s.lang, place))
    markup = s.keyboard([
        [s.button(s.t("btn.language"), "set", "lang"), s.button(s.t("btn.level"), "set", "lvl")],
        [s.button(s.t("btn.clear_memory"), "set", "clr")],
        [s.button(s.t("btn.privacy"), "priv")],
        [s.button(s.t("btn.menu"), "home")],
    ])
    await s.show(text, markup)


async def show_language_picker(screen: Screen) -> None:
    s = screen
    buttons = [
        s.button(LANGUAGE_NAMES[code] + (" ✓" if code == s.lang else ""), "set", "lang", code)
        for code in UI_LANGUAGES
    ]
    await s.show(s.t("language.text"), s.keyboard([buttons, [s.button(s.t("btn.back_settings"), "set")]]))


async def show_level_picker(screen: Screen) -> None:
    """🎓 Grade: the nine grade choices (ui/grade.py)."""
    s = screen
    current = await asyncio.to_thread(get_user_place, s.chat_id, s.user_id)
    rows = grade.grade_rows(s, "set", "lvl", current=current)
    rows.append([s.button(s.t("btn.back_settings"), "set")])
    await s.show(s.t("level.text"), s.keyboard(rows))


async def change_language(screen: Screen, language: str) -> None:
    await asyncio.to_thread(set_language, screen.user_id, language)
    screen.lang = language
    await screen.answer(screen.t("toast.saved"))
    await show_settings(screen)
    if screen.private:
        # The bottom Menu button only changes when a message carries the new keyboard.
        await screen.context.bot.send_message(
            screen.chat_id,
            screen.t("language.changed", language=LANGUAGE_NAMES[language]),
            reply_markup=menu_reply_keyboard(language),
        )


async def clear_memory(screen: Screen) -> None:
    deleted = await asyncio.to_thread(clear_history, screen.chat_id, screen.user_id, (), True)
    if deleted:
        await screen.answer(screen.t("toast.cleared", count=local_digits(screen.lang, deleted)))
    else:
        await screen.answer(screen.t("toast.nothing_to_clear"))
    await show_settings(screen)


async def settings_route(screen: Screen, args: List[str]) -> None:
    """Routes: set | set:lang[:<code>] | set:lvl[:<grade choice>, or an old button's <level>] | set:clr[:y]"""
    action = args[0] if args else ""
    choice = args[1] if len(args) > 1 else ""
    if action == "lang":
        if choice in UI_LANGUAGES:
            await change_language(screen, choice)
        else:
            await show_language_picker(screen)
    elif action == "lvl":
        if choice in CHOICES or choice in LEVEL_ORDER:
            if choice in CHOICES:
                await asyncio.to_thread(set_user_grade, screen.user_id, choice)
            else:  # a button from before grades (e.g. the old math_level:<level>)
                await asyncio.to_thread(set_user_level, screen.chat_id, screen.user_id, choice)
            await screen.answer(screen.t("toast.saved"))
            await show_settings(screen)
        else:
            await show_level_picker(screen)
    elif action == "clr":
        if choice == "y":
            await clear_memory(screen)
        else:
            s = screen
            await s.show(s.t("clear.confirm"), s.keyboard([
                [s.button(s.t("btn.clear_yes"), "set", "clr", "y"), s.button(s.t("btn.cancel"), "set")],
            ]))
    else:
        await show_settings(screen)
