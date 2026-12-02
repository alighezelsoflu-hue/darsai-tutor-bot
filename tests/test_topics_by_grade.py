"""📚 Mini App step 5: topics by grade.

The curriculum map (modules/math/curriculum.py) and its draft document, grades and streams (modules/math/grades.py,
modules/student.py), the chat's grade question and its lists by grade (modules/ui/grade.py), the app's room,
chapters, topics and search (modules/app_math.py, webapp/sections/book.js), 🔔 Notify me per topic, the tutor for any
topic, and /stats. The SQL is in tests/test_postgres.py.
"""

import json
import re
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, patch

from modules import ai, notify, stats, student
from modules.ai import normalize_topic
from modules.math import curriculum, shared
from modules.math.grades import CHOICES, split_choice
from modules.math.prompts import math_tutor_prompt
from modules.math.topics import TOPIC_LEVEL, TOPIC_MODULES
from modules.ui import home, router, typed
from modules.ui.core import pack
from tests.test_miniapp_app import AppTestCase
from tests.test_miniapp_tools import TutorTestCase
from tests.test_ui import STUDENT, TelegramMocks, button_update, run, text_update

ROOT = Path(__file__).resolve().parent.parent


def topic_hits(query, lang="fa", place=None):
    return [topic for _, topic in curriculum.search(lang, query, place) if topic]


# ------------------------------------------------------------
# The map
# ------------------------------------------------------------

