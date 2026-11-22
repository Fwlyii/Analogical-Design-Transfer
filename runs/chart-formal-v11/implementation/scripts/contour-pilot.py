from __future__ import annotations

import argparse
import itertools
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

import httpx
import numpy as np
from PIL import Image, ImageDraw
from pydantic import BaseModel, Field

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.contour import extract_silhouette, render_contour_skeleton  # noqa: E402
from chartmeta.data import compute_facts, load_brief  # noqa: E402
from chartmeta.figurative import render_skeleton, score_reading, spearman, win_rates  # noqa: E402
from chartmeta.image_api import ImageAPIError, credential, generate_one, save_record  # noqa: E402
from chartmeta.vision_api import VisionJSONClient  # noqa: E402

BRIEFS = ("b-maternal", "b-food", "b-plastic")
V3 = ROOT / "runs/chart-figurative-v3"
LIBRARY = ROOT / "library/reference-screening"
SEED = 20261120
REVIEWERS = {"sol": "gpt-6.1-sol", "opus": "claude-opus-4-7"}
NO_NEW_TEXT = ("严禁添加任何新的文字、数字、刻度、坐标轴、百分号、倍数说明、推算或注释；画面中只能出现骨架里已有的文字，"
               "并且逐字保持原样、位置不变。")


class ContourConcept(BaseModel):
    concept_id: str
    pattern_id: str = Field(description="使用的套路编号；不使用写 none")
    subject: str = Field(description="可被画成单一实心剪影的主体，例如人物、动物、器物、植物")
    silhouette_prompt: str = Field(description="给生图模型的剪影描述：姿态、朝向、比例，便于一眼认出")
    side: Literal["right", "top", "left"] = Field(description="数据射线从剪影哪一侧向外延伸")
    ray_object: str = Field(description="射线重绘成什么：例如丝带、光束、枝条、蒸汽、线")
    metaphor: str
    scene: str = Field(description="完整画面：主体画法、色彩、风格、背景")
    title: str = Field(description="主标题，中文，不超过14字")
    cliche_check: str


class ContourConcepts(BaseModel):
    concepts: list[ContourConcept]


class Ranking(BaseModel):
    ranking: list[str]
    reasons: str


class ReadItem(BaseModel):
    label: str
    printed_value: float | None
    visual_percent: float | None


class Review(BaseModel):
    first_impression: str
    main_subject: str
    message: str
    connotation: str
    readings: list[ReadItem]
    aesthetic: Literal[1, 2, 3, 4, 5]
    readability: Literal[1, 2, 3, 4, 5]
    integration: Literal[1, 2, 3, 4, 5]
    metaphor_clarity: Literal[1, 2, 3, 4, 5]
    fatal_issues: list[str]
    invented_text_errors: list[str] = Field(description="图中出现、但与给定数据不符或无法由数据推出的刻度、倍数、推算、注释、单位；没有则为空")


class MaskedItem(BaseModel):
    label: str
    visual_percent: float | None


class Masked(BaseModel):
    readings: list[MaskedItem]


class Pair(BaseModel):
    overall: Literal["1", "2", "tie"]
    aesthetic: Literal["1", "2", "tie"]
    meaning: Literal["1", "2", "tie"]
    reason: str


def ratio_note(brief):
    labels, values = brief["labels"], brief["values"]
    high, low = max(range(len(values)), key=values.__getitem__), min(range(len(values)), key=values.__getitem__)
    ratio = values[high] / values[low]
    return f"{labels[high]}约为{labels[low]}的 {ratio:.0f} 倍"


def task_text(brief, facts):
    pairs = "、".join(f"{label} {value:g}" for label, value in zip(brief["labels"], brief["values"]))
    return (f"指标：{brief['metric']}；单位：{brief['unit']}；数据：{pairs}。\n核心信息：{brief['message']}\n"
            f"受众：{brief['audience']}；语气：{brief['tone']}；主题领域：{brief['topic_domain']}。最大值是最小值的 {facts['max_over_min']} 倍。\n"
            f"需要回避的套路：{'、'.join(brief['cliches'])}。")


