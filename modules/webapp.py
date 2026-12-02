"""The Mini App's web routes, in the same FastAPI service as the webhook (main.py includes the router).

    GET  /app                 the page (webapp/index.html, with the app.* texts of both languages filled in)
    GET  /app/app.js, app.css its script and styles
    GET  /app/sections/<name>.js, .css  a section's script and styles, loaded the first time it opens (math, tools)
    GET  /app/fonts/<file>    the Persian font (Vazirmatn, with its licence OFL.txt), cached for a year
    GET  /api/me              everything the app's five tabs show (modules/app_views.py); notes the student as active
    GET  /api/me/progress     the student's progress (step 1's page)
    POST /api/me/settings     👤 Profile: {"name": "language" | "grade" ("level" from older pages), "value": …}
    POST /api/me/premium      💎 Premium: {"choice": …, "picked": true | false}
    POST /api/me/notify       🔔 Notify me: {"course": …}
    POST /api/me/delete       🗑 Delete my data: {"confirm": true}
    POST /api/me/setup        the welcome's last answer: {"course"} (setup is done; a 🔜 course saves 🔔 Notify me)
    GET  /api/me/math?book=   📐 the Math room: a book's chapters, the grade strip (modules/app_math.py)
    GET  /api/me/math/chapter/<chapter>?focus=   a chapter's topics
    GET  /api/me/math/topic/<topic>?chapter=     a topic with practice: mastery, the last five, the lesson, after it
    GET  /api/me/math/search                     🔎 the search index, once (ETag)
    POST /api/me/math/notify  {"topic", "chapter"}: 🔔 Notify me for a topic without practice yet
    GET  /api/me/math/lesson/<topic>        📘 a lesson
    POST /api/me/math/practice/open         ✍️ a topic's practice: {"topic"}: the unfinished question in it, else a new one
    POST /api/me/math/practice/new          a new question: {"topic", "mode": "a" | "e" | "m" | "h"}
    POST /api/me/math/practice/answer       {"id", "answer"}: unreadable, one more try, or the result
    POST /api/me/math/practice/hint         {"id"}: 💡 the next step's instruction
    POST /api/me/math/practice/solution     {"id"}: 💡 Show solution (counted as missed)
    GET  /api/me/tutor?topic=  🧑‍🏫 the tutor: the conversation on the topic, questions left today (modules/app_tools.py)
    POST /api/me/tutor        {"question", "topic"?}: the answer (waits for it), or the limit, too long, busy
    POST /api/me/tutor/clear  {"confirm": true}: 🧹 clear the tutor's memory (every topic)
    GET  /api/me/tools        🧮 Solve's and 📈 Plot's words and examples
    POST /api/me/solve        {"equation"}: the result
    POST /api/me/solve/explain  {"equation"}: 🧑‍🏫 the tutor explains it step by step
    POST /api/me/plot         {"function", "xmin"?, "xmax"?}: the points to draw
    POST /api/miniapp/ping    the page's load timings

Every /api route takes the student from Telegram's signed launch data only (miniapp.check_init_data), sent as
"Authorization: tma <initData>", and answers 401 without it, through api_student(kind), which also applies the
student's speed limit (modules/ratelimit.py) and answers 429 over it. The /api/me routes are for whoever may use
the app (miniapp.allowed: the testers, or everyone with MINIAPP_FOR_EVERYONE), others get 403 and lose the 📚 menu
button. Changes answer with the whole GET /api/me payload. A practice answer, hint or solution for a question that
was finished or replaced meanwhile (in the chat, or by another tap) gets 409, and so does a tutor question while
the student's previous one is still being answered. Nothing hands off to the chat. The page loads nothing from other
hosts (many may be blocked in Iran): no CDN, no Google Fonts, no telegram.org script; its Persian font comes from
here. The headers allow only this server (Content-Security-Policy), and only Telegram's web version may embed the
page. CompressPages gzips the page's files and the API's answers (main.py adds it).
"""

import asyncio
import hashlib
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.middleware.gzip import GZipMiddleware

import config
from modules import app_math, app_tools, app_views, ratelimit, stats
from modules.app_math import QuestionOver
from modules.app_tools import TutorBusy
from modules.activity import valid_source
from modules.app_views import BadChange, language_of, progress_payload
from modules.math.demo import DEMO_LESSONS
from modules.math.topics import TOPIC_LEVEL
from modules.i18n import STRINGS, UI_LANGUAGES, t
from modules.miniapp import allowed, check_init_data, record_open
from modules.ui import miniapp as miniapp_ui
from modules.ui.privacy import delete_from_app

