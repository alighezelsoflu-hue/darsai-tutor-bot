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
from typing import Dict, List, Optional, Tuple

import config
from modules import notify
from modules.activity import days_active, utc_today
from modules.app_views import DAILY_GOAL, STREAK_LOOKBACK_DAYS, BadChange, language_of, streak, student_place
from modules.courses import COURSES
from modules.i18n import local_digits, t
from modules.math import answers, curriculum, figures
from modules.math import practice_flow as flow
from modules.math.curriculum import BOOKS, CHAPTERS
from modules.math import content
from modules.math.demo import DEMO_LESSONS, DEMO_MODULES
from modules.math.topics import generator
from modules.math.grades import GRADES, STREAM_GRADES, STREAMS, split_choice
from modules.math.shared import (DIFFICULTIES, default_grade, get_active_question, get_mastery,
                                 recommended_difficulty)
from modules.math.topics import TOPIC_LEVEL, get_topic_module
from modules.student import get_student
from modules.ui.courses import continue_plan
from modules.ui.practice import topic_label, where_text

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


def student_context(user_id: int, telegram_language: Optional[str]) -> Tuple[str, str]:
    """(language, place): the place is the student's grade choice ("g11-math"…), or before they gave it, their level."""
    student = get_student(user_id)
    return language_of(user_id, telegram_language, student), student_place(user_id, student)


def percent_text(lang: str, percent: int) -> str:
    return t(lang, "app.percent", percent=local_digits(lang, percent))


def topic_percent(mastery: Dict, topic: str) -> Optional[int]:
    """The topic's mastery in percent, or None before its first answer."""
    entry = curriculum.topic_mastery(mastery, topic)
    if not entry.get("correct", 0) + entry.get("wrong", 0):
        return None
    return int(round(entry["mastery"] * 100))


def average_percent(mastery: Dict, topics) -> Optional[int]:
    """The average mastery of the topics with practice (not started = 0), or None when none of them has practice."""
    practised = [topic for topic in dict.fromkeys(topics) if curriculum.has_practice(topic)]
    if not practised:
        return None
    total = sum(curriculum.topic_mastery(mastery, topic).get("mastery", 0.0) for topic in practised)
    return int(round(100 * total / len(practised)))


# ------------------------------------------------------------
# 📐 The Math room (T1): the grade strip, the stream or book switch, the book's chapters
# ------------------------------------------------------------

def own_grade(place: str) -> Tuple[str, Optional[str]]:
    """(grade, stream) the student's room opens on: their grade choice, or the first grade of their level."""
    if curriculum.is_level(place):
        return default_grade(place), None
    return split_choice(place)


def default_book(place: str, mastery: Dict, question: Optional[Dict]) -> str:
    """The book the room opens on: the student's grade's (their stream's in 11th and 12th). University has four: the
    book of ▶️ Continue's topic when it is one of them, else the first (Calculus 1). No saved choice: a student often
    takes two of them in the same term."""
    books = curriculum.books_for(*own_grade(place))
    if len(books) > 1:
        _, _, topic = continue_plan(question, mastery, place)
        for book in books:
            if any(topic in CHAPTERS[chapter].topics for chapter in book.chapters):
                return book.id
    return books[0].id


def switch_payload(lang: str, book) -> Optional[Dict]:
    """11th and 12th: the two streams' books. University: its four books. Other grades: none."""
    if book.grade in STREAM_GRADES:
        options = []
        for stream in STREAMS:
            other = curriculum.books_for(book.grade, stream)[0]
            options.append({"book": other.id, "on": other.id == book.id,
                            "label": f"{curriculum.STREAM_NAMES[stream][0 if lang == 'fa' else 1]} · {curriculum.book_name(lang, other.id)}"})
        return {"label": t(lang, "app.stream_label"), "options": options}
    books = curriculum.books_for(book.grade)
    if len(books) > 1:
        return {"label": t(lang, "app.book_label"), "options": [
            {"book": other.id, "on": other.id == book.id, "label": curriculum.BOOK_SHORT[other.id][0 if lang == "fa" else 1]}
            for other in books]}
    return None


