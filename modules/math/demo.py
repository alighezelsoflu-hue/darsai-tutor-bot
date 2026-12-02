"""Demonstration questions for the new question kinds (Mini App step 6, batch 0): one generator per kind, so the owner
can try each kind in the chat and the app before any grade's topics use it. Admins only (ADMIN_USER_IDS): the chat's
/demo and the app's Math room show them; they are in no list, no progress and no ▶️ Continue.

Each generator returns a question like the topics' (topics.TOPIC_MODULES), plus its kind's fields (answers.py). A
choice's options come right one first; practice_flow.make_question shuffles them once and stores that order.
"""

import random
from fractions import Fraction
from typing import Dict, List

from .shared import number_step, poly_text

LEVEL = "high_school"  # where an admin's demo answers are counted (no list shows them)

# (فارسی, English)
NAMES = {
    "demo_choice": ("🧪 نمونه: چندگزینه‌ای", "🧪 Demo: multiple choice"),
    "demo_graphs": ("🧪 نمونه: انتخاب نمودار", "🧪 Demo: pick the graph"),
    "demo_interval": ("🧪 نمونه: بازه و نامعادله", "🧪 Demo: intervals"),
    "demo_set": ("🧪 نمونه: مجموعه", "🧪 Demo: sets"),
    "demo_point": ("🧪 نمونه: نقطه", "🧪 Demo: a point"),
    "demo_angle": ("🧪 نمونه: زاویه", "🧪 Demo: angles"),
    "demo_limit": ("🧪 نمونه: بی‌نهایت و «ندارد»", "🧪 Demo: ∞ and \"none\""),
    "demo_figure": ("🧪 نمونه: شکل", "🧪 Demo: a figure"),
}


def _question(topic: str, difficulty: str, **fields) -> Dict:
    return {"level": LEVEL, "topic": topic, "difficulty": difficulty, **fields}


