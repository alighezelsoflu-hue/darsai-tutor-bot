"""📚 Mini App step 4: 🧑‍🏫 Ask the tutor, 🧮 Solve and 📈 Plot in the app (modules/app_tools.py). The AI provider is
mocked; the chat's own tests (test_ui.py, test_ai_capacity.py) show its tutor, Solve and Plot are unchanged."""

import time
from unittest.mock import AsyncMock, patch

import config
from modules import ai, app_tools, input_mode, premium, student
from modules.ai import AIBusy, AIProviderError, ai_messages_today, save_exchange
from modules.common import LANGUAGES
from modules.i18n import t
from modules.math.prompts import math_tutor_prompt
from modules.math.solve_result import explain_question
from tests.test_miniapp_app import OUTSIDER, AppTestCase
from tests.test_ui import STUDENT


class TutorTestCase(AppTestCase):
    def setUp(self):
        super().setUp()
        app_tools._asking.clear()
        self.provider = AsyncMock(return_value="Factor it:\nx² − 5x + 6 = (x − 2)(x − 3)\nSo the roots are 2 and 3.")
        patcher = patch.object(ai, "call_ai_provider", self.provider)
        patcher.start()
        self.addCleanup(patcher.stop)

    def ask(self, question, topic="", language="en"):
        response = self.post("/api/me/tutor", {"question": question, "topic": topic}, language=language)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def screen(self, topic="", language="en"):
        response = self.client.get(f"/api/me/tutor?topic={topic}", headers=self.headers(language=language))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()


