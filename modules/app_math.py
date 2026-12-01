"""The Mini App's 📐 Math room, 📘 Learn and ✍️ Practice (step 3). modules/webapp.py turns these into the
/api/me/math… routes.

Everything comes as finished text in the student's language, formulas included (formula_text: x^2 → x², a real
minus sign, Persian digits in Persian). Practice follows the chat's rules (modules/math/practice_flow.py) and
uses the same active question as the private chat (chat_id = user_id), so a question started in the chat can be
answered in the app and the other way round. The server judges every answer: a question sent to the page never
has its answer or its steps (the steps come with the result; 💡 Hints show one step's instruction at a time).

All functions are blocking. Call them with asyncio.to_thread.
"""

import re
from datetime import timedelta
from typing import Dict, List, Optional

from modules.activity import days_active, utc_today
from modules.app_views import DAILY_GOAL, STREAK_LOOKBACK_DAYS, BadChange, language_of, level_of, streak
from modules.courses import COURSES
from modules.i18n import level_label, local_digits, t
from modules.math import practice_flow as flow
from modules.math.shared import DIFFICULTIES, answer_count, get_active_question, get_mastery, recommended_difficulty
from modules.math.topics import LEVEL_ORDER, TOPIC_LEVEL, get_topic_module, topics_for_level
from modules.notify import wants_notice
from modules.student import get_student
from modules.ui.practice import topic_label, weakest_topic, where_text

MATH = "math"
_SUPERSCRIPTS = str.maketrans("0123456789n+-", "⁰¹²³⁴⁵⁶⁷⁸⁹ⁿ⁺⁻")
_POWER = re.compile(r"\^(?:\(([0-9n+\-]+)\)|([0-9n]+))")
_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


class QuestionOver(Exception):
    """The question was finished or replaced meanwhile (in the chat, or by another tap): 409."""


# ------------------------------------------------------------
# Text
# ------------------------------------------------------------

def formula_text(lang: str, line: str) -> str:
    """A formula as the app shows it: x^2 → x², x^(n-1) → xⁿ⁻¹, - → − (a real minus), and in Persian, Persian
    digits and the Persian comma. The page puts each one in its own left-to-right box."""
    line = _POWER.sub(lambda m: (m.group(1) or m.group(2)).translate(_SUPERSCRIPTS), line)
    line = line.replace("-", "−")
    if lang == "fa":
        line = line.translate(_PERSIAN_DIGITS).replace(",", "،")
    return line


def step_text(lang: str, key: str, params: Dict) -> str:
    return t(lang, key, **{name: local_digits(lang, value) for name, value in params.items()})


def steps_payload(lang: str, steps: List[List]) -> List[Dict]:
    return [{"text": step_text(lang, f"step.{key}", params), "formula": formula_text(lang, formula)}
            for key, params, formula in steps]


def difficulty_label(lang: str, difficulty: str) -> str:
    return t(lang, f"difficulty.{difficulty}")


def topic_rows(lang: str, level: str, mastery: Dict) -> List[Dict]:
    """The level's topics with the student's mastery (the room, Learn and Practice lists)."""
    rows = []
    for topic in topics_for_level(level):
        entry = mastery.get((level, topic)) or {}
        answered = entry.get("correct", 0) + entry.get("wrong", 0)
        share = int(round(entry.get("mastery", 0.0) * 100)) if answered else 0
        detail = t(lang, "app.topic_detail", percent=local_digits(lang, share), correct=local_digits(lang, entry.get("correct", 0)),
                   wrong=local_digits(lang, entry.get("wrong", 0))) if answered else t(lang, "app.not_started")
        rows.append({"id": topic, "name": topic_label(lang, topic), "percent": share, "detail": detail})
    return rows


def student_context(user_id: int, telegram_language: Optional[str]):
    student = get_student(user_id)
    return language_of(user_id, telegram_language, student), level_of(user_id, student)


# ------------------------------------------------------------
# 📐 The Math room (also the Learn and Practice lists, and the level choices)
# ------------------------------------------------------------

