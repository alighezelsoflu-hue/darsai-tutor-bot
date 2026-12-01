"""📚 Mini App step 3: 📐 the Math room, 📘 Learn and ✍️ Practice in the app (modules/app_math.py), the practice rules
the chat and the app share (modules/math/practice_flow.py), the section script, the Persian font and compression."""

import gzip
import json
import re
import time
from pathlib import Path
from unittest.mock import patch

import config
from modules import activity, app_math, input_mode, notify, student
from modules.activity import utc_today
from modules.i18n import STRINGS, t
from modules.math import practice_flow as flow
from modules.math import shared
from modules.math.shared import get_mastery, next_mastery
from modules.ui import router, typed
from modules.webapp import FONTS_DIR, SECTIONS_DIR
from tests.test_miniapp_app import OUTSIDER, AppTestCase
from tests.test_ui import STUDENT, TelegramMocks, button_update, run, text_update

ROOT = Path(__file__).resolve().parent.parent


def stored(topic="quadratics", answer="-2,-1", **fields):
    """A known question, saved as the student's active question in their private chat."""
    question = flow.make_question(STUDENT, topic)
    question.update(answer=answer, difficulty="medium", **fields)
    shared.save_active_question(STUDENT, STUDENT, question)
    return question


def active():
    return shared.get_active_question(STUDENT, STUDENT)


class PracticeFlowTests(TelegramMocks):
    """The rules the chat and the app share."""

    def test_judging_an_answer(self):
        question = {"answer": "-2,-1", "attempts": 0, "hints": 0}
        self.assertEqual(flow.judge(question, "I don't know"), flow.UNREADABLE)
        self.assertEqual(flow.judge(question, "-1, -2"), flow.FIRST_TRY)
        self.assertEqual(flow.judge(question, "1, 2"), flow.RETRY)
        self.assertEqual(flow.judge(dict(question, attempts=1), "-2, -1"), flow.SECOND_TRY)
        self.assertEqual(flow.judge(dict(question, attempts=1), "1, 2"), flow.MISSED)
        self.assertEqual(flow.judge(dict(question, hints=1), "-2, -1"), flow.SECOND_TRY, "a right answer after a hint")
        self.assertEqual(flow.judge({"answer": "-2,-1"}, "-2, -1"), flow.FIRST_TRY, "questions from before hints")

    def test_a_result_counts_once(self):
        question = stored()
        self.assertEqual(flow.finish(STUDENT, STUDENT, question, flow.FIRST_TRY), (0.0, next_mastery(0.0, "medium", "first_try")))
        self.assertIsNone(flow.finish(STUDENT, STUDENT, question, flow.FIRST_TRY))
        self.assertEqual(get_mastery(STUDENT)[("high_school", "quadratics")]["correct"], 1)
        self.assertFalse(flow.count_try(STUDENT, STUDENT, question), "a finished question takes no more tries")

    def test_modes_and_the_next_difficulty(self):
        self.assertEqual(flow.make_question(STUDENT, "algebra", "h")["difficulty"], "hard")
        question = flow.make_question(STUDENT, "algebra", "zz")
        self.assertEqual((question["mode"], question["difficulty"], question["hints"], question["attempts"]), ("a", "easy", 0, 0))
        self.assertEqual(flow.next_difficulty(question, 0.5), "medium")
        self.assertIsNone(flow.next_difficulty(question, 0.1))
        self.assertIsNone(flow.next_difficulty(dict(question, mode="e"), 0.9), "a pinned difficulty stays")

    def test_hints_are_kept_in_the_stored_question(self):
        question = stored(steps=[["factor", {}, "(x + 2)(x + 1) = 0"], ["zero_factors", {}, "x = -2, x = -1"]])
        for expected in (1, 2, 2):
            self.assertTrue(flow.add_hint(STUDENT, STUDENT, question))
            self.assertEqual(active()["hints"], expected)
        self.assertEqual([step[0] for step in flow.hint_steps(question)], ["factor", "zero_factors"])
        shared.clear_active_question(STUDENT, STUDENT)
        self.assertFalse(flow.add_hint(STUDENT, STUDENT, question))

    def test_a_hint_and_a_wrong_answer_at_the_same_moment_both_count(self):
        """Each writes only its own field (the memory fallback; tests/test_postgres.py does it in SQL)."""
        for hint_first in (True, False):
            stored(steps=[["factor", {}, "(x + 2)(x + 1) = 0"], ["zero_factors", {}, "x = -2, x = -1"]], message_ids=[5])
            answering, hinting = active(), active()
            steps = [lambda: flow.add_hint(STUDENT, STUDENT, hinting), lambda: flow.count_try(STUDENT, STUDENT, answering, 77)]
            for step in (steps if hint_first else steps[::-1]):
                self.assertTrue(step())
            self.assertEqual((active()["attempts"], active()["hints"], active()["message_ids"]), (1, 1, [5, 77]), hint_first)

    def test_starting_a_question_closes_the_chat_s_tool(self):
        input_mode.set_input_mode(STUDENT, STUDENT, {"id": "t", "mode": "tutor", "topic": "", "asked_at": time.time()})
        flow.start(STUDENT, STUDENT, flow.make_question(STUDENT, "algebra"))
        self.assertIsNone(input_mode.get_input_mode(STUDENT, STUDENT))


