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
from PIL import Image
from pydantic import BaseModel, Field

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.data import compute_facts, load_brief  # noqa: E402
from chartmeta.figurative import LAYOUTS, render_skeleton, score_reading, win_rates  # noqa: E402
from chartmeta.image_api import ImageAPIError, credential, generate_one, save_record  # noqa: E402
from chartmeta.vision_api import VisionJSONClient  # noqa: E402

BRIEFS = ("b-maternal", "b-food", "b-plastic")
LIBRARY = ROOT / "library/reference-screening"
SEED = 20261119


class Pattern(BaseModel):
    pattern_id: str = Field(description="英文小写短横线，例如 stretched-body-part")
    name: str
    rule: str = Field(description="去掉具体物件后的通用规则")
    integration: Literal["overlay", "fusion", "replacement"]
    data_shapes: list[Literal["category", "time", "part-to-whole", "count"]]
    encoding: str
    pitfalls: str
    exemplar_ids: list[str] = Field(description="2—5 个最典型的作品编号，必须来自输入")


class Patterns(BaseModel):
    patterns: list[Pattern]


class Concept(BaseModel):
    concept_id: str
    pattern_id: str = Field(description="使用的套路编号；不使用套路时写 none")
    subject: str = Field(description="画面主体")
    data_carrier: str = Field(description="哪个部件或物体承担数据，怎么随数值变化")
    metaphor: str = Field(description="主体与数据关系表达的含义")
    layout: Literal["vertical", "horizontal", "radial", "fill"]
    scene: str = Field(description="完整画面描述：构图、背景、色彩、风格、标题位置")
    title: str = Field(description="海报主标题，中文，不超过16字")
    cliche_check: str


class Concepts(BaseModel):
    concepts: list[Concept]


class Ranking(BaseModel):
    ranking: list[str] = Field(description="全部匿名编号，从最好到最差")
    reasons: str


class Retrieval(BaseModel):
    pattern_ids: list[str]
    reasons: str


class ReadItem(BaseModel):
    label: str
    printed_value: float | None = Field(description="图中印刷的数值；没有或看不清为 null")
    visual_percent: float | None = Field(description="仅依据数据形状本身的长度、高度或大小估计，最大者为100；无法判断为 null")


class Review(BaseModel):
    first_impression: str
    main_subject: str
    message: str = Field(description="这张图想说明什么")
    connotation: str = Field(description="除数据外联想到的含义；没有就写 无")
    readings: list[ReadItem]
    aesthetic: Literal[1, 2, 3, 4, 5]
    readability: Literal[1, 2, 3, 4, 5]
    integration: Literal[1, 2, 3, 4, 5] = Field(description="主体与数据融合程度")
    metaphor_clarity: Literal[1, 2, 3, 4, 5]
    fatal_issues: list[str]


class Pair(BaseModel):
    overall: Literal["1", "2", "tie"]
    aesthetic: Literal["1", "2", "tie"]
    meaning: Literal["1", "2", "tie"]
    reason: str


class Similarity(BaseModel):
    copied_subject: bool
    copied_composition: bool
    copied_palette: bool
    shared_technique: str
    verdict: Literal["independent", "similar", "near_copy"]


def brief_text(brief, facts):
    pairs = "、".join(f"{label} {value:g}" for label, value in zip(brief["labels"], brief["values"]))
    return (f"指标：{brief['metric']}；单位：{brief['unit']}；数据：{pairs}。\n"
            f"核心信息：{brief['message']}\n受众：{brief['audience']}；语气：{brief['tone']}；主题领域：{brief['topic_domain']}。\n"
            f"数据结构：{'时间序列' if brief['kind'] == 'time' else '类别比较'}，最大值是最小值的 {facts['max_over_min']} 倍。\n"
            f"需要回避的套路：{'、'.join(brief['cliches'])}。来源：{brief['source_short']}。")


