from __future__ import annotations

import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .charts import CANVAS, draw_layer, layout, nice_ceiling, zone_px

NEUTRAL_BACKGROUND = (245, 242, 236)
BUSY_MAX = 0.08
CONTRAST_MIN = 4.5


def fit_cover(image: Image.Image, size: tuple[int, int] = CANVAS) -> Image.Image:
    scale = max(size[0] / image.width, size[1] / image.height)
    resized = image.resize((math.ceil(image.width * scale), math.ceil(image.height * scale)), Image.LANCZOS)
    left, top = (resized.width - size[0]) // 2, (resized.height - size[1]) // 2
    return resized.crop((left, top, left + size[0], top + size[1]))


def luminance(rgb: np.ndarray) -> np.ndarray:
    channel = rgb.astype(float) / 255.0
    linear = np.where(channel <= 0.04045, channel / 12.92, ((channel + 0.055) / 1.055) ** 2.4)
    return linear[..., 0] * 0.2126 + linear[..., 1] * 0.7152 + linear[..., 2] * 0.0722


def contrast(first: float, second: float) -> float:
    high, low = max(first, second), min(first, second)
    return float((high + 0.05) / (low + 0.05))


def region_stats(image: Image.Image, box: tuple[int, int, int, int]) -> dict:
    x0, y0, width, height = box
    crop = np.asarray(image.convert("RGB"))[y0:y0 + height, x0:x0 + width]
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, 80, 160)
    lum = luminance(crop)
    return {"busyness": float((edges > 0).mean()), "lum_mean": float(lum.mean()),
            "lum_p10": float(np.percentile(lum, 10)), "lum_p90": float(np.percentile(lum, 90))}


def choose_ink(stats: dict) -> tuple[tuple[int, int, int], float]:
    dark, light = (24, 24, 24), (250, 250, 250)
    dark_worst = contrast(luminance(np.array([[dark]]))[0, 0], stats["lum_p10"])
    light_worst = contrast(luminance(np.array([[light]]))[0, 0], stats["lum_p90"])
    return (dark, dark_worst) if dark_worst >= light_worst else (light, light_worst)


def label_box(route: str, size: tuple[int, int] = CANVAS) -> tuple[int, int, int, int]:
    x0, y0, width, height = zone_px(route, size)
    return max(0, x0 - 24), max(0, y0 - 84), min(size[0] - x0 + 24, width + 48), height + 138


def overlay(background: Image.Image, facts: dict, chart_type: str, size: tuple[int, int] = CANVAS) -> tuple[Image.Image, dict, dict]:
    zone = zone_px("overlay", size)
    geometry = layout(facts, chart_type, zone)
    base = fit_cover(background.convert("RGB"), size)
    box = label_box("overlay", size)
    before = region_stats(base, box)
    ink, worst = choose_ink(before)
    scrim = before["busyness"] > BUSY_MAX or worst < CONTRAST_MIN
    if scrim:
        veil = Image.new("RGBA", size, (0, 0, 0, 0))
        fill = (255, 255, 255, 170) if sum(ink) < 384 else (0, 0, 0, 150)
        ImageDraw.Draw(veil).rounded_rectangle([box[0], box[1], box[0] + box[2], box[1] + box[3]], radius=24, fill=fill)
        base = Image.alpha_composite(base.convert("RGBA"), veil).convert("RGB")
    after = region_stats(base, box)
    ink, worst_after = choose_ink(after)
    result = Image.alpha_composite(base.convert("RGBA"), draw_layer(geometry, facts["unit"], ink, size)).convert("RGB")
    report = {"route": "overlay", "busyness_before": before["busyness"], "contrast_worst_before": worst,
              "scrim_applied": scrim, "busyness_after": after["busyness"], "contrast_worst_after": worst_after,
              "ink": list(ink)}
    return result, geometry, report