class FormulaTests(TelegramMocks):
    def test_formulas_as_the_app_shows_them(self):
        self.assertEqual(app_math.formula_text("en", "x^2 - 5x + 6 = 0"), "x² − 5x + 6 = 0")
        self.assertEqual(app_math.formula_text("en", "(x^n)' = n·x^(n-1)"), "(xⁿ)' = n·xⁿ⁻¹")
        self.assertEqual(app_math.formula_text("fa", "x = -4, x = 7/2"), "x = −۴، x = ۷/۲")
        self.assertEqual(app_math.formula_text("fa", "f(x) = 3x^2 + 10"), "f(x) = ۳x² + ۱۰")


class RoomTests(AppTestCase):
    def get(self, path, user_id=STUDENT, language="en"):
        return self.client.get(path, headers=self.headers(user_id, language))

    def test_the_math_room(self):
        shared.record_answer(STUDENT, "high_school", "algebra", "easy", "first_try")
        room = self.get("/api/me/math").json()
        self.assertEqual((room["lang"], room["title"]), ("en", "📐 Math"))
        self.assertEqual(room["level"], {"id": "high_school", "label": "🎓 Grades 10–11"})
        self.assertEqual(room["suggested"]["topic"], "quadratics", "the weakest topic, like the chat's hub")
        self.assertEqual(room["suggested"], {"topic": "quadratics", "title": "⭐ Suggested next", "name": "Quadratic equations",
                                             "difficulty": "🟢 Easy", "difficulty_id": "easy",
                                             "button": "▶️ Practice: Quadratic equations"})
        self.assertEqual([tile["id"] for tile in room["tiles"]], ["learn", "practice", "tutor", "solve", "plot", "konkur"])
        self.assertEqual(room["tiles"][2], {"id": "tutor", "label": "🧑‍🏫 Ask the tutor", "note": "Explains it step by step"})
        self.assertEqual(room["topics"][0], {"id": "algebra", "name": "Equations with brackets", "percent": 18,
                                             "detail": "18% · ✅ 1 · ❌ 0"})
        self.assertEqual(room["topics"][1]["detail"], "Not started yet")
        notify.add_notice(STUDENT, "konkur", "en")
        self.assertEqual(self.get("/api/me/math").json()["tiles"][-1]["note"], t("en", "soon.saved"))

    def test_in_persian_and_for_testers_only(self):
        student.set_language(STUDENT, "fa")
        room = self.get("/api/me/math").json()
        self.assertEqual(room["title"], "📐 ریاضی")
        self.assertEqual(room["topics"][0]["detail"], "هنوز شروع نکردی")
        self.assertEqual(self.get("/api/me/math", OUTSIDER).status_code, 403)
        self.assertEqual(self.client.get("/api/me/math").status_code, 401)
        for path in ("open", "new", "answer", "hint", "solution"):
            self.assertEqual(self.post(f"/api/me/math/practice/{path}", {"topic": "algebra"}, OUTSIDER).status_code, 403)

    def test_a_lesson(self):
        lesson = self.get("/api/me/math/lesson/quadratics").json()
        self.assertEqual(lesson["title"], "📘 Math · Grades 10–11 › Quadratic equations")
        self.assertEqual(lesson["blocks"][0], {"text": t("en", "lesson.quadratics.idea"), "formula": "ax² + bx + c = 0"})
        self.assertEqual(lesson["example"]["formula"], ["x² − 5x + 6 = 0"])
        self.assertEqual(lesson["example"]["steps"][-1], {"text": t("en", "step.zero_factors"), "formula": "x = 2, x = 3"})
        self.assertEqual(self.get("/api/me/math/lesson/astrology").status_code, 404)
        student.set_language(STUDENT, "fa")
        self.assertEqual(self.get("/api/me/math/lesson/quadratics").json()["example"]["formula"], ["x² − ۵x + ۶ = ۰"])