router = APIRouter()

WEBAPP_DIR = Path(__file__).resolve().parent.parent / "webapp"
SECTIONS_DIR = WEBAPP_DIR / "sections"
FONTS_DIR = WEBAPP_DIR / "fonts"
MAX_PING_BYTES = 4096
MAX_CHANGE_BYTES = 1024
MAX_QUESTION_BYTES = 8192  # a tutor question may have AI_MAX_QUESTION_CHARS (1,500) Persian characters
CONTENT_SECURITY_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'self' https://web.telegram.org"
)
HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-cache",
}


# ------------------------------------------------------------
# The page
# ------------------------------------------------------------

# The page's own words (app.* texts) each script uses, found in its source: the first screen gets app.js's (and the
# tabs' names, which it builds), and each section brings its own, so the first screen stays small.
APP_KEY = re.compile(r'"(app\.[a-z_]+)"')
TAB_KEYS = {f"app.tab_{tab}" for tab in ("today", "courses", "konkur", "progress", "profile")}


def script_keys(path: Path) -> set:
    return set(APP_KEY.findall(path.read_text(encoding="utf-8")))


def texts_for(keys) -> str:
    texts = {lang: {key: STRINGS[lang][key] for key in sorted(keys) if key in STRINGS[lang]} for lang in UI_LANGUAGES}
    return json.dumps(texts, ensure_ascii=False)


@lru_cache(maxsize=1)
def page_html() -> str:
    """index.html with the first screen's texts in both languages (a JSON data block: not run, so the CSP allows it)."""
    data = texts_for(script_keys(WEBAPP_DIR / "app.js") | TAB_KEYS).replace("</", "<\\/")
    return (WEBAPP_DIR / "index.html").read_text(encoding="utf-8").replace("__TEXTS__", data)


@router.get("/app")
async def app_page() -> HTMLResponse:
    return HTMLResponse(page_html(), headers=HEADERS)


@router.get("/app/app.js")
async def app_script() -> FileResponse:
    return FileResponse(WEBAPP_DIR / "app.js", media_type="text/javascript; charset=utf-8", headers=HEADERS)


@router.get("/app/app.css")
async def app_styles() -> FileResponse:
    return FileResponse(WEBAPP_DIR / "app.css", media_type="text/css; charset=utf-8", headers=HEADERS)


SECTIONS = frozenset(path.stem for path in SECTIONS_DIR.glob("*.js"))
SECTION_STYLES = frozenset(path.stem for path in SECTIONS_DIR.glob("*.css"))


@lru_cache(maxsize=None)
def section_source(name: str) -> str:
    """A section's script, starting with its own texts (window.DarsAI.addTexts)."""
    path = SECTIONS_DIR / f"{name}.js"
    return f"window.DarsAI.addTexts({texts_for(script_keys(path))});\n" + path.read_text(encoding="utf-8")


@router.get("/app/sections/{name}.js")
async def section_script(name: str, request: Request) -> Response:
    """A section's script, loaded the first time the section opens, so the first screen stays small."""
    if name not in SECTIONS:
        raise HTTPException(status_code=404, detail="No such section.")
    source = section_source(name)
    tag = '"' + hashlib.sha256(source.encode()).hexdigest()[:16] + '"'
    headers = dict(HEADERS, ETag=tag)
    if request.headers.get("if-none-match") == tag:
        return Response(status_code=304, headers=headers)
    return Response(source, media_type="text/javascript; charset=utf-8", headers=headers)


@router.get("/app/sections/{name}.css")
async def section_styles(name: str) -> FileResponse:
    """A section's styles, loaded with its script."""
    if name not in SECTION_STYLES:
        raise HTTPException(status_code=404, detail="No such section.")
    return FileResponse(SECTIONS_DIR / f"{name}.css", media_type="text/css; charset=utf-8", headers=HEADERS)


# The font files carry a part of their git blob sha in their name, so a new version gets a new address.
FONT_TYPES = {".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8"}
FONTS = {path.name: FONT_TYPES[path.suffix] for path in FONTS_DIR.iterdir() if path.suffix in FONT_TYPES}
FONT_HEADERS = dict(HEADERS, **{"Cache-Control": "public, max-age=31536000, immutable"})


