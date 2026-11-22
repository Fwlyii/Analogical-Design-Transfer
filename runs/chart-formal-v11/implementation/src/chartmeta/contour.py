from __future__ import annotations

import math

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .charts import font
from .figurative import CANVAS, format_value

SIDES = ("right", "top", "left")
CONTENT = (40, 240, 984, 1420)
SILHOUETTE_FILL = (215, 215, 215)
RAY_FILL = (110, 110, 110)
INK = (20, 20, 20)


def extract_silhouette(image: Image.Image, threshold: int = 110) -> np.ndarray:
    gray = np.asarray(image.convert("L"))
    mask = (gray < threshold).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        raise ValueError("silhouette_empty")
    largest = max(contours, key=cv2.contourArea)
    filled = np.zeros_like(mask)
    cv2.drawContours(filled, [largest], -1, 1, thickness=cv2.FILLED)
    ratio = filled.sum() / filled.size
    if not 0.04 <= ratio <= 0.75:
        raise ValueError(f"silhouette_area_ratio_{ratio:.3f}")
    left, top, width, height = cv2.boundingRect(largest)
    return filled[top:top + height, left:left + width].astype(bool)


def _place(mask: np.ndarray, scale: float, box: tuple[int, int, int, int]) -> tuple[np.ndarray, tuple[int, int]]:
    left, top, right, bottom = box
    fit = min((right - left) / mask.shape[1], (bottom - top) / mask.shape[0]) * scale
    width, height = max(1, round(mask.shape[1] * fit)), max(1, round(mask.shape[0] * fit))
    resized = cv2.resize(mask.astype(np.uint8), (width, height), interpolation=cv2.INTER_NEAREST).astype(bool)
    origin = ((left + right - width) // 2, (top + bottom - height) // 2)
    return resized, origin


def _label_box(draw, end, direction, label, value):
    label_face, value_face = font(28), font(26)
    width = max(draw.textlength(label, font=label_face), draw.textlength(value, font=value_face))
    height = 64
    x, y = end[0] + direction[0] * 16, end[1] + direction[1] * 16
    left = x if direction[0] > 0.35 else x - width if direction[0] < -0.35 else x - width / 2
    top = y - height if direction[1] < -0.35 else y if direction[1] > 0.35 else y - height / 2
    return [left, top, left + width, top + height]


def _overlap(first, second, pad=6):
    return not (first[2] + pad <= second[0] or second[2] + pad <= first[0] or first[3] + pad <= second[1] or second[3] + pad <= first[1])


def _contour_points(placed: np.ndarray, origin: tuple[int, int]) -> np.ndarray:
    contours, _ = cv2.findContours(placed.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    points = max(contours, key=cv2.contourArea)[:, 0, :].astype(float)
    points[:, 0] += origin[0]
    points[:, 1] += origin[1]
    return points


def _anchors(points: np.ndarray, center: tuple[float, float], side: str, count: int, coverage: float):
    smooth = max(5, len(points) // 60)
    kernel = np.ones(smooth) / smooth
    padded = np.concatenate([points[-smooth:], points, points[:smooth]])
    smoothed = np.stack([np.convolve(padded[:, axis], kernel, mode="same")[smooth:-smooth] for axis in (0, 1)], axis=1)
    tangent = np.roll(smoothed, -smooth, axis=0) - np.roll(smoothed, smooth, axis=0)
    normal = np.stack([tangent[:, 1], -tangent[:, 0]], axis=1)
    normal /= np.linalg.norm(normal, axis=1, keepdims=True) + 1e-9
    outward = smoothed - np.array(center)
    flip = (normal * outward).sum(axis=1) < 0
    normal[flip] *= -1
    preferred = {"right": np.array([1.0, 0.0]), "top": np.array([0.0, -1.0]), "left": np.array([-1.0, 0.0])}[side]
    chosen = np.nonzero(normal @ preferred > 0.2)[0]
    if len(chosen) < count:
        raise ValueError("contour_side_too_short")
    breaks = np.nonzero(np.diff(chosen) > 1)[0]
    runs = np.split(chosen, breaks + 1)
    if len(runs) > 1 and runs[0][0] == 0 and runs[-1][-1] == len(points) - 1:
        runs = [np.concatenate([runs[-1], runs[0]])] + runs[1:-1]
    chosen = max(runs, key=len)
    path = smoothed[chosen]
    distance = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    if side in ("right", "left") and path[0][1] > path[-1][1]:
        path, chosen, distance = path[::-1], chosen[::-1], distance[-1] - distance[::-1]
    if side == "top" and path[0][0] > path[-1][0]:
        path, chosen, distance = path[::-1], chosen[::-1], distance[-1] - distance[::-1]
    margin = distance[-1] * (1 - coverage) / 2
    targets = [margin + (distance[-1] - 2 * margin) * index / max(1, count - 1) for index in range(count)]
    picks = [int(np.argmin(np.abs(distance - target))) for target in targets]
    return [(tuple(path[pick]), tuple(normal[chosen[pick]])) for pick in picks]


def _layout(mask, labels, values, side, scale, coverage, longest, silhouette_box):
    placed, origin = _place(mask, scale, silhouette_box)
    rows, columns = np.nonzero(placed)
    center = (origin[0] + columns.mean(), origin[1] + rows.mean())
    anchors = _anchors(_contour_points(placed, origin), center, side, len(values), coverage)
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    peak, marks = max(values), []
    for label, value, (anchor, direction) in zip(labels, values, anchors):
        start = (anchor[0] + direction[0] * 8, anchor[1] + direction[1] * 8)
        length = value / peak * longest
        end = (start[0] + direction[0] * length, start[1] + direction[1] * length)
        marks.append({"label": label, "value": value, "angle_deg": round(math.degrees(math.atan2(direction[1], direction[0])), 2),
                      "length_px": round(length, 2), "start": [round(float(start[0]), 1), round(float(start[1]), 1)],
                      "end": [round(float(end[0]), 1), round(float(end[1]), 1)],
                      "label_box": [round(float(item), 1) for item in _label_box(probe, end, direction, label, format_value(value))]})
    problems = 0
    for index, mark in enumerate(marks):
        box = mark["label_box"]
        if box[0] < CONTENT[0] or box[1] < CONTENT[1] or box[2] > CONTENT[2] or box[3] > CONTENT[3]:
            problems += 1
        if mark["end"][0] < CONTENT[0] or mark["end"][0] > CONTENT[2] or mark["end"][1] < CONTENT[1] or mark["end"][1] > CONTENT[3]:
            problems += 1
        for other in marks[index + 1:]:
            problems += _overlap(box, other["label_box"])
        for other in marks:
            if other is mark:
                continue
            for fraction in (0.25, 0.5, 0.75, 1.0):
                point = (other["start"][0] + (other["end"][0] - other["start"][0]) * fraction,
                         other["start"][1] + (other["end"][1] - other["start"][1]) * fraction)
                if box[0] <= point[0] <= box[2] and box[1] <= point[1] <= box[3]:
                    problems += 1
                    break
        left, top = int(box[0]) - origin[0], int(box[1]) - origin[1]
        right, bottom = int(box[2]) - origin[0], int(box[3]) - origin[1]
        window = placed[max(0, top):max(0, bottom), max(0, left):max(0, right)]
        problems += int(window.size > 0 and window.any())
        for fraction in (0.3, 0.6, 1.0):
            x = mark["start"][0] + (mark["end"][0] - mark["start"][0]) * fraction
            y = mark["start"][1] + (mark["end"][1] - mark["start"][1]) * fraction
            column, row = int(round(x)) - origin[0], int(round(y)) - origin[1]
            if mark["length_px"] > 12 and 0 <= row < placed.shape[0] and 0 <= column < placed.shape[1] and placed[row, column]:
                problems += 1
                break
    spacing = min((math.dist(first["start"], second["start"]) for first, second in zip(marks, marks[1:])), default=60)
    return {"placed": placed, "origin": origin, "center": center, "marks": marks, "problems": problems,
            "ray_width": max(6, min(30, spacing * 0.45)), "scale": scale, "span": coverage}


def render_contour_skeleton(mask: np.ndarray, labels: list[str], values: list[float], side: str, title: str, unit: str,
                            source: str, note: str = "", longest: float = 260):
    if side not in SIDES:
        raise ValueError(f"unknown contour side: {side}")
    if len(labels) != len(values) or not values or min(values) < 0 or max(values) <= 0:
        raise ValueError("contour skeleton needs matching labels and non-negative values")
    silhouette_box = (CONTENT[0] + 200, CONTENT[1] + 150, CONTENT[2] - 200, CONTENT[3] - 120)
    if side == "right":
        silhouette_box = (CONTENT[0] + 40, CONTENT[1] + 60, CONTENT[2] - 420, CONTENT[3] - 40)
    elif side == "left":
        silhouette_box = (CONTENT[0] + 420, CONTENT[1] + 60, CONTENT[2] - 40, CONTENT[3] - 40)
    elif side == "top":
        silhouette_box = (CONTENT[0] + 120, CONTENT[1] + 420, CONTENT[2] - 120, CONTENT[3] - 20)
    best = None
    for span in (0.8, 0.9, 0.65, 0.5):
        for scale in (1.0, 0.9, 0.8, 0.7):
            try:
                layout = _layout(mask, labels, values, side, scale, span, longest, silhouette_box)
            except ValueError:
                continue
            if best is None or layout["problems"] < best["problems"]:
                best = layout
            if layout["problems"] == 0:
                break
        if best is not None and best["problems"] == 0:
            break
    if best is None:
        raise ValueError("contour_layout_failed")
    image = Image.new("RGB", CANVAS, "white")
    silhouette = Image.fromarray((best["placed"] * 255).astype(np.uint8))
    image.paste(Image.new("RGB", silhouette.size, SILHOUETTE_FILL), best["origin"], silhouette)
    draw = ImageDraw.Draw(image)
    texts = []

    def put(xy, text, size, fill=INK, align="center"):
        face = font(size)
        width = draw.textlength(text, font=face)
        left = xy[0] - width / 2 if align == "center" else xy[0] if align == "left" else xy[0] - width
        draw.text((left, xy[1]), text, font=face, fill=fill)
        texts.append({"text": text, "xy": [round(left, 1), round(xy[1], 1)], "size": size})

    put((512, 60), title, 52)
    put((512, 135), unit, 28, (90, 90, 90))
    if note:
        put((512, 180), note, 28, (150, 40, 40))
    put((512, 1470), source, 22, (90, 90, 90))
    for mark in best["marks"]:
        draw.line([tuple(mark["start"]), tuple(mark["end"])], fill=RAY_FILL, width=round(best["ray_width"]))
        radius = best["ray_width"] / 2
        draw.ellipse([mark["start"][0] - radius, mark["start"][1] - radius, mark["start"][0] + radius, mark["start"][1] + radius], fill=RAY_FILL)
        box = mark["label_box"]
        put(((box[0] + box[2]) / 2, box[1]), mark["label"], 28)
        put(((box[0] + box[2]) / 2, box[1] + 34), format_value(mark["value"]), 26)
    geometry = {"layout": "contour", "side": side, "canvas": list(CANVAS), "marks": best["marks"], "texts": texts,
                "layout_problems": best["problems"], "contour_coverage": best["span"], "silhouette_scale": best["scale"],
                "ray_width": round(best["ray_width"], 1), "silhouette_origin": list(best["origin"]),
                "silhouette_size": [best["placed"].shape[1], best["placed"].shape[0]]}
    return image, geometry


def extract_subject(image: Image.Image, distance: float = 30, border: int = 12, prior: np.ndarray | None = None) -> np.ndarray:
    rgb = np.asarray(image.convert("RGB"))
    if prior is not None:
        seed = cv2.resize(prior.astype(np.uint8), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)
    else:
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(float)
        edge = np.concatenate([lab[:border].reshape(-1, 3), lab[-border:].reshape(-1, 3),
                               lab[:, :border].reshape(-1, 3), lab[:, -border:].reshape(-1, 3)])
        background = np.median(edge, axis=0)
        rough = (np.linalg.norm(lab - background, axis=2) > distance).astype(np.uint8)
        rough = cv2.morphologyEx(rough, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        contours, _ = cv2.findContours(rough, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not contours:
            raise ValueError("subject_empty")
        largest = max(contours, key=cv2.contourArea)
        seed = np.zeros(rough.shape, np.uint8)
        cv2.drawContours(seed, [largest], -1, 1, thickness=cv2.FILLED)
    labels = np.where(seed > 0, cv2.GC_PR_FGD, cv2.GC_PR_BGD).astype(np.uint8)
    labels[cv2.erode(seed, np.ones((25, 25), np.uint8)) > 0] = cv2.GC_FGD
    labels[cv2.dilate(seed, np.ones((41, 41), np.uint8)) == 0] = cv2.GC_BGD
    cv2.grabCut(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), labels, None, np.zeros((1, 65)), np.zeros((1, 65)), 3, cv2.GC_INIT_WITH_MASK)
    mask = np.isin(labels, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    filled = np.zeros_like(mask)
    cv2.drawContours(filled, [max(contours, key=cv2.contourArea)], -1, 1, thickness=cv2.FILLED)
    ratio = filled.sum() / filled.size
    if not 0.04 <= ratio <= 0.75:
        raise ValueError(f"subject_area_ratio_{ratio:.3f}")
    return filled.astype(bool)


def _crossings(marks) -> int:
    def orient(first, second, third):
        return (second[0] - first[0]) * (third[1] - first[1]) - (second[1] - first[1]) * (third[0] - first[0])

    count = 0
    for index, mark in enumerate(marks):
        for other in marks[index + 1:]:
            a, b, c, d = mark["start"], mark["end"], other["start"], other["end"]
            count += orient(a, b, c) * orient(a, b, d) < 0 and orient(c, d, a) * orient(c, d, b) < 0
    return count


def overlay_contour_data(illustration: Image.Image, subject: np.ndarray, labels: list[str], values: list[float], side: str,
                         title: str, unit: str, source: str, note: str = "", accent_top: int = 2,
                         accent=(178, 104, 46), muted=(72, 68, 64), marker: str = "dot", scale_value: float | None = None,
                         halo: bool = False):
    if side not in SIDES:
        raise ValueError(f"unknown contour side: {side}")
    if len(labels) != len(values) or not values or min(values) < 0 or max(values) <= 0:
        raise ValueError("contour overlay needs matching labels and non-negative values")
    image = illustration.convert("RGB").resize(CANVAS)
    if subject.shape != (CANVAS[1], CANVAS[0]):
        subject = cv2.resize(subject.astype(np.uint8), CANVAS, interpolation=cv2.INTER_NEAREST).astype(bool)
    rows, columns = np.nonzero(subject)
    box = (int(columns.min()), int(rows.min()), int(columns.max()) + 1, int(rows.max()) + 1)
    crop = subject[box[1]:box[3], box[0]:box[2]]
    best = None
    for longest in (460, 420, 380, 340, 300, 260, 220):
        for span in (0.8, 0.9, 0.65, 0.5):
            try:
                layout = _layout(crop, labels, values, side, 1.0, span, longest, box)
            except ValueError:
                continue
            layout["longest"] = longest
            layout["problems"] += _crossings(layout["marks"])
            if best is None or layout["problems"] < best["problems"]:
                best = layout
            if layout["problems"] == 0:
                break
        if best is not None and best["problems"] == 0:
            break
    if best is None:
        raise ValueError("contour_overlay_failed")
    luminance = np.asarray(image.convert("L"))[~subject].mean()
    light = luminance > 120
    ink = (28, 26, 24) if light else (245, 240, 232)
    soft = (96, 90, 84) if light else (205, 198, 190)
    if not light and muted == (72, 68, 64):
        muted = (214, 206, 194)
    outline = (236, 230, 220) if light else (24, 22, 20)
    draw = ImageDraw.Draw(image)
    texts = []

    def put(xy, text, size, fill, align="center"):
        face = font(size)
        width = draw.textlength(text, font=face)
        left = xy[0] - width / 2 if align == "center" else xy[0] if align == "left" else xy[0] - width
        extra = {"stroke_width": 3, "stroke_fill": outline} if halo else {}
        draw.text((left, xy[1]), text, font=face, fill=fill, **extra)
        texts.append({"text": text, "xy": [round(left, 1), round(xy[1], 1)], "size": size})

    put((512, 60), title, 52, ink)
    put((512, 135), unit, 28, soft)
    if note:
        put((512, 180), note, 28, accent)
    put((512, 1470), source, 22, soft)
    ranked = sorted(range(len(values)), key=values.__getitem__, reverse=True)[:accent_top]
    width = round(min(best["ray_width"], 14)) if marker == "dot" else round(min(best["ray_width"], 8))
    for index, mark in enumerate(best["marks"]):
        color = accent if index in ranked else muted
        if halo:
            draw.line([tuple(mark["start"]), tuple(mark["end"])], fill=outline, width=width + 4)
        draw.line([tuple(mark["start"]), tuple(mark["end"])], fill=color, width=width)
        if marker == "dot":
            for point, radius in ((mark["start"], width * 0.7), (mark["end"], width / 2)):
                draw.ellipse([point[0] - radius, point[1] - radius, point[0] + radius, point[1] + radius], fill=color)
        else:
            dx, dy = mark["end"][0] - mark["start"][0], mark["end"][1] - mark["start"][1]
            norm = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / norm * 9, dx / norm * 9
            if norm < 2:
                angle = math.radians(mark["angle_deg"])
                nx, ny = -math.sin(angle) * 9, math.cos(angle) * 9
            draw.line([(mark["end"][0] - nx, mark["end"][1] - ny), (mark["end"][0] + nx, mark["end"][1] + ny)], fill=color, width=3)
        label_box = mark["label_box"]
        put(((label_box[0] + label_box[2]) / 2, label_box[1]), mark["label"], 28, ink)
        put(((label_box[0] + label_box[2]) / 2, label_box[1] + 34), format_value(mark["value"]), 26, color)
    if scale_value:
        span = scale_value / max(values) * best["longest"]
        left, y = CONTENT[2] - span, CONTENT[3] + 10
        draw.line([(left, y), (CONTENT[2], y)], fill=ink, width=3)
        for x in (left, CONTENT[2]):
            draw.line([(x, y - 8), (x, y + 8)], fill=ink, width=3)
        put((CONTENT[2] - span / 2, y + 12), f"线长 {format_value(scale_value)}", 20, soft)
    geometry = {"layout": "contour-overlay", "side": side, "canvas": list(CANVAS), "marks": best["marks"], "texts": texts,
                "layout_problems": best["problems"], "contour_coverage": best["span"], "longest_px": best["longest"],
                "ray_width": width, "subject_box": list(box), "marker": marker, "scale_value": scale_value}
    return image, geometry
