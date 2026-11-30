"""The Mini App's web routes, in the same FastAPI service as the webhook (main.py includes the router).

    GET  /app                 the page (webapp/index.html, with the app.* texts of both languages filled in)
    GET  /app/app.js, app.css its script and styles
    GET  /api/me              everything the app's five tabs show (modules/app_views.py); notes the student as active
    GET  /api/me/progress     the student's progress (step 1's page)
    POST /api/me/settings     👤 Profile: {"name": "language" | "level", "value": …}
    POST /api/me/premium      💎 Premium: {"choice": …, "picked": true | false}
    POST /api/me/notify       🔔 Notify me: {"course": …}
    POST /api/me/handoff      open something in the private chat: {"action": "continue" | "tutor" | "solve" | "plot" | "math"}
    POST /api/me/delete       🗑 Delete my data: {"confirm": true}
    POST /api/miniapp/ping    the page's load timings

Every /api route takes the student from Telegram's signed launch data only (miniapp.check_init_data), sent as
"Authorization: tma <initData>", and answers 401 without it, through api_student(kind), which also applies the
student's speed limit (modules/ratelimit.py) and answers 429 over it. The /api/me routes are for whoever may use
the app (miniapp.allowed: the testers, or everyone with MINIAPP_FOR_EVERYONE), others get 403 and lose the 📚 menu
button. Changes answer with the whole GET /api/me payload. The page loads nothing from other hosts
(many may be blocked in Iran): no fonts, no CDN, no telegram.org script. The headers allow only this server
(Content-Security-Policy), and only Telegram's web version may embed the page.
"""

import asyncio
import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

import config
from modules import app_views, ratelimit, stats
from modules.app_views import BadChange, language_of, progress_payload
from modules.i18n import STRINGS, UI_LANGUAGES, t
from modules.miniapp import allowed, check_init_data, record_open
from modules.ui import miniapp as miniapp_ui
from modules.ui.privacy import delete_from_app

router = APIRouter()

WEBAPP_DIR = Path(__file__).resolve().parent.parent / "webapp"
MAX_PING_BYTES = 4096
MAX_CHANGE_BYTES = 1024
CONTENT_SECURITY_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'self' https://web.telegram.org"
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

@lru_cache(maxsize=1)
def page_html() -> str:
    """index.html with the page's texts in both languages (a JSON data block: not run, so the CSP allows it)."""
    texts = {lang: {key: text for key, text in STRINGS[lang].items() if key.startswith("app.")} for lang in UI_LANGUAGES}
    data = json.dumps(texts, ensure_ascii=False).replace("</", "<\\/")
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
    await stats.mark_seen(student["user_id"])  # opening the app counts as using DarsAI today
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
    lang = await student_language(student)
    await apply(app_views.change_pick, student["user_id"], text_value(payload, "choice"), picked, lang)
    return await me_response(student)


@router.post("/api/me/notify")
async def ask_notice(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    lang = await student_language(student)
    await apply(app_views.ask_notice, student["user_id"], text_value(payload, "course"), lang)
    return await me_response(student)


# What a failed hand-off answers: the student hasn't started the bot (or blocked it), Telegram failed, no bot here.
HANDOFF_ERRORS = {"chat": 409, "telegram": 502, "unavailable": 503}


@router.post("/api/me/handoff")
async def handoff(request: Request, student: Dict = Depends(api_student("write"))) -> JSONResponse:
    payload = await read_json(request, MAX_CHANGE_BYTES)
    action = text_value(payload, "action")
    if action not in miniapp_ui.HANDOFFS:
        raise HTTPException(status_code=400, detail=f"Unknown action: {action!r}")
    lang = await student_language(student)
    try:
        await miniapp_ui.handoff(student["user_id"], action, lang)
    except miniapp_ui.HandoffFailed as error:
        raise HTTPException(status_code=HANDOFF_ERRORS[error.code], detail=error.code)
    return JSONResponse({"ok": True}, headers=HEADERS)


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
