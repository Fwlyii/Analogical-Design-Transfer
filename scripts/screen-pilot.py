from __future__ import annotations

import argparse
import importlib.util
import json
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from PIL import Image
from pydantic import BaseModel, Field

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.data import compute_facts, load_brief  # noqa: E402
from chartmeta.figurative import score_reading  # noqa: E402
from chartmeta.image_api import ImageAPIError, credential, generate_one, save_record  # noqa: E402
from chartmeta.screen import CATEGORY_RULE, acceleration, anchor_text, trend_rule, check_numbers, mask_numbers, ocr_texts, screen_verdict, shape_metrics  # noqa: E402
from chartmeta.vision_api import VisionJSONClient  # noqa: E402

spec = importlib.util.spec_from_file_location("contour_pilot", ROOT / "scripts/contour-pilot.py")
pilot = importlib.util.module_from_spec(spec)
sys.modules["contour_pilot"] = pilot
spec.loader.exec_module(pilot)

V3 = ROOT / "runs/chart-figurative-v3"
SEED = 20261122
REPEATS = 4
ALLOWED = {"b-maternal": {"2020", "10", "2023"}, "b-food": {"2018", "2"}, "b-plastic": {"2017", "2022"},
           "b-solar": {"2026"}, "b-child": {"100", "2025", "2015"}}
YEAR_CONTEXT = {"b-maternal": "数据年份为 2020 年，来源为 WHO 等 (2023) / Our World in Data",
                "b-food": "数据来源为 Poore & Nemecek (2018) / Our World in Data",
                "b-plastic": "数据来源为 Geyer et al. (2017)、OECD (2022) / Our World in Data",
                "b-solar": "数据来源为 Ember、Energy Institute (2026) / Our World in Data",
                "b-child": "数据来源为 UN IGME (2025)、Gapminder / Our World in Data"}
PLAIN_MESSAGE = {"b-maternal": "出生地极大地影响母亲能否安全分娩，各国差距悬殊",
                 "b-food": "每千克牛肉的温室气体排放远超其他食物",
                 "b-plastic": "全球塑料年产量七十年间大幅增长，而且越涨越快",
                 "b-solar": "全球太阳能发电量二十年间爆发式增长，而且越涨越快",
                 "b-child": "七十年间全球五岁以下儿童死亡率大幅下降，但近年下降逐渐放缓"}
NO_RATIO = ("画面中禁止出现任何倍数、比值、百分比、增量、推算或总结性数字（例如“约 X 倍”“相差 X”），"
            "差距只能靠数据载体本身的大小来表现。")


def plain_message(brief):
    return PLAIN_MESSAGE.get(brief["brief_id"]) or brief.get("plain_message") or brief["message"]


def brief_context(brief):
    return YEAR_CONTEXT.get(brief["brief_id"]) or brief.get("context", "")


def allowed_numbers(brief):
    return ALLOWED.get(brief["brief_id"], set()) | set(brief.get("allowed_numbers", []))


def task_text(brief):
    pairs = "、".join(f"{label} {value:g}" for label, value in zip(brief["labels"], brief["values"]))
    return (f"指标：{brief['metric']}；单位：{brief['unit']}；数据：{pairs}。\n核心信息：{plain_message(brief)}\n"
            f"受众：{brief['audience']}；语气：{brief['tone']}；主题领域：{brief['topic_domain']}。\n"
            f"需要回避的套路：{'、'.join(brief['cliches'])}。")


def strip_ratios(text):
    clauses = re.split(r"(?<=[，。；;])", text)
    return "".join(clause for clause in clauses if not re.search(r"倍|比值|之比|%|百分", clause))