@router.get("/app/fonts/{name}")
async def font_file(name: str) -> FileResponse:
    """Vazirmatn (SIL Open Font License 1.1) and its licence, OFL.txt."""
    if name not in FONTS:
        raise HTTPException(status_code=404, detail="No such file.")
    headers = HEADERS if name.endswith(".txt") else FONT_HEADERS
    return FileResponse(FONTS_DIR / name, media_type=FONTS[name], headers=headers)


class CompressPages:
    """gzip for the Mini App's page, scripts, styles and API answers over 1 KB, when the browser accepts it (they
    travel about three times smaller on slow connections). Not the fonts (woff2 is compressed already, and the
    installed Starlette compresses every type) and not the webhook."""

    def __init__(self, app, minimum_size: int = 1000):
        self.app = app
        self.gzip = GZipMiddleware(app, minimum_size=minimum_size)

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "") if scope["type"] == "http" else ""
        page = path == "/app" or (path.startswith("/app/") and not path.startswith("/app/fonts/")) or path.startswith("/api/")
        await (self.gzip if page else self.app)(scope, receive, send)


# ------------------------------------------------------------
# Who is calling
# ------------------------------------------------------------

def caller(request: Request) -> Dict:
    """The student, from Telegram's signed launch data in the Authorization header, or 401."""
    header = request.headers.get("authorization", "")
    scheme, _, init_data = header.partition(" ")
    student = None
    if scheme.lower() == "tma":
        student = check_init_data(init_data.strip(), config.TOKEN or "", config.MINIAPP_AUTH_MAX_AGE_SECONDS)
    if student is None:
        raise HTTPException(status_code=401, detail="Open the app from Telegram.")
    return student


# The budget each kind of route uses. Reads have their own, larger one, so switching tabs quickly never blocks
# the chat's buttons; writes share the chat's.
API_BUDGETS = {"read": ratelimit.READS, "write": ratelimit.ACTIONS}


def api_student(kind: str, app_users_only: bool = True):
    """An /api route's dependency: the student (caller(), else 401), within their speed limit (else 429), and
    allowed to use the app (else 403, and their 📚 menu button is removed).

    kind: "read" for what only shows something (page loads, the ping), "write" for what changes something.
    app_users_only=False: anyone with launch data (the ping, which also measures failed opens).
    The page shows its own app.slow / app.closed texts.
    """
    budget = API_BUDGETS[kind]

    async def dependency(request: Request) -> Dict:
        student = caller(request)
        user_id = student["user_id"]
        if not budget.allow(user_id):
            wait = max(1, math.ceil(budget.retry_after(user_id)))
            raise HTTPException(status_code=429, detail="Too many requests. Wait a few seconds.",
                                headers={"Retry-After": str(wait)})
        if app_users_only and not allowed(user_id):
            await miniapp_ui.close_for(user_id)
            raise HTTPException(status_code=403, detail="closed")
        return student

    return dependency


async def read_json(request: Request, max_bytes: int) -> Dict:
    """The request's JSON object. Refused by its declared size before it is read, and again by its real size."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > max_bytes:
        raise HTTPException(status_code=413, detail="Too large.")
    body = await request.body()
    if len(body) > max_bytes:
        raise HTTPException(status_code=413, detail="Too large.")
    try:
        payload = json.loads(body or b"{}")
    except ValueError:
        raise HTTPException(status_code=400, detail="Not JSON.")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Not an object.")
    return payload


def text_value(payload: Dict, name: str) -> str:
    value = payload.get(name)
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail=f"{name} is missing.")
    return value


# ------------------------------------------------------------
# /api/me: the app's tabs, and their changes
# ------------------------------------------------------------

async def me_response(student: Dict) -> JSONResponse:
    payload = await asyncio.to_thread(app_views.me_payload, student["user_id"], student["language_code"])
    return JSONResponse(payload, headers=HEADERS)


async def apply(change, *args) -> None:
    try:
        await asyncio.to_thread(change, *args)
    except BadChange as error:
        raise HTTPException(status_code=400, detail=str(error))


async def student_language(student: Dict) -> str:
    return await asyncio.to_thread(language_of, student["user_id"], student["language_code"])


@router.get("/api/me")
async def me(student: Dict = Depends(api_student("read"))) -> JSONResponse:
    # Opening the app counts as using DarsAI today. A new student who came through an app link
    # (t.me/<bot>?startapp=<source>) gets that source, like a /start link's (activity.valid_source).
    await stats.mark_seen(student["user_id"], valid_source(student.get("start_param")))
    return await me_response(student)


@router.post("/api/me/setup")
async def finish_welcome(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    """The app's welcome: the last answer (the first course). Language and grade go through /api/me/settings."""
    payload = await read_json(request, MAX_CHANGE_BYTES)
    lang = await student_language(student)
    await apply(app_views.finish_welcome, student["user_id"], text_value(payload, "course"), lang)
    return await me_response(student)


