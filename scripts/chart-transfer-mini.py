from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.image_api import ImageAPIError, credential, save_record
from chartmeta.mini import evaluate, extract_library, render_transfer, transfer
from chartmeta.vision_api import VisionJSONClient


def main():
    parser = argparse.ArgumentParser(description="Three reference cards, two new food charts, five image reviews.")
    parser.add_argument("--out", type=Path, default=ROOT / "runs/chart-transfer-mini")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--routes", nargs="+", choices=("replacement", "fusion"), default=["replacement", "fusion"])
    parser.add_argument("--revision", type=int, default=2)
    parser.add_argument("--candidate-source", type=Path, help="Reuse saved candidates and run a new validated screening step.")
    args = parser.parse_args()
    if not args.execute:
        parser.error("--execute is required for real API calls")
    if args.candidate_source is not None and len(args.routes) != 1:
        parser.error("--candidate-source requires exactly one route")
    config = tomllib.loads((ROOT / "config.image-inferera.toml").read_text())
    key = credential(config["image"], ROOT)
    client = VisionJSONClient(config["vlm"], key, args.out / "calls")
    cards = extract_library(client, args.out)
    print("Reference cards extracted: " + str(len(cards)), flush=True)
    tasks, failures = [], []
    for route in args.routes:
        try:
            completed = [path for path in (args.out / "units").glob(f"b-food-{route}-r*/spec.json")
                         if (path.parent / "chart.png").exists()
                         and int(path.parent.name.rsplit("r", 1)[1]) >= args.revision]
            if completed and args.candidate_source is None:
                selected = max(completed, key=lambda path: int(path.parent.name.rsplit("r", 1)[1]))
                spec = json.loads(selected.read_text())
            else:
                spec = transfer(client, args.out, cards, route, args.revision, args.candidate_source)
            print("New concept selected: " + spec["spec_id"], flush=True)
            image = render_transfer(config["image"], key, args.out, spec)
            tasks.append((spec["spec_id"], image, "b-food"))
            print("New chart saved: " + str(image), flush=True)
        except ImageAPIError as exc:
            failures.append({"route": route, "reason": str(exc)})
            print("Route stopped: " + route + " " + str(exc), flush=True)
    for route in ("overlay", "replacement", "fusion"):
        image = ROOT / "runs/chart-inferera-verified" / f"b-plastic-{route}-s1" / "chart.png"
        tasks.append(("b-plastic-" + route, image, "b-plastic"))
    reviews = []
    for name, image, brief in tasks:
        reviews.append(evaluate(client, name, image, brief, args.out))
        print("Reviewed: " + name, flush=True)
    previous_path = args.out / "results.json"
    previous = json.loads(previous_path.read_text()) if previous_path.exists() else {}
    def review_key(review):
        return re.sub(r"-r\d+$", "", Path(review["image"]).parent.name)
    combined = {review_key(review): review for review in previous.get("reviews", [])}
    combined.update({review_key(review): review for review in reviews})
    reviews = list(combined.values())
    new_count = sum(review["brief_id"] == "b-food" for review in reviews)
    save_record(args.out / "results.json", {"reference_cards": len(cards), "new_images": new_count, "existing_images": 3,
                "formal_control_group": False, "references_sent_to_image_model": False, "failed_routes": failures,
                "prior_failures": previous.get("prior_failures", []) + previous.get("failed_routes", []), "reviews": reviews})
    print(json.dumps({"new_charts": new_count, "reviewed_charts": len(reviews), "output": str(args.out)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