class CurriculumMapTests(unittest.TestCase):
    def test_the_map(self):
        self.assertEqual((len(curriculum.BOOKS), len(curriculum.CHAPTERS), len(curriculum.TOPICS)), (12, 84, 268))
        self.assertEqual(sum(len(places) for places in curriculum.PLACES.values()), 299)
        for topic_id, topic in curriculum.TOPICS.items():
            self.assertRegex(topic_id, r"^[a-z][a-z0-9_]{0,23}$")
            self.assertNotIn(topic_id, ("general", "math"))
            self.assertEqual(normalize_topic(topic_id), topic_id, "the tutor's memory keeps the id as it is")
            self.assertTrue(topic.names["fa"] and topic.names["en"], topic_id)
        for chapter in curriculum.CHAPTERS.values():
            self.assertEqual(chapter.id, f"{chapter.book}_{chapter.number}")
            self.assertTrue(chapter.topics)
        self.assertEqual(set(TOPIC_LEVEL) - set(curriculum.PLACES), set(), "every practice topic is placed")

    def test_the_draft_document_matches_the_map(self):
        """docs/math-curriculum-draft.md is what the owner corrects; the map is made from it, so they change together."""
        text = (ROOT / "docs" / "math-curriculum-draft.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
        chapter, places = None, []
        for line in text.splitlines():
            found = re.match(r"^\*\*فصل [۰-۹]+ · ([^*]+)\*\* · (.+?) · `(\w+)`", line)
            if found:
                chapter = found.group(3)
                self.assertEqual(curriculum.CHAPTERS[chapter].names, {"fa": found.group(1), "en": found.group(2)})
            found = re.match(r"^\d+\. (.+?) · (.+?) · `(\w+)`", line)
            if found:
                places.append((chapter, found.group(3)))
                self.assertEqual(curriculum.TOPICS[found.group(3)].names, {"fa": found.group(1), "en": found.group(2)})
        self.assertEqual(places, [(chapter_id, topic) for chapter_id, chapter in curriculum.CHAPTERS.items()
                                  for topic in chapter.topics])

    def test_every_grade_choice_has_its_books(self):
        books = {choice: [book.id for book in curriculum.books_for(*split_choice(choice))] for choice in CHOICES}
        self.assertEqual(books, {
            "g7": ["math7"], "g8": ["math8"], "g9": ["math9"], "g10": ["riazi1"],
            "g11-math": ["hesaban1"], "g11-exp": ["riazi2"], "g12-math": ["hesaban2"], "g12-exp": ["riazi3"],
            "uni": ["omumi1", "omumi2", "ode", "engmath"],  # in study order
        })

    def test_practice_topics_by_grade_with_the_level_as_fallback(self):
        self.assertEqual(curriculum.place_topics("g10"), ["quadratics", "precalculus"], "the book's order")
        self.assertEqual(curriculum.place_topics("g12-exp"), ["calculus"])
        self.assertEqual(curriculum.place_topics("g8"), ["linear_equations", "algebra"])
        self.assertEqual(curriculum.place_topics("g9"), ["linear_equations"], "none in 9th yet: the level's")
        self.assertEqual(curriculum.place_topics("high_school"), ["algebra", "quadratics"], "no grade yet: as before")
        mastery = {("high_school", "quadratics"): {"mastery": 0.5}}
        self.assertEqual(curriculum.weakest("g10", mastery), "precalculus")

    def test_a_topic_in_several_books(self):
        self.assertEqual(curriculum.PLACES["quadratics"], ("riazi1_4", "hesaban1_1", "riazi2_1"))
        self.assertEqual(curriculum.topic_places("quadratics", "g11-exp")[0], "riazi2_1", "the student's own book first")
        self.assertEqual(curriculum.PLACES["eigenvalues"], ("omumi2_2", "ode_6"))
        # One mastery whichever book: the row is keyed by the generator's level.
        self.assertEqual(curriculum.topic_mastery({("high_school", "quadratics"): {"mastery": 0.4}}, "quadratics"), {"mastery": 0.4})

    def test_ids_fit_a_chat_button(self):
        longest = max(curriculum.TOPICS, key=len)
        self.assertLessEqual(len(pack(10 ** 13, "c", "math", "prac", "n", longest).encode()), 64)
        self.assertLessEqual(len(pack(10 ** 13, "gr", "g12-math", "m").encode()), 64)

    def test_the_tutor_s_lines(self):
        self.assertEqual(curriculum.student_line("g11-exp"), "Student: grade 11, Experimental sciences stream (Iranian school curriculum).")
        self.assertEqual(curriculum.student_line("uni"), "Student: university (Iranian university math courses).")
        self.assertEqual(curriculum.student_line("pre_college"), "Student level: Pre College.")
        self.assertEqual(curriculum.topic_line("parabola", "g10"),
                         'Topic: Parabolas (سهمی), in Math 1 (ریاضی ۱), chapter 4 "Equations and inequalities".')
        self.assertIn('; also in Math 1 (ریاضی ۱), chapter 4', curriculum.topic_line("quadratics", "g11-math"))
        self.assertIsNone(curriculum.topic_line("math"))
        prompt = math_tutor_prompt("high_school", "parabola", "English", "g10")
        self.assertIn("Student: grade 10 (Iranian school curriculum).\nTopic: Parabolas (سهمی)", prompt)
        self.assertIn(curriculum.TEXTBOOK_RULE, prompt)
        self.assertNotIn(curriculum.TEXTBOOK_RULE, math_tutor_prompt("high_school", "math", "English", "g10"))


class SearchTests(unittest.TestCase):
    def test_spelling_differences(self):
        self.assertEqual(curriculum.fold("ريشه"), curriculum.fold("ریشه"), "Arabic ي")
        self.assertEqual(curriculum.fold("كسر"), curriculum.fold("کسر"), "Arabic ك")
        self.assertEqual(curriculum.fold("معادله‌ی درجه ۲"), curriculum.fold("معادله ی درجه 2"), "half-space, digits")
        self.assertEqual(curriculum.fold("٢"), "2", "Arabic-Indic digits")
        self.assertEqual(curriculum.fold("معادلهٔ"), curriculum.fold("معادله"), "the hamza above")

    def test_persian_queries(self):
        for query in ("مشتق", "مشتق‌ها", "مشتق ها", "مشتقها"):
            self.assertIn("derivative_concept", topic_hits(query), query)
        for query in ("معادله درجه دوم", "معادلهٔ درجه دوم", "معادله‌ی درجه ۲", "  معادله‌ی   درجه دوم "):
            self.assertIn("quadratics", topic_hits(query), query)
        self.assertIn("nth_roots", topic_hits("ريشه"))
        self.assertIn("partial_fractions", topic_hits("كسرهاي جزئي"))
        self.assertEqual(topic_hits("ها"), [], "a suffix alone finds nothing")
        self.assertEqual(topic_hits("x"), [], "one letter finds nothing")

    def test_english_queries_and_chapters(self):
        self.assertIn("derivative_concept", topic_hits("Derivative", "en"))
        hits = curriculum.search("en", "limits and continuity")
        self.assertIn(("hesaban1_5", None), hits, "a chapter's name finds the chapter")

    def test_the_student_s_books_first_and_at_most_30(self):
        first_chapter, _ = curriculum.search("fa", "مشتق", "g12-exp")[0]
        self.assertEqual(curriculum.CHAPTERS[first_chapter].book, "riazi3")
        self.assertEqual(curriculum.search("fa", "مشتق", "g7")[0][0].split("_")[0], "hesaban2", "then the book order")
        self.assertEqual(len(curriculum.search("fa", "تابع")), curriculum.MAX_HITS)

    def test_the_index_budget(self):
        for lang in ("fa", "en"):
            index = curriculum.search_index(lang, "g10")
            size = len(json.dumps(index, ensure_ascii=False, separators=(",", ":")).encode())
            self.assertLessEqual(size, 40 * 1024, lang)
            self.assertEqual(len(index["topics"]), 299)

    def test_the_page_uses_the_server_s_rules(self):
        """book.js has no table of its own: it folds with the index's (curriculum.fold), so there is one copy."""
        source = (ROOT / "webapp" / "sections" / "book.js").read_text(encoding="utf-8")
        self.assertNotIn("ي", source)
        self.assertIn("index.fold.map", source)
        self.assertIn("index.fold.suffixes", source)
        self.assertIn("index.fold.stop", source)


# ------------------------------------------------------------
# Grades: storage and the chat
# ------------------------------------------------------------

class GradeStorageTests(TelegramMocks):
    def test_a_grade_writes_its_level_and_a_level_can_clear_it(self):
        shared.set_user_grade(STUDENT, "g11-exp")
        saved = student.get_student(STUDENT)
        self.assertEqual((saved["grade"], saved["stream"], saved["level"]), ("g11", "exp", "high_school"))
        self.assertEqual(shared.get_user_place(STUDENT, STUDENT), "g11-exp")
        shared.set_user_level(STUDENT, STUDENT, "high_school")
        self.assertEqual(shared.get_user_place(STUDENT, STUDENT), "g11-exp", "the same level keeps the grade")
        shared.set_user_level(STUDENT, STUDENT, "pre_college")
        self.assertEqual(shared.get_user_place(STUDENT, STUDENT), "pre_college", "another level clears it")
        with self.assertRaises(ValueError):
            shared.set_user_grade(STUDENT, "g13")

    def test_grade_summary_for_stats(self):
        self.existing_student(1, "g10")
        self.existing_student(2, "g10")
        self.existing_student(3, None)
        shared.set_user_grade(4, "uni")  # not set up: not counted
        self.assertEqual(student.grade_summary(), {"g10": 2, "none": 1})
        self.assertEqual(student.grade_summary(exclude=[1]), {"g10": 1, "none": 1})
        lines = stats.format_stats(stats.collect_stats(date.today(), admins=[]))
        self.assertIn("🎓 Set-up students by grade\nGrade 7: 0 · Grade 8: 0", lines)
        self.assertIn("Grade 10: 2", lines)
        self.assertIn("Not answered yet: 1", lines)
        notify.add_topic_notice(1, "parabola", "fa")
        notify.add_topic_notice(2, "parabola", "fa")
        lines = stats.format_stats(stats.collect_stats(date.today(), admins=[2]))
        self.assertIn("🔔 Practice most wanted (Notify me on a topic)\nParabolas (math): 1", lines)


class ChatTestCase(TelegramMocks):
    def setUp(self):
        super().setUp()
        self.provider = AsyncMock(return_value="An answer.")
        patcher = patch.object(ai, "call_ai_provider", self.provider)
        patcher.start()
        self.addCleanup(patcher.stop)

    def press(self, data, **kwargs):
        run(router.callback_router, button_update(data, **kwargs))

    def shown(self):
        return self.edit_text.call_args.args[0]

    def routes(self, markup):
        return [button.callback_data.split(":", 2)[2] for row in markup.inline_keyboard for button in row]


class ChatGradeQuestionTests(ChatTestCase):
    def test_start_asks_a_student_from_before_grades_once(self):
        self.existing_student(grade=None)
        run(home.start_command, text_update("/start"))
        welcome, question = self.reply_text.call_args_list
        self.assertTrue(question.args[0].startswith("🎓 One quick question: which grade are you in exactly?"))
        self.assertEqual(self.routes(self.markup(question)), [f"gr:{choice}:h" for choice in CHOICES])
        self.press(f"d1:{STUDENT}:gr:g11-exp:h")
        self.assertEqual(shared.get_user_place(STUDENT, STUDENT), "g11-exp")
        self.assertTrue(self.shown().startswith("DarsAI 🎓 · Grade 11 · Experimental"), "then home")
        self.reply_text.reset_mock()
        run(home.start_command, text_update("/start"))
        self.assertTrue(self.reply_text.call_args_list[-1].args[0].startswith("DarsAI 🎓 · Grade 11 · Experimental"))

    def test_menu_and_math_ask_then_open_that_screen(self):
        self.existing_student(grade=None)
        self.press(f"d1:{STUDENT}:home")
        self.assertTrue(self.shown().startswith("🎓 One quick question"))
        self.press(f"d1:{STUDENT}:c:math")
        self.assertEqual(self.routes(self.markup(self.edit_text.call_args))[-1], "gr:uni:m")
        self.press(f"d1:{STUDENT}:gr:g12-math:m")
        self.assertTrue(self.shown().startswith("📐 Math · Grade 12 · Math-Physics\n📊 Mastery"))
        self.assertIn("⭐ Suggested next: Rules of differentiation", self.shown())
        self.assertIn("Saved", self.answer.call_args.args[0])

    def test_nothing_else_is_interrupted(self):
        self.existing_student(grade=None)
        self.press(f"d1:{STUDENT}:c:math", chat_type="supergroup")
        self.assertTrue(self.shown().startswith("👤"), "groups never ask")
        self.press(f"d1:{STUDENT}:c:math:prac:n:quadratics")
        self.assertIn("Quadratic equations", self.shown(), "practice isn't interrupted")
        run(typed.private_text, text_update("I don't know"))
        self.assertIn("couldn't read that", self.reply_text.call_args.args[0], "nor a typed answer")
        shared.set_user_grade(STUDENT, "g10")  # answered in the app
        self.press(f"d1:{STUDENT}:home")
        self.assertTrue(self.shown().startswith("DarsAI 🎓 · Grade 10"))
        self.press(f"d1:{STUDENT}:gr:g99:h")
        self.assertEqual(self.answer.call_args.args[0], "This button has expired.")


class ChatListsByGradeTests(ChatTestCase):
    def test_lists_and_suggestions_follow_the_grade(self):
        self.existing_student(grade="g12-exp")
        self.press(f"d1:{STUDENT}:c:math:prac")
        self.assertTrue(self.shown().startswith("✍️ Math · Grade 12 · Experimental\nPick a topic:"))
        self.assertEqual([r for r in self.routes(self.markup(self.edit_text.call_args)) if r.startswith("c:math:prac:n")],
                         ["c:math:prac:n:calculus"])
        shared.set_user_grade(STUDENT, "g10")
        self.press(f"d1:{STUDENT}:c:math:learn")
        self.assertEqual([r for r in self.routes(self.markup(self.edit_text.call_args)) if r.startswith("c:math:learn:")],
                         ["c:math:learn:quadratics", "c:math:learn:precalculus"])
        self.press(f"d1:{STUDENT}:home")
        self.assertIn("▶️ Start: Quadratic equations", [b.text for b in self.buttons(self.markup(self.edit_text.call_args))])
        shared.set_user_grade(STUDENT, "g9")
        self.press(f"d1:{STUDENT}:c:math:prac")
        self.assertIn("c:math:prac:n:linear_equations", self.routes(self.markup(self.edit_text.call_args)), "the level's")

    def test_the_chat_tutor_names_the_grade(self):
        self.existing_student(grade="g11-math")
        self.press(f"d1:{STUDENT}:c:math:tutor:quadratics")
        self.assertTrue(self.shown().startswith("🧑‍🏫 Ask the tutor · Math · Grade 11 · Math-Physics › Quadratic equations"))
        run(typed.private_text, text_update("Why two answers?"))
        prompt = self.provider.call_args.args[0][0]["content"]
        self.assertIn("Student: grade 11, Math-Physics stream (Iranian school curriculum).", prompt)
        self.assertIn("Topic: Quadratic equations (معادله‌ی درجه دوم), in Hesaban 1 (حسابان ۱), chapter 1", prompt)


# ------------------------------------------------------------
# The app
# ------------------------------------------------------------

class AppScreenTestCase(AppTestCase):
    def get(self, path, language="en"):
        response = self.client.get(path, headers=self.headers(language=language))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()


class AppRoomTests(AppScreenTestCase):
    def test_the_room_opens_on_the_student_s_book(self):
        self.existing_student(grade="g10")
        room = self.get("/api/me/math")
        self.assertEqual((room["book"]["id"], room["book"]["text"]), ("riazi1", "Math 1 · 7 chapters"))
        self.assertEqual([(g["id"], g["on"], g["mine"]) for g in room["grades"] if g["on"] or g["mine"]], [("g10", True, True)])
        self.assertIsNone(room["switch"])
        self.assertEqual(room["mastery"], {"title": "Your mastery", "percent": 0, "text": "0%"})
        first, fourth = room["chapters"][0], room["chapters"][3]
        self.assertEqual((first["detail"], first["percent"]), ("4 topics · tutor only", None))
        self.assertEqual((fourth["name"], fourth["detail"], fourth["percent"]), ("Equations and inequalities", "3 topics · 1 with practice", 0))
        self.assertTrue(fourth["here"], "▶️ Continue's topic (the weakest of the grade) is in it")
        shared.record_answer(STUDENT, "high_school", "quadratics", "hard", "first_try")
        room = self.get("/api/me/math")
        self.assertEqual(room["chapters"][3]["percent"], 30)
        self.assertEqual(room["mastery"]["percent"], 15, "the average over the book's practice topics")

    def test_streams_and_university_books_and_looking_around(self):
        self.existing_student(grade="g12-exp")
        room = self.get("/api/me/math")
        self.assertEqual(room["book"]["id"], "riazi3")
        self.assertEqual([(o["book"], o["on"]) for o in room["switch"]["options"]], [("hesaban2", False), ("riazi3", True)])
        self.assertEqual(room["switch"]["options"][1]["label"], "Experimental sciences · Math 3")
        other = self.get("/api/me/math?book=hesaban2")
        self.assertEqual(other["book"]["id"], "hesaban2")
        self.assertEqual(shared.get_user_place(STUDENT, STUDENT), "g12-exp", "looking never changes the saved grade")
        g11 = next(g for g in room["grades"] if g["id"] == "g11")
        self.assertEqual(g11["book"], "riazi2", "the other grades in the student's stream")
        shared.set_user_grade(STUDENT, "uni")
        room = self.get("/api/me/math")
        self.assertEqual(room["book"]["id"], "omumi1")
        self.assertEqual([o["label"] for o in room["switch"]["options"]],
                         ["Calculus 1", "Calculus 2", "Differential equations", "Engineering math"])
        self.assertIsNone(self.get("/api/me/math?book=engmath")["mastery"], "no practice in it yet")
        self.assertEqual(self.client.get("/api/me/math?book=nope", headers=self.headers()).status_code, 400)

    def test_in_persian(self):
        self.existing_student(grade="g10")
        room = self.get("/api/me/math", "fa")
        self.assertEqual(room["book"]["text"], "ریاضی ۱، ۷ فصل", "«،»: next to a digit «·» looks like «۰»")
        self.assertEqual(room["mastery"]["text"], "۰٪")
        self.assertEqual(room["chapters"][3]["detail"], "۳ درس، ۱ درس با تمرین")
        self.assertEqual(room["grades"][0]["label"], "هفتم")

    def test_the_grade_question_in_the_app(self):
        self.existing_student(grade=None)
        self.assertTrue(self.me()["grade_needed"])
        data = self.post("/api/me/settings", {"name": "grade", "value": "g11-math"}).json()
        self.assertFalse(data["grade_needed"])
        self.assertEqual((data["profile"]["level"], data["profile"]["level_label"]), ("g11-math", "Grade 11 · Math-Physics"))
        self.assertEqual(self.post("/api/me/settings", {"name": "grade", "value": "g13"}).status_code, 400)
        self.assertEqual(self.post("/api/me/settings", {"name": "grade", "value": "university"}).status_code, 400)
        self.post("/api/me/settings", {"name": "level", "value": "g8"})  # a page from before still sends "level"
        self.assertEqual(shared.get_user_place(STUDENT, STUDENT), "g8")
        self.assertFalse(self.me(language="fa")["grade_needed"], "only set-up students are asked")


class AppChapterAndTopicTests(AppScreenTestCase):
    def test_a_chapter(self):
        self.existing_student(grade="g10")
        chapter = self.get("/api/me/math/chapter/riazi1_4")
        self.assertEqual(chapter["where"], "Math · Grade 10 · Math 1 › Chapter 4")
        self.assertEqual([(t["id"], t["practice"], t["percent"]) for t in chapter["topics"]],
                         [("quadratics", True, 0), ("parabola", False, None), ("sign_inequalities", False, None)])
        self.assertEqual(chapter["next"], {"id": "riazi1_5", "title": "Next chapter", "name": "Chapter 5 · Functions"})
        self.assertIsNone(self.get("/api/me/math/chapter/riazi1_7")["next"])
        self.assertTrue(self.get("/api/me/math/chapter/riazi1_4?focus=parabola")["topics"][1]["focus"])
        self.assertEqual(self.client.get("/api/me/math/chapter/nope", headers=self.headers()).status_code, 400)

    def test_notify_me_for_a_topic_s_practice(self):
        self.existing_student(grade="g10")
        for _ in range(2):  # twice is once
            chapter = self.post("/api/me/math/notify", {"topic": "parabola", "chapter": "riazi1_4"}).json()
        self.assertTrue(chapter["topics"][1]["notified"])
        self.assertEqual(notify.topic_notices(STUDENT), {"parabola"})
        for body in ({"topic": "quadratics", "chapter": "riazi1_4"},  # it has practice
                     {"topic": "parabola", "chapter": "riazi1_5"},     # not in that chapter
                     {"topic": "parabola"}):
            self.assertEqual(self.post("/api/me/math/notify", body).status_code, 400, body)

    def test_a_topic(self):
        self.existing_student(grade="g11-exp")
        topic = self.get("/api/me/math/topic/quadratics")
        self.assertEqual((topic["chapter"], topic["where"]), ("riazi2_1", "Math 2 › Chapter 1 · Topic 2"), "the student's book")
        self.assertEqual(topic["covers"]["points"], ["The standard form", "Solving by factoring", "Solving with the discriminant (Δ)"])
        self.assertEqual(topic["covers"]["formula"], "ax² + bx + c = 0")
        self.assertEqual(topic["practice"]["note"], "Next question: Easy · two tries, with the solution")
        self.assertEqual(topic["after"]["label"], "Topic 3 · Quadratic functions")
        self.assertEqual((topic["after"]["practice"], topic["after"]["note"]), (False, "Practice soon"))
        for outcome in ("first_try", "missed", "second_try"):
            shared.record_answer(STUDENT, "high_school", "quadratics", "easy", outcome)
        topic = self.get("/api/me/math/topic/quadratics?chapter=riazi1_4")
        self.assertEqual(topic["recent"]["answers"], ["f", "m", "s"])
        self.assertEqual(topic["where"], "Math 1 › Chapter 4 · Topic 1")
        # One mastery in every book it is in.
        percents = {self.get(f"/api/me/math/chapter/{place}")["topics"][index]["percent"]
                    for place, index in (("riazi1_4", 0), ("hesaban1_1", 1), ("riazi2_1", 1))}
        self.assertEqual(len(percents), 1)
        last = self.get("/api/me/math/topic/precalculus")
        self.assertEqual(last["after"]["chapter"], "riazi1_5")
        self.assertEqual(self.client.get("/api/me/math/topic/parabola", headers=self.headers()).status_code, 400, "no practice")

    def test_the_search_index(self):
        self.existing_student(grade="g10")
        response = self.client.get("/api/me/math/search", headers=self.headers(language="fa"))
        self.assertEqual(response.status_code, 200)
        index = response.json()
        self.assertEqual((index["lang"], index["labels"]["practice"], index["labels"]["tutor"]), ("fa", "با تمرین", "فقط معلم"))
        self.assertEqual(index["chapters"][0][:2], ["riazi1_1", "مجموعه، الگو و دنباله"], "the student's own book first")
        self.assertEqual(index["chapters"][0][2], "دهم، ریاضی ۱، فصل ۱")
        again = self.client.get("/api/me/math/search", headers=dict(self.headers(language="fa"), **{"If-None-Match": response.headers["etag"]}))
        self.assertEqual(again.status_code, 304)

    def test_the_book_section_is_served(self):
        script, styles = self.client.get("/app/sections/book.js"), self.client.get("/app/sections/book.css")
        self.assertEqual((script.status_code, styles.status_code), (200, 200))
        self.assertIn("javascript", script.headers["content-type"])


class AppTutorForAnyTopicTests(TutorTestCase):
    def test_a_topic_without_practice(self):
        self.existing_student(grade="g11-math")
        screen = self.screen("one_sided_limits")
        self.assertEqual(screen["where"], "Math · Grade 11 · Math-Physics › One-sided limits")
        reply = self.ask("Why do we need two sides?", "one_sided_limits")
        self.assertEqual(reply["status"], "answer")
        prompt = self.provider.call_args.args[0][0]["content"]
        self.assertIn("Student: grade 11, Math-Physics stream", prompt)
        self.assertIn('Topic: One-sided limits (حدهای یک‌طرفه), in Hesaban 1 (حسابان ۱), chapter 5', prompt)
        self.assertIn(curriculum.TEXTBOOK_RULE, prompt)
        self.assertIn((STUDENT, STUDENT, "one_sided_limits"), ai._MEMORY_FALLBACK, "its own conversation")
        self.assertEqual(ai.ai_messages_today(STUDENT), 1, "the same daily limit")
        self.provider.side_effect = RuntimeError("down")
        self.assertEqual(self.ask("Again?", "one_sided_limits")["status"], "unavailable")
        self.assertEqual(ai.ai_messages_today(STUDENT), 1, "a failed call gives the message back")
        self.assertEqual(self.post("/api/me/tutor", {"question": "Hi", "topic": "astrology"}).status_code, 400)