class TutorTests(TutorTestCase):
    def test_a_question_in_the_private_chat_s_memory(self):
        reply = self.ask("How do I factor x^2 - 5x + 6?")
        self.assertEqual(reply["status"], "answer")
        self.assertEqual(reply["message"]["blocks"], [
            {"ltr": False, "text": "Factor it:"},
            {"ltr": True, "text": "x² − 5x + 6 = (x − 2)(x − 3)"},
            {"ltr": False, "text": "So the roots are 2 and 3."},
        ])
        self.assertEqual(reply["left"], "2 questions left today")  # FREE_DAILY_AI_LIMIT is 3 in the tests
        self.assertIn((STUDENT, STUDENT, "math"), ai._MEMORY_FALLBACK, "the private chat's memory, topic math")
        messages = self.provider.call_args.args[0]
        self.assertEqual(messages[0]["content"], math_tutor_prompt("high_school", "math", LANGUAGES["en"]))
        screen = self.screen()
        self.assertEqual([m["from"] for m in screen["messages"]], ["student", "tutor"])
        self.assertEqual(screen["messages"][0]["text"], "How do I factor x^2 - 5x + 6?")
        self.assertEqual((screen["left"], screen["where"]), ("2 questions left today", "Math · Grades 10–11"))
        self.assertEqual(len(screen["chips"]), 3)

    def test_about_a_lesson_s_topic(self):
        self.ask("Why two answers?", topic="quadratics")
        self.assertIn((STUDENT, STUDENT, "quadratics"), ai._MEMORY_FALLBACK)
        self.assertEqual(self.provider.call_args.args[0][0]["content"],
                         math_tutor_prompt("high_school", "quadratics", LANGUAGES["en"]))
        self.assertEqual(self.screen("quadratics")["where"], "Math · Grades 10–11 › Quadratic equations")
        self.assertEqual(self.screen()["messages"], [], "each topic has its own conversation, like the chat")
        self.assertEqual(self.post("/api/me/tutor", {"question": "x", "topic": "astrology"}).status_code, 400)
        self.assertEqual(self.client.get("/api/me/tutor?topic=astrology", headers=self.headers()).status_code, 400)

    def test_the_chat_s_tutor_and_the_app_s_share_the_memory(self):
        save_exchange(STUDENT, STUDENT, "math", "asked in the chat", "answered in the chat")
        self.assertEqual(self.screen()["messages"][0]["text"], "asked in the chat")
        self.ask("and in the app")
        history = self.provider.call_args.args[0]
        self.assertEqual([m["content"] for m in history[1:3]], ["asked in the chat", "answered in the chat"])

    def test_the_daily_limit_with_the_premium_picks(self):
        for _ in range(3):
            self.ask("q")
        reply = self.ask("one more")
        self.assertEqual(reply["status"], "limit")
        self.assertEqual(reply["text"], t("en", "ai.limit", limit="3"))
        self.assertEqual([c["id"] for c in reply["offer"]["choices"]], list(premium.CHOICES))
        self.assertEqual(self.screen()["left"], "0 questions left today")
        self.assertEqual(app_tools.left_text(OUTSIDER + 1, "en"), "3 questions left today")
        with patch.object(app_tools, "FREE_DAILY_AI_LIMIT", 1):
            self.assertEqual(app_tools.left_text(OUTSIDER + 1, "en"), "1 question left today")
        with patch.object(app_tools, "FREE_DAILY_AI_LIMIT", 0):
            self.assertIsNone(app_tools.left_text(OUTSIDER + 1, "en"), "no limit: nothing to count down")
        response = self.post("/api/me/premium", {"choice": "msgs", "picked": True, "source": "limit"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(premium._FALLBACK[(STUDENT, "msgs")]["source"], "limit")
        self.assertIsNone(self.ask("again")["offer"], "asked once: students who picked get the plain message")
        self.assertEqual(self.post("/api/me/premium", {"choice": "msgs", "picked": True, "source": "chat"}).status_code, 400)

    def test_a_failed_call_gives_the_question_back(self):
        self.provider.side_effect = AIProviderError("HTTP 500")
        with self.assertLogs("modules.ai", "ERROR"):
            reply = self.ask("q")
        self.assertEqual((reply["status"], reply["text"]), ("unavailable", t("en", "ai.unavailable")))
        self.assertEqual(ai_messages_today(STUDENT), 0)
        self.provider.side_effect = AIBusy("429")
        student.set_language(STUDENT, "fa")
        reply = self.ask("q")
        self.assertEqual((reply["status"], reply["text"]), ("busy", t("fa", "ai.busy")))
        self.assertEqual(ai_messages_today(STUDENT), 0)

    def test_a_question_too_long_counts_nothing(self):
        reply = self.ask("x" * (config.AI_MAX_QUESTION_CHARS + 1))
        self.assertEqual(reply["status"], "too_long")
        self.assertIn(str(config.AI_MAX_QUESTION_CHARS), reply["text"])
        self.provider.assert_not_called()
        self.assertEqual(ai_messages_today(STUDENT), 0)
        # 1,500 Persian letters fit in the body (about 3 KB).
        self.assertEqual(self.ask("س" * config.AI_MAX_QUESTION_CHARS)["status"], "answer")
        self.assertEqual(self.post("/api/me/tutor", {"question": "x" * 9000}).status_code, 413)
        self.assertEqual(self.post("/api/me/tutor", {"question": "  "}).status_code, 400)

    def test_one_question_at_a_time(self):
        app_tools._asking.add(STUDENT)  # the previous question is still being answered
        response = self.post("/api/me/tutor", {"question": "q"})
        self.assertEqual((response.status_code, response.json()["detail"]), (409, "busy"))
        self.assertEqual(self.post("/api/me/solve/explain", {"equation": "2x + 5 = 17"}).status_code, 409)
        self.provider.assert_not_called()
        self.assertEqual(ai_messages_today(STUDENT), 0, "nothing charged")
        app_tools._asking.clear()
        self.ask("q")
        self.assertEqual(app_tools._asking, set(), "free again once answered")

    def test_answers_are_text_never_html(self):
        self.provider.return_value = "<b>Look</b> <script>alert(1)</script>\n\nسلام! x² = 4\nsin(x) = 0.5"
        blocks = self.ask("q")["message"]["blocks"]
        self.assertEqual(blocks, [
            {"ltr": False, "text": "<b>Look</b> <script>alert(1)</script>"},
            {"ltr": False, "text": "سلام! x² = 4"},
            {"ltr": True, "text": "sin(x) = 0.5"},
        ])

    def test_an_earlier_explain_shows_as_the_button_and_its_equation(self):
        save_exchange(STUDENT, STUDENT, "math", explain_question("2x + 5 = 17", "Linear equation: x = 6"), "Subtract 5…")
        self.assertEqual(self.screen()["messages"][0]["text"], "🧑‍🏫 Explain step by step: 2x + 5 = 17")

    def test_clearing_the_tutor_s_memory_clears_every_topic(self):
        self.ask("q1")
        self.ask("q2", topic="quadratics")
        self.assertEqual(self.post("/api/me/tutor/clear", {}).status_code, 400, "asks first")
        reply = self.post("/api/me/tutor/clear", {"confirm": True}).json()
        self.assertEqual(reply["text"], t("en", "toast.cleared", count="4"))
        self.assertEqual((self.screen()["messages"], self.screen("quadratics")["messages"]), ([], []))
        self.assertEqual(self.post("/api/me/tutor/clear", {"confirm": True}).json()["text"], t("en", "toast.nothing_to_clear"))

    def test_the_app_never_touches_the_chat_s_input_mode(self):
        state = {"id": "s", "mode": "solve", "topic": "", "asked_at": time.time(), "message_ids": [5]}
        input_mode.set_input_mode(STUDENT, STUDENT, state)
        self.ask("q")
        self.post("/api/me/solve", {"equation": "2x = 4"})
        self.post("/api/me/plot", {"function": "x"})
        self.assertEqual(input_mode.get_input_mode(STUDENT, STUDENT), state)

    def test_for_testers_only(self):
        for path, body in (("/api/me/tutor", {"question": "q"}), ("/api/me/solve", {"equation": "x = 1"}),
                           ("/api/me/plot", {"function": "x"}), ("/api/me/tutor/clear", {"confirm": True})):
            self.assertEqual(self.post(path, body, OUTSIDER).status_code, 403, path)
        self.assertEqual(self.client.get("/api/me/tutor", headers=self.headers(OUTSIDER)).status_code, 403)
        self.provider.assert_not_called()

    def test_forgotten_when_the_student_deletes_their_data(self):
        app_tools._asking.add(STUDENT)
        self.post("/api/me/delete", {"confirm": True})
        self.assertNotIn(STUDENT, app_tools._asking)


class SolveTests(TutorTestCase):
    def solve(self, equation, language="en"):
        response = self.post("/api/me/solve", {"equation": equation}, language=language)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_results(self):
        self.assertEqual(self.solve("2x + 5 = 17"), {"equation": "2x + 5 = 17", "explain": True,
                                                     "parts": [{"text": t("en", "solve.solution")}, {"formula": "x = 6"}]})
        parts = self.solve("x^2 - 5x + 6 = 0")["parts"]
        self.assertEqual(parts, [{"text": t("en", "solve.discriminant")}, {"formula": "Δ = b² − 4ac = 1"},
                                 {"text": t("en", "solve.solutions")}, {"formula": "x = 2, x = 3"}])
        self.assertEqual(self.solve("x^2 + 1 = 0")["parts"][-1], {"text": t("en", "solve.no_real")})
        self.assertEqual(self.solve("3*4 + 2")["parts"], [{"text": t("en", "solve.result")}, {"formula": "3*4 + 2 = 14"}])

    def test_in_persian(self):
        student.set_language(STUDENT, "fa")
        parts = self.solve("x^2 - 5x + 6 = 0")["parts"]
        self.assertEqual(parts[-1], {"formula": "x = ۲، x = ۳"})
        self.assertEqual(parts[0], {"text": t("fa", "solve.discriminant")})

    def test_what_it_can_t_solve(self):
        unsupported = self.solve("x^3 = 8")
        self.assertEqual((unsupported["parts"], unsupported["explain"]), ([{"text": t("en", "solve.unsupported")}], True))
        self.assertEqual(self.solve("x = x")["parts"], [{"text": t("en", "solve.error.every_x")}])
        two = self.solve("x = 1 = 2")
        self.assertEqual((two["parts"], two["explain"]), ([{"text": t("en", "solve.error.two_equals")}], False))
        unreadable = self.solve("hello")
        self.assertEqual((unreadable["parts"][0], unreadable["explain"]), ({"text": t("en", "solve.unreadable")}, False))
        several = self.solve("2x = 4\nx + 1 = 2")
        self.assertEqual(several["parts"][0], {"text": t("en", "solve.one_per_message")})

    def test_explain_asks_the_tutor_the_chat_s_question(self):
        reply = self.post("/api/me/solve/explain", {"equation": "2x + 5 = 17"}).json()
        self.assertEqual(reply["status"], "answer")
        messages = self.provider.call_args.args[0]
        self.assertEqual(messages[-1]["content"], explain_question("2x + 5 = 17", "Linear equation: x = 6"))
        self.assertEqual(messages[0]["content"], math_tutor_prompt("high_school", "solve", LANGUAGES["en"]))
        self.assertIn((STUDENT, STUDENT, "math"), ai._MEMORY_FALLBACK)
        self.assertEqual(ai_messages_today(STUDENT), 1)
        for equation in ("hello", "x = 1 = 2", ""):
            self.assertEqual(self.post("/api/me/solve/explain", {"equation": equation}).status_code, 400, equation)
        self.assertEqual(ai_messages_today(STUDENT), 1, "nothing to explain costs nothing")

    def test_the_tools_words(self):
        words = self.client.get("/api/me/tools", headers=self.headers()).json()
        self.assertEqual(words["solve"]["examples"][1], {"text": "x^2 - 5x + 6 = 0", "label": "x² − 5x + 6 = 0"})
        self.assertEqual(words["topics"]["quadratics"], "Quadratic equations")
        self.assertNotIn("range", repr(words["plot"]["examples"]), "the x from/to fields do that in the app")
        self.assertEqual(words["explain"], t("en", "btn.explain"))


class PlotTests(TutorTestCase):
    def plot(self, body):
        response = self.post("/api/me/plot", body)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_the_points(self):
        graph = self.plot({"function": "y = x^2"})
        self.assertEqual((graph["status"], graph["function"], graph["xmin"], graph["xmax"]), ("plot", "y = x²", -10, 10))
        self.assertEqual(len(graph["ys"]), app_tools.PLOT_POINTS)
        self.assertEqual((graph["ys"][0], graph["ys"][-1]), (100.0, 100.0))
        self.assertLess(graph["ymin"], 0)
        self.assertGreater(graph["ymax"], 100)
        self.assertEqual(self.plot({"function": "pi*x", "xmin": 0, "xmax": 1})["ys"][1], 0.007874, "4 significant figures")

    def test_the_range(self):
        self.assertEqual(self.plot({"function": "x^2 range -2 2"})["xmin"], -2, "a typed range still works")
        graph = self.plot({"function": "x^2 range -2 2", "xmin": 1, "xmax": 3.5})
        self.assertEqual((graph["xmin"], graph["xmax"]), (1, 3.5), "the page's range (zoom, move) wins")
        for xmin, xmax in ((5, 5), (3, 1), (0, 20000), ("a", 1), (True, 2), (0, 2e6), (None, 2)):
            response = self.post("/api/me/plot", {"function": "x", "xmin": xmin, "xmax": xmax})
            self.assertEqual(response.status_code, 400, (xmin, xmax))

    def test_gaps_and_unreadable_input(self):
        ys = self.plot({"function": "sqrt(x)", "xmin": -5, "xmax": 5})["ys"]
        self.assertIsNone(ys[0])
        self.assertEqual(ys[-1], 2.236)
        for function in ("hello", "1/0", "sqrt(x) range -5 -1", ""):
            graph = self.plot({"function": function})
            self.assertEqual((graph["status"], graph["text"]), ("error", t("en", "plot.unreadable")), function)
            self.assertEqual(graph["examples"][0]["label"], "y = x² − 4x + 3")

    def test_plot_and_solve_use_the_read_budget(self):
        with patch.multiple(config, RATE_LIMIT_ACTIONS=1, RATE_LIMIT_API_READS=3):
            self.plot({"function": "x"})
            self.plot({"function": "x"})
            self.assertEqual(self.post("/api/me/solve", {"equation": "x = 1"}).status_code, 200)
            self.assertEqual(self.post("/api/me/plot", {"function": "x"}).status_code, 429)
            self.assertEqual(self.post("/api/me/tutor/clear", {"confirm": True}).status_code, 200, "the chat's budget is untouched")
