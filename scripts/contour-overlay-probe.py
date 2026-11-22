from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.contour import CONTENT, _place, extract_silhouette, extract_subject, overlay_contour_data  # noqa: E402
from chartmeta.data import load_brief  # noqa: E402
from chartmeta.figurative import CANVAS, score_reading, spearman, win_rates  # noqa: E402
from chartmeta.image_api import ImageAPIError, credential, generate_one, save_record  # noqa: E402
from chartmeta.vision_api import VisionJSONClient  # noqa: E402

spec = importlib.util.spec_from_file_location("contour_pilot", ROOT / "scripts/contour-pilot.py")
pilot = importlib.util.module_from_spec(spec)
sys.modules["contour_pilot"] = pilot
spec.loader.exec_module(pilot)

V4 = ROOT / "runs/chart-contour-v4"
BRIEF = "b-maternal"
SEED = 20261121
BASELINES = {"M2": "b-maternal-free-contour-r1", "M3": "b-maternal-library-contour-r1", "M4": "b-maternal-free-contour-r2",
             "M5": "b-maternal-library-contour-r2", "M6": "b-maternal-direct-r2", "M7": "b-maternal-direct-r1"}
STYLE = ("风格：沉静克制的编辑插画，暖灰色纯色背景；人物以深炭色为主、少量赭色点缀，细腻的纸张颗粒与柔和光影；"
         "人物轮廓清晰完整，与背景有明确的明暗对比。")
FORBID = "严禁出现任何文字、数字、字母、线条、射线、箭头、图表、刻度、边框或水印。"
STYLE_V2 = ("风格：电影感的编辑插画，有真实的光影与空间氛围（例如黄昏逆光、窗边侧光、薄雾），色调温暖而沉重，质感细腻，"
            "达到获奖海报水准。人物是画面唯一主体，被光线勾勒出清晰完整的轮廓，与背景明暗对比明确。")
SPACE_V2 = ("人物右侧和画面顶部约五分之一是低细节、柔和渐变的背景（如雾气、暮色天空或空墙），只保留光影与颗粒质感，"
            "不放任何物体、人物、道具或纹样；后期将在这里排版数据与标题。")
REVIEW_CONTEXT = "补充背景：数据年份为 2020 年，来源为 WHO 等 (2023) / Our World in Data；由给定数据正确计算出的倍数不算错误。"
VERSION = "v1"


def placed_silhouette(group):
    mask = extract_silhouette(Image.open(V4 / "silhouettes" / f"{BRIEF}-{group}" / "raw.png"))
    placed, origin = _place(mask, 1.0, (CONTENT[0] + 40, CONTENT[1] + 60, CONTENT[2] - 420, CONTENT[3] - 40))
    full = np.zeros((CANVAS[1], CANVAS[0]), bool)
    full[origin[1]:origin[1] + placed.shape[0], origin[0]:origin[0] + placed.shape[1]] = placed
    return full


def layout_reference(group, out):
    target = out / "layout" / f"{group}.png"
    if target.exists():
        return target
    mask = extract_silhouette(Image.open(V4 / "silhouettes" / f"{BRIEF}-{group}" / "raw.png"))
    placed, origin = _place(mask, 1.0, (CONTENT[0] + 40, CONTENT[1] + 60, CONTENT[2] - 420, CONTENT[3] - 40))
    if VERSION == "v1":
        image = Image.new("RGB", CANVAS, (226, 221, 213))
        image.paste(Image.new("RGB", (placed.shape[1], placed.shape[0]), (160, 156, 150)), origin,
                    Image.fromarray((placed * 255).astype(np.uint8)))
    else:
        gradient = np.linspace(150, 95, CANVAS[1])[:, None, None] * np.array([1.0, 0.9, 0.78])
        image = Image.fromarray(np.broadcast_to(gradient, (CANVAS[1], CANVAS[0], 3)).astype(np.uint8))
        shape = Image.fromarray((placed_silhouette(group) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))
        image.paste(Image.new("RGB", CANVAS, (52, 44, 40)), (0, 0), shape)
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target)
    return target


def illustration_prompt(concept):
    if VERSION != "v1":
        return "\n".join([
            "输入图只是构图占位：深色模糊形状标出人物在画面中的位置、大小和姿态，请让人物占据同样的区域；它不代表画法，不要画成剪影。",
            f"绘制一张精美的竖版插画。主体：{concept['subject']}。姿态：{concept['silhouette_prompt'].replace('单一实心', '').replace('剪影', '人物')}",
            f"想传达的情绪与含义：{concept['metaphor']}", STYLE_V2, SPACE_V2,
            f"回避：{concept['cliche_check']}", FORBID])
    return "\n".join([
        "输入图是构图参考：灰色剪影标出了人物在画面中的位置、大小和姿态，请让人物占据同样的区域，人物以外保持空旷。",
        f"绘制一张精美的竖版编辑插画（杂志或获奖信息设计水准）。主体：{concept['subject']}。姿态：{concept['silhouette_prompt']}",
        f"想传达的情绪与含义：{concept['metaphor']}", STYLE,
        "人物以外的区域，尤其右侧和顶部，必须是干净平整的纯色背景，不要道具、地面、植物、装饰或纹样，后期将在这里排版数据。",
        f"回避：{concept['cliche_check']}", FORBID])


