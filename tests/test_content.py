"""Mini App step 6: the content-quality harness. Every generator (the topics' and the demonstrations') is sampled
SAMPLES times per difficulty with fixed seeds (so a failure can be repeated), and each question is checked:

- its answer is right by its own kind's checker, and right again by a second, independent way (the equation with the
  answer put back, a numeric derivative, the limit approached numerically, the sets worked out again, …);
- nothing degenerate: no "+ -" or "−0" in a formula, no huge numbers, four different options with one right;
- every text it uses exists in both languages, step params are positive integers, the last step's formula shows the
  answer, and the whole question survives a JSON round trip;
- a question takes under MAX_MS to make on average.

The content files (modules/math/content) get the i18n checks: both languages, the same {placeholders}, and the
Persian rules. And they are imported lazily: starting the bot imports none of them.
"""

import json
import math
import os
import random
import re
import string
import subprocess
import sys
import time
import unittest
from fractions import Fraction
from pathlib import Path

from modules.i18n import STRINGS
from modules.math import answers, content, figures
from modules.math import practice_flow as flow
from modules.math.demo import DEMO_MODULES
from modules.math.shared import Expression
from modules.math.topics import TOPIC_MODULES

ROOT = Path(__file__).resolve().parent.parent
# 200 in CI; CONTENT_SAMPLES=20 makes a quick local run.
SAMPLES = int(os.environ.get("CONTENT_SAMPLES", "200"))
MAX_MS = 5
DIFFICULTIES = ("easy", "medium", "hard")
GENERATORS = {**{topic: module for (_, topic), module in TOPIC_MODULES.items()}, **DEMO_MODULES}
POINTS = (-2.3, -0.7, 0.4, 1.9, 3.1)


def value_of(text: str) -> float:
    return answers.constant(text)


def both_sides(equation: str):
    left, right = equation.split("=")
    return Expression(left), Expression(right)


def close(a, b, tolerance=1e-6):
    return abs(a - b) <= tolerance * max(1.0, abs(a), abs(b))


# ------------------------------------------------------------
# The second, independent check, by what the question asks
# ------------------------------------------------------------

def check_solve(q):
    left, right = both_sides(q["formula"][0])
    for part in answers._value_parts(q["answer"]):
        x = value_of(part)
        assert close(left(x), right(x)), f"x = {x} doesn't satisfy {q['formula'][0]}"


def check_evaluate(q):
    function = Expression(q["formula"][0].split("=", 1)[1])
    at = value_of(re.match(r"f\((.+)\)", q["formula"][1]).group(1))
    assert close(function(at), value_of(q["answer"])), q


def derivative(function: Expression, x: float, h: float = 1e-4) -> float:
    return (function(x + h) - function(x - h)) / (2 * h)


def check_derivative(q):
    function = Expression(q["formula"][0].split("=", 1)[1])
    expected = q["options"][int(q["answer"])]["formula"] if answers.kind_of(q) == "choice" else q["answer"]
    result = Expression(expected)
    for x in POINTS:
        assert close(derivative(function, x), result(x), 1e-4), (q["formula"], expected)


def inequality(formula: str):
    """The inequality as a test of x (both sides parsed once)."""
    for sign, test in (("≥", lambda a, b: a >= b), ("≤", lambda a, b: a <= b), (">", lambda a, b: a > b), ("<", lambda a, b: a < b)):
        if sign in formula:
            left, right = (Expression(side) for side in formula.split(sign))
            return lambda x: test(left(x), right(x))
    raise AssertionError(f"No inequality in {formula}")


def check_inequality(q):
    holds = inequality(q["formula"][0])
    spans = answers.intervals(q["answer"])
    ends = [end for low, _, high, _ in spans for end in (low, high) if math.isfinite(end)]
    for i in range(-100, 101):
        x = i / 5 + 0.013
        if any(abs(x - end) < 1e-3 for end in ends):
            continue
        inside = any((low < x or (low == x and lc)) and (x < high or (x == high and hc)) for low, lc, high, hc in spans)
        assert inside == holds(x), (q["formula"], q["answer"], x)
    for end in ends:  # the ends: included exactly when the inequality holds there
        inside = any((low < end < high) or (low == end and lc) or (high == end and hc) for low, lc, high, hc in spans)
        assert inside == holds(end), (q["formula"], q["answer"], end)


def check_sets(q):
    first = {int(n) for n in re.findall(r"-?\d+", q["formula"][0].split("=", 1)[1])}
    second = {int(n) for n in re.findall(r"-?\d+", q["formula"][1].split("=", 1)[1])}
    expected = first | second if "∪" in q["formula"][2] else first & second
    assert {int(m[1]) for m in answers.members(q["answer"])} == expected, q


