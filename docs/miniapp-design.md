# DarsAI Mini App: design and steps

The 📚 Mini App is DarsAI inside Telegram as a small web app, next to the chat. It is built in steps, one branch
each from `develop`: a short plan first, then the build, then the owner's test before anything is pushed.

## Direction: the full app (chosen 1 December 2026)

Every section of the bot works inside the app, and nothing sends the student to the chat. The chat bot keeps
working and shares the same data (settings, progress, the active practice question, streak, Premium picks), so a
student can use either.

Layout: option A with option C's toolbox. The mockups are on the design canvas
https://claude.ai/artifact/UUNGt5EB1b6UfCECbWHtxZ (screens A1 to A4, and C3 for the toolbox). The Persian text in
the mockups is a draft.

- **The five tabs stay**: 🏠 Today, 📚 Courses, 🎯 Konkur, 📊 Progress, 👤 Profile (A1).
- **A course opens a room** (A2, Math first): the level chip, a suggested next topic, tiles for Learn, Practice,
  Ask the tutor, Solve, Plot and Konkur Math (🔜), and the level's topics with mastery bars.
- **Practice** (A3) is one question per screen with the student's answer field and a math keypad, plus Hint,
  Easier and Harder, and the check button as Telegram's main button.
- **The tutor** (A4) is a full chat screen with suggestion chips.
- **The toolbox** (C3) is a button that opens Ask the tutor, Solve and Plot in a bottom sheet from any screen,
  keeping the student's place.

| Step | What | Status |
|---|---|---|
| 1 | Reachability test: a read-only 📊 Progress page for testers, with load timings | Live (2026-11-23) |
| 2 | The app frame (five tabs), 🏠 Today, 👤 Profile | Live for testers (2026-12-01) |
| 3 | The 📐 Math room, 📘 Learn and ✍️ Practice in the app | Built 2026-12-01 on `app-3-math`; the owner's test next |
| 4 | 🧑‍🏫 Ask the tutor, 🧮 Solve, 📈 Plot and the toolbox in the app; no hand-offs remain | Planned |
| 5 | 📚 Courses with chapters per grade | Planned |
| 6 | 🎯 Konkur mock tests (Math first) | Planned |

## Rules for every step