def plan(out):
    concepts = json.loads((V4 / f"{BRIEF}-contour-concepts.json").read_text())["selected"]
    jobs = []
    for group in ("library", "free"):
        reference = layout_reference(group, out)
        for repeat in (1, 2):
            jobs.append({"job_id": f"{BRIEF}-{group}-overlay-r{repeat}", "group": group, "repeat": repeat,
                         "concept": concepts[group], "inputs": [str(reference)],
                         "prompt": illustration_prompt(concepts[group]) + f"\n（独立第 {repeat} 稿。）"})
    save_record(out / "jobs.json", {"jobs": jobs})
    return jobs


def generate(config, key, jobs, out):
    def run(job):
        client, download = pilot.image_client(config)
        try:
            with client, download:
                generate_one(config, job, out / "illustrations" / job["job_id"], key, client, download,
                             images=[Path(path) for path in job["inputs"]])
            return job["job_id"], None
        except ImageAPIError as error:
            return job["job_id"], str(error)

    with ThreadPoolExecutor(max_workers=4) as pool:
        return {job_id: error for job_id, error in pool.map(run, jobs) if error}


def compose(brief, jobs, out):
    built = {}
    for job in jobs:
        source = out / "illustrations" / job["job_id"] / "raw.png"
        if not source.exists():
            continue
        illustration = Image.open(source).convert("RGB").resize(CANVAS)
        try:
            if VERSION == "v1":
                subject = extract_subject(illustration)
                style = {}
            else:
                prior = placed_silhouette(job["group"])
                subject = extract_subject(illustration, prior=prior)
                iou = (subject & prior).sum() / (subject | prior).sum()
                print(f"  {job['job_id']}: subject IoU with layout {iou:.3f}", flush=True)
                if iou < 0.6:
                    raise ValueError(f"subject_moved_iou_{iou:.3f}")
                style = {"marker": "tick", "scale_value": 500, "halo": True}
            image, geometry = overlay_contour_data(illustration, subject, brief["labels"], brief["values"], job["concept"]["side"],
                                                   job["concept"]["title"], f"{brief['metric']}（{brief['unit']}）",
                                                   f"数据：{brief['source_short']}", pilot.ratio_note(brief), **style)
        except ValueError as error:
            print(f"  {job['job_id']}: compose failed {error}", flush=True)
            continue
        folder = out / "posters" / job["job_id"]
        folder.mkdir(parents=True, exist_ok=True)
        image.save(folder / "poster.png")
        save_record(folder / "geometry.json", geometry)
        check = illustration.copy()
        tint = Image.new("RGB", CANVAS, (230, 40, 40))
        check.paste(tint, (0, 0), Image.fromarray((subject * 90).astype(np.uint8)))
        check.save(folder / "subject-mask.jpg", quality=85)
        print(f"  {job['job_id']}: problems={geometry['layout_problems']} longest={geometry['longest_px']}", flush=True)
        built[job["job_id"]] = folder / "poster.png"
    return built


def masked_copy(job_id, out):
    folder = out / "posters" / job_id
    geometry = json.loads((folder / "geometry.json").read_text())
    image = Image.open(folder / "poster.png").convert("RGB")
    draw = ImageDraw.Draw(image)
    for item in geometry["texts"]:
        if item["text"].replace(".", "").isdigit():
            left, top = item["xy"]
            width = item["size"] * 0.62 * len(item["text"]) + 30
            draw.rectangle([left - 16, top - 10, left + width, top + item["size"] + 16], fill=(128, 128, 128))
    target = folder / "masked.png"
    image.save(target)
    return target