def _fraction(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


# ------------------------------------------------------------
# choice: a derivative, with options from typical mistakes
# ------------------------------------------------------------

def choice(difficulty: str = "medium") -> Dict:
    a = random.randint(2, 5 if difficulty == "easy" else 9)
    b = random.choice([n for n in range(-9, 10) if n not in (0, 1, -1)])
    c = random.randint(1, 9) if difficulty != "easy" else 0
    f = poly_text((a, 2), (b, 1), (c, 0))
    right = poly_text((2 * a, 1), (b, 0))
    options = [
        {"formula": right},
        {"formula": poly_text((a, 1), (b, 0)), "why": ["mistake.power_factor", {}]},
        {"formula": poly_text((2 * a, 2), (b, 0)), "why": ["mistake.power_kept", {}]},
        {"formula": poly_text((2 * a, 1), (b + c, 0)) if c else poly_text((2 * a, 1)), "why": ["mistake.constant_kept" if c else "mistake.term_dropped", {}]},
    ]
    return _question("demo_choice", difficulty if difficulty in ("easy", "hard") else "medium",
                     kind="choice", prompt="derivative", formula=[f"f(x) = {f}", "f'(x) = ?"], options=options, answer="0",
                     steps=[["power_rule", {}, "(x^n)' = n·x^(n-1)"], ["each_term", {}, f"f'(x) = {right}"]])


# ------------------------------------------------------------
# choice with graphs: which graph is y = x^2 + k?
# ------------------------------------------------------------

def _parabola(expression: str) -> Dict:
    return {"items": [{"function": expression, "from": -4, "to": 4}], "box": [-4.5, 4.5, -8, 8]}


def graphs(difficulty: str = "medium") -> Dict:
    k = random.choice([2, 3, 4])
    up = random.choice([True, False])
    shift = f"x^2 + {k}" if up else f"x^2 - {k}"
    options = [
        {"figure": _parabola(shift)},
        {"figure": _parabola(f"x^2 - {k}" if up else f"x^2 + {k}"), "why": ["mistake.shift_direction", {}]},
        {"figure": _parabola(f"(x - {k})^2" if up else f"(x + {k})^2"), "why": ["mistake.shift_sideways", {}]},
        {"figure": _parabola(f"-x^2 + {k}" if up else f"-x^2 - {k}"), "why": ["mistake.reflected", {}]},
    ]
    return _question("demo_graphs", "medium", kind="choice", prompt="which_graph", formula=[f"y = {shift}"],
                     options=options, answer="0",
                     steps=[["graph_shift_up" if up else "graph_shift_down", {"n": k}, f"y = {shift}"]])


# ------------------------------------------------------------
# interval: a linear or quadratic inequality
# ------------------------------------------------------------

def interval(difficulty: str = "medium") -> Dict:
    if difficulty == "hard":
        r1, r2 = sorted(random.sample([n for n in range(-6, 7)], 2))
        less = random.choice([True, False])
        b, c = -(r1 + r2), r1 * r2
        sign = "<" if less else ">"
        formula = f"{poly_text((1, 2), (b, 1), (c, 0))} {sign} 0"
        answer = f"({r1}, {r2})" if less else f"(-inf, {r1}) U ({r2}, inf)"
        shown = f"{r1} < x < {r2}" if less else f"x < {r1} or x > {r2}"
        steps = [["factor", {}, f"({poly_text((1, 1), (-r1, 0))})({poly_text((1, 1), (-r2, 0))}) {sign} 0"],
                 ["sign_chart", {}, shown]]
        return _question("demo_interval", "hard", kind="interval", prompt="inequality", formula=[formula],
                         answer=answer, steps=steps)
    a = random.randint(2, 6) * (random.choice([1, -1]) if difficulty == "medium" else 1)
    x0 = random.randint(-6, 6)
    b = random.randint(1, 9)
    c = a * x0 + b
    strict = random.choice([True, False])
    sign = ">" if strict else "≥"
    formula = f"{poly_text((a, 1), (b, 0))} {sign} {c}"
    flipped = {">": "<", "≥": "≤"}[sign] if a < 0 else sign
    answer = {">": f"({x0}, inf)", "≥": f"[{x0}, inf)", "<": f"(-inf, {x0})", "≤": f"(-inf, {x0}]"}[flipped]
    steps = [number_step(b, f"{poly_text((a, 1))} {sign} {c - b}")]
    steps.append(["divide_flip", {}, f"x {flipped} {x0}"] if a < 0 else ["divide", {"n": a}, f"x {flipped} {x0}"])
    return _question("demo_interval", difficulty if difficulty == "easy" else "medium", kind="interval", prompt="inequality",
                     formula=[formula], answer=answer, steps=steps)


# ------------------------------------------------------------
# set: a union or an intersection
# ------------------------------------------------------------

def sets(difficulty: str = "medium") -> Dict:
    pool = list(range(1, 13))
    first = sorted(random.sample(pool, 4))
    second = sorted(random.sample(pool, 4))
    union = difficulty == "easy" or random.choice([True, False])
    result = sorted(set(first) | set(second)) if union else sorted(set(first) & set(second))
    sign = "∪" if union else "∩"
    shown = "{" + ", ".join(map(str, result)) + "}" if result else "∅"
    return _question("demo_set", difficulty if difficulty in ("easy", "hard") else "medium", kind="set",
                     prompt="set_operation",
                     formula=["A = {" + ", ".join(map(str, first)) + "}", "B = {" + ", ".join(map(str, second)) + "}",
                              f"A {sign} B = ?"],
                     answer=shown, steps=[["union_members" if union else "intersection_members", {}, f"A {sign} B = {shown}"]])


# ------------------------------------------------------------
# point: a parabola's vertex
# ------------------------------------------------------------

def point(difficulty: str = "medium") -> Dict:
    a = 1 if difficulty == "easy" else random.choice([1, 2, -1, -2])
    h, k = random.randint(-5, 5), random.randint(-9, 9)
    b, c = -2 * a * h, a * h * h + k
    formula = f"y = {poly_text((a, 2), (b, 1), (c, 0))}"
    return _question("demo_point", difficulty if difficulty in ("easy", "hard") else "medium", kind="point", prompt="vertex",
                     formula=[formula], answer=f"({h}, {k})",
                     steps=[["vertex_x", {}, f"x = -b/(2a) = {h}"], ["vertex_y", {}, f"y = {k}"],
                            ["so", {}, f"({h}, {k})"]])


# ------------------------------------------------------------
# angle: the solutions of sin x, cos x or tan x = a value in [0, 2π)
# ------------------------------------------------------------

ANGLES = {
    ("sin", "1/2"): "π/6, 5π/6", ("sin", "√3/2"): "π/3, 2π/3", ("sin", "√2/2"): "π/4, 3π/4",
    ("cos", "1/2"): "π/3, 5π/3", ("cos", "√3/2"): "π/6, 11π/6", ("cos", "√2/2"): "π/4, 7π/4",
    ("tan", "1"): "π/4, 5π/4", ("tan", "√3"): "π/3, 4π/3",
}


def angle(difficulty: str = "medium") -> Dict:
    (function, value), answer = random.choice(list(ANGLES.items()))
    return _question("demo_angle", "medium", kind="angle", unit="rad", prompt="trig_solutions",
                     formula=[f"{function} x = {value}", "0 ≤ x < 2π"], answer=answer,
                     steps=[["unit_circle", {}, f"x = {answer}"]])


# ------------------------------------------------------------
# value with ±∞ and "none": the limit of 1/(x − a)
# ------------------------------------------------------------

def limit(difficulty: str = "medium") -> Dict:
    a = random.randint(1, 6)
    side = random.choice(["+", "-", ""])
    arrow = f"x→{a}{'⁺' if side == '+' else '⁻' if side == '-' else ''}"
    answer = {"+": "+inf", "-": "-inf", "": "none"}[side]
    step = ["limit_sides", {}, f"x→{a}⁻: −∞,  x→{a}⁺: +∞"] if not side else ["limit_small_denominator", {}, f"1/(x - {a}) → {'+∞' if side == '+' else '−∞'}"]
    return _question("demo_limit", "medium", prompt="limit", format="limit", example="+∞",
                     formula=[f"lim ({arrow}) 1/(x - {a})"], answer=answer, steps=[step])


# ------------------------------------------------------------
# value with a figure: a triangle's third angle
# ------------------------------------------------------------

def triangle(angles=()) -> Dict:
    """Triangle ABC, its corners named outside it, and (optionally) its three angles' labels inside, e.g. ("50°",
    "60°", "x")."""
    items = [
        {"polygon": [[0, 0], [6, 0], [2.2, 3.6]]},
        {"point": [0, 0]}, {"point": [6, 0]}, {"point": [2.2, 3.6]},
        {"label": "A", "at": [-0.35, -0.45]}, {"label": "B", "at": [6.35, -0.45]}, {"label": "C", "at": [2.2, 3.95]},
    ]
    for label, at in zip(angles, ([1.1, 0.35], [4.9, 0.35], [2.3, 2.7])):
        items.append({"label": label, "at": at})
    return {"equal": True, "axes": False, "items": items}


def _triangle_question(first: int, second: int) -> Dict:
    third = 180 - first - second
    return {"prompt": "triangle_angle", "formula": [f"A = {first}°, B = {second}°"], "figure": triangle((f"{first}°", f"{second}°", "x")),
            "answer": str(third),
            "steps": [["angle_sum", {}, f"{first}° + {second}° + x = 180°"], number_step(first + second, f"x = {third}")]}


def figure(difficulty: str = "medium") -> Dict:
    return _question("demo_figure", "easy", **_triangle_question(random.randint(35, 80), random.randint(35, 80)))


def figure_lesson() -> Dict:
    """A lesson with a figure in its intro and two worked examples (the lesson format of step 6)."""
    examples = [_triangle_question(50, 60), _triangle_question(35, 90)]
    for example in examples:
        del example["answer"]
    return {"level": LEVEL, "topic": "demo_figure",
            "covers": None,
            "intro": [["@demo_figure.idea", {}, "A + B + C = 180°", triangle()],
                      ["@demo_figure.check", {}, ""]],
            "example": examples[0], "examples": examples}


def lesson_stub(topic: str) -> Dict:
    """Most demos have no lesson of their own."""
    return {"level": LEVEL, "topic": topic, "covers": None, "intro": [], "example": None, "examples": []}


class _Generator:
    """A demo as a topic module (practice() and lesson())."""

    def __init__(self, topic: str, make, lesson=None):
        self.topic, self._make, self._lesson = topic, make, lesson

    def practice(self, difficulty: str = "medium") -> Dict:
        return self._make(difficulty)

    def lesson(self) -> Dict:
        return self._lesson() if self._lesson else lesson_stub(self.topic)


DEMO_MODULES = {
    topic: _Generator(topic, make) for topic, make in (
        ("demo_choice", choice), ("demo_graphs", graphs), ("demo_interval", interval), ("demo_set", sets),
        ("demo_point", point), ("demo_angle", angle), ("demo_limit", limit),
    )
}
DEMO_MODULES["demo_figure"] = _Generator("demo_figure", figure, figure_lesson)
# The demos with a lesson of their own (the others have none).
DEMO_LESSONS = ("demo_figure",)