def room_payload(user_id: int, telegram_language: Optional[str], book_id: Optional[str] = None) -> Dict:
    """T1: a book's chapters (by default the student's own), with the grade strip to look at other grades. Looking
    never changes the saved grade (👤 Profile and ⚙️ Settings do)."""
    lang, place = student_context(user_id, telegram_language)
    mastery = get_mastery(user_id)
    question = flow.current_question(get_active_question(user_id, user_id))
    if not book_id:
        book_id = default_book(place, mastery, question)
    if book_id not in BOOKS:
        raise BadChange(f"Unknown book: {book_id!r}")
    book = BOOKS[book_id]
    grade, stream = own_grade(place)
    looking_stream = book.stream or stream or "math"
    _, _, here = continue_plan(question, mastery, place)
    here_chapter = next((chapter for chapter in book.chapters if here in CHAPTERS[chapter].topics), None)

    def strip_book(other_grade: str) -> str:
        if other_grade == book.grade:
            return book.id
        if other_grade == grade:
            return default_book(place, mastery, question)
        return curriculum.books_for(other_grade, looking_stream)[0].id

    chapters = []
    for chapter_id in book.chapters:
        chapter = CHAPTERS[chapter_id]
        with_practice = sum(1 for topic in chapter.topics if curriculum.has_practice(topic))
        count = local_digits(lang, len(chapter.topics))
        percent = average_percent(mastery, chapter.topics)
        chapters.append({
            "id": chapter_id,
            "number": local_digits(lang, chapter.number),
            "name": curriculum.chapter_name(lang, chapter_id),
            "detail": t(lang, "app.chapter_detail", count=count, practice=local_digits(lang, with_practice)) if with_practice
            else t(lang, "app.chapter_detail_tutor", count=count),
            "percent": percent,
            "percent_text": percent_text(lang, percent) if percent is not None else "",
            "here": chapter_id == here_chapter,
        })
    book_percent = average_percent(mastery, [topic for chapter in book.chapters for topic in CHAPTERS[chapter].topics])
    course = COURSES[MATH]
    return {
        "lang": lang,
        "title": f"{course.emoji} {course.name(lang)}",
        "grades_label": t(lang, "app.grade_label"),
        "grades": [{"id": option, "label": curriculum.GRADE_SHORT[option][0 if lang == "fa" else 1], "on": option == book.grade,
                    "mine": option == grade and not curriculum.is_level(place), "book": strip_book(option)}
                   for option in GRADES],
        "switch": switch_payload(lang, book),
        "book": {"id": book.id, "title": t(lang, "app.book_title"),
                 "text": t(lang, "app.book_detail", book=curriculum.book_name(lang, book.id),
                           count=local_digits(lang, len(book.chapters)))},
        "mastery": {"title": t(lang, "app.your_mastery"), "percent": book_percent,
                    "text": percent_text(lang, book_percent)} if book_percent is not None else None,
        "search": {"placeholder": t(lang, "app.search_placeholder"), "label": t(lang, "app.search_label")},
        "chapters_title": t(lang, "app.chapters"),
        "chapters": chapters,
        "labels": {"soon": t(lang, "app.chapter_soon"), "here": t(lang, "app.you_are_here")},
        # Admins: a question of each new kind, to try them before any grade's topics use them (demo.py).
        "demos": {"title": t(lang, "demo.title"),
                  "topics": [{"topic": topic, "label": curriculum.topic_name(lang, topic)} for topic in DEMO_MODULES]}
        if user_id in config.ADMIN_USER_IDS else None,
    }


# ------------------------------------------------------------
# A chapter (T2) and a topic (T3)
# ------------------------------------------------------------

def check_chapter(chapter_id: str) -> None:
    if chapter_id not in CHAPTERS:
        raise BadChange(f"Unknown chapter: {chapter_id!r}")


def chapter_title(lang: str, chapter_id: str) -> str:
    """"Chapter 5 · Functions" (the next chapter's button)."""
    return t(lang, "app.chapter_name", number=curriculum.chapter_number(lang, chapter_id),
             name=curriculum.chapter_name(lang, chapter_id))


def next_chapter(chapter_id: str) -> Optional[str]:
    chapters = BOOKS[CHAPTERS[chapter_id].book].chapters
    index = chapters.index(chapter_id)
    return chapters[index + 1] if index + 1 < len(chapters) else None