class SceneConcept(BaseModel):
    concept_id: str
    pattern_id: str = Field(description="使用的套路编号；不使用写 none")
    scene: str = Field(description="完整画面：场景、主体、光影、色彩、构图")
    data_carrier: str = Field(description="场景中承载数据的那一组元素，例如“六级逐渐变短的石台”，每个类别一个")
    dimension: Literal["长度", "高度"] = Field(description="载体的哪一维与数值成正比")
    metaphor: str = Field(description="为什么这个载体能表达数据的含义")
    title: str = Field(description="主标题，中文，不超过14字")
    cliche_check: str


class SceneConcepts(BaseModel):
    concepts: list[SceneConcept]


def proportions(brief):
    peak = max(brief["values"])
    parts = []
    for label, value in zip(brief["labels"], brief["values"]):
        share = value / peak * 100
        text = f"{label} {share:.1f}%" if share >= 1 else f"{label} {share:.1f}%（极小，只画成很短的一小截，不要放大）"
        parts.append(text)
    return "、".join(parts)


def fixed_text(brief, title):
    data = "、".join(f"{label} {value:g}" for label, value in zip(brief["labels"], brief["values"]))
    return (f"画面文字逐字照抄，不得增删：标题「{title}」；副标题「{brief['metric']}（{brief['unit']}）」；"
            f"每个载体旁印类别名与数值：{data}；底部来源「数据：{brief['source_short']}」。"
            "除以上文字外，严禁出现任何其他文字、数字、刻度、倍数、百分比或注释；上面的百分比只用于绘图，不要印出来。")


ACCEL_RULE = ("这是一组越往后增长越快的时间序列。载体必须让人一眼看出“越涨越快”：优先选择本身就能呈现加速趋势的结构，"
              "例如越来越陡的坡道、越往上越厚的堆叠层、沿时间轴隆起成曲线的堆积体、逐级拉大的台阶；"
              "每个年份对应其中一个可分辨的部分（一层、一段、一级），其高度或长度与数值成正比。"
              "避免八条平行的带子或柱子这种只能逐个比较的排法。")


def scene_prompt(brief, concept, anchors=""):
    extra = [f"比例参照（只用于绘图，不要印出）：{anchors}"] if anchors else []
    return "\n".join(extra + [
        "设计一张精美的竖版信息图海报：获奖信息设计水准，电影感光影，构图有设计感，数据就是画面的一部分。",
        f"画面：{concept['scene']}",
        f"数据载体：{concept['data_carrier']}，用其{concept['dimension']}表示数值，每个类别一个，彼此清楚分开。",
        f"各载体的{concept['dimension']}必须严格按以下比例（以最大者为 100%）：{proportions(brief)}。真实呈现悬殊差距，不要为了好看而拉近。",
        f"含义：{concept['metaphor']}", fixed_text(brief, concept["title"]), NO_RATIO, f"回避：{concept['cliche_check']}"])


def direct_prompt(brief):
    data = "；".join(f"{label}：{value:g}" for label, value in zip(brief["labels"], brief["values"]))
    return "\n".join([
        "请把下面的数据设计成一张有隐喻、有设计感的竖版信息图海报，要美观并且信息准确。",
        f"指标：{brief['metric']}（{brief['unit']}）。数据：{data}。核心信息：{plain_message(brief)}。语气：{brief['tone']}。",
        f"底部注明来源：数据：{brief['source_short']}。所有类别名称和数值都要清楚印出。", NO_RATIO,
        f"画面中必须有一组与主题相关的元素充当数据形状，每个类别一个，其长度或高度严格按以下比例（以最大者为 100%）：{proportions(brief)}。"
        "百分比只用于绘图，不要印出来。"])