RULES = ("画面结构固定为：一个可一眼认出的主体剪影居于画面一侧，{n} 条数据射线从剪影某一侧的外轮廓等距向外伸出，"
         "射线长度与数值成正比，末端标注类别与数值。主体要与主题直接相关，射线从主体身上长出要能自然表达含义"
         "（例如风险从母体辐射、排放从食物升腾）；剪影须适合该侧有较长且平滑的外轮廓。方案之间主体要明显不同，避开陈词滥调。")


def contour_concepts(client, brief, facts, patterns, out):
    task = task_text(brief, facts)
    rules = RULES.format(n=len(brief["values"]))
    useful = [pattern for pattern in patterns if pattern["pattern_id"] in
              ("stretched-subject", "multipart-data-glyph", "growth-and-branching", "subject-anchored-path", "contour-partition", "entity-as-marker")]
    library = client.complete(f"{brief['brief_id']}-contour-library",
                              f"为下列数据设计 6 个信息图海报方案。\n{task}\n可参考的设计套路：\n"
                              + json.dumps(useful, ensure_ascii=False)
                              + "\n至少 4 个方案明确采用其中一种套路并填写 pattern_id。\n" + rules, ContourConcepts, max_tokens=8000)
    free = client.complete(f"{brief['brief_id']}-contour-free",
                           f"为下列数据设计 6 个信息图海报方案。\n{task}\npattern_id 一律写 none。\n" + rules, ContourConcepts, max_tokens=8000)
    pool = [("library", item) for item in library["concepts"][:6]] + [("free", item) for item in free["concepts"][:6]]
    random.Random(f"{SEED}-{brief['brief_id']}").shuffle(pool)
    anonymous = {f"P{index + 1}": item for index, item in enumerate(pool)}
    shown = [{"id": key, **{field: concept[field] for field in ("subject", "side", "ray_object", "metaphor", "scene", "title")}}
             for key, (_, concept) in anonymous.items()]
    ranking = client.complete(f"{brief['brief_id']}-contour-rank",
                              f"以下是同一需求的 {len(shown)} 个方案，均为“主体剪影 + 从轮廓伸出的数据射线”结构。\n{task}\n"
                              "请按画成海报后的综合效果排序：主体是否一眼可认且切题、射线从主体伸出是否自然表达含义、是否新颖美观、数据是否仍可比较。\n"
                              + json.dumps(shown, ensure_ascii=False), Ranking)
    order = [key for key in ranking["ranking"] if key in anonymous] + [key for key in anonymous if key not in ranking["ranking"]]
    selected = {}
    for key in order:
        group, concept = anonymous[key]
        selected.setdefault(group, {**concept, "anonymous_id": key, "rank": order.index(key) + 1})
    save_record(out / f"{brief['brief_id']}-contour-concepts.json",
                {"library": library["concepts"], "free": free["concepts"], "ranking": ranking,
                 "anonymous_map": {key: [group, concept["concept_id"]] for key, (group, concept) in anonymous.items()},
                 "selected": selected})
    return selected


def image_client(config):
    return httpx.Client(timeout=config["timeout_s"]), httpx.Client(timeout=120)


def make_silhouette(config, key, brief, group, concept, out):
    folder = out / "silhouettes" / f"{brief['brief_id']}-{group}"
    prompt = (f"纯黑色实心剪影：{concept['silhouette_prompt']}。纯白背景，剪影居中、完整、轮廓简洁清晰，约占画面高度75%。"
              "无任何文字、阴影、地面、边框或其他物体。")
    client, download = image_client(config)
    with client, download:
        generate_one(config, {"job_id": folder.name, "prompt": prompt}, folder, key, client, download)
    return extract_silhouette(Image.open(folder / "raw.png"))


