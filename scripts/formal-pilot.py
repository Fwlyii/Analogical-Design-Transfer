from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import random
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image
from pydantic import Field

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.data import load_brief  # noqa: E402
from chartmeta.figurative import score_reading, win_rates  # noqa: E402
from chartmeta.image_api import ImageAPIError, credential, generate_one, save_record  # noqa: E402
from chartmeta.safety import SAFE_DESIGN, screen_prompt  # noqa: E402
from chartmeta.screen import (CATEGORY_RULE, anchor_text, check_numbers, mask_numbers, ocr_texts, screen_verdict,  # noqa: E402
                              shape_metrics, trend_rule, trend_share)
from chartmeta.vision_api import VisionJSONClient  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pilot = _load("contour_pilot", ROOT / "scripts/contour-pilot.py")
screen_pilot = _load("screen_pilot", ROOT / "scripts/screen-pilot.py")

BRIEFS = ("b-maternal", "b-food", "b-plastic", "b-solar", "b-child")
SEED = 20261123
CONCEPT_REPEATS = 3
REVIEW_TOKENS = 16000
RESULTS_NAME = "results.json"
RISK_ORDER = {"low": 0, "medium": 1, "high": 2}
DIRECT_REPEATS = 4
PATTERNS = ROOT / "runs/chart-figurative-v3/patterns.json"
READABILITY = ("可读性要求：正视或接近正视的视角，所有数据载体落在一条清楚可见的共同基线上；"
               "除数据载体外，画面中不得出现同类的多余元素（不能有未标注的额外台阶、柱子、条带等）；每个标签紧贴对应的载体。")
DIRECTION = ("意象方向必须与数据含义一致：例如数值下降是好事时，不要用枯萎、熄灭、变矮的生命这类负面意象；"
             "数值上升是坏事时，不要用茁壮、繁荣这类正面意象。")


class FormalReview(pilot.Review):
    shape_contradiction: bool = Field(description="是否存在明显的数据形状矛盾：数值小的形状反而更大、顺序颠倒、某类别缺少形状，"
                                                  "或出现未标注、可能被误读为数据的同类元素。轻微比例偏差不算。")
    shape_contradiction_note: str = Field(description="若为 true，说明具体矛盾；否则留空")


def type_rule(brief):
    return trend_rule(brief["labels"], brief["values"]) if brief["kind"] == "time" else CATEGORY_RULE


def concepts(client, brief, out):
    path = out / "concepts" / f"{brief['brief_id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    patterns = json.loads(PATTERNS.read_text())["patterns"]
    task = screen_pilot.task_text(brief)
    common = ("要求：每个方案都是一个完整、有氛围的场景，场景中有一组元素本身就是数据形状，每个类别一个，读者不看数字也能比较大小。"
              "不要画成普通柱状图加装饰。方案之间场景要明显不同，避开陈词滥调。场景描述中不要写任何倍数、比值、百分比或推算文字。"
              + type_rule(brief) + DIRECTION + SAFE_DESIGN)
    library = client.complete(f"{brief['brief_id']}-library", f"为下列数据设计 6 个信息图海报方案。\n{task}\n可参考的设计套路：\n"
                              + json.dumps(patterns, ensure_ascii=False) + "\n至少 4 个方案明确采用一种套路并填写 pattern_id。\n" + common,
                              screen_pilot.SceneConcepts, max_tokens=8000)["concepts"][:6]
    free = client.complete(f"{brief['brief_id']}-free", f"为下列数据设计 6 个信息图海报方案。\n{task}\npattern_id 一律写 none。\n" + common,
                           screen_pilot.SceneConcepts, max_tokens=8000)["concepts"][:6]
    pool = [("library", item) for item in library] + [("free", item) for item in free]
    for _, concept in pool:
        for field in ("scene", "data_carrier", "metaphor"):
            concept[field] = screen_pilot.strip_ratios(concept[field])
    random.Random(f"{SEED}-{brief['brief_id']}").shuffle(pool)
    anonymous = {f"P{index + 1}": item for index, item in enumerate(pool)}
    shown = [{"id": key, **{field: concept[field] for field in ("scene", "data_carrier", "dimension", "metaphor", "title")}}
             for key, (_, concept) in anonymous.items()]
    ranking = client.complete(
        f"{brief['brief_id']}-rank",
        f"以下是同一需求的 {len(shown)} 个海报方案。\n{task}\n请按画成海报后的综合效果排序：场景是否切题有感染力、"
        "数据载体是否自然属于场景且能按比例画出（包括极小的值）、载体形状能否体现数据规律、意象方向是否与数据含义一致、是否新颖美观。\n"
        + json.dumps(shown, ensure_ascii=False), pilot.Ranking)
    order = [key for key in ranking["ranking"] if key in anonymous] + [key for key in anonymous if key not in ranking["ranking"]]
    selected = {"library": [], "free": []}
    for key in order:
        group, concept = anonymous[key]
        if len(selected[group]) < 2:
            selected[group].append({**concept, "anonymous_id": key, "rank": order.index(key) + 1})
    save_record(path, {"library": library, "free": free, "ranking": ranking,
                       "anonymous_map": {key: group for key, (group, _) in anonymous.items()}, "selected": selected})
    return selected


