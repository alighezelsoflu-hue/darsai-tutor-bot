"""Practice: pick a topic, type the answer, get one more try, then the solution.

The difficulty follows the student's mastery of the topic, unless they press 🔽 Easier or 🔼 Harder,
which keeps that difficulty until they pick a topic again.

Routes (after "c:math:prac" in the callback data; plain "prac" from older buttons works too):
    prac                       the practice topics of the student's grade (or level), with their mastery
    prac:n:<topic>[:<mode>]    a new question. Mode "a" (default) follows mastery; e, m, h pin a difficulty.
    prac:s:<question id>       show the solution. Counts as a missed question.
▶️ Continue (ui/courses.py) reopens the active question with reopen_question().

In private chats typed text is the answer (unless a tool such as Solve is open, see typed.py).
In groups the student replies to the question.

The rules (difficulty, tries, counting a result once) are in modules/math/practice_flow.py, shared with the Mini App.
"""

import asyncio
from typing import Dict, List, Optional

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from modules.courses import COURSES
from modules.i18n import is_rtl, local_digits, t
from modules.input_mode import clear_input_mode
from modules.math import curriculum
from modules.math import practice_flow as flow
from modules.math.practice_flow import (  # noqa: F401 (also used as practice.AUTO etc. by the old commands)
    AUTO,
    DIFFICULTY_MODE,
    MODE_DIFFICULTY,
    QUESTION_MAX_AGE_SECONDS,
    TWO_ANSWERS_EXAMPLE,
    answer_example,
    current_question,
)
from modules.math.shared import (
    DIFFICULTIES,
    answer_count,
    get_active_question,
    get_mastery,
    change_active_question,
    get_user_place,
)
from modules.math.topics import TOPIC_LEVEL

from .core import Screen, copyable

LRM = "\u200e"  # left-to-right mark
# Every Math button's route starts with this.
MATH = ("c", "math")
BAR_LENGTH = 10
HEADLINES = {
    "first_try": "practice.correct",
    "second_try": "practice.correct_second",
    "missed": "practice.missed",
}


# ------------------------------------------------------------
# Text
# ------------------------------------------------------------

def formulas(screen: Screen, lines: List[str], copy: bool = False) -> str:
    """Formulas on their own lines. In right-to-left languages each line starts with a left-to-right mark.

    copy=True sends each line as code, so one tap copies just that line (for examples students can send).
    """
    prefix = LRM if is_rtl(screen.lang) else ""
    return "\n".join(prefix + (copyable(line) if copy else line) for line in lines)


def topic_label(lang: str, topic: str) -> str:
    """A topic's name (from the curriculum map, modules/math/curriculum.py)."""
    return curriculum.topic_name(lang, topic)


def topic_name(screen: Screen, topic: str) -> str:
    return topic_label(screen.lang, topic)


def mastery_bar(mastery: float) -> str:
    filled = round(mastery * BAR_LENGTH)
    return "▰" * filled + "▱" * (BAR_LENGTH - filled)


def percent(screen: Screen, mastery: float) -> str:
    return local_digits(screen.lang, int(round(mastery * 100)))


def owner_line(screen: Screen) -> str:
    """In a group, whose question or menu this is."""
    return "" if screen.private else f"👤 {screen.user.first_name}\n"


def where(screen: Screen, place: Optional[str] = None, topic: Optional[str] = None, course: str = "math") -> str:
    """Where the student is, for a screen's first line: "Math · Grade 10 › Quadratic equations". place is the
    student's grade choice, or their level before they gave it (shared.get_user_place)."""
    return where_text(screen.lang, place, topic, course)


def where_text(lang: str, place: Optional[str] = None, topic: Optional[str] = None, course: str = "math") -> str:
    text = COURSES[course].name(lang)
    if place:
        text += " · " + curriculum.place_label(lang, place)
    if topic:
        text += " › " + topic_label(lang, topic)
    return text


def back_button(screen: Screen) -> InlineKeyboardButton:
    """🔙 Math: on every Math screen, back to the Math hub."""
    return screen.button(screen.t("btn.back_course", course=COURSES["math"].name(screen.lang)), *MATH)


def weakest_topic(place: str, mastery: Dict) -> str:
    """The practice topic of the student's grade (or level) with the lowest mastery (not started counts as 0%;
    ties: the first)."""
    return curriculum.weakest(place, mastery)


def question_text(screen: Screen, question: Dict) -> str:
    header = screen.t(
        "practice.header",
        course=COURSES["math"].name(screen.lang),
        topic=topic_name(screen, question["topic"]),
        difficulty=screen.t(f"difficulty.{question['difficulty']}"),
    )
    prompt = screen.t(f"prompt.{question['prompt']}")
    return f"{owner_line(screen)}{header}\n\n{prompt}\n{formulas(screen, question['formula'])}"


