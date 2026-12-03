"""Mini App step 6c: no repeats. A new question is never one of the last 20 the student saw in that topic (any
difficulty, the chat and the app together), using a fingerprint of what the student sees, kept with the mastery
(darsai_mastery.seen). In memory here; the SQL is in tests/test_postgres.py.
"""

import random
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from modules import privacy
from modules.math import practice_flow as flow
from modules.math import shared, topics
from modules.math.demo import DEMO_MODULES
from modules.math.shared import FINGERPRINT_LENGTH, SEEN_KEPT, get_mastery, record_answer, seen_list, topic_state

STUDENT = 42
DIFFICULTIES = {"e": "easy", "m": "medium", "h": "hard"}
# Live topics whose difficulty has fewer than 20 different questions until batch 1 widens them (the plan's part 4):
# a repeat can't be avoided there, so the quiet fallback must at least keep the last few out.
SMALL_UNTIL_BATCH_1 = {("quadratics", "easy"), ("calculus", "easy")}


def show(question, chat_id=STUDENT):
    """The question becomes the active one (the chat or the app): it is noted as seen."""
    flow.start(chat_id, STUDENT, question)


def answer(question, chat_id=STUDENT, outcome=flow.FIRST_TRY):
    flow.finish(chat_id, STUDENT, question, outcome)


class FakeBank:
    """A generator with only a few possible questions."""

    def __init__(self, size):
        self.size = size
        self.calls = 0

    def practice(self, difficulty="medium"):
        self.calls += 1
        n = random.randrange(self.size)
        return {"level": "high_school", "topic": "fake", "difficulty": difficulty, "prompt": "solve",
                "formula": [f"x = {n}"], "answer": str(n), "steps": [["so", {}, f"x = {n}"]]}


class FingerprintTests(unittest.TestCase):
    def setUp(self):
        random.seed("fingerprint")
        self.question = DEMO_MODULES["demo_choice"].practice("medium")

    def test_what_the_student_sees_and_nothing_else(self):
        fp = flow.fingerprint(self.question)
        self.assertRegex(fp, f"^[0-9a-f]{{{FINGERPRINT_LENGTH}}}$")
        shuffled = dict(self.question, options=list(reversed(self.question["options"])), answer="3")
        self.assertEqual(flow.fingerprint(shuffled), fp, "the options' order is the shuffle's")
        self.assertEqual(flow.fingerprint(dict(self.question, steps=[], id="x", asked_at=1)), fp)
        other_number = dict(self.question, formula=[line.replace("x", "x + 1") for line in self.question["formula"]])
        self.assertNotEqual(flow.fingerprint(other_number), fp)
        self.assertNotEqual(flow.fingerprint(dict(self.question, prompt=["prompt.solve", {"n": 2}])), fp)
        self.assertNotEqual(flow.fingerprint(dict(self.question, figure={"items": [{"point": [1, 2]}]})), fp)
        option = dict(self.question["options"][1], formula="7")
        self.assertNotEqual(flow.fingerprint(dict(self.question, options=self.question["options"][:1] + [option])), fp)


