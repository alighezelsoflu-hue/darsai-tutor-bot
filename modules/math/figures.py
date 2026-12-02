"""Figures (Mini App step 6, batch 0): the picture a question or a lesson needs (a graph, a triangle with its angles,
a circle, a bar chart), described once and drawn two ways from the same shapes: an SVG in the app
(webapp/sections/figures.js) and a PNG in the chat (figure_png.py). The page never evaluates anything.

A description (stored with the question, so it survives a JSON round trip):
    {"items": [...], "box": [xmin, xmax, ymin, ymax] (optional: from the items), "axes": true, "grid": false,
     "equal": true (the same scale on both axes: geometry)}
Each item is one of:
    {"function": "x^2 - 1", "from": -3, "to": 3}     sampled into a curve, with gaps where it isn't defined
    {"segment": [[x1, y1], [x2, y2]], "dash": true}
    {"polygon": [[x, y], ...], "fill": true}
    {"circle": [cx, cy], "r": 2}
    {"arc": [cx, cy], "r": 0.6, "from": 0, "to": 60}  degrees, counter-clockwise (an angle's mark)
    {"point": [x, y], "label": "A"}
    {"label": "30°", "at": [x, y]}
    {"vline": 2}, {"hline": -1}                       dashed lines across the box (asymptotes)
    {"bars": [["A", 3], ["B", 5], ...]}               a bar chart, the labels under the bars
Labels are Latin letters, digits and a few symbols (LABEL): Pillow can't shape Persian, and Persian words stay in the
question's text.

No Telegram and no web objects.
"""

import math
import re
from typing import Dict, Iterable, List, Optional

from .shared import Expression

LABEL = re.compile(r"^[A-Za-z0-9°'′+\-−=().,/ ]{1,12}$")
SAMPLES = 160
WIDTH = 320          # the drawing's width in CSS pixels (the app scales it to the screen)
MARGIN = 14
MAX_HEIGHT = 360
GRAPH_HEIGHT = 220


def _round(value: float) -> float:
    return float(f"{value:.4g}")


def _point(pair) -> List[float]:
    x, y = pair
    return [_round(float(x)), _round(float(y))]


def _label(text: str) -> str:
    text = str(text)
    if not LABEL.match(text):
        raise ValueError(f"A figure label must be Latin letters, digits or symbols: {text!r}")
    return text.replace("-", "−")


def _sample(item: Dict, ylimit: Optional[float]) -> List[List[List[float]]]:
    """A function as curves: points where it is defined (and not huge), split at the gaps."""
    expression = Expression(item["function"])
    start, end = float(item["from"]), float(item["to"])
    curves: List[List[List[float]]] = [[]]
    for i in range(SAMPLES + 1):
        x = start + (end - start) * i / SAMPLES
        try:
            y = expression(x)
        except (ValueError, ZeroDivisionError, OverflowError):
            y = math.nan
        if not math.isfinite(y) or (ylimit is not None and abs(y) > ylimit):
            if curves[-1]:
                curves.append([])
            continue
        curves[-1].append(_point((x, y)))
    return [curve for curve in curves if len(curve) > 1]


def _coordinates(items: Iterable[Dict]) -> List[List[float]]:
    found = []
    for item in items:
        if "segment" in item:
            found += item["segment"]
        elif "polygon" in item:
            found += item["polygon"]
        elif "circle" in item:
            cx, cy = item["circle"]
            found += [[cx - item["r"], cy - item["r"]], [cx + item["r"], cy + item["r"]]]
        elif "point" in item:
            found.append(item["point"])
        elif "label" in item and "at" in item:
            found.append(item["at"])
        elif "function" in item:
            found += [[item["from"], 0], [item["to"], 0]]
    return found


def nice_step(span: float) -> float:
    """A round step (1, 2 or 5 × 10ⁿ) for about five ticks."""
    raw = span / 5 if span > 0 else 1
    power = 10 ** math.floor(math.log10(raw))
    return next(step * power for step in (1, 2, 5, 10) if step * power >= raw)


