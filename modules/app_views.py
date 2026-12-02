"""What the Mini App's tabs show, and the changes they make (modules/webapp.py turns these into /api routes).

Everything the page shows comes from here as finished text in the student's language (local digits included),
except the page's own words (the app.* texts, sent with the page). One request when the app opens (me_payload)
gives all five tabs: 🏠 Today, 📚 Courses, 🎯 Konkur, 📊 Progress and 👤 Profile. Each change answers with the
same payload, so the page always shows what is saved.

The app shares everything with the chat: settings (student.py), progress (shared.py), the active practice
question (keyed (chat_id, user_id); the app's chat is the private one, chat_id = user_id), Premium picks and
🔔 Notify me. Nothing here stores anything new.

All functions are blocking. Call them with asyncio.to_thread.
"""

from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional

from config import BOT_NAME, FREE_DAILY_AI_LIMIT
from modules import notify, premium
from modules.activity import days_active, utc_today
from modules.courses import COURSES, COMING_SOON
from modules.i18n import LANGUAGE_NAMES, UI_LANGUAGES, detect_language, is_rtl, level_label, local_digits, t
from modules.math import curriculum
from modules.math.grades import CHOICES, choice_of
from modules.math.shared import (get_active_question, get_mastery, get_user_level, normalize_level, place_level, place_of,
                                 set_user_grade, set_user_level)
from modules.math.topics import LEVEL_ORDER, topics_for_level
from modules.student import finish_setup, get_student, set_language
from modules.ui.courses import continue_plan
from modules.ui.practice import current_question, topic_label, where_text
from modules.ui.privacy import policy_body

# Practice answers a day for 🏠 Today's goal.
DAILY_GOAL = 5
# How far back the 🔥 streak looks (a longer streak shows this many days).
STREAK_LOOKBACK_DAYS = 400
# The first day of the week (date.weekday(): Monday 0 … Sunday 6). Persian weeks start on Saturday.
WEEK_STARTS = {"fa": 5}
DEFAULT_WEEK_START = 0
# 🏠 Today's tools, in order (each opens #courses/math/<action> in the app).
TOOLS = (("tutor", "btn.tutor"), ("solve", "btn.solve"), ("plot", "btn.plot"))
# Where a 💎 Premium pick in the app was made: 👤 Profile, or the tutor's daily-limit message.
PICK_SOURCES = ("app", "limit")


class BadChange(ValueError):
    """A change the app may not make (an unknown setting, course or pick)."""


# ------------------------------------------------------------
# Who and which language
# ------------------------------------------------------------

def language_of(user_id: int, telegram_language: Optional[str], student: Optional[Dict] = None) -> str:
    """The language the student chose in the bot, else a guess from Telegram's language code."""
    saved = (student or get_student(user_id))["language"]
    return saved if saved in UI_LANGUAGES else detect_language(telegram_language)


def level_of(user_id: int, student: Dict) -> str:
    return normalize_level(student["level"]) if student["level"] else get_user_level(user_id, user_id, student)


def student_place(user_id: int, student: Dict) -> str:
    """The student's grade choice, or before they gave it, their level (what lists and first lines follow)."""
    return place_of(student, level_of(user_id, student))


# ------------------------------------------------------------
# 📊 Progress (also GET /api/me/progress, step 1's page)
# ------------------------------------------------------------

def progress_payload(user_id: int, telegram_language: Optional[str], lang: Optional[str] = None,
                     place: Optional[str] = None, mastery: Optional[Dict] = None) -> Dict:
    """Everything the Progress tab shows: sections by level group, the suggestion from the student's grade."""
    if lang is None or place is None:
        student = get_student(user_id)
        lang = lang or language_of(user_id, telegram_language, student)
        place = place or student_place(user_id, student)
    level = place_level(place)
    mastery = get_mastery(user_id) if mastery is None else mastery
    sections: List[Dict] = []
    for section_level in LEVEL_ORDER:
        topics = []
        for topic in topics_for_level(section_level):
            entry = mastery.get((section_level, topic))
            if entry and entry["correct"] + entry["wrong"]:
                share = int(round(entry["mastery"] * 100))
                topics.append({
                    "name": topic_label(lang, topic),
                    "percent": share,
                    "detail": t(lang, "app.topic_detail", percent=local_digits(lang, share),
                                correct=local_digits(lang, entry["correct"]), wrong=local_digits(lang, entry["wrong"])),
                })
            elif section_level == level:
                topics.append({"name": topic_label(lang, topic), "percent": 0, "detail": t(lang, "app.not_started")})
        if topics:
            sections.append({"level": "🎓 " + level_label(lang, section_level), "topics": topics})
    practised = any(entry["correct"] + entry["wrong"] for entry in mastery.values())
    suggested = curriculum.weakest(place, mastery)
    return {
        "lang": lang,
        "dir": "rtl" if is_rtl(lang) else "ltr",
        "title": t(lang, "progress.title"),
        "empty": None if practised else t(lang, "progress.empty"),
        "sections": sections,
        "suggest": t(lang, "progress.suggest", topic=topic_label(lang, suggested)),
    }


