"""Answer kinds (Mini App step 6, batch 0): how a practice answer is read and checked, one checker per kind.

The server decides right or wrong (practice_flow.judge); the page and the chat never do. Every checker reads Persian
and Arabic-Indic digits, Persian words, and ASCII stand-ins for the symbols a phone keyboard lacks (inf for ∞, U for ∪,
<= for ≤).

A question's "kind" (default "value"):
    value     a number or an expression in x, or several of them ("x = 2 or x = 3"); also π, √, ±∞ and "none"
              (a limit that doesn't exist). Compared by value, like answers_match.
    choice    one of four options, shuffled once when the question is made and stored in that order; the answer is
              the right option's index ("0" … "3"). One try (the owner's decision).
    interval  a union of intervals or inequalities: (-∞, 2] ∪ (3, +∞), x ≤ 2 or x > 3, -1 < x ≤ 4, R, ∅.
    set       {1, 2, 3}, {a, b}, ∅: members in any order.
    point     (2, -3), (1, 0, 4): coordinates in order (also a vector's components).
    angle     30°, π/6, 5π/4, several separated by commas; "unit" ("rad" or "deg") is how a bare number is read.

No Telegram and no web objects.
"""

import math
import re
from typing import Dict, List, Optional, Sequence, Tuple

from .shared import Expression, _answer_parts, _ANSWER_SAMPLE_POINTS, answers_match, strip_invisible

KINDS = ("value", "choice", "interval", "set", "point", "angle")
CHOICES = 4
# The options' labels: A–D in English, ۱–۴ in Persian (as on Konkur papers). They are also drawn into the chat's
# picture of four graphs, and Pillow can only draw Latin letters and digits there (figure_png.LATIN).
LETTERS = {"en": "ABCD", "fa": "۱۲۳۴"}
LATIN = {"en": "ABCD", "fa": "1234"}
_TYPED_OPTION = {**{ch: i for i, ch in enumerate("abcd")}, **{ch: i for i, ch in enumerate("1234")},
                 **{ch: i for i, ch in enumerate("۱۲۳۴")}, **{ch: i for i, ch in enumerate("١٢٣٤")},
                 "الف": 0, "ب": 1, "ج": 2, "د": 3}
# The keys the app's keypad adds for each kind (the server names them; the page draws them).
KEYS = {
    "value": [],
    "interval": ["[", "]", "∪", "∞", "≤", "≥", "<", ">"],
    "set": ["{", "}", "∅"],
    "point": [],
    "angle": ["π", "°"],
}
# A sample answer for "write it like this" (shown with the question and when the text couldn't be read).
EXAMPLES = {
    "value": "5",
    "interval": "(-∞, 2] ∪ (3, +∞)",
    "set": "{1, 2, 3}",
    "point": "(2, -3)",
    "angle": "π/6, 5π/6",
}

TOLERANCE = 1e-6
# Longer answers are unreadable before any parsing (one rule for every kind): a 4 KB message of spaces or brackets
# would otherwise cost a regular expression a quarter of a second.
MAX_ANSWER_LENGTH = 200
_DIGITS = {ord(ch): str(i) for digits in ("۰۱۲۳۴۵۶۷۸۹", "٠١٢٣٤٥٦٧٨٩") for i, ch in enumerate(digits)}
_SIGNS = {ord("−"): "-", ord("–"): "-", ord("٫"): ".", ord("،"): ",", ord("؛"): ";", ord("ℝ"): "R",
          ord("⩽"): "≤", ord("⩾"): "≥"}

# ±∞ and "none" as special values of the value kind (and the ends of intervals).
INF, NEG_INF, NONE = "+inf", "-inf", "none"
_INFINITY_WORDS = r"(?:∞|inf(?:inity)?|oo|بی\s*نهایت|بینهایت)"
_POS_INF = re.compile(rf"^(?:\+\s*|مثبت\s*)?{_INFINITY_WORDS}$", re.IGNORECASE)
_NEG_INF = re.compile(rf"^(?:-\s*|منفی\s*){_INFINITY_WORDS}$", re.IGNORECASE)
_NONE = re.compile(r"^(?:none|dne|does\s*n[o']?t\s*exist|no\s*limit|ندارد|وجود\s*ندارد|نداره)$", re.IGNORECASE)
_EMPTY = re.compile(r"^(?:∅|\{\s*\}|ϕ|φ|empty(?:\s*set)?|تهی|مجموعه\s*تهی)$", re.IGNORECASE)
_ALL = re.compile(r"^(?:R|all(?:\s*real(?:\s*numbers)?)?|همه\s*(?:ی)?\s*اعداد(?:\s*حقیقی)?)$", re.IGNORECASE)


