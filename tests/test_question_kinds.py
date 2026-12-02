"""Mini App step 6, batch 0: the new question kinds through the practice rules, the chat and the app, and figures.

The demonstration questions (modules/math/demo.py, admins only) carry each kind: demo_choice and demo_graphs
(multiple choice, the second with graphs as options), demo_interval, demo_set, demo_point, demo_angle, demo_limit
(±∞ and "none") and demo_figure (a question and a lesson with a figure).
"""

import random
import re
from io import BytesIO
from unittest.mock import patch

from PIL import Image

import config
from modules import admin
from modules.math import answers, figure_png, figures, shared
from modules.math import practice_flow as flow
from modules.math.demo import DEMO_MODULES
from modules.ui import practice, router, typed
from tests.test_miniapp_app import AppTestCase
from tests.test_ui import STUDENT, TelegramMocks, button_update, run, text_update


def stored(topic, seed="kinds", **fields):
    """A demonstration question of the topic, saved as the student's active question in their private chat."""
    random.seed(seed)
    question = flow.make_question(STUDENT, topic)
    question.update(fields)
    shared.save_active_question(STUDENT, STUDENT, question)
    return question


def active():
    return shared.get_active_question(STUDENT, STUDENT)


class RuleTests(TelegramMocks):
    def test_multiple_choice_is_one_try_and_a_right_pick_counts_like_a_second_try(self):
        question = stored("demo_choice")
        right, wrong = question["answer"], str((int(question["answer"]) + 1) % 4)
        self.assertEqual(flow.judge(question, right), flow.SECOND_TRY, "half the mastery gain: a guess is right one time in four")
        self.assertEqual(flow.judge(question, wrong), flow.MISSED, "no second try")
        self.assertEqual(flow.judge(question, "9"), flow.UNREADABLE)

    def test_the_other_kinds_keep_two_tries(self):
        question = stored("demo_interval")
        self.assertEqual(flow.judge(question, question["answer"]), flow.FIRST_TRY)
        self.assertEqual(flow.judge(question, "x > 1000"), flow.RETRY)
        self.assertEqual(flow.judge(dict(question, attempts=1), "x > 1000"), flow.MISSED)
        self.assertEqual(flow.judge(question, "hello"), flow.UNREADABLE, "unreadable uses no try")

    def test_how_to_write_each_kind(self):
        self.assertEqual(flow.answer_example(stored("demo_set")), "{1, 2, 3}")
        self.assertEqual(flow.answer_example(stored("demo_interval")), "(-∞, 2] ∪ (3, +∞)")
        self.assertEqual(flow.answer_example(stored("demo_limit")), "+∞")
        self.assertEqual(flow.answer_example({"answer": "2,3", "prompt": "solve"}), flow.TWO_ANSWERS_EXAMPLE, "today's kind as before")


class FigureTests(TelegramMocks):
    def test_shapes_svg_and_png(self):
        random.seed("figure")
        question = DEMO_MODULES["demo_figure"].practice()
        shape = figures.shapes(question["figure"])
        self.assertEqual(shape["size"][0], figures.WIDTH)
        self.assertFalse(shape["axes"], "geometry: no axes")
        self.assertEqual([s["text"] for s in shape["shapes"] if s["t"] == "text"][:3], ["A", "B", "C"])
        self.assertTrue(figures.svg(shape).startswith("<svg"))
        image = Image.open(figure_png.png(shape))
        self.assertEqual(image.size, (shape["size"][0] * figure_png.SCALE, shape["size"][1] * figure_png.SCALE))

    def test_graphs_with_gaps_and_four_in_a_grid(self):
        graph = figures.shapes({"items": [{"function": "1/(x - 1)", "from": -3, "to": 3}, {"vline": 1}]})
        curves = [s for s in graph["shapes"] if s.get("main")]
        self.assertEqual(len(curves), 2, "split at the asymptote")
        self.assertTrue(graph["axes"] and graph["ticks"]["x"])
        random.seed("graphs")
        options = DEMO_MODULES["demo_graphs"].practice()["options"]
        picture = Image.open(figure_png.grid([figures.shapes(o["figure"]) for o in options], "ABCD"))
        self.assertGreater(picture.size[0], 600)

    def test_labels_are_latin_only(self):
        with self.assertRaises(ValueError):
            figures.shapes({"items": [{"label": "زاویه", "at": [0, 0]}]})
        figures.shapes({"items": [{"label": "30°", "at": [0, 0]}, {"point": [1, 1], "label": "A'"}]})

    def test_a_bar_chart(self):
        chart = figures.shapes({"items": [{"bars": [["A", 3], ["B", 5]]}]})
        self.assertEqual(len([s for s in chart["shapes"] if s["t"] == "poly"]), 2)


