"""The broadcast sender (Phase 1 step 10's, built in Mini App step 6b): sends one message each to many students, in
the background, under Telegram's limits, at most once.

A Campaign says what to send and keeps its own state in the database (today the topic notices, modules/notify.py;
later the 💎 Premium waitlist and the course notices):
    claim(n)          blocking: up to n deliveries, marked as being sent in the same step (so a crash never sends
                      one twice, and two runs or two instances never take the same one); [] when nothing is left
    finish(d, result) blocking: how it went: sent, blocked (the student blocked the bot or never started it), failed
    release(ds)       blocking: deliveries claimed but never tried (a clean stop): back in the queue
    admins()          blocking: who gets the progress and final reports (the admins who started it)
    pending()         blocking: is anything confirmed and not sent yet (after a restart, resume() goes on with it)

The rules:
- At most once: a delivery is marked before its message is sent. Only RetryAfter (Telegram refused it, so it
  didn't arrive) is tried again; a timeout or a lost connection may have delivered it, so it counts as failed.
- About MESSAGES_PER_SECOND messages a second overall (Telegram allows about 30), waiting as long as RetryAfter asks.
- Forbidden (blocked, never started) and "chat not found" are counted as blocked, and the sender moves on.
- One run per campaign per process. start() while it runs makes it look for new deliveries once more before it
  ends, so nothing confirmed meanwhile is left behind.
- It logs counts only, never a user id.
"""

import asyncio
import logging
from collections import Counter
from dataclasses import dataclass
from datetime import timedelta
from typing import Callable, Dict, List, Optional, Tuple

from telegram import InlineKeyboardMarkup
from telegram.error import BadRequest, Forbidden, RetryAfter, TelegramError

from modules.notify import BLOCKED, FAILED, SENT

logger = logging.getLogger(__name__)

MESSAGES_PER_SECOND = 25
CLAIM_BATCH = 25
REPORT_EVERY_SECONDS = 60
RETRY_AFTER_TRIES = 3
MAX_RETRY_AFTER_SECONDS = 120


@dataclass(frozen=True)
class Delivery:
    key: Tuple            # how the campaign knows it again (finish, release)
    chat_id: int
    text: str
    markup: Optional[InlineKeyboardMarkup] = None


@dataclass(frozen=True)
class Campaign:
    name: str             # for the reports and the logs: "topic practice notices"
    claim: Callable[[int], List[Delivery]]
    finish: Callable[[Delivery, str], None]
    release: Callable[[List[Delivery]], None]
    admins: Callable[[], List[int]]
    pending: Callable[[], bool]


_tasks: Dict[str, asyncio.Task] = {}
_again: Dict[str, bool] = {}


def retry_seconds(error: RetryAfter) -> float:
    value = error.retry_after
    seconds = value.total_seconds() if isinstance(value, timedelta) else float(value)
    return min(MAX_RETRY_AFTER_SECONDS, max(1.0, seconds))


async def deliver(bot, delivery: Delivery) -> str:
    """Send one message: SENT, BLOCKED or FAILED. Never sends it twice."""
    for _ in range(RETRY_AFTER_TRIES):
        try:
            await bot.send_message(delivery.chat_id, delivery.text, reply_markup=delivery.markup)
            return SENT
        except RetryAfter as error:  # Telegram refused it: it didn't arrive, so it may be sent again
            logger.warning("Broadcast: Telegram asked to wait %.0f s.", retry_seconds(error))
            await asyncio.sleep(retry_seconds(error))
        except Forbidden:
            return BLOCKED
        except BadRequest as error:
            return BLOCKED if "chat not found" in str(error).lower() else FAILED
        except TelegramError:  # a timeout or a lost connection: it may have arrived, so it isn't sent again
            return FAILED
    return FAILED


def summary(counts: Counter) -> str:
    return f"{counts[SENT]} sent, {counts[BLOCKED]} blocked the bot or never started it, {counts[FAILED]} failed"


