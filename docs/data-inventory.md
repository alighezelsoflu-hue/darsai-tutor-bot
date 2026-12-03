# What DarsAI stores about students

Every place the bot keeps data about a student, why, and for how long. Keep it up to date when a table, a field
or a service that receives data is added: the privacy policy (`privacy.*` in `modules/i18n/en.py` and `fa.py`,
shown by `/privacy`) is written from this list.

🗑 Delete my data (`/deletemydata`, ⚙️ Settings → 🔒 Privacy) deletes the student's rows from **every**
`darsai_*` table with a `user_id` column, found when it runs (`modules/privacy.py`), in one transaction,
except today's tutor-message count (see `darsai_ai_usage` below). A new
table with a `user_id` column is covered automatically. A table that holds personal data **without** a
`user_id` column would not be: give every such table a `user_id` column.

This is a description of what the code does, not legal advice. Many students are minors and the bot is run
from Europe, so the GDPR may apply. Please check it with someone qualified.

## In the database (PostgreSQL on Neon, Frankfurt)

| Table | What | Why | Kept |
|---|---|---|---|
| `darsai_student` | Telegram user id, interface language, grade and stream (11th and 12th), the level that goes with them, `setup_done`, `keyboard_version`, created/updated time | Settings that follow the student into every chat; the grade picks the book, the topic lists and the tutor's level | Until deleted |
| `darsai_user_profile` | Chat id, user id, level, language (old, per chat) | Read only as a fallback for levels saved before `darsai_student` existed; never written | Until deleted |
| `darsai_mastery` | User id, level, topic, mastery (0–1), correct and wrong counts, the last five results (right first try, right second try or with a hint, missed), the fingerprints of the last 20 questions shown in the topic (8 characters each, not the questions or the answers), last practice time | Progress, the next difficulty, ▶️ Continue, Suggested next, the app's topic page; a new question isn't one seen lately | Until deleted |
| `darsai_active_question` | Chat id, user id, the current practice question (generated numbers, the answer, the message ids showing it, the tries and 💡 Hints used) | Checking the answer, in the chat or the 📚 Mini App (which uses the private chat's row); one per chat | Until answered or replaced (typed text stops counting after 24 hours) |
| `darsai_input_mode` | Chat id, user id, the open tool (tutor, solve, plot), its message ids, the last equation solved (as typed) | Sending typed text to the right tool; 🧑‍🏫 Explain step by step | Until the student leaves the tool (it stops counting after 24 hours) |
| `darsai_ai_messages` | Chat id, user id, topic, role, the text of each tutor question and answer, time (the 📚 Mini App's tutor uses the private chat's id, so the chat and the app share the conversation) | The tutor remembers the conversation (the newest whole questions and answers per topic that fit `AI_HISTORY_TOKEN_BUDGET` estimated tokens are sent, at most `AI_MAX_HISTORY_MESSAGES`) | Until 🧹 Clear tutor memory, `/newchat` or deletion. Phase 1 step 11 adds: newest 16 per conversation, at most 90 days |
| `darsai_ai_usage` | User id, UTC day, tutor messages that day (the chat's and the Mini App's) | The daily limit, and the Mini App's "questions left today"; `/stats` | Until deleted. Delete my data keeps **today's** row until the day ends, so deleting can't reset the daily limit (otherwise a student could delete again and again for unlimited tutor messages, at the bot owner's cost). After that day it is removed at the next startup or Delete my data (`privacy.drop_kept_usage`) |
| `darsai_daily_activity` | UTC day, user id, practice answers that day (a day counts when the student uses the bot or opens the 📚 Mini App) | `/stats` (active students, practice answers); the Mini App's 🔥 streak, week and daily goal | Until deleted |
| `darsai_first_seen` | User id, start-link source (if any: a /start link's, or a Mini App link's `startapp`), first time seen | `/stats` (new students per start link) | Until deleted |
| `darsai_premium_waitlist` | User id, Premium pick, where it was picked (💎 Premium, the limit message in the chat or the Mini App, or the Mini App's Profile), interface language, time | The waitlist; announcing Premium in the student's language | Until the pick is removed or deleted |
| `darsai_course_notify` | User id, coming-soon course, interface language, time | 🔔 Notify me; announcing the course in the student's language | Until deleted (rows for removed courses, e.g. Astrology, stay until then) |
| `darsai_topic_notify` | User id, course, topic, interface language, time; once its practice is ready: when an admin confirmed the announcement (and which admin's user id), when it was sent and how it went (sent, blocked, failed) | 🔔 «خبرم کن» on a topic without practice questions yet (the app's chapter screen); announcing its practice in the student's language (`/announce`), once; `/stats` counts the most wanted topics | Until deleted |
| `darsai_math_progress` | Chat id, user id, level, topic, counts (old, production only) | Never read or written since mastery existed; copied into `darsai_mastery` once | Until deleted |
| `darsai_miniapp_ping` | User id, UTC day, time, whether the 📚 Mini App opened (or the tester tapped "❌ It didn't open"), device type (android, ios, tdesktop, …), whether Telegram's channel worked, load timings in ms (DNS, connection, first byte, page ready, total, API) | The Mini App reachability test (step 1): does the app open for students, and how fast; `/stats` | Until deleted. Testers only in step 1 |
| `darsai_schema_version` | Applied migrations | No personal data | — |

Not stored anywhere: names, usernames, phone numbers, photos, Telegram profile data. In groups the bot shows
"👤 first name" on a student's menu, read from the update and not saved. The Mini App's launch data from
Telegram also contains the name, username and photo address: only the user id (and the language code) is
used, and nothing of it is stored or logged. The page itself shows the first name ("Hi Sara! 👋") from the launch
data it already has; it never sends it on its own.

## Outside the database

- **In memory (per process):** user ids the activity tracker has seen today (`stats._seen`) and students who
  have the current bottom keyboard (`setup._current`). The speed limit (`modules/ratelimit.py`): the times of
  each student's actions in the last `RATE_LIMIT_WINDOW_SECONDS` (10 s) and of their last "⏳ a bit slower"
  warning, and their interface language while they are being slowed down, dropped once they are older than that (idle students at most a minute later). Cleared by Delete my
  data and at every restart.
- **The AI provider** (`AI_PROVIDER`, Groq by default, a US company) receives each tutor question with the
  recent conversation on that topic and the system prompt. No user id, chat id or name is sent.
- **The backup AI provider**, only when `AI_FALLBACK_PROVIDER` is set: the same, for a question the main provider
  couldn't answer (busy, down, too slow, a key or model problem). OpenRouter and OpenAI are US companies too. When it
  is another company than `AI_PROVIDER`, the privacy policy names it (`privacy.backup_ai`, both languages).
- **Render** (server, Frankfurt) keeps the console log for a limited time. It can contain Telegram user ids
  (e.g. "Ignored /stats from user id …", "Deleted the data of user id …") and error messages; secrets are
  scrubbed (`modules/alerts.py`), and update contents are never logged.
- **Error alerts** go to the admins (`ADMIN_USER_IDS`) on Telegram: the error, where it happened and the log
  message, cut to 300 characters. Never the update or what a student sent, though an exception message can
  contain a few characters a student typed (e.g. "Unknown name: abc").
- **Sentry**, only when `SENTRY_DSN` is set: the same as the alerts, with user info, request data and local
  variables switched off.
- **Telegram** keeps the chat messages themselves. They are separate from the bot's database, and the student
  deletes them in Telegram.
