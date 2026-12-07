"""设计稿代码修正（v17）：测量生图成图中数据元素的大小，按真实比例改正，其余像素保持原样。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SAM_DIR = ROOT / "runtime/models/sam2/sam2.1-hiera-small"
LAMA_PATH = ROOT / "runtime/models/lama/LaMa-ONNX/lama_fp32.onnx"
LINEAR = {"height", "length", "fill_level"}
SUPPORTED = LINEAR | {"area"}


@dataclass
class Element:
    label: str
    value: float
    mask: np.ndarray
    clip: np.ndarray | None = None
    measured: float = 0.0
    target: float = 0.0
    edited: bool = False
    new_mask: np.ndarray | None = None
    notes: list[str] = field(default_factory=list)


def largest_component(mask: np.ndarray) -> np.ndarray:
    import cv2
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    if count <= 1:
        return mask.astype(bool)
    best = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return labels == best


def to_up(array: np.ndarray, direction: str) -> np.ndarray:
    """把任意方向的数组转成“向上增长”的坐标系。"""
    if direction == "up":
        return array
    if direction == "down":
        return array[::-1]
    if direction == "right":
        return np.rot90(array, 1)
    if direction == "left":
        return np.rot90(array, -1)
    raise ValueError(direction)


def from_up(array: np.ndarray, direction: str) -> np.ndarray:
    if direction == "up":
        return array
    if direction == "down":
        return array[::-1]
    if direction == "right":
        return np.rot90(array, -1)
    if direction == "left":
        return np.rot90(array, 1)
    raise ValueError(direction)


def extent(mask: np.ndarray, min_share: float = 0.2) -> tuple[int, int]:
    """向上坐标系中的 (顶行, 底行)。忽略宽度不到中位行宽 min_share 的细碎行（尖顶、毛边）。"""
    rows = mask.sum(axis=1)
    filled = np.nonzero(rows)[0]
    if filled.size == 0:
        raise ValueError("empty_mask")
    keep = np.nonzero(rows >= min_share * np.median(rows[filled]))[0]
    return int(keep.min()), int(filled.max())


def measure(mask: np.ndarray, encoding: str, direction: str = "up") -> float:
    if encoding == "area":
        return float(mask.sum())
    top, bottom = extent(to_up(mask, direction))
    return float(bottom - top + 1)


def fit_scale(measured: list[float], values: list[float], cap: float | None = None) -> float:
    """求 k，使 Σ|k·v − m| 最小：比值 m/v 以 v 为权重的加权中位数；cap 为可用空间给出的上限。"""
    pairs = sorted((m / v, v) for m, v in zip(measured, values) if v > 0)
    total, running = sum(v for _, v in pairs), 0.0
    k = pairs[-1][0]
    for ratio, weight in pairs:
        running += weight
        if running >= total / 2:
            k = ratio
            break
    return min(k, cap) if cap else k


def stretch_cutout(rgb: np.ndarray, alpha: np.ndarray, new_height: int) -> tuple[np.ndarray, np.ndarray]:
    """三段伸缩：保留顶端和底端，只改中段高度。输入为向上坐标系中元素外框内的裁片。"""
    from cv2 import INTER_AREA, INTER_LINEAR, resize
    height = rgb.shape[0]
    new_height = max(int(round(new_height)), 2)
    cap = int(np.clip(round(0.15 * height), 2, 48))
    cap = min(cap, height // 3)
    if new_height <= 2 * cap + 1 or height <= 2 * cap + 1:
        method = INTER_AREA if new_height < height else INTER_LINEAR
        return (resize(rgb, (rgb.shape[1], new_height), interpolation=method),
                resize(alpha, (alpha.shape[1], new_height), interpolation=method))
    middle = new_height - 2 * cap
    method = INTER_AREA if middle < height - 2 * cap else INTER_LINEAR
    parts_rgb = [rgb[:cap], resize(rgb[cap:height - cap], (rgb.shape[1], middle), interpolation=method), rgb[height - cap:]]
    parts_a = [alpha[:cap], resize(alpha[cap:height - cap], (alpha.shape[1], middle), interpolation=method), alpha[height - cap:]]
    return np.concatenate(parts_rgb), np.concatenate(parts_a)


def plan_linear(image: np.ndarray, element: Element, direction: str) -> tuple[np.ndarray, np.ndarray]:
    """返回 (新元素 RGBA 贴图后的整幅 RGB, 新掩膜)，坐标为原图方向；底端锚定不动。"""
    img_up, mask_up = to_up(image, direction), to_up(element.mask, direction)
    top, bottom = extent(mask_up)
    cols = np.nonzero(mask_up[top:bottom + 1].any(axis=0))[0]
    left, right = int(cols.min()), int(cols.max())
    rgb = img_up[top:bottom + 1, left:right + 1].astype(np.float32)
    alpha = mask_up[top:bottom + 1, left:right + 1].astype(np.float32)
    new_rgb, new_alpha = stretch_cutout(rgb, alpha, int(round(element.target)))
    new_top = bottom - new_rgb.shape[0] + 1
    if new_top < 0:
        raise ValueError("no_room")
    canvas = np.zeros(img_up.shape[:2] + (4,), np.float32)
    canvas[new_top:bottom + 1, left:right + 1, :3] = new_rgb
    canvas[new_top:bottom + 1, left:right + 1, 3] = new_alpha
    canvas = from_up(canvas, direction)
    new_mask = canvas[..., 3] > 0.5
    if element.clip is not None:
        canvas[..., 3] *= element.clip
        new_mask &= element.clip
    return canvas, new_mask


def plan_area(image: np.ndarray, element: Element) -> tuple[np.ndarray, np.ndarray]:
    """整体缩放，以底边中点为锚点；面积与目标成比例。"""
    from cv2 import INTER_AREA, INTER_LINEAR, resize
    ys, xs = np.nonzero(element.mask)
    top, bottom, left, right = ys.min(), ys.max(), xs.min(), xs.max()
    scale = float(np.sqrt(element.target / element.measured))
    rgb = image[top:bottom + 1, left:right + 1].astype(np.float32)
    alpha = element.mask[top:bottom + 1, left:right + 1].astype(np.float32)
    height, width = max(int(round(rgb.shape[0] * scale)), 2), max(int(round(rgb.shape[1] * scale)), 2)
    method = INTER_AREA if scale < 1 else INTER_LINEAR
    rgb, alpha = resize(rgb, (width, height), interpolation=method), resize(alpha, (width, height), interpolation=method)
    center = (left + right) / 2
    new_left, new_top = int(round(center - width / 2)), bottom - height + 1
    if new_top < 0 or new_left < 0 or new_left + width > image.shape[1]:
        raise ValueError("no_room")
    canvas = np.zeros(image.shape[:2] + (4,), np.float32)
    canvas[new_top:bottom + 1, new_left:new_left + width, :3] = rgb
    canvas[new_top:bottom + 1, new_left:new_left + width, 3] = alpha
    return canvas, canvas[..., 3] > 0.5


def dilate(mask: np.ndarray, pixels: int) -> np.ndarray:
    import cv2
    if pixels <= 0:
        return mask.copy()
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * pixels + 1, 2 * pixels + 1))
    return cv2.dilate(mask.astype(np.uint8), kernel) > 0


def composite(image: np.ndarray, canvas: np.ndarray, feather: int = 1) -> np.ndarray:
    import cv2
    alpha = canvas[..., 3]
    if feather:
        alpha = cv2.GaussianBlur(alpha, (2 * feather + 1, 2 * feather + 1), 0)
    alpha = alpha[..., None]
    out = image.astype(np.float32) * (1 - alpha) + canvas[..., :3] * alpha
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


class LamaInpainter:
    SIZE = 512

    def __init__(self, path: Path = LAMA_PATH):
        import onnxruntime as ort
        self.session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])

    def __call__(self, image: np.ndarray, hole: np.ndarray) -> np.ndarray:
        import cv2
        if not hole.any():
            return image.copy()
        height, width = hole.shape
        ys, xs = np.nonzero(hole)
        margin = max(32, int(0.5 * max(np.ptp(ys), np.ptp(xs))))
        y0, y1 = max(ys.min() - margin, 0), min(ys.max() + margin + 1, height)
        x0, x1 = max(xs.min() - margin, 0), min(xs.max() + margin + 1, width)
        side = max(y1 - y0, x1 - x0, self.SIZE)
        side = min(side, height, width)
        cy, cx = (y0 + y1) // 2, (x0 + x1) // 2
        y0, x0 = int(np.clip(cy - side // 2, 0, height - side)), int(np.clip(cx - side // 2, 0, width - side))
        y1, x1 = y0 + side, x0 + side
        if (ys.min() < y0 or ys.max() >= y1 or xs.min() < x0 or xs.max() >= x1):
            y0, y1, x0, x1 = 0, height, 0, width
        crop, crop_hole = image[y0:y1, x0:x1], hole[y0:y1, x0:x1]
        size = (self.SIZE, self.SIZE)
        small = cv2.resize(crop, size, interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        small_hole = (cv2.resize(crop_hole.astype(np.uint8), size, interpolation=cv2.INTER_NEAREST) > 0).astype(np.float32)
        small_hole = dilate(small_hole > 0, 1).astype(np.float32)
        result = self.session.run(None, {"image": small.transpose(2, 0, 1)[None], "mask": small_hole[None, None]})[0][0]
        result = result.transpose(1, 2, 0)
        result = result if result.max() > 1.5 else result * 255
        result = cv2.resize(np.clip(result, 0, 255).astype(np.uint8), (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_CUBIC)
        out = image.copy()
        region = out[y0:y1, x0:x1]
        region[crop_hole] = result[crop_hole]
        return out


class SamSegmenter:
    def __init__(self, directory: Path = SAM_DIR):
        os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
        import torch
        from transformers import Sam2Model, Sam2Processor
        from transformers.utils import logging
        logging.set_verbosity_error()
        self.torch = torch
        self.processor = Sam2Processor.from_pretrained(directory)
        self.model = Sam2Model.from_pretrained(directory).eval()

    def __call__(self, image: np.ndarray, boxes: list[list[int]]) -> list[np.ndarray]:
        if not boxes:
            return []
        pil = Image.fromarray(image)
        inputs = self.processor(images=pil, input_boxes=[[list(map(float, box)) for box in boxes]], return_tensors="pt")
        with self.torch.inference_mode():
            output = self.model(**inputs, multimask_output=False)
        masks = self.processor.post_process_masks(output.pred_masks, inputs["original_sizes"])[0]
        result = []
        for box, mask in zip(boxes, masks):
            mask = mask[0].numpy() > 0
            x0, y0, x1, y1 = box
            pad = max(6, int(0.04 * max(x1 - x0, y1 - y0)))
            window = np.zeros_like(mask)
            window[max(y0 - pad, 0):y1 + pad + 1, max(x0 - pad, 0):x1 + pad + 1] = True
            result.append(largest_component(mask & window))
        return result


def headroom(element_mask: np.ndarray, text_boxes: list[list[int]], direction: str, gap: int = 10) -> float:
    """元素沿增长方向还能伸到多长：碰到图像边或别的文字框为止（只处理向上、向右）。"""
    ys, xs = np.nonzero(element_mask)
    if direction == "up":
        bottom, left, right, limit = ys.max(), xs.min(), xs.max(), 0
        for x0, y0, x1, y1 in text_boxes:
            if x1 >= left and x0 <= right and y1 <= ys.min() + 2:
                limit = max(limit, y1 + gap)
        return float(bottom - limit + 1)
    if direction == "right":
        left, top, bottom, limit = xs.min(), ys.min(), ys.max(), element_mask.shape[1] - 1
        for x0, y0, x1, y1 in text_boxes:
            if y1 >= top and y0 <= bottom and x0 >= xs.max() - 2:
                limit = min(limit, x0 - gap)
        return float(limit - left + 1)
    return float("inf")


@dataclass
class Correction:
    image: np.ndarray
    elements: list[Element]
    k: float
    status: str
    changed: np.ndarray
    reasons: list[str]


def correct(image: np.ndarray, elements: list[Element], encoding: str, direction: str,
            inpaint, text_boxes: list[list[int]] | None = None, tolerance: float = 0.02,
            min_pixels: float = 3.0, max_changed: float = 0.25) -> Correction:
    """S2–S4：测量、定目标、逐个编辑。不做自检（见 self_check）。"""
    if encoding not in SUPPORTED:
        return Correction(image, elements, 0.0, "abandoned", np.zeros(image.shape[:2], bool), [f"unsupported_encoding:{encoding}"])
    text_boxes = text_boxes or []
    for element in elements:
        element.measured = measure(element.mask, "area" if encoding == "area" else "height", "up" if encoding == "area" else direction)
    values = [element.value for element in elements]
    cap = None
    if encoding in LINEAR and direction in ("up", "right"):
        cap = min(headroom(element.mask, text_boxes, direction) / element.value for element in elements if element.value > 0)
    k = fit_scale([element.measured for element in elements], values, cap)
    largest = max(k * value for value in values)
    allowed = max(tolerance * largest, min_pixels)
    out, changed = image.copy(), np.zeros(image.shape[:2], bool)
    reasons = []
    for element in elements:
        element.target = max(k * element.value, 1.0)
        if encoding == "area":
            off = abs(np.sqrt(element.measured) - np.sqrt(element.target)) / np.sqrt(largest)
            needs = off > tolerance
        else:
            needs = abs(element.measured - element.target) > allowed
        if not needs:
            continue
        try:
            canvas, new_mask = (plan_area(image, element) if encoding == "area" else plan_linear(image, element, direction))
        except ValueError as error:
            reasons.append(f"{element.label}:{error}")
            continue
        hole = dilate(element.mask, 4) & ~dilate(new_mask, 1)
        if element.clip is not None:
            hole &= dilate(element.clip, 4)
        out = inpaint(out, hole)
        out = composite(out, canvas)
        element.edited, element.new_mask = True, new_mask
        changed |= hole | dilate(canvas[..., 3] > 0, 3)
    status = "edited" if any(element.edited for element in elements) else "unchanged"
    if reasons:
        status = "abandoned"
    if changed.mean() > max_changed:
        status, reasons = "abandoned", reasons + [f"changed_share:{changed.mean():.3f}"]
    return Correction(out, elements, k, status, changed, reasons)


def self_check(result: Correction, remeasured: list[float], tolerance: float = 0.02, min_pixels: float = 3.0,
               encoding: str = "height") -> dict:
    """S5：修正后重新测量的大小与目标比较。"""
    targets = [element.target for element in result.elements]
    largest = max(targets)
    errors = []
    for target, value in zip(targets, remeasured):
        if encoding == "area":
            errors.append(abs(np.sqrt(value) - np.sqrt(target)) / np.sqrt(largest))
        else:
            errors.append(max(abs(value - target) - min_pixels, 0) / largest)
    return {"max_error": round(float(max(errors)), 4), "errors": [round(float(e), 4) for e in errors],
            "pass": bool(max(errors) <= tolerance)}


def relative_error(measured: list[float], values: list[float]) -> float:
    """比例误差（百分点）：各元素相对最大元素的比例与真实比例之差的平均值。面积编码时传入面积。"""
    top, true_top = max(measured), max(values)
    return round(float(np.mean([abs(m / top - v / true_top) * 100 for m, v in zip(measured, values)])), 2)
