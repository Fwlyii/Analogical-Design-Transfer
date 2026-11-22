from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chartmeta.data import load_brief  # noqa: E402
from chartmeta.screen import screen_verdict  # noqa: E402

RUN = ROOT / "runs/chart-formal-v10"


def combine(second_file: str, second: str) -> dict:
    base = json.loads((RUN / "results.json").read_text())
    other = json.loads((RUN / second_file).read_text())
    briefs = {}
    records = {}
    for job_id, record in base["records"].items():
        brief = briefs.setdefault(record["brief_id"], load_brief(record["brief_id"]))
        reviews = {name: result for name, result in (("sol", base["reviews"][job_id].get("sol")),
                                                      (second, other["reviews"][job_id].get(second))) if result}
        shapes = {name: shape for name, shape in (("sol", record["shapes"].get("sol")),
                                                   (second, other["records"][job_id]["shapes"].get(second))) if shape}
        numbers = json.loads((RUN / "images" / job_id / "ocr.json").read_text())
        missing = list(numbers["values_missing"]) if "values_missing" in numbers else []
        raw = numbers.get("numbers", numbers)
        missing = list(raw["values_missing"])
        complete = len(reviews) == 2
        confirmed = [value for value in missing if complete and all(
            any(detail["printed_correct"] and f"{detail['truth']:g}" == value for detail in result["scores"]["details"])
            for result in reviews.values())]
        checked = {**raw, "values_missing": [value for value in missing if value not in confirmed]}
        verdict = screen_verdict(checked, shapes, len(brief["labels"]))
        reasons = list(verdict["reasons"])
        if len(shapes) < 2 or not complete:
            reasons.append("评审调用失败")
        flat = [name for name, shape in shapes.items() if "trend" in shape and not shape["trend"]["kept"]]
        if flat:
            reasons.append("趋势未画出：" + "、".join(flat))
        flagged = [name for name, result in reviews.items() if result["shape_contradiction"]]
        if flagged:
            reasons.append("形状矛盾：" + "、".join(flagged))
        values = [value for result in reviews.values() for value in (result["aesthetic"], result["metaphor_clarity"])]
        records[job_id] = {"brief_id": record["brief_id"], "arm": record["arm"], "pass": not reasons, "reasons": reasons,
                           "quality": round(sum(values) / len(values), 2) if values else None, "mean_mae": verdict["mean_mae"]}
    return records


def summarize(records: dict) -> dict:
    table = {}
    for record in records.values():
        for slot in (record["arm"], f"{record['brief_id']}/{record['arm']}"):
            bucket = table.setdefault(slot, {"n": 0, "pass": 0, "quality": []})
            bucket["n"] += 1
            bucket["pass"] += record["pass"]
            bucket["quality"].append(record["quality"])
    for bucket in table.values():
        bucket["quality"] = round(sum(bucket["quality"]) / len(bucket["quality"]), 2)
    return table


if __name__ == "__main__":
    out = {}
    for label, file, name in (("flash", "results.json", "deepseek"), ("pro", "results-dspro.json", "dspro")):
        records = combine(file, name)
        out[label] = {"summary": summarize(records), "records": records}
    (RUN / "reviewer-comparison.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    for label, data in out.items():
        s = data["summary"]
        print(label, {arm: f"{s[arm]['pass']}/{s[arm]['n']} q{s[arm]['quality']}" for arm in ("library", "free", "direct")})
        for brief in ("b-maternal", "b-food", "b-plastic", "b-solar", "b-child"):
            print("  ", brief, {arm: s[f"{brief}/{arm}"]["pass"] for arm in ("library", "free", "direct")})
