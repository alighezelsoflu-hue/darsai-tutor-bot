"""The SQL against a real PostgreSQL. Skipped unless TEST_DATABASE_URL is set.

Every test starts by dropping all darsai_* tables, so TEST_DATABASE_URL must name a database whose name contains
"test" (the tests refuse to run otherwise). Never point it at production.

CI runs these against a PostgreSQL service (.github/workflows/tests.yml). Locally, with a throwaway server
created with `initdb -E UTF8 --locale=C` (the tests refuse a server that isn't UTF-8):
    TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55432/darsai_test python -m unittest tests.test_postgres
"""

import os
import random
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from urllib.parse import urlparse

import psycopg

import config
import main
from modules import activity, ai, db, input_mode, migrations, miniapp, notify, premium, privacy, stats, student
from modules.db import connection
from modules.i18n import t
from modules.math import practice_flow as flow
from modules.math import shared
from modules.ui import home, router, setup, typed
from tests.test_ui import STUDENT, TelegramMocks, button_update, run, text_update

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()

ALL_TABLES = {
    "darsai_ai_messages", "darsai_ai_usage", "darsai_student", "darsai_user_profile", "darsai_mastery",
    "darsai_active_question", "darsai_input_mode", "darsai_daily_activity", "darsai_premium_waitlist",
    "darsai_course_notify", "darsai_first_seen", "darsai_schema_version", "darsai_miniapp_ping", "darsai_topic_notify",
}


def older_database(first_seen: bool = True, setup_columns: bool = True) -> None:
    """A database as a version from before migrations left it: no darsai_schema_version, and without the parts
    added later (darsai_first_seen came with the start links, the setup columns with the course home).
    """
    with connection() as conn, conn.cursor() as cur:
        migrations._baseline(cur)
        if not setup_columns:
            cur.execute("ALTER TABLE darsai_student DROP COLUMN setup_done, DROP COLUMN keyboard_version")
        if not first_seen:
            cur.execute("DROP TABLE darsai_first_seen")


def execute(sql: str, params=()):
    with connection() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall() if cur.description else None


def old_answer(user_id: int, level: str = "high_school", topic: str = "algebra") -> None:
    """A practice answer in a database from before migration 4 (record_answer needs its recent column)."""
    execute("INSERT INTO darsai_mastery (user_id, level, topic, mastery, correct_count) VALUES (%s, %s, %s, 0.18, 1)",
            (user_id, level, topic))