def build_patterns(client, out):
    cards = [card for card in json.loads((LIBRARY / "cards.json").read_text())["cards"] if card["verdict"] in ("keep", "maybe")]
    compact = [{key: card[key] for key in ("id", "integration_type", "contour_layout", "subject", "data_binding",
                                             "metaphor", "transferable_rule", "aesthetic", "metaphor_strength")} for card in cards]
    prompt = ("以下是 110 张获奖信息设计作品的设计思路卡。请把它们归纳为 8—12 种可迁移的“设计套路”，"
              "每种套路是去掉具体物件后的通用做法，只保留主体与数据结合紧密（overlay、fusion、replacement）的做法；"
              "相似的合并，单件特例可以舍弃。代表作品优先选美观与隐喻评分高的。\n"
              + json.dumps(compact, ensure_ascii=False))
    result = client.complete("patterns", prompt, Patterns, max_tokens=12000)
    known = {card["id"] for card in cards}
    for pattern in result["patterns"]:
        pattern["exemplar_ids"] = [item for item in pattern["exemplar_ids"] if item in known]
    result["patterns"] = [pattern for pattern in result["patterns"] if pattern["exemplar_ids"]]
    save_record(out / "patterns.json", result)
    return result["patterns"]


CONCEPT_RULES = ("每个方案必须：1）有一个与主题直接相关、可一眼认出的具象主体；2）主体本身或其部件承担数据，"
                 "数值大小决定可见的长度、高度、数量或填充比例；3）主体与数据的关系能自然引出核心信息，不靠额外说明；"
                 "4）避开列出的陈词滥调；5）layout 只能选 vertical（竖向从同一基线升起）、horizontal（横向从同一起点延伸）、"
                 "radial（从中心向外放射）、fill（每个类别一个容器，按比例填充），要和主体的自然形态一致。"
                 "时间序列也按各时间点作为类别处理。方案之间主体要明显不同。")


def make_concepts(client, brief, facts, patterns, out):
    task = brief_text(brief, facts)
    library_patterns = [{key: pattern[key] for key in ("pattern_id", "name", "rule", "integration", "data_shapes", "encoding", "pitfalls")}
                        for pattern in patterns]
    retrieval = client.complete(f"{brief['brief_id']}-retrieve",
                                f"新设计需求：\n{task}\n\n从下列设计套路中选出最适合这组数据和信息的 2—3 种：\n"
                                + json.dumps(library_patterns, ensure_ascii=False), Retrieval)
    chosen = [pattern for pattern in library_patterns if pattern["pattern_id"] in retrieval["pattern_ids"]] or library_patterns[:3]
    library = client.complete(f"{brief['brief_id']}-concepts-library",
                              f"为下列数据设计 6 个信息图海报方案。\n{task}\n\n可参考的设计套路：\n"
                              + json.dumps(chosen, ensure_ascii=False)
                              + "\n至少 4 个方案必须明确采用其中一种套路并填写其 pattern_id，其余可以自由发挥并写 none。\n" + CONCEPT_RULES,
                              Concepts, max_tokens=8000)
    free = client.complete(f"{brief['brief_id']}-concepts-free",
                           f"为下列数据设计 6 个信息图海报方案。\n{task}\npattern_id 一律写 none。\n" + CONCEPT_RULES,
                           Concepts, max_tokens=8000)
    pool = [("library", concept) for concept in library["concepts"][:6]] + [("free", concept) for concept in free["concepts"][:6]]
    random.Random(f"{SEED}-{brief['brief_id']}").shuffle(pool)
    anonymous = {f"P{index + 1}": item for index, item in enumerate(pool)}
    shown = [{"id": key, **{field: concept[field] for field in ("subject", "data_carrier", "metaphor", "scene", "title")}}
             for key, (_, concept) in anonymous.items()]
    ranking = client.complete(f"{brief['brief_id']}-rank",
                              f"以下是同一需求的 {len(shown)} 个信息图海报方案。\n{task}\n"
                              "请按“画成海报后：主体与数据融合是否紧密、含义是否一眼可懂、是否新颖且美观、数据是否仍可比较”综合排序。\n"
                              + json.dumps(shown, ensure_ascii=False), Ranking)
    order = [key for key in ranking["ranking"] if key in anonymous] + [key for key in anonymous if key not in ranking["ranking"]]
    selected = {"library": [], "free": []}
    for key in order:
        group, concept = anonymous[key]
        if len(selected[group]) < 2:
            selected[group].append({**concept, "anonymous_id": key, "rank": order.index(key) + 1})
    record = {"retrieval": retrieval, "chosen_patterns": chosen, "library_concepts": library["concepts"],
              "free_concepts": free["concepts"], "anonymous_map": {key: [group, concept["concept_id"]] for key, (group, concept) in anonymous.items()},
              "ranking": ranking, "selected": selected}
    save_record(out / f"{brief['brief_id']}-concepts.json", record)
    return selected


