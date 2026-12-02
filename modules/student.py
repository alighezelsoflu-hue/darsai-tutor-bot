"""Settings that belong to a student in every chat (interface language, grade and stream, and the math level
derived from them), whether they have answered the setup questions, and which bottom keyboard they have been told
about.

All functions are blocking. Call them with asyncio.to_thread.
"""

from typing import Dict, Iterable, Optional

from modules.db import connection, db_configured
from modules.math.grades import GRADE_LEVEL, choice_of, grades_of_level

# In-memory fallback, used only when DATABASE_URL is not set.
_FALLBACK: Dict[int, Dict] = {}


def get_student(user_id: int) -> Dict:
    """The student's saved settings. language, level, grade and stream are None until the student chooses them."""
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT language, level, setup_done, keyboard_version, grade, stream FROM darsai_student WHERE user_id=%s",
                (user_id,),
            )
            row = cur.fetchone()
        if row:
            return {"language": row[0], "level": row[1], "setup_done": bool(row[2]), "keyboard_version": int(row[3]),
                    "grade": row[4], "stream": row[5]}
        return {"language": None, "level": None, "setup_done": False, "keyboard_version": 0, "grade": None, "stream": None}
    saved = _FALLBACK.get(user_id, {})
    return {
        "language": saved.get("language"),
        "level": saved.get("level"),
        "setup_done": bool(saved.get("setup_done")),
        "keyboard_version": int(saved.get("keyboard_version", 0)),
        "grade": saved.get("grade"),
        "stream": saved.get("stream"),
    }


def set_language(user_id: int, language: str) -> None:
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                INSERT INTO darsai_student (user_id, language) VALUES (%s, %s)
                ON CONFLICT (user_id) DO UPDATE SET language=EXCLUDED.language, updated_at=NOW();
            """, (user_id, language))
        return
    _FALLBACK.setdefault(user_id, {})["language"] = language


def set_level(user_id: int, level: str) -> None:
    """The level alone (the old /level command, and buttons from before grades). A saved grade outside the new level
    is cleared, so the student is asked their grade again."""
    keep = list(grades_of_level(level))
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                INSERT INTO darsai_student (user_id, level) VALUES (%s, %s)
                ON CONFLICT (user_id) DO UPDATE SET level=EXCLUDED.level,
                    grade=CASE WHEN darsai_student.grade = ANY(%s) THEN darsai_student.grade END,
                    stream=CASE WHEN darsai_student.grade = ANY(%s) THEN darsai_student.stream END,
                    updated_at=NOW();
            """, (user_id, level, keep, keep))
        return
    saved = _FALLBACK.setdefault(user_id, {})
    saved["level"] = level
    if saved.get("grade") not in keep:
        saved["grade"] = saved["stream"] = None


def set_grade(user_id: int, grade: str, stream: Optional[str]) -> None:
    """The student's grade (and stream for 11th and 12th), with the level it belongs to."""
    level = GRADE_LEVEL[grade]
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                INSERT INTO darsai_student (user_id, grade, stream, level) VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE
                SET grade=EXCLUDED.grade, stream=EXCLUDED.stream, level=EXCLUDED.level, updated_at=NOW();
            """, (user_id, grade, stream, level))
        return
    _FALLBACK.setdefault(user_id, {}).update(grade=grade, stream=stream, level=level)


def finish_setup(user_id: int, keyboard_version: int) -> bool:
    """Mark the setup questions as answered (the message that ends them brings the bottom keyboard).

    Returns True only for the call that finished it, so a second tap on an old setup button can tell.
    """
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                INSERT INTO darsai_student (user_id, setup_done, keyboard_version) VALUES (%s, TRUE, %s)
                ON CONFLICT (user_id) DO UPDATE
                SET setup_done=TRUE, keyboard_version=GREATEST(darsai_student.keyboard_version, EXCLUDED.keyboard_version),
                    updated_at=NOW()
                WHERE NOT darsai_student.setup_done
            """, (user_id, keyboard_version))
            return cur.rowcount > 0
    saved = _FALLBACK.setdefault(user_id, {})
    if saved.get("setup_done"):
        return False
    saved["setup_done"] = True
    saved["keyboard_version"] = max(int(saved.get("keyboard_version", 0)), keyboard_version)
    return True


def claim_keyboard_version(user_id: int, version: int, only_set_up: bool = True) -> bool:
    """Note that the student now has bottom keyboard `version`. True only when this call changed it.

    With only_set_up, students who haven't answered the setup questions are left alone (finishing them
    brings the keyboard). One UPDATE, so two updates at the same moment can't both send the notice.
    """
    condition = "AND setup_done" if only_set_up else ""
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute(f"""
                UPDATE darsai_student SET keyboard_version=%s, updated_at=NOW()
                WHERE user_id=%s AND keyboard_version < %s {condition}
            """, (version, user_id, version))
            return cur.rowcount > 0
    saved = _FALLBACK.get(user_id)
    if saved is None or int(saved.get("keyboard_version", 0)) >= version:
        return False
    if only_set_up and not saved.get("setup_done"):
        return False
    saved["keyboard_version"] = version
    return True


def grade_summary(exclude: Iterable[int] = ()) -> Dict[str, int]:
    """/stats: set-up students per grade choice ("g11-math"…, grades.CHOICES), and "none" for those who haven't
    given their grade yet. Students in exclude (admins) are left out."""
    exclude = sorted(set(exclude))
    if db_configured():
        with connection() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT grade, stream, COUNT(*) FROM darsai_student
                WHERE setup_done AND user_id <> ALL(%s::bigint[]) GROUP BY grade, stream
            """, (exclude,))
            rows = cur.fetchall()
    else:
        rows = [(saved.get("grade"), saved.get("stream"), 1) for user_id, saved in list(_FALLBACK.items())
                if saved.get("setup_done") and user_id not in exclude]
    summary: Dict[str, int] = {}
    for grade, stream, count in rows:
        key = choice_of(grade, stream) or "none"
        summary[key] = summary.get(key, 0) + count
    return summary
