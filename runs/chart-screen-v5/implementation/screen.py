from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

NUMBER = re.compile(r"\d+(?:\.\d+)?")
_engine = None


def ocr_texts(path: Path) -> list[dict]:
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _engine = RapidOCR()
    found, _ = _engine(str(path))
    items = []
    for box, text, confidence in found or []:
        xs, ys = [point[0] for point in box], [point[1] for point in box]
        items.append({"text": text, "confidence": round(float(confidence), 3),
                      "box": [round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))]})
    return items


def _format(value: float) -> str:
    return f"{value:g}"


def check_numbers(texts: list[dict], values: list[float], allowed: set[str]) -> dict:
    tokens = [token for item in texts for token in NUMBER.findall(item["text"].replace(" ", ""))]
    wanted = {_format(value) for value in values}
    found = sorted(wanted & set(tokens))
    extra = sorted({token for token in tokens if token not in wanted and token not in allowed})
    return {"values_found": found, "values_missing": sorted(wanted - set(tokens)), "extra_numbers": extra}


def _width(char: str) -> float:
    return 1.0 if ord(char) > 0x2E80 else 0.55


def _digit_spans(text: str) -> list[tuple[float, float]]:
    weights = [_width(char) for char in text]
    total = sum(weights) or 1.0
    spans, position = [], 0.0
    for match in NUMBER.finditer(text):
        start = sum(weights[:match.start()]) / total
        end = sum(weights[:match.end()]) / total
        spans.append((start, end))
    return spans


def mask_numbers(image: Image.Image, texts: list[dict], pad: int = 8) -> tuple[Image.Image, int]:
    image = image.convert("RGB")
    pixels = np.asarray(image)
    draw = ImageDraw.Draw(image)
    count = 0
    for item in texts:
        left, top, right, bottom = item["box"]
        for start, end in _digit_spans(item["text"]):
            x0 = left + (right - left) * start - pad
            x1 = left + (right - left) * end + pad
            ring = np.concatenate([pixels[max(0, top - 12):max(0, top - 4), max(0, int(x0)):int(x1)].reshape(-1, 3),
                                   pixels[bottom + 4:bottom + 12, max(0, int(x0)):int(x1)].reshape(-1, 3)])
            fill = tuple(int(value) for value in np.median(ring, axis=0)) if len(ring) else (128, 128, 128)
            draw.rectangle([x0, top - pad, x1, bottom + pad], fill=fill)
            count += 1
    return image, count


def shape_metrics(readings: list[dict], labels: list[str], values: list[float]) -> dict:
    from .figurative import spearman
    lookup = {entry["label"].strip(): entry["visual_percent"] for entry in readings}
    peak = max(values)
    truth, read = [], []
    for label, value in zip(labels, values):
        if lookup.get(label) is not None:
            truth.append(value / peak * 100)
            read.append(float(lookup[label]))
    return {"n": len(read), "rank_corr": spearman(truth, read) if len(read) >= 3 else None,
            "mae": round(sum(abs(a - b) for a, b in zip(truth, read)) / len(read), 2) if read else None}


def screen_verdict(numbers: dict, shapes: dict[str, dict], n_labels: int, min_corr: float = 0.9, max_mae: float = 10.0) -> dict:
    reasons = []
    if numbers["values_missing"]:
        reasons.append("数值缺失或印错：" + "、".join(numbers["values_missing"]))
    if numbers["extra_numbers"]:
        reasons.append("多出数字：" + "、".join(numbers["extra_numbers"]))
    maes = []
    for reviewer, shape in shapes.items():
        if shape["n"] < n_labels:
            reasons.append(f"{reviewer} 找不到全部数据形状（{shape['n']}/{n_labels}）")
            continue
        if shape["rank_corr"] is None or shape["rank_corr"] < min_corr:
            reasons.append(f"{reviewer} 排序相关 {shape['rank_corr']} < {min_corr}")
        maes.append(shape["mae"])
    mean_mae = round(sum(maes) / len(maes), 2) if maes else None
    if mean_mae is not None and mean_mae > max_mae:
        reasons.append(f"平均比例误差 {mean_mae} > {max_mae}")
    return {"pass": not reasons, "reasons": reasons, "mean_mae": mean_mae}