class ChatTests(TelegramMocks):
    def setUp(self):
        super().setUp()
        for patcher in (patch.object(config, "ADMIN_USER_IDS", frozenset({STUDENT})),
                        patch.object(admin, "ADMIN_USER_IDS", frozenset({STUDENT}))):
            patcher.start()
            self.addCleanup(patcher.stop)

    def press(self, data, **kwargs):
        run(router.callback_router, button_update(data, **kwargs))

    def type(self, text, **kwargs):
        run(typed.private_text, text_update(text, **kwargs))

    def shown(self):
        return self.edit_text.call_args.args[0]

    def test_demo_lists_each_kind_for_admins_only(self):
        run(practice.demo_command, text_update("/demo"))
        markup = self.markup(self.reply_text.call_args)
        self.assertEqual([b.callback_data.split(":", 2)[2] for b in self.buttons(markup)],
                         [f"c:math:prac:n:{topic}" for topic in DEMO_MODULES])
        with patch.object(config, "ADMIN_USER_IDS", frozenset()), patch.object(admin, "ADMIN_USER_IDS", frozenset()):
            self.reply_text.reset_mock()
            run(practice.demo_command, text_update("/demo"))
            self.reply_text.assert_not_called()
            self.press(f"d1:{STUDENT}:c:math:prac:n:demo_set")
            self.assertIsNone(active(), "not for students")

    def test_multiple_choice_with_buttons(self):
        random.seed("chat-choice")
        self.press(f"d1:{STUDENT}:c:math:prac:n:demo_choice")
        question, text = active(), self.shown()
        self.assertIn("Pick the right answer:", text)
        self.assertTrue(all(f"\n{letter}) " in text for letter in "ABCD"), text)
        first_row = self.markup(self.edit_text.call_args).inline_keyboard[0]
        self.assertEqual([b.text for b in first_row], ["A", "B", "C", "D"])
        self.assertTrue(first_row[0].callback_data.endswith(f":c:math:prac:o:{question['id']}:0"))
        wrong = (int(question["answer"]) + 1) % 4
        self.press(f"d1:{STUDENT}:c:math:prac:o:{question['id']}:{wrong}")
        result = self.shown()
        self.assertTrue(result.startswith("❌ Not this time."))
        self.assertIn(f"✅ The right answer: {'ABCD'[int(question['answer'])]}", result)
        self.assertIn(f"❌ You picked {'ABCD'[wrong]}: ", result)
        self.assertIsNone(active(), "one try")
        self.press(f"d1:{STUDENT}:c:math:prac:o:{question['id']}:{question['answer']}")
        self.assertEqual(self.answer.call_args.args[0], "This question is already finished.")

    def test_a_right_pick_says_correct_and_gains_half(self):
        question = stored("demo_choice", seed="half")
        self.press(f"d1:{STUDENT}:c:math:prac:o:{question['id']}:{question['answer']}")
        self.assertTrue(self.shown().startswith("✅ Correct!\n✅ The right answer:"))
        entry = shared.get_mastery(STUDENT)[("high_school", "demo_choice")]
        self.assertAlmostEqual(entry["mastery"], shared.next_mastery(0.0, question["difficulty"], "second_try"))
        self.assertEqual(entry["recent"], "s")

    def test_a_typed_option_in_persian(self):
        question = stored("demo_choice", seed="typed")
        self.type("سلام")
        self.assertEqual(self.reply_text.call_args.args[0], "Pick the right answer:", "not an option: no try used")
        self.assertIsNotNone(active())
        self.type("۱۲۳۴"[int(question["answer"])])
        self.assertTrue(self.reply_text.call_args.args[0].startswith("✅ Correct!"))

    def test_typed_kinds_show_how_to_write_them(self):
        random.seed("interval")
        self.press(f"d1:{STUDENT}:c:math:prac:n:demo_interval")
        self.assertIn("Write it as an interval or with inequalities, for example:\n(-∞, 2] ∪ (3, +∞)", self.shown())
        question = active()
        self.type("no idea")
        self.assertTrue(self.reply_text.call_args.args[0].startswith("Write it as an interval"), "unreadable: the format again")
        self.type(question["answer"].replace("inf", "∞").replace("U", "∪"))
        self.assertTrue(self.reply_text.call_args.args[0].startswith("✅ Correct!"))

    def test_a_figure_goes_out_as_a_photo_with_the_question(self):
        random.seed("photo")
        self.press(f"d1:{STUDENT}:c:math:prac:n:demo_figure")
        call = self.send_photo.call_args
        self.assertIn("Find the angle x in the triangle:", call.kwargs["caption"])
        self.assertEqual(active()["message_ids"], [80], "replies to the photo count in groups")
        png = call.args[1]
        self.assertTrue(png.getvalue().startswith(b"\x89PNG"))

    def test_graph_options_in_one_picture_numbered_in_persian(self):
        from modules import student
        student.set_language(STUDENT, "fa")
        random.seed("graphs")
        self.press(f"d1:{STUDENT}:c:math:prac:n:demo_graphs")
        caption = self.send_photo.call_args.kwargs["caption"]
        self.assertIn("کدوم نمودار مال این تابعه؟", caption)
        self.assertNotIn("۱) ", caption, "the graphs are in the picture, not in the text")
        buttons = self.send_photo.call_args.kwargs["reply_markup"].inline_keyboard[0]
        self.assertEqual([b.text for b in buttons], ["۴", "۳", "۲", "۱"], "mirrored, like every Persian keyboard")

    def test_the_demo_lesson_with_a_figure(self):
        self.press(f"d1:{STUDENT}:c:math:learn:demo_figure")
        self.assertEqual(self.send_photo.call_count, 3, "the intro's figure and each example's")
        self.assertIn("The three angles of every triangle add up to 180°.", self.shown())
        self.assertEqual(self.shown().count("📝 Example:"), 2)


