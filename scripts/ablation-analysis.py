from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import random
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("formal_pilot", ROOT / "scripts/formal-pilot.py")
formal = importlib.util.module_from_spec(spec)
sys.modules["formal_pilot"] = formal
spec.loader.exec_module(formal)

from chartmeta.data import load_brief  # noqa: E402
from chartmeta.figurative import win_rates  # noqa: E402
from chartmeta.image_api import credential, save_record  # noqa: E402
from chartmeta.screen import check_numbers  # noqa: E402
from chartmeta.vision_api import VisionJSONClient  # noqa: E402

V10, V11, V12 = (ROOT / "runs" / name for name in ("chart-formal-v10", "chart-formal-v11", "chart-raw-v12"))
ARMS = ("raw", "direct", "free", "library")


def recheck(run, job_id, record):
    brief = load_brief(record["brief_id"])
    ocr = json.loads((run / "images" / job_id / "ocr.json").read_text())
    numbers = check_numbers([item for item in ocr["ocr"] + ocr["ocr_upscaled"] if "World" not in item["text"]], brief["values"],
                            formal.screen_pilot.allowed_numbers(brief), brief["labels"])
    confirmed = set(record["numbers"].get("ocr_missed_but_read_by_both_reviewers", []))
    reasons = [reason for reason in record["verdict"]["reasons"] if not reason.startswith(("多出数字", "数值缺失"))]
    if numbers["extra_numbers"]:
        reasons.append("多出数字：" + "、".join(numbers["extra_numbers"]))
    missing = [value for value in numbers["values_missing"] if value not in confirmed]
    if missing:
        reasons.append("数值缺失或印错：" + "、".join(missing))
    return {"brief_id": record["brief_id"], "arm": record["arm"], "pass": not reasons, "reasons": reasons,
            "quality": record["quality"], "mean_mae": record["verdict"]["mean_mae"], "image": str(run / "images" / job_id / "raw.png")}


def collect():
    rows = {}
    for run in (V11, V12):
        for job_id, record in json.loads((run / "results.json").read_text())["records"].items():
            rows[job_id] = recheck(run, job_id, record)
    for job_id, record in json.loads((V10 / "reviewer-comparison.json").read_text())["pro"]["records"].items():
        rows[job_id] = {**record, "image": str(V10 / "images" / job_id / "raw.png")}
    return rows


def table(rows, key):
    out = {}
    for row in rows.values():
        bucket = out.setdefault(key(row), {"n": 0, "pass": 0, "quality": [], "mae": []})
        bucket["n"] += 1
        bucket["pass"] += row["pass"]
        bucket["quality"].append(row["quality"])
        if row["mean_mae"] is not None:
            bucket["mae"].append(row["mean_mae"])
    for bucket in out.values():
        bucket["rate"] = round(bucket["pass"] / bucket["n"], 3)
        bucket["quality"] = round(statistics.mean(value for value in bucket["quality"] if value is not None), 2)
        bucket["mae"] = round(statistics.mean(bucket["mae"]), 2) if bucket["mae"] else None
    return out


def pairs(rows, execute):
    config = tomllib.loads((ROOT / "config.thuvis.toml").read_text())
    config["vlm"]["timeout_s"] = 600
    key = credential(config["image"], ROOT)
    reviewers = {"sol": "codex/gpt-6.1-sol", "dspro": "deepseek/deepseek-v4-pro"}
    clients = {name: VisionJSONClient({**config["vlm"], "model": model}, key, V12 / f"calls-ablation-{name}") for name, model in reviewers.items()}
    best = {}
    for job_id, row in rows.items():
        slot = (row["brief_id"], row["arm"])
        if row["pass"] and row["arm"] in ARMS and (slot not in best or row["quality"] > rows[best[slot]]["quality"]):
            best[slot] = job_id
    tasks = []
    for brief_id in sorted({row["brief_id"] for row in rows.values()}):
        members = [best[(brief_id, arm)] for arm in ARMS if (brief_id, arm) in best]
        for first, second in itertools.combinations(sorted(members), 2):
            if random.Random(f"ablation-{first}-{second}").random() < 0.5:
                first, second = second, first
            tasks += [(name, brief_id, first, second) for name in reviewers]
    if not execute:
        return {"planned_pairs": len(tasks)}
    briefs = {}

    def compare(item):
        name, brief_id, first, second = item
        brief = briefs.setdefault(brief_id, load_brief(brief_id))
        result = clients[name].complete(
            f"pair-{first}--{second}",
            f"两张信息图展示相同数据（{brief['metric']}）。比较：overall 整体更适合公开发表（同时考虑美观、含义与数据可信）；"
            "aesthetic 更美观；meaning 含义更清晰有力。只能回答 1、2 或 tie。",
            formal.pilot.Pair, [Path(rows[first]["image"]), Path(rows[second]["image"])], max_tokens=32000)
        return name, {"brief_id": brief_id, "first": first, "second": second, **result}

    results = {name: [] for name in reviewers}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for outcome in pool.map(lambda item: formal.pilot._safe(compare, item), tasks):
            if outcome:
                results[outcome[0]].append(outcome[1])
    groups = {job_id: row["arm"] for job_id, row in rows.items()}
    return {"best": {f"{brief}/{arm}": job for (brief, arm), job in best.items()}, "pairs": results,
            "win_rates": {name: {dimension: win_rates(items, groups, dimension) for dimension in ("overall", "aesthetic", "meaning")}
                          for name, items in results.items()}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pairs", action="store_true", help="调用模型做四种做法最佳图的两两比较")
    args = parser.parse_args()
    rows = collect()
    kinds = {brief: load_brief(brief)["kind"] for brief in {row["brief_id"] for row in rows.values()}}
    summary = {"arms": table(rows, lambda row: row["arm"]),
               "by_kind": {f"{kind}/{arm}": value for (kind, arm), value in
                           ((tuple(name.split("|")), value) for name, value in table(rows, lambda row: f"{kinds[row['brief_id']]}|{row['arm']}").items())},
               "by_brief": {name.replace("|", "/"): value for name, value in table(rows, lambda row: f"{row['brief_id']}|{row['arm']}").items()}}
    summary["comparison"] = pairs(rows, args.pairs)
    save_record(V12 / "ablation.json", {"summary": summary, "rows": rows})
    for arm in ARMS:
        value = summary["arms"][arm]
        print(arm, f"{value['pass']}/{value['n']}", value["rate"], value["quality"], value["mae"])
    print(json.dumps(summary["comparison"].get("win_rates", summary["comparison"]), ensure_ascii=False))


if __name__ == "__main__":
    main()