def clean(text: str) -> str:
    """One spelling: no invisible marks, ASCII digits and minus, ≤ ≥ ∪ ∞ for their ASCII stand-ins, single spaces."""
    text = strip_invisible(text or "").translate(_DIGITS).translate(_SIGNS)
    text = text.replace("‌", " ")
    text = re.sub(r"<=|=<", "≤", text)
    text = re.sub(r">=|=>", "≥", text)
    text = re.sub(r"!=|=/=|<>", "≠", text)
    text = re.sub(r"\s+(?:U|u|union|اجتماع)\s+", " ∪ ", text)
    text = re.sub(r"(?<=[\])])\s*[Uu]\s*(?=[\[(])", " ∪ ", text)
    # Spaces only: a line break separates two answers ("x = 2" and "x = 3" on two lines).
    return re.sub(r"[ \t]+", " ", text).strip()


def kind_of(question: Dict) -> str:
    return question.get("kind") or "value"


# ------------------------------------------------------------
# Numbers and the value kind
# ------------------------------------------------------------

def constant(text: str) -> float:
    """A number written as an expression without x: 3, -1/2, 2√3, π/6, 1e3. ValueError otherwise."""
    text = clean(text)
    if _POS_INF.match(text):
        return math.inf
    if _NEG_INF.match(text):
        return -math.inf
    expression = Expression(text)
    if expression.uses_x:
        raise ValueError("A number is needed here, not an expression in x.")
    value = expression(0.0)
    if not math.isfinite(value):
        raise ValueError("Not a finite number.")
    return value


def close(a: float, b: float) -> bool:
    if math.isinf(a) or math.isinf(b):
        return a == b
    return abs(a - b) <= TOLERANCE * max(1.0, abs(a), abs(b))


def _value(part: str):
    """One answer of the value kind: a special word, or its values at the sample points."""
    part = clean(part)
    if _POS_INF.match(part):
        return INF
    if _NEG_INF.match(part):
        return NEG_INF
    if _NONE.match(part):
        return NONE
    expression = Expression(part)
    return tuple(expression(point) for point in _ANSWER_SAMPLE_POINTS)


def _same(left, right) -> bool:
    if isinstance(left, str) or isinstance(right, str):
        return left == right
    return all(close(p, q) for p, q in zip(left, right))


def _multiset_match(expected: Sequence, given: Sequence, same) -> bool:
    if len(expected) != len(given):
        return False
    remaining = list(given)
    for item in expected:
        match = next((i for i, other in enumerate(remaining) if same(item, other)), None)
        if match is None:
            return False
        remaining.pop(match)
    return True


def _value_parts(text: str) -> List[str]:
    return _answer_parts(clean(text))


def value_readable(text: str) -> bool:
    parts = _value_parts(text)
    if not parts:
        return False
    try:
        for part in parts:
            _value(part)
    except ValueError:
        return False
    return True


def value_match(expected: str, given: str) -> bool:
    """Like answers_match, with ±∞ and "none" as values of their own."""
    expected_parts, given_parts = _value_parts(str(expected)), _value_parts(given)
    try:
        return _multiset_match([_value(p) for p in expected_parts], [_value(p) for p in given_parts], _same)
    except ValueError:
        return answers_match(str(expected), given)


# ------------------------------------------------------------
# Intervals
# ------------------------------------------------------------

# (low, low_closed, high, high_closed), low ≤ high; ends at ±∞ are open.
Interval = Tuple[float, bool, float, bool]
_ALL_INTERVALS: List[Interval] = [(-math.inf, False, math.inf, False)]
_BRACKETS = re.compile(r"^([\[(\]])\s*([^,]+?)\s*,\s*([^,]+?)\s*([\])\[])$")
_COMPARE = re.compile(r"(≤|≥|<|>|≠)")