class NoRepeatTests(unittest.TestCase):
    def setUp(self):
        shared.MASTERY_FALLBACK.clear()
        shared.ACTIVE_QUESTION_FALLBACK.clear()

    def seen(self, topic):
        return topic_state(STUDENT, topics.TOPIC_LEVEL[topic], topic)[1]

    def test_a_student_never_gets_one_of_their_last_20(self):
        for (level, topic) in topics.TOPIC_MODULES:
            for mode, difficulty in DIFFICULTIES.items():
                with self.subTest(topic=topic, difficulty=difficulty):
                    shared.MASTERY_FALLBACK.clear()
                    random.seed(f"no-repeats/{topic}/{difficulty}")
                    window = 5 if (topic, difficulty) in SMALL_UNTIL_BATCH_1 else SEEN_KEPT
                    shown = []
                    for _ in range(100):
                        question = flow.make_question(STUDENT, topic, mode)
                        self.assertEqual(question["difficulty"], difficulty)
                        self.assertNotIn(question["fp"], shown[-window:])
                        shown.append(question["fp"])
                        show(question)
                        answer(question, outcome=random.choice(flow.FINAL))
                    self.assertEqual(seen_list(shared.MASTERY_FALLBACK[(STUDENT, level, topic)]["seen"]), shown[-SEEN_KEPT:])

    def test_shown_questions_count_even_when_skipped_and_the_chat_and_app_share_them(self):
        first = flow.make_question(STUDENT, "algebra")
        show(first)
        self.assertEqual(self.seen("algebra"), [], "no row yet: the first question is noted when it is answered")
        answer(first)
        self.assertEqual(self.seen("algebra"), [first["fp"]])
        skipped = flow.make_question(STUDENT, "algebra", "h")  # 🔼 Harder: a new question, the other one unanswered
        show(skipped, chat_id=-1001)  # in a group chat
        in_app = flow.make_question(STUDENT, "algebra", "e")
        show(in_app)  # the app's chat is the private one
        self.assertEqual(self.seen("algebra"), [first["fp"], skipped["fp"], in_app["fp"]])
        answer(in_app)
        self.assertEqual(self.seen("algebra"), [first["fp"], skipped["fp"], in_app["fp"]], "not noted twice")

    def test_showing_a_question_changes_nothing_else(self):
        for topic in ("algebra", "quadratics"):  # quadratics practised last
            question = flow.make_question(STUDENT, topic)
            show(question)
            answer(question)
        before = get_mastery(STUDENT)
        show(flow.make_question(STUDENT, "algebra"))  # shown, not answered
        show(flow.make_question(STUDENT, "precalculus"))  # a topic never answered: no entry appears
        after = get_mastery(STUDENT)
        self.assertEqual(after, before)
        self.assertEqual(list(after), [("high_school", "quadratics"), ("high_school", "algebra")], "▶️ Continue's order")
        self.assertEqual(set(after[("high_school", "algebra")]), {"mastery", "correct", "wrong", "recent"})
        self.assertEqual(len(self.seen("algebra")), 2)

    def test_a_small_bank_still_gives_a_question_quietly(self):
        bank = FakeBank(3)
        random.seed("small bank")
        seen = []
        for _ in range(30):
            bank.calls = 0
            question = flow.fresh_question(bank, "medium", seen)
            self.assertLessEqual(bank.calls, flow.NEW_QUESTION_TRIES)
            if len(set(seen)) == 3:
                self.assertNotEqual(question["fp"], seen[-1], "the one seen longest ago among the draws")
            seen = (seen + [question["fp"]])[-SEEN_KEPT:]
        # Through make_question, with the student's own list.
        with patch.dict(topics.TOPIC_LEVEL, {"fake": "high_school"}), patch.object(flow, "generator", lambda topic: bank):
            for _ in range(10):
                question = flow.make_question(STUDENT, "fake", "m")
                show(question)
                answer(question)
        self.assertEqual(len(seen_list(shared.MASTERY_FALLBACK[(STUDENT, "high_school", "fake")]["seen"])), 10)

    def test_the_list_keeps_the_newest_20(self):
        fps = [f"{n:08x}" for n in range(25)]
        for fp in fps:
            record_answer(STUDENT, "high_school", "algebra", "easy", "first_try", fp)
        record_answer(STUDENT, "high_school", "algebra", "easy", "first_try", fps[-1])
        record_answer(STUDENT, "high_school", "algebra", "easy", "first_try", None)  # a question from before 6c
        self.assertEqual(self.seen("algebra"), fps[-SEEN_KEPT:])

    def test_demonstrations_are_not_remembered(self):
        question = flow.make_question(STUDENT, "demo_set")
        self.assertNotIn("fp", question)
        show(question)
        answer(question)
        self.assertEqual(shared.MASTERY_FALLBACK[(STUDENT, "high_school", "demo_set")]["seen"], "")

    def test_delete_my_data_forgets_them(self):
        question = flow.make_question(STUDENT, "algebra")
        show(question)
        answer(question)
        privacy.delete_student(STUDENT)
        self.assertEqual(topic_state(STUDENT, "high_school", "algebra"), (0.0, []))

    def test_one_read_in_every_mode(self):
        """make_question reads the topic's one row (its mastery and seen), never every topic's."""
        calls = []
        real = flow.topic_state
        with patch.object(flow, "topic_state", lambda *args: calls.append(args) or real(*args)), \
                patch.object(shared, "get_mastery", side_effect=AssertionError("reads every topic")):
            for mode in ("a", "e", "m", "h"):
                flow.make_question(STUDENT, "quadratics", mode)
        self.assertEqual(calls, [(STUDENT, "high_school", "quadratics")] * 4)


if __name__ == "__main__":
    unittest.main()
