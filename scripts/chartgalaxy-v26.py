from __future__ import annotations

import argparse
import hashlib
import html
import importlib.util
import json
from pathlib import Path
import sys

import httpx
import numpy as np
from PIL import Image
from pydantic import BaseModel

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chartmeta.image_api import credential, generate_one, save_record
from chartmeta.reference_layout import LayoutPlan, bounded_preview, measure_columns, render, transparent_asset
from chartmeta.vision_api import VisionJSONClient

OUT = ROOT / "runs/chartgalaxy-v26"
JOBS = {
    "coins": {"reference": "1", "labels": ["iPad", "Wearables", "Mac", "Services", "iPhone"], "values": [12, 18, 15, 23, 32], "unit": "%", "title": "ILLUSTRATIVE REVENUE MIX", "variant": "coin_stack"},
    "coffee": {"reference": "2", "labels": ["Italy", "USA", "France", "Spain", "UK"], "values": [480000, 360000, 300000, 240000, 120000], "unit": "tons", "title": "COFFEE CONSUMPTION", "variant": "glass_column"},
}


class VisualReview(BaseModel):
    readable_labels: list[str]
    readable_values: list[str]
    all_labels_values_correct: bool | None
    serious_visual_defect: bool | None
    aesthetics_1_to_5: int | None
    topic_illustration_present: bool | None
    observations: list[str]
    uncertainty: list[str]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def settings():
    config = tomllib.loads((ROOT / "config.thuvis.toml").read_text())
    key = credential(config["image"], ROOT.parent / "Analogy-Based")
    return config, key


def freeze():
    files = [ROOT / "docs/67-chartgalaxy-small-reproduction.md", ROOT / "src/chartmeta/reference_layout.py", Path(__file__), ROOT / "src/chartmeta/image_api.py", ROOT / "src/chartmeta/vision_api.py"]
    files += sorted((OUT / "references").glob("*")) + sorted((OUT / "upstream").glob("*"))
    snapshot = {"date": "2026-12-03", "kind": "two_case_mechanism_reconstruction_not_author_pipeline", "upstream_commit": "22067671d453f61716e4559a8525673df06275e6", "jobs": JOBS, "frozen_files": {str(path.relative_to(ROOT)): sha(path) for path in files}, "caps": {"image_requests_including_failed_probe": 5, "layout_vlm": 2, "independent_review_vlm": 4}, "preview_limits": {"long_edge": 900, "bytes": 204800, "per_call": 1}}
    path = OUT / "manifest.json"
    if path.exists():
        if read(path) != snapshot:
            raise ValueError("frozen_inputs_or_implementation_changed")
    else:
        save_record(path, snapshot)
    for name, brief in JOBS.items():
        folder = OUT / "samples" / name
        folder.mkdir(parents=True, exist_ok=True)
        save_record(folder / "brief.json", brief)


def plan_jobs():
    freeze()
    config, key = settings()
    client = VisionJSONClient(dict(config["vlm"], timeout_s=360), key, OUT / "calls/layout")
    for name, brief in JOBS.items():
        folder = OUT / "samples" / name
        prompt = f'''Extract the visual design of the attached ChartGalaxy infographic for a new data-bound infographic.
New data: {json.dumps(brief)}. Use title {brief['title']} and subtitle explicitly saying Synthetic data, not actual statistics.
Keep the reference palette, typography mood, cylinder metaphor, common baseline, and a prominent thematic illustration. This is a small mechanism reconstruction with a generic SVG renderer, not a freeform code generation task.
Return variant {brief['variant']}. Boxes use normalized [x,y,width,height] on a square canvas. All three boxes must be disjoint and inside the canvas. title_box includes title AND subtitle. chart_box includes bars and the values above them; its y >= 0.28, height >= 0.35, and bottom <= 0.85, leaving category labels and footer below it. Illustration box must be in the header, separate from title. Adapt asymmetric source layouts to avoid data-dependent collisions; disclose design_changes. Header should be visually strong and illustration big enough to be meaningful.
Colors must be exact #RRGGBB RGB values. illustration_prompt must request a single tasteful thematic emblem matching the reference, pure white background, absolutely no text/numbers/charts. For coin_stack keep golden body and gold top; for glass_column use coffee-brown body, a light coffee surface, and thin dark outline. Glass columns are full with constant fill fraction: the full outside height encodes the data, no inconsistent second liquid level. New data must never be presented as actual national statistics or company results.'''
        (folder / "layout-prompt.txt").write_text(prompt)
        try:
            result = client.complete(name, prompt, LayoutPlan, images=[OUT / "references" / f"{brief['reference']}.preview.jpg"], max_tokens=3000)
            save_record(folder / "layout.json", result)
            print("LAYOUT", name, "completed", flush=True)
        except Exception as error:
            save_record(folder / "layout-error.json", {"error": str(error)[:500]})
            print("LAYOUT", name, type(error).__name__, str(error), flush=True)
            if any(code in str(error) for code in ["401", "402", "403"]):
                break