def chapter_payload(user_id: int, telegram_language: Optional[str], chapter_id: str, focus: str = "") -> Dict:
    """T2: the chapter's topics in order. With practice: mastery, the lesson, practice, the tutor. Without: the tutor
    and 🔔 Notify me for its practice. focus: a topic to highlight (from search)."""
    check_chapter(chapter_id)
    lang, _ = student_context(user_id, telegram_language)
    mastery = get_mastery(user_id)
    wanted = notify.topic_notices(user_id, MATH)
    chapter = CHAPTERS[chapter_id]
    book = BOOKS[chapter.book]
    topics = []
    for number, topic in enumerate(chapter.topics, 1):
        practice = curriculum.has_practice(topic)
        percent = (topic_percent(mastery, topic) or 0) if practice else None
        topics.append({
            "id": topic,
            "number": local_digits(lang, number),
            "name": curriculum.topic_name(lang, topic),
            "practice": practice,
            "percent": percent,
            "percent_text": percent_text(lang, percent) if percent is not None else "",
            "notified": topic in wanted,
            "focus": topic == focus,
        })
    with_practice = sum(1 for item in topics if item["practice"])
    count = local_digits(lang, len(topics))
    percent = average_percent(mastery, chapter.topics)
    following = next_chapter(chapter_id)
    return {
        "id": chapter_id,
        "book": book.id,
        "where": t(lang, "app.chapter_where", course=COURSES[MATH].name(lang), grade=curriculum.grade_name(lang, book.grade),
                   book=curriculum.book_name(lang, book.id), number=curriculum.chapter_number(lang, chapter_id)),
        "name": curriculum.chapter_name(lang, chapter_id),
        "detail": t(lang, "app.chapter_detail", count=count, practice=local_digits(lang, with_practice)) if with_practice
        else t(lang, "app.chapter_detail_tutor", count=count),
        "percent": percent,
        "percent_text": percent_text(lang, percent) if percent is not None else "",
        "topics": topics,
        "labels": {"lesson": t(lang, "app.btn_lesson"), "practice": t(lang, "app.btn_practice"),
                   "tutor": t(lang, "app.btn_ask"), "notify": t(lang, "app.btn_notify"), "notified": t(lang, "app.notified"),
                   "soon": t(lang, "app.practice_soon")},
        "note": t(lang, "app.tutor_note"),
        "next": {"id": following, "title": t(lang, "app.next_chapter"), "name": chapter_title(lang, following)} if following else None,
    }


def notify_topic(user_id: int, telegram_language: Optional[str], topic: str, chapter_id: str) -> Dict:
    """🔔 Notify me for a topic without practice yet; answers with the chapter."""
    check_chapter(chapter_id)
    if topic not in CHAPTERS[chapter_id].topics or curriculum.has_practice(topic):
        raise BadChange(f"Not a topic without practice in {chapter_id}: {topic!r}")
    notify.add_topic_notice(user_id, topic, language_of(user_id, telegram_language), MATH)
    return chapter_payload(user_id, telegram_language, chapter_id)


def topic_after(chapter_id: str, topic: str) -> Optional[Tuple[str, str]]:
    """(chapter, topic) after this one: the next in the chapter, else the next chapter's first."""
    topics = CHAPTERS[chapter_id].topics
    index = topics.index(topic)
    if index + 1 < len(topics):
        return chapter_id, topics[index + 1]
    following = next_chapter(chapter_id)
    return (following, CHAPTERS[following].topics[0]) if following else None