- **Identity** only from Telegram's signed launch data (`webapp.caller()`, `miniapp.check_init_data`): 401
  without it, and never a user id sent by the page. Every `/api` route takes the student through
  `Depends(webapp.api_student("read" | "write"))`, which also applies the speed limit (Phase 1 step 9: writes
  share the chat's budget, reads have their own) and, for `/api/me…`, who may use the app (403 otherwise).
- **Nothing from other hosts**: no CDN, no Google Fonts, no `telegram-web-app.js` (many hosts may be blocked in
  Iran). The app carries its own Persian font, served by our server with its licence file next to it. A strict
  Content-Security-Policy, vanilla JavaScript (ES5 for old phones).
- **A fast first screen**: each section's code loads the first time the section opens, not with the first screen.
  Size budgets (from step 3; a test checks each, uncompressed): the first screen (page, script and styles)
  at most 45 KB, each section's script at most 30 KB, the font at most 50 KB in all and only for Persian. Measure
  the first paint (the ping).
- **Text**: the page's own words are `app.*` strings in English and Persian; the bot's words (course names,
  buttons, the policy…) come with the data in the student's language. Right to left and Persian digits in
  Persian; the week starts on Saturday in Persian. The owner reviews every Persian text (casual «تو»): at test
  time the owner gets every new Persian text of the step in one list.
- **Telegram's look and controls**: theme colours (`themeParams`), the main button
  (`web_app_setup_main_button`) for a screen's one main action, the back button (`web_app_setup_back_button`) on
  inner screens, haptic feedback; the page's own buttons stand in when Telegram's channel isn't there.
- **The chat and the app share everything**: settings, mastery, the active practice question (keyed
  `(chat_id, user_id)`, the app's chat being the private one), Premium picks, 🔔 Notify me. Server logic reuses the
  existing modules through `asyncio.to_thread`; no second copy of a rule. The server judges answers; the page
  never decides right or wrong and never gets an answer or a solution before the question is over.
- **Personal data**: a new table needs a `user_id` column, a migration, a PostgreSQL test, and updates to
  `docs/data-inventory.md` and the privacy policy. The first name in the launch data may be shown by the page,
  never sent on its own or stored.
- **Testing**: Mini App steps can be tested on the live bot (testers only). Anything that changes the chat for
  every student is tested on the test bot (`run_local.py`) first. The automatic tunnel for testing the app
  locally (`run_local.py` starting cloudflared) is optional: only when the owner asks for it.
- **Rollout**: testers only (`ADMIN_USER_IDS` + `MINIAPP_TESTER_IDS`) until `MINIAPP_FOR_EVERYONE` is turned on.
  Turning it on gives everyone the 📚 menu button (the bot's default menu button) and `/app`. While it is off,
  someone who is no longer a tester gets "not available yet" and their 📚 button is reset (`MenuButtonDefault`).

## Step 2: the frame, Today and Profile (live for testers)

- **Tabs** (hash routes): 🏠 Today `#today`, 📚 Courses `#courses` (`#courses/<id>` for a 🔜 course), 🎯 Konkur
  `#konkur`, 📊 Progress `#progress`, 👤 Profile `#profile` (`#profile/privacy`, `#profile/delete`).
- **One request** when the app opens: `GET /api/me` (`app_views.me_payload`) gives all five tabs and notes the
  student as active today (`stats.mark_seen`). Each change (`POST /api/me/settings`, `/premium`, `/notify`)
  answers with the same payload.
- **🏠 Today**: greeting with the first name (from the launch data, on the page only); 🔥 streak (days in a row
  in `darsai_daily_activity`, up to today or yesterday; opening the app counts) and this week's days; the daily
  goal (practice answers today / 5); the ▶️ Continue card (the chat's rules: `courses.continue_plan`); course chips;
  🧑‍🏫 Ask the tutor, 🧮 Solve, 📈 Plot.
- **Hand-offs**: ▶️ Continue, the tools and 📐 Math open in the private chat (`POST /api/me/handoff`;
  `ui/miniapp.handoff` runs the chat's own screens through `Screen.direct`), then the app closes. A student who
  never started the bot gets "send /start first" (409). Step 3 brings ▶️ Continue and 📐 Math into the app; step 4
  the tools, and then the hand-offs are removed.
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

## Step 3: the Math room, Learn and Practice (built)

Branch `app-3-math` from `develop`. No new table, no migration, no new setting. The owner approved the plan on
1 December 2026 and decided: a right answer after a hint counts like a second try; Persian digits on the keypad and
in formulas; compression on; the font download (done, every file checked against its blob sha).

### What the student sees

- **📐 Math opens in the app** (Today's course chip, the Courses tab): the Math room (A2), `#courses/math`.
  - 📐 Math with the level chip (🎓 Grades 10–11 ▾). The chip opens the level choices (`#courses/math/level`), the
    same setting as 👤 Profile and the chat's ⚙️ Settings.
  - ⭐ Suggested next: the level's weakest topic and its difficulty (`practice.weakest_topic`, like the chat's
    hub), with ▶️ Start practice.
  - Tiles: 📘 Learn, ✍️ Practice, 🧑‍🏫 Ask the tutor, 🧮 Solve, 📈 Plot, 🎯 Konkur Math 🔜. Until step 4 the tutor,
    Solve and Plot tiles still open in the chat, and say so. Konkur Math opens the Konkur 🔜 screen with
    🔔 Notify me.
  - The level's topics with their mastery bars (percent, ✅ and ❌ counts). A topic opens its practice.
- **📘 Learn**: `#courses/math/learn` lists the level's topics; `#courses/math/learn/<topic>` is the existing
  lesson (`lesson()`): the intro paragraphs with their formulas, then the worked example with its steps. The main
  button is ✍️ Practice this topic; 🧑‍🏫 Ask the tutor about this opens the chat's tutor with the lesson's topic
  (a hand-off until step 4).
- **✍️ Practice**: `#courses/math/practice` lists the level's topics with mastery; `#courses/math/practice/<topic>`
  is one question per screen (A3), without the tab bar.
  - The first line says where the student is (Math · Grades 10–11 › Quadratic equations), then the difficulty
    and the tries left.
  - The prompt and its formulas; "two answers, separate them with a comma" when there are two.
  - 💡 Hint, 🔽 Easier, 🔼 Harder (Easier is hidden on easy questions and Harder on hard ones). Easier and Harder
    replace the question with a new one at that difficulty without counting it, like the chat's ⏭ Skip, and keep
    that difficulty until the student picks a topic again (the chat's modes `e`/`m`/`h`).
  - The answer field and the keypad. Telegram's main button is "Check".
  - The chat's rules: text the server can't read uses no try ("I couldn't read that", with an example); a wrong
    answer gets one more try; a second wrong answer, or 💡 Show solution, ends the question as missed.
  - The result, on the same screen: ✅ Correct / ✅ Correct on the second try / ❌ Not this time; 💡 How to solve
    it (every step); the mastery change (Quadratic equations 70% → 76%, with the bar); "Next questions: 🔴 Hard"
    when the automatic difficulty moves; today's goal (✍️ 3 of 5, 🎉 when it's done). Haptic feedback for right
    and wrong. The main button is ➡️ Next question; 🔽 Easier, 🔼 Harder and 📚 Topics below.
- **▶️ Continue** on Today opens practice in the app with the chat's rules (`courses.continue_plan`, unchanged):
  the unfinished question (from the chat or the app, under 24 hours) with the tries left, else a new question in
  the topic practised last, else ▶️ Start with the weakest topic.
- **The Courses tab**: 📐 Math opens the room, without "Opens in the chat".

### The keypad

- Keys: the digits, `x`, `²`, `√`, `(` `)`, `−`, `,` and ⌫ (the owner's list), plus what today's answers need:
  `+` and `^` (derivatives such as 4x³ + 2x), `/` (fractions such as 1/2 in hard quadratics), `.` (0.5 is read
  the same as 1/2), and ⌨️ to switch to the phone's keyboard (to edit in the middle of an answer). The decimal key
  writes `.` in both languages: in Vazirmatn the Persian decimal mark `٫` looks like the `/` key beside it. The
  comma key writes «،» in Persian.
- The keypad writes at the end of the answer, and ⌫ deletes the last character; `^3` shows as ³.
- Persian students see Persian digits on the keys and in the formulas, as in their textbooks. The server reads both
  digit styles (it already does).
- `√` is new to the answer reader: today `√4` is "unreadable" and only `sqrt(4)` works. Step 3 teaches
  `normalize_expression` to read `√4`, `√(x + 1)` and `2√3`. A typed `√` then reads in the chat too, so this part
  is tested on the test bot first.

### Hints

- 💡 Hint («💡 راهنما») shows the next solution step's instruction without its formula ("Subtract 5 from both
  sides"), one step per press, until all are shown. The answer never shows, and every question has at least one
  hint (easy linear equations have one step). No AI; «راهنمایی‌م کن» stays reserved for Release 2's AI
  step-checker under Premium. The chat gets no hint button in this step.
- The owner decided: any right answer after at least one hint counts like a second try (half the mastery gain,
  headline "✅ Correct, with a hint!"), so hints can't push the difficulty up. The hint count is kept in the stored
  question on the server, never taken from the page.

### Server

- **`modules/math/practice_flow.py`** (new, no Telegram): the chat's practice rules move out of `ui/practice.py`,
  so the chat and the app use one copy: making a question (the mode gives the difficulty, else mastery does; id,
  tries, time), judging an answer (unreadable, try again, right on the first or second try, missed), and finishing
  it (`clear_active_question` with its id first, so it counts once, then `record_answer`). A try and a hint each write only
  their own field (`change_active_question`, `add_active_question_hint`), so one at the same moment as the other
  never undoes it. `ui/practice.py` calls
  them; the chat behaves as before, and its tests stay as they are.
- **`modules/app_math.py`** (new, no web objects, like `app_views.py`): the room, the lesson, the question and the
  result, as finished text in the student's language. Formulas are finished text too (x^2 → x², - → −, Persian
  digits in Persian), and the page shows each one in its own left-to-right box (`dir="ltr"`), never inside a
  Persian sentence: otherwise a minus sign before a Persian digit gets reordered (the reason the chat puts
  formulas on their own line). A question sent to the page never has its answer or its steps; the steps come with
  the result, the hints one at a time.
- **Routes** in `webapp.py`, all under `/api/me/` so the testers-only check applies:

  | Route | Kind | What |
  |---|---|---|
  | `GET /api/me/math` | read | the room |
  | `GET /api/me/math/lesson/<topic>` | read | a lesson |
  | `POST /api/me/math/practice/open` `{topic}` | write | a topic's practice screen: the unfinished question if it is in this topic (from the chat or the app), else a new one |
  | `POST /api/me/math/practice/new` `{topic, mode}` | write | a new question (➡️ Next, 🔽 Easier, 🔼 Harder): replaces the active one and clears the chat's input mode, as the chat does |
  | `POST /api/me/math/practice/answer` `{id, answer}` | write | unreadable, try again, or the result |
  | `POST /api/me/math/practice/hint` `{id}` | write | the next hint (the count is kept in the question) |
  | `POST /api/me/math/practice/solution` `{id}` | write | the result, counted as missed |

  An answer, hint or solution for a question that was finished or replaced meanwhile (in the chat, or by a second
  tap) gets 409; the page says "This question is already finished" (`toast.question_over`) and shows the current
  question. Answers longer than 200 characters are unreadable, as in the chat.
- **Shared with the chat**: the same active question row (`chat_id = user_id`), so a question started in the chat
  can be answered in the app and the other way round, and ▶️ Continue finds it in either. Buttons on the chat's
  question message stay; pressing one after the app finished the question says "This question is already
  finished", as when two answers race today. Mastery, today's practice count (the goal, the streak, `/stats`) and
  📊 Progress change exactly as in the chat (`record_answer`).
- **Hand-offs**: `ui/miniapp.HANDOFFS` keeps the tutor (with an optional lesson topic), Solve and Plot; ▶️ Continue
  and 📐 Math are removed from it.
- `docs/data-inventory.md`: the active question also holds how many hints were shown. CLAUDE.md is updated with
  the build.

### Open point for later (not changed in step 3)

- **Dodging a miss.** In the chat today, ⏭ Skip after a wrong first try starts a new question without counting
  the miss, and the app's Easier and Harder do the same. A student can avoid ever having a miss counted. If the
  owner wants this changed, it changes for both, in `practice_flow`.

### Page code and size

- `index.html`, `app.css` and `app.js` stay the shell and the five tabs. `webapp/sections/math.js` (the room,
  Learn, Practice and the keypad) loads the first time 📐 Math, ▶️ Continue or a practice link opens, as a script
  from this server (the CSP already allows it): "Loading…" while it loads, Try again if it fails. The styles stay
  in `app.css` while it is within the budget, so nothing shows unstyled.
- Budgets (see the rules): first screen ≤ 45 KB (36 KB as built, 24 KB before), `sections/math.js` ≤ 30 KB
  (14 KB), the font ≤ 50 KB (43 KB).
- Compression (recommended): FastAPI's `GZipMiddleware` for responses over 1 KB, so the scripts, styles and
  `/api/me` travel about three times smaller on slow connections. The installed Starlette (0.41.3) compresses
  every content type, so `/app/fonts/` bypasses it: woff2 is compressed already, and gzipping it again only costs
  CPU.
- Caching: the page's files keep `no-cache` with their ETag, so a deploy shows at once; the font files carry
  their version in their name and are cached for a year.

### The Persian font

- Vazirmatn (SIL Open Font License 1.1; "Copyright 2015 The Vazirmatn Project Authors"; no Reserved Font Name),
  the font of the mockups. Its Non-Latin variant, which has only the Persian and Arabic letters, in two weights:

  | File | Size | Git blob sha |
  |---|---|---|
  | `Vazirmatn-NL-Regular.woff2` | 21,864 bytes | `bd0589b743f06cee92f52a4b0174758bb5c30a7c` |
  | `Vazirmatn-NL-Bold.woff2` | 22,308 bytes | `d924f2989f009353e5c9b43fef12237460f96f19` |
  | `OFL.txt` | 4,391 bytes | `be66b3824e9772e75141e631695c5256f105fb57` |

  Source, pinned: github.com/rastikerdar/vazirmatn at tag `v33.003` (the latest release, 2022-06-22; annotated
  tag object `f68f7bc5dd1d046bd6a5a2bda355bd6d430e807a`), the fonts from `misc/Non-Latin/fonts/webfonts/` and
  `OFL.txt` from the top folder. The release publishes no checksums (its one asset is a 13 MB zip), so each
  downloaded file is checked with `git hash-object` against the blob sha above. The files are not changed (only renamed with the sha for
  caching), live under `webapp/fonts/` with the repository's `OFL.txt` beside them, and are served at
  `/app/fonts/…`, the licence included. Downloading them waits for the owner's OK.
- Only for Persian text: `@font-face` with a `unicode-range` for the Arabic script, so English screens and the
  formulas' Latin letters download nothing and keep the system font. `font-display: swap`, so the first paint
  never waits for the font.
- The CSP gains `font-src 'self'`.

### Tests

- The API: a question never carries its answer or steps; unreadable text keeps both tries; wrong, then wrong again
  is missed; right on the first and second try; a first-try right answer with and without a hint; mastery
  before → after and today's count; answers as the Persian keypad and phone keyboards write them (`−۲، −۱`,
  `-٢, -١` with Arabic-Indic digits, `۰٫۵`, `1/2`), which the reader already accepts; a
  finished question gets 409; a question from the chat answered in the app and the other way round; Easier and
  Harder; the 24-hour limit; the speed limit and 403 for non-testers; the room and a lesson in both languages.
- `practice_flow`: its own tests, and the chat's practice tests unchanged and passing.
- The answer reader: `√` forms.
- The size budgets, the font files' headers and licence, the CSP's `font-src`.
- No new SQL, so no new PostgreSQL test; the existing ones still run.
- The load test again (the chat's practice code moved), compared with the baseline in `docs/load-test.md`.

### Testing order

1. The test bot: practice in the chat (the moved rules) and answers with `√`.
2. After the PR to `main`: the live bot, testers only: the Math room, Learn, Practice, ▶️ Continue, and one
   question started in the chat and answered in the app.
3. With the test: every new Persian text in one list.

## Step 4: Ask the tutor, Solve, Plot and the toolbox

- **🧑‍🏫 Ask the tutor** (A4): a full chat screen with suggestion chips. Every question goes through
  `ask_ai_with_memory` (the same daily limit, memory topics and capacity rules: too long, busy, the deadline), with
  typing dots while waiting, and the daily-limit message with the 💎 Premium picks.
- **🧮 Solve**: `solve_equation`, the results in the student's language (`SolveError.code`), 🧑‍🏫 Explain step by
  step (once, `claim_last_result`).
- **📈 Plot**: the step 4 plan decides between drawing in the page (moved and zoomed with a finger; the server
  works out the points, because the page never evaluates expressions) and the server's image (`plot.py`, as in
  the chat).
- **The toolbox** (C3): a button on every screen opens Ask the tutor, Solve and Plot in a bottom sheet; closing it
  goes back to the same place (a lesson, or a question with its typed answer). Opened from a lesson or a
  question, the tutor knows the topic.
- After step 4 no hand-offs remain: `POST /api/me/handoff` and `ui/miniapp.HANDOFFS` are removed.

## Step 5: courses and chapters

- The Courses tab is the course grid; the Math room shows chapters by grade from a new curriculum map (e.g.
  `modules/math/curriculum.py`: level → textbook → chapters → topics). Chapters without topics yet show 🔜.
  Lessons use `lesson()`.
- The owner is the curriculum expert: draft the chapter lists per grade first (for example Grade 10 «ریاضی ۱»:
  مجموعه، الگو و دنباله / مثلثات / توان‌های گویا و عبارت‌های جبری / معادله‌ها و نامعادله‌ها / تابع / شمارش، بدون
  شمردن / آمار و احتمال) and have the owner correct them before building.

## Step 6: Konkur mock tests (Math first)

- 10 four-choice questions in 15 minutes, from our own generators; distractors from typical mistakes (a sign error,
  swapped or one root only, an arithmetic slip), distinct and plausible. Never questions from commercial test books.
- Negative marking: score = (3 × right − wrong) / (3 × questions), as a percentage.
- The server holds the attempt (a new table with `user_id`; the start time is the server's, and the timer
  follows it); answers are saved as they are chosen; skip and come back later.
- Results: the percentage, right / wrong / blank, what the wrong answers cost, weak topics with links to practice.
- Show the owner a sample test's questions and distractors before testers see it.