def reviews(config, key, brief, built, out):
    clients = {name: VisionJSONClient({**config["vlm"], "model": model}, key, out / f"calls-{name}")
               for name, model in pilot.REVIEWERS.items()}
    images = {**built, **{f"v4-{code}": V4 / "images" / job / "raw.png" for code, job in BASELINES.items()
                          if VERSION == "v1" or code in ("M3", "M5", "M6", "M7")}}
    if VERSION != "v1":
        v1 = ROOT / "runs/chart-contour-overlay-probe/posters"
        images.update({f"v1-{name}": v1 / f"{BRIEF}-library-overlay-{name}" / "poster.png" for name in ("r1", "r2")})
    context = "" if VERSION == "v1" else REVIEW_CONTEXT

    def single(item):
        reviewer, job_id = item
        result = clients[reviewer].complete(
            f"review-{job_id}",
            "请像第一次看到这张信息图的普通读者一样作答。先写第一眼印象、主要画面主体、图想说明什么及联想到的含义；"
            f"然后逐个读取以下类别：{'、'.join(brief['labels'])}。printed_value 只填图中印刷的数字；visual_percent 只依据数据形状本身估计相对大小，最大者为 100。"
            f"按 1—5 评分并列出致命问题。另外核对：给定数据为 {dict(zip(brief['labels'], brief['values']))}，单位 {brief['unit']}；"
            "图中任何与此不符或无法由此推出的刻度、倍数、推算、单位、注释，列入 invented_text_errors。" + context,
            pilot.Review, [built[job_id]])
        result["scores"] = score_reading(result["readings"], brief["labels"], brief["values"])
        blind = clients[reviewer].complete(
            f"masked-{job_id}",
            f"图中的数字已被灰块遮住。请只依据数据形状本身的长度、高度或大小，估计以下类别的相对大小（最大者为 100）：{'、'.join(brief['labels'])}。",
            pilot.Masked, [masked_copy(job_id, out)])
        peak = max(brief["values"])
        lookup = {entry["label"].strip(): entry["visual_percent"] for entry in blind["readings"]}
        truth = [value / peak * 100 for label, value in zip(brief["labels"], brief["values"]) if lookup.get(label) is not None]
        read = [lookup[label] for label in brief["labels"] if lookup.get(label) is not None]
        result["masked"] = {"rank_corr": spearman(truth, read), "n": len(read),
                            "mae": round(sum(abs(a - b) for a, b in zip(truth, read)) / len(read), 2) if read else None}
        return reviewer, job_id, result

    results = {name: {} for name in pilot.REVIEWERS}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for outcome in pool.map(lambda item: pilot._safe(single, item), [(r, j) for r in pilot.REVIEWERS for j in built]):
            if outcome:
                results[outcome[0]][outcome[1]] = outcome[2]

    def compare(item):
        reviewer, first, second = item
        result = clients[reviewer].complete(
            f"pair-{first}--{second}",
            f"两张信息图展示相同数据（{brief['metric']}）。比较：overall 整体更适合公开发表（同时考虑美观、含义与数据可信）；"
            "aesthetic 更美观；meaning 含义更清晰有力。只能回答 1、2 或 tie。",
            pilot.Pair, [images[first], images[second]])
        return reviewer, {"brief_id": BRIEF, "first": first, "second": second, **result}

    tasks = []
    for first, second in itertools.combinations(sorted(images), 2):
        if random.Random(f"{SEED}-{first}-{second}").random() < 0.5:
            first, second = second, first
        tasks += [(reviewer, first, second) for reviewer in pilot.REVIEWERS]
    pairs = {name: [] for name in pilot.REVIEWERS}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for outcome in pool.map(lambda item: pilot._safe(compare, item), tasks):
            if outcome:
                pairs[outcome[0]].append(outcome[1])
    conditions = {name: ("overlay-" + name.split("-")[2] if name in built else "v1-overlay-library" if name.startswith("v1-") else
                         "v4-direct" if "direct" in BASELINES[name[3:]] else "v4-contour") for name in images}
    summary = {}
    for reviewer in pilot.REVIEWERS:
        summary[reviewer] = {
            "single": {job_id: {field: result[field] for field in ("aesthetic", "readability", "integration", "metaphor_clarity")}
                       | {"printed": result["scores"], "masked": result["masked"], "invented": len(result["invented_text_errors"]),
                          "fatal": len(result["fatal_issues"])} for job_id, result in results[reviewer].items()},
            "win_rates_by_image": {dimension: win_rates(pairs[reviewer], {name: name for name in images}, dimension)
                                   for dimension in ("overall", "aesthetic", "meaning")},
            "win_rates_by_condition": {dimension: win_rates(pairs[reviewer], conditions, dimension)
                                       for dimension in ("overall", "aesthetic", "meaning")}}
    save_record(out / "results.json", {"summary": summary, "reviews": results, "pairs": pairs})
    return summary


def main():
    parser = argparse.ArgumentParser(description="Probe: illustration first, program overlays exact contour data afterwards.")
    parser.add_argument("--version", choices=["v1", "v2"], default="v1")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--stop-after", choices=["plan", "generate", "compose"], default=None)
    args = parser.parse_args()
    global VERSION
    VERSION = args.version
    if args.out is None:
        args.out = ROOT / ("runs/chart-contour-overlay-probe" if VERSION == "v1" else f"runs/chart-contour-overlay-probe-{VERSION}")
    if not args.execute:
        parser.error("--execute is required for real API calls")
    args.out.mkdir(parents=True, exist_ok=True)
    config = tomllib.loads((ROOT / "config.image-inferera.toml").read_text())
    image_config = {**config["image"], "size": "1024x1536", "timeout_s": 400}
    key = credential(config["image"], ROOT)
    brief = load_brief(BRIEF)
    jobs = plan(args.out)
    if args.stop_after == "plan":
        return
    print("generation failures:", generate(image_config, key, jobs, args.out), flush=True)
    if args.stop_after == "generate":
        return
    built = compose(brief, jobs, args.out)
    if args.stop_after == "compose":
        return
    print(json.dumps(reviews(config, key, brief, built, args.out), ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
