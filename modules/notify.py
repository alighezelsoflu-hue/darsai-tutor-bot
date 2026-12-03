"""🔔 Notify me: which students want to hear when a coming-soon course is ready.

One row per student and course in darsai_course_notify, with the student's interface language, so the
announcement can later be sent in that language. /stats counts them per course.

All functions are blocking. Call them with asyncio.to_thread.
"""

import threading
import time
from typing import Dict, Iterable, List, Set, Tuple

from modules.courses import COMING_SOON
from modules.db import connection, db_configured

# In-memory fallback, used only when DATABASE_URL is not set: {(user_id, course): {"language", "created_at"}}
_FALLBACK: Dict[Tuple[int, str], Dict] = {}
_LOCK = threading.Lock()


def wants_notice(user_id: int, course: str) -> bool:
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM darsai_course_notify WHERE user_id=%s AND course=%s", (user_id, course))
            return cur.fetchone() is not None
    with _LOCK:
        return (user_id, course) in _FALLBACK


def wanted(user_id: int) -> Set[str]:
    """Every course the student asked to hear about."""
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT course FROM darsai_course_notify WHERE user_id=%s", (user_id,))
            return {row[0] for row in cur.fetchall()}
    with _LOCK:
        return {course for (uid, course) in _FALLBACK if uid == user_id}


def add_notice(user_id: int, course: str, language: str) -> None:
    """Save that the student wants to hear when the course is ready. Doing it again changes nothing."""
    if course not in COMING_SOON:
        raise ValueError(f"Not a coming-soon course: {course!r}")
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                INSERT INTO darsai_course_notify (user_id, course, language) VALUES (%s, %s, %s)
                ON CONFLICT (user_id, course) DO NOTHING
            """, (user_id, course, language))
        return
    with _LOCK:
        _FALLBACK.setdefault((user_id, course), {"language": language, "created_at": time.time()})


def notice_summary(exclude: Iterable[int] = ()) -> Dict:
    """{"students": n, "courses": {course: students}} for /stats, every coming-soon course in course order.

    Students in exclude (admins) are left out, and so are rows for courses no longer in the course list
    (they are kept in the table: Astrology's, from before Biology replaced it).
    """
    exclude = sorted(set(exclude))
    current = list(COMING_SOON)
    if db_configured():
        params = {"exclude": exclude, "courses": current}
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT course, COUNT(*) FROM darsai_course_notify
                WHERE user_id <> ALL(%(exclude)s::bigint[]) AND course = ANY(%(courses)s::text[]) GROUP BY course
            """, params)
            courses = dict(cur.fetchall())
            cur.execute("""
                SELECT COUNT(DISTINCT user_id) FROM darsai_course_notify
                WHERE user_id <> ALL(%(exclude)s::bigint[]) AND course = ANY(%(courses)s::text[])
            """, params)
            students = cur.fetchone()[0]
    else:
        with _LOCK:
            keys = [(uid, course) for (uid, course) in _FALLBACK if uid not in exclude and course in current]
        courses = {}
        for _, course in keys:
            courses[course] = courses.get(course, 0) + 1
        students = len({uid for uid, _ in keys})
    return {"students": students, "courses": {course: courses.get(course, 0) for course in COMING_SOON}}


# ------------------------------------------------------------
# 🔔 Notify me for a topic's practice (Mini App step 5)
# ------------------------------------------------------------
# A topic without practice questions yet (modules/math/curriculum.py) offers «خبرم کن»: one row per student, course
# and topic in darsai_topic_notify, with the student's language for the announcement. Like the course notice it
# isn't undone; 🗑 Delete my data removes it. The caller checks the topic (modules/app_math.py).

# {(user_id, course, topic): {"language", "created_at"}}
_TOPIC_FALLBACK: Dict[Tuple[int, str, str], Dict] = {}