def topic_payload(user_id: int, telegram_language: Optional[str], topic: str, chapter_id: str = "") -> Dict:
    """T3, a topic with practice: mastery, the last five answers, practice, the lesson, the tutor, what the lesson
    covers and what comes after. chapter: the place it was opened from (else the student's own book's, else the
    first)."""
    if not curriculum.has_practice(topic):
        raise BadChange(f"No practice for topic {topic!r}")
    lang, place = student_context(user_id, telegram_language)
    places = curriculum.topic_places(topic, place)
    if chapter_id not in places:
        chapter_id = places[0]
    chapter = CHAPTERS[chapter_id]
    book = BOOKS[chapter.book]
    mastery = get_mastery(user_id)
    entry = curriculum.topic_mastery(mastery, topic)
    percent = topic_percent(mastery, topic) or 0
    difficulty = recommended_difficulty(entry.get("mastery", 0.0))
    lesson = get_topic_module(TOPIC_LEVEL[topic], topic).lesson()
    covers = lesson["covers"]
    after = topic_after(chapter_id, topic)
    after_payload = None
    if after:
        after_chapter, after_topic = after
        after_payload = {
            "chapter": after_chapter, "topic": after_topic, "practice": curriculum.has_practice(after_topic),
            "label": t(lang, "app.topic_numbered", number=local_digits(lang, CHAPTERS[after_chapter].topics.index(after_topic) + 1),
                       name=curriculum.topic_name(lang, after_topic)),
            "note": "" if curriculum.has_practice(after_topic) else t(lang, "app.practice_soon"),
        }
    return {
        "id": topic,
        "chapter": chapter_id,
        "where": t(lang, "app.topic_where", book=curriculum.book_name(lang, book.id),
                   chapter=curriculum.chapter_number(lang, chapter_id),
                   number=local_digits(lang, chapter.topics.index(topic) + 1)),
        "name": curriculum.topic_name(lang, topic),
        "percent": percent,
        "percent_text": percent_text(lang, percent),
        "recent": {"title": t(lang, "app.last_five"), "answers": list(entry.get("recent", "")),
                   "labels": {letter: t(lang, f"app.recent_{letter}") for letter in ("f", "s", "m")}},
        "practice": {"label": t(lang, "app.practice_go"),
                     # The difficulty without its colour dot ("🟡 Medium" → "Medium").
                     "note": t(lang, "app.practice_next_note", difficulty=difficulty_label(lang, difficulty).split(" ", 1)[-1])},
        "lesson": {"label": t(lang, "app.btn_lesson"), "note": t(lang, "app.lesson_note")},
        "tutor": {"label": t(lang, "app.btn_ask"), "note": t(lang, "app.ask_note")},
        "covers": {"title": t(lang, "app.in_this_lesson"), "points": t(lang, covers["key"]).split("\n"),
                   "formula": formula_text(lang, covers["formula"])},
        "after": {"title": t(lang, "app.after_this"), **after_payload} if after_payload else None,
    }


# ------------------------------------------------------------
# 🔎 Search (T4): the whole index once; the page searches as the student types
# ------------------------------------------------------------

def search_payload(user_id: int, telegram_language: Optional[str]) -> Dict:
    """Every chapter and topic place in the student's language (their own books first) and the folding rules
    (modules/math/curriculum.search_index), with the words the results use."""
    lang, place = student_context(user_id, telegram_language)
    index = curriculum.search_index(lang, place)
    index["lang"] = lang
    index["labels"] = {
        "placeholder": t(lang, "app.search_placeholder"), "label": t(lang, "app.search_label"),
        "practice": t(lang, "app.with_practice"), "tutor": t(lang, "app.tutor_only"), "chapter": t(lang, "app.chapter_hit"),
        "found": t(lang, "app.found"), "none": t(lang, "app.nothing_found"), "missing": t(lang, "app.not_found_ask"),
        "ask": t(lang, "app.btn_ask"),
    }
    return index


# ------------------------------------------------------------
# 📘 Learn
# ------------------------------------------------------------

def lesson_block(lang: str, block: List) -> Dict:
    """An intro block: [key, params, formula] and, since step 6, an optional figure. A key may be a content file's
    ("@<topic>.<name>", modules/math/content)."""
    key, params, formula = block[:3]
    return {"text": content.say(lang, key, {name: local_digits(lang, value) for name, value in params.items()}),
            "formula": formula_text(lang, formula) if formula else "",
            "figure": figures.shapes(block[3]) if len(block) > 3 and block[3] else None}


def example_payload(lang: str, example: Dict) -> Dict:
    return {
        "title": t(lang, "learn.example"),
        "prompt": t(lang, f"prompt.{example['prompt']}"),
        "formula": [formula_text(lang, line) for line in example["formula"]],
        "figure": figures.shapes(example["figure"]) if example.get("figure") else None,
        "solution_title": t(lang, "practice.solution"),
        "steps": steps_payload(lang, example["steps"]),
    }


