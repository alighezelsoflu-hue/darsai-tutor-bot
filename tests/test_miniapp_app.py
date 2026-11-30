"""📚 Mini App step 2: who may use the app, GET /api/me (the five tabs), the changes, the hand-offs to the chat,
Delete my data from the app, and the 🔥 streak."""

import asyncio
import threading
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from telegram import MenuButtonDefault, MenuButtonWebApp
from telegram.error import BadRequest, Forbidden, TimedOut
from telegram.ext import ExtBot

import config
import main
from modules import activity, app_views, input_mode, miniapp, notify, premium, ratelimit, stats, student
from modules.activity import utc_today
from modules.i18n import t
from modules.math import shared
from modules.math.topics import LEVEL_ORDER
from modules.ui import miniapp as miniapp_ui
from modules.ui.privacy import policy_body
from tests.test_miniapp import ADMIN, TESTER, init_data, run_async
from tests.test_ui import STUDENT, TelegramMocks, text_update

OUTSIDER = 777


class StreakTests(TelegramMocks):
    def test_days_in_a_row_up_to_today_or_yesterday(self):
        today = date(2026, 11, 24)
        days = [today - timedelta(days=n) for n in (0, 1, 2, 4)]
        self.assertEqual(app_views.streak(days, today), 3)
        self.assertEqual(app_views.streak(days[1:], today), 2, "today isn't over: yesterday's streak still counts")
        self.assertEqual(app_views.streak([today - timedelta(days=2)], today), 0)
        self.assertEqual(app_views.streak([], today), 0)

    def test_the_week_starts_on_saturday_in_persian_and_monday_in_english(self):
        tuesday = date(2026, 11, 24)
        fa = app_views.week("fa", [tuesday, tuesday - timedelta(days=3)], tuesday)
        self.assertEqual([d["label"] for d in fa], ["ش", "ی", "د", "س", "چ", "پ", "ج"])
        self.assertEqual([d["active"] for d in fa], [True, False, False, True, False, False, False])
        self.assertEqual([d["today"] for d in fa].index(True), 3)
        self.assertEqual([d["future"] for d in fa], [False] * 4 + [True] * 3)
        en = app_views.week("en", [tuesday], tuesday)
        self.assertEqual([d["label"] for d in en][:2], ["Mo", "Tu"])
        self.assertTrue(en[1]["today"])

    def test_one_student_s_days_with_their_practice_answers(self):
        activity.mark_active(STUDENT)
        shared.record_answer(STUDENT, "high_school", "algebra", "easy", "first_try")
        activity.mark_active(7)
        self.assertEqual(activity.days_active(STUDENT, utc_today()), {utc_today(): 1})
        self.assertEqual(activity.days_active(STUDENT, utc_today() + timedelta(days=1)), {})