def plan(client, brief, out, variant="base"):
    path = out / f"{brief['brief_id']}-concepts.json"
    if variant == "anchor":
        selected = json.loads((ROOT / "runs/chart-screen-v6" / brief["brief_id"] / path.name).read_text())["selected"]
        jobs = [{"job_id": f"{brief['brief_id']}-scene{rank}-r{repeat}", "arm": f"anchor-scene{rank}", "concept": concept,
                 "prompt": scene_prompt(brief, concept, anchor_text(brief["labels"], brief["values"], concept["dimension"]))
                 + f"\n（独立第 {repeat} 稿。）"}
                for rank, concept in enumerate(selected, start=1) for repeat in range(1, REPEATS + 1)]
        save_record(out / "jobs.json", {"jobs": jobs})
        return jobs
    patterns = json.loads((V3 / "patterns.json").read_text())["patterns"]
    task = task_text(brief)
    if variant == "typed":
        type_rule = trend_rule(brief["labels"], brief["values"]) if brief["kind"] == "time" else CATEGORY_RULE
    else:
        type_rule = ACCEL_RULE if variant == "accel" else ""
    concepts = client.complete(
        f"{brief['brief_id']}-scene-concepts",
        f"为下列数据设计 6 个信息图海报方案。\n{task}\n可参考的设计套路：\n" + json.dumps(patterns, ensure_ascii=False)
        + "\n要求：每个方案都是一个完整、有氛围的场景，场景中有一组元素本身就是数据形状（例如台阶、柱子、绳索、光束、植物），"
          "每个类别一个，其长度或高度与数值成正比，读者不看数字也能比较大小。不要画成普通柱状图加装饰。"
          "至少 4 个方案明确采用一种套路并填写 pattern_id。方案之间场景要明显不同，避开陈词滥调。"
          "场景描述中不要写任何倍数、比值、百分比或推算文字。" + type_rule,
        SceneConcepts, max_tokens=8000)["concepts"][:6]
    for concept in concepts:
        for field in ("scene", "data_carrier", "metaphor"):
            concept[field] = strip_ratios(concept[field])
    shown = [{"id": f"S{index + 1}", **concept} for index, concept in enumerate(concepts)]
    ranking = client.complete(
        f"{brief['brief_id']}-scene-rank",
        f"以下是同一需求的 {len(shown)} 个海报方案。\n{task}\n请按画成海报后的综合效果排序：场景是否切题有感染力、"
        "数据载体是否自然属于场景且能按比例画出（包括极小的值）、是否新颖美观"
        + ("、能否一眼看出越涨越快" if variant == "accel" else "、载体形状能否一眼看出数据趋势" if variant == "typed" and brief["kind"] == "time" else "")
        + "。\n" + json.dumps(shown, ensure_ascii=False), pilot.Ranking)
    order = [key for key in ranking["ranking"] if key in {item["id"] for item in shown}]
    selected = [next(item for item in shown if item["id"] == key) for key in order[:2]]
    save_record(path, {"concepts": shown, "ranking": ranking, "selected": selected})
    jobs = []
    for rank, concept in enumerate(selected, start=1):
        anchors = anchor_text(brief["labels"], brief["values"], concept["dimension"]) if variant in ("accel", "typed") else ""
        for repeat in range(1, REPEATS + 1):
            jobs.append({"job_id": f"{brief['brief_id']}-scene{rank}-r{repeat}", "arm": ("accel-" if variant == "accel" else "") + f"scene{rank}",
                         "concept": concept, "prompt": scene_prompt(brief, concept, anchors) + f"\n（独立第 {repeat} 稿。）"})
    for repeat in range(1, REPEATS + 1 if variant in ("base", "typed") else 1):
        jobs.append({"job_id": f"{brief['brief_id']}-direct-r{repeat}", "arm": "direct", "concept": None,
                     "prompt": direct_prompt(brief) + f"\n（独立第 {repeat} 稿。）"})
    save_record(out / "jobs.json", {"jobs": jobs})
    return jobs


def generate(config, key, jobs, out):
    def run(job):
        client, download = pilot.image_client(config)
        try:
            with client, download:
                generate_one(config, job, out / "images" / job["job_id"], key, client, download)
            return job["job_id"], None
        except ImageAPIError as error:
            return job["job_id"], str(error)

    with ThreadPoolExecutor(max_workers=4) as pool:
        return {job_id: error for job_id, error in pool.map(run, jobs) if error}