def add_topic_notice(user_id: int, topic: str, language: str, course: str = "math") -> None:
    """Save that the student wants to hear when the topic's practice is ready. Doing it again changes nothing."""
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                INSERT INTO darsai_topic_notify (user_id, course, topic, language) VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id, course, topic) DO NOTHING
            """, (user_id, course, topic, language))
        return
    with _LOCK:
        _TOPIC_FALLBACK.setdefault((user_id, course, topic), {"language": language, "created_at": time.time()})


def topic_notices(user_id: int, course: str = "math") -> Set[str]:
    """Every topic of the course the student asked to hear about."""
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT topic FROM darsai_topic_notify WHERE user_id=%s AND course=%s", (user_id, course))
            return {row[0] for row in cur.fetchall()}
    with _LOCK:
        return {topic for (uid, c, topic) in _TOPIC_FALLBACK if uid == user_id and c == course}


def topic_notice_summary(exclude: Iterable[int] = (), limit: int = 10) -> List[Tuple[str, str, int]]:
    """/stats: the topics with the most requests, [(course, topic, students)], most first (ties: by name)."""
    exclude = sorted(set(exclude))
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT course, topic, COUNT(*) FROM darsai_topic_notify
                WHERE user_id <> ALL(%s::bigint[]) GROUP BY course, topic ORDER BY COUNT(*) DESC, course, topic LIMIT %s
            """, (exclude, limit))
            return [(course, topic, count) for course, topic, count in cur.fetchall()]
    counts: Dict[Tuple[str, str], int] = {}
    with _LOCK:
        for uid, course, topic in _TOPIC_FALLBACK:
            if uid not in exclude:
                counts[(course, topic)] = counts.get((course, topic), 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [(course, topic, count) for (course, topic), count in ranked[:limit]]


# ------------------------------------------------------------
# Telling them: the topic has practice now (Mini App step 6b: /announce, modules/broadcast.py)
# ------------------------------------------------------------
# A row is sent only after an admin confirmed it (queued_at, queued_by), and at most once: claiming it sets
# notified_at (result "sending") before the message goes out, so a crash never sends it twice. A student gets one
# message for all their confirmed topics, so their rows are claimed together and get one result: sent, blocked (the
# student blocked the bot or never started it) or failed. Rows claimed but never tried (a clean stop) are released
# for the next run. Migration 5.

SENDING, SENT, BLOCKED, FAILED = "sending", "sent", "blocked", "failed"

# One student's claimed notices: (user_id, course, language of their latest «خبرم کن», [topics]).
Notice = Tuple[int, str, str, List[str]]
CLAIM_TRIES = 5


def announcement_counts(ready: Iterable[str], course: str = "math") -> Dict:
    """/announce's preview: {"ready": {topic: students not sent or queued yet}, "students": the students a tap would
    send a message to (one each), "queued": rows confirmed but not sent yet, "later": requests for topics that have no
    practice yet}. ready: the topics that have practice now."""
    ready = sorted(set(ready))
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT topic, COUNT(*) FROM darsai_topic_notify
                WHERE course=%s AND topic = ANY(%s::text[]) AND queued_at IS NULL AND notified_at IS NULL
                GROUP BY topic
            """, (course, ready))
            counts = dict(cur.fetchall())
            cur.execute("""
                SELECT COUNT(DISTINCT user_id) FILTER (WHERE topic = ANY(%(ready)s::text[]) OR queued_at IS NOT NULL),
                       COUNT(*) FILTER (WHERE queued_at IS NOT NULL),
                       COUNT(*) FILTER (WHERE topic <> ALL(%(ready)s::text[]) AND queued_at IS NULL)
                FROM darsai_topic_notify WHERE course=%(course)s AND notified_at IS NULL
            """, {"ready": ready, "course": course})
            students, queued, later = cur.fetchone()
    else:
        counts, users, queued, later = {}, set(), 0, 0
        with _LOCK:
            for (user_id, c, topic), row in _TOPIC_FALLBACK.items():
                if c != course or row.get("notified_at"):
                    continue
                if row.get("queued_at"):
                    queued += 1
                    users.add(user_id)
                elif topic in ready:
                    counts[topic] = counts.get(topic, 0) + 1
                    users.add(user_id)
                else:
                    later += 1
        students = len(users)
    return {"ready": dict(sorted(counts.items())), "students": students, "queued": queued, "later": later}


def queue_announcements(ready: Iterable[str], admin_id: int, course: str = "math") -> int:
    """An admin confirmed: every notice for a ready topic not sent or queued yet is queued. How many."""
    ready = sorted(set(ready))
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                UPDATE darsai_topic_notify SET queued_at=NOW(), queued_by=%s
                WHERE course=%s AND topic = ANY(%s::text[]) AND queued_at IS NULL AND notified_at IS NULL
            """, (admin_id, course, ready))
            return cur.rowcount
    queued = 0
    with _LOCK:
        for (_, c, topic), row in _TOPIC_FALLBACK.items():
            if c == course and topic in ready and not row.get("queued_at") and not row.get("notified_at"):
                row.update(queued_at=time.time(), queued_by=admin_id)
                queued += 1
    return queued


