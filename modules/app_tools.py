"""The Mini App's 🧑‍🏫 Ask the tutor, 🧮 Solve and 📈 Plot (step 4). modules/webapp.py turns these into routes.

The tutor is the chat's: every question goes through ask_ai_with_memory with chat_id = user_id (the private chat's
memory, the same daily limit with its refund when a call fails, the same capacity rules and prompt). One question at
a time per student: a second one while the first is being answered is refused (TutorBusy, 409) and costs nothing,
which also keeps two quick taps on 🧑‍🏫 Explain from spending two questions. The app never sets or reads the chat's
input mode.

AI answers are untrusted text: answer_blocks() splits them into prose and formula lines, and the page shows every
block as text (never HTML), formulas in their own left-to-right box.

Solve uses the result the chat uses (modules/math/solve_result.py). Plot sends points for the page to draw (the page
never evaluates anything): at most PLOT_POINTS, with gaps (None) where the function isn't defined.

Functions that read storage are blocking (asyncio.to_thread); ask() and explain() are coroutines.
"""

import asyncio
import math
import re
import threading
from contextlib import contextmanager
from typing import Dict, Iterator, List, Optional

from config import FREE_DAILY_AI_LIMIT
from modules import premium
from modules.ai import (AIBusy, AILimitReached, AIQuestionTooLong, ai_messages_today, ask_ai_with_memory, clear_history,
                        load_history)
from modules.app_math import formula_text, student_context
from modules.app_views import BadChange
from modules.common import LANGUAGES
from modules.courses import COURSES
from modules.i18n import local_digits, t
from modules.math.plot import padded_range, parse_plot_input
from modules.math import curriculum
from modules.math.prompts import math_tutor_prompt
from modules.math.shared import Expression, place_level, strip_invisible
from modules.math.solve_result import SOLVE_EXAMPLES, explain_question, explained_equation, solve_result
from modules.math.topics import TOPIC_LEVEL
from modules.ui.practice import topic_label, where_text
from modules.ui.tools import PLOT_EXAMPLES, TUTOR_GENERAL_TOPIC, ai_error_text_for
from modules.ui.premium import limit_text_for

# The conversation shown when the tutor opens (the newest messages of the topic's memory).
HISTORY_MESSAGES = 20
# Points sent for a graph, and the widest x range (as in the chat).
PLOT_POINTS = 400
MAX_PLOT_WIDTH = 10000
MAX_PLOT_X = 1e6
CHIPS = ("app.chip_example", "app.chip_simpler", "app.chip_practice")


class TutorBusy(Exception):
    """The student's previous tutor question is still being answered (409)."""


# ------------------------------------------------------------
# One tutor question at a time per student (per process)
# ------------------------------------------------------------

_asking = set()
_asking_lock = threading.Lock()  # run_local.py serves the app from another thread


@contextmanager
def one_at_a_time(user_id: int) -> Iterator[None]:
    with _asking_lock:
        if user_id in _asking:
            raise TutorBusy()
        _asking.add(user_id)
    try:
        yield
    finally:
        with _asking_lock:
            _asking.discard(user_id)


def forget(user_id: int) -> None:
    """🗑 Delete my data (ui/privacy.forget_in_process). The entry also goes when the question is answered."""
    with _asking_lock:
        _asking.discard(user_id)


# ------------------------------------------------------------
# Text
# ------------------------------------------------------------

_PERSIAN_LETTERS = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
_WORD = re.compile(r"[A-Za-z]{3,}")
_MATH_WORDS = frozenset({"sin", "cos", "tan", "cot", "sec", "csc", "sqrt", "log", "exp", "abs", "lim", "max", "min",
                         "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh"})
_MATH_SIGN = re.compile(r"[=<>≤≥≠±√∑∫πΔ²³^+\-−×÷*/]")


def is_formula(line: str) -> bool:
    """A line that is only math (no Persian, no English words), which the page shows in a left-to-right box."""
    line = line.strip()
    if not line or _PERSIAN_LETTERS.search(line) or not _MATH_SIGN.search(line):
        return False
    return all(word.lower() in _MATH_WORDS for word in _WORD.findall(line))


def answer_blocks(text: str) -> List[Dict]:
    """The tutor's answer as blocks: {"ltr": True, "text": a formula line} or {"ltr": False, "text": prose}.
    Prose lines stay together until a blank line or a formula. Shown as text only, never as HTML."""
    blocks: List[Dict] = []
    prose: List[str] = []

    def flush():
        if prose:
            blocks.append({"ltr": False, "text": "\n".join(prose)})
            prose.clear()

    for line in (text or "").splitlines():
        if not line.strip():
            flush()
        elif is_formula(line):
            flush()
            blocks.append({"ltr": True, "text": line.strip()})
        else:
            prose.append(line.rstrip())
    flush()
    return blocks