def _normalise(intervals: List[Interval]) -> List[Interval]:
    """Sorted, merged, empty ones dropped; ±∞ ends open."""
    kept = []
    for low, low_closed, high, high_closed in intervals:
        low_closed = low_closed and math.isfinite(low)
        high_closed = high_closed and math.isfinite(high)
        if low > high or (close(low, high) and not (low_closed and high_closed)):
            continue
        kept.append((low, low_closed, high, high_closed))
    kept.sort(key=lambda item: (item[0], not item[1]))
    merged: List[Interval] = []
    for item in kept:
        if merged:
            low, low_closed, high, high_closed = merged[-1]
            touching = item[0] < high or (close(item[0], high) and (high_closed or item[1]))
            if touching:
                if close(item[2], high):
                    high_closed = high_closed or item[3]
                elif item[2] > high:
                    high, high_closed = item[2], item[3]
                merged[-1] = (low, low_closed, high, high_closed)
                continue
        merged.append(item)
    return merged


def _intersect(a: List[Interval], b: List[Interval]) -> List[Interval]:
    out = []
    for low1, lc1, high1, hc1 in a:
        for low2, lc2, high2, hc2 in b:
            if close(low1, low2):
                low, low_closed = low1, lc1 and lc2
            else:
                low, low_closed = (low1, lc1) if low1 > low2 else (low2, lc2)
            if close(high1, high2):
                high, high_closed = high1, hc1 and hc2
            else:
                high, high_closed = (high1, hc1) if high1 < high2 else (high2, hc2)
            out.append((low, low_closed, high, high_closed))
    return _normalise(out)


def _bracketed(text: str) -> List[Interval]:
    match = _BRACKETS.match(text)
    if not match:
        raise ValueError(f"Not an interval: {text!r}")
    opening, low, high, closing = match.groups()
    return _normalise([(constant(low), opening == "[", constant(high), closing == "]")])


def _inequality(text: str) -> List[Interval]:
    """x < 2, 2 > x, -1 < x ≤ 4, x ≠ 3: the numbers x may be."""
    pieces = [piece.strip() for piece in _COMPARE.split(text)]
    if len(pieces) not in (3, 5) or not any(piece.lower() == "x" for piece in pieces[::2]):
        raise ValueError(f"Not an inequality in x: {text!r}")
    result = _ALL_INTERVALS
    for i in range(1, len(pieces), 2):
        left, sign, right = pieces[i - 1], pieces[i], pieces[i + 1]
        if left.lower() == "x":
            number, sign = constant(right), sign
        elif right.lower() == "x":
            number = constant(left)
            sign = {"<": ">", ">": "<", "≤": "≥", "≥": "≤", "≠": "≠"}[sign]
        else:
            raise ValueError("Each comparison needs x on one side.")
        if sign == "<":
            part = [(-math.inf, False, number, False)]
        elif sign == "≤":
            part = [(-math.inf, False, number, True)]
        elif sign == ">":
            part = [(number, False, math.inf, False)]
        elif sign == "≥":
            part = [(number, True, math.inf, False)]
        else:
            part = [(-math.inf, False, number, False), (number, False, math.inf, False)]
        result = _intersect(result, part)
    return result


def intervals(text: str) -> List[Interval]:
    """The numbers an interval answer describes, normalised. ValueError when it can't be read."""
    text = clean(text)
    if not text:
        raise ValueError("Empty.")
    if _EMPTY.match(text):
        return []
    if _ALL.match(text):
        return list(_ALL_INTERVALS)
    union: List[Interval] = []
    for part in re.split(r"\s*(?:∪|\bor\b|\bیا\b)\s*", text, flags=re.IGNORECASE):
        if not part:
            raise ValueError("An empty part.")
        if part[0] in "[(]":
            union += _bracketed(part)
            continue
        both = _ALL_INTERVALS
        for condition in re.split(r"\s*(?:\band\b|\bو\b|&)\s*", part, flags=re.IGNORECASE):
            both = _intersect(both, _inequality(condition))
        union += both
    return _normalise(union)


def same_intervals(a: List[Interval], b: List[Interval]) -> bool:
    return len(a) == len(b) and all(
        close(x[0], y[0]) and x[1] == y[1] and close(x[2], y[2]) and x[3] == y[3] for x, y in zip(a, b))


# ------------------------------------------------------------
# Sets, points, angles
# ------------------------------------------------------------

def _member(text: str):
    """A set's member: a number by value, anything else as written (lower case, no spaces)."""
    try:
        return ("n", constant(text))
    except (ValueError, ZeroDivisionError, OverflowError):
        return ("s", re.sub(r"\s+", "", text).lower())