def announcement_admins() -> List[int]:
    """The admins who queued the notices still waiting to be sent (they get the reports)."""
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT DISTINCT queued_by FROM darsai_topic_notify
                WHERE queued_at IS NOT NULL AND notified_at IS NULL AND queued_by IS NOT NULL
            """)
            return sorted(row[0] for row in cur.fetchall())
    with _LOCK:
        return sorted({row["queued_by"] for row in _TOPIC_FALLBACK.values()
                       if row.get("queued_at") and not row.get("notified_at") and row.get("queued_by") is not None})


def _by_student(rows) -> List[Notice]:
    """(user_id, course, topic, language, created_at) rows → one Notice per student and course, in the language of
    their latest «خبرم کن»."""
    grouped: Dict[Tuple[int, str], List] = {}
    for user_id, course, topic, language, created_at in rows:
        grouped.setdefault((user_id, course), []).append((created_at, topic, language))
    notices = []
    for (user_id, course), taps in sorted(grouped.items()):
        latest = max(taps, key=lambda tap: (tap[0], tap[1]))
        notices.append((user_id, course, latest[2], sorted(topic for _, topic, _ in taps)))
    return notices


def claim_announcements(limit: int) -> List[Notice]:
    """Up to limit students' confirmed notices, all of a student's at once, marked as being sent (notified_at) in
    the same step, so no other run or instance takes them and a crash never sends them again.

    The rows are locked in one order (FOR UPDATE, by key), so two instances claiming at the same moment never
    deadlock or split a student: the second waits, then finds those rows taken and looks again (CLAIM_TRIES)."""
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            for _ in range(CLAIM_TRIES):
                cur.execute("""
                    SELECT DISTINCT user_id FROM darsai_topic_notify
                    WHERE queued_at IS NOT NULL AND notified_at IS NULL ORDER BY user_id LIMIT %s
                """, (limit,))
                students = [row[0] for row in cur.fetchall()]
                if not students:
                    return []
                cur.execute("""
                    UPDATE darsai_topic_notify SET notified_at=NOW(), notify_result=%s
                    WHERE (user_id, course, topic) IN (
                        SELECT user_id, course, topic FROM darsai_topic_notify
                        WHERE user_id = ANY(%s::bigint[]) AND queued_at IS NOT NULL AND notified_at IS NULL
                        ORDER BY user_id, course, topic FOR UPDATE
                    )
                    RETURNING user_id, course, topic, language, created_at
                """, (SENDING, students))
                rows = cur.fetchall()
                if rows:
                    return _by_student(rows)
        return []
    with _LOCK:
        waiting = [(key, row) for key, row in _TOPIC_FALLBACK.items() if row.get("queued_at") and not row.get("notified_at")]
        students = sorted({user_id for (user_id, _, _), _ in waiting})[:limit]
        rows = []
        for (user_id, course, topic), row in waiting:
            if user_id in students:
                row.update(notified_at=time.time(), result=SENDING)
                rows.append((user_id, course, topic, row["language"], row["created_at"]))
        return _by_student(rows)


def finish_announcement(user_id: int, course: str, topics: Iterable[str], result: str) -> None:
    """How sending a student's message went (one result for all its topics): sent, blocked or failed."""
    topics = sorted(topics)
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                UPDATE darsai_topic_notify SET notify_result=%s WHERE user_id=%s AND course=%s AND topic = ANY(%s::text[])
            """, (result, user_id, course, topics))
        return
    with _LOCK:
        for topic in topics:
            row = _TOPIC_FALLBACK.get((user_id, course, topic))
            if row is not None:
                row["result"] = result


def release_announcements(notices: Iterable[Tuple[int, str, Iterable[str]]]) -> None:
    """Claimed messages that were never tried (the sender stopped cleanly), as (user_id, course, topics): queued
    again for the next run."""
    keys = [(user_id, course, topic) for user_id, course, topics in notices for topic in topics]
    if not keys:
        return
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            for user_id, course, topic in keys:
                cur.execute("""
                    UPDATE darsai_topic_notify SET notified_at=NULL, notify_result=NULL
                    WHERE user_id=%s AND course=%s AND topic=%s AND notify_result=%s
                """, (user_id, course, topic, SENDING))
        return
    with _LOCK:
        for key in keys:
            row = _TOPIC_FALLBACK.get(key)
            if row is not None and row.get("result") == SENDING:
                row.update(notified_at=None, result=None)
