"""A figure (figures.shapes) as a PNG for the chat, drawn by Pillow from the same shapes the app draws as an SVG.
Imported only when a figure is sent (Pillow is already used by plot.py)."""

from io import BytesIO
from typing import Dict

from PIL import Image, ImageDraw, ImageFont

from .figures import mapper

SCALE = 2  # twice the app's size, so it stays sharp on a phone
INK, MAIN, AXIS, FILL, TICK = (19, 32, 90), (79, 70, 229), (148, 163, 184), (199, 210, 254), (86, 92, 120)
FONTS = ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf")


def load_font(size: int) -> ImageFont.FreeTypeFont:
    """A bold font at that size: DejaVu or Arial when the server has one, else Pillow's own (FreeType) at that size
    (plot.load_font's fallback is a tiny bitmap font)."""
    for path in FONTS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _number(value: float) -> str:
    return (str(int(value)) if float(value).is_integer() else f"{value:g}").replace("-", "−")


def _dashed(draw: ImageDraw.ImageDraw, start, end, colour, width: int) -> None:
    (x1, y1), (x2, y2) = start, end
    length = max(1.0, ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5)
    pieces = int(length // (9 * SCALE))
    for i in range(0, pieces + 1, 2):
        a, b = i / (pieces + 1), min(1.0, (i + 1) / (pieces + 1))
        draw.line([(x1 + (x2 - x1) * a, y1 + (y2 - y1) * a), (x1 + (x2 - x1) * b, y1 + (y2 - y1) * b)], fill=colour, width=width)


def png(figure: Dict) -> BytesIO:
    width, height = figure["size"]
    image = Image.new("RGB", (width * SCALE, height * SCALE), "white")
    draw = ImageDraw.Draw(image)
    at = mapper(figure, SCALE)
    font = load_font(12 * SCALE)
    xmin, xmax, ymin, ymax = figure["box"]
    if figure["axes"]:
        if ymin <= 0 <= ymax:
            draw.line([at((xmin, 0)), at((xmax, 0))], fill=AXIS, width=SCALE)
        if xmin <= 0 <= xmax:
            draw.line([at((0, ymin)), at((0, ymax))], fill=AXIS, width=SCALE)
        ticks, small = figure.get("ticks") or {"x": [], "y": []}, load_font(10 * SCALE)
        zero_x, zero_y = at((0, 0))
        for x in ticks["x"]:
            draw.text((at((x, 0))[0], min(height * SCALE - 2, max(12 * SCALE, zero_y + 12 * SCALE))), _number(x),
                      fill=TICK, font=small, anchor="ms")
        for y in ticks["y"]:
            draw.text((max(10 * SCALE, min(width * SCALE - 10 * SCALE, zero_x - 4 * SCALE)), at((0, y))[1] + 4 * SCALE),
                      _number(y), fill=TICK, font=small, anchor="rs")
    for shape in figure["shapes"]:
        kind = shape["t"]
        if kind in ("path", "poly"):
            points = [at(point) for point in shape["points"]]
            if kind == "poly":
                draw.polygon(points, fill=FILL if shape.get("fill") else None, outline=INK, width=2 * SCALE)
            elif shape.get("dash"):
                for start, end in zip(points, points[1:]):
                    _dashed(draw, start, end, INK, 2 * SCALE)
            else:
                draw.line(points, fill=MAIN if shape.get("main") else INK, width=2 * SCALE, joint="curve")
        elif kind == "circle":
            (cx, cy), (ex, _) = at(shape["c"]), at((shape["c"][0] + shape["r"], shape["c"][1]))
            radius = abs(ex - cx)
            draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], outline=INK, width=2 * SCALE)
        elif kind == "dot":
            x, y = at(shape["at"])
            draw.ellipse([x - 3.5 * SCALE, y - 3.5 * SCALE, x + 3.5 * SCALE, y + 3.5 * SCALE], fill=INK)
        elif kind == "text":
            x, y = at(shape["at"])
            if shape.get("near"):
                x, y = x + 6 * SCALE, y - 6 * SCALE
            draw.text((x, y), shape["text"], fill=INK, font=font, anchor="ms")
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    output.seek(0)
    return output


def grid(figures, labels: str) -> BytesIO:
    """Four option figures in a 2 × 2 grid, each with its label (A–D, or 1–4 for Persian) in its top corner."""
    pictures = []
    for figure in figures:
        picture = png(figure)
        pictures.append(Image.open(picture).convert("RGB"))
    cell_width, cell_height = max(p.width for p in pictures), max(p.height for p in pictures)
    gap = 8 * SCALE
    image = Image.new("RGB", (2 * cell_width + gap, 2 * cell_height + gap), (226, 232, 240))
    draw = ImageDraw.Draw(image)
    font = load_font(18 * SCALE)
    for index, picture in enumerate(pictures):
        left, top = (index % 2) * (cell_width + gap), (index // 2) * (cell_height + gap)
        image.paste(picture, (left, top))
        draw.text((left + 10 * SCALE, top + 6 * SCALE), labels[index], fill=MAIN, font=font, anchor="la")
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    output.seek(0)
    return output
