"""Lesson and question-bank texts, one file per topic with both languages side by side (Mini App step 6).

Generic texts (a step's instruction, a prompt, a mistake: step.*, prompt.*, mistake.*) stay in modules/i18n, where
every topic reuses them. A topic's own texts (its lesson's paragraphs, its multiple-choice bank) live in
modules/math/content/<book>/<topic>.py (the book of the topic's first place in the curriculum map; demo.py's in
content/demo/), as:

    TEXTS = {"en": {"idea": "...", ...}, "fa": {"idea": "...", ...}}

and are named "@<topic>.<name>" wherever an i18n key could be (a lesson's intro block, an option's text). The same
Persian rules apply as in i18n (formulas on their own lines, positive step params, a left-to-right mark before a
/command, no «·» next to a digit), and the i18n tests run over these files too (tests/test_content.py).

Each topic's file is imported the first time it is used and then kept (importlib), so the 268 files aren't imported at
startup. No Telegram and no web objects.
"""

import importlib
from functools import lru_cache
from types import ModuleType
from typing import Dict

from modules.i18n import t


def folder(topic: str) -> str:
    """The content folder of a topic: its first book's id (demonstration questions: "demo")."""
    if topic.startswith("demo_"):
        return "demo"
    from modules.math import curriculum  # noqa: PLC0415 (imported when a text is needed, not at startup)
    return curriculum.chapter_book(curriculum.PLACES[topic][0]).id


@lru_cache(maxsize=None)
def module(topic: str) -> ModuleType:
    return importlib.import_module(f"{__name__}.{folder(topic)}.{topic}")


def texts(topic: str) -> Dict[str, Dict[str, str]]:
    return module(topic).TEXTS


def text(lang: str, topic: str, name: str, **params) -> str:
    """One of a topic's texts, falling back to English like t()."""
    all_texts = texts(topic)
    value = all_texts.get(lang, {}).get(name)
    if value is None:
        value = all_texts["en"][name]
    return value.format(**params) if params else value


def say(lang: str, key: str, params: Dict = None) -> str:
    """A text by its key: "@<topic>.<name>" from the topic's content file, anything else from i18n."""
    params = params or {}
    if key.startswith("@"):
        topic, _, name = key[1:].partition(".")
        return text(lang, topic, name, **params)
    return t(lang, key, **params)
