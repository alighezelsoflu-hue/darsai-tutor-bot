"""Mini App step 6b: /announce and the broadcast sender (modules/ui/announce.py, modules/broadcast.py), in memory.

The students who tapped «خبرم کن» for topics get one message each when they have practice (all their topics in it),
only after an admin confirmed /announce's preview, at most once, in the language of their latest tap. The SQL is in
tests/test_postgres.py.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import config
from modules import admin, broadcast, notify, privacy
from modules.i18n import t
from modules.math.curriculum import topic_name
from modules.ui import announce, router
from telegram.error import BadRequest, Forbidden, RetryAfter, TimedOut
from tests.test_ui import BOT, STUDENT, TelegramMocks, button_update, text_update

ADMIN = STUDENT
CONTEXT = SimpleNamespace(bot=BOT, args=[])


def run_and_wait(handler, update):
    """Run a handler, then let the background sending finish on the same event loop."""
    async def go():
        await handler(update, CONTEXT)
        await broadcast.wait()
    asyncio.run(go())


def result(user_id, topic):
    return notify._TOPIC_FALLBACK[(user_id, "math", topic)].get("result")


class AnnounceTests(TelegramMocks):
    def setUp(self):
        super().setUp()
        broadcast._tasks.clear()
        broadcast._again.clear()
        for patcher in (patch.object(config, "ADMIN_USER_IDS", frozenset({ADMIN})),
                        patch.object(admin, "ADMIN_USER_IDS", frozenset({ADMIN})),
                        patch.object(broadcast, "MESSAGES_PER_SECOND", 100000)):
            patcher.start()
            self.addCleanup(patcher.stop)
        notify.add_topic_notice(101, "quadratics", "fa")
        notify.add_topic_notice(102, "quadratics", "en")
        notify.add_topic_notice(101, "calculus", "fa")
        notify.add_topic_notice(103, "parabola", "en")  # no practice yet: waits

    def preview(self):
        asyncio.run(announce.announce_command(text_update("/announce"), CONTEXT))
        call = self.reply_text.call_args
        return call.args[0], self.markup(call)

    def confirm(self):
        run_and_wait(router.callback_router, button_update(f"d1:{ADMIN}:ann:go"))

    def sent_to(self, chat_id):
        return [call for call in self.send_message.call_args_list if call.args[0] == chat_id]

    def test_the_preview_counts_per_topic_and_sends_nothing(self):
        text, markup = self.preview()
        self.assertIn("Quadratic equations (quadratics): 2 students", text)
        self.assertIn(f"{topic_name('en', 'calculus')} (calculus): 1 student\n", text)
        self.assertIn("In all: 3 topic notices, 2 messages to 2 students: one message per student for all their topics", text)
        self.assertIn("Waiting for topics without practice yet: 1.", text)
        self.assertIn("Nothing is sent until you tap the button. /announce test sends you the message first.", text)
        self.assertEqual([(b.text, b.callback_data) for b in self.buttons(markup)], [("📣 Send 2 messages", f"d1:{ADMIN}:ann:go")])
        self.send_message.assert_not_called()
        self.assertIsNone(result(101, "quadratics"))

    def test_only_admins_in_a_private_chat(self):
        with patch.object(admin, "ADMIN_USER_IDS", frozenset()):
            asyncio.run(announce.announce_command(text_update("/announce"), CONTEXT))
            self.reply_text.assert_not_called()
            self.confirm()  # their own button, but no longer an admin
        asyncio.run(announce.announce_command(text_update("/announce", chat_type="group"), CONTEXT))
        self.reply_text.assert_not_called()
        self.send_message.assert_not_called()
        self.assertEqual(notify.announcement_counts(announce.ready_topics())["queued"], 0)

    def test_confirmed_each_student_gets_one_message_for_all_their_topics(self):
        self.preview()
        self.confirm()
        self.assertTrue(self.edit_text.call_args.args[0].startswith("📣 Sending 2 messages (3 topic notices) in the background"))
        (fa,) = self.sent_to(101)
        names = [topic_name("fa", "quadratics"), topic_name("fa", "calculus")]  # the books' order: 10th, then 12th
        self.assertEqual(fa.args[1], t("fa", "announce.topics_ready", topics=f"• {names[0]}\n• {names[1]}"))
        self.assertEqual([(b.text, b.callback_data) for b in self.buttons(self.markup(fa))], [
            (t("fa", "btn.practice_named", topic=names[0]), "d1:101:c:math:prac:n:quadratics"),
            (t("fa", "btn.practice_named", topic=names[1]), "d1:101:c:math:prac:n:calculus"),
        ])
        (en,) = self.sent_to(102)
        self.assertEqual(en.args[1], t("en", "announce.topic_ready", topic="Quadratic equations"))
        self.assertTrue(en.args[1].startswith("🔔 Practice is ready: Quadratic equations\n"))
        self.assertEqual(self.sent_to(103), [], "its topic has no practice yet")
        (done,) = self.sent_to(ADMIN)
        self.assertEqual(done.args[1], "📣 Topic practice notices: done. 2 sent, 0 blocked the bot or never started it, 0 failed.")
        self.assertEqual({result(101, "quadratics"), result(102, "quadratics"), result(101, "calculus")}, {"sent"})
        # Again: nothing more is sent.
        self.send_message.reset_mock()
        text, markup = self.preview()
        self.assertIn("Nobody is waiting for a topic that has practice now.", text)
        self.assertIsNone(markup)
        self.confirm()
        self.assertEqual(self.edit_text.call_args.args[0], "📣 Nothing new to send: it was sent already.")
        self.send_message.assert_not_called()

    def test_blocked_failed_and_flood_control(self):
        notify.add_topic_notice(104, "quadratics", "en")
        notify.add_topic_notice(105, "quadratics", "en")
        tries = {}

        async def send(chat_id, *args, **kwargs):
            tries[chat_id] = tries.get(chat_id, 0) + 1
            if chat_id == 101:
                raise Forbidden("Forbidden: bot was blocked by the user")
            if chat_id == 102:
                raise BadRequest("Chat not found")
            if chat_id == 104:
                raise TimedOut()
            if chat_id == 105 and tries[chat_id] == 1:
                raise RetryAfter(3)
            return SimpleNamespace(message_id=78)

        self.send_message.side_effect = send
        with patch.object(broadcast, "retry_seconds", lambda error: 0):
            self.confirm()
        self.assertEqual(tries[104], 1, "a timeout may have delivered it: never sent twice")
        self.assertEqual(tries[105], 2, "flood control refused it: sent again after the wait")
        self.assertEqual((result(101, "quadratics"), result(101, "calculus"), result(102, "quadratics"),
                          result(104, "quadratics"), result(105, "quadratics")),
                         ("blocked", "blocked", "blocked", "failed", "sent"))
        report = self.sent_to(ADMIN)[-1].args[1]
        self.assertEqual(report, "📣 Topic practice notices: done. 1 sent, 2 blocked the bot or never started it, 1 failed.")

    def test_a_claimed_message_is_never_sent_again(self):
        """A crash after claiming (before or while sending) leaves it marked: no later run sends it."""
        notify.queue_announcements(announce.ready_topics(), ADMIN)
        claimed = notify.claim_announcements(1)
        self.assertEqual(claimed, [(101, "math", "fa", ["calculus", "quadratics"])], "all of a student's topics at once")
        run_and_wait(router.callback_router, button_update(f"d1:{ADMIN}:ann:go"))
        self.assertEqual(self.sent_to(101), [])
        self.assertEqual(len(self.sent_to(102)), 1)
        self.assertEqual((result(101, "calculus"), result(101, "quadratics")), ("sending", "sending"))

    def test_a_clean_stop_puts_back_what_was_never_tried(self):
        notify.queue_announcements(announce.ready_topics(), ADMIN)

        async def scenario():
            started, release = asyncio.Event(), asyncio.Event()

            async def send(chat_id, *args, **kwargs):
                started.set()
                await release.wait()

            self.send_message.side_effect = send
            broadcast.start(BOT, announce.CAMPAIGN, started_by=ADMIN)
            await started.wait()
            await broadcast.stop()  # shutdown while the first message is on its way

        asyncio.run(scenario())
        self.assertEqual((result(101, "calculus"), result(101, "quadratics")), ("sending", "sending"),
                         "in flight: maybe delivered, so never sent again")
        self.assertIsNone(result(102, "quadratics"), "never tried: put back")
        self.assertEqual(notify.announcement_counts(announce.ready_topics())["queued"], 1)
        self.send_message.side_effect = None
        self.send_message.reset_mock()
        asyncio.run(self.resume())
        self.assertEqual(sorted(call.args[0] for call in self.send_message.call_args_list), sorted([102, ADMIN]))

    async def resume(self):
        await broadcast.resume(BOT, [announce.CAMPAIGN])
        await broadcast.wait()

    def test_after_a_restart_only_what_an_admin_confirmed_is_sent(self):
        asyncio.run(self.resume())
        self.send_message.assert_not_called()  # nothing confirmed: a deploy never sends by itself
        notify.queue_announcements(["quadratics"], ADMIN)
        asyncio.run(self.resume())
        self.assertEqual(sorted(call.args[0] for call in self.send_message.call_args_list), sorted([101, 102, ADMIN]))
        self.assertEqual(self.sent_to(101)[0].args[1], t("fa", "announce.topic_ready", topic=topic_name("fa", "quadratics")))
        self.assertIsNone(result(101, "calculus"), "not confirmed")
        self.assertEqual(notify.announcement_counts(announce.ready_topics())["ready"], {"calculus": 1})

    def test_confirmed_while_sending_goes_out_in_the_same_run(self):
        notify.queue_announcements(["quadratics"], ADMIN)

        async def scenario():
            started, release = asyncio.Event(), asyncio.Event()

            async def send(chat_id, *args, **kwargs):
                if chat_id != ADMIN:
                    started.set()
                    await release.wait()

            self.send_message.side_effect = send
            self.assertTrue(broadcast.start(BOT, announce.CAMPAIGN, started_by=ADMIN))
            await started.wait()
            notify.queue_announcements(["calculus"], ADMIN)
            self.assertFalse(broadcast.start(BOT, announce.CAMPAIGN, started_by=ADMIN), "already sending")
            release.set()
            await broadcast.wait()

        asyncio.run(scenario())
        self.assertEqual({result(101, "quadratics"), result(102, "quadratics"), result(101, "calculus")}, {"sent"})
        self.assertEqual(len(self.sent_to(ADMIN)), 1, "one final report")

    def test_deleted_students_get_nothing(self):
        notify.queue_announcements(announce.ready_topics(), ADMIN)
        privacy.delete_student(101)
        asyncio.run(self.resume())
        self.assertEqual(sorted(call.args[0] for call in self.send_message.call_args_list), sorted([102, ADMIN]))

    def test_the_logs_have_counts_only(self):
        self.send_message.side_effect = Forbidden("Forbidden: bot was blocked by the user")
        with self.assertLogs("modules.broadcast", "INFO") as logs:
            self.confirm()
        self.assertTrue(any("finished: 0 sent, 2 blocked" in line for line in logs.output), logs.output)
        self.assertFalse(any(str(user) in line for line in logs.output for user in (101, 102, ADMIN)))

    def test_the_app_button_for_students_the_app_is_open_to(self):
        with patch.object(config, "MINIAPP_URL", "https://darsai.example/app"):
            self.assertEqual(len(self.buttons(announce.notice_message(101, ["quadratics"], "fa").markup)), 1)
            with patch.object(config, "MINIAPP_FOR_EVERYONE", True):
                delivery = announce.notice_message(101, ["quadratics"], "fa")
        rows = delivery.markup.inline_keyboard
        self.assertEqual(rows[1][0].text, t("fa", "btn.open_darsai"))
        self.assertEqual(rows[1][0].web_app.url, "https://darsai.example/app")

    def test_retry_after_waits_as_asked_within_bounds(self):
        self.assertEqual(broadcast.retry_seconds(RetryAfter(7)), 7)
        self.assertEqual(broadcast.retry_seconds(RetryAfter(0)), 1)
        self.assertEqual(broadcast.retry_seconds(RetryAfter(100000)), broadcast.MAX_RETRY_AFTER_SECONDS)

    def test_the_latest_tap_s_language_and_at_most_three_practice_buttons(self):
        for topic in ("linear_equations", "algebra", "precalculus"):
            notify.add_topic_notice(106, topic, "en")
        notify.add_topic_notice(106, "calculus", "fa")
        notify._TOPIC_FALLBACK[(106, "math", "calculus")]["created_at"] += 60  # tapped last, in Persian
        self.confirm()
        (message,) = self.sent_to(106)
        self.assertTrue(message.args[1].startswith(t("fa", "announce.topics_ready", topics="").split("\n")[0]))
        self.assertEqual(message.args[1].count("• "), 4)
        practice = [b.callback_data.rsplit(":", 1)[1] for b in self.buttons(self.markup(message))]
        self.assertEqual(practice, ["linear_equations", "algebra", "precalculus"], "the books' order, at most three")
        self.assertEqual({result(106, topic) for topic in ("linear_equations", "algebra", "precalculus", "calculus")}, {"sent"})

    def test_announce_test_sends_both_forms_to_the_admin_only(self):
        asyncio.run(announce.announce_command(text_update("/announce test"), SimpleNamespace(bot=BOT, args=["test"])))
        intro, single, grouped = [call.args[0] for call in self.reply_text.call_args_list]
        self.assertTrue(intro.startswith("📣 /announce test: the two forms"))
        first = announce.in_map_order(announce.ready_topics())
        self.assertEqual(single, t("en", "announce.topic_ready", topic=topic_name("en", first[0])))
        self.assertEqual(grouped, t("en", "announce.topics_ready", topics="\n".join(f"• {topic_name('en', topic)}" for topic in first[:4])))
        buttons = self.buttons(self.markup(self.reply_text.call_args_list[2]))
        self.assertEqual(len([b for b in buttons if b.callback_data]), 3, "at most three ✍️ Practice buttons")
        self.send_message.assert_not_called()
        self.assertEqual(notify.announcement_counts(announce.ready_topics())["queued"], 0)
        self.assertIsNone(result(101, "quadratics"))
        with patch.object(admin, "ADMIN_USER_IDS", frozenset()):
            self.reply_text.reset_mock()
            asyncio.run(announce.announce_command(text_update("/announce test"), SimpleNamespace(bot=BOT, args=["test"])))
            self.reply_text.assert_not_called()