@unittest.skipUnless(TEST_DATABASE_URL, "TEST_DATABASE_URL is not set")
class PostgresTests(TelegramMocks):
    @classmethod
    def setUpClass(cls):
        name = urlparse(TEST_DATABASE_URL).path.lstrip("/")
        if "test" not in name.lower():
            raise RuntimeError(f"TEST_DATABASE_URL must name a test database (its name must contain 'test'), not {name!r}.")
        cls._database = patch.object(db, "DATABASE_URL", TEST_DATABASE_URL)
        cls._database.start()
        (encoding,) = execute("SHOW server_encoding")[0]
        encoding = encoding.decode() if isinstance(encoding, bytes) else encoding
        if encoding.upper() not in ("UTF8", "UTF-8"):
            db.close_pool()
            cls._database.stop()
            raise RuntimeError(
                f"The test database's server encoding is {encoding}, not UTF8, so text comes back as bytes and every "
                "test would fail. Create the server with: initdb -E UTF8 --locale=C …"
            )

    @classmethod
    def tearDownClass(cls):
        db.close_pool()
        cls._database.stop()

    def setUp(self):
        super().setUp()
        self.assertTrue(db.db_configured())
        with connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT tablename FROM pg_tables WHERE schemaname = current_schema() AND tablename LIKE 'darsai%%'")
            for (table,) in cur.fetchall():
                cur.execute(f'DROP TABLE "{table}" CASCADE')

    def tables(self):
        rows = execute("SELECT tablename FROM pg_tables WHERE schemaname = current_schema() AND tablename LIKE 'darsai%%'")
        return {table for (table,) in rows}

    # ---------------------------------------------------------------- startup

    def test_startup_creates_every_table_and_can_run_again(self):
        with self.assertLogs("modules.migrations", "INFO") as logs:
            main.init_databases()
        self.assertIn("Database migration 1 applied: baseline: every table as of 2026-11-22", logs.output[0])
        self.assertIn("Database migration 2 applied: Mini App reachability test: darsai_miniapp_ping", logs.output[1])
        self.assertIn("Database migration 3 applied: Mini App streak: darsai_daily_activity by student", logs.output[2])
        self.assertIn("Database migration 4 applied: Topics by grade: grade and stream, the last five answers, topic notices",
                      logs.output[3])
        self.assertIn("Database migration 5 applied: Topic announcements: queued, notified and the result per topic notice",
                      logs.output[4])
        self.assertIn("Database migration 6 applied: No repeats: the questions each student saw last per topic", logs.output[5])
        self.assertIn("Database schema version 6.", logs.output[-1])
        with self.assertLogs("modules.migrations", "INFO") as logs:
            main.init_databases()
        self.assertEqual(len(logs.output), 1, "nothing to apply the second time")
        self.assertEqual(self.tables(), ALL_TABLES)
        self.assertEqual(execute("SELECT COUNT(*) FROM darsai_student"), [(0,)])
        self.assertEqual(execute("SELECT version, name FROM darsai_schema_version ORDER BY version"), [
            (1, "baseline: every table as of 2026-11-22"), (2, "Mini App reachability test: darsai_miniapp_ping"),
            (3, "Mini App streak: darsai_daily_activity by student"),
            (4, "Topics by grade: grade and stream, the last five answers, topic notices"),
            (5, "Topic announcements: queued, notified and the result per topic notice"),
            (6, "No repeats: the questions each student saw last per topic")])

    def test_production_today_only_records_version_1(self):
        older_database()  # the schema production has now, without darsai_schema_version
        student.set_language(1, "fa")
        student.finish_setup(1, 1)
        student.set_language(2, "en")  # a new student in the middle of setup
        old_answer(1)
        activity.mark_active(3, source="insta")
        before = {table: execute(f"SELECT COUNT(*) FROM {table}") for table in self.tables()}
        main.init_databases()
        self.assertEqual(migrations.schema_version(), 6)
        self.assertEqual(self.tables() - set(before), {"darsai_schema_version", "darsai_miniapp_ping", "darsai_topic_notify"})
        self.assertEqual({table: execute(f"SELECT COUNT(*) FROM {table}") for table in before}, before)
        self.assertEqual(student.get_student(2)["setup_done"], False, "still gets the setup questions")
        self.assertEqual(student.get_student(1)["keyboard_version"], 1)

    def test_upgrade_marks_every_known_student_as_set_up(self):
        older_database(setup_columns=False)  # before the course home
        activity.mark_active(1)  # seen by the tracker
        student.set_language(2, "fa")
        old_answer(3)  # missing from darsai_first_seen
        main.init_databases()
        rows = execute("SELECT user_id, language, setup_done, keyboard_version FROM darsai_student ORDER BY user_id")
        self.assertEqual(rows, [(1, None, True, 0), (2, "fa", True, 0), (3, None, True, 0)])
        # A student who is new after the upgrade gets setup, and a later startup doesn't mark them as done.
        activity.mark_active(10)
        student.set_language(10, "en")
        main.init_databases()
        self.assertFalse(student.get_student(10)["setup_done"])
        self.assertFalse(student.claim_keyboard_version(10, 1), "no notice before setup")
        self.assertTrue(student.finish_setup(10, 1))
        self.assertFalse(student.finish_setup(10, 1))
        self.assertEqual(student.get_student(10), {"language": "en", "level": None, "setup_done": True, "keyboard_version": 1,
                                                   "grade": None, "stream": None})
        self.assertTrue(student.finish_setup(11, 1), "no row yet")
        # Existing students get the keyboard notice once; /start's welcome counts too.
        self.assertTrue(student.claim_keyboard_version(1, 1))
        self.assertFalse(student.claim_keyboard_version(1, 1))
        self.assertTrue(student.claim_keyboard_version(2, 1, only_set_up=False))
        self.assertFalse(student.claim_keyboard_version(2, 1))

    def test_first_seen_backfill_keeps_the_earliest_time(self):
        older_database(first_seen=False, setup_columns=False)  # before the start links
        today = activity.utc_today()
        execute("INSERT INTO darsai_ai_messages (chat_id, user_id, role, content, created_at) VALUES "
                "(70, 70, 'user', 'hi', NOW() - INTERVAL '30 days'), (70, 70, 'user', 'again', NOW())")
        execute("INSERT INTO darsai_ai_usage (user_id, day, count) VALUES (60, %s, 2)", (today - timedelta(days=2),))
        execute("INSERT INTO darsai_daily_activity (day, user_id) VALUES (%s, 1), (%s, 1)", (today - timedelta(days=5), today))
        execute("INSERT INTO darsai_premium_waitlist (user_id, choice, source, language) VALUES (7, 'photo', 'menu', 'en')")
        main.init_databases()
        rows = {uid: (source, at) for uid, source, at in execute("SELECT user_id, source, first_seen_at FROM darsai_first_seen")}
        self.assertEqual(set(rows), {1, 7, 60, 70})
        self.assertTrue(all(source is None for source, _ in rows.values()))
        midnight = datetime(today.year, today.month, today.day, tzinfo=timezone.utc)
        self.assertEqual(rows[1][1], midnight - timedelta(days=5))
        self.assertEqual(rows[60][1], midnight - timedelta(days=2))
        self.assertGreater(datetime.now(timezone.utc) - rows[70][1], timedelta(days=29))
        # Start links: only the first source counts, and only for new students.
        activity.mark_active(100, today, "insta")
        activity.mark_active(100, today, "other")
        activity.mark_active(70, today, "insta")
        self.assertEqual(execute("SELECT user_id, source FROM darsai_first_seen WHERE user_id IN (70, 100) ORDER BY user_id"),
                         [(70, None), (100, "insta")])

    def test_old_progress_is_copied_into_mastery_once_ever(self):
        execute("""CREATE TABLE darsai_math_progress (chat_id BIGINT, user_id BIGINT, level TEXT, topic TEXT,
                   correct_count INTEGER, wrong_count INTEGER)""")
        execute("INSERT INTO darsai_math_progress VALUES (1, 5, 'high_school', 'algebra', 3, 1), (2, 5, 'high_school', 'algebra', 1, 0)")
        main.init_databases()
        (entry,) = shared.get_mastery(5).values()
        self.assertEqual((entry["correct"], entry["wrong"]), (4, 1))
        self.assertGreater(entry["mastery"], 0)
        # The student's progress is deleted: later startups never bring it back from the old table.
        execute("DELETE FROM darsai_mastery WHERE user_id = 5")
        main.init_databases()
        self.assertEqual(shared.get_mastery(5), {})

    # ---------------------------------------------------------------- migrations

    def test_two_instances_starting_together_apply_each_migration_once(self):
        errors = []

        def start():
            try:
                migrations.migrate()
            except Exception as error:  # pragma: no cover - shown by the assertion below
                errors.append(error)

        with self.assertLogs("modules.migrations", "INFO") as logs:
            threads = [threading.Thread(target=start) for _ in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(execute("SELECT version FROM darsai_schema_version ORDER BY version"),
                         [(version,) for version, _, _ in migrations.MIGRATIONS])
        self.assertEqual(sum("migration 1 applied" in line for line in logs.output), 1)
        self.assertEqual(sum("migration 2 applied" in line for line in logs.output), 1)

    def test_a_failed_migration_leaves_nothing_behind(self):
        main.init_databases()

        def broken(cur):
            cur.execute("CREATE TABLE darsai_half_done (id INTEGER)")
            raise RuntimeError("migration failed")

        def fixed(cur):
            cur.execute("CREATE TABLE darsai_half_done (id INTEGER)")

        latest = migrations.LATEST_VERSION
        with patch.object(migrations, "MIGRATIONS", migrations.MIGRATIONS + [(latest + 1, "test", broken)]):
            with self.assertRaises(RuntimeError):
                migrations.migrate()
        self.assertEqual(migrations.schema_version(), latest)
        self.assertNotIn("darsai_half_done", self.tables())
        with patch.object(migrations, "MIGRATIONS", migrations.MIGRATIONS + [(latest + 1, "test", fixed)]), \
                patch.object(migrations, "LATEST_VERSION", latest + 1):
            self.assertEqual(migrations.migrate(), latest + 1)
        self.assertIn("darsai_half_done", self.tables())

    def test_a_migration_waiting_for_a_busy_table_gives_up(self):
        main.init_databases()

        def alter_student(cur):
            cur.execute("ALTER TABLE darsai_student ADD COLUMN darsai_test_column INTEGER")

        latest = migrations.LATEST_VERSION
        added = patch.object(migrations, "MIGRATIONS", migrations.MIGRATIONS + [(latest + 1, "test", alter_student)])
        with connection() as busy, busy.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM darsai_student")  # a transaction that is still reading the table
            with added, patch.object(config, "MIGRATION_LOCK_TIMEOUT_SECONDS", 1):
                started = time.monotonic()
                with self.assertRaises(psycopg.errors.LockNotAvailable):
                    migrations.migrate()
                self.assertLess(time.monotonic() - started, 4)
        # The timeout was only for the migration's transaction: no pooled connection keeps it.
        for _ in range(3):
            self.assertEqual(execute("SELECT current_setting('lock_timeout')"), [("0",)])
        self.assertEqual(migrations.schema_version(), latest)
        columns = execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'darsai_student'")
        self.assertNotIn(("darsai_test_column",), columns)
        # Once the table is free, the next start applies it.
        with added, patch.object(migrations, "LATEST_VERSION", latest + 1):
            self.assertEqual(migrations.migrate(), latest + 1)

    def test_a_newer_database_is_a_warning(self):
        main.init_databases()
        execute("INSERT INTO darsai_schema_version (version, name) VALUES (99, 'from a newer deploy')")
        with self.assertLogs("modules.migrations", "WARNING") as logs:
            self.assertEqual(migrations.migrate(), 99)
        self.assertIn(f"newer than this code knows ({migrations.LATEST_VERSION})", logs.output[0])

    # ---------------------------------------------------------------- storage

    def test_practice_storage(self):
        main.init_databases()
        before, after = shared.record_answer(5, "high_school", "algebra", "easy", "first_try")
        self.assertEqual(before, 0.0)
        self.assertAlmostEqual(after, shared.next_mastery(0.0, "easy", "first_try"))
        shared.record_answer(5, "university", "calculus", "hard", "missed")
        self.assertEqual(list(shared.get_mastery(5)), [("university", "calculus"), ("high_school", "algebra")])
        self.assertEqual(execute("SELECT practice_answers FROM darsai_daily_activity WHERE user_id=5"), [(2,)])

        question = {"id": "q1", "topic": "algebra", "attempts": 0, "message_ids": [5]}
        shared.save_active_question(-100, 5, question)
        self.assertTrue(shared.update_active_question(-100, 5, dict(question, attempts=1)))
        self.assertEqual(shared.get_active_question(-100, 5)["attempts"], 1)
        self.assertIsNone(shared.get_active_question(5, 5), "per chat")
        self.assertFalse(shared.clear_active_question(-100, 5, "other"))
        self.assertTrue(shared.clear_active_question(-100, 5, "q1"))
        self.assertFalse(shared.update_active_question(-100, 5, question), "a finished question never comes back")

        # Only the changed fields are written: a wrong answer and a 💡 Hint at the same moment (two taps, or the chat
        # and the Mini App) both stay counted, whichever is written first.
        from modules.math import practice_flow as flow
        steps = [["factor", {}, "(x + 2)(x + 1) = 0"], ["zero_factors", {}, "x = -2, x = -1"]]
        for hint_first in (True, False):
            question = {"id": "q2", "topic": "quadratics", "answer": "-2,-1", "attempts": 0, "hints": 0,
                        "message_ids": [5], "steps": steps}
            shared.save_active_question(5, 5, question)
            answering, hinting = shared.get_active_question(5, 5), shared.get_active_question(5, 5)
            if hint_first:
                self.assertTrue(flow.add_hint(5, 5, hinting))
                self.assertTrue(flow.count_try(5, 5, answering, message_id=77))
            else:
                self.assertTrue(flow.count_try(5, 5, answering, message_id=77))
                self.assertTrue(flow.add_hint(5, 5, hinting))
            stored = shared.get_active_question(5, 5)
            self.assertEqual((stored["attempts"], stored["hints"], stored["message_ids"]), (1, 1, [5, 77]), hint_first)
        for _ in range(3):
            flow.add_hint(5, 5, stored)
        self.assertEqual(shared.get_active_question(5, 5)["hints"], 2, "never more hints than steps")
        self.assertTrue(shared.change_active_question(5, 5, "q2", None, 78))
        self.assertEqual(shared.get_active_question(5, 5)["message_ids"], [5, 77, 78])
        shared.clear_active_question(5, 5)
        self.assertFalse(flow.count_try(5, 5, stored), "a finished question takes no more tries")
        self.assertFalse(flow.add_hint(5, 5, stored))

        shared.set_user_level(1, 5, "university")
        self.assertEqual(shared.get_user_level(999, 5), "university")

    def test_input_mode_storage(self):
        main.init_databases()
        input_mode.set_input_mode(1, 5, {"id": "m1", "mode": "solve", "message_ids": []})
        self.assertTrue(input_mode.change_input_mode(1, 5, "m1", {"last": {"id": "r1"}}, 10, max_message_ids=2))
        input_mode.change_input_mode(1, 5, "m1", None, 11, max_message_ids=2)
        input_mode.change_input_mode(1, 5, "m1", None, 12, max_message_ids=2)
        self.assertEqual(input_mode.get_input_mode(1, 5)["message_ids"], [11, 12])
        self.assertFalse(input_mode.change_input_mode(1, 5, "old", {"x": 1}))
        self.assertTrue(input_mode.claim_last_result(1, 5, "r1"))
        self.assertFalse(input_mode.claim_last_result(1, 5, "r1"), "only one tap gets it")
        input_mode.clear_input_mode(1, 5)
        self.assertIsNone(input_mode.get_input_mode(1, 5))

    def test_ai_usage_and_memory(self):
        main.init_databases()
        for _ in range(3):
            ai.reserve_ai_message(5)
        with self.assertRaises(ai.AILimitReached):
            ai.reserve_ai_message(5)
        day = ai.reserve_ai_message(6)
        ai.release_ai_message(6, day)
        ai.reserve_ai_message(6)
        with patch.object(ai, "FREE_DAILY_AI_LIMIT", 0):
            for _ in range(4):
                ai.reserve_ai_message(5)  # still counted with no limit, for /stats
        self.assertEqual(execute("SELECT user_id, count FROM darsai_ai_usage ORDER BY user_id"), [(5, 7), (6, 1)])
        # The Mini App's "questions left today" reads today's count.
        self.assertEqual((ai.ai_messages_today(5), ai.ai_messages_today(6), ai.ai_messages_today(7)), (7, 1, 0))

        ai.save_exchange(1, 5, "quadratics", "q1", "a1")
        ai.save_exchange(1, 5, "quadratics", "q2", "a2")
        ai.save_exchange(1, 5, "general", "hi", "hello")
        history = ai.load_history(1, 5, "quadratics", limit=3)
        self.assertEqual([m["content"] for m in history], ["a1", "q2", "a2"])
        self.assertEqual(ai.clear_history(1, 5, ["general"]), 2)
        self.assertEqual(ai.clear_history(1, 5, (), True), 4)

    def test_premium_waitlist_and_notify(self):
        main.init_databases()
        self.assertEqual(premium.set_choice(7, "photo", True, "menu", "en"), ["photo"])
        self.assertEqual(premium.set_choice(7, "photo", True, "menu", "en"), ["photo"])
        self.assertEqual(premium.set_choice(8, "msgs", True, "limit", "fa"), ["msgs"])
        self.assertEqual(premium.set_choice(8, "konkur", True, "menu", "fa"), ["konkur", "msgs"])
        self.assertEqual(premium.set_choice(9, "plan", True, "menu", "en"), ["plan"])
        self.assertEqual(premium.set_choice(9, "plan", False, "menu", "en"), [])
        self.assertEqual(premium.set_choice(13, "ai", True, "app", "en"), ["ai"])  # picked in the Mini App
        self.assertEqual(premium.waitlist_summary(exclude=[]), {
            "students": 3, "sources": {"menu": 1, "limit": 1, "app": 1},
            "choices": {"konkur": 1, "msgs": 1, "photo": 1, "plan": 0, "ai": 1},
        })
        self.assertEqual(premium.waitlist_summary(exclude=[7])["students"], 2)

        notify.add_notice(10, "physics", "en")
        notify.add_notice(10, "physics", "fa")  # again: nothing changes
        notify.add_notice(10, "konkur", "en")
        notify.add_notice(11, "physics", "fa")
        notify.add_notice(99, "biology", "en")  # an admin
        # Picks for Astrology from before Biology replaced it: kept, but not counted.
        execute("INSERT INTO darsai_course_notify (user_id, course, language) VALUES (10, 'astrology', 'en'), (12, 'astrology', 'fa')")
        self.assertTrue(notify.wants_notice(10, "physics"))
        self.assertFalse(notify.wants_notice(11, "konkur"))
        self.assertEqual(execute("SELECT language FROM darsai_course_notify WHERE user_id=10 AND course='physics'"), [("en",)])
        self.assertEqual(notify.notice_summary(exclude=[99]), {
            "students": 2, "courses": {"physics": 2, "chemistry": 0, "biology": 0, "ai": 0, "astronomy": 0, "konkur": 1},
        })
        self.assertEqual(notify.notice_summary()["courses"]["biology"], 1)
        self.assertEqual(notify.wanted(10), {"physics", "konkur", "astrology"})
        self.assertEqual(notify.wanted(404), set())
        self.assertEqual(execute("SELECT COUNT(*) FROM darsai_course_notify WHERE course='astrology'"), [(2,)])

    def test_one_student_s_days_for_the_streak(self):
        main.init_databases()
        today = activity.utc_today()
        activity.mark_active(5, today - timedelta(days=3))
        activity.mark_active(5, today - timedelta(days=1))
        activity.mark_active(5, today)
        activity.mark_active(6, today)
        shared.record_answer(5, "high_school", "algebra", "easy", "first_try")
        shared.record_answer(5, "high_school", "algebra", "easy", "first_try")
        self.assertEqual(activity.days_active(5, today - timedelta(days=2)), {today - timedelta(days=1): 0, today: 2})
        self.assertEqual(activity.days_active(7, today - timedelta(days=30)), {})
        indexes = execute("SELECT indexdef FROM pg_indexes WHERE indexname = 'idx_darsai_daily_activity_user'")
        self.assertIn("(user_id, day)", indexes[0][0])

    def test_stats_numbers_leave_out_admins(self):
        main.init_databases()
        today = activity.utc_today()
        activity.mark_active(1)
        activity.mark_active(1)
        activity.mark_active(2, source="insta")
        activity.mark_active(3, today - timedelta(days=6))
        activity.mark_active(4, today - timedelta(days=7))
        activity.mark_active(100)  # an admin
        shared.record_answer(42, "high_school", "algebra", "easy", "first_try")
        shared.record_answer(100, "high_school", "algebra", "easy", "first_try")
        execute("INSERT INTO darsai_mastery (user_id, level, topic, correct_count, updated_at) VALUES "
                "(50, 'high_school', 'algebra', 4, NOW() - INTERVAL '3 days')")
        for _ in range(3):
            ai.reserve_ai_message(5)
        ai.reserve_ai_message(100)
        numbers = stats.collect_stats(today, admins=[100])
        # 1, 2, 42 (practised today: record_answer counts them active) and 5 (tutor) today; 3 and 50 this week.
        self.assertEqual(numbers["active"], {"today": 4, "week": 6, "total": 7})
        self.assertEqual(numbers["practice"], {"today": 1, "week": 1, "total": 5})
        self.assertEqual(numbers["tutor"], {"today": 3, "week": 3, "total": 3})
        self.assertEqual(numbers["limit_hits"], 1)
        new = numbers["new"]
        # mark_active writes darsai_first_seen with the time it runs, whatever day it is given.
        self.assertEqual((new["today"], new["week"], new["total"]), (4, 4, 4))
        self.assertEqual(new["sources"], [("insta", 1, 1, 1)])
        text = stats.format_stats(numbers)
        self.assertIn("insta: 1 · 1 · 1", text)
        self.assertIn("Admins (ADMIN_USER_IDS) are left out of every number.", text)

    # ---------------------------------------------------------------- 🗑 Delete my data

    def fill(self, user_id):
        activity.mark_active(user_id, source="insta")
        student.set_language(user_id, "fa")
        student.finish_setup(user_id, 1)
        shared.set_user_level(user_id, user_id, "university")
        shared.record_answer(user_id, "university", "calculus", "easy", "first_try")
        shared.save_active_question(user_id, user_id, {"id": "q", "message_ids": []})
        shared.save_active_question(-100, user_id, {"id": "g", "message_ids": []})  # in a group
        input_mode.set_input_mode(user_id, user_id, {"id": "m", "mode": "solve"})
        ai.reserve_ai_message(user_id)
        execute("INSERT INTO darsai_ai_usage (user_id, day, count) VALUES (%s, %s, 5)", (user_id, ai._today() - timedelta(days=3)))
        ai.save_exchange(user_id, user_id, "math", "my question", "an answer")
        ai.save_exchange(-100, user_id, "math", "in the group", "an answer")
        premium.set_choice(user_id, "photo", True, "menu", "fa")
        notify.add_notice(user_id, "biology", "fa")
        notify.add_topic_notice(user_id, "parabola", "fa")
        execute("INSERT INTO darsai_user_profile (chat_id, user_id, level) VALUES (%s, %s, 'high_school')", (user_id, user_id))
        execute("INSERT INTO darsai_math_progress VALUES (%s, %s, 'high_school', 'algebra', 1, 1)", (user_id, user_id))
        miniapp.record_open(user_id, {"platform": "android", "total_ms": 900})

    def rows_of(self, user_id):
        tables = sorted(self.tables() - {"darsai_schema_version"}) + ["darsai_math_progress"]
        return {table: execute(f"SELECT COUNT(*) FROM {table} WHERE user_id = %s", (user_id,))[0][0] for table in tables}

    def test_delete_my_data_empties_every_table_for_the_student_only(self):
        execute("""CREATE TABLE darsai_math_progress (chat_id BIGINT, user_id BIGINT, level TEXT, topic TEXT,
                   correct_count INTEGER, wrong_count INTEGER)""")
        main.init_databases()
        with connection() as conn, conn.cursor() as cur:
            self.assertEqual(set(privacy.personal_tables(cur)), (ALL_TABLES - {"darsai_schema_version"}) | {"darsai_math_progress"})
        self.fill(5)
        self.fill(6)
        self.assertTrue(all(self.rows_of(5).values()), self.rows_of(5))
        deleted = privacy.delete_student(5)
        self.assertEqual(deleted["darsai_ai_messages"], 4)
        self.assertEqual(deleted["darsai_active_question"], 2)
        self.assertEqual(deleted["darsai_ai_usage"], 1, "the older day only")
        rows = self.rows_of(5)
        self.assertEqual(rows.pop("darsai_ai_usage"), 1, "today's count stays, for the daily limit")
        self.assertEqual(set(rows.values()), {0})
        self.assertEqual(execute("SELECT day FROM darsai_ai_usage WHERE user_id = 5"), [(ai._today(),)])
        self.assertTrue(all(self.rows_of(6).values()), "the other student keeps everything")
        self.assertEqual(student.get_student(5), {"language": None, "level": None, "setup_done": False, "keyboard_version": 0,
                                                  "grade": None, "stream": None})
        # Their old progress can't come back: migration 1 never runs again, and its table is emptied too.
        main.init_databases()
        self.assertEqual(shared.get_mastery(5), {})

    def test_deleting_does_not_reset_the_daily_tutor_limit(self):
        main.init_databases()
        activity.mark_active(5)
        activity.mark_active(6)
        for _ in range(config.FREE_DAILY_AI_LIMIT):
            ai.reserve_ai_message(5)
        with self.assertRaises(ai.AILimitReached):
            ai.reserve_ai_message(5)
        privacy.delete_student(5)
        with self.assertRaises(ai.AILimitReached):
            ai.reserve_ai_message(5)
        # Once the day is over, the kept count goes at the next startup; other students' old days stay.
        execute("INSERT INTO darsai_ai_usage (user_id, day, count) VALUES (6, %s, 2)", (ai._today() - timedelta(days=1),))
        execute("UPDATE darsai_ai_usage SET day = day - 1 WHERE user_id = 5")
        with self.assertLogs("modules.privacy", "INFO") as logs:
            main.init_databases()
        self.assertIn("Removed 1 tutor-message counts kept by Delete my data", logs.output[0])
        self.assertEqual(execute("SELECT user_id FROM darsai_ai_usage ORDER BY user_id"), [(6,)])
        # A student who deleted and came back the same day keeps their count (they have a first-seen row again).
        privacy.delete_student(6)
        activity.mark_active(6)
        ai.reserve_ai_message(6)
        privacy.drop_kept_usage()
        self.assertEqual(execute("SELECT COUNT(*) FROM darsai_ai_usage WHERE user_id = 6 AND day = %s", (ai._today(),)), [(1,)])

    # ---------------------------------------------------------------- the Mini App

    def test_miniapp_opens_and_failures_on_postgres(self):
        main.init_databases()
        miniapp.record_open(5, {"platform": "ios", "bridge": True, "ttfb_ms": 300, "total_ms": 1200, "api_ms": 400,
                                "first_name": "Sara", "extra": "x" * 100})
        miniapp.record_open(5, {"platform": "android", "total_ms": 800})
        miniapp.record_open(6, {"platform": "weird-device", "total_ms": -5})
        miniapp.record_failure(7)
        miniapp.record_open(99, {"total_ms": 100})  # an admin
        rows = execute("SELECT user_id, opened, platform, bridge, ttfb_ms, total_ms FROM darsai_miniapp_ping ORDER BY id")
        self.assertEqual(rows[0], (5, True, "ios", True, 300, 1200))
        self.assertEqual(rows[2], (6, True, "other", False, None, 0))
        self.assertEqual(rows[3], (7, False, None, None, None, None))
        summary = miniapp.ping_summary(activity.utc_today(), exclude=[99])
        self.assertEqual(summary["today"], {"opens": 3, "testers": 2, "median_ms": 800, "failures": 1})
        self.assertEqual(summary["week"], summary["today"])
        text = stats.format_stats(stats.collect_stats(activity.utc_today(), admins=[99]))
        self.assertIn("📱 Mini App test, today: 3 opens by 2 testers, median load 800 ms, ❌ didn't open 1", text)
        # At most MAX_PINGS_PER_USER_PER_DAY rows per user a day (opens and failures together).
        for _ in range(miniapp.MAX_PINGS_PER_USER_PER_DAY - 1):
            self.assertTrue(miniapp.record_failure(7))
        self.assertFalse(miniapp.record_open(7, {"total_ms": 1}))
        self.assertFalse(miniapp.record_failure(7))
        self.assertEqual(execute("SELECT COUNT(*) FROM darsai_miniapp_ping WHERE user_id = 7"), [(miniapp.MAX_PINGS_PER_USER_PER_DAY,)])
        execute("UPDATE darsai_miniapp_ping SET day = day - 1 WHERE user_id = 7")
        self.assertTrue(miniapp.record_open(7, {"total_ms": 1}), "a new day")

    def test_delete_my_data_is_all_or_nothing(self):
        main.init_databases()
        activity.mark_active(5)
        student.set_language(5, "fa")
        real = privacy.personal_tables

        def with_a_broken_table(cur):
            return real(cur) + ["darsai_does_not_exist"]

        with patch.object(privacy, "personal_tables", with_a_broken_table), self.assertRaises(psycopg.errors.UndefinedTable):
            privacy.delete_student(5)
        self.assertEqual(student.get_student(5)["language"], "fa", "rolled back")
        self.assertEqual(execute("SELECT COUNT(*) FROM darsai_first_seen WHERE user_id = 5"), [(1,)])

    # ---------------------------------------------------------------- screens with the database

    def test_setup_practice_and_notify_through_the_screens(self):
        main.init_databases()
        run(home.start_command, text_update("/start"))
        self.assertIn("which language", self.reply_text.call_args.args[0])
        for route in ("su:l:en", "su:v:middle_school", "su:c:math"):
            run(router.callback_router, button_update(f"d1:{STUDENT}:{route}"))
        self.assertEqual(student.get_student(STUDENT)["setup_done"], True)
        self.assertEqual(student.get_student(STUDENT)["level"], "middle_school")
        run(router.callback_router, button_update(f"d1:{STUDENT}:c:math:prac:n:linear_equations"))
        question = shared.get_active_question(STUDENT, STUDENT)
        run(typed.private_text, text_update(question["answer"]))
        self.assertTrue(self.reply_text.call_args.args[0].startswith("✅ Correct!"))
        self.assertIsNone(shared.get_active_question(STUDENT, STUDENT))
        run(router.callback_router, button_update(f"d1:{STUDENT}:c:physics:n"))
        self.assertTrue(notify.wants_notice(STUDENT, "physics"))
        # Set up with the current keyboard: no notice.
        setup._current.clear()
        run(setup.keyboard_notice, text_update("hello"))
        self.assertNotIn(t("en", "keyboard.notice"), [c.args[1] for c in self.send_message.call_args_list])


    # ---------------------------------------------------------------- Mini App step 5: topics by grade

    def test_migration_4_on_a_database_at_version_3(self):
        """Students, mastery and everything else from before stay as they were; the new columns start empty."""
        with patch.object(migrations, "MIGRATIONS", migrations.MIGRATIONS[:3]):
            main.init_databases()
        self.assertEqual(migrations.schema_version(), 3)
        # What the code before migration 4 stored (its own SQL: today's code needs the new columns).
        execute("INSERT INTO darsai_student (user_id, language, level, setup_done, keyboard_version) VALUES (1, 'fa', 'university', TRUE, 1)")
        execute("INSERT INTO darsai_mastery (user_id, level, topic, mastery, correct_count) VALUES (1, 'university', 'calculus', 0.3, 2)")
        main.init_databases()
        self.assertEqual(migrations.schema_version(), 6)
        self.assertIn("darsai_topic_notify", self.tables())
        self.assertEqual(student.get_student(1), {"language": "fa", "level": "university", "setup_done": True,
                                                  "keyboard_version": 1, "grade": None, "stream": None})
        self.assertEqual(shared.get_mastery(1)[("university", "calculus")],
                         {"mastery": 0.3, "correct": 2, "wrong": 0, "recent": ""}, "the last five start empty")

    def test_grade_and_stream_storage(self):
        main.init_databases()
        shared.set_user_grade(1, "g11-exp")
        saved = student.get_student(1)
        self.assertEqual((saved["grade"], saved["stream"], saved["level"]), ("g11", "exp", "high_school"))
        self.assertEqual(shared.get_user_place(1, 1), "g11-exp")
        shared.set_user_level(1, 1, "high_school")  # the same level: the grade stays
        self.assertEqual(shared.get_user_place(1, 1), "g11-exp")
        shared.set_user_level(1, 1, "university")  # another level (the old /level): the grade goes
        saved = student.get_student(1)
        self.assertEqual((saved["grade"], saved["stream"], saved["level"]), (None, None, "university"))
        self.assertEqual(shared.get_user_place(1, 1), "university")
        shared.set_user_grade(2, "uni")
        student.finish_setup(2, 1)
        student.finish_setup(1, 1)
        student.finish_setup(3, 1)
        shared.set_user_grade(3, "g12-math")
        self.assertEqual(student.grade_summary(), {"none": 1, "uni": 1, "g12-math": 1})
        self.assertEqual(student.grade_summary(exclude=[3]), {"none": 1, "uni": 1})

    def test_the_last_five_answers(self):
        main.init_databases()
        outcomes = ["first_try", "missed", "second_try", "first_try", "first_try", "missed", "second_try"]
        for outcome in outcomes:
            shared.record_answer(1, "high_school", "quadratics", "easy", outcome)
        entry = shared.get_mastery(1)[("high_school", "quadratics")]
        self.assertEqual(entry["recent"], "sffms", "f m s f f m s: the last five, oldest first")
        self.assertEqual((entry["correct"], entry["wrong"]), (5, 2))

    def test_topic_notices(self):
        main.init_databases()
        notify.add_topic_notice(1, "parabola", "fa")
        notify.add_topic_notice(1, "parabola", "en")  # again: nothing changes
        notify.add_topic_notice(1, "limits_at_infinity", "fa")
        notify.add_topic_notice(2, "parabola", "en")
        notify.add_topic_notice(3, "radians", "en")
        self.assertEqual(notify.topic_notices(1), {"parabola", "limits_at_infinity"})
        self.assertEqual(execute("SELECT language FROM darsai_topic_notify WHERE user_id = 1 AND topic = 'parabola'"), [("fa",)])
        self.assertEqual(notify.topic_notice_summary(), [("math", "parabola", 2), ("math", "limits_at_infinity", 1),
                                                         ("math", "radians", 1)])
        self.assertEqual(notify.topic_notice_summary(exclude=[2, 3], limit=1), [("math", "limits_at_infinity", 1)])
        privacy.delete_student(1)
        self.assertEqual(notify.topic_notices(1), set())
        self.assertEqual(notify.topic_notices(2), {"parabola"})

    def test_migration_5_on_a_database_at_version_4(self):
        """«خبرم کن» rows from before stay, not queued: nothing is sent until an admin confirms /announce."""
        with patch.object(migrations, "MIGRATIONS", migrations.MIGRATIONS[:4]):
            main.init_databases()
        notify.add_topic_notice(1, "quadratics", "fa")
        main.init_databases()
        self.assertEqual(migrations.schema_version(), 6)
        self.assertEqual(execute("SELECT language, queued_at, queued_by, notified_at, notify_result FROM darsai_topic_notify"),
                         [("fa", None, None, None, None)])
        self.assertEqual(notify.announcement_counts(["quadratics"]),
                         {"ready": {"quadratics": 1}, "students": 1, "queued": 0, "later": 0})

    def test_topic_announcements(self):
        main.init_databases()
        for user_id in (1, 2, 3, 4):
            notify.add_topic_notice(user_id, "quadratics", "fa" if user_id % 2 else "en")
        notify.add_topic_notice(1, "calculus", "en")
        execute("UPDATE darsai_topic_notify SET created_at = created_at + interval '1 minute' WHERE user_id = 1 AND topic = 'calculus'")
        notify.add_topic_notice(5, "parabola", "en")  # no practice yet
        ready = ["calculus", "quadratics"]
        self.assertEqual(notify.announcement_counts(ready),
                         {"ready": {"calculus": 1, "quadratics": 4}, "students": 4, "queued": 0, "later": 1})
        self.assertEqual(notify.claim_announcements(10), [], "nothing is sent before an admin confirms")
        self.assertEqual(notify.queue_announcements(ready, admin_id=9), 5)
        self.assertEqual(notify.queue_announcements(ready, admin_id=9), 0, "queued once")
        self.assertEqual(notify.announcement_counts(ready), {"ready": {}, "students": 4, "queued": 5, "later": 1})
        self.assertEqual(notify.announcement_admins(), [9])

        # Two runs (or two instances) claiming at the same moment never take the same student, nor split one.
        claimed, barrier = [], threading.Barrier(2)

        def claim():
            barrier.wait()
            claimed.append(notify.claim_announcements(2))

        threads = [threading.Thread(target=claim) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        notices = [notice for batch in claimed for notice in batch]
        self.assertEqual(sorted(notices), [(1, "math", "en", ["calculus", "quadratics"]), (2, "math", "en", ["quadratics"]),
                                           (3, "math", "fa", ["quadratics"]), (4, "math", "en", ["quadratics"])],
                         "student 1's two topics in one message, in the language of their latest tap")
        self.assertEqual(execute("SELECT COUNT(*) FROM darsai_topic_notify WHERE notify_result = 'sending' AND notified_at IS NOT NULL"), [(5,)])

        notify.finish_announcement(1, "math", ["calculus", "quadratics"], notify.SENT)
        notify.release_announcements([(2, "math", ["quadratics"]), (3, "math", ["quadratics"])])  # never tried
        notify.release_announcements([(1, "math", ["calculus", "quadratics"])])  # sent: stays sent
        self.assertEqual(notify.announcement_counts(ready)["queued"], 2)
        self.assertEqual(notify.claim_announcements(10), [(2, "math", "en", ["quadratics"]), (3, "math", "fa", ["quadratics"])])
        self.assertEqual(notify.claim_announcements(10), [])
        self.assertEqual(execute("SELECT notify_result, COUNT(*) FROM darsai_topic_notify WHERE notify_result IS NOT NULL "
                                 "GROUP BY 1 ORDER BY 1"), [("sending", 3), ("sent", 2)])
        self.assertEqual(notify.announcement_admins(), [])
        privacy.delete_student(1)
        self.assertEqual(execute("SELECT COUNT(*) FROM darsai_topic_notify WHERE user_id = 1"), [(0,)])

    def test_migration_6_on_a_database_at_version_5(self):
        """Mastery from before keeps everything; the questions seen start empty."""
        with patch.object(migrations, "MIGRATIONS", migrations.MIGRATIONS[:5]):
            main.init_databases()
        old_answer(1)  # by hand: today's record_answer needs the seen column
        execute("UPDATE darsai_mastery SET recent = 'f'")
        main.init_databases()
        self.assertEqual(migrations.schema_version(), 6)
        self.assertEqual(execute("SELECT correct_count, recent, seen FROM darsai_mastery"), [(1, "f", "")])
        self.assertEqual(shared.topic_state(1, "high_school", "algebra")[1], [])

    def test_questions_seen(self):
        main.init_databases()
        question = {"id": "q1", "level": "high_school", "topic": "algebra", "fp": "aaaaaaaa", "steps": []}
        shared.save_active_question(1, 1, question)
        self.assertEqual(execute("SELECT COUNT(*) FROM darsai_mastery"), [(0,)], "showing a question creates no row")
        shared.record_answer(1, "high_school", "algebra", "easy", "first_try", "aaaaaaaa")  # the first answer notes it
        shared.record_answer(1, "high_school", "quadratics", "easy", "missed")  # practised last
        before = execute("SELECT topic, mastery, correct_count, wrong_count, recent, updated_at FROM darsai_mastery ORDER BY topic")
        self.assertEqual(shared.topic_state(1, "high_school", "algebra"), (before[0][1], ["aaaaaaaa"]))

        shared.save_active_question(1, 1, dict(question, id="q2", fp="bbbbbbbb"))
        shared.save_active_question(1, 1, dict(question, id="q2", fp="bbbbbbbb"))  # the same one again: once
        self.assertEqual(execute("SELECT seen FROM darsai_mastery WHERE topic = 'algebra'"), [("aaaaaaaabbbbbbbb",)])
        self.assertEqual(execute("SELECT topic, mastery, correct_count, wrong_count, recent, updated_at FROM darsai_mastery ORDER BY topic"),
                         before, "only seen changes: not updated_at (▶️ Continue's order), the counts or recent")
        self.assertEqual(list(shared.get_mastery(1))[0], ("high_school", "quadratics"))
        shared.record_answer(1, "high_school", "algebra", "easy", "first_try", "bbbbbbbb")  # answered: not doubled
        shared.record_answer(1, "high_school", "algebra", "easy", "first_try", None)  # a question from before 6c
        self.assertEqual(shared.topic_state(1, "high_school", "algebra")[1], ["aaaaaaaa", "bbbbbbbb"])

        fps = [f"{n:08x}" for n in range(25)]
        for n, fp in enumerate(fps):
            shared.save_active_question(1, 1, dict(question, id=f"n{n}", fp=fp))
        self.assertEqual(shared.topic_state(1, "high_school", "algebra")[1], fps[-shared.SEEN_KEPT:], "the newest 20")

        # The chat and the app showing a question at the same moment: both are kept.
        barrier = threading.Barrier(2)

        def show(chat_id, fp):
            barrier.wait()
            shared.save_active_question(chat_id, 1, dict(question, id=fp, fp=fp))

        threads = [threading.Thread(target=show, args=(chat_id, fp)) for chat_id, fp in ((1, "cccccccc"), (-1001, "dddddddd"))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(set(shared.topic_state(1, "high_school", "algebra")[1][-2:]), {"cccccccc", "dddddddd"})
        privacy.delete_student(1)
        self.assertEqual(shared.topic_state(1, "high_school", "algebra"), (0.0, []))

    def test_no_repeats_through_the_practice_flow(self):
        main.init_databases()
        shown = []
        random.seed("no repeats on postgres")
        for _ in range(40):
            question = flow.make_question(1, "quadratics", "m")
            self.assertNotIn(question["fp"], shown[-shared.SEEN_KEPT:])
            shown.append(question["fp"])
            flow.start(1, 1, question)
            flow.finish(1, 1, question, flow.FIRST_TRY)
        self.assertEqual(shared.topic_state(1, "high_school", "quadratics")[1], shown[-shared.SEEN_KEPT:])


class NoDatabaseTests(unittest.TestCase):
    def test_migrations_need_a_database(self):
        with self.assertLogs("modules.migrations", "INFO") as logs:
            self.assertIsNone(migrations.migrate())
        self.assertIn("kept in memory", logs.output[0])
