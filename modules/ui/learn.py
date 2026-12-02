"""📘 Learn: a short lesson per topic, with a worked example, then Practice or Ask the tutor about it.

Routes (after "c:math:learn" in the callback data; plain "learn" from older buttons works too):
    learn            the practice topics of the student's grade (or level)
    learn:<topic>    the lesson
"""

import asyncio
from typing import Dict, List

from modules.i18n import local_digits
from modules.math import curriculum
from modules.math.shared import get_user_place
from modules.math.topics import TOPIC_LEVEL, get_topic_module

from .core import Screen
from .practice import MATH, back_button, formulas, owner_line, solution_text, topic_name, where


def lesson_text(screen: Screen, lesson: Dict, place: str) -> str:
    parts = [owner_line(screen) + screen.t("learn.title", where=where(screen, place, lesson["topic"]))]
    for key, params, formula in lesson["intro"]:
        prose = screen.t(key, **{name: local_digits(screen.lang, value) for name, value in params.items()})
        parts.append(prose + ("\n" + formulas(screen, [formula]) if formula else ""))
    example = lesson["example"]
    parts.append(
        screen.t("learn.example") + "\n"
        + screen.t(f"prompt.{example['prompt']}") + "\n"
        + formulas(screen, example["formula"])
    )
    parts.append(solution_text(screen, example))
    return "\n\n".join(parts)


async def show_topics(screen: Screen) -> None:
    place = await asyncio.to_thread(get_user_place, screen.chat_id, screen.user_id)
    topics = curriculum.place_topics(place)
    text = owner_line(screen) + screen.t("learn.topics", where=where(screen, place))
    rows = [[screen.button(topic_name(screen, topic), *MATH, "learn", topic)] for topic in topics]
    rows.append([back_button(screen)])
    await screen.show(text, screen.keyboard(rows))


async def show_lesson(screen: Screen, topic: str) -> None:
    lesson = get_topic_module(TOPIC_LEVEL[topic], topic).lesson()
    place = await asyncio.to_thread(get_user_place, screen.chat_id, screen.user_id)
    s = screen
    await s.show(lesson_text(s, lesson, place), s.keyboard([
        [s.button(s.t("btn.practice_topic"), *MATH, "prac", "n", topic), s.button(s.t("btn.tutor"), *MATH, "tutor", topic)],
        [s.button(s.t("btn.learn_topics"), *MATH, "learn"), back_button(s)],
    ]))


async def learn_route(screen: Screen, args: List[str]) -> None:
    if args and args[0] in TOPIC_LEVEL:
        await show_lesson(screen, args[0])
    else:
        await show_topics(screen)
