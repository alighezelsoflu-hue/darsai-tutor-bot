from typing import Optional

from modules.courses import tutor_prompt

from . import curriculum


def math_tutor_prompt(level: str = "high_school", topic: str = "math", language: str = "English",
                      place: Optional[str] = None) -> str:
    """The Math tutor's system prompt. Its rules are in modules/courses.py with the other courses.

    With the student's place (their grade choice, or their level: shared.get_user_place) the prompt names their
    grade and stream; a topic of the curriculum map is named with its books and chapters, and the tutor is asked to
    teach it the way the student's textbook does."""
    line = curriculum.topic_line(topic, place)
    return tutor_prompt(
        "math", level, topic, language,
        student_line=curriculum.student_line(place) if place else None,
        topic_line=line,
        extra_rules=(curriculum.TEXTBOOK_RULE,) if line else (),
    )