class AppTests(AppTestCase):
    def setUp(self):
        super().setUp()
        patcher = patch.object(config, "ADMIN_USER_IDS", frozenset({STUDENT}))
        patcher.start()
        self.addCleanup(patcher.stop)

    def open(self, topic, seed="app", language="en"):
        random.seed(seed)
        response = self.post("/api/me/math/practice/open", {"topic": topic}, language=language)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["question"]

    def test_a_choice_question_never_says_which_option_is_right(self):
        question = self.open("demo_choice")
        self.assertEqual((question["kind"], question["pick"]), ("choice", "Pick the right answer:"))
        self.assertEqual([o["label"] for o in question["options"]], list("ABCD"))
        stored_question = active()
        self.assertEqual([o["formula"] for o in question["options"]],
                         [o["formula"].replace("-", "−").replace("^2", "²") for o in stored_question["options"]],
                         "the stored order: the chat's letters are the app's")
        self.assertNotIn("right", str(question["options"]))
        self.assertNotIn("why", str(question))
        self.assertEqual(self.open("demo_choice")["id"], question["id"], "a reload shows the same question")

    def test_picking_an_option(self):
        question = self.open("demo_choice")
        right = int(active()["answer"])
        wrong = (right + 1) % 4
        result = self.post("/api/me/math/practice/answer", {"id": question["id"], "answer": str(wrong)}).json()["result"]
        self.assertEqual((result["outcome"], result["choice"]["right"], result["choice"]["picked"]), ("missed", right, wrong))
        self.assertTrue(result["choice"]["why"].startswith(f"❌ You picked {'ABCD'[wrong]}: "))
        question = self.open("demo_choice", seed="again")
        right = active()["answer"]
        result = self.post("/api/me/math/practice/answer", {"id": question["id"], "answer": right}).json()["result"]
        self.assertEqual((result["outcome"], result["headline"]), ("second_try", "✅ Correct!"))

    def test_typed_kinds_name_their_keys_and_format(self):
        question = self.open("demo_interval", language="fa")
        self.assertEqual(question["keys"], answers.KEYS["interval"])
        self.assertEqual(question["format"]["text"], "به شکل بازه یا با نامساوی بنویس، مثلاً:")
        self.assertEqual(question["format"]["example"], "(−∞، ۲] ∪ (۳، +∞)", "Persian digits and «،», which the reader accepts")
        self.assertTrue(answers.correct({"kind": "interval", "answer": "(-inf, 2] U (3, inf)"}, question["format"]["example"]))
        answer = active()["answer"]
        reply = self.post("/api/me/math/practice/answer", {"id": question["id"], "answer": "نمی‌دونم"}).json()
        self.assertEqual(reply["status"], "unreadable")
        reply = self.post("/api/me/math/practice/answer", {"id": question["id"], "answer": answer}).json()
        self.assertEqual(reply["result"]["outcome"], "first_try")

    def test_a_figure_comes_as_shapes(self):
        question = self.open("demo_figure")
        self.assertEqual(question["figure"]["size"][0], figures.WIDTH)
        self.assertTrue(any(s["t"] == "poly" for s in question["figure"]["shapes"]))
        graphs = self.open("demo_graphs")
        self.assertTrue(all("figure" in option for option in graphs["options"]))
        lesson = self.client.get("/api/me/math/lesson/demo_figure", headers=self.headers()).json()
        self.assertEqual(len(lesson["examples"]), 2)
        self.assertIsNotNone(lesson["blocks"][0]["figure"])

    def test_demos_are_for_admins_only(self):
        room = self.client.get("/api/me/math", headers=self.headers()).json()
        self.assertEqual([d["topic"] for d in room["demos"]["topics"]], list(DEMO_MODULES))
        with patch.object(config, "ADMIN_USER_IDS", frozenset()):
            self.assertIsNone(self.client.get("/api/me/math", headers=self.headers()).json()["demos"])
            self.assertEqual(self.post("/api/me/math/practice/open", {"topic": "demo_set"}).status_code, 400)
            self.assertEqual(self.client.get("/api/me/math/lesson/demo_figure", headers=self.headers()).status_code, 400)

    def test_the_figure_section(self):
        script = self.client.get("/app/sections/figures.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("app.drawFigure = draw", script.text)
        self.assertIsNone(re.search(r"innerHTML", script.text))
