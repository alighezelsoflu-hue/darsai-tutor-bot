"""/announce (admins, private chat): tell the students who tapped «خبرم کن» for a topic that it has practice now
(Mini App step 6b; the sender is modules/broadcast.py, the rows modules/notify.py).

/announce first shows how many students would get a message, per topic, and sends nothing. The button under it
(ann:go) confirms: the rows are queued and sent in the background, one message per student for all their ready
topics (one topic: announce.topic_ready; several: announce.topics_ready with the list), in the language of their
latest «خبرم کن», with up to MAX_PRACTICE_BUTTONS ✍️ Practice: <topic> buttons (and 📚 Open DarsAI for students the
app is open to). "/announce test" sends the admin both forms, in their language, and touches no rows.
Admin texts are English, like /stats.
"""

import asyncio
from typing import List, Sequence

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.ext import ContextTypes

from modules import broadcast, notify
from modules.admin import admin_command
from modules.i18n import t
from modules.math import curriculum
from modules.math.curriculum import topic_name
from modules.math.topics import TOPIC_LEVEL
from modules.miniapp import allowed

from .core import Screen, arrange, pack
from .miniapp import app_url

COURSE = "math"
NAME = "Topic practice notices"


MAX_PRACTICE_BUTTONS = 3
# The curriculum map's order (books, chapters), so a student's topics are listed the way the books have them.
_MAP_ORDER = {topic: i for i, topic in enumerate(curriculum.TOPICS)}


def ready_topics() -> List[str]:
    """The topics that have practice now."""
    return sorted(TOPIC_LEVEL)


def in_map_order(topics: Sequence[str]) -> List[str]:
    return sorted(set(topics), key=lambda topic: (_MAP_ORDER.get(topic, len(_MAP_ORDER)), topic))


def notice_message(user_id: int, topics: Sequence[str], lang: str) -> broadcast.Delivery:
    """One student's message for all their ready topics."""
    topics = in_map_order(topics)
    names = [topic_name(lang, topic) for topic in topics]
    if len(topics) == 1:
        text = t(lang, "announce.topic_ready", topic=names[0])
    else:
        text = t(lang, "announce.topics_ready", topics="\n".join(f"• {name}" for name in names))
    rows = [[InlineKeyboardButton(t(lang, "btn.practice_named", topic=name),
                                  callback_data=pack(user_id, "c", COURSE, "prac", "n", topic))]
            for topic, name in list(zip(topics, names))[:MAX_PRACTICE_BUTTONS]]
    url = app_url()
    if url and allowed(user_id):
        rows.append([InlineKeyboardButton(t(lang, "btn.open_darsai"), web_app=WebAppInfo(url=url))])
    return broadcast.Delivery(key=(user_id, COURSE, tuple(topics)), chat_id=user_id, text=text,
                              markup=InlineKeyboardMarkup(arrange(lang, rows)))


def _claim(limit: int) -> List[broadcast.Delivery]:
    return [notice_message(user_id, topics, lang) for user_id, _, lang, topics in notify.claim_announcements(limit)]


CAMPAIGN = broadcast.Campaign(
    name=NAME,
    claim=_claim,
    finish=lambda delivery, result: notify.finish_announcement(*delivery.key, result),
    release=lambda deliveries: notify.release_announcements(d.key for d in deliveries),
    admins=notify.announcement_admins,
    pending=lambda: notify.announcement_counts(ready_topics(), COURSE)["queued"] > 0,
)


def plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def preview(counts: dict, sending: bool):
    """The text, and whether there is anything for the button to do."""
    ready, queued = counts["ready"], counts["queued"]
    lines = ["📣 /announce: practice is ready for topics students asked about («خبرم کن»).", ""]
    if ready:
        lines.append("Ready to send:")
        lines += [f"• {topic_name('en', topic)} ({topic}): {plural(count, 'student')}" for topic, count in ready.items()]
        total = sum(ready.values())
        lines += ["", f"In all: {plural(total, 'topic notice')}, {plural(counts['students'], 'message')} "
                      f"to {plural(counts['students'], 'student')}: one message per student for all their topics, in the "
                      "language of their latest «خبرم کن»."]
    else:
        lines.append("Nobody is waiting for a topic that has practice now.")
    if queued:
        lines += ["", f"Confirmed and not sent yet: {queued}" + (" (sending now)." if sending else
                                                                 " (the button sends them).")]
    lines += ["", f"Waiting for topics without practice yet: {counts['later']}."]
    if ready or (queued and not sending):
        lines += ["", "Nothing is sent until you tap the button. /announce test sends you the message first."]
    return "\n".join(lines), bool(ready) or (queued > 0 and not sending)


async def send_test(update: Update, screen: Screen) -> None:
    """/announce test: both forms a student can get, in the admin's language, to the admin only. No rows change."""
    ready = in_map_order(ready_topics())
    await update.effective_message.reply_text(
        "📣 /announce test: the two forms of the message, as a student gets them (one topic, then several), in your "
        "language. Nothing was sent to anyone else.")
    for topics in (ready[:1], ready[:4]):
        if topics:
            delivery = notice_message(screen.user_id, topics, screen.lang)
            await update.effective_message.reply_text(delivery.text, reply_markup=delivery.markup)


async def announce_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not admin_command(update, "announce"):
        return
    screen = await Screen.load(update, context)
    if context.args and context.args[0].lower() == "test":
        await send_test(update, screen)
        return
    counts = await asyncio.to_thread(notify.announcement_counts, ready_topics(), COURSE)
    text, can_send = preview(counts, broadcast.running(CAMPAIGN))
    markup = InlineKeyboardMarkup([[screen.button(f"📣 Send {plural(counts['students'], 'message')}", "ann", "go")]])
    await update.effective_message.reply_text(text, reply_markup=markup if can_send else None)


async def announce_route(screen: Screen, args: List[str]) -> None:
    """ann:go: the admin confirmed /announce's preview."""
    if not args or args[0] != "go" or not admin_command(screen.update, "announce"):
        return
    await asyncio.to_thread(notify.queue_announcements, ready_topics(), screen.user_id, COURSE)
    counts = await asyncio.to_thread(notify.announcement_counts, ready_topics(), COURSE)
    if not counts["queued"]:
        await screen.show("📣 Nothing new to send: it was sent already.")
        return
    broadcast.start(screen.context.bot, CAMPAIGN, started_by=screen.user_id)
    await screen.show(f"📣 Sending {plural(counts['students'], 'message')} ({plural(counts['queued'], 'topic notice')}) "
                      "in the background, about 25 a second. I'll send you the count here when it's done.")