def object_mask(image: Image.Image) -> tuple[np.ndarray, str]:
    rgba = np.asarray(image.convert("RGBA"))
    alpha = rgba[..., 3]
    if (alpha < 16).mean() > 0.05:
        mask, method = alpha >= 128, "alpha"
    else:
        rgb = rgba[..., :3].astype(int)
        border = np.concatenate([rgb[:4].reshape(-1, 3), rgb[-4:].reshape(-1, 3),
                                 rgb[:, :4].reshape(-1, 3), rgb[:, -4:].reshape(-1, 3)])
        background = np.median(border, axis=0)
        like_background = (np.linalg.norm(rgb - background, axis=2) <= 40).astype(np.uint8)
        labels = cv2.connectedComponents(like_background, connectivity=4)[1]
        edge_labels = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
        reachable = np.isin(labels, edge_labels[edge_labels != 0])
        mask, method = ~reachable, "border_color"
    mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if count <= 1:
        raise ValueError("No foreground object found in the object image.")
    areas = stats[1:, cv2.CC_STAT_AREA]
    keep = [index + 1 for index, area in enumerate(areas) if area >= 0.02 * areas.max()]
    return np.isin(labels, keep), method


def cutout(image: Image.Image) -> tuple[Image.Image, dict]:
    mask, method = object_mask(image)
    ys, xs = np.nonzero(mask)
    rgba = np.asarray(image.convert("RGBA")).copy()
    rgba[..., 3] = np.where(mask, 255, 0)
    cropped = Image.fromarray(rgba).crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    components = cv2.connectedComponents(mask.astype(np.uint8), connectivity=8)[0] - 1
    return cropped, {"cutout_method": method, "foreground_fraction": float(mask.mean()), "components": int(components)}


def repeat_unit(maximum: float, max_units: int = 12) -> float:
    return nice_ceiling(maximum / max_units)


def replacement(object_image: Image.Image, facts: dict, encoding: str, size: tuple[int, int] = CANVAS) -> tuple[Image.Image, dict, dict]:
    if encoding not in ("repeat", "crop"):
        raise ValueError(f"Unsupported replacement encoding {encoding}")
    piece, report = cutout(object_image)
    x0, y0, width, height = zone_px("replacement", size)
    baseline = y0 + height
    values = facts["values"]
    slot = width / len(values)
    column = slot * (0.9 if encoding == "crop" else 0.7)
    usable = height * 0.9
    canvas = Image.new("RGBA", size, NEUTRAL_BACKGROUND + (255,))
    marks, boxes = [], []
    note = None
    if encoding == "crop":
        scale = min(column / piece.width, usable / piece.height)
        full = piece.resize((max(1, round(piece.width * scale)), max(1, round(piece.height * scale))), Image.LANCZOS)
        ppu = full.height / max(values)
        for index, (label, value) in enumerate(zip(facts["labels"], values)):
            visible = max(1, round(value * ppu))
            part = full.crop((0, full.height - visible, full.width, full.height))
            left = round(x0 + slot * (index + 0.5) - full.width / 2)
            canvas.alpha_composite(part, (left, baseline - visible))
            boxes.append([left, baseline - visible, left + full.width, baseline])
            marks.append({"label": label, "value": value, "cx": x0 + slot * (index + 0.5), "top_y": baseline - visible,
                          "visible_px": visible})
    else:
        unit = repeat_unit(max(values))
        units_max = math.ceil(max(values) / unit - 1e-9)
        scale = min(column / piece.width, usable / units_max / piece.height)
        tile = piece.resize((max(1, round(piece.width * scale)), max(1, round(piece.height * scale))), Image.LANCZOS)
        ppu = tile.height / unit
        for index, (label, value) in enumerate(zip(facts["labels"], values)):
            count = value / unit
            whole, fraction = int(math.floor(count + 1e-9)), count - math.floor(count + 1e-9)
            left = round(x0 + slot * (index + 0.5) - tile.width / 2)
            for level in range(whole):
                top = baseline - (level + 1) * tile.height
                canvas.alpha_composite(tile, (left, top))
                boxes.append([left, top, left + tile.width, top + tile.height])
            if fraction > 1e-6:
                visible = max(1, round(fraction * tile.height))
                top = baseline - whole * tile.height - visible
                canvas.alpha_composite(tile.crop((0, tile.height - visible, tile.width, tile.height)), (left, top))
                boxes.append([left, top, left + tile.width, top + visible])
            marks.append({"label": label, "value": value, "cx": x0 + slot * (index + 0.5),
                          "top_y": baseline - count * tile.height, "units": round(count, 4)})
        note = f"每个物件 = {unit:g}"
        report["unit_value"] = unit
    geometry = {"chart_type": "bar", "zone": [x0, y0, width, height], "baseline": baseline, "ppu": ppu,
                "marks": marks, "encoding": encoding, "object_boxes": boxes}
    ink = (24, 24, 24)
    result = Image.alpha_composite(canvas, draw_layer(geometry, facts["unit"], ink, size, marks=False, note=note)).convert("RGB")
    report.update(route="replacement", encoding=encoding, objects_overlap=boxes_overlap(boxes))
    return result, geometry, report


