"""v17 设计稿代码修正：S1 解析（视觉模型）→ S2 分割测量 → S3 定目标 → S4 编辑 → S5 自检。本地部分只用 CPU。"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

os.environ["CUDA_VISIBLE_DEVICES"] = ""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel, Field

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.correct import (SUPPORTED, Element, LamaInpainter, SamSegmenter, correct, dilate, measure,  # noqa: E402
                               relative_error, self_check)
from chartmeta.data import load_brief  # noqa: E402
from chartmeta.image_api import credential  # noqa: E402
from chartmeta.vision_api import VisionJSONClient  # noqa: E402

OUT = ROOT / "runs/chart-correct-v17"
FONT = str(Path.home() / ".local/share/fonts/NotoSansCJKsc-Regular.otf")
FORMS = ["并排物件条", "台阶坡道", "单一主体分区", "容器填充", "群像单元", "放射或环形", "有机生长形态", "路径或流动",
         "地图或空间叠合", "层叠剖面", "其他"]
EASY_FORMS = {"并排物件条", "容器填充", "单一主体分区"}
DEV_RUNS = {"dev": ROOT / "runs/chart-design-v14"}


class ParsedElement(BaseModel):
    label: str
    bbox: list[int] = Field(description="承载数值的那部分图形的外框 [x0,y0,x1,y1]，像素")
    container_bbox: list[int] | None = Field(default=None, description="容器填充时容器本身的外框；否则为 null")


class Parse(BaseModel):
    carrier_form: str
    encoding: Literal["height", "length", "area", "fill_level", "count", "other"]
    direction: Literal["up", "down", "left", "right", "none"]
    perspective: bool
    shared_baseline: bool
    elements: list[ParsedElement]
    lookalikes: list[list[int]] = []
    missing: list[str] = []
    notes: str = ""


PARSE_PROMPT = """这是一张数据海报，宽 {width} 像素、高 {height} 像素，坐标原点在左上角。它用画面中的图形元素表示下面这组数据：
{rows}
单位：{unit}。
本地 OCR 找到的文字和位置（[x0,y0,x1,y1]）：
{ocr}