def contour_prompt(brief, concept, has_reference):
    lines = ["输入的第一张图是数据骨架。严格保留：浅灰色主体剪影的轮廓与位置；每条深灰射线的起点、方向和长度（长度代表数值，比例不能改变，短射线和圆点也要保留）；全部文字的内容与位置。",
             f"请把它重绘成一张精美的竖版信息图海报（杂志或获奖信息设计水准）。主体：{concept['subject']}，在剪影范围内精心绘制。",
             f"每条射线重绘为：{concept['ray_object']}，从主体轮廓向外伸出，宽度一致，可用颜色深浅强调数值大小。",
             f"想传达的含义：{concept['metaphor']}。画面与风格：{concept['scene']}。", NO_NEW_TEXT]
    if has_reference:
        lines.insert(1, "最后一张输入图是一件获奖作品，只借鉴其“主体部件本身承担数据”的手法；严禁复制其具体人物、物件、文字、配色或构图。")
    return "\n".join(lines)


def skeleton_prompt(brief, concept, has_reference):
    lines = ["输入的第一张图是数据骨架：灰色数据形状的位置、顺序与长度比例，以及全部文字的内容和位置必须原样保留；请把灰色形状重绘为下面描述的主体部件，并完成整幅画面。",
             f"设计一张精美的竖版信息图海报。画面主体：{concept['subject']}。数据载体：{concept['data_carrier']}。",
             f"想传达的含义：{concept['metaphor']}。画面与风格：{concept['scene']}。", NO_NEW_TEXT]
    if has_reference:
        lines.insert(1, "最后一张输入图是一件获奖作品，只借鉴其手法；严禁复制其具体人物、物件、文字、配色或构图。")
    return "\n".join(lines)


def direct_prompt(brief):
    data = "；".join(f"{label}：{value:g}" for label, value in zip(brief["labels"], brief["values"]))
    return (f"请把下面的数据设计成一张有隐喻、有设计感的竖版信息图海报，要美观并且信息准确。\n"
            f"指标：{brief['metric']}（{brief['unit']}）。数据：{data}。核心信息：{brief['message']}。语气：{brief['tone']}。"
            f"底部注明来源：数据：{brief['source_short']}。所有类别名称和数值都要清楚印出。\n"
            "除标题、单位、类别名称、给定数值和来源外，不要添加任何刻度、倍数、推算或注释。")


def exemplar(pattern_id, patterns):
    pattern = next((item for item in patterns if item["pattern_id"] == pattern_id), None)
    if not pattern:
        return None
    cards = {card["id"]: card for card in json.loads((LIBRARY / "cards.json").read_text())["cards"]}
    best = max(pattern["exemplar_ids"], key=lambda item: cards[item]["aesthetic"] + cards[item]["metaphor_strength"])
    return best


