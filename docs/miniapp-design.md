# DarsAI Mini App: design and steps

The 📚 Mini App is DarsAI inside Telegram as a small web app, next to the chat. It is built in steps, one branch
each from `develop`: a short plan first, then the build, then the owner's test before anything is pushed.

| Step | What | Status |
|---|---|---|
| 1 | Reachability test: a read-only 📊 Progress page for testers, with load timings | Live (2026-11-23) |
| 2 | The app frame (five tabs), 🏠 Today, 👤 Profile | Built 2026-11-24 |
| 3 | ✍️ Practice in the app | Planned |
| 4 | 📚 Courses with chapters per grade | Planned |
| 5 | 🎯 Konkur mock tests (Math first) | Planned |

## Rules for every step

- **Identity** only from Telegram's signed launch data (`webapp.caller()`, `miniapp.check_init_data`): 401
  without it, and never a user id sent by the page. Every `/api` route takes the student through
  `Depends(webapp.api_student("read" | "write"))`, which also applies the speed limit (Phase 1 step 9: writes
  share the chat's budget, reads have their own) and, for `/api/me…`, who may use the app (403 otherwise).
- **Nothing from other hosts**: no fonts, no CDN, no `telegram-web-app.js` (many hosts may be blocked in Iran).
  A strict Content-Security-Policy, vanilla JavaScript (ES5 for old phones). The page, script and styles stay
  under 60 KB together (a test checks); measure the first paint (the ping).
- **Text**: the page's own words are `app.*` strings in English and Persian; the bot's words (course names,
  buttons, the policy…) come with the data in the student's language. Right to left and Persian digits in
  Persian; the week starts on Saturday in Persian. The owner reviews every Persian text (casual «تو»).
- **Telegram's look and controls**: theme colours (`themeParams`), the main button
  (`web_app_setup_main_button`) for a screen's one main action, the back button (`web_app_setup_back_button`) on
  inner screens, haptic feedback; the page's own buttons stand in when Telegram's channel isn't there.
- **The chat and the app share everything**: settings, mastery, the active practice question (keyed
  `(chat_id, user_id)`, the app's chat being the private one), Premium picks, 🔔 Notify me. Server logic reuses the
  existing modules through `asyncio.to_thread`; no second copy of a rule.
- **Personal data**: a new table needs a `user_id` column, a migration, a PostgreSQL test, and updates to
  `docs/data-inventory.md` and the privacy policy. The first name in the launch data may be shown by the page,
  never sent on its own or stored.
- **Rollout**: testers only (`ADMIN_USER_IDS` + `MINIAPP_TESTER_IDS`) until `MINIAPP_FOR_EVERYONE` is turned on.
  Turning it on gives everyone the 📚 menu button (the bot's default menu button) and `/app`. While it is off,
  someone who is no longer a tester gets "not available yet" and their 📚 button is reset (`MenuButtonDefault`).

## Step 2: the frame, Today and Profile (built)

- **Tabs** (hash routes): 🏠 Today `#today`, 📚 Courses `#courses` (`#courses/<id>` for a 🔜 course), 🎯 Konkur
  `#konkur`, 📊 Progress `#progress`, 👤 Profile `#profile` (`#profile/privacy`, `#profile/delete`).
- **One request** when the app opens: `GET /api/me` (`app_views.me_payload`) gives all five tabs and notes the
  student as active today (`stats.mark_seen`). Each change (`POST /api/me/settings`, `/premium`, `/notify`)
  answers with the same payload.
- **🏠 Today**: greeting with the first name (from the launch data, on the page only); 🔥 streak (days in a row
  in `darsai_daily_activity`, up to today or yesterday; opening the app counts) and this week's days; the daily
  goal (practice answers today / 5); the ▶️ Continue card (the chat's rules: `courses.continue_plan`); course chips;
  🧑‍🏫 Ask the tutor, 🧮 Solve, 📈 Plot.
- **Hand-offs** until step 3 brings practice into the app: ▶️ Continue, the tools and 📐 Math open in the private
  chat (`POST /api/me/handoff`; `ui/miniapp.handoff` runs the chat's own screens through `Screen.direct`), then the
  app closes. A student who never started the bot gets "send /start first" (409).
- **📚 Courses / 🎯 Konkur**: the real course list; a 🔜 course shows its text and 🔔 Notify me (`notify.add_notice`).
- **👤 Profile**: 🎓 Level and 🌐 Language (the chat's Settings), 💎 Premium picks (saved with source `app`),
  🔒 Privacy (the chat's policy, `privacy.policy_body`), 🗑 Delete my data (confirmed in the page; the same
  `privacy.delete_student` and `forget_in_process`). No features that don't exist yet (no reminders switch).
- **Database**: migration 3 adds an index on `darsai_daily_activity (user_id, day)` for the streak. No new table.

### Open points from step 2 (not changed yet)

- **Days are UTC.** The 🔥 streak and the daily goal use UTC days, like `/stats`. In Iran (UTC+3:30), anything
  between 00:00 and 03:30 local time counts for the day before. Decide before the streak matters to students
  (perhaps Tehran days for the streak and goal only).
- **Language change and the chat's bottom keyboard.** Changing the language in the app doesn't send the chat the
  new bottom keyboard (the chat's Settings sends `language.changed` with it). Its labels work in either language,
  so this is only how they look.
- **Removing the 📚 button** (`close_for`) makes a Telegram call on every refused request. Fine at this volume; a
  per-process "already reset" set would make it one call per person.

## Step 3: practice in the app

- A topic picker by level. `POST /api/practice/new {topic, mode}` uses the `practice()` generators and never
  returns the answer. `POST /api/practice/answer` follows the chat's rules: unreadable text doesn't use a try, a
  wrong answer gets one more try, then the solution; `finish()` semantics (the result counts once,
  `record_answer`). It returns the result, the steps and mastery before → after.
- Formulas: the existing Unicode lines (`poly_text`), left to right, Persian digits in Persian (MathML can come
  with Release 2 / sympy).
- A math keypad covering what `readable_answer` accepts (both digit styles, comma and «،», minus, "/", ".") plus a
  "⌨️" switch to the phone's keyboard.
- Hints: «💡 راهنما» / "💡 Hint" reveal the solution steps one at a time, no AI. Not "Guide me": «راهنمایی‌م کن»
  is reserved for Release 2's AI step-checker under Premium.
- "Ask the tutor about this" hands the question and the student's answer to the chat's tutor mode; the app closes.
- Haptic feedback on right / wrong. Rerun the load test.

## Step 4: courses and chapters

- The Courses tab is the course grid; the Math hub shows chapters by grade from a new curriculum map (e.g.
  `modules/math/curriculum.py`: level → textbook → chapters → topics). Chapters without topics yet show 🔜.
  Lessons use `lesson()`.
- The owner is the curriculum expert: draft the chapter lists per grade first (for example Grade 10 «ریاضی ۱»:
  مجموعه، الگو و دنباله / مثلثات / توان‌های گویا و عبارت‌های جبری / معادله‌ها و نامعادله‌ها / تابع / شمارش، بدون
  شمردن / آمار و احتمال) and have the owner correct them before building.

## Step 5: Konkur mock tests (Math first)

- 10 four-choice questions in 15 minutes, from our own generators; distractors from typical mistakes (a sign error,
  swapped or one root only, an arithmetic slip), distinct and plausible. Never questions from commercial test books.
- Negative marking: score = (3 × right − wrong) / (3 × questions), as a percentage.
- The server holds the attempt (a new table with `user_id`; the start time is the server's, and the timer
  follows it); answers are saved as they are chosen; skip and come back later.
- Results: the percentage, right / wrong / blank, what the wrong answers cost, weak topics with links to practice.
- Show the owner a sample test's questions and distractors before testers see it.
