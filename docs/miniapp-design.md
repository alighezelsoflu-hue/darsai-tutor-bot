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
| 4 | 🧑‍🏫 Ask the tutor, 🧮 Solve, 📈 Plot and the toolbox in the app; no hand-offs remain | Live for testers (PR #14; iPhone back fix PR #15) |
| A | The night-sky look (option 2 of the visual style) | Live for testers (PR #16) |
| B | The welcome in the app (language, grade, first course) and a faster start | Live for testers (PR #17) |
| 5 | Topics by grade: single grades and streams, chapters in the book's order, every topic through the tutor, search | Live (PR #18, 2026-12-02); the app part for testers |
| 6 | Math content for every level: lessons and practice for all 263 topics that are tutor only, in batches by grade | Approved 2026-12-02; batch 0 being built on `app-6-content` |
| 7 | 🎯 Konkur mock tests (Math first) | Planned, after step 6's 10th to 12th batches |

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

## Plan A: the night-sky look (built)

The owner chose option 2 of the visual style on 1 December 2026: the canvas's "Visual style · 3 options" page,
screens S2-Today, S2-Result and S2-TutorDark. The layout stays (A, the five tabs, the rooms, the toolbox); only the
look changes. Branch `app-style` from `develop`. No migration, no new setting; the server only adds a few numbers the
new screens show (the streak as a number, the mastery before the answer, whether this answer reached the goal). The
owner chose everything this plan covers; only a bigger first-screen budget would need their OK.

What the build changed from the plan:
- The budget held without asking for more: besides moving the math field into `math.js` and the tabs into
  `sections/me.js`, the page now carries only the texts `app.js` uses, and each section's script starts with its own
  (`window.DarsAI.addTexts`). The first screen is 44.0 KB of 45 (it carried all 82 texts in both languages, 8 KB, and
  uses 26); math is 23 KB, tools 27 KB and me 6 KB of their 30. A section's script answers 304 when unchanged.
- Labels lose an emoji at their end too (e.g. "Konkur Math 🔜"), and the greeting's 👋 is gone (`app.hello`).
- The icons' classes are `i-<name>`, so an icon can't take a screen's styles (the 📈 icon took the graph's).

### The palette

| Token | Light | Dark |
|---|---|---|
| page | #F4F6FB | #0B1230 |
| surface / raised surface | #FFFFFF (radius 20–24, soft shadow) | #141C40 / #18214D |
| border | #E6E9F4 | #24306A / #2A3570 |
| ink / muted | #121530 / #565C78 | #EEF0FF / #A3A9C9 |
| primary | #4F46E5 | #4F46E5 |
| navy (the hero header, the Konkur row) | #13205A | #13205A |
| gold (the streak, achievements, the mastery gain) | #F5B544 | #F5B544 |

Course colours from the logo: math #4F46E5, physics #0284C7, chemistry #E11D48, AI #D97706, biology #16A34A,
astronomy #9333EA. Contrast at least 4.5:1 for text (gold is used on navy and as fills, never as small text on
white), touch targets at least 44 px, line height 1.7 for Persian.

### Light or dark, as the student's Telegram is

- Telegram doesn't send "light" or "dark" as such: its own script works it out from the theme's background colour.
  The page does the same with `tgWebAppThemeParams.bg_color` at start and with each `theme_changed`, and then uses
  **our** light or dark palette, not Telegram's raw colours. Outside Telegram it follows `prefers-color-scheme`.
- It sets Telegram's own frame to match, so the app looks seamless: `web_app_set_header_color` and
  `web_app_set_background_color` with our page colour, and `web_app_set_bottom_bar_color`, each only when the
  client's `tgWebAppVersion` supports it (6.1, 6.9 for a custom header colour, 7.10 for the bottom bar).

### The screens

- **🏠 Today (S2-Today):** a navy hero with the greeting, the course and grade, the 🧰 button, a gold 🔥 count with
  its week of dots, and the daily goal as a gold ring; the ▶️ Continue card overlapping the hero's bottom edge;
  the course tiles with round coloured icons; a navy Konkur row.
- **The practice result (S2-Result):** the question in a navy header; a big card with a gold star and «درسته!»
  (or the missed / second-try headline), the mastery bar with the gain drawn in gold and a "+۶٪" badge; small goal
  (ring) and streak cards; the numbered solution steps; Easier, Harder and Topics as outlined buttons above Next.
- **The tutor (S2-TutorDark, and its light version):** a header with the 🧑‍🏫 icon, where the student is and the
  questions left as a gold outlined chip; the student's bubbles indigo, the tutor's on a raised surface with
  formulas in their own boxes; outlined chips; a rounded composer with a gold send button.
- **Every other screen** (the room, lessons, practice, Solve, Plot, Courses, Progress, Profile, the toolbox
  sheet) gets the same tokens, radii and shadows; the plot uses the course colour for its curve.
- **A short celebration** on a right answer and when the daily goal is reached: a burst of a few gold stars,
  CSS only, under a second, nothing at all with `prefers-reduced-motion`, plus the success haptic. The result
  says when this answer reached the goal (a new `goal.reached` flag in the result).
- **Skeletons** (grey placeholder shapes) instead of the "Loading…" text: the first paint is a Today skeleton
  drawn by `index.html` and `app.css` alone, before any script or request.

### Icons instead of emoji

- Our own SVG icons, about 20 single-path line icons (the five tabs, the six courses, Learn, Practice, the
  tutor, Solve, Plot, the toolbox, fire, star, play, back, send, hint), drawn from one small table of paths in
  `app.js`. Emoji look different on every phone and old Android shows boxes.
- The bot's own words that the app shows keep their emoji in the chat; the server sends the app the label without
  its leading emoji plus an icon name (e.g. `{"icon": "tutor", "label": "Ask the tutor"}`). The chat doesn't
  change.

### Size

The first screen is 45,017 bytes of 46,080 (45 KB). The restyle must replace, not add:
- the math field and keypad (`app.mathInput`, about 3.5 KB) move from `app.js` into `sections/math.js` (Solve
  always opens through the Math section, and the toolbox's Solve uses a plain field);
- 📚 Courses, 🎯 Konkur, 📊 Progress and 👤 Profile (with Privacy and Delete) move into a new `sections/me.js` and
  `.css`, loaded the first time one of those tabs opens (about 4 KB of script and their styles);
- in return the core gets the palette, Today's new look, the icon table (about 2.5 KB) and the skeleton.

That should land at or under 45 KB. If it doesn't, I'll stop and propose 50 KB, because the icon table and the
skeleton make the first paint faster rather than slower; the test keeps checking whichever number is agreed.
Gzipped, the first screen is about a third of that.

### Tests and checking

- The palette: both sets of tokens, the scheme picked from `bg_color` (light and dark examples) and on
  `theme_changed`; the header colour events sent only for supported versions.
- The size budgets; every section with its styles; no emoji left in the page's own texts.
- Headless Chrome screenshots of Today, a result, the tutor and Plot, light and dark, Persian and English, and
  with reduced motion; I compare them with S2-Today, S2-Result and S2-TutorDark.
- The owner's check on the live bot (testers): light and dark on iPhone and Android.

## Plan B: the welcome in the app, and a faster start (built)

The owner's words: new students should go straight to the app after Start, quickly, and choose the language and
the grade there too. Built after A, in the new look. Branch `app-welcome` from `develop`. The owner answered the four
decisions below on 1 December 2026 ("Yes, all four": the recommended options).

As built: the welcome is a section of its own (`sections/welcome.js`, loaded only for new students), on the routes
`#welcome`, `#welcome/level` and `#welcome/course`; the app sends a student whose data says `setup_done: false` there
and everyone else away from it. The chat's setup shows a 🔜 course's screen with 🔔 Notify me rather than saving it;
the app saves the notice straight away, because the student lands on 🏠 Today (decision 2), and says so with the
"I'll tell you when it's ready" toast. The BotFather steps are in `docs/operations-checklist.md`.

### 1. The welcome in the app

- A student without `setup_done` opening the app gets three short screens instead of Today:
  1. the language, فارسی / English (until they pick, the screen is in Telegram's guess, as now);
  2. the grade (the four levels);
  3. the first course (📐 Math is live; a 🔜 course saves 🔔 Notify me, as the chat's setup does).
- Then Today (or the Math room when Math was picked).
- Each answer is saved as it is given, with the chat's own storage: the language and the level through
  `POST /api/me/settings`, the last answer through a new `POST /api/me/setup {course}` that saves the notice for a
  🔜 course and calls `finish_setup`. So a student set up in the chat never sees the welcome, and one set up in the
  app isn't asked again in the chat.
- The chat's bottom keyboard: the app can't send it. A student set up in the app gets it with their first message
  in the chat, through the existing one-time notice (`keyboard_notice`).

### 2. /start in the chat for a new student who may use the app

- For a new student who may use the app (`miniapp.allowed`), /start in the private chat sends a short welcome with
  one big "📚 Open DarsAI" button (a `web_app` button), instead of the three setup questions.
- Under it, a small "Continue in the chat" button runs today's chat setup, for anyone whose app doesn't open
  (old clients, or where the page is blocked).
- Set-up students get /start as today, plus the "📚 Open DarsAI" button on the home screen.
- Students the app isn't open to see no change. Until launch that is everyone except the testers, so this is
  tested on the live bot by the testers, and changes the chat for everyone only when `MINIAPP_FOR_EVERYONE` is on.

### 3. The fast paths (Telegram never opens an app without a tap)

- (a) The welcome's button and the 📚 menu button.
- (b) The Main Mini App link, `t.me/<bot username>?startapp=<source>`, which opens the app straight from an ad
  or a channel post, without pressing Start. The page sends Telegram's `start_param` with its launch data, and
  when the app first sees a new student, it is saved as their start-link source in `darsai_first_seen` (the
  `activity.valid_source` rules), so `/stats` counts app links like /start links. No new data: the same column.
- (c) The owner turns the Main Mini App on in BotFather only at launch, together with `MINIAPP_FOR_EVERYONE`,
  because until then everyone but the testers would see "not available yet". The steps then:
  1. In Telegram, open @BotFather and send /mybots.
  2. Choose the DarsAI bot, then Bot Settings, then Configure Mini App, then Enable Mini App.
  3. Send the app's address (the same as `MINIAPP_URL`; for the live bot, the Render address followed by /app).
  4. The bot's profile then shows an "Open app" button, and `t.me/<bot username>?startapp=<source>` links work;
     the sources follow the start-link rules (letters, digits, _ and -, at most 64).
  BotFather's menu names can differ slightly between versions; the plan's wording will be checked against it on
  the day.

### 4. Permission to message the student (for the owner to decide)

- At the end of the welcome, the app could ask Telegram for permission to send the student messages
  (`web_app_request_write_access`). Only students who opened the app through a link and never pressed Start need
  it; for everyone else the bot may already write.
- Nothing new would be stored: Telegram keeps the permission, and the bot simply tries to send and notes a
  refusal in the log. The policy would need a line saying the bot may send reminders and announcements and how to
  stop them, which belongs with the reminders themselves (Phase 1 step 10).
- My recommendation: don't ask yet. Ask in step 10, when there is something to send, so the request makes sense
  to the student.

### 5. Speed of the new student's path

- I'll measure the page, `GET /api/me` and each welcome save on the live bot (the ping already records the page's
  timings and the API time), and log the server time of `/api/me`.
- `/api/me` now opens six pooled database connections one after another; at Neon's distance from Render (both in
  Frankfurt) that costs tens of milliseconds, not seconds. I'll take it to one connection only if the measurement
  shows it matters, because it means passing one cursor through six modules.
- The biggest delay by far is Render's free plan: after about 15 minutes without requests the service sleeps,
  and the next request (a /start or opening the app) waits for it to wake up, often 30 to 60 seconds. Only Render
  Starter (or another always-on plan) removes that.

### Tests and checking

- The welcome: a student without `setup_done` gets the welcome flag and three steps; each save; the 🔜 notice; a
  student set up in the chat skips it; one set up in the app gets the chat's home on /start (no setup questions),
  and the keyboard notice on their first chat message.
- /start: new and allowed → the welcome with the two buttons; new and not allowed → the chat's setup as today;
  set up and allowed → as today plus the app button. "Continue in the chat" runs the setup.
- `start_param`: saved as the source for a new student only, with the valid_source rules; ignored for others.
- The owner's test: their test account becomes new with 🗑 Delete my data, then /start, the welcome and Today, on
  iPhone and on Android.

### The owner's decisions (all as recommended)

1. **Permission to message**: not asked now; asked in step 10, with the reminders.
2. **After the welcome**: 🏠 Today.
3. **The /start welcome's words** and the two buttons' labels: drafted with the build (`start.app_welcome`,
   `btn.open_darsai`, `btn.setup_chat`), for the owner to change before anyone sees them.
4. **Who gets the app welcome on /start**: every new student the app is open to (`miniapp.allowed`).

## Step 5: topics by grade (live)

The owner approved the design on 2 December 2026: the canvas's "Topics by grade" page, screens T1 to T4, with the
green "Chosen" note. The same day the owner said "Yes, all of them" to this plan's ten open decisions (all as
recommended, listed at the end) and added three university books. Branch `app-5-topics` from `develop` (43b7998).
What the owner decided:

1. Single grades instead of the four level groups: 7th, 8th, 9th, 10th, 11th, 12th and university, plus the
   stream (ریاضی و فیزیک or تجربی) for 11th and 12th, because their books differ. Existing students are asked their
   exact grade once.
2. The whole syllabus shows now. A topic without practice questions yet opens the AI tutor about that topic and
   offers «خبرم کن» for its practice.
3. Practice questions are added later, grade 12 first, then 10th and 11th. **Step 5 is the structure only**; new
   practice content comes in its own steps after it.
4. The chapter lists on the canvas are a draft from memory. The draft of every chapter's topics is in
   **`docs/math-curriculum-draft.md`**, one list for the owner to correct. The build can start on the draft, but
   nothing goes live (no push of the build) until the owner has corrected it.
5. University has four books, in study order: ریاضی عمومی ۱، ریاضی عمومی ۲، معادلات دیفرانسیل، ریاضیات مهندسی. The
   grade stays one choice, «دانشگاه»; the Math room has a book switch, like the stream switch of 11th and 12th.

The 🎯 Konkur tab doesn't change in this step.

### As built (2 December 2026: commit 1bfe85f, PR #18)

Built as planned, with these differences:
- **Routes**: a topic is `#courses/math/topic/<topic>[/<chapter>]` (the topic first, so a practice result's 📚 Topics
  button can open it without a chapter); a chapter is `#courses/math/chapter/<chapter>[/<topic to highlight>]`.
- **The app's one-time grade question** goes to 🏠 Today afterwards (the page doesn't keep the route it replaced),
  and has no ‹ Back (there is nothing to go back to).