async def report(bot, admins, text: str) -> None:
    for admin in admins:
        try:
            await bot.send_message(admin, text)
        except TelegramError as error:
            logger.warning("Broadcast: could not send a report to an admin: %s", type(error).__name__)


async def _run(bot, campaign: Campaign, started_by: Optional[int]) -> None:
    name = campaign.name
    loop = asyncio.get_running_loop()
    admins = set(await asyncio.to_thread(campaign.admins))
    if started_by is not None:
        admins.add(started_by)
    counts: Counter = Counter()
    waiting: List[Delivery] = []
    last_report = loop.time()
    errors = 0
    try:
        while True:
            waiting = await asyncio.to_thread(campaign.claim, CLAIM_BATCH)
            if not waiting:
                if _again.pop(name, False):
                    continue
                # No await between the last look and this: a start() from here on starts a new run.
                _tasks.pop(name, None)
                break
            while waiting:
                delivery = waiting.pop(0)
                try:
                    result = await deliver(bot, delivery)
                except Exception:  # a bug must not stop the others; the first one is logged (and alerted)
                    errors += 1
                    if errors == 1:
                        logger.exception("Broadcast %s: a message failed with an unexpected error.", name)
                    result = FAILED
                counts[result] += 1
                await asyncio.to_thread(campaign.finish, delivery, result)
                if loop.time() - last_report >= REPORT_EVERY_SECONDS:
                    last_report = loop.time()
                    await report(bot, admins, f"📣 {name}: {sum(counts.values())} done so far ({summary(counts)}). Still sending…")
                await asyncio.sleep(1 / MESSAGES_PER_SECOND)
    except asyncio.CancelledError:
        if waiting:  # claimed, never tried: back in the queue for the next run
            await asyncio.to_thread(campaign.release, waiting)
        logger.info("Broadcast %s stopped: %s; %d put back.", name, summary(counts), len(waiting))
        raise
    except Exception:  # the database, most likely: stop, and say so; /announce (or the next start) goes on later
        logger.exception("Broadcast %s stopped by an error.", name)
        try:
            await asyncio.to_thread(campaign.release, waiting)
        except Exception:
            logger.warning("Broadcast %s: %d claimed messages could not be put back.", name, len(waiting))
        await report(bot, admins, f"📣 {name}: stopped by an error after {summary(counts)}. "
                                  "Nothing is sent twice; starting it again sends the rest.")
        return
    finally:
        if _tasks.get(name) is asyncio.current_task():
            _tasks.pop(name, None)
    logger.info("Broadcast %s finished: %s.", name, summary(counts))
    await report(bot, admins, f"📣 {name}: done. {summary(counts)}.")


def start(bot, campaign: Campaign, started_by: Optional[int] = None) -> bool:
    """Start sending in the background (on the running event loop). False when it is already sending: it then looks
    for new deliveries once more before it ends."""
    if campaign.name in _tasks:
        _again[campaign.name] = True
        return False
    _again.pop(campaign.name, None)
    _tasks[campaign.name] = asyncio.get_running_loop().create_task(
        _run(bot, campaign, started_by), name=f"broadcast: {campaign.name}"
    )
    return True


def running(campaign: Campaign) -> bool:
    return campaign.name in _tasks


async def resume(bot, campaigns: List[Campaign]) -> None:
    """At startup: go on with whatever an admin confirmed and wasn't sent yet (rows nobody confirmed stay)."""
    for campaign in campaigns:
        try:
            if await asyncio.to_thread(campaign.pending):
                logger.info("Broadcast %s: resuming.", campaign.name)
                start(bot, campaign)
        except Exception:
            logger.exception("Broadcast %s: could not check for unsent messages.", campaign.name)


async def wait() -> None:
    """Until every run has ended (tests)."""
    while _tasks:
        await asyncio.gather(*list(_tasks.values()), return_exceptions=True)


async def stop() -> None:
    """At shutdown: stop every run; what was claimed and never tried goes back in the queue."""
    tasks = list(_tasks.values())
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    _tasks.clear()
    _again.clear()
