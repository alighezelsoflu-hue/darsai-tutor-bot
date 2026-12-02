"""🎓 The grade question (Mini App step 5): the nine grade choices as buttons, and the one-time question for students
who set up before grades existed.

The choices come from modules/math/grades.CHOICES, their names from the curriculum map. Setup (su:v:<choice>),
⚙️ Settings (set:lvl:<choice>) and the one-time question (gr:<choice>:<then>, ui/home.grade_route) all show them.

A set-up student without a grade gets the question once, in place of the screen they asked for, when they send
/start, press 🏠 Menu or open 📐 Math, in private chats only (needed()). Their answer opens that screen. Answering in
the app counts too.
"""

from typing import Dict, List, Optional, Tuple

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from modules.math.curriculum import choice_name
from modules.math.grades import choice_of

from .core import Screen

# The buttons' rows: the three middle-school grades, 10th, 11th's two streams, 12th's two streams, university.
ROWS = (("g7", "g8", "g9"), ("g10",), ("g11-math", "g11-exp"), ("g12-math", "g12-exp"), ("uni",))
# Where the one-time question came from, so the answer opens it: home, or 📐 Math.
HOME, MATH_HUB = "h", "m"


def grade_rows(screen: Screen, *route: str, current: Optional[str] = None) -> List[List[InlineKeyboardButton]]:
    """The nine choices, each button's route being route + the choice (+ ✓ on the current one)."""
    return [[screen.button(choice_name(screen.lang, choice) + (" ✓" if choice == current else ""), *route, choice)
             for choice in row] for row in ROWS]


def needed(screen: Screen, student: Dict) -> bool:
    """A set-up student without a grade, in a private chat."""
    return screen.private and student["setup_done"] and choice_of(student.get("grade"), student.get("stream")) is None


def question_view(screen: Screen, then: str) -> Tuple[str, InlineKeyboardMarkup]:
    rows = [[screen.button(choice_name(screen.lang, choice), "gr", choice, then) for choice in row] for row in ROWS]
    return screen.t("grade.ask"), screen.keyboard(rows)
