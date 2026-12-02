"""Grades and streams (Mini App step 5): the school year a student is in, and for 11th and 12th their stream.

No imports, so modules/student.py, modules/math/shared.py and the curriculum map (modules/math/curriculum.py) can
all use it. The names students see are in the curriculum map.

A grade choice is what the student picks (setup, ⚙️ Settings, the app): the grade, with the stream for 11th and
12th ("g11-math"). It is stored as two columns in darsai_student (grade, stream), and the old level is written
with it (GRADE_LEVEL), so everything that reads the level keeps working.
"""

from typing import Optional, Tuple

GRADES = ("g7", "g8", "g9", "g10", "g11", "g12", "uni")
STREAMS = ("math", "exp")
# The grades whose books differ by stream.
STREAM_GRADES = ("g11", "g12")
# The level each grade belongs to (the four groups before grades).
GRADE_LEVEL = {
    "g7": "middle_school", "g8": "middle_school", "g9": "middle_school",
    "g10": "high_school", "g11": "high_school",
    "g12": "pre_college",
    "uni": "university",
}
# What the student picks, in the order the buttons show them.
CHOICES = ("g7", "g8", "g9", "g10", "g11-math", "g11-exp", "g12-math", "g12-exp", "uni")
# The grade a level's lists start from when the student hasn't given their grade (the room's first book).
LEVEL_GRADE = {"middle_school": "g7", "high_school": "g10", "pre_college": "g12", "university": "uni"}


def split_choice(choice: str) -> Tuple[str, Optional[str]]:
    """"g11-math" → ("g11", "math"); "g10" → ("g10", None). ValueError for anything else."""
    if choice not in CHOICES:
        raise ValueError(f"Unknown grade choice: {choice!r}")
    grade, _, stream = choice.partition("-")
    return grade, stream or None


def choice_of(grade: Optional[str], stream: Optional[str]) -> Optional[str]:
    """The choice for a stored grade and stream, or None (no grade yet, or a grade that needs a stream without one)."""
    if grade in STREAM_GRADES:
        choice = f"{grade}-{stream}"
        return choice if choice in CHOICES else None
    return grade if grade in GRADES else None


def grades_of_level(level: str) -> Tuple[str, ...]:
    return tuple(grade for grade in GRADES if GRADE_LEVEL[grade] == level)