def exemplar_for(concept, patterns):
    pattern = next((item for item in patterns if item["pattern_id"] == concept["pattern_id"]), None)
    if not pattern:
        return None
    cards = {card["id"]: card for card in json.loads((LIBRARY / "cards.json").read_text())["cards"]}
    best = max(pattern["exemplar_ids"], key=lambda item: cards[item]["aesthetic"] + cards[item]["metaphor_strength"])
    source = LIBRARY / "review-size" / f"{best}.jpg"
    return best, source


def concept_prompt(brief, concept, route, has_reference):
    data = "；".join(f"{label}：{value:g}" for label, value in zip(brief["labels"], brief["values"]))
    lines = [f"设计一张精美的竖版信息图海报（杂志或获奖信息设计水准）。主标题：「{concept['title']}」。",
             f"副标题：{brief['metric']}（{brief['unit']}）。底部小字来源：数据：{brief['source_short']}。",
             f"画面主体：{concept['subject']}。", f"数据载体：{concept['data_carrier']}。",
             f"想传达的含义：{concept['metaphor']}。", f"画面与风格：{concept['scene']}。",
             f"数据（必须全部出现，每个类别名称和数值都清楚印在对应数据形状旁）：{data}。",
             "数据形状的长度、高度或填充量必须严格与数值成正比，最大值最长，极小值也要可见；所有中文与数字准确无误，不要添加额外数字。"]
    if route == "skeleton":
        lines.insert(0, "第一张输入图是数据骨架：其中灰色形状的位置、顺序与长度比例，以及全部文字内容和位置必须原样保留；"
                        "请把灰色形状重绘为下面描述的主体部件，并完成整幅画面。")
    if has_reference:
        lines.insert(1 if route == "skeleton" else 0,
                     f"{'最后一张' if route == 'skeleton' else '输入'}图是一件获奖作品，只借鉴其“主体部件本身承担数据”的手法；"
                     "严禁复制其具体人物、物件、文字、配色或构图。")
    return "\n".join(lines)


def direct_prompt(brief):
    data = "；".join(f"{label}：{value:g}" for label, value in zip(brief["labels"], brief["values"]))
    return (f"请把下面的数据设计成一张有隐喻、有设计感的竖版信息图海报，要美观并且信息准确。\n"
            f"指标：{brief['metric']}（{brief['unit']}）。数据：{data}。核心信息：{brief['message']}。"
            f"语气：{brief['tone']}。底部注明来源：数据：{brief['source_short']}。所有类别名称和数值都要清楚印出。")


def plan_jobs(briefs, selections, patterns, out):
    jobs = []
    for brief in briefs:
        brief_id = brief["brief_id"]
        for group in ("library", "free"):
            for index, concept in enumerate(selections[brief_id][group], 1):
                reference = exemplar_for(concept, patterns) if group == "library" else None
                for route in ("direct", "skeleton"):
                    job_id = f"{brief_id}-{group}{index}-{route}"
                    inputs = []
                    if route == "skeleton":
                        skeleton_path = out / "skeletons" / f"{brief_id}-{group}{index}.png"
                        if not skeleton_path.exists():
                            skeleton_path.parent.mkdir(parents=True, exist_ok=True)
                            image, geometry = render_skeleton(concept["layout"], brief["labels"], brief["values"], concept["title"],
                                                              f"{brief['metric']}（{brief['unit']}）", f"数据：{brief['source_short']}")
                            image.save(skeleton_path)
                            save_record(skeleton_path.with_suffix(".json"), geometry)
                        inputs.append(skeleton_path)
                    if reference:
                        inputs.append(reference[1])
                    jobs.append({"job_id": job_id, "brief_id": brief_id, "group": group, "route": route,
                                 "concept": concept, "exemplar": reference[0] if reference else None,
                                 "prompt": concept_prompt(brief, concept, route, bool(reference)),
                                 "inputs": [str(path) for path in inputs]})
        for index in (1, 2):
            jobs.append({"job_id": f"{brief_id}-direct{index}-direct", "brief_id": brief_id, "group": "direct", "route": "direct",
                         "concept": None, "exemplar": None, "prompt": direct_prompt(brief) + ("" if index == 1 else "\n（第二稿，独立构思。）"),
                         "inputs": []})
    save_record(out / "jobs.json", {"jobs": jobs})
    return jobs


