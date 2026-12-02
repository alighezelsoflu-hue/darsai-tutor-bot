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