def boxes_overlap(boxes: list[list[int]]) -> bool:
    for first in range(len(boxes)):
        for second in range(first + 1, len(boxes)):
            a, b = boxes[first], boxes[second]
            if min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1]):
                return True
    return False


def parse_hex(color: str, default: tuple[int, int, int] = NEUTRAL_BACKGROUND) -> tuple[int, int, int]:
    text = color.strip().lstrip("#")
    if len(text) != 6:
        return default
    try:
        return tuple(int(text[index:index + 2], 16) for index in (0, 2, 4))
    except ValueError:
        return default


def shape_mask(geometry: dict, size: tuple[int, int] = CANVAS) -> Image.Image:
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    marks, baseline = geometry["marks"], geometry["baseline"]
    if geometry["chart_type"] == "area":
        draw.polygon([(marks[0]["cx"], baseline)] + [(mark["cx"], mark["top_y"]) for mark in marks] +
                     [(marks[-1]["cx"], baseline)], fill=255)
    else:
        for mark in marks:
            draw.rectangle([mark["x0"], mark["top_y"], mark["x1"], baseline], fill=255)
    return mask


def fusion(texture: Image.Image, facts: dict, chart_type: str, background_hex: str, size: tuple[int, int] = CANVAS) -> tuple[Image.Image, dict, dict]:
    geometry = layout(facts, chart_type, zone_px("fusion", size))
    background = parse_hex(background_hex)
    mask = shape_mask(geometry, size)
    surface = fit_cover(texture.convert("RGB"), size)
    canvas = Image.new("RGB", size, background)
    shadow = Image.new("L", size, 0)
    shadow.paste(mask, (6, 8))
    shadow = shadow.filter(ImageFilter.GaussianBlur(6)).point(lambda value: value * 0.28)
    canvas.paste((0, 0, 0), (0, 0), shadow)
    canvas.paste(surface, (0, 0), mask)
    texture_lum = luminance(np.asarray(surface))[np.asarray(mask) > 0].mean()
    background_lum = float(luminance(np.array([[background]]))[0, 0])
    ink = (24, 24, 24) if contrast(background_lum, 0.0) >= contrast(background_lum, 1.0) else (250, 250, 250)
    outline = ImageDraw.Draw(canvas)
    if chart_type == "area":
        outline.line([(mark["cx"], mark["top_y"]) for mark in geometry["marks"]], fill=ink, width=3)
    else:
        for mark in geometry["marks"]:
            outline.rectangle([mark["x0"], mark["top_y"], mark["x1"], geometry["baseline"]], outline=ink, width=2)
    layer = draw_layer(geometry, facts["unit"], ink, size, marks=False, dots=chart_type == "area")
    result = Image.alpha_composite(canvas.convert("RGBA"), layer).convert("RGB")
    report = {"route": "fusion", "background": list(background), "mask_fraction": float((np.asarray(mask) > 0).mean()),
              "texture_background_contrast": contrast(float(texture_lum), background_lum), "ink": list(ink)}
    return result, geometry, report