@router.get("/api/me/progress")
async def my_progress(student: Dict = Depends(api_student("read"))) -> JSONResponse:
    payload = await asyncio.to_thread(progress_payload, student["user_id"], student["language_code"])
    return JSONResponse(payload, headers=HEADERS)


@router.post("/api/me/settings")
async def change_setting(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    await apply(app_views.change_setting, student["user_id"], text_value(payload, "name"), text_value(payload, "value"))
    return await me_response(student)


@router.post("/api/me/premium")
async def change_pick(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    picked = payload.get("picked")
    if not isinstance(picked, bool):
        raise HTTPException(status_code=400, detail="picked must be true or false.")
    source = payload.get("source", "app")  # "limit": under the tutor's daily-limit message
    if not isinstance(source, str):
        raise HTTPException(status_code=400, detail="source must be text.")
    lang = await student_language(student)
    await apply(app_views.change_pick, student["user_id"], text_value(payload, "choice"), picked, lang, source)
    return await me_response(student)


@router.post("/api/me/notify")
async def ask_notice(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    lang = await student_language(student)
    await apply(app_views.ask_notice, student["user_id"], text_value(payload, "course"), lang)
    return await me_response(student)


@router.post("/api/me/delete")
async def delete_my_data(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    if payload.get("confirm") is not True:
        raise HTTPException(status_code=400, detail="Not confirmed.")
    lang = await student_language(student)  # the language they used, although it is deleted now
    await delete_from_app(miniapp_ui.application(), student["user_id"])
    return JSONResponse({"text": t(lang, "delete.done")}, headers=HEADERS)


# ------------------------------------------------------------
# /api/miniapp/ping
# ------------------------------------------------------------

@router.post("/api/miniapp/ping")
async def ping(request: Request, student: Dict = Depends(api_student("read", app_users_only=False))) -> JSONResponse:
    payload = await read_json(request, MAX_PING_BYTES)
    await asyncio.to_thread(record_open, student["user_id"], payload)
    return JSONResponse({"ok": True}, headers=HEADERS)


# ------------------------------------------------------------
# /api/me/math: 📐 the Math room, 📘 Learn and ✍️ Practice (modules/app_math.py)
# ------------------------------------------------------------

async def math_response_payload(function, *args) -> Dict:
    try:
        return await asyncio.to_thread(function, *args)
    except BadChange as error:
        raise HTTPException(status_code=400, detail=str(error))
    except QuestionOver:
        raise HTTPException(status_code=409, detail="over")


async def math_response(function, *args) -> JSONResponse:
    return JSONResponse(await math_response_payload(function, *args), headers=HEADERS)


@router.get("/api/me/math")
async def math_room(book: str = "", student: Dict = Depends(api_student("read"))) -> JSONResponse:
    """T1: a book's chapters (by default the student's own book), with the grade strip."""
    return await math_response(app_math.room_payload, student["user_id"], student["language_code"], book)


@router.get("/api/me/math/chapter/{chapter}")
async def math_chapter(chapter: str, focus: str = "", student: Dict = Depends(api_student("read"))) -> JSONResponse:
    """T2: a chapter's topics (focus: a topic to highlight, from search)."""
    return await math_response(app_math.chapter_payload, student["user_id"], student["language_code"], chapter, focus)


@router.get("/api/me/math/topic/{topic}")
async def math_topic(topic: str, chapter: str = "", student: Dict = Depends(api_student("read"))) -> JSONResponse:
    """T3: a topic with practice (chapter: the place it was opened from)."""
    return await math_response(app_math.topic_payload, student["user_id"], student["language_code"], topic, chapter)


@router.get("/api/me/math/search")
async def math_search(request: Request, student: Dict = Depends(api_student("read"))) -> Response:
    """T4: the whole search index in the student's language, once (the page searches as the student types). It
    only changes with the map, the language or the student's grade, so an unchanged one answers 304."""
    index = await math_response_payload(app_math.search_payload, student["user_id"], student["language_code"])
    body = json.dumps(index, ensure_ascii=False, separators=(",", ":")).encode()
    tag = '"' + hashlib.sha256(body).hexdigest()[:16] + '"'
    headers = dict(HEADERS, ETag=tag)
    if request.headers.get("if-none-match") == tag:
        return Response(status_code=304, headers=headers)
    return Response(body, media_type="application/json", headers=headers)


@router.post("/api/me/math/notify")
async def math_notify(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    """🔔 Notify me for a topic without practice yet ({topic, chapter}); answers with the chapter."""
    payload = await read_json(request, MAX_CHANGE_BYTES)
    return await math_response(app_math.notify_topic, student["user_id"], student["language_code"],
                               text_value(payload, "topic"), text_value(payload, "chapter"))


@router.get("/api/me/math/lesson/{topic}")
async def math_lesson(topic: str, student: Dict = Depends(api_student("read"))) -> JSONResponse:
    if topic not in TOPIC_LEVEL and topic not in DEMO_LESSONS:
        raise HTTPException(status_code=404, detail="No such topic.")
    return await math_response(app_math.lesson_payload, student["user_id"], student["language_code"], topic)


@router.post("/api/me/math/practice/open")
async def practice_open(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    return await math_response(app_math.open_question, student["user_id"], student["language_code"],
                               text_value(payload, "topic"))


@router.post("/api/me/math/practice/new")
async def practice_new(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    mode = payload.get("mode", "a")
    if not isinstance(mode, str):
        raise HTTPException(status_code=400, detail="mode must be text.")
    return await math_response(app_math.new_question, student["user_id"], student["language_code"],
                               text_value(payload, "topic"), mode)


@router.post("/api/me/math/practice/answer")
async def practice_answer(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    return await math_response(app_math.answer, student["user_id"], student["language_code"],
                               text_value(payload, "id"), text_value(payload, "answer"))


@router.post("/api/me/math/practice/hint")
async def practice_hint(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    return await math_response(app_math.hint, student["user_id"], student["language_code"], text_value(payload, "id"))


@router.post("/api/me/math/practice/solution")
async def practice_solution(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    return await math_response(app_math.give_up, student["user_id"], student["language_code"], text_value(payload, "id"))


# ------------------------------------------------------------
# /api/me/tutor, /solve, /plot: 🧑‍🏫 🧮 📈 (modules/app_tools.py)
# ------------------------------------------------------------

async def tool_response(work) -> JSONResponse:
    """work: a coroutine. The tutor's run on the bot's event loop, where its shared HTTP client and call slots are
    (run_local.py serves the app from another thread)."""
    try:
        payload = await miniapp_ui.on_bot_loop(work)
    except BadChange as error:
        raise HTTPException(status_code=400, detail=str(error))
    except TutorBusy:
        raise HTTPException(status_code=409, detail="busy")
    return JSONResponse(payload, headers=HEADERS)


def optional_text(payload: Dict, name: str) -> str:
    value = payload.get(name) or ""
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail=f"{name} must be text.")
    return value


@router.get("/api/me/tutor")
async def tutor_screen(topic: str = "", student: Dict = Depends(api_student("read"))) -> JSONResponse:
    return await math_response(app_tools.tutor_payload, student["user_id"], student["language_code"], topic)


@router.post("/api/me/tutor")
async def tutor_ask(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_QUESTION_BYTES)
    return await tool_response(app_tools.ask(student["user_id"], student["language_code"], text_value(payload, "question"),
                                             optional_text(payload, "topic")))


@router.post("/api/me/tutor/clear")
async def tutor_clear(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    if payload.get("confirm") is not True:
        raise HTTPException(status_code=400, detail="Not confirmed.")
    return await math_response(app_tools.clear, student["user_id"], student["language_code"])


@router.get("/api/me/tools")
async def tools_words(student: Dict = Depends(api_student("read"))) -> JSONResponse:
    return await math_response(app_tools.tools_payload, student["user_id"], student["language_code"])


# Solve and Plot change nothing stored and don't use the tutor: the read budget, so zooming can't crowd out the chat.
@router.post("/api/me/solve")
async def solve(request: Request, student: Dict = Depends(api_student("read"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    return await math_response(app_tools.solve, student["user_id"], student["language_code"], text_value(payload, "equation"))


@router.post("/api/me/solve/explain")
async def solve_explain(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    return await tool_response(app_tools.explain(student["user_id"], student["language_code"], text_value(payload, "equation")))


@router.post("/api/me/plot")
async def plot(request: Request, student: Dict = Depends(api_student("read"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    return await math_response(app_tools.plot, student["user_id"], student["language_code"], text_value(payload, "function"),
                               payload.get("xmin"), payload.get("xmax"))