# ------------------------------------------------------------
# 🏠 Today
# ------------------------------------------------------------

def streak(days: Iterable[date], today: date) -> int:
    """Days in a row the student used DarsAI, up to today (or up to yesterday: today isn't over yet)."""
    active = set(days)
    day = today if today in active else today - timedelta(days=1)
    count = 0
    while day in active:
        count += 1
        day -= timedelta(days=1)
    return count


def week(lang: str, days: Iterable[date], today: date) -> List[Dict]:
    """This week's days, from the language's first day of the week: which ones the student used DarsAI."""
    active = set(days)
    first = today - timedelta(days=(today.weekday() - WEEK_STARTS.get(lang, DEFAULT_WEEK_START)) % 7)
    labels = t(lang, "app.weekdays").split()
    return [
        {"label": labels[i], "active": first + timedelta(days=i) in active,
         "today": first + timedelta(days=i) == today, "future": first + timedelta(days=i) > today}
        for i in range(7)
    ]


def today_payload(lang: str, place: str, mastery: Dict, question: Optional[Dict], activity: Dict[date, int],
                  today: date) -> Dict:
    days = streak(activity, today)
    done = activity.get(today, 0)
    continuing, _, topic = continue_plan(question, mastery, place)
    return {
        "streak": t(lang, "app.streak", days=local_digits(lang, days)),
        "streak_days": days,
        "streak_hint": t(lang, "app.streak_hint"),
        "week": week(lang, activity, today),
        "goal": {
            "done": done,
            "target": DAILY_GOAL,
            "text": t(lang, "app.goal_done" if done >= DAILY_GOAL else "app.goal",
                      done=local_digits(lang, done), target=local_digits(lang, DAILY_GOAL)),
        },
        "continue": {
            "label": t(lang, "btn.continue_named" if continuing else "btn.start_named", topic=topic_label(lang, topic)),
            "where": where_text(lang, place),
            "topic": topic,  # the app's practice screen for it: the unfinished question, else a new one
            "name": topic_label(lang, topic),
            "continuing": continuing,
        },
        "tools": [{"action": action, "label": t(lang, key)} for action, key in TOOLS],
    }


# ------------------------------------------------------------
# 📚 Courses, 🎯 Konkur and 👤 Profile
# ------------------------------------------------------------

def courses_payload(lang: str, notified: Iterable[str]) -> List[Dict]:
    wanted = set(notified)
    return [
        {
            "id": course.id,
            "label": f"{course.emoji} {course.name(lang)}",
            "kind": course.kind,
            "live": course.live,
            "soon": "" if course.live else t(lang, f"soon.{course.id}"),
            "notified": course.id in wanted,
        }
        for course in COURSES.values()
    ]


def premium_payload(lang: str, picks: List[str]) -> Dict:
    features = "\n".join(t(lang, f"premium.feature.{name}") for name in ("messages", "photo", "guide", "report"))
    if FREE_DAILY_AI_LIMIT > 0:
        free = t(lang, "premium.free_now", limit=local_digits(lang, FREE_DAILY_AI_LIMIT))
    else:
        free = t(lang, "premium.free_now_unlimited")
    return {
        "title": t(lang, "premium.title", bot=BOT_NAME),
        "text": t(lang, "premium.intro") + "\n" + features + "\n\n" + free,
        "question": t(lang, "premium.question"),
        "choices": [{"id": choice, "label": t(lang, f"premium.choice.{choice}"), "picked": choice in picks}
                    for choice in premium.CHOICES],
        "thanks": t(lang, "premium.thanks") if picks else "",
    }


def grade_choices(lang: str) -> List[Dict]:
    """The nine grade choices (👤 Profile, the welcome and the one-time question)."""
    return [{"id": choice, "label": curriculum.choice_name(lang, choice)} for choice in CHOICES]