- **Persian separators**: next to a digit, «·» looks like the Persian zero «۰» in Vazirmatn ("ریاضی ۱ · ۷ فصل" read
  as "۷۰۱"), so the Persian texts use «،» or «:» there ("ریاضی ۱، ۷ فصل", «فصل ۵: تابع», «دهم، حسابان ۲، فصل ۴»).
- **The grade strip in English** uses short names (7th … 12th, University) and scrolls the selected grade into
  view.
- **Search** is its own screen: the room's field opens it, with the field, the count, the hits and "Didn't find it?
  Ask the tutor" (the search text waits in the tutor's field, not sent).
- **The toolbox's "About <topic>"** keeps the five practice topics' names (`GET /api/me/tools`): the toolbox only
  offers a topic on a lesson, a question or a topic page, which are always practice topics.
- **The old `/math_newchat`** clears every topic of the map (`curriculum.MEMORY_TOPICS`).
- **Sizes**: the first screen 44,856 bytes of 46,080 (+170 for the grade question's routing); `sections/book.js` and
  `.css` 20 KB of 30; `math.js` and `.css` 20 KB (the old room moved out); the search index 28 KB in Persian, 7 KB
  gzipped (budget 40 KB).
- **Tests**: 481 (34 new in `tests/test_topics_by_grade.py`, including one that checks the draft document and the
  map match), and 25 PostgreSQL tests (4 new: migration 4 on a version-3 database, grade storage, the last five,
  topic notices). Headless Chrome at 390 px, light and dark, Persian and English: the room, a chapter, a topic,
  search, the grade question and the tutor on a topic without practice; no horizontal scroll, no console errors.

### What the student sees in the app

- **T1, the 📐 Math room** (`#courses/math`, replacing step 3's room):
  - The navy header: 📐 Math, the 🧰 button, and the grade strip (هفتم … دوازدهم, دانشگاه). The student's own grade
    is selected when the room opens and carries a small dot; tapping another grade shows that grade's book without
    changing the saved grade (`#courses/math/book/<book>`).
  - For 11th and 12th, the stream switch under the strip (T4): «ریاضی و فیزیک · حسابان ۲» / «تجربی · ریاضی ۳».
    It browses too; the saved stream is the one selected when the room opens. For university, a book switch in
    the same place: «عمومی ۱»، «عمومی ۲»، «معادلات دیفرانسیل»، «ریاضیات مهندسی».
  - "This grade's book: ریاضی ۱ · ۷ فصل" and "Your mastery 18%" (the average over the book's topics that have
    practice, not started = 0; hidden when the book has none yet).
  - The search field (T4, below).
  - «فصل‌ها»: the chapters in the book's order, each with its number, name, "4 topics · 1 with practice" (or
    "3 topics · tutor only"), and a progress ring (the average mastery of its practice topics); chapters with no
    practice yet carry «به‌زودی» instead of the ring. The chapter of ▶️ Continue's topic, when it is in this book,
    is highlighted with "You're here".
  - Following T1, the old room's tiles (📘 Learn, ✍️ Practice, 🧑‍🏫 tutor, 🧮 Solve, 📈 Plot, 🎯 Konkur Math 🔜), the
    ⭐ Suggested next card and the level chip go: chapters replace the Learn and Practice lists, the tools are in
    🧰, ▶️ Continue stays on Today, Konkur has its tab. Old links (`#courses/math/level`, `/learn`, `/practice`)
    open the room.
- **T2, a chapter** (`#courses/math/chapter/<chapter>`): the place ("Math · Grade 10 · ریاضی ۱ › Chapter 4"), the
  name, "3 topics · 1 with practice" and the ring; then the topics in order:
  - with practice: the number, name, mastery (percent and bar), and «درس» (the lesson, `#courses/math/learn/<topic>`),
    «تمرین» (the main one, `#courses/math/practice/<topic>`), «از معلم بپرس»; the name opens T3;
  - without practice: «تمرین به‌زودی», «از معلم بپرس» (the main one) and «خبرم کن» (then "✅ I'll tell you");
    the name opens the tutor;
  - the note "The AI tutor already explains every topic; practice questions are being added", and the next chapter
    at the bottom (the last chapter has none).
- **T3, a topic with practice** (`#courses/math/topic/<topic>[/<chapter>]`): the place ("ریاضی ۱ › Chapter 4 ·
  Topic 1"), the name, mastery (bar and percent), the last five answers as dots (right on the first try, right on
  the second try or after a hint, missed); ✍️ Practice ("Next question: Medium · two tries, with the solution",
  from the topic's mastery), 📘 the lesson, 🧑‍🏫 Ask the tutor about this topic; "In this lesson" (three short
  points and the key formula: `lesson()` gains `covers`, new `lesson.<topic>.covers…` texts in both languages for
  the five topics, in the Persian list at test time), and "After this": the next topic in the chapter (or the
  next chapter's first). No time estimate (the canvas's "5 minutes": we don't know it).
- **T4, search** (`#courses/math/search`, so Telegram's back closes it): typing in the room's field searches every
  grade. "4 topics found", then each hit with its place ("دوازدهم · حسابان ۲ · فصل ۴") and «با تمرین» or «فقط
  معلم». A topic in several books is listed once per place. A topic with practice opens its T3; one without opens
  its chapter with that topic highlighted (its tutor and «خبرم کن» are there); a chapter hit opens the chapter. At
  the bottom: "Didn't find it? Ask the tutor", which opens the tutor with the search text in the question field
  (not sent).
- **The tutor** (step 4's screen) now takes any topic of the map: "Math · Grade 11 › حدهای یک‌طرفه", the topic's own
  conversation, the same chips and daily limit.
- **👤 Profile → 🎓 Grade** and **the welcome's second step** offer the grade choices (below) instead of the four
  levels.
- **Existing students**: a set-up student without a grade gets one screen, "Which grade are you in exactly?", the
  next time the app opens (before Today, like the welcome), then the screen they were opening.

### What changes in the chat for everyone (tested on the test bot first)

1. **Setup step 2 and ⚙️ Settings → 🎓** offer the grade choices instead of the four levels (`btn.level` becomes
   «🎓 پایه» / "🎓 Grade"). Buttons in old messages that carry a level (`su:v:high_school`, `set:lvl:…`,
   `math_level:…`) still work: they save the level, and the grade question comes later (point 2).
2. **Set-up students without a grade**, in private chats, get the grade question once, in place of the screen they
   asked for, when they send /start, press 🏠 Menu or open 📐 Math: "🎓 One quick question: which grade are you in
   exactly? Lessons now follow your textbook." Their answer saves the grade and opens that screen. Typed answers,
   practice and every other button are never interrupted. Answering in the app counts too. Groups never ask.
3. **📐 Math's ⭐ Suggested next, 📘 Learn's and ✍️ Practice's topic lists, and ▶️ Continue's "Start"** use the
   practice topics of the student's grade, in the book's order, instead of the level's (e.g. a 12th grader gets
   مشتق, where "Grade 12 · Konkur" gave تابع). A student without a grade yet, or in a grade with no practice topic
   yet (9th in the draft), keeps today's level lists.
4. **Each screen's first line** names the grade: "Math · Grade 10 › Quadratic equations" instead of "Math · Grades
   10–11 › …". 📊 Progress keeps its sections by level group; its suggestion uses the grade.
5. **The tutor's prompt** names the grade, the stream and the book, and for a topic its places in the books (below).
6. **Topic names** move from `topic.*` in `i18n` to the curriculum map. Two change, in the chat too (decision 8):
   «تابع» → «مقدار تابع» and «مشتق» → «قاعده‌های مشتق‌گیری».
7. Nothing visible: every practice answer (chat or app) also keeps the last five results.
8. The old English `/level` command keeps the four groups; it clears a saved grade outside the new group, so that
   student is asked again.

### Data

**Grade and stream.** Two new columns in `darsai_student`: `grade` (`g7` … `g12`, `uni`; NULL until answered) and
`stream` (`math`, `exp`; only for `g11` and `g12`). They follow the student into every chat, like the language.
The choices the student sees (and the API's values) are nine: `g7`, `g8`, `g9`, `g10`, `g11-math`, `g11-exp`,
`g12-math`, `g12-exp`, `uni`.

**University's book: no saved preference.** A student often takes two of the four courses in the same term
(differential equations and engineering math), so one saved book would be wrong half the time, and it would be a
second question. The room opens on the book of ▶️ Continue's topic when that is a university book, else on ریاضی
عمومی ۱; the page remembers the book last opened while the app stays open. Everything else uses all four books in
study order: the practice topics of the grade (today only `calculus`), search, and the tutor's prompt (the topic's
own book).

**How it relates to today's level.** The level stays, derived from the grade, so everything that reads it keeps
working:

| | Before | After step 5 |
|---|---|---|
| Saved | `level` (4 groups) | `grade` + `stream`; saving a grade also writes its level: 7th–9th → `middle_school`, 10th–11th → `high_school`, 12th → `pre_college`, university → `university` |
| Difficulty | from each topic's mastery | unchanged: the grade picks which topics are suggested, never how hard |
| Mastery | `(user_id, level, topic)` | unchanged: `level` is the topic's home level (`TOPIC_LEVEL`, the generator's), not the student's grade, so a topic shown in three books has one mastery row |
| Setup, Settings, Profile, the welcome | the four levels | the nine grade choices |
| ▶️ Continue | unfinished question → last practised topic → the level's weakest topic | the same, with the grade's weakest practice topic last (the level's when the grade has none) |
| The tutor's prompt | "Student level: High School" | "Student: grade 11, Math-Physics stream (Iranian school curriculum)" (the level line while there is no grade) |
| Old commands (`/level`, `/practice <level>`) | levels | unchanged |

**Asking existing students once.** No backfill: the four groups can't tell 7th from 9th, and even university is
asked once, so there is one rule, "no grade yet". `/api/me` gains `grade_needed` (set up, no grade); the app shows
its one-screen question; the chat asks at /start, 🏠 Menu and 📐 Math (above). The first answer, in either place,
ends it for both.

**The last five answers.** A new column on `darsai_mastery`, `recent` (up to five letters, oldest first: `f` right
on the first try, `s` right on the second try or after a hint, `m` missed), updated in the same `UPDATE` as the
mastery by `record_answer` (`recent = RIGHT(recent || %s, 5)`). Students' earlier answers aren't known, so the dots
start with their next answer.

**«خبرم کن» per topic.** A new table, because a course notice and a topic notice are different things (the course
one has `/stats` and the coming-soon course list behind it):

```sql
CREATE TABLE IF NOT EXISTS darsai_topic_notify (
    user_id BIGINT NOT NULL,
    course TEXT NOT NULL,          -- 'math' (other courses' topics later)
    topic TEXT NOT NULL,           -- a topic id from the curriculum map
    language TEXT NOT NULL,        -- for the announcement, in the student's language
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, course, topic)
);
```

In `modules/notify.py`: `add_topic_notice` (only for a topic without practice; twice is once), `topic_notices`
(the student's, for the chapter screens), and `topic_notice_summary` for `/stats`. Like the course notice, it can't
be undone, and 🗑 Delete my data removes it (it has `user_id`, so `delete_student` finds it; the in-memory store goes
into `privacy._MEMORY_STORES`). Sending the announcement when a topic gets practice is a later step.

**Migration 4** ("Topics by grade: grade and stream, the last five answers, topic notices"): `ALTER TABLE
darsai_student ADD COLUMN IF NOT EXISTS grade TEXT`, the same for `stream`, `ALTER TABLE darsai_mastery ADD COLUMN IF
NOT EXISTS recent TEXT NOT NULL DEFAULT ''` (PostgreSQL 11+ adds a column with a constant default without rewriting
the table), and the new table. Additive only, so a rollback to the previous deploy still runs (with the "schema
newer than this code" warning).

### The curriculum map (`modules/math/curriculum.py`, no Telegram)

- **Grades** (ids, Persian and English names, their level), **streams**, **books** (id, grade, stream or none,
  names), **chapters** (id `<book>_<n>`, names, topics in order) and **topics** (id, names). All names in both
  languages live here, like course names in `modules/courses.py` (the one other exception to "all text in i18n"); a
  test checks every name has both. The five practice topics' names move here from `topic.*`.
- **Stable topic ids**: lowercase English, `[a-z][a-z0-9_]*`, at most 24 characters, never `general` or `math`.
  They are used in routes, mastery and the tutor's memory, so once live an id never changes (a wrong name is fixed,
  the id stays). The longest one must fit a chat callback (`d1:<owner>:c:math:prac:n:<topic>` within 64 bytes, a
  test checks) and the tutor memory's 40 characters. Book and chapter ids appear only in the app's routes.
- **A topic in several books** is one id listed in several chapters (e.g. `quadratics` in ریاضی ۱, حسابان ۱ and
  ریاضی ۲; most 12th-grade topics in both حسابان ۲ and ریاضی ۳). One mastery row, one tutor conversation, one
  «خبرم کن», one search entry per place. Topics with the same name but different depth in different grades (e.g. the
  probability lessons of 7th, 8th and 10th) are separate ids.
- **The five practice topics** keep their ids (`linear_equations`, `algebra`, `quadratics`, `precalculus`,
  `calculus`) and are placed in the draft: معادله‌ی درجه اول in 7th ch. 3 and 8th ch. 4; معادله‌ی پرانتزدار in 8th
  ch. 4; معادله‌ی درجه دوم in ریاضی ۱ ch. 4, حسابان ۱ ch. 1 and ریاضی ۲ ch. 1; مقدار تابع (precalculus) in ریاضی ۱
  ch. 5; قاعده‌های مشتق‌گیری (calculus) in حسابان ۲ ch. 4, ریاضی ۳ ch. 4 and ریاضی عمومی ۱ ch. 2.
- **Practice** is still `TOPIC_MODULES` in `topics.py`: a topic has practice when it has a generator (and its
  `lesson()`), so adding practice later is a generator plus its line there; the map doesn't change.
  `MATH_MEMORY_TOPICS` (the old `/math_newchat`) becomes every topic of the map.
- **Functions**: `book_for(grade, stream)`, `chapter(id)`, `places(topic)`, `practice_topics(grade, stream)` (in
  the book's order, without repeats), `grade_label` / `book_label`, `search_index(lang)`, `fold(text)`.
- **Checked at import and by tests**: ids unique and well-formed; every chapter has a topic; every topic is in at
  least one chapter; every practice topic is placed; every grade (and stream for 11th and 12th) has a book.
- One book per grade and stream, and four for university (decision 2); `books_for(grade, stream)` gives them in
  study order.

### The tutor for any topic

- **Memory topic**: the topic id, so each topic has its own conversation, as practice topics already do. The app's
  🧹 clears every topic; Delete my data removes all of it.
- **Prompt** (`math_tutor_prompt`, the chat and the app): the grade line, and for a topic of the map, its names and
  places, e.g.:

  ```
  Student: grade 11, Math-Physics stream (Iranian school curriculum).
  Topic: One-sided limits (حدهای یک‌طرفه), in Hesaban 1 (حسابان ۱), chapter 5 "Limits and continuity".
  ```

  plus one rule: "Teach this topic the way the student's textbook does at this grade, and don't rely on what the
  student hasn't learnt yet." A topic in several books lists each place, and the student's own grade comes first.
- **The same daily limit, refund and capacity rules**: it goes through `ask_ai_with_memory` like every question
  (step 4's routes, now validating the topic against the map instead of the five).
- The toolbox's "About <topic>" takes the topic's name from the screen that opened it, so `GET /api/me/tools` stops
  sending every topic's name (268 in the draft).

### Search

- **Loading**: `GET /api/me/math/search` gives the whole index in the student's language once, the first time the
  search field gets focus (not with the room): every chapter and every topic place, with its name, place, book and
  whether it has practice, and the folding table. The page keeps it while the app is open; an ETag (the map's hash
  and the language) answers 304 after that. Search then runs in the page as the student types, with no request per
  letter (slow connections, the read budget).
- **Spelling differences** are folded the same way on both sides. The rules live once, in `curriculum.fold`; the
  server sends the page its table, and the page applies it to the names and the query:
  - Arabic ي ى ئ → ی, ك → ک, ة ۀ → ه, أ إ آ ٱ → ا, ؤ → و;
  - the half-space (ZWNJ), other invisible marks, «ٔ» (hamza above), tatweel and the short vowels are dropped or made
    a space; punctuation («،» «؛» «.» «-» quotes, brackets) becomes a space;
  - Persian and Arabic-Indic digits → 0–9; English letters lower case.
  
  A hit needs every word of the query (two letters or more) somewhere in the name with spaces removed, so «مشتق»,
  «مشتق‌ها», «مشتق ها» and «مشتقها» all find مشتق; «معادله درجه دوم», «معادلهٔ درجه دوم» and «معادله‌ی درجه ۲» all
  find معادله‌ی درجه دوم; «ريشه» with an Arabic ي finds ریشه.
- **Order**: the student's own grade and stream first, then the book order (7th → university); at most 30 hits.
- **Size budget** (a test builds the index from the map in both languages): at most 40 KB uncompressed per
  language. The draft map with the four university books (84 chapters, 299 topic places) comes to about 26 KB in
  Persian in a compact form (each place as a short list, chapters in their own table), 5 KB gzipped.

### Server

- `modules/app_math.py` builds the new screens as finished text in the student's language (like today), from the
  map, `get_mastery`, the active question (for "You're here") and `topic_notices`.
- Routes, all under `/api/me/`:

  | Route | Budget | What |
  |---|---|---|
  | `GET /api/me/math?book=` | read | T1 for a book (default: the student's grade and stream) |
  | `GET /api/me/math/chapter/<chapter>` | read | T2 |
  | `GET /api/me/math/topic/<topic>?chapter=` | read | T3 (topics with practice; the chapter gives the place and "After this") |
  | `GET /api/me/math/search` | read | the search index (ETag) |
  | `POST /api/me/math/notify` `{topic}` | write | «خبرم کن» for a topic without practice (400 otherwise); answers with the chapter |
  | `POST /api/me/settings` `{name: "grade", value}` | write | the nine choices (Profile, the welcome, the one-time question); `"level"` stays accepted for a page still open from before the deploy |

  Step 3's lesson and practice routes and step 4's tutor routes stay (the tutor's now take any topic of the map).
- `/api/me` gains `grade_needed`, the grade choices for Profile and the welcome, and the grade label for Today's
  ▶️ Continue line.

### Page code and size

- A new section, `webapp/sections/book.js` and `.css` (T1 to T4 and the one-time question), loaded the first time
  📐 Math opens. `math.js` keeps the lessons, practice and the keypad (23 KB of 30 today, so the new screens don't
  fit there). `book.js` and its styles stay within the 30 KB budget. The first screen stays as it is (44 KB of 45):
  only the routing of `grade_needed` goes into `app.js`, a few lines.
- The welcome's grade step and the one-time question share one list (`sections/welcome.js`).
- As before: no `innerHTML` in the section scripts, our icons, skeletons while a screen loads, Persian digits.

### Personal data and the policy

- `docs/data-inventory.md`: `darsai_student` gains grade and stream; `darsai_mastery` gains the last five results;
  a new row for `darsai_topic_notify`.
- The policy (`privacy.stored`, both languages): "Your language, level and settings" → "Your language, grade and
  settings"; "the courses you tapped 🔔 Notify me for" → "the courses and topics you tapped 🔔 Notify me for". The
  last five results are part of "your practice results and progress", already listed.

### /stats

Two lines for choosing which practice to build next (admins left out, as everywhere): students per grade and
stream (and "not answered yet"), and the ten topics with the most «خبرم کن».

### Tests

- The map: everything checked at import; the five practice topics placed; every grade and stream has a book; the
  callback and memory lengths; a topic in two books has one mastery row and one tutor memory (a practice answer from
  either place moves the same percent).
- Grade storage, in memory and PostgreSQL: saving a grade writes the level; `/level` clears a grade outside the
  group; migration 4 on a database at version 3 with rows in it; `record_answer` keeps the last five in order (and
  never more); topic notices (twice is once, refused for a practice topic, deleted by Delete my data, `/stats`
  without admins); the new `/stats` queries. Every new SQL statement gets its PostgreSQL test.
- The chat: setup and Settings with the nine choices; old level buttons; the one-time question at /start, 🏠 Menu
  and 📐 Math (asked until answered, then never; the requested screen opens after it; not in groups; not on typed
  answers); lists, ⭐ Suggested next and ▶️ Continue by grade, with the level fallback; the first lines; the tutor
  prompt's grade and topic lines.
- The app: T1 to T4 payloads in both languages (counts, rings, «به‌زودی», "You're here", next chapter and topic, the
  last five), browsing doesn't change the saved grade, «خبرم کن», `grade_needed`, the tutor with a topic without
  practice (prompt, memory topic, the daily limit charged and refunded on failure).
- Search: every folding rule above with examples in both directions; the order; the 30-hit cap; the index budget.
- The size budgets, `book.js` in ES5, no `innerHTML`.
- No load test: nothing every update runs through changes (home and 📐 Math read the same student row they read
  today).

### Testing order

1. The test bot (`run_local.py`), for the chat: a new student's setup with each kind of grade (with and without a
   stream); an existing student's one-time question from /start, 🏠 Menu and 📐 Math; ⚙️ Settings → 🎓; the topic
   lists, ⭐ Suggested next and ▶️ Continue for a 10th and a 12th grader; a tutor question.
2. After the owner's corrections to the topic lists and the PR to `main`: the live bot, testers only: the one-time
   question in the app, T1 with every grade and both streams, chapters, a topic, search (including Arabic ي and ك
   and the half-space), the tutor on a topic without practice, «خبرم کن», on iPhone and Android.
3. With the test: every new Persian text in one list.

### The owner's decisions (2 December 2026: "Yes, all of them")

1. **The chapter and topic lists** in `docs/math-curriculum-draft.md` (also published as a page for the phone): the
   owner corrects names, order, missing or extra topics, and where the five practice topics sit. Nothing goes live
   before this.
2. **Books**: the four university books are in step 5 (ریاضی عمومی ۱، ریاضی عمومی ۲، معادلات دیفرانسیل، ریاضیات
   مهندسی). Later: the math stream's هندسه ۱، ۲ و ۳، آمار و احتمال (11th) and ریاضیات گسسته (12th), and the
   humanities stream's ریاضی و آمار. The map allows several books per grade, so adding one later is data only (and if
   هندسه ۱ comes, 10th grade gets the stream question too). A humanities student picks the closest grade meanwhile.
3. **The grade question** is one list of nine: هفتم، هشتم، نهم / دهم / یازدهم ریاضی، یازدهم تجربی / دوازدهم ریاضی،
   دوازدهم تجربی / دانشگاه.
4. **The chat asks existing students** at /start, 🏠 Menu and 📐 Math until they answer (and the app on its next open).
5. **The chat's topic lists follow the grade**, with today's level lists as the fallback.
6. **The grade strip browses** without changing the saved grade; the saved grade changes in 👤 Profile and ⚙️ Settings.
7. **The old room's tiles, ⭐ Suggested next and the level chip go**, as T1 shows ("You're here" marks the chapter,
   the tools are in 🧰, Konkur has its tab).
8. **Two topic names in the book's words**, in the chat too: precalculus «تابع» → «مقدار تابع» ("Function values"),
   calculus «مشتق» → «قاعده‌های مشتق‌گیری» ("Rules of differentiation").
9. **Persian words**: a topic is «درس» as in the books ("۴ درس · ۱ با تمرین"); the lesson button is «درسنامه»; «فقط
   معلم» and «تمرین به‌زودی»; the short stream labels «یازدهم ریاضی» / «یازدهم تجربی» on buttons.
10. **«خبرم کن» stays once tapped** (Delete my data removes it), and `/stats` gets the two new lines.

## Step 6: math content for every level (approved; batch 0 built)

The owner's goal (2 December 2026): lessons and practice for every topic in the curriculum map, so that no topic stays
"tutor only". Today 5 of the 268 topics have practice; 263 don't. The Eduorium design is parked; nothing here builds
for it. One branch per batch from `develop`; each batch stops for the review session's review, the owner's review page
and the owner's test on the live bot (now the normal test, see the Eduorium note), and is pushed only on the owner's
word.

### The owner's decisions (2 December 2026: "Yes, all four")

1. **Order**: 12th → 10th → 11th → 9th → 8th → 7th → university.
2. **Multiple choice** for conceptual topics (definitions, geometric reasoning, reading charts); generators with easy,
   medium and hard wherever the math is computational.
3. **One grade per release**, each with a review page for the owner.
4. **The Konkur mock tests** (now step 7) come after the 10th to 12th batches.

### Content rules

- **No AI-written questions at run time.** Generators are code; multiple-choice banks are written offline during the
  build, checked by the harness (below) and reviewed by the owner on the batch's review page. The tutor stays the only
  AI in practice.
- **Generators work backwards** where they can: pick the answer, build the question from it, so the answer and every
  step are known exactly (today's generators already do this). The harness then checks the answer a second, independent
  way.
- **Every topic gets**: a lesson (a short intro, one or more worked examples, the three "In this lesson" points and the
  key formula), practice at the difficulties that make sense for it, a step-by-step solution for every question and
  💡 hints (the steps' instructions without their formulas, as today).
- **Step texts follow today's rules**: a step is `[key, params, formula]`; params are positive integers (`number_step`
  for signs); the last step's formula shows the answer; formulas on their own line; no «·» next to a digit in Persian.
- **Mastery, difficulty, tries and hints work as today** for every new question type (`practice_flow` stays the one
  copy of the rules), except multiple choice's tries (open decision 1).
- **Enough questions, and no repeats** (the owner's rule, 2 December 2026): every topic has at least 200 different
  questions per difficulty from a generator, or 30 from a multiple-choice bank, and a new question is never one of the
  last 20 the student saw in that topic. How: "Enough questions and no repeats", below.
- **What easy, medium and hard mean** (the owner's decision, 2 December 2026: "Yes, Konkur level"). Grades 10 to 12:
  easy is like the book's worked examples; medium is like the book's exercises and the final school exam
  (امتحان نهایی); hard is **Konkur level**: several steps and ideas combined, and in multiple choice, distractors built
  from the usual traps. Grades 7 to 9: hard stays school level (the book's harder exercises). A topic that is in grade
  10, 11 or 12 and also elsewhere follows the 10–12 rule (`calculus` is in 12th and at university; `quadratics` in
  10th and 11th). University's levels are set with its batch. It applies from batch 1 on, and the owner judges it on
  each batch's review page, which shows three hard samples per topic (one of each other difficulty). Because mastery
  above 85% needs hard questions (`MASTERY_CEILING`), a full bar in grades 10 to 12 now means Konkur level.

### Batch 0: what every later batch needs (no new topics)

**1. Question types.** Today an answer is a number or an expression in x, or several of them ("x = 2 or x = 3"),
compared by value (`answers_match`). A question gains a `kind`, with one checker each on the server
(`modules/math/answers.py`); the page and the chat never decide right or wrong. Every checker reads Persian and
Arabic-Indic digits, Persian and English words, and ASCII stand-ins for symbols a phone keyboard lacks:

| Kind | Example answers it accepts | Compared as |
|---|---|---|
| `value` (today's) | `5`, `-2, 3`, `12x - 1`, now also `π/6`, `2√3`, `∞`, `-∞` (`inf`, «بی‌نهایت»), «ندارد» / "none" (a limit that doesn't exist) | values at sample points (as today), ±∞ and "none" as their own values |
| `choice` | one of four options (a button) | the option's index |
| `interval` | `(-∞, 2] ∪ (3, +∞)`, `x ≤ 2 or x > 3`, `x < -1`, `-1 < x ≤ 4`, `R` / «همه‌ی اعداد», `∅` / «تهی» (`U` for ∪, `<=` for ≤, `inf` for ∞) | a union of intervals with their ends, after merging; ends by value |
| `set` | `{1, 2, 3}`, `{a, b}`, `∅` | members in any order, numbers by value |
| `point` | `(2, -3)`, `(1, 0, 4)` (also a vector's components) | each coordinate by value, in order |
| `angle` | `30°`, `π/6`, `5π/4`; several: `π/6, 5π/6` | radians by value; `°` converts; a bare number is in the question's unit |

The stored question gains `kind`, and for `choice` its `options` (four finished texts, each with the mistake it comes
from) and the right index. The options are shuffled once, when the question is made, and stored in that order, so the
chat, the app and a reload show the same order and the same letters (an option picked in the chat is the app's option
with that letter). As today, the page gets the question without its answer: a `choice` question goes out without a
"right" flag; the answer and the "why" of each wrong option come with the result.

**2. What the student sees for the new types.**
- **App**: a `choice` question shows four large option buttons (each formula in its own left-to-right box); tapping
  one checks it (no Check button). The other kinds use the math field, with a keypad per kind that the server names
  (`keys`): `interval` adds ( ) [ ] ∪ ∞ ≤ ≥ < >; `set` adds { } ∅; `point` adds ( ) and the comma; `angle` adds π
  and °. Under the field, one line shows how to write the answer, with an example.
- **Chat**: a `choice` question lists its options as «الف) … ب) … ج) … د)» / "A) … B) … C) … D)", each formula on its
  own line, with four inline buttons (`c:math:prac:o:<question id>:<option>`, the question's owner only, mirrored in
  Persian like every keyboard). The other kinds are typed, as today; the question shows how to write the answer with a
  copyable example (like today's "two answers, separate them with a comma"), and text that can't be read uses no try
  and gets the example again (today's rule).

**3. Figures.** Questions and lessons that need a picture (a graph, a triangle with its angles, a circle, a bar chart,
a solid) carry a figure description (`modules/math/figures.py`): the server turns it into plain shapes (polylines,
segments, circles and arcs, filled regions, points and short labels) in a coordinate box. The app draws them as an SVG
(like Plot today: the page never evaluates anything); the chat gets a PNG drawn by Pillow from the same shapes, sent
before the question's text (both messages count for replies in groups). Labels inside a figure are Latin letters,
digits and symbols only (A, B, x, 30°): Pillow can't shape Persian, and Persian words stay in the text. The figure
drawer is its own small section script (`sections/figures.js`), loaded only when a figure first appears, so
`math.js` stays inside its budget.

**4. Lessons.** The lesson format grows without breaking today's five: `intro` blocks may carry a figure, and
`examples` (a list) joins `example` (one). Lesson and bank texts live in a content file per topic, both languages side
by side (`modules/math/content/<book>/<topic>.py`), instead of `i18n`: about 2,000 new texts would make `en.py` and
`fa.py` unreadable, and a topic's text belongs with its generator. The generic step texts (`step.*`: "Subtract 5 from
both sides") stay in `i18n` and are reused. The conditions (the review session's):
- the same Persian rules apply inside them (formulas on their own lines with the left-to-right mark, positive step
  params, `\u200e` before a /command, no «·» next to a digit), and the `i18n` tests (both languages, the same
  `{placeholders}`, the /command check) run over them too;
- each topic's content loads the first time it is used and stays cached (`importlib`), so the 268 modules aren't
  imported at startup; the import time and memory are measured once and written in the "as built" notes;
- CLAUDE.md names this exception next to the two existing ones (course names, the curriculum map).

**5. The content-quality harness** (`tests/test_content.py`, run in CI with the rest):
- every generator sampled 200 times per difficulty with fixed seeds (so a failure can be repeated);
- every answer checked a second, independent way: put back into the equation, a numeric derivative, the limit
  approached numerically, a probability by counting every case, an interval by testing points on both sides of each
  end;
- no degenerate questions: no division by zero, no huge or 20-digit numbers, no "+ -" or "−0" in a formula, no
  question equal to its own answer, no two of the four options with the same value, exactly one right option;
- every step and lesson key in both languages, params positive integers, the last step's formula showing the answer,
  the whole question surviving a JSON round trip; a generator takes under 5 ms.

**6. The review page per batch.** Made by a script from the code, so it shows exactly what students will see, and
published like the topic list: every new Persian text of the batch; each lesson; and one sample question per topic
and difficulty with its solution and its figure. The review session reads the batch's Persian first and flags what
reads oddly, so the owner's pass is faster. The owner corrects the page in any form; corrections go into the content
files before the push.

**Batch 0's size**: about 8 new or changed modules (answers, figures, the PNG drawer, the content loader, practice
flow, the chat's practice screens, `app_math`, `webapp`), `sections/figures.js` and `.css`, about 20 new texts in
each language (how to write each kind, the option letters), about 80 tests. No topic changes; the five topics keep
working as today. A review page with one demonstration question per new type.

**Batch 0 as built** (2 December 2026, commit 957c819 on `app-6-content`, pushed):
- **Option labels**: A–D in English and ۱–۴ in Persian, as on Konkur papers, instead of «الف … د». The chat's picture
  of four graphs can only draw Latin letters and digits (it shows 1–4 for Persian students).
- **The admins' demonstrations** (`modules/math/demo.py`): one question per kind (multiple choice with formulas and
  with graphs, interval, set, point, angle, ±∞ and «ندارد», a figure) and a lesson with a figure and two examples. In
  the chat `/demo` (admins only); in the app a row of them at the bottom of the Math room (admins only). They are in no
  list, no progress and no ▶️ Continue. This is how the owner tries each kind live before batch 1.
- **The chat's figure pictures** use DejaVu or Arial when the server has them, else Pillow's own font at the right size
  (plot.py's fallback is a 10-pixel bitmap font); graphs get their axis numbers in the chat too.
- **Content files**: the first one used costs 3 ms and about 10 KB; later uses are cached (3 µs); starting the bot
  imports none (a test checks).
- **Sizes**: `math.js` and `.css` 23 KB of 30, `figures.js` and `.css` 4 KB; the first screen +16 bytes (`app.load`).
- **Tests**: 514 (33 new: `tests/test_answers.py`, `tests/test_question_kinds.py`, and the harness
  `tests/test_content.py`, which checks 7,800 generated questions in about 9 s). No SQL changed.
- **Review page**: https://claude.ai/artifact/HfCa7hxRNzwiey5CjspHov (37 new texts, every demonstration and the demo
  lesson), made by `scripts/review_page.py`.

### Step 6b: the broadcast sender (its own small step, right after batch 0, before batch 1 is pushed)

Telling the students who tapped «خبرم کن» that a topic now has practice is Phase 1 step 10's broadcast sender, so it
is built to that step's rules and kept apart from batch 0 (which is large enough). It is written so the 💎 Premium
waitlist and the course notices can use it later.
- **An admin command**, `/announce` (admins only, private chat, like `/stats`): it first shows how many students would
  get a message, per topic, and sends only after a second tap.
- **At most once**: each row's `notified_at` is set before its message is sent, so a crash never sends twice (a
  message lost in a crash is not resent). `darsai_topic_notify` gains `notified_at`: migration 5, with a PostgreSQL
  test.
- **Throttled** under Telegram's limits (about 25 messages a second overall), honouring `RetryAfter`.
- **Blocked or never started** (`Forbidden`): the row is marked and the sender moves on.
- **In the background**, not inside the command's update; after a restart it resumes by itself, because the unsent
  rows are simply those without `notified_at`.
- **Reports** progress and a final count to the admin who started it; logs only counts, nothing personal.
- One message per student and topic, in the language they tapped «خبرم کن» in. Open decision 2.

**Step 6b as built** (2 December 2026, branch `app-6b-broadcast`, not committed):
- `/announce` (`modules/ui/announce.py`) lists, per topic that has practice now, how many students are waiting, how
  many messages that makes (one per student), the rows confirmed and not sent yet, and those waiting for topics
  without practice. Its button "📣 Send N messages" (`ann:go`, the admin's own) confirms. Admin texts are English,
  like `/stats`.
- **One message per student** (the owner, 2 December 2026: "Yes, add both"): batch 1 makes 21 topics ready at once,
  and a message per topic would arrive in a burst and run into Telegram's limit of about one message a second per
  chat. A student's confirmed rows are claimed together and get one result. One topic: `announce.topic_ready`; several:
  `announce.topics_ready`, a heading and the topics as a list in the books' order, with up to 3 ✍️ Practice buttons.
  The language is the one of their latest «خبرم کن». The claim picks up to 25 students, then locks their rows in key
  order (`FOR UPDATE`) and marks them. A second instance claiming at the same moment waits, finds them taken and looks
  again, so it never deadlocks, never splits a student and never sends a student twice.
- **`/announce test`** sends the admin both forms (one topic, then four), in the admin's language, with their buttons.
  No row changes, and nobody else gets anything. The owner approves the message this way before batch 1, and the real
  sending is tested with batch 1.
- **Migration 5** adds four nullable columns to `darsai_topic_notify`: `queued_at` and `queued_by` (an admin
  confirmed; the reports go to them), `notified_at` (set when the row is claimed, before sending) and
  `notify_result` (`sending`, `sent`, `blocked`, `failed`). `queued_at` is more than the plan named. Without it, a
  restart would have to send every waiting row of a topic that has practice, so deploying batch 1 would announce
  without the admin's tap; with it, only rows an admin confirmed are resumed.
- **The sender** (`modules/broadcast.py`) is general: a `Campaign` gives `claim`, `finish`, `release`, `admins` and
  `pending`, so the 💎 Premium waitlist and the course notices can use it later. It claims 25 students at a time and
  sends about 25 messages a second.
  Only `RetryAfter` is sent again (up to 3 tries, waiting as asked, at most 2 minutes). A timeout or a lost connection
  counts as failed, because the message may have arrived. A clean stop (shutdown) puts the claimed rows that were never
  tried back in the queue. A crash leaves them `sending`, and they are not resent. `start()` while it is already
  sending makes the run look for rows once more before it ends, so rows confirmed meanwhile go out in the same run.
  Progress goes to the admin once a minute, then a final count. The logs hold counts only.
- **The student's message** (both languages; the owner reviews the Persian): "🔔 Practice is ready: {topic}", or
  for several topics "🔔 Practice is ready for topics you asked about:" and the list. It has ✍️ Practice: {topic} (the
  chat's practice of that topic) and 📚 Open DarsAI when the app is open to them.
- **Personal data**: the new columns are in the row Delete my data already removes. `docs/data-inventory.md` names
  them. The policy's "the topics you tapped 🔔 Notify me for" still covers it, so its text is unchanged.
- **With it** (the owner, 2 December 2026, through the review session): "Konkur" became "Entrance exam" in English
  wherever students see it. The course name is "Entrance Exam", the level "Grade 12 · Entrance exam", the app's tab
  "Exam prep", and the 🔜 texts, the hub button and the Premium pick changed to match. The 🎯 course's draft tutor role
  is "a coach for the national university entrance exam (Konkur)". Persian keeps «کنکور», and ids such as `konkur`
  don't change.
- **Tests**: 532 in all, with 14 new in `tests/test_announce.py` and a few changed for the rename. PostgreSQL has 27,
  2 of them new: migration 5 on a version-4 database, and the queue, claim, finish and release SQL, with two claims
  at the same moment taking different students, each student whole (run 20 times: no deadlock, no split).

### Enough questions and no repeats (the owner's rule, 2 December 2026; approved: "yes all three")

The owner: every topic must always have enough easy, medium and hard questions, and a student shouldn't get the same
question again soon. Today, different questions in 30,000 draws (the owner's count):

| Topic | Easy | Medium | Hard | Under 200 |
|---|---|---|---|---|
| `linear_equations` | 312 | 1,848 | 11,734 | |
| `algebra` | 120 | 3,024 | 6,844 | easy: a(x + b) = c with a 2–5, b 1–5, x 1–6 is 120 questions in all |
| `quadratics` | 15 | 55 | 198 | all three: easy is two different roots from 1–6 (15 pairs), medium roots from −5 to 5 (55 pairs) |
| `precalculus` | 225 | 495 | 7,398 | |
| `calculus` | 18 | 6,122 | 22,249 | easy: a·xⁿ with a 1–6 and n 2–4 is 18 questions |

The owner named quadratics easy and medium and calculus easy; algebra easy (120) and quadratics hard (198) are under
the minimum too, so batch 1 changes them as well (part 4), or the new test would fail on the day it lands.
`quadratics` (10th and 11th) and `calculus` (12th) also come under the Konkur-level rule for hard (above), so their
hard questions change in batch 1 rather than being widened at school level and changed again later.

**1. What "different" means: a question's fingerprint.** `practice_flow.fingerprint(question)` is the first 8 hex
characters of a SHA-256 over what the student sees: the prompt and its params, the formula lines, the figure, and the
options as a set (their order is the shuffle's, not the question's). Not the answer or the steps, which follow from
the question. It is taken from the generator's output and stored in the question as `fp`. The count test, the review
page and the no-repeats rule all use this one definition.

**2. The minimum, checked by a test** (`tests/test_content.py`, in CI with the rest):
- every topic of `TOPIC_MODULES` (not the admins' demonstrations) at every difficulty: each topic answers all three,
  because mastery and 🔽 Easier / 🔼 Harder can ask for any of them;
- it draws with fixed seeds until it has found the minimum number of different fingerprints, at most 5,000 draws, and
  a failure names the topic, the difficulty and the count reached. `CONTENT_SAMPLES` (the quick local run) doesn't
  shorten it;
- the minimum is **200 for a generator** and **30 for a multiple-choice bank**. Which topic and difficulty is a bank is
  listed in the test itself (`BANKS`), so a lowered minimum shows in the diff the review session reads. Banks are
  templated wherever they can be: one reviewed question whose numbers, solids or functions vary, so the owner reviews
  one text instead of many. A bank of fixed questions needs 30 written ones per difficulty;
- the fingerprint has its own tests: the same question with its options in another order has the same fingerprint;
  another number in the formula, another prompt param or another figure gives another fingerprint;
- its running time is measured and written in batch 1's "as built" notes (a healthy generator finds 200 in a few
  hundred draws).

**3. The counts on every review page** (`scripts/review_page.py`): a table at the top with each topic of the batch
(and each changed live topic) at each difficulty: different questions in 30,000 draws (the owner's measure), the minimum,
✅ or ❌, and the forms each difficulty draws from. The script stops with an error when a count is under its minimum,
so a page with a ❌ is never published.

**4. Batch 1 changes the live topics that are under the minimum or under the Konkur rule.** Each difficulty first
picks one of its forms, each with the same chance, so every form comes up often; then its numbers.

| Topic, difficulty | Today | In batch 1 | Different questions |
|---|---|---|---|
| quadratics, easy | x² + bx + c with two different roots from 1–6 (15) | that with roots from 1–12; x² = n² and x² − n² = 0 (n 1–12); x(x − a) = 0, x² − ax = 0 and x² = ax (a ±1–12); kx² = kn² (k 2–5, n 1–9); a leading coefficient, k(x − r₁)(x − r₂) multiplied out (k 2–5, roots 1–7) | 282 |
| quadratics, medium | roots from −5 to 5, a = 1 (55) | roots from −9 to 9, not both positive (those are easy's); a leading coefficient k 2–5 with roots from −6 to 6, not both positive; x² = k for k 2–30 not a square (answers √k and −√k); (x + p)² = q² (p ±1–9, q 1–9) | 574 |
| quadratics, hard | one root a fraction: p 2–3, the whole root from −5 to 5 (198) | **Konkur level**: today's form widened (p 2–4 with q/p in lowest terms, the whole root from −6 to 6: 338 alone); the roots' sum and product used without solving (x₁² + x₂², 1/x₁ + 1/x₂, \|x₁ − x₂\|); a parameter m for a double root, or for a given root and then the other one; x⁴ − (a² + b²)x² + a²b² = 0 (four roots, through t = x²) | over 1,000 (counted when built) |
| algebra, easy | a(x + b) = c, a 2–5, b 1–5, x 1–6 (120) | a 2–6, b 1–9, x 1–9 (c at most 108) | 405 |
| calculus, easy | a·xⁿ, a 1–6, n 2–4 (18) | a·xⁿ (a ±1–9, n 2–6); a·xⁿ + c (the number's derivative is 0); a·x + b | 2,034 |
| calculus, hard | a cubic with every term (22,249) | **Konkur level** (12th's Rules of differentiation): f′(a) for a product, a quotient, (ax + b)ⁿ or √ of a polynomial (a number); multiple choice for f′(x) with the usual traps as distractors (the chain's inner derivative forgotten, the quotient rule's sign swapped, (fg)′ taken as f′g′). Today's cubic joins medium | over 1,000 (counted when built) |

(The exact counts are worked out by listing every combination; the test confirms them.) `precalculus` (10th) stays as it
is until batch 2 (10th), where its hard becomes Konkur level; `linear_equations` and `algebra` are 7th and 8th grade
topics, so their hard stays school level. With them:
- **new texts**: step texts (take the square root of both sides; x + p = q or x + p = −q; divide by the leading
  coefficient first, which is today's `step.divide`; the derivative of a number is 0; the sum and product of the roots;
  put t = x²; the product, quotient and chain rules), prompts for the new hard questions, the `mistake.*` texts for the
  calculus traps, and one more example in the quadratics lesson (x² = k), about 25 in each language. They go on
  batch 1's review page with the counts;
- **the harness** checks every new prompt a second way (`INDEPENDENT`): the roots' sum and product by solving
  numerically, a parameter by putting it back and checking the discriminant or the given root, the four roots by
  putting them back, f′(a) by a numeric derivative;
- **the value checker reads ±**: `±3`, `x = ±√7` and «±۳» count as two answers, because students write x² = 9's answer
  that way (today `±√7` can't be read: it uses no try and gets the example "2, -3" again). The keypad stays as it is;
- this changes what every live student practises in these three topics, in the chat and the app, so the owner's
  live-bot test covers easy, medium and hard in each of them. Questions already stored keep working (they carry their
  answer and steps).

**5. No repeats.** A new question is never one of the last 20 the student saw in that topic (any difficulty, the chat
and the app together).
- **Stored with the mastery**: `darsai_mastery.seen`, `TEXT NOT NULL DEFAULT ''`, the fingerprints of the last 20
  questions shown in the topic, 8 characters each, newest last, at most 160 characters: kept the way `recent` keeps the
  last five results. **Migration 6** (step 6b's `notified_at` is 5), additive only: code from before ignores the
  column, a constant default doesn't rewrite the table, and the 5-second lock timeout applies as always.
- **When a question is shown** (`practice_flow.start`, which the chat and the app both call for every new question,
  🔽 Easier, 🔼 Harder and ⏭ Skip included): in the same transaction that saves the active question, one more
  statement adds the fingerprint, `seen = RIGHT(seen || fp, 160)`, unless it is already the newest. It changes nothing
  else: not `updated_at` (so ▶️ Continue's "topic practised last" and every list stay as they are), not the counts,
  not `recent`, and it never creates a mastery row (a topic still appears in progress only once a question in it is
  answered). It is one SQL step, so a question made in the chat and one made in the app at the same moment are both
  kept; a list read earlier is never written back.
- **When a question ends** (`record_answer`, in the UPDATE it already runs): the fingerprint is added unless it is
  already the newest. This covers the first question in a topic, which had no row to note it in when it was shown.
  Questions skipped before the first answer in a new topic aren't remembered; that is accepted.
- **Making a question** (`make_question`): one read of the topic's row (its mastery and `seen`), in every mode. Today
  only the automatic mode reads, and it reads every topic's row; the new read is one row. Then up to
  `NEW_QUESTION_TRIES` (10) draws, and the first one not in `seen` is used. If all 10 were seen (a small bank, or a
  student far into a 30-question bank), the one seen longest ago among them is used, quietly: no message and no error,
  the student simply gets a question. A generator takes under 5 ms (the harness checks), so 10 draws stay under 50 ms
  at worst, in the thread the question is already made in.
- The admins' demonstrations aren't remembered (they have no mastery row and repeat by design). A question stored
  before this change (without `fp`) works as before.
- **Without a database** the `MASTERY_FALLBACK` entry gains `seen`, changed the same way: never creating an entry, never
  moving it to the front (that order is "most recently practised").
- **Personal data**: `seen` is in `darsai_mastery`, which has `user_id`, so 🗑 Delete my data already removes it, and
  `MASTERY_FALLBACK` is already in `privacy._MEMORY_STORES`. It holds fingerprints only, not the questions or the
  answers. `docs/data-inventory.md` adds it to the `darsai_mastery` line, and the policy's practice line becomes (the
  owner reviews the Persian): "• Your practice results and progress, and which questions you saw lately, so they don't
  repeat" / «• نتیجه‌ی تمرین‌ها و پیشرفتت، و اینکه کدوم سؤال‌ها رو اخیراً دیدی، تا تکراری نشن».
- **Size**: at most 160 bytes per student and topic, about 30 MB at the goal of 20,000 students with 10 topics each.
- **Speed**: one more statement per new question, inside a transaction that already runs, and in the pinned modes one
  small read (the topic's one row, never more). It touches every practice question, so the load test runs again (in
  memory and with `--database-url`) and `docs/load-test.md` gets the comparison: database calls per new question
  before and after step 6c, and CPU per update.
- **Tests**. In memory: a simulated student taking 100 questions in a row in each live topic at each difficulty never
  gets one of their last 20 (fixed seeds); Skip, Easier and Harder count as seen; the chat and the app share one list;
  a test generator with only 3 possible questions still gives a question every time, after at most 10 draws (the
  quiet fallback, the one seen longest ago); the list keeps 20; showing a question doesn't change ▶️ Continue's topic
  or the progress screen and creates no mastery entry; Delete my data clears it. In PostgreSQL
  (`tests/test_postgres.py`): migration 6 on a table that has rows (they get ''); the shown-question statement keeps the
  newest 20, leaves `updated_at`, the counts and `recent` alone, creates no row and doesn't add the newest fingerprint
  twice; `record_answer` adds it without doubling; two additions at the same moment from two connections both stay.

**6. Order.** Step 6b (the broadcast sender, migration 5) → **step 6c: no repeats** (part 5 on its own small branch,
migration 6, the owner's live-bot test on today's five topics) → **batch 1** (parts 1–4 with the 21 new topics: the
count test arrives with the widened generators, so CI stays green). Step 6c is its own step because it changes every
practice question for every student and carries a migration; batch 1's topics then get it without extra work. Step
6c's size: `practice_flow`, `shared`, `migrations`, the policy line in both languages, `docs/data-inventory.md`, about
15 tests and the load test. Batch 1 grows by the changed live generators (quadratics, algebra, calculus), ± in the value
checker, about 25 new texts in each language, the count test and the review page's table, and about 15 tests.

**The owner's decisions** (2 December 2026, through the review session: "yes all three", all as recommended):
1. Algebra easy (widened) and quadratics hard change in batch 1 too, with quadratics hard and calculus hard going
   straight to Konkur level there, and precalculus's hard in batch 2.
2. No repeats is step 6c, its own small step before batch 1.
3. The policy line above, in both languages.

**Step 6c as built** (2 December 2026, branch `app-6c-no-repeats`, not committed), as planned in part 5:
- `practice_flow.fingerprint` hashes the question's `kind`, `prompt`, `formula`, `figure`, `unit`, `format` and
  `example`, and its options as a set. `fresh_question` makes up to `NEW_QUESTION_TRIES` (10) draws, and
  `make_question` reads `shared.topic_state` (the topic's one row) in every mode instead of `get_mastery` (every row).
- `save_active_question` notes a question that has `fp` with a second statement in its transaction.
  `record_answer` adds `fp` in its UPDATE with a `CASE`, unless it is already the newest. `get_mastery` gives the same
  four fields with or without a database (`MASTERY_FIELDS`).
- Migration 6: `darsai_mastery.seen TEXT NOT NULL DEFAULT ''`.
- The policy line and `docs/data-inventory.md` changed as planned.
- Until batch 1, quadratics easy (15 questions) and calculus easy (18) have fewer than 20, so a repeat can't be
  avoided there. The quiet fallback keeps the newest ones out, and a test checks that none of the last 5 comes back.
  Batch 1 removes that exception.
- Known gap, left on purpose (the review): a question is noted only in an existing mastery row. So if a student
  skips every question in a topic before answering one, nothing is remembered until their first answer creates
  the row.
- **Load test** (`docs/load-test.md`): 4 database calls per new question before and after, and the same times. A
  question costs +0.014 ms of CPU.
- **Tests**: 544, with 9 new in `tests/test_no_repeats.py`. PostgreSQL has 30, 3 of them new: migration 6 on a
  version-5 database; the seen SQL (no row created, nothing else changed, never doubled, the newest 20, and the chat
  and the app at the same moment both kept, run 10 times); and 40 questions through the practice flow.

### Batch 1: 12th grade (حسابان ۲ and ریاضی ۳): 21 topics

| Topic | Practice | Answer type | Figure |
|---|---|---|---|
| Transforming graphs | generator: the formula after a shift or stretch | value (an expression) | in the lesson |
| Cubic and monotonic functions | generator | interval | |
| Divisibility and division of polynomials | generator: remainders, a missing coefficient | value | |
| Periodicity and tangent | generator: periods of a·sin(bx), tan | value (with π) | in the lesson |
| Trigonometric equations | generator: the solutions in [0, 2π) | angle (several) | |
| Infinite limits | generator: one-sided limits of rational functions | value (±∞) | in the lesson |
| Limits at infinity | generator | value (±∞) | |
| The idea of the derivative | generator: the slope of a tangent by the definition | value | in the lesson |
| Rules of differentiation | existing (calculus) | value | |
| Differentiability and continuity | generator: a and b that make a piecewise function differentiable; bank: is it differentiable? | value / choice | in the question |
| Average and instantaneous rate of change | generator | value | |
| Extrema; increasing and decreasing | generator: critical points, the maximum or minimum value | value (several) / interval | |
| Concavity and inflection points | generator | value / interval | |
| Sketching graphs | generator: which of four graphs is f's | choice (four small graphs) | in the options |
| Polynomial functions | generator | value | |
| Increasing and decreasing functions | generator | interval | in the lesson |
| Composition of functions | generator: (f∘g)(a), f(g(x)) | value | |
| Optimisation | generator: about 6 word-problem templates (area, cost, distance) | value | in the question |
| Visual thinking | bank: cross-sections of solids | choice | in the question and options |
| Conic sections | generator: a circle's centre and radius from its equation, an ellipse's axes | point / value | in the lesson |
| Conditional probability and independent events | generator: dice, cards, urns, tables | value (a fraction) | |
| The law of total probability | generator: two-urn and test problems | value (a fraction) | |

About 20 generators (one of them with a bank beside it) and 1 bank-only topic: the banks are Visual thinking and
Differentiability's concept questions. Under the owner's minimum (above) each needs at least 30 different questions
per difficulty, so both are templated: Visual thinking draws a solid (cube, cuboid, cylinder, cone, sphere, prism,
pyramid), its size and a cutting plane, and asks for the cross-section; Differentiability's concept questions draw a
piecewise function and its numbers and ask whether it is differentiable at the join. Every new type of batch 0 except
`set` is used here. Batch 1 also widens the live topics under the minimum ("Enough questions and no repeats", part 4).
**Size**: about 21 generator modules and 21 content files (lessons), about 60 tests on top of the harness; **the
owner's review**: about 21 lessons (around 8 Persian texts each), the banks' templates (fewer texts than single questions
would need), the counts table, and about 105 sample questions on the page (three hard ones per topic, for judging the
Konkur level). Hard is Konkur level in all 21 topics.

### The later batches (planned the same way when each one starts)

| Batch | Book | New topics | Estimate: generators / banks | Figures | Notes |
|---|---|---|---|---|---|
| 2 | 10th: ریاضی ۱ | 21 | 15 / 6 | about 5 | sets, intervals, angles, counting and probability |
| 3 | 11th: حسابان ۱, ریاضی ۲ | 24 | 18 / 6 | about 6 | `conditional_probability` is done in batch 1 |
| 4 | 9th: ریاضی نهم | 28 | 21 / 7 | about 8 | proofs as banks; volumes with solids |
| 5 | 8th: ریاضی هشتم | 31 | 22 / 9 | about 12 | polygons, triangles, circles: many figures |
| 6 | 7th: ریاضی هفتم | 31 | 22 / 9 | about 12 | problem-solving strategies as word problems and banks |
| 7 | University, one release per book: عمومی ۱ (23), معادلات دیفرانسیل (28), عمومی ۲ (32), ریاضیات مهندسی (24) | 107 | about 95 / 12 | about 15 | below |

**University**: answers there are expressions in more than x (y, t, s, n), complex numbers and functions of two
variables. Most can still be checked by value: an antiderivative by its derivative at sample points, an ODE's solution
by putting it back into the equation, a Laplace transform at sample values of s. So `Expression` learns more variable
names and `i` first, and sympy comes in only if a topic can't be generated backwards and checked numerically; then in a
separate process with a time limit, never parsing the student's text directly (our checked expression is converted),
with its memory measured against Render's 512 MB before that batch is pushed (the Phase 2 plan's rules).

**After the 10th to 12th batches**: step 7, the Konkur mock tests, built from the same generators and banks.

### Tests and checking for every batch

- The harness over every new generator and bank; each topic's lesson in both languages; the chat and the app showing a
  question of each kind used, and its result.
- The minimum count (200 different questions per difficulty for a generator, 30 for a bank), and the counts table on
  the batch's review page.
- The answer readers for the batch's kinds with the inputs students type (Persian digits, «بی‌نهایت», `U`, `<=`).
- Headless Chrome at 390 px (light and dark, both languages) for new screens and figures; a PNG figure in the chat.
- The size budgets (each section ≤ 30 KB; `figures.js` too).
- The load test only if something every update runs through changes.

### The owner's later decisions (2 December 2026: "Yes, all three")

1. **A multiple-choice question gets one try**, then the solution; a right multiple-choice answer counts like a second
   try (half the mastery gain), because a guess is right one time in four (the hint rule's reasoning).
2. **«خبرم کن» students get a message** when their topic gets practice: `/announce`, admin-started with a count first,
   built as step 6b.
3. **The owner reviews all the Persian** on each batch's review page, after the review session's pre-review.

With these the plan is final, and the owner's OK covers building batch 0 (on `app-6-content`).

## Step 7: Konkur mock tests (Math first)

- 10 four-choice questions in 15 minutes, from our own generators; distractors from typical mistakes (a sign error,
  swapped or one root only, an arithmetic slip), distinct and plausible. Never questions from commercial test books.
- Negative marking: score = (3 × right − wrong) / (3 × questions), as a percentage.
- The server holds the attempt (a new table with `user_id`; the start time is the server's, and the timer
  follows it); answers are saved as they are chosen; skip and come back later.
- Results: the percentage, right / wrong / blank, what the wrong answers cost, weak topics with links to practice.
- Show the owner a sample test's questions and distractors before testers see it.