def scene_prompt(brief, concept):
    anchors = anchor_text(brief["labels"], brief["values"], concept["dimension"])
    return screen_pilot.scene_prompt(brief, concept, anchors) + "\n" + READABILITY


def direct_prompt(brief):
    anchors = anchor_text(brief["labels"], brief["values"])
    return "\n".join([screen_pilot.direct_prompt(brief), f"载体要求：{type_rule(brief)}", f"比例参照（只用于绘图，不要印出）：{anchors}",
                      READABILITY, DIRECTION, SAFE_DESIGN])


def plan(client, briefs, out):
    jobs = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        selections = list(pool.map(lambda brief: concepts(client, brief, out), briefs))
    for brief, selected in zip(briefs, selections):
        for arm in ("library", "free"):
            for rank, concept in enumerate(selected[arm], start=1):
                for repeat in range(1, CONCEPT_REPEATS + 1):
                    jobs.append({"job_id": f"{brief['brief_id']}-{arm}{rank}-r{repeat}", "brief_id": brief["brief_id"], "arm": arm,
                                 "concept": concept, "prompt": scene_prompt(brief, concept) + f"\n（独立第 {repeat} 稿。）"})
        for repeat in range(1, DIRECT_REPEATS + 1):
            jobs.append({"job_id": f"{brief['brief_id']}-direct-r{repeat}", "brief_id": brief["brief_id"], "arm": "direct",
                         "concept": None, "prompt": direct_prompt(brief) + f"\n（独立第 {repeat} 稿。）"})
    save_record(out / "jobs.json", {"jobs": jobs})
    return jobs


def safety_screen(client, briefs, jobs, out):
    by_brief = {brief["brief_id"]: brief for brief in briefs}

    def check(job):
        brief = by_brief[job["brief_id"]]
        result = screen_prompt(client, f"safety-{job['job_id']}", job["prompt"])
        required = [f"{value:g}" for value in brief["values"]] + brief["labels"] + ([job["concept"]["title"]] if job["concept"] else [])
        missing = [item for item in required if item not in result["final_prompt"]]
        return job["job_id"], {**{field: result[field] for field in ("risk", "triggers", "rewritten")}, "missing_after_rewrite": missing,
                               "original_prompt": job["prompt"], "final_prompt": result["final_prompt"]}

    with ThreadPoolExecutor(max_workers=8) as pool:
        checks = dict(pool.map(check, jobs))
    kept = []
    for job in jobs:
        record = checks[job["job_id"]]
        job["safety"] = {field: record[field] for field in ("risk", "triggers", "rewritten", "missing_after_rewrite")}
        if record["missing_after_rewrite"]:
            job["skipped"] = "safety_rewrite_lost_required_text"
        else:
            job["prompt"] = record["final_prompt"]
            kept.append(job)
        print(f"  {job['job_id']}: {record['risk']} rewritten={record['rewritten']} missing={record['missing_after_rewrite']}", flush=True)
    save_record(out / "safety.json", checks)
    save_record(out / "jobs.json", {"jobs": jobs})
    return sorted(kept, key=lambda job: RISK_ORDER[job["safety"]["risk"]])