def plan(config, key, briefs, patterns, out, client):
    jobs = []

    def prepare(brief):
        facts = compute_facts(brief)
        note = ratio_note(brief)
        title_unit = f"{brief['metric']}（{brief['unit']}）"
        source = f"数据：{brief['source_short']}"
        selected = contour_concepts(client, brief, facts, patterns, out)
        brief_jobs = []
        for group in ("library", "free"):
            concept = selected[group]
            mask = make_silhouette(config, key, brief, group, concept, out)
            skeleton_path = out / "skeletons" / f"{brief['brief_id']}-{group}-contour.png"
            skeleton_path.parent.mkdir(parents=True, exist_ok=True)
            image, geometry = render_contour_skeleton(mask, brief["labels"], brief["values"], concept["side"], concept["title"],
                                                      title_unit, source, note)
            image.save(skeleton_path)
            save_record(skeleton_path.with_suffix(".json"), geometry)
            reference = exemplar(concept["pattern_id"], patterns) if group == "library" else None
            inputs = [str(skeleton_path)] + ([str(LIBRARY / "review-size" / f"{reference}.jpg")] if reference else [])
            for repeat in (1, 2):
                brief_jobs.append({"job_id": f"{brief['brief_id']}-{group}-contour-r{repeat}", "brief_id": brief["brief_id"],
                                   "condition": f"{group}-contour", "repeat": repeat, "concept": concept, "exemplar": reference,
                                   "skeleton": str(skeleton_path), "inputs": inputs,
                                   "prompt": contour_prompt(brief, concept, bool(reference)) + f"\n（独立第 {repeat} 稿。）"})
        previous = json.loads((V3 / f"{brief['brief_id']}-concepts.json").read_text())["selected"]["library"]
        concept = min(previous, key=lambda item: item["rank"])
        skeleton_path = out / "skeletons" / f"{brief['brief_id']}-library-skeleton.png"
        image, geometry = render_skeleton(concept["layout"], brief["labels"], brief["values"], concept["title"], title_unit, source)
        draw = ImageDraw.Draw(image)
        from chartmeta.charts import font
        face = font(28)
        width = draw.textlength(note, font=face)
        draw.text((512 - width / 2, 180), note, font=face, fill=(150, 40, 40))
        geometry["texts"].append({"text": note, "xy": [round(512 - width / 2, 1), 180], "size": 28})
        image.save(skeleton_path)
        save_record(skeleton_path.with_suffix(".json"), geometry)
        reference = exemplar(concept["pattern_id"], patterns)
        inputs = [str(skeleton_path)] + ([str(LIBRARY / "review-size" / f"{reference}.jpg")] if reference else [])
        for repeat in (1, 2):
            brief_jobs.append({"job_id": f"{brief['brief_id']}-library-skeleton-r{repeat}", "brief_id": brief["brief_id"],
                               "condition": "library-skeleton", "repeat": repeat, "concept": concept, "exemplar": reference,
                               "skeleton": str(skeleton_path), "inputs": inputs,
                               "prompt": skeleton_prompt(brief, concept, bool(reference)) + f"\n（独立第 {repeat} 稿。）"})
            brief_jobs.append({"job_id": f"{brief['brief_id']}-direct-r{repeat}", "brief_id": brief["brief_id"], "condition": "direct",
                               "repeat": repeat, "concept": None, "exemplar": None, "skeleton": None, "inputs": [],
                               "prompt": direct_prompt(brief) + f"\n（独立第 {repeat} 稿。）"})
        return brief_jobs

    with ThreadPoolExecutor(max_workers=3) as pool:
        for brief_jobs in pool.map(prepare, briefs):
            jobs.extend(brief_jobs)
    save_record(out / "jobs.json", {"jobs": jobs})
    return jobs


def generate(config, key, jobs, out):
    def run(job):
        client, download = image_client(config)
        try:
            with client, download:
                generate_one(config, job, out / "images" / job["job_id"], key, client, download,
                             images=[Path(path) for path in job["inputs"]])
            return job["job_id"], None
        except ImageAPIError as error:
            return job["job_id"], str(error)

    failures = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for job_id, error in pool.map(run, jobs):
            print(f"  {job_id}: {error or 'ok'}", flush=True)
            if error:
                failures[job_id] = error
    return failures


def masked_copy(job, out):
    target = out / "masked" / f"{job['job_id']}.png"
    if target.exists() or not job["skeleton"]:
        return target if target.exists() else None
    geometry = json.loads(Path(job["skeleton"]).with_suffix(".json").read_text())
    image = Image.open(out / "images" / job["job_id"] / "raw.png").convert("RGB").resize(tuple(geometry["canvas"]))
    draw = ImageDraw.Draw(image)
    for item in geometry["texts"]:
        text = item["text"].replace(".", "")
        if text.isdigit():
            left, top = item["xy"]
            width = item["size"] * 0.62 * len(item["text"]) + 30
            draw.rectangle([left - 16, top - 10, left + width, top + item["size"] + 16], fill=(128, 128, 128))
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target)
    return target


def ray_drift(job, out):
    if not job["skeleton"] or job["condition"].endswith("skeleton"):
        return None
    geometry = json.loads(Path(job["skeleton"]).with_suffix(".json").read_text())
    rendered = np.asarray(Image.open(out / "images" / job["job_id"] / "raw.png").convert("L").resize(tuple(geometry["canvas"]))).astype(float)
    background = np.median(rendered)
    hits, total = 0, 0
    for mark in geometry["marks"]:
        if mark["length_px"] < 20:
            continue
        for fraction in (0.3, 0.6, 0.9):
            x = round(mark["start"][0] + (mark["end"][0] - mark["start"][0]) * fraction)
            y = round(mark["start"][1] + (mark["end"][1] - mark["start"][1]) * fraction)
            window = rendered[max(0, y - 6):y + 7, max(0, x - 6):x + 7]
            total += 1
            hits += abs(window.mean() - background) > 18
    return round(hits / total, 3) if total else None


