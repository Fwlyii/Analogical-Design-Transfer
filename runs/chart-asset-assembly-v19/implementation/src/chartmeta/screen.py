from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

NUMBER = re.compile(r"\d+(?:\.\d+)?")
_engine = None


def ocr_texts(path: Path, upscale: int = 1) -> list[dict]:
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _engine = RapidOCR()
    if upscale > 1:
        image = Image.open(path).convert("RGB")
        found, _ = _engine(np.asarray(image.resize((image.width * upscale, image.height * upscale), Image.LANCZOS)))
    else:
        found, _ = _engine(str(path))
    items = []
    for box, text, confidence in found or []:
        xs, ys = [point[0] / upscale for point in box], [point[1] / upscale for point in box]
        items.append({"text": text, "confidence": round(float(confidence), 3),
                      "box": [round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))]})
    return items


def _format(value: float) -> str:
    return f"{value:g}"


def check_numbers(texts: list[dict], values: list[float], allowed: set[str], labels: list[str] | None = None) -> dict:
    tokens = []
    for item in texts:
        text = item["text"].replace(" ", "")
        for label in sorted(labels or [], key=len, reverse=True):
            text = text.replace(label, " ")
        tokens += [_format(float(token)) if "." in token else token for token in NUMBER.findall(text)]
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


_DIGITS = "零一二三四五六七八九"


def chinese_number(value: int) -> str:
    if value < 10:
        return _DIGITS[value]
    tens, ones = divmod(value, 10)
    return ("" if tens == 1 else _DIGITS[tens]) + "十" + (_DIGITS[ones] if ones else "")


def anchor_text(labels: list[str], values: list[float], dimension: str = "长度") -> str:
    peak_index = max(range(len(values)), key=values.__getitem__)
    peak = values[peak_index]
    lines = [f"最大的「{labels[peak_index]}」占据画面主要宽度或高度（约八成），其余都以它为尺子。"]
    for label, value in zip(labels, values):
        if value == peak:
            continue
        ratio = value / peak
        if ratio >= 0.55:
            lines.append(f"「{label}」约为它的{chinese_number(round(ratio * 10))}成；")
        elif ratio >= 0.4:
            lines.append(f"「{label}」不到它的一半；")
        elif ratio >= 0.06:
            lines.append(f"「{label}」只有它的约{chinese_number(round(1 / ratio))}分之一；")
        else:
            lines.append(f"「{label}」极短，只是一个几乎看不见的小短头；")
    order = sorted(range(len(values)), key=values.__getitem__)
    for count in range(len(values) - 1, 1, -1):
        smallest = order[:count]
        bigger = [index for index in order[count:] if values[index] > sum(values[i] for i in smallest)]
        if bigger:
            names = "、".join(f"「{labels[index]}」" for index in sorted(smallest))
            lines.append(f"{names}这{chinese_number(count)}个加起来，还不如「{labels[min(bigger, key=values.__getitem__)]}」一个{'长' if dimension == '长度' else '高'}。")
            break
    return "".join(lines)


def acceleration(readings: list[dict], labels: list[str], values: list[float]) -> dict:
    lookup = {entry["label"].strip(): entry["visual_percent"] for entry in readings}
    read = [lookup.get(label) for label in labels]
    middle = len(values) // 2 - 1
    def ratio(series):
        early, late = abs(series[middle] - series[0]), abs(series[-1] - series[middle])
        return round(late / early, 2) if early > 0 else None
    truth = ratio(values)
    observed = ratio(read) if all(value is not None for value in read) else None
    if observed is None or truth is None:
        kept = False
    else:
        kept = observed >= truth * 0.5 if truth >= 1 else observed <= truth * 2
    return {"split_at": labels[middle], "truth_ratio": truth, "read_ratio": observed, "kept": kept}


def trend_rule(labels: list[str], values: list[float]) -> str:
    rising = values[-1] > values[0]
    middle = len(values) // 2 - 1
    early, late = abs(values[middle] - values[0]), abs(values[-1] - values[middle])
    speeding = late > early
    shape = ("越往后增长越快" if speeding else "增长逐渐放缓") if rising else ("下降逐渐放缓、后期趋于平缓" if not speeding else "越往后下降越快")
    examples = {(True, True): "越来越陡的坡道、越往上越厚的堆叠层、逐级拉大的台阶、沿时间轴隆起成曲线的堆积体",
                (True, False): "先陡后缓、渐趋平台的坡道，落差越来越小的上行台阶，越往上越薄的堆叠层",
                (False, False): "逐级降低且落差越来越小的台阶、越来越平缓的下坡、逐层变薄的堆叠、慢慢收拢的曲线轮廓",
                (False, True): "先缓后陡的下坡、落差越来越大的下行台阶、越往后越快收窄的轮廓"}[(rising, speeding)]
    return (f"这是一组{shape}的时间序列。载体必须让人一眼看出“{shape}”：优先选择本身就能呈现这种趋势形状的结构，例如{examples}；"
            "每个年份对应其中一个可分辨的部分（一层、一段、一级），其高度或长度与数值成正比，并按时间顺序连续排列。"
            "避免多条平行的带子或柱子这种只能逐个比较的排法。")


CATEGORY_RULE = ("这是一组类别比较数据。场景中有一组并排的同类元素（例如门槛、小票、影子、柱体），每个类别一个，"
                 "从共同基线出发，长度或高度与数值成正比，读者不看数字也能比较大小。")


def trend_share(readings: list[dict], labels: list[str], values: list[float], tolerance: float = 0.15) -> dict:
    lookup = {entry["label"].strip(): entry["visual_percent"] for entry in readings}
    read = [lookup.get(label) for label in labels]
    middle = len(values) // 2 - 1

    def share(series):
        total = abs(series[-1] - series[0])
        return round(abs(series[-1] - series[middle]) / total, 3) if total else None

    truth = share(values)
    observed = share(read) if all(value is not None for value in read) else None
    if truth is None or observed is None:
        kept = False
    elif truth >= 0.5:
        kept = observed >= truth - tolerance
    else:
        kept = observed <= truth + tolerance
    return {"split_at": labels[middle], "truth_share": truth, "read_share": observed, "kept": kept}