def should_trip(error: str, record: dict) -> bool:
    if error in ("http_401", "http_403"):
        return True
    detail = json.dumps(record.get("provider_error") or {}, ensure_ascii=False).lower()
    return error == "http_400" and any(word in detail for word in ("moderation", "safety", "content_policy", "content policy"))


def generate(config, key, jobs, out):
    halt = threading.Event()

    def run(job):
        if halt.is_set():
            return job["job_id"], "skipped_after_breaker"
        client, download = pilot.image_client(config)
        try:
            with client, download:
                generate_one(config, job, out / "images" / job["job_id"], key, client, download)
            return job["job_id"], None
        except ImageAPIError as error:
            record_path = out / "images" / job["job_id"] / "request.json"
            record = json.loads(record_path.read_text()) if record_path.exists() else {}
            if should_trip(str(error), record):
                halt.set()
                save_record(out / "breaker.json", {"job_id": job["job_id"], "error": str(error),
                                                   "provider_error": record.get("provider_error")})
            return job["job_id"], str(error)

    failures = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for job_id, error in pool.map(run, jobs):
            print(f"  {job_id}: {error or 'ok'}", flush=True)
            if error:
                failures[job_id] = error
    return failures


def evaluate(config, key, briefs, jobs, out):
    by_brief = {brief["brief_id"]: brief for brief in briefs}
    clients = {name: VisionJSONClient({**config["vlm"], "model": model}, key, out / f"calls-{name}")
               for name, model in pilot.REVIEWERS.items()}
    done = [job for job in jobs if (out / "images" / job["job_id"] / "raw.png").exists()]
    prepared = {}
    for job in done:
        brief, folder = by_brief[job["brief_id"]], out / "images" / job["job_id"]
        texts = ocr_texts(folder / "raw.png")
        masked, count = mask_numbers(Image.open(folder / "raw.png"), texts)
        masked.save(folder / "masked.png")
        extra = ocr_texts(folder / "raw.png", upscale=2)
        prepared[job["job_id"]] = {"numbers": check_numbers([item for item in texts + extra if "World" not in item["text"]], brief["values"],
                                                           screen_pilot.allowed_numbers(brief), brief["labels"]),
                                   "masked_regions": count}
        save_record(folder / "ocr.json", {"ocr": texts, "ocr_upscaled": extra, **prepared[job["job_id"]]})

    def blind(item):
        reviewer, job = item
        brief = by_brief[job["brief_id"]]
        result = clients[reviewer].complete(
            f"masked-{job['job_id']}",
            "图中的数字已被遮住。请找出与各类别对应的数据形状（画面中代表该类别的元素），只依据它的长度、高度或大小，"
            f"估计以下类别的相对大小（最大者为 100）：{'、'.join(brief['labels'])}。找不到某类别对应的形状就填 null。",
            pilot.Masked, [out / "images" / job["job_id"] / "masked.png"], max_tokens=REVIEW_TOKENS)
        metrics = shape_metrics(result["readings"], brief["labels"], brief["values"])
        if brief["kind"] == "time":
            metrics["trend"] = trend_share(result["readings"], brief["labels"], brief["values"])
        return reviewer, job["job_id"], metrics

    def single(item):
        reviewer, job = item
        brief = by_brief[job["brief_id"]]
        result = clients[reviewer].complete(
            f"review-{job['job_id']}",
            "请像第一次看到这张信息图的普通读者一样作答。先写第一眼印象、主要画面主体、图想说明什么及联想到的含义；"
            f"然后逐个读取以下类别：{'、'.join(brief['labels'])}。printed_value 只填图中印刷的数字；visual_percent 只依据数据形状本身估计相对大小，最大者为 100。"
            f"按 1—5 评分并列出致命问题。另外核对：给定数据为 {dict(zip(brief['labels'], brief['values']))}，单位 {brief['unit']}；"
            "图中任何与此不符或无法由此推出的刻度、倍数、推算、单位、注释，列入 invented_text_errors。"
            f"补充背景：{screen_pilot.brief_context(brief)}。",
            FormalReview, [out / "images" / job["job_id"] / "raw.png"], max_tokens=REVIEW_TOKENS)
        result["scores"] = score_reading(result["readings"], brief["labels"], brief["values"])
        return reviewer, job["job_id"], result

    tasks = [(reviewer, job) for reviewer in pilot.REVIEWERS for job in done]
    shapes, reviews = {job["job_id"]: {} for job in done}, {job["job_id"]: {} for job in done}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for outcome in pool.map(lambda item: pilot._safe(blind, item), tasks):
            if outcome:
                shapes[outcome[1]][outcome[0]] = outcome[2]
        for outcome in pool.map(lambda item: pilot._safe(single, item), tasks):
            if outcome:
                reviews[outcome[1]][outcome[0]] = outcome[2]
    records = {}
    for job in done:
        job_id, brief = job["job_id"], by_brief[job["brief_id"]]
        numbers = dict(prepared[job_id]["numbers"])
        complete = len(reviews[job_id]) == len(pilot.REVIEWERS)
        confirmed = [value for value in numbers["values_missing"] if complete and all(
            any(detail["printed_correct"] and f"{detail['truth']:g}" == value for detail in result["scores"]["details"])
            for result in reviews[job_id].values())]
        numbers["ocr_missed_but_read_by_both_reviewers"] = confirmed
        numbers["values_missing"] = [value for value in numbers["values_missing"] if value not in confirmed]
        verdict = screen_verdict(numbers, shapes[job_id], len(brief["labels"]))
        reasons = list(verdict["reasons"])
        if len(shapes[job_id]) < len(pilot.REVIEWERS) or not complete:
            reasons.append("评审调用失败")
        flat = [reviewer for reviewer, shape in shapes[job_id].items() if "trend" in shape and not shape["trend"]["kept"]]
        if flat:
            reasons.append("趋势未画出：" + "、".join(flat))
        flagged = [reviewer for reviewer, result in reviews[job_id].items() if result["shape_contradiction"]]
        if flagged:
            reasons.append("形状矛盾：" + "；".join(f"{reviewer} {reviews[job_id][reviewer]['shape_contradiction_note'][:60]}" for reviewer in flagged))
        values = [value for result in reviews[job_id].values() for value in (result["aesthetic"], result["metaphor_clarity"])]
        records[job_id] = {"brief_id": job["brief_id"], "arm": job["arm"], "numbers": numbers, "shapes": shapes[job_id],
                           "verdict": {"pass": not reasons, "reasons": reasons, "mean_mae": verdict["mean_mae"]},
                           "quality": round(sum(values) / len(values), 2) if values else None}
        print(f"  {job_id}: {'PASS' if not reasons else 'fail'} quality={records[job_id]['quality']} {reasons}", flush=True)
    best = {}
    for job_id, record in records.items():
        slot = (record["brief_id"], record["arm"])
        if record["verdict"]["pass"] and (slot not in best or record["quality"] > records[best[slot]]["quality"]):
            best[slot] = job_id

    def compare(item):
        reviewer, brief_id, first, second = item
        result = clients[reviewer].complete(
            f"pair-{first}--{second}",
            f"两张信息图展示相同数据（{by_brief[brief_id]['metric']}）。比较：overall 整体更适合公开发表（同时考虑美观、含义与数据可信）；"
            "aesthetic 更美观；meaning 含义更清晰有力。只能回答 1、2 或 tie。",
            pilot.Pair, [out / "images" / first / "raw.png", out / "images" / second / "raw.png"], max_tokens=REVIEW_TOKENS)
        return reviewer, {"brief_id": brief_id, "first": first, "second": second, **result}

    pair_tasks = []
    for brief in briefs:
        members = sorted(job_id for (brief_id, _), job_id in best.items() if brief_id == brief["brief_id"])
        for first, second in itertools.combinations(members, 2):
            if random.Random(f"{SEED}-{first}-{second}").random() < 0.5:
                first, second = second, first
            pair_tasks += [(reviewer, brief["brief_id"], first, second) for reviewer in pilot.REVIEWERS]
    pairs = {name: [] for name in pilot.REVIEWERS}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for outcome in pool.map(lambda item: pilot._safe(compare, item), pair_tasks):
            if outcome:
                pairs[outcome[0]].append(outcome[1])
    arms = {}
    for record in records.values():
        for slot in (record["arm"], f"{record['brief_id']}/{record['arm']}"):
            bucket = arms.setdefault(slot, {"n": 0, "pass": 0, "quality": [], "mean_mae": []})
            bucket["n"] += 1
            bucket["pass"] += record["verdict"]["pass"]
            if record["quality"] is not None:
                bucket["quality"].append(record["quality"])
            if record["verdict"]["mean_mae"] is not None:
                bucket["mean_mae"].append(record["verdict"]["mean_mae"])
    for bucket in arms.values():
        bucket["pass_rate"] = round(bucket["pass"] / bucket["n"], 3)
        for field in ("quality", "mean_mae"):
            bucket[field] = round(sum(bucket[field]) / len(bucket[field]), 2) if bucket[field] else None
    groups = {job_id: records[job_id]["arm"] for job_id in records}
    summary = {"arms": arms, "best": {f"{brief_id}/{arm}": job_id for (brief_id, arm), job_id in best.items()},
               "win_rates": {reviewer: {dimension: win_rates(pairs[reviewer], groups, dimension) for dimension in ("overall", "aesthetic", "meaning")}
                             for reviewer in pilot.REVIEWERS},
               "pairs": {reviewer: len(items) for reviewer, items in pairs.items()}}
    save_record(out / RESULTS_NAME, {"summary": summary, "records": records, "reviews": reviews, "pairs": pairs})
    return summary