def make_image(config, key, name, prompt, folder, reference=None):
    with httpx.Client(timeout=400) as client, httpx.Client(timeout=120) as downloads:
        return generate_one(dict(config["image"], size="1024x1024"), {"job_id": name, "prompt": prompt}, folder, key, client, downloads, images=[reference] if reference else None)


def generate_jobs():
    freeze()
    config, key = settings()
    route_path = OUT / "reference-route.json"
    for name, brief in JOBS.items():
        folder = OUT / "samples" / name
        if not (folder / "layout.json").exists():
            continue
        plan = LayoutPlan.model_validate(read(folder / "layout.json"))
        direct_prompt = f'''Create a beautiful finished infographic, 1024x1024, using this data exactly: {json.dumps(brief)}.
Design/layout extracted from the common reference, also used by the programmatic method: {plan.model_dump_json()}.
Render all data marks, complete category labels, exact values, title/subtitle, and the thematic illustration together. Use a common zero baseline and proportional OUTSIDE cylinder heights. Glass columns use constant fill fraction; do not add a second contradictory liquid-level encoding. Do not omit the Synthetic data notice. No chart grids or unnecessary axes; retain the reference's pictorial design character. Make it publication-quality with no collisions, clipped letters or stray text.'''
        reference = OUT / "references" / f"{brief['reference']}.preview.jpg"
        try:
            if not route_path.exists():
                try:
                    make_image(config, key, name + "-G-reference", direct_prompt, folder / "G-reference", reference)
                    save_record(route_path, {"available": True, "evidence": "actual_reference_image_POST_succeeded"})
                except Exception as error:
                    save_record(route_path, {"available": False, "error": str(error), "fallback": "G-text_is_separate_proxy_reference_condition"})
                    if "http_404" not in str(error):
                        raise
            route = read(route_path)
            if route["available"]:
                condition = "G-reference"
                if not (folder / condition / "request.json").exists():
                    make_image(config, key, name + "-G-reference", direct_prompt, folder / condition, reference)
            elif "http_404" in route.get("error", ""):
                condition = "G-text"
                make_image(config, key, name + "-G-text", direct_prompt, folder / condition)
            else:
                raise ValueError("reference_preflight_failed_no_generation_fallback_authorized_for_this_error")
            bounded_preview(folder / condition / "raw.png", folder / condition / "preview.jpg")
            save_record(folder / "baseline.json", {"condition": condition})
            print("BASELINE", name, condition, "completed", flush=True)
            make_image(config, key, name + "-asset", plan.illustration_prompt, folder / "asset")
            bounded_preview(folder / "asset/raw.png", folder / "asset/preview.jpg")
            asset_info = transparent_asset(folder / "asset/raw.png", folder / "asset/transparent.png")
            save_record(folder / "asset/preparation.json", asset_info)
            render(plan, brief, folder / "asset/transparent.png", folder / "C")
            replay = folder / "verification/replay"
            render(plan, brief, folder / "asset/transparent.png", replay)
            changed = dict(brief, values=list(reversed(brief["values"])))
            counter = folder / "verification/reversed"
            save_record(folder / "counterfactual-brief.json", changed)
            render(plan, changed, folder / "asset/transparent.png", counter)
            measures = {"C": measure_columns(folder / "C/render.png", brief["values"]), condition: measure_columns(folder / condition / "raw.png", brief["values"]), "counterfactual": measure_columns(counter / "render.png", changed["values"])}
            save_record(folder / "measurements.json", measures)
            save_record(folder / "verification.json", {"replay_identical": sha(folder / "C/render.png") == sha(replay / "render.png"), "counterfactual_changed": sha(folder / "C/render.png") != sha(counter / "render.png"), "counterfactual_geometry": measures["counterfactual"]})
            print("RENDER", name, json.dumps(measures), flush=True)
        except Exception as error:
            save_record(folder / "generation-error.json", {"type": type(error).__name__, "error": str(error)[:500]})
            print("GENERATION", name, type(error).__name__, str(error), flush=True)
            if any(code in str(error) for code in ["401", "402", "403"]):
                break