def ticks(low: float, high: float) -> List[float]:
    step = nice_step(high - low)
    first = math.ceil(low / step) * step
    return [_round(first + i * step) for i in range(int((high - first) / step + 1e-9) + 1) if abs(first + i * step) > step / 1e6]


def shapes(description: Dict) -> Dict:
    """The figure as plain shapes in its own coordinates (y up), with its box and how big to draw it."""
    items = description["items"]
    bars = next((item["bars"] for item in items if "bars" in item), None)
    if bars:
        return _bar_chart(bars)
    box = description.get("box")
    if box is None:
        points = _coordinates(items)
        xs, ys = [p[0] for p in points] or [-1, 1], [p[1] for p in points] or [-1, 1]
        functions = [item for item in items if "function" in item]
        for item in functions:
            ys += [y for curve in _sample(item, None) for _, y in curve]
        xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
        if functions:  # a graph: keep wild values (near an asymptote) from flattening it
            ys_sorted = sorted(ys)
            ymin, ymax = ys_sorted[len(ys) // 20], ys_sorted[-1 - len(ys) // 20]
        pad_x, pad_y = (xmax - xmin) * 0.08 or 1, (ymax - ymin) * 0.08 or 1
        box = [xmin - pad_x, xmax + pad_x, ymin - pad_y, ymax + pad_y]
    xmin, xmax, ymin, ymax = (_round(v) for v in box)
    out: List[Dict] = []
    for item in items:
        if "function" in item:
            limit = 4 * max(abs(ymin), abs(ymax), 1)
            out += [{"t": "path", "points": curve, "main": True} for curve in _sample(item, limit)]
        elif "segment" in item:
            out.append({"t": "path", "points": [_point(p) for p in item["segment"]], "dash": bool(item.get("dash"))})
        elif "polygon" in item:
            out.append({"t": "poly", "points": [_point(p) for p in item["polygon"]], "fill": bool(item.get("fill"))})
        elif "circle" in item:
            out.append({"t": "circle", "c": _point(item["circle"]), "r": _round(item["r"])})
        elif "arc" in item:
            cx, cy = item["arc"]
            start, end = math.radians(item["from"]), math.radians(item["to"])
            steps = max(4, int(abs(end - start) / 0.1))
            out.append({"t": "path", "points": [_point((cx + item["r"] * math.cos(start + (end - start) * i / steps),
                                                        cy + item["r"] * math.sin(start + (end - start) * i / steps)))
                                                for i in range(steps + 1)]})
        elif "point" in item:
            out.append({"t": "dot", "at": _point(item["point"])})
            if item.get("label"):
                out.append({"t": "text", "at": _point(item["point"]), "text": _label(item["label"]), "near": True})
        elif "label" in item:
            out.append({"t": "text", "at": _point(item["at"]), "text": _label(item["label"])})
        elif "vline" in item:
            out.append({"t": "path", "points": [[_round(item["vline"]), ymin], [_round(item["vline"]), ymax]], "dash": True})
        elif "hline" in item:
            out.append({"t": "path", "points": [[xmin, _round(item["hline"])], [xmax, _round(item["hline"])]], "dash": True})
        else:
            raise ValueError(f"Unknown figure item: {item!r}")
    equal = bool(description.get("equal"))
    axes = description.get("axes", not equal)
    return {
        "box": [xmin, xmax, ymin, ymax],
        "size": _size(xmin, xmax, ymin, ymax, equal),
        "axes": axes,
        "grid": bool(description.get("grid")),
        "ticks": {"x": ticks(xmin, xmax), "y": ticks(ymin, ymax)} if axes else None,
        "shapes": out,
    }


def _size(xmin: float, xmax: float, ymin: float, ymax: float, equal: bool) -> List[int]:
    if not equal:
        return [WIDTH, GRAPH_HEIGHT]
    scale = (WIDTH - 2 * MARGIN) / (xmax - xmin)
    return [WIDTH, int(min(MAX_HEIGHT, (ymax - ymin) * scale + 2 * MARGIN))]


def _bar_chart(bars: List) -> Dict:
    top = max(value for _, value in bars)
    out: List[Dict] = []
    for i, (label, value) in enumerate(bars):
        left = i + 0.2
        out.append({"t": "poly", "points": [[left, 0], [left + 0.6, 0], [left + 0.6, value], [left, value]], "fill": True})
        out.append({"t": "text", "at": [left + 0.3, -top * 0.08], "text": _label(label)})
    box = [-0.2, len(bars) + 0.2, -top * 0.15, top * 1.1]
    return {"box": [_round(v) for v in box], "size": [WIDTH, GRAPH_HEIGHT], "axes": True, "grid": False,
            "ticks": {"x": [], "y": ticks(0, top)}, "shapes": out}


# ------------------------------------------------------------
# Drawing coordinates (shared by the SVG here and the PNG in figure_png.py; figures.js does the same)
# ------------------------------------------------------------

def mapper(figure: Dict, scale: float = 1.0):
    """A function from figure coordinates to pixels (y down), for a drawing scale times the figure's size."""
    xmin, xmax, ymin, ymax = figure["box"]
    width, height = figure["size"]
    sx = (width - 2 * MARGIN) / (xmax - xmin)
    sy = (height - 2 * MARGIN) / (ymax - ymin)

    def to_pixels(point):
        x, y = point
        return ((MARGIN + (x - xmin) * sx) * scale, (MARGIN + (ymax - y) * sy) * scale)
    return to_pixels


def svg(figure: Dict) -> str:
    """The figure as an SVG document (the review page; the app draws its own from the same shapes)."""
    width, height = figure["size"]
    at = mapper(figure)
    xmin, xmax, ymin, ymax = figure["box"]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
             f'font-family="sans-serif" font-size="12">']
    if figure["axes"]:
        if ymin <= 0 <= ymax:
            (x1, y), (x2, _) = at((xmin, 0)), at((xmax, 0))
            parts.append(f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" stroke="#94A3B8"/>')
        if xmin <= 0 <= xmax:
            (x, y1), (_, y2) = at((0, ymin)), at((0, ymax))
            parts.append(f'<line x1="{x:.1f}" y1="{y1:.1f}" x2="{x:.1f}" y2="{y2:.1f}" stroke="#94A3B8"/>')
    for shape in figure["shapes"]:
        if shape["t"] in ("path", "poly"):
            points = " ".join(f"{x:.1f},{y:.1f}" for x, y in map(at, shape["points"]))
            tag = "polygon" if shape["t"] == "poly" else "polyline"
            fill = "#C7D2FE" if shape.get("fill") else "none"
            dash = ' stroke-dasharray="5 4"' if shape.get("dash") else ""
            stroke = "#4F46E5" if shape.get("main") else "#13205A"
            parts.append(f'<{tag} points="{points}" fill="{fill}" stroke="{stroke}" stroke-width="2"{dash}/>')
        elif shape["t"] == "circle":
            (cx, cy), (ex, _) = at(shape["c"]), at((shape["c"][0] + shape["r"], shape["c"][1]))
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{abs(ex - cx):.1f}" fill="none" stroke="#13205A" stroke-width="2"/>')
        elif shape["t"] == "dot":
            x, y = at(shape["at"])
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#13205A"/>')
        elif shape["t"] == "text":
            x, y = at(shape["at"])
            if shape.get("near"):
                x, y = x + 6, y - 6
            text = shape["text"].replace("&", "&amp;").replace("<", "&lt;")
            parts.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" fill="#121530">{text}</text>')
    parts.append("</svg>")
    return "".join(parts)
