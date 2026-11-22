from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.image_api import ImageAPIError, credential, generate_one, public_preflight, save_record


def compose(job: dict, source: Path, target: Path) -> dict:
    from PIL import Image

    from chartmeta.compose import fusion, overlay, replacement
    from chartmeta.data import compute_facts, load_brief
    from chartmeta.pipeline import display_version

    unit_id = job["job_id"].rsplit("-s", 1)[0]
    spec = json.loads((source / "units" / unit_id / "spec.json").read_text())
    brief = load_brief(unit_id.rsplit("-", 1)[0])
    facts = compute_facts(brief)
    chart_type = ("line" if spec["route"] == "overlay" else "area") if facts["kind"] == "time" else "bar"
    with Image.open(target / "raw.png") as image:
        if spec["route"] == "overlay":
            result, geometry, report = overlay(image, facts, chart_type)
        elif spec["route"] == "replacement":
            result, geometry, report = replacement(image, facts, spec["encoding"])
        else:
            result, geometry, report = fusion(image, facts, chart_type, spec["fillers"]["background_color"])
    result.save(target / "chart.png")
    display_version(result, spec["message"]).save(target / "display.png")
    save_record(target / "geometry.json", geometry)
    save_record(target / "composition.json", {"brief": brief, "facts": facts, "report": report,
                                             "forced_selection": spec["forced_selection"],
                                             "visual_evaluation": "pending_actual_image_review"})
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Inferera image API smoke test; one image by default, three maximum.")
    parser.add_argument("--config", type=Path, default=ROOT / "config.image-inferera.toml")
    parser.add_argument("--out", type=Path, help="Use a separate output directory for an explicitly reviewed retry.")
    parser.add_argument("--max-images", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--execute", action="store_true", help="Enable paid image requests.")
    parser.add_argument("--preflight", action="store_true", help="Read the public model catalog without credentials.")
    args = parser.parse_args()
    config = tomllib.loads(args.config.read_text(encoding="utf-8"))
    api, experiment = config["image"], config["experiment"]
    source = ROOT / experiment["source_run"]
    target = ROOT / (args.out if args.out is not None else experiment["output_run"])
    if source.resolve() == target.resolve() or source.resolve() in target.resolve().parents:
        raise ImageAPIError("output must be separate from the archived source run")
    target.mkdir(parents=True, exist_ok=True)
    jobs = [json.loads((source / "image-jobs" / f"{name}.json").read_text()) for name in experiment["jobs"][:args.max_images]]
    plan = {"base_url": api["base_url"], "endpoint": api["endpoint"], "requested_model": api["model"],
            "source_run": str(source), "output_run": str(target), "selected_jobs": [job["job_id"] for job in jobs],
            "image_calls_maximum": len(jobs), "automatic_retries": 0,
            "reference_image_input": False, "corpus_retrieval": False,
            "scope": "Existing hand-authored pattern concepts; API and hybrid rendering feasibility only"}
    save_record(target / "plan.json", plan)
    summary = {"mode": "execute" if args.execute else "dry_run", "generated": 0, "composited": 0,
               "requested_model": api["model"], "output_run": str(target), "visual_evaluation": "not_performed"}
    with httpx.Client(timeout=api["timeout_s"], follow_redirects=False) as client, \
            httpx.Client(timeout=60, follow_redirects=False) as downloader:
        if args.preflight:
            save_record(target / "public-preflight.json", public_preflight(api, client))
        if not args.execute:
            summary["credential_status"] = "available"
            try:
                credential(api, ROOT)
            except ImageAPIError:
                summary["credential_status"] = "missing_or_placeholder"
            summary["status"] = "prepared"
        else:
            try:
                key = credential(api, ROOT)
                for job in jobs:
                    folder = target / job["job_id"]
                    record = generate_one(api, job, folder, key, client, downloader)
                    summary["generated"] += 1
                    if not record["dimensions_match_request"]:
                        raise ImageAPIError("unexpected_dimensions: raw image saved; composition stopped")
                    compose(job, source, folder)
                    summary["composited"] += 1
                summary["status"] = "generated_and_composited"
            except ImageAPIError as exc:
                summary.update(status="blocked", reason=str(exc))
            except (ValueError, OSError, ImportError):
                summary.update(status="composition_failed", reason="raw images retained; inspect local rendering")
    save_record(target / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["status"] in ("prepared", "generated_and_composited") else 2


if __name__ == "__main__":
    raise SystemExit(main())
