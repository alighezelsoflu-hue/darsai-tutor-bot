"""🧮 Solve's result, shared by the chat (modules/ui/tools.py) and the Mini App (modules/app_tools.py). No Telegram.

solve_result() returns what to show as a list of parts, each either a text (an i18n key) or formula lines, plus the
English summary the tutor gets for 🧑‍🏫 Explain step by step (None: nothing to explain). The chat and the app format
the parts their own way (the chat: formulas as Telegram lines; the app: finished text in boxes).
"""

from typing import Dict, List, Optional

from .shared import SolveError, UnsupportedEquation, nice, solve_equation

SOLVE_EXAMPLES = ["2x + 5 = 17", "x^2 - 5x + 6 = 0"]
# Solver problems that are about how the equation is written: no "Explain", but an example ("": none).
SOLVE_ERROR_EXAMPLES = {"two_equals": "", "needs_equals": "2x + 5 = 17", "empty_side": "", "no_x": "3*4 + 2"}


def text(key: str) -> Dict:
    return {"text": key}


def formulas(lines: List[str], copy: bool = False) -> Dict:
    """Formula lines. copy: the chat sends them as code, one tap copies a line (examples to send back)."""
    return {"formulas": lines, "copy": copy}


def solve_result(equation: str) -> Dict:
    """{"parts": [...], "report": English summary or None}. report is None when there's nothing to explain."""
    try:
        result = solve_equation(equation)
    except UnsupportedEquation:
        return {"parts": [text("solve.unsupported")], "report": "The bot's solver only handles linear and quadratic equations."}
    except SolveError as error:
        if error.code not in SOLVE_ERROR_EXAMPLES:
            return {"parts": [text(f"solve.error.{error.code}")], "report": str(error)}
        example = SOLVE_ERROR_EXAMPLES[error.code]
        parts = [text(f"solve.error.{error.code}")] + ([formulas([example], copy=True)] if example else [])
        return {"parts": parts, "report": None}
    except ValueError:
        return {"parts": [text("solve.unreadable"), formulas(SOLVE_EXAMPLES[:1], copy=True)], "report": None}

    if result["type"] == "arithmetic":
        value = nice(result["result"])
        return {"parts": [text("solve.result"), formulas([f"{equation} = {value}"])], "report": f"Result: {value}"}
    solutions = [f"x = {nice(v)}" for v in result["solutions"]]
    if result["type"] == "linear":
        return {"parts": [text("solve.solution"), formulas(solutions)], "report": "Linear equation: " + ", ".join(solutions)}
    discriminant = nice(result["discriminant"])
    parts = [text("solve.discriminant"), formulas([f"Δ = b^2 - 4ac = {discriminant}"])]
    if solutions:
        parts += [text("solve.solutions" if len(solutions) > 1 else "solve.solution"), formulas([", ".join(solutions)])]
        report = f"Quadratic equation. Discriminant = {discriminant}. Solutions: {', '.join(solutions)}"
    else:
        parts.append(text("solve.no_real"))
        report = f"Quadratic equation. Discriminant = {discriminant}. No real solutions."
    return {"parts": parts, "report": report}


def explain_question(equation: str, report: str) -> str:
    """What the tutor is asked for 🧑‍🏫 Explain step by step (saved in the tutor's memory like a question)."""
    return f"Explain this math solution step by step. Problem: {equation}\nResult:\n{report}"


EXPLAIN_PREFIX = "Explain this math solution step by step. Problem: "


def explained_equation(question: str) -> Optional[str]:
    """The equation of a saved Explain question (the Mini App shows it as "🧑‍🏫 Explain step by step: <equation>")."""
    if not question.startswith(EXPLAIN_PREFIX):
        return None
    return question[len(EXPLAIN_PREFIX):].split("\n", 1)[0].strip() or None
