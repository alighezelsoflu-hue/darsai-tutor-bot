"""📘 Learn: a short lesson per topic, with a worked example, then Practice or Ask the tutor about it.

Routes (after "c:math:learn" in the callback data; plain "learn" from older buttons works too):
    learn            the practice topics of the student's grade (or level)
    learn:<topic>    the lesson
"""

import asyncio
from typing import Dict, List

import config
from modules.i18n import local_digits
from modules.math import content, curriculum
from modules.math.demo import DEMO_LESSONS
from modules.math.shared import get_user_place
from modules.math.topics import TOPIC_LEVEL, generator

from .core import Screen
from .practice import MATH, back_button, formulas, owner_line, solution_text, topic_name, where


def lesson_text(screen: Screen, lesson: Dict, place: str) -> str:
    parts = [owner_line(screen) + screen.t("learn.title", where=where(screen, place, lesson["topic"]))]
    for block in lesson["intro"]:
        key, params, formula = block[:3]
        prose = content.say(screen.lang, key, {name: local_digits(screen.lang, value) for name, value in params.items()})
        parts.append(prose + ("\n" + formulas(screen, [formula]) if formula else ""))
    # Several worked examples since step 6 ("examples"); today's lessons have one ("example").
    for example in lesson.get("examples") or [lesson["example"]]:
        parts.append(
            screen.t("learn.example") + "\n"
            + screen.t(f"prompt.{example['prompt']}") + "\n"
            + formulas(screen, example["formula"])
        )
        parts.append(solution_text(screen, example))
    return "\n\n".join(parts)


def lesson_figures(lesson: Dict) -> List[Dict]:
    """The lesson's figures (intro blocks, then examples), sent as pictures after its text in the chat."""
    found = [block[3] for block in lesson["intro"] if len(block) > 3 and block[3]]
    return found + [example["figure"] for example in lesson.get("examples") or [] if example.get("figure")]


async def show_topics(screen: Screen) -> None:
    place = await asyncio.to_thread(get_user_place, screen.chat_id, screen.user_id)
    topics = curriculum.place_topics(place)
    text = owner_line(screen) + screen.t("learn.topics", where=where(screen, place))
    rows = [[screen.button(topic_name(screen, topic), *MATH, "learn", topic)] for topic in topics]
    rows.append([back_button(screen)])
    await screen.show(text, screen.keyboard(rows))


async def show_lesson(screen: Screen, topic: str) -> None:
    lesson = generator(topic).lesson()
    place = await asyncio.to_thread(get_user_place, screen.chat_id, screen.user_id)
    s = screen
    pictures = lesson_figures(lesson)
    if pictures:
        from modules.math import figure_png, figures  # Pillow only when a lesson has a figure
        for description in pictures:
            await s.send_photo(await asyncio.to_thread(lambda d=description: figure_png.png(figures.shapes(d))), "")
    await s.show(lesson_text(s, lesson, place), s.keyboard([
        [s.button(s.t("btn.practice_topic"), *MATH, "prac", "n", topic), s.button(s.t("btn.tutor"), *MATH, "tutor", topic)],
        [s.button(s.t("btn.learn_topics"), *MATH, "learn"), back_button(s)],
    ]))


async def learn_route(screen: Screen, args: List[str]) -> None:
    if args and (args[0] in TOPIC_LEVEL or (args[0] in DEMO_LESSONS and screen.user_id in config.ADMIN_USER_IDS)):
        await show_lesson(screen, args[0])
    else:
        await show_topics(screen)