def conversation(lang: str, history: List[Dict[str, str]]) -> List[Dict]:
    """The saved conversation as the page shows it (an earlier 🧑‍🏫 Explain shows as the button and its equation)."""
    messages = []
    for message in history:
        if message["role"] == "user":
            equation = explained_equation(message["content"])
            text = f"{t(lang, 'btn.explain')}: {equation}" if equation else message["content"]
            messages.append({"from": "student", "text": text})
        elif message["role"] == "assistant":
            messages.append({"from": "tutor", "blocks": answer_blocks(message["content"])})
    return messages


def left_text(user_id: int, lang: str) -> Optional[str]:
    """ "N questions left today", or None when there is no daily limit."""
    if FREE_DAILY_AI_LIMIT <= 0:
        return None
    left = max(0, FREE_DAILY_AI_LIMIT - ai_messages_today(user_id))
    return t(lang, "app.tutor_left_one" if left == 1 else "app.tutor_left", count=local_digits(lang, left))


def tool_topic(topic: Optional[str]) -> str:
    """"" (any math) or a topic of the curriculum map (from a chapter, a lesson or a question): its own memory."""
    topic = topic or ""
    if topic and topic not in curriculum.TOPICS:
        raise BadChange(f"Unknown topic: {topic!r}")
    return topic


# ------------------------------------------------------------
# 🧑‍🏫 Ask the tutor
# ------------------------------------------------------------

def tutor_payload(user_id: int, telegram_language: Optional[str], topic: Optional[str] = "") -> Dict:
    """The tutor screen: the conversation on the topic, the questions left today, the chips."""
    topic = tool_topic(topic)
    lang, place = student_context(user_id, telegram_language)
    where = where_text(lang, place, topic or None)
    history = load_history(user_id, user_id, topic or TUTOR_GENERAL_TOPIC, HISTORY_MESSAGES)
    return {
        "lang": lang,
        "topic": topic,
        "title": t(lang, "btn.tutor"),
        "where": where,
        "intro": t(lang, "tutor.text", where=where),
        "left": left_text(user_id, lang),
        "messages": conversation(lang, history),
        "chips": [t(lang, key) for key in CHIPS],
        "clear": {"label": t(lang, "btn.clear_memory"), "confirm": t(lang, "clear.confirm"),
                  "yes": t(lang, "btn.clear_yes"), "no": t(lang, "btn.cancel")},
    }


def limit_offer(user_id: int, lang: str) -> Optional[Dict]:
    """The 💎 Premium picks under the daily-limit message, for students who haven't picked anything yet (as in
    the chat's limit_view). Picks made here are saved with source "limit"."""
    if premium.get_choices(user_id):
        return None
    return {"text": t(lang, "ai.limit_offer"),
            "choices": [{"id": choice, "label": t(lang, f"premium.choice.{choice}")} for choice in premium.CHOICES]}


async def tutor_answer(user_id: int, lang: str, place: str, memory_topic: str, question: str, prompt_topic: str) -> Dict:
    """Ask the tutor (one question at a time). "status": "answer", or "limit", "too_long", "busy", "unavailable"
    with the chat's translated text."""
    with one_at_a_time(user_id):
        try:
            answer = await ask_ai_with_memory(
                chat_id=user_id,  # the private chat's memory
                user_id=user_id,
                topic=memory_topic,
                user_prompt=question,
                system_prompt=math_tutor_prompt(place_level(place), prompt_topic, LANGUAGES[lang], place),
                max_tokens=1000,
                temperature=0.22,
            )
        except AILimitReached as error:
            offer = await asyncio.to_thread(limit_offer, user_id, lang)
            return {"status": "limit", "text": ai_error_text_for(lang, error), "offer": offer}
        except AIQuestionTooLong as error:
            return {"status": "too_long", "text": ai_error_text_for(lang, error)}
        except Exception as error:  # the details are logged (ai_error_text_for), never shown
            return {"status": "busy" if isinstance(error, AIBusy) else "unavailable", "text": ai_error_text_for(lang, error)}
    left = await asyncio.to_thread(left_text, user_id, lang)
    return {"status": "answer", "message": {"from": "tutor", "blocks": answer_blocks(answer)}, "left": left}


async def ask(user_id: int, telegram_language: Optional[str], question: str, topic: Optional[str] = "") -> Dict:
    topic = tool_topic(topic)
    question = strip_invisible(question).strip()
    if not question:
        raise BadChange("The question is empty.")
    lang, place = await asyncio.to_thread(student_context, user_id, telegram_language)
    memory = topic or TUTOR_GENERAL_TOPIC
    return await tutor_answer(user_id, lang, place, memory, question, memory)


def clear(user_id: int, telegram_language: Optional[str]) -> Dict:
    """🧹 Clear the tutor's memory: every topic of the private chat, like the chat's ⚙️ Settings."""
    lang, _ = student_context(user_id, telegram_language)
    deleted = clear_history(user_id, user_id, (), all_topics=True)
    text = t(lang, "toast.cleared", count=local_digits(lang, deleted)) if deleted else t(lang, "toast.nothing_to_clear")
    return {"text": text}