def reviews(config, key, briefs, jobs, out):
    by_brief = {brief["brief_id"]: brief for brief in briefs}
    done = [job for job in jobs if (out / "images" / job["job_id"] / "raw.png").exists()]
    clients = {name: VisionJSONClient({**config["vlm"], "model": model}, key, out / f"calls-{name}") for name, model in REVIEWERS.items()}

    def single(item):
        reviewer, job = item
        brief = by_brief[job["brief_id"]]
        result = clients[reviewer].complete(
            f"review-{job['job_id']}",
            "请像第一次看到这张信息图的普通读者一样作答。先写第一眼印象、主要画面主体、图想说明什么及联想到的含义；"
            f"然后逐个读取以下类别：{'、'.join(brief['labels'])}。printed_value 只填图中印刷的数字；visual_percent 只依据数据形状本身估计相对大小，最大者为 100。"
            f"按 1—5 评分并列出致命问题。另外核对：给定数据为 {dict(zip(brief['labels'], brief['values']))}，单位 {brief['unit']}；"
            "图中任何与此不符或无法由此推出的刻度、倍数、推算、单位、注释，列入 invented_text_errors。",
            Review, [out / "images" / job["job_id"] / "raw.png"])
        result["scores"] = score_reading(result["readings"], brief["labels"], brief["values"])
        masked = masked_copy(job, out)
        if masked:
            blind = clients[reviewer].complete(
                f"masked-{job['job_id']}",
                f"图中的数字已被灰块遮住。请只依据数据形状本身的长度、高度或大小，估计以下类别的相对大小（最大者为 100）：{'、'.join(brief['labels'])}。",
                Masked, [masked])
            peak = max(brief["values"])
            lookup = {entry["label"].strip(): entry["visual_percent"] for entry in blind["readings"]}
            truth, read = [], []
            for label, value in zip(brief["labels"], brief["values"]):
                if lookup.get(label) is not None:
                    truth.append(value / peak * 100)
                    read.append(lookup[label])
            result["masked"] = {"rank_corr": spearman(truth, read), "mae": round(sum(abs(a - b) for a, b in zip(truth, read)) / len(read), 2) if read else None,
                                "n": len(read)}
        return reviewer, job["job_id"], result

    results = {name: {} for name in REVIEWERS}
    tasks = [(reviewer, job) for reviewer in REVIEWERS for job in done]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for outcome in pool.map(lambda item: _safe(single, item), tasks):
            if outcome:
                results[outcome[0]][outcome[1]] = outcome[2]
    pair_tasks = []
    for brief_id in BRIEFS:
        members = [job["job_id"] for job in done if job["brief_id"] == brief_id]
        for first, second in itertools.combinations(members, 2):
            if random.Random(f"{SEED}-{first}-{second}").random() < 0.5:
                first, second = second, first
            for reviewer in REVIEWERS:
                pair_tasks.append((reviewer, brief_id, first, second))

    def compare(item):
        reviewer, brief_id, first, second = item
        result = clients[reviewer].complete(
            f"pair-{first}--{second}",
            f"两张信息图展示相同数据（{by_brief[brief_id]['metric']}）。比较：overall 整体更适合公开发表（同时考虑美观、含义与数据可信）；"
            "aesthetic 更美观；meaning 含义更清晰有力。只能回答 1、2 或 tie。",
            Pair, [out / "images" / first / "raw.png", out / "images" / second / "raw.png"])
        return reviewer, {"brief_id": brief_id, "first": first, "second": second, **result}

    pairs = {name: [] for name in REVIEWERS}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for outcome in pool.map(lambda item: _safe(compare, item), pair_tasks):
            if outcome:
                pairs[outcome[0]].append(outcome[1])
    return results, pairs


def _safe(function, item):
    try:
        return function(item)
    except ImageAPIError as error:
        print(f"  review failed: {error}", flush=True)
        return None