def generate(config, key, jobs, out):
    image_config = {**config, "size": "1024x1536", "timeout_s": 400}

    def run(job):
        folder = out / "images" / job["job_id"]
        try:
            with httpx.Client(timeout=image_config["timeout_s"]) as client, httpx.Client(timeout=120) as download:
                generate_one(image_config, job, folder, key, client, download, images=[Path(path) for path in job["inputs"]])
            return job["job_id"], None
        except ImageAPIError as error:
            return job["job_id"], str(error)

    failures = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for job_id, error in pool.map(run, jobs):
            print(f"  {job_id}: {'ok' if not error else error}", flush=True)
            if error:
                failures[job_id] = error
    return failures


def review(client, briefs, jobs, out):
    by_brief = {brief["brief_id"]: brief for brief in briefs}
    done = [job for job in jobs if (out / "images" / job["job_id"] / "raw.png").exists()]

    def single(job):
        brief = by_brief[job["brief_id"]]
        image = out / "images" / job["job_id"] / "raw.png"
        result = client.complete(f"review-{job['job_id']}",
                                 "请像第一次看到这张信息图的普通读者一样作答。先写第一眼印象、主要画面主体、图想说明什么及联想到的含义；"
                                 f"然后逐个读取以下类别：{'、'.join(brief['labels'])}。printed_value 只填图中印刷的数字；"
                                 "visual_percent 只依据数据形状本身（不看数字）估计相对大小，最大者为 100。"
                                 "最后按 1—5 评分并列出致命问题，例如数字错误、形状比例与数字明显矛盾、文字乱码、看不出数据。", Review, [image])
        result["scores"] = score_reading(result["readings"], brief["labels"], brief["values"])
        return job["job_id"], result

    reviews = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for outcome in pool.map(lambda job: _safe(single, job), done):
            if outcome:
                reviews[outcome[0]] = outcome[1]
    pairs = []
    pair_jobs = []
    for brief_id in BRIEFS:
        members = [job["job_id"] for job in done if job["brief_id"] == brief_id]
        for first, second in itertools.combinations(members, 2):
            if random.Random(f"{SEED}-{first}-{second}").random() < 0.5:
                first, second = second, first
            pair_jobs.append((brief_id, first, second))

    def compare(item):
        brief_id, first, second = item
        result = client.complete(f"pair-{first}--{second}",
                                 f"两张信息图展示相同数据（{by_brief[brief_id]['metric']}）。请比较：overall 整体更适合公开发表；"
                                 "aesthetic 更美观；meaning 含义更清晰有力。只能回答 1、2 或 tie。",
                                 Pair, [out / "images" / first / "raw.png", out / "images" / second / "raw.png"])
        return {"brief_id": brief_id, "first": first, "second": second, **result}

    with ThreadPoolExecutor(max_workers=4) as pool:
        for outcome in pool.map(lambda item: _safe(compare, item), pair_jobs):
            if outcome:
                pairs.append(outcome)
    similarity = {}
    library_jobs = [job for job in done if job["exemplar"]]

    def check(job):
        return job["job_id"], client.complete(f"similarity-{job['job_id']}",
                                              "第一张是参考作品，第二张是新作品。判断新作品是否照搬了参考作品的具体主体、构图或配色，"
                                              "并说明两者共有的抽象设计手法。",
                                              Similarity, [LIBRARY / "review-size" / f"{job['exemplar']}.jpg",
                                                           out / "images" / job["job_id"] / "raw.png"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        for outcome in pool.map(lambda job: _safe(check, job), library_jobs):
            if outcome:
                similarity[outcome[0]] = outcome[1]
    return reviews, pairs, similarity


def _safe(function, item):
    try:
        return function(item)
    except ImageAPIError as error:
        print(f"  review failed: {error}", flush=True)
        return None


def summarize(jobs, reviews, pairs, similarity, failures, out):
    groups = {job["job_id"]: f"{job['group']}-{job['route']}" for job in jobs}
    coarse = {job["job_id"]: job["group"] for job in jobs}
    table = {}
    for job in jobs:
        result = reviews.get(job["job_id"])
        if not result:
            continue
        bucket = table.setdefault(groups[job["job_id"]], {"n": 0, "aesthetic": 0, "readability": 0, "integration": 0,
                                                          "metaphor_clarity": 0, "printed_correct": 0, "labels": 0, "rank_corr": []})
        bucket["n"] += 1
        for field in ("aesthetic", "readability", "integration", "metaphor_clarity"):
            bucket[field] += result[field]
        bucket["printed_correct"] += result["scores"]["printed_correct"]
        bucket["labels"] += result["scores"]["n"]
        if result["scores"]["visual_rank_correlation"] is not None:
            bucket["rank_corr"].append(result["scores"]["visual_rank_correlation"])
    for bucket in table.values():
        for field in ("aesthetic", "readability", "integration", "metaphor_clarity"):
            bucket[field] = round(bucket[field] / bucket["n"], 2)
        bucket["printed_accuracy"] = round(bucket.pop("printed_correct") / bucket.pop("labels"), 3)
        values = bucket.pop("rank_corr")
        bucket["mean_shape_rank_corr"] = round(sum(values) / len(values), 3) if values else None
    summary = {"by_condition": table,
               "win_rates_condition": {dimension: win_rates(pairs, groups, dimension) for dimension in ("overall", "aesthetic", "meaning")},
               "win_rates_group": {dimension: win_rates(pairs, coarse, dimension) for dimension in ("overall", "aesthetic", "meaning")},
               "similarity": {job_id: item["verdict"] for job_id, item in similarity.items()},
               "generation_failures": failures, "pairs": len(pairs), "reviews": len(reviews)}
    save_record(out / "results.json", {"summary": summary, "reviews": reviews, "pairs": pairs, "similarity": similarity})
    return summary


def main():
    parser = argparse.ArgumentParser(description="Third pilot: pattern-library figurative chart posters.")
    parser.add_argument("--out", type=Path, default=ROOT / "runs/chart-figurative-v3")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--stop-after", choices=["concepts", "generate"], default=None)
    args = parser.parse_args()
    if not args.execute:
        parser.error("--execute is required for real API calls")
    args.out.mkdir(parents=True, exist_ok=True)
    config = tomllib.loads((ROOT / "config.image-inferera.toml").read_text())
    key = credential(config["image"], ROOT)
    client = VisionJSONClient(config["vlm"], key, args.out / "calls")
    briefs = [load_brief(brief_id) for brief_id in BRIEFS]
    patterns = build_patterns(client, args.out)
    print(f"Patterns: {len(patterns)}", flush=True)
    selections = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for brief, selected in zip(briefs, pool.map(lambda brief: make_concepts(client, brief, compute_facts(brief), patterns, args.out), briefs)):
            selections[brief["brief_id"]] = selected
            print(f"Concepts ready: {brief['brief_id']}", flush=True)
    jobs = plan_jobs(briefs, selections, patterns, args.out)
    print(f"Planned {len(jobs)} image jobs", flush=True)
    if args.stop_after == "concepts":
        return
    failures = generate(config["image"], key, jobs, args.out)
    if args.stop_after == "generate":
        return
    reviews, pairs, similarity = review(client, briefs, jobs, args.out)
    summary = summarize(jobs, reviews, pairs, similarity, failures, args.out)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