def check_vertex(q):
    function = Expression(q["formula"][0].split("=", 1)[1])
    h, k = answers.coordinates(q["answer"])
    assert abs(derivative(function, h)) < 1e-4 and close(function(h), k), q


TRIG = {"sin": math.sin, "cos": math.cos, "tan": math.tan}


def check_trig(q):
    name, value = q["formula"][0].split(" x = ")
    target, f = value_of(value), TRIG[name]
    found = answers.angles(q["answer"])
    assert all(0 <= x < 2 * math.pi and close(f(x), target) for x in found), q
    # Every solution in [0, 2π): count where f - target changes sign (tan's jumps at its asymptotes excluded).
    steps, count = 2400, 0
    for i in range(steps):
        a, b = 2 * math.pi * i / steps, 2 * math.pi * (i + 1) / steps
        fa, fb = f(a) - target, f(b) - target
        if fa == 0 or (fa < 0 < fb or fb < 0 < fa) and abs(fa - fb) < 1:
            count += 1
    assert count == len(found), (q["formula"], found, count)


def check_limit(q):
    point = int(re.search(r"x→(\d+)", q["formula"][0]).group(1))
    function = Expression(q["formula"][0].split(")", 1)[1])
    right, left = function(point + 1e-7), function(point - 1e-7)
    side = "⁺" if "⁺" in q["formula"][0] else "⁻" if "⁻" in q["formula"][0] else ""
    expected = {"⁺": "+inf" if right > 1e6 else "-inf", "⁻": "+inf" if left > 1e6 else "-inf",
                "": "none" if (right > 0) != (left > 0) else ("+inf" if right > 0 else "-inf")}[side]
    assert answers.value_match(expected, q["answer"]), q


def check_triangle(q):
    first, second = (int(n) for n in re.findall(r"(\d+)°", q["formula"][0]))
    assert first + second + int(q["answer"]) == 180 and int(q["answer"]) > 0, q


def check_graph(q):
    target = Expression(q["formula"][0].split("=", 1)[1])
    shown = Expression(q["options"][int(q["answer"])]["figure"]["items"][0]["function"])
    assert all(close(target(x), shown(x)) for x in POINTS), q
    for index, option in enumerate(q["options"]):
        if index != int(q["answer"]):
            other = Expression(option["figure"]["items"][0]["function"])
            assert not all(close(target(x), other(x)) for x in POINTS), "a wrong graph shows the same function"


INDEPENDENT = {
    "solve": check_solve, "evaluate": check_evaluate, "derivative": check_derivative, "inequality": check_inequality,
    "set_operation": check_sets, "vertex": check_vertex, "trig_solutions": check_trig, "limit": check_limit,
    "triangle_angle": check_triangle, "which_graph": check_graph,
}


# ------------------------------------------------------------
# The rules every question follows
# ------------------------------------------------------------

DEGENERATE = re.compile(r"\+ -|- -|\+ \+|[−-]0(?![.\d])|/\s*0(?![.\d])|\b1x\b|\b0x\b")


def check_question(test: unittest.TestCase, topic: str, q: dict) -> None:
    test.assertEqual(json.loads(json.dumps(q)), q, "a JSON round trip")
    test.assertEqual(q["topic"], topic)
    test.assertIn(q["difficulty"], DIFFICULTIES)
    kind = answers.kind_of(q)
    test.assertIn(kind, answers.KINDS)
    for lang in ("en", "fa"):
        test.assertIn(f"prompt.{q['prompt']}", STRINGS[lang])
        if q.get("format"):
            test.assertIn(f"practice.format.{q['format']}", STRINGS[lang])
    for line in q["formula"]:
        test.assertIsNone(DEGENERATE.search(line), f"{topic}: {line}")
        test.assertTrue(all(abs(int(n)) < 10 ** 6 for n in re.findall(r"\d+", line)), f"{topic}: huge numbers in {line}")
    test.assertTrue(answers.readable(q, q["answer"]) and answers.correct(q, q["answer"]), f"{topic}: its own answer")
    if kind == "choice":
        test.assertEqual(len(q["options"]), answers.CHOICES)
        test.assertTrue(0 <= int(q["answer"]) < answers.CHOICES)
        shown = [json.dumps(option.get("formula") or option.get("figure") or option.get("text"), sort_keys=True) for option in q["options"]]
        test.assertEqual(len(set(shown)), answers.CHOICES, f"{topic}: four different options")
        for index, option in enumerate(q["options"]):
            if index == int(q["answer"]):
                test.assertNotIn("why", option, "the right option has no mistake")
            else:
                test.assertIn(option["why"][0], STRINGS["fa"], f"{topic}: every wrong option says which mistake it is")
            if "figure" in option:
                figures.shapes(option["figure"])
    if "figure" in q:
        figures.shapes(q["figure"])  # labels are checked there (Latin only)
    test.assertTrue(q["steps"], f"{topic}: a solution")
    for key, params, formula in q["steps"]:
        for lang in ("en", "fa"):
            test.assertIn(f"step.{key}", STRINGS[lang])
        test.assertTrue(all(isinstance(v, int) and v > 0 for v in params.values()), f"{topic}: step params {params}")
    last = q["steps"][-1][2]
    if kind != "choice" and "=" in last:
        shown = last.rsplit("=", 1)[1] if kind == "set" else last  # "A ∪ B = {…}"; "x = 1, x = 2" reads as is
        test.assertTrue(answers.correct(q, shown), f"{topic}: the last step shows the answer: {last}")
    INDEPENDENT[q["prompt"]](q)


