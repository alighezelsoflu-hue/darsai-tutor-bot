"""📚 Mini App plan B: the welcome in the app (language, grade, first course), /start's app welcome for new students
the app is open to, the 📚 button on the chat's home screen, and app links' sources (start_param)."""

from unittest.mock import patch

import config
from modules import activity, notify, stats, student
from modules.i18n import t
from modules.math import shared
from modules.ui import home, router, setup
from tests.test_miniapp import init_data
from tests.test_miniapp_app import OUTSIDER, AppTestCase
from tests.test_ui import STUDENT, button_update, run, text_update


class WelcomeInTheAppTests(AppTestCase):
    def test_a_new_student_gets_the_welcome_and_a_set_up_one_does_not(self):
        self.assertIs(self.me()["setup_done"], False)
        self.existing_student()
        self.assertIs(self.me()["setup_done"], True)

    def test_the_three_answers_are_the_chat_s_settings(self):
        data = self.post("/api/me/settings", {"name": "language", "value": "fa"}).json()
        self.assertEqual((data["lang"], data["setup_done"]), ("fa", False), "the next steps come in the new language")
        self.post("/api/me/settings", {"name": "level", "value": "middle_school"})
        data = self.post("/api/me/setup", {"course": "math"}).json()
        self.assertIs(data["setup_done"], True)
        saved = student.get_student(STUDENT)
        self.assertEqual((saved["language"], saved["setup_done"], saved["keyboard_version"]), ("fa", True, 0))
        self.assertEqual(shared.get_user_level(STUDENT, STUDENT), "middle_school")
        self.assertEqual(notify.wanted(STUDENT), set())

    def test_a_coming_soon_first_course_saves_notify_me(self):
        student.set_language(STUDENT, "fa")
        self.post("/api/me/setup", {"course": "physics"})
        self.assertEqual(notify._FALLBACK[(STUDENT, "physics")]["language"], "fa")
        self.assertTrue(student.get_student(STUDENT)["setup_done"])
        for body in ({"course": "astrology"}, {}, {"course": 3}):
            self.assertEqual(self.post("/api/me/setup", body).status_code, 400, body)
        self.assertEqual(self.post("/api/me/setup", {"course": "math"}, OUTSIDER).status_code, 403)

    def test_set_up_in_the_app_means_set_up_in_the_chat(self):
        self.post("/api/me/setup", {"course": "math"})
        run(home.start_command, text_update("/start"))
        texts = [call.args[0] for call in self.reply_text.call_args_list] + [call.args[1] for call in self.send_message.call_args_list]
        self.assertFalse(any(t("en", "setup.language", bot=config.BOT_NAME) in text for text in texts), "no setup questions")
        self.assertTrue(any(text.startswith(t("en", "welcome", bot=config.BOT_NAME)[:20]) for text in texts))

    def test_the_bottom_keyboard_comes_with_the_first_chat_message(self):
        self.post("/api/me/setup", {"course": "math"})
        run(setup.keyboard_notice, text_update("hello"))
        self.assertEqual(self.send_message.call_args.args[1], t("en", "keyboard.notice"))


class AppLinkSourceTests(AppTestCase):
    def test_a_new_student_s_app_link_source(self):
        self.client.get("/api/me", headers={"Authorization": f"tma {init_data(extra={'start_param': 'insta_ad'})}"})
        self.assertEqual(activity._FIRST_SEEN[STUDENT]["source"], "insta_ad")

    def test_only_valid_sources_and_only_for_new_students(self):
        self.client.get("/api/me", headers={"Authorization": f"tma {init_data(extra={'start_param': 'bad source!'})}"})
        self.assertIsNone(activity._FIRST_SEEN[STUDENT]["source"])
        stats._seen.clear()
        self.client.get("/api/me", headers={"Authorization": f"tma {init_data(extra={'start_param': 'later'})}"})
        self.assertIsNone(activity._FIRST_SEEN[STUDENT]["source"], "the first row is never changed")


class StartInTheChatTests(AppTestCase):
    def welcome_markup(self):
        call = self.reply_text.call_args or self.send_message.call_args
        return call, self.markup(call)

    def test_a_new_student_the_app_is_open_to_gets_the_app_welcome(self):
        run(home.start_command, text_update("/start"))
        call, markup = self.welcome_markup()
        text = call.args[0] if call is self.reply_text.call_args else call.args[1]
        self.assertEqual(text, t("en", "start.app_welcome", bot=config.BOT_NAME))
        (app,), (chat,) = markup.inline_keyboard
        self.assertEqual((app.text, app.web_app.url), (t("en", "btn.open_darsai"), config.MINIAPP_URL))
        self.assertEqual((chat.text, chat.callback_data), (t("en", "btn.setup_chat"), f"d1:{STUDENT}:su:s"))
        self.assertIs(student.get_student(STUDENT)["setup_done"], False, "nothing is set up yet")

    def test_continue_in_the_chat_asks_the_setup_questions(self):
        run(router.callback_router, button_update(f"d1:{STUDENT}:su:s"))
        sent = self.send_message.call_args or self.reply_text.call_args
        self.assertIn(t("en", "setup.language", bot=config.BOT_NAME).split("\n")[0], str(sent))

    def test_new_students_the_app_isn_t_open_to_get_the_chat_setup(self):
        with patch.object(config, "MINIAPP_TESTER_IDS", frozenset()):
            run(home.start_command, text_update("/start"))
        call, markup = self.welcome_markup()
        self.assertTrue(all(button.web_app is None for row in markup.inline_keyboard for button in row))
        self.assertIn(t("en", "setup.language", bot=config.BOT_NAME).split("\n")[0], str(call))

    def test_set_up_students_get_home_with_the_app_button_on_top(self):
        self.existing_student()
        run(home.start_command, text_update("/start"))
        markup = self.markup(self.send_message.call_args or self.reply_text.call_args)
        first = markup.inline_keyboard[0][0]
        self.assertEqual((first.text, first.web_app.url), (t("en", "btn.open_darsai"), config.MINIAPP_URL))
        with patch.object(config, "MINIAPP_TESTER_IDS", frozenset()):
            run(home.start_command, text_update("/start"))
        markup = self.markup(self.send_message.call_args or self.reply_text.call_args)
        self.assertIsNone(markup.inline_keyboard[0][0].web_app, "no app button for students it isn't open to")

    def test_no_app_button_in_groups(self):
        self.existing_student()
        run(home.start_command, text_update("/start", chat_type="group"))
        markup = self.markup(self.send_message.call_args or self.reply_text.call_args)
        self.assertTrue(all(button.web_app is None for row in markup.inline_keyboard for button in row))
