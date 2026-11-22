from __future__ import annotations

import math
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CANVAS = (1024, 1024)
ZONES = {
    "overlay": (0.10, 0.11, 0.82, 0.29),
    "replacement": (0.10, 0.13, 0.82, 0.70),
    "fusion": (0.10, 0.13, 0.82, 0.70),
}
FONT_CANDIDATES = [Path.home() / ".local/share/fonts/NotoSansCJKsc-Regular.otf",
                   Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")]


@lru_cache(maxsize=None)
def font_path() -> str:
    for path in FONT_CANDIDATES:
        if path.exists():
            return str(path)
    try:
        found = subprocess.run(["fc-match", "-f", "%{file}", ":lang=zh"], capture_output=True, text=True, check=True).stdout
        if found:
            return found
    except (OSError, subprocess.CalledProcessError):
        pass
    raise RuntimeError("No CJK font found for chart labels.")


@lru_cache(maxsize=None)
def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(font_path(), size)


def zone_px(route: str, size: tuple[int, int] = CANVAS) -> tuple[int, int, int, int]:
    x, y, w, h = ZONES[route]
    return round(x * size[0]), round(y * size[1]), round(w * size[0]), round(h * size[1])


def nice_ceiling(value: float) -> float:
    if value <= 0:
        raise ValueError("nice_ceiling needs a positive value")
    exponent = math.floor(math.log10(value))
    for step in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if step * 10 ** exponent >= value - 1e-12:
            return step * 10 ** exponent
    return 10 ** (exponent + 1)


def format_value(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".") if value < 100 else f"{value:.0f}"


def layout(facts: dict, chart_type: str, zone: tuple[int, int, int, int]) -> dict:
    x0, y0, width, height = zone
    values = facts["values"]
    top_value = nice_ceiling(max(values) * 1.08)
    ppu = height / top_value
    baseline = y0 + height
    count = len(values)
    marks = []
    if chart_type in ("line", "area"):
        if facts["kind"] != "time":
            raise ValueError("line/area charts need time data")
        xs = [float(label) for label in facts["labels"]]
        pad = width * 0.05
        span = (xs[-1] - xs[0]) or 1.0
        for label, value, x in zip(facts["labels"], values, xs):
            cx = x0 + pad + (x - xs[0]) / span * (width - 2 * pad)
            marks.append({"label": label, "value": value, "cx": cx, "top_y": baseline - value * ppu})
    elif chart_type == "bar":
        slot = width / count
        bar = slot * 0.62
        for index, (label, value) in enumerate(zip(facts["labels"], values)):
            cx = x0 + slot * (index + 0.5)
            marks.append({"label": label, "value": value, "cx": cx, "x0": cx - bar / 2, "x1": cx + bar / 2,
                          "top_y": baseline - value * ppu})
    else:
        raise ValueError(f"Unknown chart type {chart_type}")
    return {"chart_type": chart_type, "zone": list(zone), "baseline": baseline, "ppu": ppu,
            "top_value": top_value, "marks": marks}


def value_from_y(geometry: dict, y: float) -> float:
    return (geometry["baseline"] - y) / geometry["ppu"]


def halo_for(ink: tuple[int, int, int]) -> tuple[int, int, int]:
    return (255, 255, 255) if sum(ink) < 384 else (20, 20, 20)


def draw_layer(geometry: dict, unit: str, ink: tuple[int, int, int], size: tuple[int, int] = CANVAS, *,
               marks: bool = True, dots: bool = False, note: str | None = None) -> Image.Image:
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    halo = halo_for(ink)
    x0, y0, width, _ = geometry["zone"]
    baseline = geometry["baseline"]
    label_font, value_font, unit_font = font(26), font(28), font(24)
    draw.line([(x0, baseline), (x0 + width, baseline)], fill=ink + (255,), width=3)
    points = [(mark["cx"], mark["top_y"]) for mark in geometry["marks"]]
    if marks and geometry["chart_type"] == "line":
        draw.line(points, fill=ink + (255,), width=7, joint="curve")
    if marks and geometry["chart_type"] == "bar":
        for mark in geometry["marks"]:
            draw.rectangle([mark["x0"], mark["top_y"], mark["x1"], baseline], fill=ink + (255,))
    if (marks and geometry["chart_type"] == "line") or dots:
        for cx, cy in points:
            draw.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=ink + (255,), outline=halo + (255,), width=2)
    for mark in geometry["marks"]:
        draw.text((mark["cx"], baseline + 12), mark["label"], font=label_font, fill=ink + (255,), anchor="mt",
                  stroke_width=3, stroke_fill=halo + (255,))
        draw.text((mark["cx"], mark["top_y"] - 14), format_value(mark["value"]), font=value_font, fill=ink + (255,),
                  anchor="mb", stroke_width=3, stroke_fill=halo + (255,))
    draw.text((x0, y0 - 72), f"单位：{unit}", font=unit_font, fill=ink + (255,), anchor="lt",
              stroke_width=3, stroke_fill=halo + (255,))
    if note:
        draw.text((x0, y0 - 40), note, font=unit_font, fill=ink + (255,), anchor="lt",
                  stroke_width=3, stroke_fill=halo + (255,))
    return layer