# ------------------------------------------------------------
# 🧮 Solve and 📈 Plot
# ------------------------------------------------------------

def example(lang: str, text: str) -> Dict:
    """A one-tap example: what goes in the field, and how its chip reads."""
    return {"text": text, "label": formula_text(lang, text)}


def tools_payload(user_id: int, telegram_language: Optional[str]) -> Dict:
    """Solve's and Plot's own words and examples (asked for once, when the tools first open)."""
    lang, _ = student_context(user_id, telegram_language)
    course = COURSES["math"].name(lang)
    return {
        "lang": lang,
        "solve": {"title": t(lang, "btn.solve"), "intro": t(lang, "solve.text", course=course),
                  "examples": [example(lang, text) for text in SOLVE_EXAMPLES]},
        # No "range" example: the page's x from/to fields do that (a typed "range a b" still works).
        "plot": {"title": t(lang, "btn.plot"), "intro": t(lang, "plot.text", course=course),
                 "examples": [example(lang, text) for text in PLOT_EXAMPLES]},
        "explain": t(lang, "btn.explain"),
        "tutor": t(lang, "btn.tutor"),
        "topics": {topic: topic_label(lang, topic) for topic in TOPIC_LEVEL},  # 🧰 "About <topic>"
    }


def solve(user_id: int, telegram_language: Optional[str], equation: str) -> Dict:
    """The chat's result for one equation, as finished text and formulas. "explain": 🧑‍🏫 can explain it."""
    lang, _ = student_context(user_id, telegram_language)
    equation = strip_invisible(equation).strip()
    if len([line for line in equation.splitlines() if line.strip()]) > 1:
        parts = [{"text": t(lang, "solve.one_per_message")}] + [{"formula": formula_text(lang, e)} for e in SOLVE_EXAMPLES]
        return {"equation": equation, "parts": parts, "explain": False}
    result = solve_result(equation)
    parts: List[Dict] = []
    for part in result["parts"]:
        if "text" in part:
            parts.append({"text": t(lang, part["text"])})
        else:
            parts.extend({"formula": formula_text(lang, line)} for line in part["formulas"])
    return {"equation": equation, "parts": parts, "explain": result["report"] is not None}


async def explain(user_id: int, telegram_language: Optional[str], equation: str) -> Dict:
    """🧑‍🏫 Explain step by step: the equation is solved again here (the page never sends a result), then the
    tutor gets the chat's question about it (memory topic "math")."""
    equation = strip_invisible(equation).strip()
    report = (await asyncio.to_thread(solve_result, equation))["report"] if equation else None
    if report is None:
        raise BadChange("Nothing to explain.")
    lang, place = await asyncio.to_thread(student_context, user_id, telegram_language)
    return await tutor_answer(user_id, lang, place, TUTOR_GENERAL_TOPIC, explain_question(equation, report), "solve")


def plot_range(xmin, xmax):
    """The x range the page asked for (zoom, move, the range fields), checked like the chat's "range a b"."""
    if xmin is None and xmax is None:
        return None
    for value in (xmin, xmax):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > MAX_PLOT_X:
            raise BadChange("The range must be two numbers.")
    if xmax <= xmin or xmax - xmin > MAX_PLOT_WIDTH:
        raise BadChange("The range end must be after its start, and at most 10000 wider.")
    return float(xmin), float(xmax)


def plot(user_id: int, telegram_language: Optional[str], function: str, xmin=None, xmax=None) -> Dict:
    """The points for the page's graph: "ys" at PLOT_POINTS evenly spaced x from xmin to xmax (None: a gap)."""
    lang, _ = student_context(user_id, telegram_language)
    asked = plot_range(xmin, xmax)
    try:
        expression, low, high = parse_plot_input(function)
        if asked:
            low, high = asked
        f = Expression(expression)
        ys: List[Optional[float]] = []
        for i in range(PLOT_POINTS):
            x = low + (high - low) * i / (PLOT_POINTS - 1)
            try:
                ys.append(float(f"{f(x):.4g}"))
            except ValueError:
                ys.append(None)
        valid = [y for y in ys if y is not None]
        if not valid:
            raise ValueError("Not defined anywhere in this range.")
    except ValueError:
        examples = [PLOT_EXAMPLES[0], "y = sqrt(x) range 0 10"]
        return {"status": "error", "text": t(lang, "plot.unreadable"), "examples": [example(lang, e) for e in examples]}
    ymin, ymax = padded_range(valid)
    return {"status": "plot", "function": formula_text(lang, f"y = {expression}"), "expression": expression,
            "xmin": low, "xmax": high, "ymin": ymin, "ymax": ymax, "ys": ys}