def screen(config, key, brief, jobs, out):
    clients = {name: VisionJSONClient({**config["vlm"], "model": model}, key, out / f"calls-{name}")
               for name, model in pilot.REVIEWERS.items()}
    context = "补充背景：" + brief_context(brief) + "；由给定数据正确计算出的倍数不算错误。"
    done = [job for job in jobs if (out / "images" / job["job_id"] / "raw.png").exists()]
    prepared = {}
    for job in done:
        folder = out / "images" / job["job_id"]
        texts = ocr_texts(folder / "raw.png")
        masked, count = mask_numbers(Image.open(folder / "raw.png"), texts)
        masked.save(folder / "masked.png")
        extra = ocr_texts(folder / "raw.png", upscale=2)
        prepared[job["job_id"]] = {"ocr": texts, "ocr_upscaled": extra,
                                   "numbers": check_numbers([item for item in texts + extra if "World" not in item["text"]],
                                                            brief["values"], allowed_numbers(brief), brief["labels"]),
                                   "masked_regions": count}
        save_record(folder / "ocr.json", prepared[job["job_id"]])

    def blind(item):
        reviewer, job_id = item
        result = clients[reviewer].complete(
            f"masked-{job_id}",
            "图中的数字已被遮住。请找出与各类别对应的数据形状（画面中代表该类别的元素），只依据它的长度、高度或大小，"
            f"估计以下类别的相对大小（最大者为 100）：{'、'.join(brief['labels'])}。找不到某类别对应的形状就填 null。",
            pilot.Masked, [out / "images" / job_id / "masked.png"])
        metrics = shape_metrics(result["readings"], brief["labels"], brief["values"])
        if brief["kind"] == "time":
            metrics["acceleration"] = acceleration(result["readings"], brief["labels"], brief["values"])
        return reviewer, job_id, metrics

    def single(item):
        reviewer, job_id = item
        result = clients[reviewer].complete(
            f"review-{job_id}",
            "请像第一次看到这张信息图的普通读者一样作答。先写第一眼印象、主要画面主体、图想说明什么及联想到的含义；"
            f"然后逐个读取以下类别：{'、'.join(brief['labels'])}。printed_value 只填图中印刷的数字；visual_percent 只依据数据形状本身估计相对大小，最大者为 100。"
            f"按 1—5 评分并列出致命问题。另外核对：给定数据为 {dict(zip(brief['labels'], brief['values']))}，单位 {brief['unit']}；"
            "图中任何与此不符或无法由此推出的刻度、倍数、推算、单位、注释，列入 invented_text_errors。" + context,
            pilot.Review, [out / "images" / job_id / "raw.png"])
        result["scores"] = score_reading(result["readings"], brief["labels"], brief["values"])
        return reviewer, job_id, result

    tasks = [(reviewer, job["job_id"]) for reviewer in pilot.REVIEWERS for job in done]
    shapes, reviews = {job_id: {} for job_id in prepared}, {job_id: {} for job_id in prepared}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for outcome in pool.map(lambda item: pilot._safe(blind, item), tasks):
            if outcome:
                shapes[outcome[1]][outcome[0]] = outcome[2]
        for outcome in pool.map(lambda item: pilot._safe(single, item), tasks):
            if outcome:
                reviews[outcome[1]][outcome[0]] = outcome[2]
    records = {}
    for job in done:
        job_id = job["job_id"]
        numbers = dict(prepared[job_id]["numbers"])
        confirmed = [value for value in numbers["values_missing"]
                     if len(reviews[job_id]) == len(pilot.REVIEWERS) and all(
                         any(detail["printed_correct"] and f"{detail['truth']:g}" == value for detail in result["scores"]["details"])
                         for result in reviews[job_id].values())]
        numbers["ocr_missed_but_read_by_both_reviewers"] = confirmed
        numbers["values_missing"] = [value for value in numbers["values_missing"] if value not in confirmed]
        prepared[job_id]["numbers"] = numbers
        verdict = screen_verdict(numbers, shapes[job_id], len(brief["labels"]))
        lost = [reviewer for reviewer, shape in shapes[job_id].items() if "acceleration" in shape and not shape["acceleration"]["kept"]]
        if lost:
            verdict = {**verdict, "pass": False, "reasons": verdict["reasons"] + ["加速未画出：" + "、".join(lost)]}
        if len(shapes[job_id]) < len(pilot.REVIEWERS):
            verdict = {**verdict, "pass": False, "reasons": verdict["reasons"] + ["评审调用失败"]}
        scored = {reviewer: {field: result[field] for field in ("aesthetic", "readability", "integration", "metaphor_clarity")}
                  for reviewer, result in reviews[job_id].items()}
        values = [value for item in scored.values() for value in (item["aesthetic"], item["metaphor_clarity"])]
        records[job_id] = {"arm": job["arm"], "numbers": prepared[job_id]["numbers"], "shapes": shapes[job_id], "verdict": verdict,
                           "scores": scored, "quality": round(sum(values) / len(values), 2) if values else None}
        print(f"  {job_id}: {'PASS' if verdict['pass'] else 'fail'} quality={records[job_id]['quality']} {verdict['reasons']}", flush=True)
    arms = {}
    for record in records.values():
        bucket = arms.setdefault(record["arm"], {"n": 0, "pass": 0, "quality": [], "mean_mae": []})
        bucket["n"] += 1
        bucket["pass"] += record["verdict"]["pass"]
        if record["quality"] is not None:
            bucket["quality"].append(record["quality"])
        if record["verdict"]["mean_mae"] is not None:
            bucket["mean_mae"].append(record["verdict"]["mean_mae"])
    for bucket in arms.values():
        for field in ("quality", "mean_mae"):
            bucket[field] = round(sum(bucket[field]) / len(bucket[field]), 2) if bucket[field] else None
    best = {}
    for job_id, record in records.items():
        if record["verdict"]["pass"] and (record["arm"] not in best or record["quality"] > records[best[record["arm"]]]["quality"]):
            best[record["arm"]] = job_id
    summary = {"arms": arms, "selected": best}
    save_record(out / "results.json", {"summary": summary, "records": records, "reviews": reviews})
    return summary