class GeneratorTests(unittest.TestCase):
    def test_every_generator(self):
        for topic, module in GENERATORS.items():
            for difficulty in DIFFICULTIES:
                with self.subTest(topic=topic, difficulty=difficulty):
                    took = 0.0
                    for i in range(SAMPLES):
                        random.seed(f"{topic}/{difficulty}/{i}")
                        started = time.perf_counter()
                        q = module.practice(difficulty)
                        took += time.perf_counter() - started
                        check_question(self, topic, q)
                    took = took * 1000 / SAMPLES
                    self.assertLess(took, MAX_MS, f"{topic}: {took:.2f} ms to make a question")

    def test_options_are_shuffled_once_and_kept(self):
        random.seed("shuffle")
        positions = set()
        for _ in range(60):
            q = flow.make_question(1, "demo_choice")
            right = q["options"][int(q["answer"])]
            self.assertNotIn("why", right, "the stored answer still points at the right option")
            positions.add(int(q["answer"]))
        self.assertEqual(positions, {0, 1, 2, 3}, "the right option isn't always first")

    def test_every_lesson(self):
        for topic, module in GENERATORS.items():
            lesson = module.lesson()
            with self.subTest(topic=topic):
                self.assertEqual(json.loads(json.dumps(lesson)), lesson)
                for block in lesson["intro"]:
                    for lang in ("en", "fa"):
                        self.assertTrue(content.say(lang, block[0], {k: 1 for k in block[1]}))
                    if len(block) > 3 and block[3]:
                        figures.shapes(block[3])
                for example in lesson.get("examples") or ([lesson["example"]] if lesson.get("example") else []):
                    for key, params, _ in example["steps"]:
                        self.assertIn(f"step.{key}", STRINGS["fa"])


class ContentFileTests(unittest.TestCase):
    """The content files follow i18n's rules (both languages, the same placeholders) and the Persian rules."""

    def files(self):
        return [path for path in (ROOT / "modules" / "math" / "content").rglob("*.py") if path.name != "__init__.py"]

    def test_both_languages_and_the_persian_rules(self):
        self.assertTrue(self.files(), "at least the demo's")
        for path in self.files():
            topic = path.stem
            texts = content.texts(topic)
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertEqual(set(texts), {"en", "fa"})
                self.assertEqual(set(texts["en"]), set(texts["fa"]), "the same names in both languages")
                for name, english in texts["en"].items():
                    persian = texts["fa"][name]
                    fields = lambda text: {f for _, f, _, _ in string.Formatter().parse(text) if f}
                    self.assertEqual(fields(english), fields(persian), name)
                    self.assertIsNone(re.search(r"[0-9۰-۹]\s*·|·\s*[0-9۰-۹]", persian), f"{name}: «·» next to a digit looks like «۰»")
                    for command in re.finditer(r"(?<![\w/])/[a-z_]+", persian):
                        self.assertEqual(persian[command.start() - 1], "‎", f"{name}: a /command needs a left-to-right mark")
                    self.assertIsNone(re.match(r"[A-Za-z0-9]", persian), f"{name}: a line starting with a Latin letter or digit "
                                                                         "is aligned to the left in Telegram")

    def test_persian_sentences_start_in_persian(self):
        """The texts the chat shows as sentences (steps, prompts, mistakes, how to write an answer): a line that starts
        with a Latin letter or a digit is aligned to the left in Telegram."""
        families = ("step.", "prompt.", "mistake.", "practice.")
        for key, persian in STRINGS["fa"].items():
            if key.startswith(families):
                self.assertIsNone(re.match(r"[A-Za-z0-9]", persian), key)

    def test_loaded_lazily(self):
        """Starting the bot imports no content file; the first use does."""
        code = ("import tests, main, sys; "
                "print(sorted(m for m in sys.modules if m.startswith('modules.math.content.') and m.count('.') >= 4))")
        result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip().splitlines()[-1], "[]")
        self.assertEqual(content.text("en", "demo_figure", "check"), "Check: the three angles together must make 180°.")
        self.assertIn("modules.math.content.demo.demo_figure", sys.modules)
