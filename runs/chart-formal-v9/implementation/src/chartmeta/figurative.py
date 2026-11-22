from __future__ import annotations

import math

from PIL import Image, ImageDraw

from .charts import font

CANVAS = (1024, 1536)
LAYOUTS = ("vertical", "horizontal", "radial", "fill")
SHAPE = (150, 150, 150)
INK = (20, 20, 20)


def _put(draw, texts, xy, text, size, fill=INK, align="center"):
    face = font(size)
    width = draw.textlength(text, font=face)
    left = xy[0] - width / 2 if align == "center" else xy[0] - width if align == "right" else xy[0]
    draw.text((left, xy[1]), text, font=face, fill=fill)
    texts.append({"text": text, "xy": [round(left, 1), round(xy[1], 1)], "size": size, "fill": list(fill)})


def format_value(value: float) -> str:
    return f"{value:g}"


def render_skeleton(layout: str, labels: list[str], values: list[float], title: str, unit: str, source: str):
    if layout not in LAYOUTS:
        raise ValueError(f"unknown skeleton layout: {layout}")
    if len(labels) != len(values) or not values or min(values) < 0 or max(values) <= 0:
        raise ValueError("skeleton needs matching labels and non-negative values")
    image = Image.new("RGB", CANVAS, "white")
    draw = ImageDraw.Draw(image)
    texts: list[dict] = []
    _put(draw, texts, (512, 60), title, 52)
    _put(draw, texts, (512, 135), unit, 28, (90, 90, 90))
    _put(draw, texts, (512, 1470), source, 22, (90, 90, 90))
    peak, count, marks = max(values), len(values), []
    if layout == "vertical":
        baseline, longest, spacing = 1290, 900, 824 / count
        width = min(90, spacing * 0.55)
        for index, (label, value) in enumerate(zip(labels, values)):
            center = 100 + spacing * (index + 0.5)
            length = value / peak * longest
            box = (center - width / 2, baseline - length, center + width / 2, baseline)
            draw.rectangle(box, fill=SHAPE)
            _put(draw, texts, (center, baseline - length - 40), format_value(value), 28)
            _put(draw, texts, (center, baseline + 14), label, 28)
            marks.append({"label": label, "value": value, "length_px": round(length, 2), "box": [round(item, 1) for item in box]})
        draw.line((90, baseline, 934, baseline), fill=INK, width=3)
    elif layout == "horizontal":
        start, longest, spacing = 250, 600, 1040 / count
        height = min(80, spacing * 0.55)
        for index, (label, value) in enumerate(zip(labels, values)):
            middle = 240 + spacing * (index + 0.5)
            length = value / peak * longest
            box = (start, middle - height / 2, start + length, middle + height / 2)
            draw.rectangle(box, fill=SHAPE)
            _put(draw, texts, (start - 20, middle - 18), label, 30, align="right")
            _put(draw, texts, (start + length + 16, middle - 18), format_value(value), 30, align="left")
            marks.append({"label": label, "value": value, "length_px": round(length, 2), "box": [round(item, 1) for item in box]})
        draw.line((start, 230, start, 1290), fill=INK, width=3)
    elif layout == "radial":
        center, inner, longest = (512, 780), 70, 330
        draw.ellipse((center[0] - inner, center[1] - inner, center[0] + inner, center[1] + inner), outline=INK, width=3)
        for index, (label, value) in enumerate(zip(labels, values)):
            angle = -math.pi / 2 + 2 * math.pi * index / count
            length = value / peak * longest
            outer = inner + length
            direction = (math.cos(angle), math.sin(angle))
            start = (center[0] + inner * direction[0], center[1] + inner * direction[1])
            end = (center[0] + outer * direction[0], center[1] + outer * direction[1])
            draw.line((start, end), fill=SHAPE, width=34)
            text_point = (center[0] + (outer + 60) * direction[0], center[1] + (outer + 60) * direction[1] - 30)
            _put(draw, texts, text_point, label, 28)
            _put(draw, texts, (text_point[0], text_point[1] + 34), format_value(value), 26)
            marks.append({"label": label, "value": value, "length_px": round(length, 2), "angle_deg": round(math.degrees(angle), 1)})
    else:
        columns = 3 if count > 4 else count
        rows = math.ceil(count / columns)
        cell_width, cell_height = 824 / columns, 1060 / rows
        box_width, box_height = min(200, cell_width * 0.6), min(360, cell_height * 0.62)
        for index, (label, value) in enumerate(zip(labels, values)):
            column, row = index % columns, index // columns
            left = 100 + cell_width * column + (cell_width - box_width) / 2
            top = 230 + cell_height * row + 50
            bottom = top + box_height
            level = value / peak * box_height
            draw.rectangle((left, top, left + box_width, bottom), outline=INK, width=3)
            if level > 0:
                draw.rectangle((left + 3, bottom - level, left + box_width - 3, bottom), fill=SHAPE)
            _put(draw, texts, (left + box_width / 2, top - 42), format_value(value), 28)
            _put(draw, texts, (left + box_width / 2, bottom + 12), label, 28)
            marks.append({"label": label, "value": value, "length_px": round(level, 2),
                          "box": [round(left, 1), round(top, 1), round(left + box_width, 1), round(bottom, 1)]})
    return image, {"layout": layout, "canvas": list(CANVAS), "marks": marks, "texts": texts}