def room_payload(user_id: int, telegram_language: Optional[str]) -> Dict:
    lang, level = student_context(user_id, telegram_language)
    mastery = get_mastery(user_id)
    course = COURSES[MATH]
    suggested = weakest_topic(level, mastery)
    difficulty = recommended_difficulty(mastery.get((level, suggested), {}).get("mastery", 0.0))
    konkur_asked = wants_notice(user_id, "konkur")
    where = where_text(lang, level)
    return {
        "lang": lang,
        "title": f"{course.emoji} {course.name(lang)}",
        "level": {"id": level, "label": "🎓 " + level_label(lang, level)},
        "levels": [{"id": option, "label": level_label(lang, option)} for option in LEVEL_ORDER],
        "levels_title": t(lang, "level.text"),
        # The difficulty is a chip of its own: in brackets after the topic, «(🟢 آسان)» shows its brackets
        # facing the same way in Persian (the chat's hub.suggested).
        "suggested": {
            "topic": suggested,
            "title": t(lang, "app.suggested"),
            "name": topic_label(lang, suggested),
            "difficulty": difficulty_label(lang, difficulty),
            "difficulty_id": difficulty,
            "button": t(lang, "btn.practice_next", topic=topic_label(lang, suggested)),
        },
        "tiles": [
            {"id": "learn", "label": t(lang, "btn.learn"), "note": t(lang, "app.tile_learn")},
            {"id": "practice", "label": t(lang, "btn.practice"), "note": t(lang, "app.tile_practice")},
            {"id": "tutor", "label": t(lang, "btn.tutor"), "note": t(lang, "app.tile_tutor")},
            {"id": "solve", "label": t(lang, "btn.solve"), "note": t(lang, "app.tile_solve")},
            {"id": "plot", "label": t(lang, "btn.plot"), "note": t(lang, "app.tile_plot")},
            {"id": "konkur", "label": t(lang, "btn.konkur_course", course=course.name(lang)),
             "note": t(lang, "soon.saved" if konkur_asked else "soon.ask"), "soon": True},
        ],
        "topics_title": t(lang, "app.room_topics"),
        "topics": topic_rows(lang, level, mastery),
        "learn_title": t(lang, "learn.topics", where=where),
        "practice_title": t(lang, "practice.topics", where=where),
    }


# ------------------------------------------------------------
# 📘 Learn
# ------------------------------------------------------------

def lesson_payload(user_id: int, telegram_language: Optional[str], topic: str) -> Dict:
    if topic not in TOPIC_LEVEL:
        raise BadChange(f"Unknown topic: {topic!r}")
    lang = language_of(user_id, telegram_language)
    lesson = get_topic_module(TOPIC_LEVEL[topic], topic).lesson()
    example = lesson["example"]
    return {
        "topic": topic,
        "title": t(lang, "learn.title", where=where_text(lang, lesson["level"], topic)),
        "blocks": [{"text": step_text(lang, key, params), "formula": formula_text(lang, formula) if formula else ""}
                   for key, params, formula in lesson["intro"]],
        "example": {
            "title": t(lang, "learn.example"),
            "prompt": t(lang, f"prompt.{example['prompt']}"),
            "formula": [formula_text(lang, line) for line in example["formula"]],
            "solution_title": t(lang, "practice.solution"),
            "steps": steps_payload(lang, example["steps"]),
        },
        "practice": t(lang, "btn.practice_topic"),
        "tutor": t(lang, "btn.tutor"),
    }


# ------------------------------------------------------------
# ✍️ Practice
# ------------------------------------------------------------

def other_modes(question: Dict) -> Dict[str, Optional[str]]:
    """🔽 Easier / 🔼 Harder: the mode each one starts, or None at the end of the scale."""
    index = DIFFICULTIES.index(question["difficulty"])
    easier = flow.DIFFICULTY_MODE[DIFFICULTIES[index - 1]] if index > 0 else None
    harder = flow.DIFFICULTY_MODE[DIFFICULTIES[index + 1]] if index < len(DIFFICULTIES) - 1 else None
    return {"easier": easier, "harder": harder}


def question_payload(lang: str, question: Dict, notice: Optional[Dict] = None) -> Dict:
    """The question as the page shows it: never its answer or its steps (only the hints asked for)."""
    tries = 1 if question.get("attempts") else 2
    two = answer_count(question["answer"]) > 1
    shown = flow.hint_steps(question)
    return {
        "id": question["id"],
        "topic": question["topic"],
        "mode": question.get("mode", flow.AUTO),
        "where": where_text(lang, question["level"], question["topic"]),
        "difficulty": difficulty_label(lang, question["difficulty"]),
        "difficulty_id": question["difficulty"],
        "tries": t(lang, "app.tries_one" if tries == 1 else "app.tries_two"),
        "prompt": t(lang, f"prompt.{question['prompt']}"),
        "formula": [formula_text(lang, line) for line in question["formula"]],
        "two_answers": {"text": t(lang, "practice.two_answers"), "example": formula_text(lang, flow.TWO_ANSWERS_EXAMPLE)} if two else None,
        # A step's instruction without its formula, so without the colon that leads to it ("Factor it").
        "hints": [step_text(lang, f"step.{key}", params).rstrip(" :：") for key, params, _ in shown],
        "hints_left": len(shown) < len(question["steps"]),
        **other_modes(question),
        "notice": notice,
    }


def active(user_id: int, question_id: Optional[str] = None) -> Dict:
    """The student's active question (the private chat's), or QuestionOver. With an id, only that question."""
    question = flow.current_question(get_active_question(user_id, user_id))
    if question is None or (question_id is not None and question.get("id") != question_id):
        raise QuestionOver()
    return question


def check_topic(topic: str, mode: str = flow.AUTO) -> None:
    if topic not in TOPIC_LEVEL:
        raise BadChange(f"Unknown topic: {topic!r}")
    if mode != flow.AUTO and mode not in flow.MODE_DIFFICULTY:
        raise BadChange(f"Unknown mode: {mode!r}")