class PracticeApiTests(AppTestCase):
    def open(self, topic="quadratics"):
        response = self.post("/api/me/math/practice/open", {"topic": topic})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["question"]

    def submit(self, text, question_id=None):
        return self.post("/api/me/math/practice/answer", {"id": question_id or active()["id"], "answer": text})

    def test_a_question_never_carries_its_answer_or_steps(self):
        question = self.open("calculus")
        saved = active()
        self.assertEqual(question["id"], saved["id"])
        self.assertNotIn("answer", question)
        self.assertNotIn("steps", question)
        response = self.post("/api/me/math/practice/open", {"topic": "calculus"}).text
        for key, params, formula in saved["steps"]:
            self.assertNotIn(app_math.formula_text("en", formula), response)
        self.assertEqual((question["tries"], question["hints"], question["notice"]), ("2 tries", [], None))
        self.assertEqual(question["where"], "Math · University › Derivatives")

    def test_opening_a_topic_continues_its_unfinished_question(self):
        first = self.open("quadratics")
        self.assertEqual(self.open("quadratics")["id"], first["id"])
        self.assertNotEqual(self.open("algebra")["id"], first["id"], "another topic: a new question")
        self.assertEqual(active()["topic"], "algebra")

    def test_right_on_the_first_try(self):
        question = stored()
        result = self.submit("x = -1, x = -2").json()
        self.assertEqual(result["status"], "done")
        result = result["result"]
        self.assertEqual((result["outcome"], result["right"], result["headline"]), ("first_try", True, "✅ Correct!"))
        after = int(round(next_mastery(0.0, "medium", "first_try") * 100))
        self.assertEqual(result["mastery"], {"topic": "Quadratic equations", "before": 0, "percent": after,
                                             "text": f"📊 Quadratic equations: 0% → {after}%"})
        self.assertEqual(result["goal"]["text"], "✍️ Today's goal: 1 of 5 practice answers")
        self.assertEqual((result["goal"]["reached"], result["streak"]), (False, 1))
        self.assertEqual(len(result["steps"]), len(question["steps"]))
        self.assertIsNone(active())
        self.assertEqual(activity.days_active(STUDENT, utc_today())[utc_today()], 1)

    def test_one_more_try_then_the_solution(self):
        stored()
        retry = self.submit("1, 2").json()
        self.assertEqual(retry["status"], "retry")
        self.assertEqual(retry["question"]["notice"]["text"], t("en", "practice.try_again"))
        self.assertEqual((retry["question"]["tries"], active()["attempts"]), ("1 try left", 1))
        done = self.submit("3, 4").json()["result"]
        self.assertEqual((done["outcome"], done["right"]), ("missed", False))
        self.assertEqual(get_mastery(STUDENT)[("high_school", "quadratics")]["wrong"], 1)

    def test_right_on_the_second_try(self):
        stored()
        self.submit("1, 2")
        result = self.submit("-2, -1").json()["result"]
        self.assertEqual((result["outcome"], result["headline"]), ("second_try", t("en", "practice.correct_second")))

    def test_text_that_isnt_an_answer_uses_no_try(self):
        stored()
        response = self.submit("I don't know").json()
        self.assertEqual(response["status"], "unreadable")
        self.assertEqual(response["question"]["notice"]["formula"], "2, −3")
        self.assertEqual(response["question"]["tries"], "2 tries")
        self.assertEqual(active()["attempts"], 0)

    def test_answers_as_persian_keypads_and_phone_keyboards_write_them(self):
        for text in ("−۲، −۱", "-٢, -١", "x = -1 یا x = -2"):
            stored()
            self.assertEqual(self.submit(text).json()["result"]["outcome"], "first_try", text)
        for text in ("۰٫۵", "1/2", "0.5"):
            stored(answer="1/2")
            self.assertEqual(self.submit(text).json()["result"]["outcome"], "first_try", text)
        stored(answer="2")
        self.assertEqual(self.submit("√4").json()["result"]["outcome"], "first_try")

    def test_a_right_answer_after_a_hint_counts_like_a_second_try(self):
        stored(steps=[["factor", {}, "(x + 2)(x + 1) = 0"], ["zero_factors", {}, "x = -2, x = -1"]])
        hinted = self.post("/api/me/math/practice/hint", {"id": active()["id"]}).json()["question"]
        self.assertEqual((hinted["hints"], hinted["hints_left"]), (["Factor it"], True))
        self.assertNotIn("(x + 2)(x + 1)", json.dumps(hinted), "the instruction, never the formula")
        self.post("/api/me/math/practice/hint", {"id": active()["id"]})
        self.assertFalse(self.post("/api/me/math/practice/hint", {"id": active()["id"]}).json()["question"]["hints_left"])
        result = self.submit("-2, -1").json()["result"]
        self.assertEqual((result["outcome"], result["headline"]), ("second_try", "✅ Correct, with a hint!"))
        self.assertEqual(get_mastery(STUDENT)[("high_school", "quadratics")]["mastery"], next_mastery(0.0, "medium", "second_try"))
        # Without a hint, the same answer gets the first-try gain.
        shared.MASTERY_FALLBACK.clear()
        stored()
        self.assertEqual(self.submit("-2, -1").json()["result"]["outcome"], "first_try")
        self.assertEqual(get_mastery(STUDENT)[("high_school", "quadratics")]["mastery"], next_mastery(0.0, "medium", "first_try"))

    def test_the_hint_count_comes_only_from_the_server(self):
        stored()
        result = self.post("/api/me/math/practice/answer", {"id": active()["id"], "answer": "-2, -1", "hints": 3}).json()
        self.assertEqual(result["result"]["outcome"], "first_try")

    def test_show_solution_counts_as_missed_once(self):
        question = stored()
        result = self.post("/api/me/math/practice/solution", {"id": question["id"]}).json()["result"]
        self.assertEqual(result["outcome"], "missed")
        again = self.post("/api/me/math/practice/solution", {"id": question["id"]})
        self.assertEqual((again.status_code, again.json()["detail"]), (409, "over"))
        self.assertEqual(get_mastery(STUDENT)[("high_school", "quadratics")]["wrong"], 1)

    def test_a_finished_or_replaced_question_gets_409(self):
        old = stored()
        self.open("algebra")
        for path, body in (("answer", {"id": old["id"], "answer": "-2, -1"}), ("hint", {"id": old["id"]}),
                           ("solution", {"id": old["id"]})):
            self.assertEqual(self.post(f"/api/me/math/practice/{path}", body).status_code, 409, path)
        self.assertEqual(get_mastery(STUDENT), {}, "nothing counted")

    def test_a_question_older_than_a_day_is_over(self):
        old = stored(asked_at=time.time() - flow.QUESTION_MAX_AGE_SECONDS - 5)
        self.assertEqual(self.submit("-2, -1", old["id"]).status_code, 409)
        self.assertNotEqual(self.open("quadratics")["id"], old["id"])

    def test_easier_and_harder(self):
        question = self.post("/api/me/math/practice/new", {"topic": "quadratics", "mode": "h"}).json()["question"]
        self.assertEqual((question["mode"], question["difficulty"], question["harder"], question["easier"]),
                         ("h", "🔴 Hard", None, "m"))
        question = self.post("/api/me/math/practice/new", {"topic": "quadratics", "mode": "e"}).json()["question"]
        self.assertEqual((question["easier"], question["harder"]), (None, "m"))
        self.assertEqual(active()["difficulty"], "easy")
        for body in ({"topic": "quadratics", "mode": "x"}, {"topic": "astrology"}, {"topic": "quadratics", "mode": 3}, {}):
            self.assertEqual(self.post("/api/me/math/practice/new", body).status_code, 400, body)

    def test_a_question_from_the_chat_is_answered_in_the_app(self):
        self.existing_student()
        run(router.callback_router, button_update(f"d1:{STUDENT}:c:math:prac:n:algebra"))
        question = active()
        self.assertEqual(self.open("algebra")["id"], question["id"])
        result = self.submit(question["answer"]).json()["result"]
        self.assertEqual(result["outcome"], "first_try")
        # The chat's buttons on it now say it is over.
        run(router.callback_router, button_update(f"d1:{STUDENT}:c:math:prac:s:{question['id']}"))
        self.assertEqual(self.answer.call_args.args[0], t("en", "toast.question_over"))

    def test_a_question_from_the_app_is_answered_in_the_chat(self):
        self.existing_student()
        question_id = self.open("algebra")["id"]
        self.assertEqual(active().get("message_ids", []), [], "no chat message shows it")
        run(typed.private_text, text_update(active()["answer"]))
        self.assertTrue(self.reply_text.call_args.args[0].startswith("✅ Correct!"))
        self.assertEqual(self.submit("5", question_id).status_code, 409)

    def test_a_new_question_in_the_app_closes_the_chat_s_tool(self):
        input_mode.set_input_mode(STUDENT, STUDENT, {"id": "t", "mode": "solve", "topic": "", "asked_at": time.time()})
        self.open("algebra")
        self.assertIsNone(input_mode.get_input_mode(STUDENT, STUDENT))

    def test_in_persian(self):
        student.set_language(STUDENT, "fa")
        stored(answer="-4,7/2")
        question = self.open("quadratics")
        self.assertEqual(question["tries"], "۲ فرصت")
        self.assertEqual(question["two_answers"]["example"], "۲، −۳")
        result = self.submit("−۴، ۷/۲").json()["result"]
        self.assertEqual(result["headline"], t("fa", "practice.correct"))
        self.assertTrue(result["mastery"]["text"].endswith("٪"))
        self.assertIn("۱ از ۵", result["goal"]["text"])

    def test_practice_uses_the_chat_s_speed_limit(self):
        stored()
        with patch.object(config, "RATE_LIMIT_ACTIONS", 1):
            self.assertEqual(self.submit("I don't know").status_code, 200)
            self.assertEqual(self.submit("-2, -1").status_code, 429)
        self.assertIsNotNone(active(), "a refused answer doesn't count")

    def test_bodies_must_be_right(self):
        stored()
        for body in ({"id": active()["id"]}, {"answer": "5"}, {"id": 5, "answer": "5"}):
            self.assertEqual(self.post("/api/me/math/practice/answer", body).status_code, 400, body)
        self.assertEqual(self.post("/api/me/math/practice/answer", {"id": active()["id"], "answer": "1" * 2000}).status_code, 413)
        self.assertEqual(self.submit("1" * 300).json()["status"], "unreadable", "too long to read, like in the chat")