def summarize(jobs, results, pairs, failures, out):
    conditions = {job["job_id"]: job["condition"] for job in jobs}
    summary = {"generation_failures": failures, "by_reviewer": {}}
    for reviewer, reviewed in results.items():
        table = {}
        for job_id, result in reviewed.items():
            bucket = table.setdefault(conditions[job_id], {"n": 0, "aesthetic": [], "readability": [], "integration": [], "metaphor_clarity": [],
                                                           "printed_correct": 0, "labels": 0, "images_with_invented_errors": 0,
                                                           "masked_rank_corr": [], "masked_mae": [], "ray_drift_hit_rate": []})
            bucket["n"] += 1
            for field in ("aesthetic", "readability", "integration", "metaphor_clarity"):
                bucket[field].append(result[field])
            bucket["printed_correct"] += result["scores"]["printed_correct"]
            bucket["labels"] += result["scores"]["n"]
            bucket["images_with_invented_errors"] += bool(result["invented_text_errors"])
            if result.get("masked") and result["masked"]["rank_corr"] is not None:
                bucket["masked_rank_corr"].append(result["masked"]["rank_corr"])
                bucket["masked_mae"].append(result["masked"]["mae"])
            drift = ray_drift(next(job for job in jobs if job["job_id"] == job_id), out)
            if drift is not None:
                bucket["ray_drift_hit_rate"].append(drift)
        for bucket in table.values():
            for field in ("aesthetic", "readability", "integration", "metaphor_clarity", "masked_rank_corr", "masked_mae", "ray_drift_hit_rate"):
                bucket[field] = round(sum(bucket[field]) / len(bucket[field]), 3) if bucket[field] else None
            bucket["printed_accuracy"] = round(bucket.pop("printed_correct") / bucket.pop("labels"), 3)
        summary["by_reviewer"][reviewer] = {
            "conditions": table,
            "win_rates": {dimension: win_rates(pairs[reviewer], conditions, dimension) for dimension in ("overall", "aesthetic", "meaning")},
            "win_rates_by_brief": {brief_id: win_rates([pair for pair in pairs[reviewer] if pair["brief_id"] == brief_id], conditions, "overall")
                                   for brief_id in BRIEFS},
            "pairs": len(pairs[reviewer])}
    agreement = []
    keyed = {reviewer: {(pair["first"], pair["second"]): pair["overall"] for pair in items} for reviewer, items in pairs.items()}
    for key_pair, verdict in keyed["sol"].items():
        if key_pair in keyed["opus"]:
            agreement.append(verdict == keyed["opus"][key_pair])
    summary["reviewer_overall_agreement"] = round(sum(agreement) / len(agreement), 3) if agreement else None
    save_record(out / "results.json", {"summary": summary, "reviews": results, "pairs": pairs})
    return summary


def main():
    parser = argparse.ArgumentParser(description="Fourth pilot: contour-anchored data rays, no invented text, two reviewers.")
    parser.add_argument("--out", type=Path, default=ROOT / "runs/chart-contour-v4")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--stop-after", choices=["plan", "generate"], default=None)
    args = parser.parse_args()
    if not args.execute:
        parser.error("--execute is required for real API calls")
    args.out.mkdir(parents=True, exist_ok=True)
    config = tomllib.loads((ROOT / "config.image-inferera.toml").read_text())
    image_config = {**config["image"], "size": "1024x1536", "timeout_s": 400}
    key = credential(config["image"], ROOT)
    client = VisionJSONClient(config["vlm"], key, args.out / "calls")
    briefs = [load_brief(brief_id) for brief_id in BRIEFS]
    patterns = json.loads((V3 / "patterns.json").read_text())["patterns"]
    jobs = plan(image_config, key, briefs, patterns, args.out, client)
    print(f"Planned {len(jobs)} poster jobs", flush=True)
    if args.stop_after == "plan":
        return
    failures = generate(image_config, key, jobs, args.out)
    if args.stop_after == "generate":
        return
    results, pairs = reviews(config, key, briefs, jobs, args.out)
    print(json.dumps(summarize(jobs, results, pairs, failures, args.out), ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