def two_answers_hint(screen: Screen) -> str:
    return screen.t("practice.two_answers") + "\n" + formulas(screen, [TWO_ANSWERS_EXAMPLE], copy=True)


def solution_text(screen: Screen, question: Dict) -> str:
    lines = [screen.t("practice.solution")]
    for key, params, formula in question["steps"]:
        prose = {name: local_digits(screen.lang, value) for name, value in params.items()}
        lines.append(screen.t(f"step.{key}", **prose))
        lines.append(formulas(screen, [formula]))
    return "\n".join(lines)


def mastery_text(screen: Screen, question: Dict, before: float, after: float) -> str:
    change = int(round(after * 100)) - int(round(before * 100))
    change_text = f" ({'↑' if change > 0 else '↓'}{local_digits(screen.lang, abs(change))})" if change else ""
    text = screen.t(
        "practice.mastery",
        topic=topic_name(screen, question["topic"]),
        bar=mastery_bar(after),
        percent=percent(screen, after),
        change=change_text,
    )
    coming = flow.next_difficulty(question, after)
    if coming:
        harder = DIFFICULTIES.index(coming) > DIFFICULTIES.index(question["difficulty"])
        key = "practice.next_harder" if harder else "practice.next_easier"
        text += "\n" + screen.t(key, difficulty=screen.t(f"difficulty.{coming}"))
    return text


# ------------------------------------------------------------
# Keyboards
# ------------------------------------------------------------

def question_keyboard(screen: Screen, question: Dict) -> InlineKeyboardMarkup:
    s = screen
    return s.keyboard([
        [
            s.button(s.t("btn.show_solution"), *MATH, "prac", "s", question["id"]),
            s.button(s.t("btn.skip"), *MATH, "prac", "n", question["topic"], question["mode"]),
        ],
        [s.button(s.t("btn.topics"), *MATH, "prac"), back_button(s)],
    ])


def solution_keyboard(screen: Screen, question: Dict) -> InlineKeyboardMarkup:
    return screen.keyboard([[screen.button(screen.t("btn.show_solution"), *MATH, "prac", "s", question["id"])]])


def result_keyboard(screen: Screen, question: Dict) -> InlineKeyboardMarkup:
    s = screen
    topic = question["topic"]
    index = DIFFICULTIES.index(question["difficulty"])
    other_difficulty = []
    if index > 0:
        other_difficulty.append(s.button(s.t("btn.easier"), *MATH, "prac", "n", topic, DIFFICULTY_MODE[DIFFICULTIES[index - 1]]))
    if index < len(DIFFICULTIES) - 1:
        other_difficulty.append(s.button(s.t("btn.harder"), *MATH, "prac", "n", topic, DIFFICULTY_MODE[DIFFICULTIES[index + 1]]))
    return s.keyboard([
        [s.button(s.t("btn.next"), *MATH, "prac", "n", topic, question["mode"])],
        other_difficulty,
        [s.button(s.t("btn.topics"), *MATH, "prac"), back_button(s)],
    ])


# ------------------------------------------------------------
# Screens
# ------------------------------------------------------------

async def show_topics(screen: Screen) -> None:
    place = await asyncio.to_thread(get_user_place, screen.chat_id, screen.user_id)
    mastery = await asyncio.to_thread(get_mastery, screen.user_id)
    topics = curriculum.place_topics(place)
    lines = [owner_line(screen) + screen.t("practice.topics", where=where(screen, place))]
    for topic in topics:
        entry = curriculum.topic_mastery(mastery, topic)
        if entry and entry["correct"] + entry["wrong"]:
            lines.append(screen.t(
                "practice.topic_progress",
                topic=topic_name(screen, topic),
                bar=mastery_bar(entry["mastery"]),
                percent=percent(screen, entry["mastery"]),
            ))
        else:
            lines.append(screen.t("practice.topic_new", topic=topic_name(screen, topic)))
    rows = [[screen.button(topic_name(screen, topic), *MATH, "prac", "n", topic)] for topic in topics]
    rows.append([back_button(screen)])
    await screen.show("\n".join(lines), screen.keyboard(rows))


def question_screen(screen: Screen, question: Dict) -> str:
    """The question with what to do next (a second try says "new answer")."""
    if screen.private:
        key = "practice.type_again" if question.get("attempts") else "practice.type_answer"
    else:
        key = "practice.reply_again" if question.get("attempts") else "practice.reply_answer"
    instructions = screen.t(key)
    if answer_count(question["answer"]) > 1:
        instructions += "\n" + two_answers_hint(screen)
    return f"{question_text(screen, question)}\n\n{instructions}"