请找出每个类别对应的数据图形，并说明它用什么视觉属性表示数值：
- carrier_form：从 {forms} 中选一个最贴切的；
- encoding：height（竖直高度）、length（水平长度）、area（面积/整体大小）、fill_level（容器中的液面或填充高度）、count（数量）、other；
- direction：数值增大时图形向哪个方向长（up/down/left/right），面积或数量编码填 none；
- perspective：数据图形是否有明显透视（近大远小、斜向排列）；
- shared_baseline：各数据图形是否从同一条基线长出；
- elements：每个类别一项，label 必须与上面的类别名完全一致；bbox 只框住“随数值变化的那部分图形”，要紧贴边缘（例如柱体本身，不含标签文字、不含底座和背景）；fill_level 时 bbox 只框填充物，container_bbox 框容器；
- lookalikes：画面中与数据图形同类、但不对应任何类别的装饰元素外框；
- missing：画面中没有数据图形的类别名；
- notes：一句话说明判断依据。
坐标必须是整数像素，并且准确。"""


def load_config():
    config = tomllib.loads((ROOT / "config.thuvis.toml").read_text())
    config["vlm"]["timeout_s"] = 600
    return config, credential(config["image"], ROOT)


def source_dir(job: str) -> Path:
    return DEV_RUNS["dev"] / "images" / job


def brief_of(job: str) -> dict:
    return load_brief(job.split("-direct")[0].split("-concept")[0])


def parse_one(client: VisionJSONClient, job: str) -> dict:
    brief = brief_of(job)
    folder = source_dir(job)
    image = Image.open(folder / "raw.png")
    ocr = json.loads((folder / "ocr.json").read_text())["ocr"]
    rows = "\n".join(f"- {label}：{value:g}" for label, value in zip(brief["labels"], brief["values"]))
    ocr_text = "\n".join(f"- {item['text']} {item['box']}" for item in ocr)
    prompt = PARSE_PROMPT.format(width=image.width, height=image.height, rows=rows, unit=brief["unit"], ocr=ocr_text,
                                 forms="、".join(FORMS))
    return client.complete(f"parse-{job}", prompt, Parse, images=[folder / "raw.png"], max_tokens=16000)


def validate(parse: dict, brief: dict, size: tuple[int, int]) -> list[str]:
    problems = []
    labels = [element["label"] for element in parse["elements"]]
    if sorted(labels) != sorted(brief["labels"]):
        problems.append("labels_mismatch")
    for element in parse["elements"]:
        box = element["bbox"]
        if len(box) != 4 or box[0] >= box[2] or box[1] >= box[3] or box[0] < 0 or box[1] < 0 or box[2] > size[0] or box[3] > size[1]:
            problems.append(f"bad_box:{element['label']}")
    missing = [label for label in parse["missing"] if label in brief["labels"]]
    if missing:
        problems.append("missing:" + ",".join(missing))
    return problems


def tier(parse: dict) -> str:
    if parse["carrier_form"] == "台阶坡道":
        return "medium"
    if parse["carrier_form"] in EASY_FORMS and not parse["perspective"] and parse["encoding"] in SUPPORTED:
        return "easy"
    return "hard"


def overlay(image: np.ndarray, masks: list[np.ndarray], texts: list[str]) -> Image.Image:
    colors = [(230, 25, 75), (60, 180, 75), (255, 225, 25), (0, 130, 200), (245, 130, 48), (145, 30, 180), (70, 240, 240), (240, 50, 230)]
    out = image.astype(np.float32).copy()
    for index, mask in enumerate(masks):
        if mask is None:
            continue
        edge = dilate(mask, 2) & ~mask
        out[mask] = 0.6 * out[mask] + 0.4 * np.array(colors[index % len(colors)])
        out[edge] = colors[index % len(colors)]
    pil = Image.fromarray(out.astype(np.uint8))
    draw, font = ImageDraw.Draw(pil), ImageFont.truetype(FONT, 22)
    for index, text in enumerate(texts):
        draw.text((12, 12 + 28 * index), text, fill=colors[index % len(colors)], font=font, stroke_width=3, stroke_fill="white")
    return pil


def fix_one(job: str, parse: dict, segmenter: SamSegmenter, inpainter: LamaInpainter, out: Path) -> dict:
    started = time.perf_counter()
    brief, folder = brief_of(job), source_dir(job)
    image = np.asarray(Image.open(folder / "raw.png").convert("RGB"))
    ocr = json.loads((folder / "ocr.json").read_text())["ocr"]
    target_dir = out / job
    target_dir.mkdir(parents=True, exist_ok=True)
    record = {"job": job, "tier": tier(parse), "parse": parse, "status": None, "reasons": []}
    problems = validate(parse, brief, (image.shape[1], image.shape[0]))
    if problems:
        record.update(status="abandoned", reasons=problems)
        return finish(record, target_dir, started)
    if record["tier"] != "easy":
        record.update(status="skipped_tier")
        return finish(record, target_dir, started)
    order = {label: index for index, label in enumerate(brief["labels"])}
    parsed = sorted(parse["elements"], key=lambda element: order[element["label"]])
    masks = segmenter(image, [element["bbox"] for element in parsed])
    containers = segmenter(image, [element["container_bbox"] for element in parsed if element.get("container_bbox")])
    elements = []
    for element, mask in zip(parsed, masks):
        clip = None
        if element.get("container_bbox") and containers:
            clip = containers.pop(0)
        elements.append(Element(element["label"], brief["values"][order[element["label"]]], mask, clip=clip))
    if any(element.mask.sum() < 50 for element in elements):
        record.update(status="abandoned", reasons=["tiny_mask"])
        return finish(record, target_dir, started)
    encoding = "height" if parse["encoding"] == "fill_level" else parse["encoding"]
    direction = parse["direction"] if parse["direction"] != "none" else "up"
    measure_dir = "up" if encoding == "area" else direction
    before = [measure(element.mask, encoding if encoding == "area" else "height", measure_dir) for element in elements]
    text_boxes = [item["box"] for item in ocr]
    result = correct(image, elements, encoding, direction, inpainter, text_boxes)
    record.update(status=result.status, reasons=result.reasons, k=round(result.k, 4),
                  measured_before=[round(v, 1) for v in before], targets=[round(e.target, 1) for e in elements],
                  edited=[e.label for e in elements if e.edited],
                  error_before=relative_error(before, brief["values"]),
                  changed_share=round(float(result.changed.mean()), 4))
    overlay(image, [e.mask for e in elements], [f"{e.label} {e.value:g}: {m:.0f}px→{e.target:.0f}px" for e, m in zip(elements, before)]).save(target_dir / "parse.jpg", quality=85)
    if result.status == "edited":
        boxes = []
        for element in elements:
            mask = element.new_mask if element.edited else element.mask
            ys, xs = np.nonzero(mask)
            boxes.append([int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())])
        remasks = segmenter(result.image, boxes)
        after = [measure(mask, encoding if encoding == "area" else "height", measure_dir) for mask in remasks]
        check = self_check(result, after, encoding=encoding)
        outside_same = bool(np.array_equal(result.image[~result.changed], image[~result.changed]))
        record.update(measured_after=[round(v, 1) for v in after], error_after=relative_error(after, brief["values"]),
                      self_check=check, outside_identical=outside_same)
        if not (check["pass"] and outside_same):
            record["status"] = "abandoned"
            record["reasons"].append("self_check_failed")
        Image.fromarray(result.image).save(target_dir / "corrected.png")
        overlay(result.image, remasks, [f"{e.label}: {a:.0f}px (目标 {e.target:.0f})" for e, a in zip(elements, after)]).save(target_dir / "recheck.jpg", quality=85)
        side_by_side(image, result.image, result.changed, target_dir / "compare.jpg")
    return finish(record, target_dir, started)


def side_by_side(before: np.ndarray, after: np.ndarray, changed: np.ndarray, path: Path):
    diff = before.copy()
    diff[changed] = (0.4 * diff[changed] + [150, 0, 0]).astype(np.uint8)
    strip = np.concatenate([before, np.full((before.shape[0], 12, 3), 255, np.uint8), after,
                            np.full((before.shape[0], 12, 3), 255, np.uint8), diff], axis=1)
    pil = Image.fromarray(strip)
    pil.resize((pil.width // 2, pil.height // 2), Image.LANCZOS).save(path, quality=88)


def finish(record: dict, folder: Path, started: float) -> dict:
    record["seconds"] = round(time.perf_counter() - started, 1)
    (folder / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", required=True, help="逗号分隔的 job id，或 all-dev")
    parser.add_argument("--stage", choices=["parse", "fix", "both"], default="both")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--out", type=Path, default=OUT / "dev")
    args = parser.parse_args()
    jobs = sorted(p.name for p in (DEV_RUNS["dev"] / "images").iterdir()) if args.jobs == "all-dev" else args.jobs.split(",")
    calls = args.out / "calls"
    parses = {}
    if args.stage in ("parse", "both"):
        if not args.execute:
            parser.error("--execute is required for real API calls")
        config, key = load_config()
        client = VisionJSONClient(config["vlm"], key, calls)
        def run(job):
            try:
                return job, parse_one(client, job)
            except Exception as error:
                print(f"parse failed {job}: {error}", flush=True)
                return job, None
        with ThreadPoolExecutor(8) as pool:
            parses = {job: parse for job, parse in pool.map(run, jobs) if parse}
    else:
        for job in jobs:
            path = calls / f"parse-{job}.json"
            if path.exists() and json.loads(path.read_text()).get("state") == "completed":
                parses[job] = json.loads(path.read_text())["response_json"]
    print(f"parsed {len(parses)}/{len(jobs)}", flush=True)
    if args.stage == "parse":
        return
    segmenter, inpainter = SamSegmenter(), LamaInpainter()
    results = []
    for job in jobs:
        if job not in parses:
            continue
        record = fix_one(job, parses[job], segmenter, inpainter, args.out / "jobs")
        print(job, record["tier"], record["status"], record.get("error_before"), "→", record.get("error_after"),
              record.get("reasons"), f"{record['seconds']}s", flush=True)
        results.append(record)
    summary = args.out / "summary.json"
    old = {r["job"]: r for r in json.loads(summary.read_text())} if summary.exists() else {}
    old.update({r["job"]: r for r in results})
    summary.write_text(json.dumps(list(old.values()), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