def main():
    parser = argparse.ArgumentParser(description="Route A: scene-carried data, generate several drafts, screen automatically.")
    parser.add_argument("--brief", default="b-maternal")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--variant", choices=["base", "anchor", "accel", "typed"], default="base")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--stop-after", choices=["plan", "generate"], default=None)
    args = parser.parse_args()
    if args.out is None:
        args.out = ROOT / "runs/chart-screen-v6" / args.brief if args.variant == "base" else (ROOT / "runs/chart-screen-v8" / args.brief if args.variant == "typed"
                                                                                                    else ROOT / "runs/chart-screen-v7" / f"{args.brief}-{args.variant}")
    if not args.execute:
        parser.error("--execute is required for real API calls")
    args.out.mkdir(parents=True, exist_ok=True)
    config = tomllib.loads((ROOT / "config.image-inferera.toml").read_text())
    image_config = {**config["image"], "size": "1024x1536", "timeout_s": 400}
    key = credential(config["image"], ROOT)
    brief = load_brief(args.brief)
    planner = VisionJSONClient(config["vlm"], key, args.out / "calls")
    jobs = plan(planner, brief, args.out, args.variant)
    print(f"Planned {len(jobs)} images", flush=True)
    if args.stop_after == "plan":
        return
    print("generation failures:", generate(image_config, key, jobs, args.out), flush=True)
    if args.stop_after == "generate":
        return
    print(json.dumps(screen(config, key, brief, jobs, args.out), ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