def review_jobs():
    freeze()
    config, key = settings()
    client = VisionJSONClient(dict(config["vlm"], model="deepseek/deepseek-v4-pro", timeout_s=300), key, OUT / "calls/review")
    for name, brief in JOBS.items():
        folder = OUT / "samples" / name
        baseline = read(folder / "baseline.json")["condition"] if (folder / "baseline.json").exists() else "G-text"
        for condition in [baseline, "C"]:
            image = folder / condition / "preview.jpg"
            if not image.exists():
                continue
            prompt = f'''Independently inspect this finished infographic. The generation method is not supplied. Ground truth: labels={brief['labels']}, values={brief['values']}, unit={brief['unit']}. These are synthetic data. Transcribe all readable labels and values; never fill unreadable text from the ground truth. Check missing/clipped text, mismatches, visible seams, implausible objects and stray graphics. Judge aesthetics 1..5 based on the actual image; do not infer beauty from data correctness. The thematic decorative emblem should be recognizable. Use null for unknown. This is a preliminary model inspection, not human validation. Report issues honestly.'''
            try:
                result = client.complete(name + "-" + condition, prompt, VisualReview, images=[image], max_tokens=2000)
                save_record(folder / condition / "model-review.json", result)
                print("REVIEW", name, condition, result, flush=True)
            except Exception as error:
                save_record(folder / condition / "review-error.json", {"error": str(error)[:500]})
                print("REVIEW", name, condition, type(error).__name__, str(error), flush=True)
                if any(code in str(error) for code in ["401", "402", "403"]):
                    return


def report():
    summary = {"kind": "two_case_mechanism_reconstruction", "human_blind_review": "not_run", "samples": [], "calls": []}
    page = ['<!doctype html><meta charset="utf-8"><title>ChartGalaxy v26</title><style>body{font:16px sans-serif;margin:24px;background:#eee}.row{display:flex;gap:18px}figure{flex:1;margin:0}img{max-width:100%;width:420px}pre{white-space:pre-wrap}</style><h1>ChartGalaxy思路：两例小实验</h1><p>公开作者代码未包含最终合成。本页为机制重建；模型预评不等于人工盲评。缩图≤900px/200KiB。</p>']
    previews = []
    for name, brief in JOBS.items():
        folder = OUT / "samples" / name
        row = {"job": name}
        for key in ["baseline", "measurements", "verification", "layout-error", "generation-error"]:
            path = folder / (key + ".json")
            if path.exists():
                row[key] = read(path)
        page.append(f'<h2>{name}</h2><div class="row">')
        images = [("Reference", OUT / "references" / f"{brief['reference']}.preview.jpg")]
        baseline = row.get("baseline", {}).get("condition", "G-text")
        images += [(baseline, folder / baseline / "preview.jpg"), ("C programmatic", folder / "C/preview.jpg"), ("C reversed values", folder / "verification/reversed/preview.jpg")]
        for title, path in images:
            if path.exists():
                with Image.open(path) as image:
                    previews.append({"path": str(path.relative_to(OUT)), "size": list(image.size), "bytes": path.stat().st_size})
                page.append(f'<figure><figcaption>{html.escape(title)}</figcaption><img loading="lazy" src="{path.relative_to(OUT)}"></figure>')
        page.append("</div>")
        for condition in [baseline, "C"]:
            for category in ["model-review", "review-error"]:
                path = folder / condition / (category + ".json")
                if path.exists():
                    row[condition + "_" + category] = read(path)
        page.append('<pre>' + html.escape(json.dumps(row, ensure_ascii=False, indent=2)) + '</pre>')
        summary["samples"].append(row)
    call_paths = list((OUT / "calls").glob("*/*.json")) + list((OUT / "samples").glob("*/*/request.json"))
    for path in call_paths:
        call = read(path)
        summary["calls"].append({"path": str(path.relative_to(OUT)), "state": call.get("state"), "model": call.get("requested_model") or call.get("request", {}).get("model"), "http_status": call.get("http_status"), "usage": call.get("usage"), "latency_s": call.get("latency_s")})
    summary["request_count"] = len(summary["calls"])
    summary["preview_validation"] = {"valid": all(max(item["size"]) <= 900 and item["bytes"] <= 204800 for item in previews), "images": previews}
    save_record(OUT / "summary.json", summary)
    (OUT / "review.html").write_text("\n".join(page), encoding="utf-8")
    print("REPORT", json.dumps({"requests": summary["request_count"], "previews_valid": summary["preview_validation"]["valid"]}), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["plan", "generate", "review", "report"])
    args = parser.parse_args()
    {"plan": plan_jobs, "generate": generate_jobs, "review": review_jobs, "report": report}[args.stage]()


if __name__ == "__main__":
    main()