class PageTests(AppTestCase):
    def test_size_budgets(self):
        first = sum(len(self.client.get(path).content) for path in ("/app", "/app/app.js", "/app/app.css"))
        self.assertLessEqual(first, 45 * 1024, "the first screen")
        for script in SECTIONS_DIR.glob("*.js"):
            styles = script.with_suffix(".css")
            self.assertTrue(styles.exists(), f"{script.stem}: its styles load with it")
            served = len(self.client.get(f"/app/sections/{script.name}").content) + styles.stat().st_size
            self.assertLessEqual(served, 30 * 1024, script.name)

    def test_each_script_brings_its_own_texts(self):
        """The first screen carries only app.js's texts; each section's script starts with its own (both languages)."""
        page = self.client.get("/app").text
        texts = json.loads(re.search(r'<script type="application/json" id="texts">(.*?)</script>', page, re.S).group(1))
        core = set(re.findall(r'"(app\.[a-z_]+)"', (ROOT / "webapp" / "app.js").read_text())) & set(STRINGS["en"])
        self.assertEqual(set(texts["en"]), core | {f"app.tab_{tab}" for tab in ("today", "courses", "konkur", "progress", "profile")})
        self.assertNotIn("app.chip_example", texts["en"], "the tutor's texts come with the tools")
        for script in SECTIONS_DIR.glob("*.js"):
            response = self.client.get(f"/app/sections/{script.name}")
            first_line = response.text.split("\n", 1)[0]
            self.assertTrue(first_line.startswith("window.DarsAI.addTexts(") and first_line.endswith(");"), script.name)
            own = json.loads(first_line[len("window.DarsAI.addTexts("):-2])
            used = set(re.findall(r'"(app\.[a-z_]+)"', script.read_text()))
            self.assertEqual((set(own["en"]), set(own["fa"])), (used, used), script.name)
            again = self.client.get(f"/app/sections/{script.name}", headers={"If-None-Match": response.headers["etag"]})
            self.assertEqual(again.status_code, 304, "unchanged: not sent again")
        fonts = sum(path.stat().st_size for path in FONTS_DIR.glob("*.woff2"))
        self.assertLessEqual(fonts, 50 * 1024, "the font")

    def test_scripts_are_es5_and_load_nothing_from_other_hosts(self):
        for path in [ROOT / "webapp" / "app.js", *SECTIONS_DIR.glob("*.js")]:
            source = path.read_text(encoding="utf-8")
            # Without strings and comments, which may say anything.
            code = re.sub(r'"(?:[^"\\]|\\.)*"|/\*.*?\*/|//[^\n]*', "", source, flags=re.S)
            for pattern in (r"=>", r"\blet\b", r"\bconst\b", "`", r"\bclass\b", r"\.\.\."):
                self.assertIsNone(re.search(pattern, code), f"{path.name}: {pattern}")
            # The SVG namespace only names the standard: nothing is loaded from it.
            self.assertIsNone(re.search(r"https?://", source.replace('"http://www.w3.org/2000/svg"', "")), path.name)
            self.assertNotIn("innerHTML", source, f"{path.name}: text only (the tutor's answers are untrusted)")

    def test_the_section_files(self):
        for name in ("math", "tools"):
            script, styles = self.client.get(f"/app/sections/{name}.js"), self.client.get(f"/app/sections/{name}.css")
            self.assertEqual((script.status_code, styles.status_code), (200, 200), name)
            self.assertIn("javascript", script.headers["content-type"])
            self.assertIn("text/css", styles.headers["content-type"])
            self.assertIn("default-src 'none'", script.headers["content-security-policy"])
        for name in ("nope", "..%2Fapp", "math.js"):
            self.assertEqual(self.client.get(f"/app/sections/{name}.js").status_code, 404, name)
            self.assertEqual(self.client.get(f"/app/sections/{name}.css").status_code, 404, name)

    def test_the_font_and_its_licence(self):
        policy = self.client.get("/app").headers["content-security-policy"]
        self.assertIn("font-src 'self'", policy)
        styles = self.client.get("/app/app.css").text
        names = re.findall(r'url\("/app/fonts/([^"]+)"\)', styles)
        self.assertEqual(len(names), 2)
        for name in names:
            response = self.client.get(f"/app/fonts/{name}")
            self.assertEqual((response.status_code, response.headers["content-type"]), (200, "font/woff2"), name)
            self.assertIn("immutable", response.headers["cache-control"])
            self.assertTrue(response.content.startswith(b"wOF2"))
        self.assertIn("unicode-range", styles, "only pages with Persian text download it")
        licence = self.client.get("/app/fonts/OFL.txt")
        self.assertEqual(licence.status_code, 200)
        self.assertIn("SIL Open Font License, Version 1.1", licence.text)
        self.assertIn("The Vazirmatn Project Authors", licence.text)
        for name in ("nope.woff2", "..%2Fapp.css"):
            self.assertEqual(self.client.get(f"/app/fonts/{name}").status_code, 404)

    def test_the_page_s_files_and_answers_are_compressed_but_not_the_fonts(self):
        gzip_ok = {"Accept-Encoding": "gzip"}
        script = self.client.get("/app/app.js", headers=gzip_ok)
        self.assertEqual(script.headers.get("content-encoding"), "gzip")
        me = self.client.get("/api/me", headers=dict(self.headers(), **gzip_ok))
        self.assertEqual(me.headers.get("content-encoding"), "gzip")
        self.assertEqual(me.json()["lang"], "en")
        font = next(FONTS_DIR.glob("*.woff2")).name
        self.assertIsNone(self.client.get(f"/app/fonts/{font}", headers=gzip_ok).headers.get("content-encoding"))
        self.assertIsNone(self.client.get("/health", headers=gzip_ok).headers.get("content-encoding"))
        self.assertLess(len(gzip.compress(script.content)), len(script.content) // 2)

    def test_today_s_continue_names_its_topic(self):
        shared.record_answer(STUDENT, "high_school", "quadratics", "easy", "first_try")
        self.assertEqual(self.me()["today"]["continue"]["topic"], "quadratics")


class NightSkyTests(AppTestCase):
    """Plan A: the night-sky look (screenshots in light and dark were checked by hand in headless Chrome)."""

    def test_our_palette_light_or_dark_as_telegram_is(self):
        styles = self.client.get("/app/app.css").text
        for token in ("--bg: #F4F6FB", "--navy: #13205A", "--gold: #F5B544", "--accent: #4F46E5"):
            self.assertIn(token, styles)
        self.assertIn("html.dark {", styles)
        self.assertIn("--bg: #0B1230", styles)
        self.assertIn("@media (prefers-reduced-motion: reduce)", styles, "no celebration or shimmer for those who ask")
        script = self.client.get("/app/app.js").text
        self.assertIn("theme.bg_color", script, "light or dark from Telegram's background, like Telegram's own script")
        self.assertNotIn("--tg-", script, "never Telegram's raw colours")
        for event, version in (("web_app_set_background_color", "supports(6, 1)"), ("web_app_set_header_color", "supports(6, 9)"),
                               ("web_app_set_bottom_bar_color", "supports(7, 10)")):
            self.assertIn(f'if ({version}) postEvent("{event}"', script)

    def test_icons_instead_of_emoji(self):
        script = self.client.get("/app/app.js").text
        for name in ("today", "courses", "konkur", "progress", "profile", "math", "physics", "chemistry", "biology", "ai",
                     "astronomy", "tutor", "solve", "plot", "toolbox", "fire", "star"):
            self.assertRegex(script, rf"\n    {name}: \"M", name)
        self.assertNotIn('"🏠"', script, "the tabs draw icons")
        self.assertNotIn("👋", t("en", "app.hello") + t("fa", "app.hello"))

    def test_the_numbers_the_new_screens_show(self):
        today = self.me()["today"]
        self.assertEqual((today["streak_days"], today["continue"]["continuing"], today["continue"]["name"]),
                         (1, False, "Equations with brackets"))
        for _ in range(4):
            shared.record_answer(STUDENT, "high_school", "algebra", "easy", "first_try")
        stored(answer="2")
        result = self.post("/api/me/math/practice/answer", {"id": active()["id"], "answer": "2"}).json()["result"]
        self.assertEqual((result["goal"]["done"], result["goal"]["reached"], result["streak"]), (5, True, 1),
                         "this answer reached the goal: the page celebrates")
        self.assertEqual(result["question"]["difficulty_id"], "medium")
