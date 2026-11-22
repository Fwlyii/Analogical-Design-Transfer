import argparse
from collections import Counter
import hashlib
import html
import json
from pathlib import Path
import random
import shutil
import xml.etree.ElementTree as ET

from defusedxml.common import DefusedXmlException
from PIL import Image

from analogy.composition import render_composition
from analogy.core import Config, InvalidOutput, ModelClient, PendingInference, ROOT, Taxonomy, read_json, write_json
from analogy.gates import evaluate_candidate, validate_candidate
from analogy.models import Candidate
from analogy.protocol import PROTOCOL_VERSION
from analogy.render import framed_preview, pixels
from session_experiment_helpers import pending_jobs


def source_signature(source: Path) -> dict:
    files = sorted([*source.glob("*/evaluated/*.json"), *source.glob("*/s1-brief/brief.json"),
                    *source.glob("*/s5-render/*/level-*.svg"), *source.glob("*/s5-render/*/level-*-48.png"),
                    *source.glob("*/s5-render/*/render.json")])
    return {str(path.relative_to(source)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}


def copy_template(source: Path, output: Path, config: Config, levels: int) -> dict:
    if (output / "render.json").exists():
        return read_json(output / "render.json")
    output.mkdir(parents=True, exist_ok=True)
    palette = config.section("render")["palette"]
    large, small = [], []
    for index in range(levels + 1):
        for name in (f"level-{index}.svg", f"level-{index}-48.png"):
            shutil.copyfile(source / name, output / name)
        small.append(Image.open(output / f"level-{index}-48.png").convert("RGB"))
        large.append(Image.fromarray(pixels((output / f"level-{index}.svg").read_text(), 144)))
    framed_preview(large, 144, palette[2]).save(output / "preview.png")
    framed_preview(small, 48, palette[2]).save(output / "preview-48.png")
    report = read_json(source / "render.json")
    states = report["numeric_contract"]["states"]
    indices = sorted(range(levels + 1), key=lambda index: states[index]["visual_amount"], reverse=report.get("temporal_direction") == "decreasing")
    framed_preview([large[index] for index in indices], 144, palette[2]).save(output / "temporal-preview.png")
    report.update(renderer="template", source_render_version=report["implementation_version"],
                  implementation_version=PROTOCOL_VERSION, framing="external_equal_frames", preview_48="preview-48.png")
    write_json(output / "render.json", report)
    return report


def summarize(output: Path, plan: list[dict]) -> dict:
    results = []
    for item in plan:
        path = output / item["directory"] / "result.json"
        if path.exists():
            results.append({**item, **read_json(path)})
    metrics = {}
    for arm in ("template", "composition"):
        entries = [entry for entry in results if entry["arm"] == arm]
        decoded = [entry for entry in entries if "G3" in entry.get("gates", {}).get("results", {})]
        metrics[arm] = {"planned": len([item for item in plan if item["arm"] == arm]), "completed": len(entries),
                        "decoded": len(decoded), "render_pass": sum(entry.get("render", {}).get("passed", False) for entry in entries),
                        "count_hits": sum(entry["gates"]["results"]["G3"]["count_exact_hits"] for entry in decoded),
                        "object_hits": sum(entry["gates"]["results"]["G3"]["object_hits"] for entry in decoded),
                        "value_recovery": sum(entry["gates"]["results"]["G3"]["recovery"] for entry in decoded) / len(decoded) if decoded else None,
                        "process_pass": sum(entry["gates"]["results"]["G5"]["passed"] for entry in decoded),
                        "eligible": sum(entry["eligible"] for entry in entries),
                        "errors": sum("error" in entry for entry in entries)}
    pairs = {}
    for entry in results:
        pairs.setdefault(entry["case_id"], {})[entry["arm"]] = entry
    changes = Counter()
    for pair in pairs.values():
        if all(arm in pair and "G3" in pair[arm].get("gates", {}).get("results", {}) for arm in ("template", "composition")):
            changes["complete_pairs"] += 1
            for metric, field in (("object", "object_hits"), ("count", "count_exact_hits")):
                before = pair["template"]["gates"]["results"]["G3"][field] > 0
                after = pair["composition"]["gates"]["results"]["G3"][field] > 0
                label = "improved" if after and not before else "worsened" if before and not after else "both_passed" if after else "both_failed"
                changes[f"{metric}_{label}"] += 1
    summary = {"protocol_version": PROTOCOL_VERSION, "planned_pairs": len(plan) // 2,
               "completed_records": len(results), "metrics": metrics, "paired_changes": dict(changes),
               "prior_art_verdict": "not_checked", "limitations": [
                   "Fixed v4 concepts; this tests rendering, not causal superiority of ideation methods.",
                   "Both arms use newly framed native 48px images and the same evaluator; v4 scores are not reused.",
                   "The composition arm adds model inference and flexible placement; this is not a cost-matched renderer-only ablation.",
                   "One same-model reader and judge per image; no human calibration or public novelty search.",
                   "Static quantity checks do not establish trigger mechanisms or real-world irreversible behavior."]}
    write_json(output / "metrics.json", summary)
    write_json(output / "results.json", results)
    rows = ["|渲染组|完成/计划|渲染通过|逐帧计数全对|物件识别|平均数值关系恢复|过程检查|本地全部通过|错误|",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for arm, metric in metrics.items():
        recovery = "—" if metric["value_recovery"] is None else f'{metric["value_recovery"]:.2f}'
        rows.append(f'|{arm}|{metric["completed"]}/{metric["planned"]}|{metric["render_pass"]}|{metric["count_hits"]}|{metric["object_hits"]}|{recovery}|{metric["process_pass"]}|{metric["eligible"]}|{metric["errors"]}|')
    (output / "report.md").write_text("# v5 固定概念渲染配对实验\n\n" + "\n".join(rows) + "\n\n" + "\n".join("- " + item for item in summary["limitations"]) + "\n")
    cards = []
    for case_id, pair in sorted(pairs.items()):
        entry = next(iter(pair.values()))
        comparisons = []
        for arm in ("template", "composition"):
            if arm in pair:
                record = pair[arm]
                image = record["directory"] + "/preview.png"
                detail = html.escape(json.dumps({key: record.get(key) for key in ("eligible", "error", "gates", "render")}, ensure_ascii=False, indent=2))
                comparisons.append(f'<section><h3>{arm}</h3><img src="{image}" alt="{arm}状态图"><details><summary>查看检查记录</summary><pre>{detail}</pre></details></section>')
        cards.append(f'<article><h2>{html.escape(entry["imagery"])}</h2><p>{html.escape(case_id)}</p><div class="pair">' + "".join(comparisons) + '</div></article>')
    (output / "gallery.html").write_text('<!doctype html><html lang="zh"><meta charset="utf-8"><title>v5 渲染配对实验</title><style>body{font:16px system-ui;background:#f4f1ea;margin:24px}article{background:white;padding:16px;margin:16px 0}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px}img{width:100%}pre{white-space:pre-wrap;font-size:12px}</style><h1>固定概念，比较两种渲染</h1><p>展示放大的状态图。盲读实际使用48px图集；包含失败候选，公开查新未执行。</p>' + "".join(cards) + '</html>')
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="runs/pilot-sol-v4")
    parser.add_argument("--out", default="runs/pilot-sol-v5")
    parser.add_argument("--config", default="config.sol-v5.toml")
    args = parser.parse_args()
    source, output = ROOT / args.source, ROOT / args.out
    config = Config(ROOT / args.config)
    signature = {"protocol_version": PROTOCOL_VERSION, "config": config.data, "source": str(source), "source_files": source_signature(source)}
    signature_path = output / "experiment-signature.json"
    if signature_path.exists() and read_json(signature_path) != signature:
        raise ValueError("Paired experiment inputs changed; use a new directory")
    records = sorted(source.glob("*/evaluated/*.json"))
    if not records:
        raise ValueError("No source candidates")
    plan = []
    for index, path in enumerate(records):
        for arm_index, arm in enumerate(("template", "composition")):
            case_id = path.parents[1].name + "--" + path.stem
            plan.append({"case_id": case_id, "source_record": str(path), "source_method": read_json(path)["method"],
                         "arm": arm, "sample": index * 10 + arm_index,
                         "directory": f"cases/{case_id}/{arm}"})
    random.Random(config.section("llm")["seed"]).shuffle(plan)
    write_json(signature_path, signature)
    write_json(output / "config.snapshot.json", config.data)
    write_json(output / "experiment-plan.json", plan)
    mms = [read_json(path) for path in sorted((ROOT / "runs/sol-library/mms").glob("*.json"))]
    client = ModelClient(config, output / "inference")
    for item in plan:
        folder = output / item["directory"]
        if (folder / "result.json").exists():
            continue
        record_path = Path(item["source_record"])
        record = read_json(record_path)
        candidate = Candidate.model_validate(record["candidate"])
        brief = read_json(record_path.parents[1] / "s1-brief/brief.json")
        errors = validate_candidate(candidate, brief, record["structure"] if record["method"] == "transfer" else None, Taxonomy())
        result = {"imagery": candidate.imagery, "candidate": candidate.model_dump(), "brief": brief,
                  "source_method": record["method"], "validation_errors": errors, "eligible": False}
        try:
            if item["arm"] == "template":
                rendering = copy_template(record_path.parents[1] / "s5-render" / record["candidate_id"], folder, config, brief["value_range"]["levels"])
            else:
                rendering = render_composition(client, candidate, brief, folder, item["sample"])
            gates = evaluate_candidate(client, candidate, brief, record["structure"], mms, item["sample"], folder / "preview-48.png", rendering)
            result.update(render=rendering, gates=gates, eligible=not errors and rendering["passed"] and gates["local_passed"])
            write_json(folder / "result.json", result)
        except PendingInference:
            continue
        except (InvalidOutput, ValueError, ET.ParseError, DefusedXmlException) as error:
            result["error"] = str(error)
            write_json(folder / "result.json", result)
    print(json.dumps(summarize(output, plan), ensure_ascii=False, indent=2))
    print(json.dumps(pending_jobs(config), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
