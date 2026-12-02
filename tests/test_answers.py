"""Mini App step 6, batch 0: the answer kinds and their checkers (modules/math/answers.py). The server decides right or
wrong; these are the inputs students type (Persian digits, «بی‌نهایت», U for ∪, <= for ≤)."""

import math
import time
import unittest

from modules.math import answers


def question(kind, answer, **fields):
    return {"kind": kind, "answer": answer, **fields}


class CheckerTests(unittest.TestCase):
    def check(self, q, right=(), wrong=(), unreadable=()):
        for text in right:
            self.assertTrue(answers.readable(q, text) and answers.correct(q, text), f"{q['kind']} {q['answer']!r}: {text!r} is right")
        for text in wrong:
            self.assertTrue(answers.readable(q, text), f"{q['kind']}: {text!r} is readable")
            self.assertFalse(answers.correct(q, text), f"{q['kind']} {q['answer']!r}: {text!r} is wrong")
        for text in unreadable:
            self.assertFalse(answers.readable(q, text), f"{q['kind']}: {text!r} is unreadable (uses no try)")

    def test_values_as_today_and_with_pi_infinity_and_none(self):
        self.check(question("value", "2, -3"), right=["x = -3 یا x = ۲", "2،-3", "x = 2\nx = -3"], wrong=["2", "2, 3"],
                   unreadable=["I don't know", ""])
        self.check(question("value", "pi/6"), right=["π/6", "π ÷ 6", "0.5235987756"], wrong=["30", "π/3"])
        self.check(question("value", "2√3"), right=["√12", "2 √3", "۲√۳"], wrong=["√3"])
        self.check(question("value", "+inf"), right=["∞", "+∞", "inf", "بی‌نهایت", "بینهایت", "مثبت بی‌نهایت"], wrong=["-∞", "5", "ندارد"])
        self.check(question("value", "-inf"), right=["-∞", "−∞", "-inf", "منفی بی‌نهایت"], wrong=["∞"])
        self.check(question("value", "none"), right=["ندارد", "وجود ندارد", "none", "DNE", "doesn't exist"], wrong=["0", "∞"])
        self.check(question("value", "6x + 5"), right=["5 + 6x", "6x+5"], wrong=["6x"])

    def test_intervals(self):
        q = question("interval", "(-inf, 2] U (3, inf)")
        self.check(q, right=["x ≤ 2 or x > 3", "x<=2 یا x>3", "(-∞, ۲] ∪ (3, +∞)", "x > 3 or x <= 2", "(-inf,2]U(3,inf)"],
                   wrong=["x < 2 or x > 3", "(-∞, 2]", "x ≤ 3 or x > 2"], unreadable=["two to three", "(1, 2", "x <"])
        self.check(question("interval", "[-1, 4)"), right=["-1 ≤ x < 4", "x >= -1 and x < 4", "4 > x ≥ -1", "x ≥ -1 و x < 4"],
                   wrong=["-1 < x < 4", "[-1, 4]"])
        self.check(question("interval", "R"), right=["همه‌ی اعداد", "(-∞, ∞)", "ℝ", "x < 1 or x >= 1", "R"], wrong=["∅"])
        self.check(question("interval", "(-inf, 3) U (3, inf)"), right=["x ≠ 3", "x != 3", "(-∞,3)∪(3,∞)"], wrong=["R"])
        self.check(question("interval", "∅"), right=["تهی", "{}", "∅", "x < 1 and x > 2"], wrong=["R", "(1, 2)"])
        self.check(question("interval", "(1, 3) U [3, 5]"), right=["(1, 5]", "1 < x ≤ 5"], wrong=["[1, 5]"])

    def test_sets(self):
        self.check(question("set", "{1, 2, 3}"), right=["{3,2,1}", "۱، ۲، ۳", "{1, 2, 2, 3}", "{3/3, 2, 3}"], wrong=["{1,2}", "{1,2,3,4}"],
                   unreadable=["{1, 2", "{1,,2}"])
        self.check(question("set", "{a, b}"), right=["{b, a}", "{A,b}"], wrong=["{a}"])
        self.check(question("set", "∅"), right=["{}", "تهی", "∅"], wrong=["{0}"])

    def test_points(self):
        self.check(question("point", "(2, -3)"), right=["(۲، −۳)", "2, -3", "(4/2, -3)"], wrong=["(-3, 2)", "(2, 3)"],
                   unreadable=["(1)", "two"])
        self.check(question("point", "(1, 0, 4)"), right=["(1,0,4)"], wrong=["(1, 0)"])

    def test_angles(self):
        q = question("angle", "π/6, 5π/6", unit="rad")
        self.check(q, right=["30°, 150°", "5π/6 , π/6", "30 درجه، 150 درجه", "pi/6, 5pi/6"], wrong=["30, 150", "π/6"])
        self.check(question("angle", "30", unit="deg"), right=["30", "30°", "π/6"], wrong=["60", "π/3"])

    def test_multiple_choice(self):
        q = question("choice", "2", options=[{}, {}, {}, {}])
        self.check(q, right=["2"], wrong=["0", "3"], unreadable=["7", "B", ""])
        self.assertEqual([answers.typed_choice(text) for text in ("2", "B", "ب", "۲", "c)", "4", "e", "")],
                         ["1", "1", "1", "1", "2", "3", None, None])
        self.assertEqual([answers.letter("en", 0), answers.letter("fa", 3)], ["A", "۴"])

    def test_long_answers_are_unreadable_at_once(self):
        """Over MAX_ANSWER_LENGTH characters, every kind is unreadable before parsing (a 4 KB message is quick)."""
        hostile = ["(" + " " * 4000, "x < " * 1000, "1 " * 2000, "," * 4000, "(" * 4000, "{" + "1, " * 1300]
        for kind, answer in (("value", "5"), ("interval", "(-inf, 2]"), ("set", "{1}"), ("point", "(1, 2)"),
                             ("angle", "π/6"), ("choice", "1")):
            q = question(kind, answer, unit="rad", options=[{}, {}, {}, {}])
            for text in hostile:
                started = time.perf_counter()
                self.assertFalse(answers.readable(q, text) or answers.correct(q, text), (kind, text[:8]))
                self.assertLess(time.perf_counter() - started, 0.005, f"{kind}: {text[:8]!r}…")
        self.assertIsNone(answers.typed_choice("2" + " " * 4000))
        self.assertTrue(answers.readable(question("interval", "R"), "x < 2 or x > 3 " + " " * 180), "200 characters still read")

    def test_interval_reading(self):
        self.assertEqual(answers.intervals("x < 2 or x > 3"), [(-math.inf, False, 2.0, False), (3.0, False, math.inf, False)])
        self.assertEqual(answers.intervals("[1, 2] U [2, 3)"), [(1.0, True, 3.0, False)], "touching intervals merge")
        self.assertEqual(answers.intervals("(1, 2) U (2, 3)"), [(1.0, False, 2.0, False), (2.0, False, 3.0, False)],
                         "an open end at 2 on both sides leaves 2 out")