class AppTestCase(TelegramMocks):
    """The page's API as a tester (STUDENT), with the routes only (no startup)."""

    def setUp(self):
        super().setUp()
        self.client = TestClient(main.api)
        for patcher in (
            patch.multiple(config, ADMIN_USER_IDS=frozenset({ADMIN}), MINIAPP_TESTER_IDS=frozenset({STUDENT, TESTER}),
                           MINIAPP_FOR_EVERYONE=False, MINIAPP_URL="https://darsai.example/app"),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.set_menu = self._patch(ExtBot, "set_chat_menu_button", True)

    def headers(self, user_id=STUDENT, language="en"):
        return {"Authorization": f"tma {init_data(user_id=user_id, language=language)}"}

    def me(self, user_id=STUDENT, language="en"):
        response = self.client.get("/api/me", headers=self.headers(user_id, language))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def post(self, path, body, user_id=STUDENT, language="en"):
        return self.client.post(path, json=body, headers=self.headers(user_id, language))


class AccessTests(AppTestCase):
    def test_launch_data_is_needed_everywhere(self):
        for path in ("/api/me", "/api/me/progress"):
            self.assertEqual(self.client.get(path).status_code, 401)
        for path in ("/api/me/settings", "/api/me/premium", "/api/me/notify", "/api/me/handoff", "/api/me/delete"):
            self.assertEqual(self.client.post(path, json={}).status_code, 401, path)

    def test_only_testers_and_admins_while_it_is_not_for_everyone(self):
        self.me(STUDENT)
        self.me(ADMIN)
        refused = self.client.get("/api/me", headers=self.headers(OUTSIDER))
        self.assertEqual((refused.status_code, refused.json()["detail"]), (403, "closed"))
        self.assertEqual(self.post("/api/me/notify", {"course": "physics"}, OUTSIDER).status_code, 403)
        self.assertEqual(self.client.get("/api/me/progress", headers=self.headers(OUTSIDER)).status_code, 403)
        self.assertEqual(notify.wanted(OUTSIDER), set(), "nothing is saved for them")
        ping = self.client.post("/api/miniapp/ping", json={"total_ms": 1}, headers=self.headers(OUTSIDER))
        self.assertEqual(ping.status_code, 200, "the ping still measures every open")

    def test_someone_who_may_not_use_the_app_loses_the_menu_button(self):
        self.client.get("/api/me", headers=self.headers(OUTSIDER))
        call = self.set_menu.call_args
        self.assertEqual(call.kwargs["chat_id"], OUTSIDER)
        self.assertIsInstance(call.kwargs["menu_button"], MenuButtonDefault)

    def test_for_everyone(self):
        with patch.object(config, "MINIAPP_FOR_EVERYONE", True):
            self.me(OUTSIDER)
            self.assertEqual(run_async(miniapp_ui.setup_menu_buttons(main.telegram_app.bot)), [])
        (call,) = self.set_menu.call_args_list
        self.assertNotIn("chat_id", call.kwargs, "the bot's default button: everyone")
        self.assertIsInstance(call.kwargs["menu_button"], MenuButtonWebApp)

    def test_app_command_for_everyone(self):
        with patch.object(config, "MINIAPP_FOR_EVERYONE", True):
            asyncio.run(miniapp_ui.app_command(text_update("/app", user_id=OUTSIDER), SimpleNamespace(bot=main.telegram_app.bot)))
        self.assertIn("📚", self.reply_text.call_args.args[0])

    def test_reads_and_writes_use_the_speed_limit(self):
        with patch.multiple(config, RATE_LIMIT_ACTIONS=1, RATE_LIMIT_API_READS=1):
            self.me()
            self.assertEqual(self.client.get("/api/me", headers=self.headers()).status_code, 429)
            self.assertEqual(self.post("/api/me/notify", {"course": "physics"}).status_code, 200)
            self.assertEqual(self.post("/api/me/notify", {"course": "chemistry"}).status_code, 429)
        self.assertEqual(notify.wanted(STUDENT), {"physics"})


class TodayTests(AppTestCase):
    def test_opening_the_app_counts_as_using_darsai_today(self):
        data = self.me()
        self.assertEqual(activity.days_active(STUDENT, utc_today()), {utc_today(): 0})
        self.assertEqual(data["today"]["streak"], "🔥 1-day streak")
        self.assertTrue(any(day["today"] and day["active"] for day in data["today"]["week"]))
        stats._seen.clear()
        activity._FALLBACK[(utc_today() - timedelta(days=1), STUDENT)] = {"practice_answers": 2}
        self.assertEqual(self.me()["today"]["streak"], "🔥 2-day streak")

    def test_a_new_student_starts_and_a_practising_one_continues(self):
        start = self.me()["today"]["continue"]
        self.assertTrue(start["label"].startswith("▶️ Start: "))
        self.assertIn("Math", start["where"])
        shared.record_answer(STUDENT, "high_school", "quadratics", "easy", "first_try")
        today = self.me()["today"]
        self.assertEqual(today["continue"]["label"], "▶️ Continue: " + t("en", "topic.quadratics"))
        self.assertEqual(today["goal"], {"done": 1, "target": 5, "text": "✍️ Today's goal: 1 of 5 practice answers"})
        for _ in range(4):
            shared.record_answer(STUDENT, "high_school", "quadratics", "easy", "first_try")
        self.assertEqual(self.me()["today"]["goal"]["text"], "🎉 Today's goal is done: 5 practice answers")

    def test_persian(self):
        student.set_language(STUDENT, "fa")
        data = self.me(language="en")  # the language chosen in the bot wins over Telegram's
        self.assertEqual(data["lang"], "fa")
        self.assertEqual(data["today"]["streak"], "🔥 ۱ روز پشت سر هم")
        self.assertEqual(data["today"]["week"][0]["label"], "ش")
        self.assertEqual(data["today"]["goal"]["text"], "✍️ هدف امروز: ۰ از ۵ تمرین")
        self.assertEqual(data["labels"]["notify"], t("fa", "btn.notify"))
        self.assertEqual([tool["label"] for tool in data["today"]["tools"]], [t("fa", "btn.tutor"), t("fa", "btn.solve"), t("fa", "btn.plot")])

    def test_the_name_in_the_launch_data_is_never_sent_back_or_stored(self):
        response = self.client.get("/api/me", headers=self.headers())
        for private in ("Sara", "Ahmadi", "sara_a", "userpic"):
            self.assertNotIn(private, response.text)
        self.assertNotIn("Sara", repr(student._FALLBACK) + repr(activity._FALLBACK) + repr(activity._FIRST_SEEN))


class TabTests(AppTestCase):
    def test_courses_konkur_profile_and_progress(self):
        notify.add_notice(STUDENT, "physics", "en")
        premium.set_choice(STUDENT, "photo", True, "menu", "en")
        data = self.me()
        courses = {course["id"]: course for course in data["courses"]}
        self.assertEqual((courses["math"]["live"], courses["math"]["soon"]), (True, ""))
        self.assertEqual(courses["physics"]["notified"], True)
        self.assertEqual(courses["chemistry"]["notified"], False)
        self.assertEqual(courses["konkur"]["kind"], "exam")
        self.assertEqual(courses["konkur"]["soon"], t("en", "soon.konkur"))
        profile = data["profile"]
        self.assertEqual(profile["language"], "en")
        self.assertEqual([level["id"] for level in profile["levels"]], list(LEVEL_ORDER))
        self.assertEqual(profile["levels"][1]["label"], t("en", "level.high_school"))
        self.assertEqual([c["id"] for c in profile["premium"]["choices"] if c["picked"]], ["photo"])
        self.assertTrue(profile["premium"]["thanks"])
        self.assertEqual(profile["privacy"], policy_body("en"))
        self.assertEqual(profile["delete_confirm"], t("en", "delete.confirm"))
        self.assertEqual(data["progress"]["title"], "📊 My progress")


class ChangeTests(AppTestCase):
    def test_language_and_grade_are_the_chat_settings(self):
        data = self.post("/api/me/settings", {"name": "language", "value": "fa"}).json()
        self.assertEqual((data["lang"], student.get_student(STUDENT)["language"]), ("fa", "fa"))
        self.post("/api/me/settings", {"name": "level", "value": "university"})
        self.assertEqual(shared.get_user_level(STUDENT, STUDENT), "university")
        for body in ({"name": "language", "value": "de"}, {"name": "level", "value": "x"}, {"name": "admin", "value": "1"},
                     {"name": "language"}, {"value": "fa"}):
            self.assertEqual(self.post("/api/me/settings", body).status_code, 400, body)

    def test_premium_picks_are_saved_as_made_in_the_app(self):
        data = self.post("/api/me/premium", {"choice": "konkur", "picked": True}).json()
        self.assertEqual([c["id"] for c in data["profile"]["premium"]["choices"] if c["picked"]], ["konkur"])
        self.assertEqual(premium._FALLBACK[(STUDENT, "konkur")]["source"], "app")
        self.post("/api/me/premium", {"choice": "konkur", "picked": False})
        self.assertEqual(premium.get_choices(STUDENT), [])
        for body in ({"choice": "nope", "picked": True}, {"choice": "konkur", "picked": "yes"}, {"choice": "konkur"}):
            self.assertEqual(self.post("/api/me/premium", body).status_code, 400, body)

    def test_notify_me_only_for_coming_soon_courses(self):
        student.set_language(STUDENT, "fa")
        data = self.post("/api/me/notify", {"course": "konkur"}).json()
        self.assertTrue(next(c for c in data["courses"] if c["id"] == "konkur")["notified"])
        self.assertEqual(notify._FALLBACK[(STUDENT, "konkur")]["language"], "fa")
        self.assertEqual(self.post("/api/me/notify", {"course": "math"}).status_code, 400)
        self.assertEqual(self.post("/api/me/notify", {"course": "astrology"}).status_code, 400)

    def test_bodies_must_be_small_json_objects(self):
        headers = self.headers()
        self.assertEqual(self.client.post("/api/me/notify", content=b"not json", headers=headers).status_code, 400)
        self.assertEqual(self.client.post("/api/me/notify", json=["physics"], headers=headers).status_code, 400)
        self.assertEqual(self.client.post("/api/me/notify", json={"course": "x" * 2000}, headers=headers).status_code, 413)


class HandoffTests(AppTestCase):
    def handoff(self, action):
        return self.post("/api/me/handoff", {"action": action})

    def test_continue_sends_a_question_to_the_private_chat(self):
        self.existing_student()
        self.assertEqual(self.handoff("continue").json(), {"ok": True})
        sent = self.send_message.call_args
        self.assertEqual(sent.args[0], STUDENT, "a new message in the student's private chat")
        question = shared.get_active_question(STUDENT, STUDENT)
        self.assertEqual(question["message_ids"], [78], "typed answers in the chat answer it")
        self.reply_text.assert_not_called()

    def test_continue_reopens_the_unfinished_question(self):
        self.existing_student()
        self.handoff("continue")
        first = shared.get_active_question(STUDENT, STUDENT)["id"]
        self.handoff("continue")
        self.assertEqual(shared.get_active_question(STUDENT, STUDENT)["id"], first)

    def test_the_tools_open_in_the_chat(self):
        for action in ("tutor", "solve", "plot"):
            self.handoff(action)
            self.assertEqual(input_mode.get_input_mode(STUDENT, STUDENT)["mode"], action)
            self.assertEqual(self.send_message.call_args.args[0], STUDENT)
        self.handoff("math")
        self.assertTrue(self.send_message.call_args.args[1].startswith("📐 Math"))

    def test_in_the_student_s_language(self):
        student.set_language(STUDENT, "fa")
        self.handoff("tutor")
        self.assertIn("معلم", self.send_message.call_args.args[1])

    def test_a_student_who_never_started_the_bot(self):
        self.send_message.side_effect = Forbidden("bot can't initiate conversation with a user")
        response = self.handoff("tutor")
        self.assertEqual((response.status_code, response.json()["detail"]), (409, "chat"))

    def test_a_student_the_bot_never_had_an_update_from(self):
        """Once the app is for everyone, the 📚 button can be opened before pressing Start."""
        self.send_message.side_effect = BadRequest("Chat not found")
        response = self.handoff("tutor")
        self.assertEqual((response.status_code, response.json()["detail"]), (409, "chat"))

    def test_other_telegram_failures(self):
        for error in (BadRequest("Message is too long"), TimedOut()):
            self.send_message.side_effect = error
            with self.assertLogs("modules.ui.miniapp", "WARNING"):
                response = self.handoff("tutor")
            self.assertEqual((response.status_code, response.json()["detail"]), (502, "telegram"), error)

    def test_unknown_actions(self):
        for action in ("stats", "", None):
            self.assertEqual(self.post("/api/me/handoff", {"action": action}).status_code, 400)

    def test_on_the_bot_s_own_event_loop(self):
        """run_local.py serves the app from another thread: the bot's calls run on the polling loop."""
        loop = asyncio.new_event_loop()
        thread = threading.Thread(target=loop.run_forever, daemon=True)
        thread.start()
        seen = []

        async def where():
            seen.append(asyncio.get_running_loop())
            return "done"

        try:
            miniapp_ui.bind(main.telegram_app, loop)
            self.assertEqual(asyncio.run(miniapp_ui.on_bot_loop(where())), "done")
            self.assertIs(seen[0], loop)
        finally:
            miniapp_ui.bind(main.telegram_app)
            loop.call_soon_threadsafe(loop.stop)
            thread.join(2)
            loop.close()


class DeleteTests(AppTestCase):
    def test_delete_my_data_from_the_app(self):
        self.me()
        student.set_language(STUDENT, "fa")
        notify.add_notice(STUDENT, "physics", "fa")
        self.assertEqual(self.post("/api/me/delete", {}).status_code, 400, "asks first")
        self.assertEqual(self.post("/api/me/delete", {"confirm": "yes"}).status_code, 400)
        response = self.post("/api/me/delete", {"confirm": True})
        self.assertEqual(response.json(), {"text": t("fa", "delete.done")})
        self.assertEqual(student.get_student(STUDENT)["language"], None)
        self.assertEqual(notify.wanted(STUDENT), set())
        self.assertNotIn(STUDENT, stats._seen, "forgotten in this process too")
        self.assertEqual(ratelimit.ACTIONS.students(), 0)