def profile_payload(lang: str, place: str, picks: List[str]) -> Dict:
    return {
        # The grade choice ("g11-math"…), or a level before the student gave their grade (then nothing is selected).
        "level": place,
        "level_label": curriculum.place_label(lang, place),
        "levels": grade_choices(lang),
        "language": lang,
        "languages": [{"id": code, "label": LANGUAGE_NAMES[code]} for code in UI_LANGUAGES],
        "premium": premium_payload(lang, picks),
        "privacy": policy_body(lang),
        "delete_confirm": t(lang, "delete.confirm"),
    }


def labels(lang: str) -> Dict[str, str]:
    """The bot's own words the page uses (its other words are the app.* texts)."""
    keys = {"notify": "btn.notify", "soon_ask": "soon.ask", "soon_saved": "soon.saved", "privacy": "btn.privacy",
            "delete": "btn.delete_data", "delete_yes": "btn.delete_yes", "cancel": "btn.cancel",
            "premium": "btn.premium", "language": "btn.language", "level": "btn.level",
            # ✍️ Practice in the app (modules/app_math.py)
            "next": "btn.next", "easier": "btn.easier", "harder": "btn.harder", "topics": "btn.topics",
            "show_solution": "btn.show_solution", "question_over": "toast.question_over",
            "type_answer": "practice.type_answer"}
    return {name: t(lang, key) for name, key in keys.items()}


# ------------------------------------------------------------
# Everything at once (GET /api/me)
# ------------------------------------------------------------

def me_payload(user_id: int, telegram_language: Optional[str]) -> Dict:
    """All five tabs."""
    student = get_student(user_id)
    lang = language_of(user_id, telegram_language, student)
    place = student_place(user_id, student)
    mastery = get_mastery(user_id)
    question = current_question(get_active_question(user_id, user_id))
    today = utc_today()
    activity = days_active(user_id, today - timedelta(days=STREAK_LOOKBACK_DAYS))
    picks = premium.get_choices(user_id)
    return {
        "lang": lang,
        "bot": BOT_NAME,
        # False: the student hasn't answered the setup questions (in the chat or the app): the app's welcome first.
        "setup_done": bool(student["setup_done"]),
        # True: set up before grades existed, so the app asks their exact grade once (sections/welcome.js, #grade).
        "grade_needed": bool(student["setup_done"]) and choice_of(student.get("grade"), student.get("stream")) is None,
        "labels": labels(lang),
        "today": today_payload(lang, place, mastery, question, activity, today),
        "courses": courses_payload(lang, notify.wanted(user_id)),
        "progress": progress_payload(user_id, telegram_language, lang, place, mastery),
        "profile": profile_payload(lang, place, picks),
    }


# ------------------------------------------------------------
# Changes (POST /api/me/...)
# ------------------------------------------------------------

def change_setting(user_id: int, name: str, value: str) -> None:
    """👤 Profile, the welcome and the one-time question: the language or the grade, the same as ⚙️ Settings in the
    chat. "level" stays accepted for a page still open from before grades (a level, or a grade choice)."""
    if name == "language" and value in UI_LANGUAGES:
        set_language(user_id, value)
    elif name in ("grade", "level") and value in CHOICES:
        set_user_grade(user_id, value)
    elif name == "level" and value in LEVEL_ORDER:
        set_user_level(user_id, user_id, value)
    else:
        raise BadChange(f"Unknown setting: {name!r}={value!r}")


def change_pick(user_id: int, choice: str, picked: bool, lang: str, source: str = "app") -> None:
    """💎 Premium: add or remove a pick, saved as made in the app ("app") or under the tutor's limit ("limit")."""
    if choice not in premium.CHOICES:
        raise BadChange(f"Unknown Premium choice: {choice!r}")
    if source not in PICK_SOURCES:
        raise BadChange(f"Unknown source: {source!r}")
    premium.set_choice(user_id, choice, picked, source, lang)


def finish_welcome(user_id: int, course: str, lang: str) -> None:
    """The app's welcome, its last answer: the first course. A 🔜 course saves 🔔 Notify me (the student lands on
    🏠 Today, not on the course's 🔜 screen). Then setup is done, as when the chat's setup questions are answered,
    with no bottom keyboard yet: the chat sends it with the student's first message there (setup.keyboard_notice)."""
    if course not in COURSES:
        raise BadChange(f"Unknown course: {course!r}")
    if course in COMING_SOON:
        notify.add_notice(user_id, course, lang)
    finish_setup(user_id, 0)


def ask_notice(user_id: int, course: str, lang: str) -> None:
    """🔔 Notify me for a coming-soon course (🎯 Konkur too)."""
    if course not in COMING_SOON:
        raise BadChange(f"Not a coming-soon course: {course!r}")
    notify.add_notice(user_id, course, lang)
