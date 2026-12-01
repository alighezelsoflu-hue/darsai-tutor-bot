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
| 3 | The 📐 Math room, 📘 Learn and ✍️ Practice in the app | Live for testers (PR #13, 2026-12-01) |
| 4 | 🧑‍🏫 Ask the tutor, 🧮 Solve, 📈 Plot and the toolbox in the app; no hand-offs remain | Built 2026-12-01 on `app-4-tools`; the owner's test next |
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
  inner screens, haptic feedback. Events come back through `Telegram.WebView.receiveEvent` (Android),
  `TelegramGameProxy.receiveEvent` (iOS and macOS) or a `message` from the frame (the web version). The page's own
  ‹ Back link and main-action button stay until the first event comes back (it asks for the theme and the viewport
  at start), so a client that sends no events (an unofficial one) never leaves the student stuck; one tap never runs
  an action twice. (Fixed 2026-12-01: on iPhone the back arrow and the main buttons did nothing, because only the
  Android channel was heard and the page's own buttons were hidden.)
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

## Step 4: Ask the tutor, Solve, Plot and the toolbox (built)

Branch `app-4-tools` from `develop` (step 3, 21dc603). Start building only after step 3 has been checked live, so a
fix to step 3 doesn't stack under step 4. After step 4 nothing hands off to the chat. No new table, no migration, no
new setting. The owner approved the plan on 1 December 2026 with all five recommended options (below) and the review
session's chat checks.

What the build changed from the plan:
- Each section's styles now load with its script (`sections/math.css`, `sections/tools.css`): with the shared math
  field in `app.js` the first screen would have been 46 KB. It is 43 KB; Math is 12 KB and the tools 23 KB (script and
  styles together, budget 30).
- The math field and its keypad (`app.mathInput`) moved into `app.js`, shared by Practice and Solve (Solve's keypad has
  `=` in place of the comma).
- `GET /api/me/tools` gives Solve's and Plot's words and examples and the topics' names (for the toolbox's "About
  <topic>"), asked for once when the tools first open.
- The student's own messages are on the right and the tutor's on the left in both languages, as in Telegram.
- Polish before the push (the owner's request): Plot's axes use round steps (1, 2 or 5 × 10ⁿ, e.g. 0, 50, 100, 150)
  in the student's digits; the app has no "range" example chip, because the x from/to fields do that (a typed
  "range a b" still works; the chat keeps its example); five Persian texts reworded.

### What the student sees

- **🧑‍🏫 Ask the tutor** (A4), `#courses/math/tutor[/<topic>]`, without the tab bar: a chat screen.
  - The header: 🧑‍🏫 Ask the tutor, where the student is (Math › Quadratic equations), and "N questions left today"
    (hidden when there is no daily limit).
  - The recent conversation on this topic (the newest 20 messages of the private chat's tutor memory), then the
    question field and a send button at the bottom. Typing dots while the tutor writes.
  - Suggestion chips under the newest answer: "Give me another example", "Explain it more simply", "Give me a
    practice question".
  - At the daily limit: the chat's limit text, and the 💎 Premium picks for students who haven't picked yet (saved
    with source `limit`, as in the chat). Too long, busy and unavailable: the chat's translated texts.
  - A ⋯ menu with 🧹 Clear the tutor's memory (asks first; the same as the chat's ⚙️ Settings).
- **🧮 Solve**, `#courses/math/solve`: an equation field (the step 3 keypad, with `=`, or the phone's keyboard), the
  two examples as one-tap chips, and Solve as Telegram's main button. The result in the student's language (Δ and
  the solutions as formulas); an equation the solver can't take gets the chat's message for it. 🧑‍🏫 Explain step
  by step asks the tutor once and shows the answer under the result.
- **📈 Plot**, `#courses/math/plot`: a function field, the examples as chips, Draw as the main button; the graph
  drawn in the page, with the x range (two fields) and buttons to zoom in, zoom out and move left or right, each of
  which asks the server for the new range.
- **The toolbox** (C3): a 🧰 button on 🏠 Today and every 📐 Math screen opens a bottom sheet over the screen: Ask
  the tutor (about the lesson's or question's topic when there is one), Solve with its field right in the sheet, and
  Plot. Closing the sheet changes nothing. The tutor and Plot open as screens on top; back returns to the same place,
  a question keeping its typed answer and tries.
- Today's tools and the Math room's tiles open these screens; "Opens in the chat" goes away.

### Server

- **`modules/app_tools.py`** (new, no web objects, like `app_math.py`), and routes under `/api/me/` (bodies up to
  8 KB, because a question may have 1,500 characters). What uses the tutor or changes something counts against
  the chat's budget ("write"); Solve and Plot change nothing stored and don't use the tutor, so they use the app's
  read budget (60 in 10 s), where the zoom and move buttons can't crowd out the chat:

  | Route | Budget | What |
  |---|---|---|
  | `GET /api/me/tutor?topic=` | read | the conversation on the topic, questions left today, the chips |
  | `GET /api/me/tools` | read | Solve's and Plot's words and examples, the topics' names |
  | `POST /api/me/tutor` `{question, topic?}` | write | the answer (waits for it), or limit, too long, busy, unavailable |
  | `POST /api/me/tutor/clear` `{confirm: true}` | write | 🧹 clear the tutor's memory |
  | `POST /api/me/solve` `{equation}` | read | the result, or the message for an equation it can't take |
  | `POST /api/me/solve/explain` `{equation}` | write | 🧑‍🏫 the tutor explains it step by step |
  | `POST /api/me/plot` `{function, xmin?, xmax?}` | read | the points to draw |

- **The tutor** goes through `ask_ai_with_memory` with `chat_id = user_id`: the private chat's memory, the same
  daily limit with its refund when a call fails, the same capacity rules (call slots, `AI_DEADLINE_SECONDS`, `AIBusy`,
  `AIQuestionTooLong`) and the same prompt (`math_tutor_prompt` with the student's level and language). The memory
  topic is `math`, or the lesson's topic when opened from a lesson, a question, or the toolbox on one (as the chat's
  📘 Learn does). "Questions left today" reads today's row in `darsai_ai_usage` (a new SELECT, with a PostgreSQL test).
  The limit text and the error texts move to functions that take the language, so the chat and the app share them
  (`tools.ai_error_text`, `premium.limit_text`).
- **One tutor question at a time per student** (per process): a second one while the first is still being answered
  gets 409 and costs nothing. This is also the guard for 🧑‍🏫 Explain: two quick taps can't spend two questions.
  The chat's guard (`claim_last_result`) keeps the last result in the chat's input mode, which the app must not
  touch; one at a time covers the taps without storing anything. The set of students with a question in flight is
  cleared by `forget_in_process` too.
- **AI output is untrusted text.** The server splits each answer into blocks: formula lines (no Persian or English
  words, some math: `=`, digits, operators) and prose. The page renders every block with `textContent`, never as
  HTML; formula blocks go in their own left-to-right box, prose lines get `dir="auto"`. The history shows the
  English prompt of an earlier Explain as "🧑‍🏫 Explain step by step: <the equation>".
- **Solve**: `solve_equation`, with the result built by one function shared with the chat (`solve_view` moves out of
  `ui/tools.py` into a module without Telegram that returns texts and formula lines; the chat formats them as
  today). Several lines: the chat's "one per message". Explain re-solves the equation on the server and asks the
  tutor the chat's question (memory topic `math`), so the page never sends a "result" of its own.
- **Plot: points from the server, drawn in the page** (recommended): the server parses with `parse_plot_input` and
  `Expression` (the page never evaluates anything) and returns at most 400 points, rounded to 4 significant
  figures, with gaps where the function isn't defined, and the y range (`padded_range`). The range is limited as in
  the chat (start below end, at most 10,000 wide). The page draws an SVG: the axes, light grid lines, the curve, and
  the function as a formula. A server image (`create_plot`, as in the chat) would have to be fetched with the
  Authorization header and shown through a blob URL (a CSP change), and is heavier on slow connections.
- **Hand-offs removed**: `POST /api/me/handoff`, `ui/miniapp.HANDOFFS`, `handoff()` and `HandoffFailed` go, with
  their texts (`app.in_chat`, `app.sent`, `app.need_chat`) and tests. A page still open from before the deploy gets
  404 and "Something went wrong"; opening the app again loads the new page. `bind()` and `on_bot_loop` stay (🗑
  Delete my data and the 📚 button use them).
- **The chat's input mode**: the app's tools never set or read it. Practice in the app keeps the shared rule from
  step 3 (a new question closes the chat's open tool), because it is the chat's rule.

### Page code and size

- `webapp/sections/tools.js` (the tutor, Solve, Plot and the toolbox sheet) loads the first time a tool or the 🧰
  button opens; it may become two files (`tutor.js`, `tools.js`) if it passes the 30 KB budget. The 🧰 button
  itself is a few lines in `app.js`. The first screen stays within 45 KB (36 KB now).
- The keypad moves from `math.js` to a small shared part, so Solve and Practice use the same one.

### Tests

- The tutor with the provider mocked: an answer saved in the private chat's memory and shown in the history; the
  daily limit and the Premium picks with source `limit`; a failed call gives the question back; too long, busy,
  unavailable in both languages; one at a time (409, nothing charged); the answer's text never put into HTML
  (`<b>` and `<script>` come back as text blocks); 🧹 clearing.
- Solve: results and every error in both languages, several lines, Explain asking the tutor once.
- Plot: the points, the caps (400 points, the range), gaps, unreadable input.
- The page: the toolbox keeps the route and the typed answer; the section within budget; no `innerHTML` in the
  section scripts (a test checks the source).
- The hand-off route and texts gone; `"tutor"`, `"solve"`, `"plot"` no longer set the chat's input mode.
- `test_postgres`: the new SELECT of today's usage. No load test: nothing every update runs through changes.

### Testing order

Step 4 also changes chat code every student uses (`solve_view` moves out of `ui/tools.py`; `ai_error_text` and
`limit_text` take the language). The chat's tests stay unchanged and passing as proof that the chat behaves as
before, and because the owner tests on the live bot, the chat is checked there first:

1. Right after the deploy, in the chat: 🧮 Solve with a linear equation, a quadratic and one it can't take (e.g.
   x³ = 8), then 🧑‍🏫 Explain step by step, and the tutor's daily-limit message if a test account can reach it.
2. Then the app, testers only: the tutor (a question, the chips, the limit if possible),
   Solve and Explain, Plot and its range, the toolbox from a lesson and from a question with a typed answer, and a
   tutor question in the app followed by one in the chat (the same memory).
3. With the test: every new Persian text in one list (the tutor screen, the chips, Solve, Plot, the toolbox: about
   20).

### The owner's decisions (all as recommended)

1. **The chips** are fixed texts sent as the student's message (shown in the conversation and saved in the memory like
   any question), each using one of the day's questions, shown under the newest answer.
2. **Plot** is drawn in the page from the server's points, moved and zoomed with buttons that redraw from the server
   (finger drag and pinch later, if wanted).
3. **No "Recent"** in the toolbox: nothing new is stored anywhere.
4. **The 🧰 button** is on 🏠 Today and every 📐 Math screen (not on the tools' own screens).
5. **🧹 Clear the tutor's memory** clears every topic, like the chat's Settings.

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