def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    position = 0
    while position < len(order):
        end = position
        while end + 1 < len(order) and values[order[end + 1]] == values[order[position]]:
            end += 1
        for item in range(position, end + 1):
            ranks[order[item]] = (position + end) / 2 + 1
        position = end + 1
    return ranks


def spearman(first: list[float], second: list[float]) -> float | None:
    if len(first) != len(second) or len(first) < 3:
        return None
    left, right = _ranks(first), _ranks(second)
    mean_left, mean_right = sum(left) / len(left), sum(right) / len(right)
    covariance = sum((a - mean_left) * (b - mean_right) for a, b in zip(left, right))
    spread = math.sqrt(sum((a - mean_left) ** 2 for a in left) * sum((b - mean_right) ** 2 for b in right))
    return round(covariance / spread, 3) if spread else None


def _normalize(text: str) -> str:
    return "".join(str(text).split()).lower()


def score_reading(items: list[dict], labels: list[str], values: list[float], tolerance: float = 0.05) -> dict:
    lookup = {}
    for item in items:
        key = _normalize(item.get("label", ""))
        for label in labels:
            target = _normalize(label)
            if target and (key == target or target in key or (key and key in target)):
                lookup.setdefault(label, item)
    printed_ok, visual_truth, visual_read, details = 0, [], [], []
    peak = max(values)
    for label, value in zip(labels, values):
        item = lookup.get(label)
        printed = item.get("printed_value") if item else None
        correct = printed is not None and abs(printed - value) <= max(abs(value) * tolerance, 0.051)
        printed_ok += correct
        visual = item.get("visual_percent") if item else None
        if visual is not None:
            visual_truth.append(value / peak * 100)
            visual_read.append(float(visual))
        details.append({"label": label, "truth": value, "found": item is not None, "printed": printed,
                        "printed_correct": correct, "visual_percent": visual, "true_percent": round(value / peak * 100, 2)})
    return {"labels_found": sum(detail["found"] for detail in details), "printed_correct": printed_ok,
            "n": len(labels), "visual_rank_correlation": spearman(visual_truth, visual_read),
            "visual_items": len(visual_read), "details": details}


def win_rates(pairs: list[dict], groups: dict[str, str], dimension: str) -> dict:
    tally: dict[str, list[float]] = {}
    for pair in pairs:
        first, second, verdict = pair["first"], pair["second"], pair[dimension]
        for job, score in ((first, 1.0 if verdict == "1" else 0.5 if verdict == "tie" else 0.0),
                           (second, 1.0 if verdict == "2" else 0.5 if verdict == "tie" else 0.0)):
            tally.setdefault(groups[job], []).append(score)
    return {group: round(sum(scores) / len(scores), 3) for group, scores in sorted(tally.items())}