def new_question(user_id: int, telegram_language: Optional[str], topic: str, mode: str = flow.AUTO) -> Dict:
    """A new question (➡️ Next question, 🔽 Easier, 🔼 Harder). It replaces the active one without counting it,
    like the chat's ⏭ Skip, and typed text in the chat answers it from now on."""
    check_topic(topic, mode)
    lang = language_of(user_id, telegram_language)
    question = flow.make_question(user_id, topic, mode)
    flow.start(user_id, user_id, question)
    return {"question": question_payload(lang, question)}


def open_question(user_id: int, telegram_language: Optional[str], topic: str) -> Dict:
    """A topic's practice screen (▶️ Continue, a topic, the suggestion): the unfinished question if it is in this
    topic (from the chat or the app, with the tries and hints it has), else a new one."""
    check_topic(topic)
    try:
        question = active(user_id)
    except QuestionOver:
        question = None
    if question is None or question.get("topic") != topic:
        return new_question(user_id, telegram_language, topic)
    return {"question": question_payload(language_of(user_id, telegram_language), question)}


def answer(user_id: int, telegram_language: Optional[str], question_id: str, text: str) -> Dict:
    """Judge an answer with the chat's rules. "status": "unreadable" (no try used), "retry" (one more try) or
    "done" (with the result)."""
    question = active(user_id, question_id)
    lang = language_of(user_id, telegram_language)
    verdict = flow.judge(question, text)
    if verdict == flow.UNREADABLE:
        notice = {"kind": "info", "text": t(lang, "practice.unreadable"),
                  "formula": formula_text(lang, flow.answer_example(question))}
        return {"status": "unreadable", "question": question_payload(lang, question, notice)}
    if verdict == flow.RETRY:
        if not flow.count_try(user_id, user_id, question):
            raise QuestionOver()
        notice = {"kind": "wrong", "text": t(lang, "practice.try_again"), "formula": ""}
        return {"status": "retry", "question": question_payload(lang, question, notice)}
    return {"status": "done", "result": finish(user_id, lang, question, verdict)}


def hint(user_id: int, telegram_language: Optional[str], question_id: str) -> Dict:
    """💡 Hint: one more step's instruction. The count stays in the stored question."""
    question = active(user_id, question_id)
    if not flow.add_hint(user_id, user_id, question):
        raise QuestionOver()
    return {"question": question_payload(language_of(user_id, telegram_language), question)}


def give_up(user_id: int, telegram_language: Optional[str], question_id: str) -> Dict:
    """💡 Show solution: the question ends as missed."""
    question = active(user_id, question_id)
    return {"status": "done", "result": finish(user_id, language_of(user_id, telegram_language), question, flow.MISSED)}


def finish(user_id: int, lang: str, question: Dict, outcome: str) -> Dict:
    """Count the result once (or QuestionOver), then everything the result screen shows."""
    counted = flow.finish(user_id, user_id, question, outcome)
    if counted is None:
        raise QuestionOver()
    before, after = counted
    today = utc_today()
    activity = days_active(user_id, today - timedelta(days=STREAK_LOOKBACK_DAYS))
    done = activity.get(today, 0)
    if outcome == flow.SECOND_TRY and not question.get("attempts") and question.get("hints"):
        headline = t(lang, "app.correct_hint")
    else:
        headline = t(lang, {"first_try": "practice.correct", "second_try": "practice.correct_second",
                            "missed": "practice.missed"}[outcome])
    coming = flow.next_difficulty(question, after)
    next_text = ""
    if coming:
        harder = DIFFICULTIES.index(coming) > DIFFICULTIES.index(question["difficulty"])
        next_text = t(lang, "practice.next_harder" if harder else "practice.next_easier", difficulty=difficulty_label(lang, coming))
    before_percent, after_percent = int(round(before * 100)), int(round(after * 100))
    return {
        "outcome": outcome,
        "right": outcome != flow.MISSED,
        "headline": headline,
        "question": {key: value for key, value in question_payload(lang, question).items()
                     if key in ("topic", "mode", "where", "difficulty", "difficulty_id", "prompt", "formula", "easier",
                                "harder")},
        "solution_title": t(lang, "practice.solution"),
        "steps": steps_payload(lang, question["steps"]),
        "mastery": {
            "topic": topic_label(lang, question["topic"]),
            "before": before_percent,
            "percent": after_percent,
            "text": t(lang, "app.mastery_change", topic=topic_label(lang, question["topic"]),
                      before=local_digits(lang, before_percent), after=local_digits(lang, after_percent)),
        },
        "next": next_text,
        "streak": streak(activity, today),
        "goal": {
            "done": done,
            "target": DAILY_GOAL,
            "reached": done == DAILY_GOAL,  # this answer reached today's goal: the page celebrates
            "text": t(lang, "app.goal_done" if done >= DAILY_GOAL else "app.goal",
                      done=local_digits(lang, done), target=local_digits(lang, DAILY_GOAL)),
        },
    }

