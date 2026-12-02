"""The rules of a practice question, shared by the chat (modules/ui/practice.py) and the Mini App
(modules/app_math.py), so there is one copy of them. No Telegram and no web objects.

A question is what a topic's practice() generator returns, plus:
    id           a short random id: a question that was finished or replaced can't be answered again
    mode         "a" (the difficulty follows mastery) or "e", "m", "h" (🔽 Easier / 🔼 Harder pinned it)
    attempts     wrong answers so far: 0, or 1 (one more try left)
    hints        💡 Hints shown so far (the Mini App): a right answer after one counts like a second try
    asked_at     when it was asked: after QUESTION_MAX_AGE_SECONDS it no longer counts
    message_ids  (the chat) the messages that show it

It is the student's active question in one chat (keyed (chat_id, user_id); the Mini App's chat is the private one,
chat_id = user_id), so the chat and the app share it.

The functions that read or write storage are blocking: call them with asyncio.to_thread.
"""

import random
import secrets
import time
from typing import Dict, List, Optional, Tuple

from modules.input_mode import clear_input_mode

from . import answers
from .demo import LEVEL as DEMO_LEVEL
from .shared import (
    add_active_question_hint,
    change_active_question,
    clear_active_question,
    get_mastery,
    recommended_difficulty,
    record_answer,
    save_active_question,
)
from .topics import TOPIC_LEVEL, generator

AUTO = "a"
MODE_DIFFICULTY = {"e": "easy", "m": "medium", "h": "hard"}
DIFFICULTY_MODE = {difficulty: mode for mode, difficulty in MODE_DIFFICULTY.items()}
# After this long, an answer no longer counts for an old question.
QUESTION_MAX_AGE_SECONDS = 24 * 60 * 60

# The examples shown with "two answers, separate them with a comma" and "I couldn't read that".
TWO_ANSWERS_EXAMPLE = "2, -3"

# What an answer is (judge()). The last three end the question; they are record_answer's outcomes.
UNREADABLE = "unreadable"
RETRY = "retry"
FIRST_TRY = "first_try"
SECOND_TRY = "second_try"
MISSED = "missed"
FINAL = (FIRST_TRY, SECOND_TRY, MISSED)


# ------------------------------------------------------------
# A new question
# ------------------------------------------------------------

def make_question(user_id: int, topic: str, mode: str = AUTO) -> Dict:
    """A new question in the topic. Mode "a" picks the difficulty from the student's mastery; e, m, h pin it.
    A multiple-choice question's options are shuffled once, here, and stored in that order, so the chat, the app and
    a reload show the same letters."""
    level = TOPIC_LEVEL.get(topic, DEMO_LEVEL)
    difficulty = MODE_DIFFICULTY.get(mode)
    if difficulty is None:
        mode = AUTO
        difficulty = recommended_difficulty(get_mastery(user_id).get((level, topic), {}).get("mastery", 0.0))
    question = generator(topic).practice(difficulty)
    if answers.kind_of(question) == "choice":
        right = question["options"][int(question["answer"])]
        random.shuffle(question["options"])
        question["answer"] = str(question["options"].index(right))
    question.update(id=secrets.token_hex(4), mode=mode, attempts=0, hints=0, asked_at=time.time())
    return question


def start(chat_id: int, user_id: int, question: Dict) -> None:
    """Make it the student's active question in this chat, replacing any other. Typed text in the chat answers it
    now, even if a tool (tutor, Solve, Plot) was open."""
    save_active_question(chat_id, user_id, question)
    clear_input_mode(chat_id, user_id)


def current_question(question: Optional[Dict]) -> Optional[Dict]:
    """The stored question, unless it is from before the current format or more than a day old."""
    if not question or "steps" not in question:
        return None
    if time.time() - float(question.get("asked_at", 0)) > QUESTION_MAX_AGE_SECONDS:
        return None
    return question


# ------------------------------------------------------------
# Answers
# ------------------------------------------------------------

def judge(question: Dict, text: str) -> str:
    """What the answer is: UNREADABLE (uses no try), RETRY (wrong, one more try), or how the question ends:
    FIRST_TRY, SECOND_TRY (also any right answer after a 💡 Hint) or MISSED (wrong for the second time).

    Each kind is read and checked by its own checker (answers.py). A multiple-choice question has one try, and a right
    choice counts like a second try (half the mastery gain: a guess is right one time in four)."""
    if not answers.readable(question, text):
        return UNREADABLE
    choice = answers.kind_of(question) == "choice"
    if answers.correct(question, text):
        return SECOND_TRY if choice or question.get("attempts") or question.get("hints") else FIRST_TRY
    if choice or question.get("attempts"):
        return MISSED
    return RETRY


def answer_example(question: Dict) -> str:
    """How an answer to this question could look (shown with the question for the new kinds, and when the student's
    text couldn't be read)."""
    if question.get("example"):
        return question["example"]
    if answers.kind_of(question) != "value":
        return answers.example(question) or ""
    if answers.count(question) > 1:
        return TWO_ANSWERS_EXAMPLE
    return "6x + 5" if question["prompt"] == "derivative" else "5"


def count_try(chat_id: int, user_id: int, question: Dict, message_id: Optional[int] = None) -> bool:
    """A wrong first answer: one more try (and, in the chat, the message that says so). Only that is written, so a
    💡 Hint at the same moment stays counted. False when the question was finished or replaced meanwhile."""
    question["attempts"] = 1
    if message_id is not None:
        question.setdefault("message_ids", []).append(message_id)
    return change_active_question(chat_id, user_id, question["id"], {"attempts": 1}, message_id)


def finish(chat_id: int, user_id: int, question: Dict, outcome: str) -> Optional[Tuple[float, float]]:
    """End the question and count it once: (mastery before, after), or None when another answer or button
    finished it a moment ago. It is removed first, so two answers at the same moment can't both count."""
    if not clear_active_question(chat_id, user_id, question["id"]):
        return None
    return record_answer(user_id, question["level"], question["topic"], question["difficulty"], outcome)


def next_difficulty(question: Dict, mastery_after: float) -> Optional[str]:
    """The difficulty the next question moves to (automatic mode only), or None when it stays."""
    if question.get("mode", AUTO) != AUTO:
        return None
    coming = recommended_difficulty(mastery_after)
    return coming if coming != question["difficulty"] else None


# ------------------------------------------------------------
# 💡 Hints (the Mini App)
# ------------------------------------------------------------

def hint_steps(question: Dict) -> List[List]:
    """The steps the student has asked for so far (each one's instruction is the hint, never its formula)."""
    return question["steps"][:question.get("hints", 0)]


def add_hint(chat_id: int, user_id: int, question: Dict) -> bool:
    """Show one more step's instruction (when every step is shown already, the count stays). The count is kept in
    the stored question and counted there, so it counts however the answer arrives, and a wrong answer at the same
    moment stays counted too. False when the question was finished or replaced meanwhile."""
    count = add_active_question_hint(chat_id, user_id, question["id"])
    if count is None:
        return False
    question["hints"] = count
    return True
