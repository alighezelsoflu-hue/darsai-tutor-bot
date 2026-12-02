"""The owner's review page for a content batch (Mini App step 6): a self-contained HTML page, Persian first, made from
the code so it shows exactly what students will see.

    python -m scripts.review_page --out review.html --title "Batch 0" [--base develop] [--topics demo_choice,...]

It shows:
- every i18n text that is new or changed since --base (Persian, with the English under it);
- the content files' texts (modules/math/content) that are new since --base;
- one sample question per topic and difficulty (fixed seeds), with its options, figure, "how to write it", its answer
  and its solution, and each topic's lesson.

Without --topics it shows the demonstration questions (modules/math/demo.py). The page is published as an Artifact for
the owner, after the review session's pre-review.
"""

import argparse
import ast
import html
import os
import random
import subprocess
import sys
from pathlib import Path

# The page needs the code, not a bot: the test settings (a fake token, no database).
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "123456:REVIEW_PAGE")
os.environ.setdefault("WEBHOOK_URL", "https://example.com")
os.environ["DATABASE_URL"] = ""

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.i18n import STRINGS, t  # noqa: E402
from modules.math import answers, content, figures  # noqa: E402
from modules.math.demo import DEMO_MODULES  # noqa: E402
from modules.math.topics import generator  # noqa: E402

FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def esc(text) -> str:
    return html.escape(str(text), quote=True)


def old_strings(base: str, lang: str):
    source = subprocess.run(["git", "show", f"{base}:modules/i18n/{lang}.py"], cwd=ROOT, capture_output=True, text=True).stdout
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "STRINGS":
            return ast.literal_eval(node.value)
    return {}


def text_rows(base: str) -> str:
    old = old_strings(base, "fa")
    rows = []
    for key, persian in STRINGS["fa"].items():
        if old.get(key) == persian:
            continue
        before = f'<div class="was">پیش‌تر: {esc(old[key])}</div>' if key in old else ""
        rows.append(f'<li><code>{esc(key)}</code><div class="fa">{esc(persian)}</div>{before}'
                    f'<div class="en" dir="ltr">{esc(STRINGS["en"][key])}</div></li>')
    for path in sorted((ROOT / "modules" / "math" / "content").rglob("*.py")):
        if path.name == "__init__.py":
            continue
        if subprocess.run(["git", "cat-file", "-e", f"{base}:{path.relative_to(ROOT)}"], cwd=ROOT, capture_output=True).returncode == 0:
            continue
        texts = content.texts(path.stem)
        for name in texts["fa"]:
            rows.append(f'<li><code>@{esc(path.stem)}.{esc(name)}</code><div class="fa">{esc(texts["fa"][name])}</div>'
                        f'<div class="en" dir="ltr">{esc(texts["en"][name])}</div></li>')
    return f'<p class="note">{len(rows)} متن جدید یا تغییرکرده</p><ul class="texts">{"".join(rows)}</ul>'


def formula(lang: str, line: str) -> str:
    from modules.app_math import formula_text  # noqa: PLC0415 (after the settings above)
    return f'<div class="formula" dir="ltr">{esc(formula_text(lang, line))}</div>'


def figure_html(description) -> str:
    return f'<div class="figure">{figures.svg(figures.shapes(description))}</div>'