def lesson_payload(user_id: int, telegram_language: Optional[str], topic: str) -> Dict:
    if topic not in TOPIC_LEVEL and not (topic in DEMO_LESSONS and user_id in config.ADMIN_USER_IDS):
        raise BadChange(f"Unknown topic: {topic!r}")
    lang, place = student_context(user_id, telegram_language)
    lesson = generator(topic).lesson()
    # Several worked examples since step 6 ("examples"); today's lessons have one ("example").
    examples = [example_payload(lang, example) for example in (lesson.get("examples") or [lesson["example"]])]
    return {
        "topic": topic,
        "title": t(lang, "learn.title", where=where_text(lang, place, topic)),
        "blocks": [lesson_block(lang, block) for block in lesson["intro"]],
        "example": examples[0],
        "examples": examples,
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


def option_payload(lang: str, index: int, option: Dict) -> Dict:
    """A multiple-choice option as the page shows it: its label and its formula, text or figure, never whether it is
    right."""
    shown: Dict = {"index": index, "label": answers.letter(lang, index)}
    if "formula" in option:
        shown["formula"] = formula_text(lang, option["formula"])
    elif "figure" in option:
        shown["figure"] = figures.shapes(option["figure"])
    else:
        key, params = option["text"]
        shown["text"] = t(lang, key, **params)
    return shown


def kind_payload(lang: str, question: Dict) -> Dict:
    """What a question of a new kind adds: its options (choice), or how to write the answer and the keypad's extra
    keys."""
    kind = answers.kind_of(question)
    if kind == "choice":
        return {"kind": kind, "pick": t(lang, "practice.pick"),
                "options": [option_payload(lang, i, option) for i, option in enumerate(question["options"])]}
    hint = question.get("format") or kind
    if hint == "value":
        return {"kind": kind}
    return {"kind": kind, "keys": answers.KEYS.get(kind, []),
            "format": {"text": t(lang, f"practice.format.{hint}"), "example": formula_text(lang, flow.answer_example(question))}}


def question_payload(lang: str, place: str, question: Dict, notice: Optional[Dict] = None) -> Dict:
    """The question as the page shows it: never its answer or its steps (only the hints asked for)."""
    tries = 1 if question.get("attempts") else 2
    two = answers.count(question) > 1
    shown = flow.hint_steps(question)
    return {
        **kind_payload(lang, question),
        "figure": figures.shapes(question["figure"]) if "figure" in question else None,
        "id": question["id"],
        "topic": question["topic"],
        "mode": question.get("mode", flow.AUTO),
        "where": where_text(lang, place, question["topic"]),
        "difficulty": difficulty_label(lang, question["difficulty"]),
        "difficulty_id": question["difficulty"],
        "tries": "" if answers.kind_of(question) == "choice" else t(lang, "app.tries_one" if tries == 1 else "app.tries_two"),
        "prompt": t(lang, f"prompt.{question['prompt']}"),
        "formula": [formula_text(lang, line) for line in question["formula"]],
        "two_answers": {"text": t(lang, "practice.two_answers"), "example": formula_text(lang, flow.TWO_ANSWERS_EXAMPLE)} if two else None,
        # A step's instruction without its formula, so without the colon that leads to it ("Factor it").
        "hints": [step_text(lang, f"step.{key}", params).rstrip(" :：") for key, params, _ in shown],
        "hints_left": len(shown) < len(question["steps"]),
        **other_modes(question),
        "notice": notice,
    }


def choice_result(lang: str, question: Dict) -> Dict:
    """A multiple-choice result: every option with which was right and which was picked, and why the pick was wrong."""
    right, picked = int(question["answer"]), question.get("picked")
    why = ""
    if picked is not None and picked != right and question["options"][picked].get("why"):
        key, params = question["options"][picked]["why"]
        why = t(lang, "practice.your_option", option=answers.letter(lang, picked), why=t(lang, key, **params))
    return {
        "right": right,
        "picked": picked,
        "text": t(lang, "practice.right_option", option=answers.letter(lang, right)),
        "why": why,
        "options": [option_payload(lang, i, option) for i, option in enumerate(question["options"])],
    }


def active(user_id: int, question_id: Optional[str] = None) -> Dict:
    """The student's active question (the private chat's), or QuestionOver. With an id, only that question."""
    question = flow.current_question(get_active_question(user_id, user_id))
    if question is None or (question_id is not None and question.get("id") != question_id):
        raise QuestionOver()
    return question


def check_topic(user_id: int, topic: str, mode: str = flow.AUTO) -> None:
    """A topic with practice, or for an admin a demonstration question of a new kind (demo.py)."""
    if topic not in TOPIC_LEVEL and not (topic in DEMO_MODULES and user_id in config.ADMIN_USER_IDS):
        raise BadChange(f"Unknown topic: {topic!r}")
    if mode != flow.AUTO and mode not in flow.MODE_DIFFICULTY:
        raise BadChange(f"Unknown mode: {mode!r}")


def new_question(user_id: int, telegram_language: Optional[str], topic: str, mode: str = flow.AUTO) -> Dict:
    """A new question (➡️ Next question, 🔽 Easier, 🔼 Harder). It replaces the active one without counting it,
    like the chat's ⏭ Skip, and typed text in the chat answers it from now on."""
    check_topic(user_id, topic, mode)
    lang, place = student_context(user_id, telegram_language)
    question = flow.make_question(user_id, topic, mode)
    flow.start(user_id, user_id, question)
    return {"question": question_payload(lang, place, question)}


def open_question(user_id: int, telegram_language: Optional[str], topic: str) -> Dict:
    """A topic's practice screen (▶️ Continue, a topic, the suggestion): the unfinished question if it is in this
    topic (from the chat or the app, with the tries and hints it has), else a new one."""
    check_topic(user_id, topic)
    try:
        question = active(user_id)
    except QuestionOver:
        question = None
    if question is None or question.get("topic") != topic:
        return new_question(user_id, telegram_language, topic)
    return {"question": question_payload(*student_context(user_id, telegram_language), question)}


def answer(user_id: int, telegram_language: Optional[str], question_id: str, text: str) -> Dict:
    """Judge an answer with the chat's rules. "status": "unreadable" (no try used), "retry" (one more try) or
    "done" (with the result)."""
    question = active(user_id, question_id)
    lang, place = student_context(user_id, telegram_language)
    if answers.kind_of(question) == "choice" and answers.readable(question, text):
        question["picked"] = int(answers.clean(text))
    verdict = flow.judge(question, text)
    if verdict == flow.UNREADABLE:
        notice = {"kind": "info", "text": t(lang, "practice.unreadable"),
                  "formula": formula_text(lang, flow.answer_example(question))}
        return {"status": "unreadable", "question": question_payload(lang, place, question, notice)}
    if verdict == flow.RETRY:
        if not flow.count_try(user_id, user_id, question):
            raise QuestionOver()
        notice = {"kind": "wrong", "text": t(lang, "practice.try_again"), "formula": ""}
        return {"status": "retry", "question": question_payload(lang, place, question, notice)}
    return {"status": "done", "result": finish(user_id, lang, place, question, verdict)}


def hint(user_id: int, telegram_language: Optional[str], question_id: str) -> Dict:
    """💡 Hint: one more step's instruction. The count stays in the stored question."""
    question = active(user_id, question_id)
    if not flow.add_hint(user_id, user_id, question):
        raise QuestionOver()
    return {"question": question_payload(*student_context(user_id, telegram_language), question)}


def give_up(user_id: int, telegram_language: Optional[str], question_id: str) -> Dict:
    """💡 Show solution: the question ends as missed."""
    question = active(user_id, question_id)
    lang, place = student_context(user_id, telegram_language)
    return {"status": "done", "result": finish(user_id, lang, place, question, flow.MISSED)}


def finish(user_id: int, lang: str, place: str, question: Dict, outcome: str) -> Dict:
    """Count the result once (or QuestionOver), then everything the result screen shows."""
    counted = flow.finish(user_id, user_id, question, outcome)
    if counted is None:
        raise QuestionOver()
    before, after = counted
    today = utc_today()
    activity = days_active(user_id, today - timedelta(days=STREAK_LOOKBACK_DAYS))
    done = activity.get(today, 0)
    choice = answers.kind_of(question) == "choice"
    if choice and outcome != flow.MISSED:
        headline = t(lang, "practice.correct")  # it counts like a second try, but it was right the first time
    elif outcome == flow.SECOND_TRY and not question.get("attempts") and question.get("hints"):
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
        "question": {key: value for key, value in question_payload(lang, place, question).items()
                     if key in ("topic", "mode", "where", "difficulty", "difficulty_id", "prompt", "formula", "easier",
                                "harder", "figure", "kind")},
        "choice": choice_result(lang, question) if choice else None,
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