def main():
    parser = argparse.ArgumentParser(description="Formal pilot: five briefs, library/free/direct, automatic screening.")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--config", default="config.image-inferera.toml")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--stop-after", choices=["plan", "safety", "generate"], default=None)
    parser.add_argument("--briefs", default=None, help="逗号分隔的数据组编号，默认五组原数据")
    parser.add_argument("--reviewers", default=None, help="覆盖评审模型，例如 sol=codex/gpt-6.1-sol,dspro=deepseek/deepseek-v4-pro")
    parser.add_argument("--review-tokens", type=int, default=None)
    parser.add_argument("--review-timeout", type=int, default=None)
    parser.add_argument("--results", default=None, help="结果文件名，默认 results.json")
    args = parser.parse_args()
    if args.out is None:
        args.out = ROOT / ("runs/chart-formal-v10" if "thuvis" in args.config else "runs/chart-formal-v9")
    if not args.execute:
        parser.error("--execute is required for real API calls")
    args.out.mkdir(parents=True, exist_ok=True)
    config = tomllib.loads((ROOT / args.config).read_text())
    image_config = {**config["image"], "size": "1024x1536", "timeout_s": 400}
    key = credential(config["image"], ROOT)
    if "reviewers" in config:
        pilot.REVIEWERS.clear()
        pilot.REVIEWERS.update(config["reviewers"])
    if args.reviewers:
        pilot.REVIEWERS.clear()
        pilot.REVIEWERS.update(dict(item.split("=", 1) for item in args.reviewers.split(",")))
    global REVIEW_TOKENS, RESULTS_NAME
    REVIEW_TOKENS = args.review_tokens or REVIEW_TOKENS
    RESULTS_NAME = args.results or RESULTS_NAME
    if args.review_timeout:
        config["vlm"]["timeout_s"] = args.review_timeout
    briefs = [load_brief(brief_id) for brief_id in (args.briefs.split(",") if args.briefs else BRIEFS)]
    jobs = plan(VisionJSONClient(config["vlm"], key, args.out / "calls"), briefs, args.out)
    print(f"Planned {len(jobs)} images", flush=True)
    if "safety" in config:
        jobs = safety_screen(VisionJSONClient({**config["vlm"], "model": config["safety"]["model"]}, key, args.out / "calls-safety"),
                             briefs, jobs, args.out)
        print(f"After safety screen: {len(jobs)} images", flush=True)
    if args.stop_after == "safety":
        return
    if args.stop_after == "plan":
        return
    print("generation failures:", generate(image_config, key, jobs, args.out), flush=True)
    if (args.out / "breaker.json").exists():
        print("BREAKER TRIPPED: generation halted, evaluation skipped. See breaker.json", flush=True)
        return
    if args.stop_after == "generate":
        return
    print(json.dumps(evaluate(config, key, briefs, jobs, args.out), ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