def question_html(lang: str, question) -> str:
    from modules.app_math import option_payload, steps_payload  # noqa: PLC0415
    parts = [f'<div class="strong">{esc(t(lang, "prompt." + question["prompt"]))}</div>']
    parts += [formula(lang, line) for line in question["formula"]]
    if question.get("figure"):
        parts.append(figure_html(question["figure"]))
    kind = answers.kind_of(question)
    if kind == "choice":
        parts.append(f'<div class="hint">{esc(t(lang, "practice.pick"))}</div>')
        for index, option in enumerate(question["options"]):
            shown = option_payload(lang, index, option)
            right = index == int(question["answer"])
            body = (f'<div class="formula" dir="ltr">{esc(shown["formula"])}</div>' if "formula" in shown
                    else figure_html(option["figure"]) if "figure" in option else esc(shown.get("text", "")))
            why = "" if right else f'<div class="why">{esc(t(lang, option["why"][0], **option["why"][1]))}</div>'
            parts.append(f'<div class="option{" right" if right else ""}"><span class="label">{esc(shown["label"])}</span>'
                         f'<div class="grow">{body}{why}</div></div>')
    else:
        hint = question.get("format") or kind
        if hint != "value":
            from modules.math.practice_flow import answer_example  # noqa: PLC0415
            parts.append(f'<div class="hint">{esc(t(lang, "practice.format." + hint))}</div>{formula(lang, answer_example(question))}')
        parts.append(f'<div class="answer">{esc(t(lang, "practice.solution"))[:-1]}: {formula(lang, question["answer"].replace("inf", "∞").replace(" U ", " ∪ "))}</div>')
    steps = "".join(f'<li><div>{esc(step["text"])}</div><div class="formula" dir="ltr">{esc(step["formula"])}</div></li>'
                    for step in steps_payload(lang, question["steps"]))
    parts.append(f'<div class="strong">{esc(t(lang, "practice.solution"))}</div><ol class="steps">{steps}</ol>')
    return "".join(parts)


def lesson_html(lang: str, topic: str) -> str:
    from modules.app_math import example_payload, lesson_block  # noqa: PLC0415
    lesson = generator(topic).lesson()
    if not lesson["intro"]:
        return ""
    parts = []
    for block in lesson["intro"]:
        shown = lesson_block(lang, block)
        parts.append(f'<p>{esc(shown["text"])}</p>' + (f'<div class="formula" dir="ltr">{esc(shown["formula"])}</div>' if shown["formula"] else "")
                     + (figure_html(block[3]) if len(block) > 3 and block[3] else ""))
    for example in lesson.get("examples") or [lesson["example"]]:
        shown = example_payload(lang, example)
        steps = "".join(f'<li><div>{esc(s["text"])}</div><div class="formula" dir="ltr">{esc(s["formula"])}</div></li>' for s in shown["steps"])
        parts.append(f'<div class="example"><div class="strong">{esc(shown["title"])} {esc(shown["prompt"])}</div>'
                     + "".join(f'<div class="formula" dir="ltr">{esc(line)}</div>' for line in shown["formula"])
                     + (figure_html(example["figure"]) if example.get("figure") else "") + f'<ol class="steps">{steps}</ol></div>')
    return "".join(parts)


def topic_html(topic: str) -> str:
    from modules.math.curriculum import topic_name  # noqa: PLC0415
    cards = []
    seen = set()
    for difficulty in ("easy", "medium", "hard"):
        random.seed(f"review/{topic}/{difficulty}")
        question = generator(topic).practice(difficulty)
        if question["difficulty"] in seen:
            continue
        seen.add(question["difficulty"])
        cards.append(f'<section class="card"><div class="badge">{esc(t("fa", "difficulty." + question["difficulty"]))}</div>'
                     f'<div class="fa-block">{question_html("fa", question)}</div>'
                     f'<details><summary>English</summary><div dir="ltr">{question_html("en", question)}</div></details></section>')
    lesson = lesson_html("fa", topic)
    if lesson:
        cards.append(f'<section class="card lesson"><div class="badge">درسنامه</div>{lesson}'
                     f'<details><summary>English</summary><div dir="ltr">{lesson_html("en", topic)}</div></details></section>')
    return f'<section class="topic"><h2>{esc(topic_name("fa", topic))}</h2><p class="en" dir="ltr">{esc(topic_name("en", topic))} · <code>{esc(topic)}</code></p>{"".join(cards)}</section>'