async def new_question(screen: Screen, topic: str, mode: str = AUTO) -> None:
    """Show a new question (replacing the pressed message) and make it the student's active question."""
    question = await asyncio.to_thread(flow.make_question, screen.user_id, topic, mode)
    message_id = await screen.show(question_screen(screen, question), question_keyboard(screen, question))
    # In groups only replies to these messages count as answers.
    question["message_ids"] = [message_id] if message_id is not None else []
    # Typed text answers this question now, even if a tool (tutor, Solve, Plot) was open.
    await asyncio.to_thread(flow.start, screen.chat_id, screen.user_id, question)


async def reopen_question(screen: Screen, question: Dict) -> None:
    """▶️ Continue: show the student's unfinished question again, with the tries they have left."""
    message_id = await screen.show(question_screen(screen, question), question_keyboard(screen, question))
    # Typed text answers it again, even if a tool was open.
    await asyncio.to_thread(clear_input_mode, screen.chat_id, screen.user_id)
    if message_id in question.get("message_ids", []):
        return
    # In groups, replies to the new message count as answers too.
    await remember_message(screen, question, message_id)


async def finish(screen: Screen, question: Dict, outcome: str, from_button: bool = False) -> None:
    """Count the result once, then show the solution and the student's new mastery."""
    counted = await asyncio.to_thread(flow.finish, screen.chat_id, screen.user_id, question, outcome)
    if counted is None:
        # Another answer or button press finished this question a moment ago (in the chat or the app).
        await screen.answer(screen.t("toast.question_over"))
        return
    before, after = counted
    first = question_text(screen, question) if from_button else screen.t(HEADLINES[outcome])
    text = f"{first}\n\n{solution_text(screen, question)}\n\n{mastery_text(screen, question, before, after)}"
    pressed = None
    if from_button:
        pressed = await screen.show(text, result_keyboard(screen, question))
    else:
        await screen.send(text, result_keyboard(screen, question))
    # The finished question's other messages keep no buttons (the pressed one now shows the result).
    for message_id in question.get("message_ids", []):
        if message_id != pressed:
            await screen.remove_buttons(message_id)


async def show_solution(screen: Screen, question_id: str) -> None:
    question = await asyncio.to_thread(get_active_question, screen.chat_id, screen.user_id)
    if not question or question.get("id") != question_id:
        await screen.answer(screen.t("toast.question_over"))
        return
    await finish(screen, question, flow.MISSED, from_button=True)


async def practice_route(screen: Screen, args: List[str]) -> None:
    action = args[0] if args else ""
    if action == "n" and len(args) > 1 and args[1] in TOPIC_LEVEL:
        await new_question(screen, args[1], args[2] if len(args) > 2 else AUTO)
    elif action == "s" and len(args) > 1:
        await show_solution(screen, args[1])
    else:
        await show_topics(screen)


# ------------------------------------------------------------
# Typed answers
# ------------------------------------------------------------

async def active_question(chat_id: int, user_id: int) -> Optional[Dict]:
    """The question the student is working on in this chat, unless it is more than a day old."""
    return current_question(await asyncio.to_thread(get_active_question, chat_id, user_id))


async def handle_answer(screen: Screen, question: Dict, text: str) -> None:
    verdict = flow.judge(question, text)
    if verdict == flow.UNREADABLE:
        # Not an attempt: the student gets told how to write an answer and keeps both tries.
        hint = screen.t("practice.unreadable") + "\n" + formulas(screen, [answer_example(question)], copy=True)
        sent = await screen.send(hint, solution_keyboard(screen, question))
        await remember_message(screen, question, sent.message_id)
        return
    if verdict in flow.FINAL:
        await finish(screen, question, verdict)
        return
    # One more try (counted together with the message that says so).
    lines = [screen.t("practice.try_again"), screen.t("practice.type_again" if screen.private else "practice.reply_again")]
    expected = answer_count(question["answer"])
    if expected > 1 and answer_count(text) != expected:
        lines.append(two_answers_hint(screen))
    sent = await screen.send("\n".join(lines), solution_keyboard(screen, question))
    saved = await asyncio.to_thread(flow.count_try, screen.chat_id, screen.user_id, question, sent.message_id)
    if not saved:
        # Show solution or another answer finished it a moment ago: this message's button is stale already.
        await screen.remove_buttons(sent.message_id)


async def remember_message(screen: Screen, question: Dict, message_id: int) -> None:
    """Add a message that shows the question (only that is written, so nothing else about it can be undone).

    In groups, replies to that message count as answers, and its buttons go when the question is finished.
    """
    question.setdefault("message_ids", []).append(message_id)
    saved = await asyncio.to_thread(change_active_question, screen.chat_id, screen.user_id, question["id"], None, message_id)
    if not saved:
        # Show solution or another answer finished it a moment ago: this message's button is stale already.
        await screen.remove_buttons(message_id)