def members(text: str) -> List:
    text = clean(text)
    if _EMPTY.match(text):
        return []
    if text.startswith("{") and text.endswith("}"):
        text = text[1:-1]
    elif "{" in text or "}" in text:
        raise ValueError("Unbalanced braces.")
    parts = [part.strip() for part in text.split(",")]
    if not all(parts):
        raise ValueError("An empty member.")
    found: List = []
    for part in parts:
        member = _member(part)
        if not any(_same_member(member, other) for other in found):
            found.append(member)
    return found


def _same_member(a, b) -> bool:
    return a[0] == b[0] and (close(a[1], b[1]) if a[0] == "n" else a[1] == b[1])


def coordinates(text: str) -> List[float]:
    text = clean(text)
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1]
    parts = [part.strip() for part in text.split(",")]
    if len(parts) < 2 or not all(parts):
        raise ValueError("A point needs two or more coordinates.")
    return [constant(part) for part in parts]


_DEGREES = re.compile(r"^(.*?)\s*(?:°|deg(?:rees?)?|درجه)$", re.IGNORECASE)


def angles(text: str, unit: str = "rad") -> List[float]:
    """Angles in radians. 30° and π/6 are the same; a bare number is in the question's unit."""
    found = []
    for part in _answer_parts(clean(text)):
        degrees = _DEGREES.match(part)
        if degrees:
            found.append(math.radians(constant(degrees.group(1))))
        elif "π" in part or "pi" in part.lower() or unit != "deg":
            found.append(constant(part))
        else:
            found.append(math.radians(constant(part)))
    if not found:
        raise ValueError("No angle.")
    return found


# ------------------------------------------------------------
# One entry point for practice_flow
# ------------------------------------------------------------

def _parse(question: Dict, text: str):
    kind = kind_of(question)
    if kind == "interval":
        return intervals(text)
    if kind == "set":
        return members(text)
    if kind == "point":
        return coordinates(text)
    if kind == "angle":
        return angles(text, question.get("unit", "rad"))
    if kind == "choice":
        index = int(clean(text))
        if not 0 <= index < len(question["options"]):
            raise ValueError("No such option.")
        return index
    raise ValueError(f"Unknown kind: {kind!r}")


def readable(question: Dict, text: str) -> bool:
    """Whether the text can be read as an answer of the question's kind (unreadable text uses no try)."""
    if len(text or "") > MAX_ANSWER_LENGTH:
        return False
    if kind_of(question) == "value":
        return value_readable(text)
    try:
        _parse(question, text)
    except (ValueError, ZeroDivisionError, OverflowError, KeyError):
        return False
    return True


def correct(question: Dict, text: str) -> bool:
    """Whether a readable answer is right."""
    if len(text or "") > MAX_ANSWER_LENGTH:
        return False
    kind = kind_of(question)
    if kind == "value":
        return value_match(question["answer"], text)
    expected, given = _parse(question, str(question["answer"])), _parse(question, text)
    if kind == "interval":
        return same_intervals(expected, given)
    if kind == "set":
        return len(expected) == len(given) and all(any(_same_member(a, b) for b in given) for a in expected)
    if kind == "point":
        return len(expected) == len(given) and all(close(a, b) for a, b in zip(expected, given))
    if kind == "angle":
        return _multiset_match(expected, given, close)
    return expected == given


def count(question: Dict) -> int:
    """How many separate answers a value question has (for "two answers, separate them with a comma")."""
    return len(_value_parts(str(question["answer"]))) if kind_of(question) == "value" else 1


def example(question: Dict) -> Optional[str]:
    """How an answer could be written (None for a choice)."""
    kind = kind_of(question)
    if kind == "choice":
        return None
    return question.get("example") or EXAMPLES[kind]


def letter(lang: str, index: int) -> str:
    return LETTERS["fa" if lang == "fa" else "en"][index]


def typed_choice(text: str) -> Optional[str]:
    """An option typed in the chat ("2", "B", «۲», «ب)»), as the option's index ("1"), or None."""
    if len(text or "") > MAX_ANSWER_LENGTH:
        return None
    key = clean(text).strip().rstrip(")").strip().lower()
    index = _TYPED_OPTION.get(key)
    return None if index is None else str(index)