STYLE = """
:root { --page:#F4F6FB; --surface:#FFFFFF; --line:#E6E9F4; --ink:#121530; --muted:#565C78; --accent:#4F46E5;
  --accent-ink:#3730A3; --navy:#13205A; --gold:#F5B544; --ok:#DCFCE7; --ok-ink:#14532D; --warn:#FEF6E6; --warn-ink:#6B3A06;
  --font:"Vazirmatn", Tahoma, sans-serif; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --page:#0B1230; --surface:#141C40; --line:#24306A;
  --ink:#EEF0FF; --muted:#A3A9C9; --accent:#A5B4FC; --accent-ink:#C7D2FE; --ok:#123524; --ok-ink:#86EFAC; --warn:#3A2A0A;
  --warn-ink:#F5D08A; color-scheme: dark; } }
:root[data-theme="dark"] { --page:#0B1230; --surface:#141C40; --line:#24306A; --ink:#EEF0FF; --muted:#A3A9C9; --accent:#A5B4FC;
  --accent-ink:#C7D2FE; --ok:#123524; --ok-ink:#86EFAC; --warn:#3A2A0A; --warn-ink:#F5D08A; color-scheme: dark; }
body { background: var(--page); color: var(--ink); font-family: var(--font); font-size: 15px; line-height: 1.8; }
.wrap { max-width: 760px; margin: 0 auto; padding-left: max(16px, env(safe-area-inset-left, 0px));
  padding-right: max(16px, env(safe-area-inset-right, 0px)); padding-block: 0 48px; }
.hero { background: var(--navy); color: #FFFFFF; margin-top: calc(-1 * env(safe-area-inset-top, 0px));
  padding-top: calc(env(safe-area-inset-top, 0px) + 24px); padding-bottom: 24px; }
.hero h1 { margin: 0; font-size: 24px; } .hero p { color: #C9D0F5; margin: 8px 0 0; max-width: 62ch; }
h2 { font-size: 19px; margin: 28px 0 0; color: var(--accent-ink); }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 12px 14px; margin: 12px 0 0; }
.formula { background: var(--page); border-radius: 10px; padding: 4px 10px; margin: 6px 0; text-align: center;
  font-family: "Times New Roman", serif; font-size: 17px; }
.figure svg { display: block; max-width: 100%; height: auto; margin: 8px auto; background: #FFFFFF; border-radius: 10px; }
.option { display: flex; gap: 10px; align-items: center; border: 1px solid var(--line); border-radius: 12px; padding: 6px 10px; margin: 6px 0; }
.option.right { border: 2px solid #22C55E; } .label { font-weight: 800; min-width: 22px; text-align: center; }
.grow { flex: 1; min-width: 0; } .why { font-size: 13px; color: var(--muted); }
.hint, .note, .en, .was { color: var(--muted); font-size: 13px; } .strong { font-weight: 700; }
.badge { display: inline-block; background: var(--warn); color: var(--warn-ink); border-radius: 999px; padding: 0 10px; font-size: 12px; }
.steps { padding-inline-start: 20px; } .example { border-top: 1px solid var(--line); margin-top: 10px; padding-top: 8px; }
.texts { list-style: none; padding: 0; } .texts li { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 8px 12px; margin: 8px 0; }
.texts .fa { font-weight: 600; white-space: pre-line; } .texts .en { white-space: pre-line; }
code { font-size: 11px; color: var(--muted); } details { margin-top: 8px; } summary { cursor: pointer; color: var(--accent-ink); font-size: 13px; }
"""


def page(title: str, intro: str, base: str, topics) -> str:
    return f"""<title>{esc(title)}</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;600;800&display=swap">
<style>{STYLE}</style>
<div dir="rtl" lang="fa">
<header class="hero"><div class="wrap"><h1>{esc(title)}</h1><p>{esc(intro)}</p></div></header>
<main class="wrap">
<h2>متن‌های جدید و تغییرکرده</h2>{text_rows(base)}
<h2>سؤال‌های نمونه</h2>{"".join(topic_html(topic) for topic in topics)}
</main></div>"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--intro", default="")
    parser.add_argument("--base", default="develop")
    parser.add_argument("--topics", default="")
    args = parser.parse_args()
    topics = [topic for topic in args.topics.split(",") if topic] or list(DEMO_MODULES)
    Path(args.out).write_text(page(args.title, args.intro, args.base, topics), encoding="utf-8")
    print(f"Wrote {args.out}: {len(topics)} topics")


if __name__ == "__main__":
    main()
