import argparse
import csv
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import jsonschema
import numpy as np
from PIL import Image, ImageDraw

from analogy.core import ROOT, read_json, write_json


def input_hashes(config: str) -> dict:
    files = sorted(set([*ROOT.glob("src/analogy/*.py"), *ROOT.glob("prompts/*.txt"),
                        *ROOT.glob("tests/test*.py"), *ROOT.glob("scripts/*.py"), ROOT / config]))
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}


def update_calibration(path: Path, rows: list[dict]):
    columns = ["case_id", "arm", "preview", "human_object_name", "human_counts", "human_notes"]
    existing = {}
    if path.exists():
        with path.open(newline="") as handle:
            reader = csv.DictReader(handle)
            columns.extend(column for column in reader.fieldnames or [] if column not in columns)
            for row in reader:
                key = (row["case_id"], row["arm"])
                if key in existing:
                    raise ValueError(f"Duplicate calibration key: {key}")
                existing[key] = row
    seen = set()
    for row in rows:
        key = (row["case_id"], row["arm"])
        if key in seen:
            raise ValueError(f"Duplicate result key: {key}")
        seen.add(key)
        existing.setdefault(key, {"case_id": key[0], "arm": key[1]})["preview"] = row["directory"] + "/preview-48.png"
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(existing.values())


def audit_paired(output: Path):
    signature = read_json(output / "experiment-signature.json")
    source = Path(signature["source"])
    for relative, expected_hash in signature["source_files"].items():
        assert hashlib.sha256((source / relative).read_bytes()).hexdigest() == expected_hash, relative
    plan = read_json(output / "experiment-plan.json")
    rows = read_json(output / "results.json")
    assert len(rows) == len(plan) == read_json(output / "metrics.json")["completed_records"]
    config = read_json(output / "config.snapshot.json")
    bridge = Path(config["llm"]["session_dir"])
    assert read_json(bridge / "pending.json") == []
    requests = []
    for path in sorted((bridge / "requests").glob("*.json")):
        request = read_json(path)
        jsonschema.validate(read_json(Path(request["output_path"])), request["output_schema"])
        requests.append({"job_id": request["job_id"], "task": request["task"], "request": str(path),
                         "response": request["output_path"], "images": request.get("images", [])})
    sheet = Image.new("RGB", (360, len(rows) * 88), "#F4F1EA")
    draw = ImageDraw.Draw(sheet)
    image_frames = 0
    baseline_frames = 0
    for index, row in enumerate(sorted(rows, key=lambda item: (item["case_id"], item["arm"]))):
        folder = output / row["directory"]
        condition, identifier = row["case_id"].split("--")
        draw.text((8, index * 88 + 2), condition, fill="#2E282A")
        draw.text((8, index * 88 + 16), identifier + " " + row["arm"], fill="#2E282A")
        frames = sorted(folder.glob("level-*-48.png"))
        if not frames:
            assert "error" in row
            continue
        preview = Image.open(folder / "preview-48.png").convert("RGB")
        assert preview.size == (len(frames) * 60, 60)
        assert len(frames) == len(row["candidate"]["numeric_states"])
        for frame_index, frame_path in enumerate(frames):
            frame = Image.open(frame_path).convert("RGB")
            assert frame.size == (48, 48)
            crop = preview.crop((frame_index * 60 + 6, 6, frame_index * 60 + 54, 54))
            assert np.array_equal(np.array(crop), np.array(frame))
            if row["arm"] == "template":
                old = source / condition / "s5-render" / identifier
                assert frame_path.read_bytes() == (old / frame_path.name).read_bytes()
                svg_path = frame_path.with_name(frame_path.name.replace("-48.png", ".svg"))
                assert svg_path.read_bytes() == (old / svg_path.name).read_bytes()
                baseline_frames += 1
            elif row["arm"] == "free_v5":
                old = source / "cases" / row["case_id"] / "composition"
                assert frame_path.read_bytes() == (old / frame_path.name).read_bytes()
                svg_path = frame_path.with_name(frame_path.name.replace("-48.png", ".svg"))
                assert svg_path.read_bytes() == (old / svg_path.name).read_bytes()
                assert (folder / "preview-48.png").read_bytes() == (old / "preview-48.png").read_bytes()
                baseline_frames += 1
            sheet.paste(frame, (8 + frame_index * 56, index * 88 + 34))
            image_frames += 1
    audit = output / "audit"
    audit.mkdir(exist_ok=True)
    sheet.save(audit / "contact-48.png")
    update_calibration(output / "calibration.csv", rows)
    summary = {"frozen_inputs_unchanged": True, "source_artifacts_unchanged": True, "records": len(rows),
               "pairs": len(plan) // 2, "native_48_frames": image_frames, "pending": 0,
               "baseline_frames_byte_identical": baseline_frames > 0, "baseline_frames_checked": baseline_frames, "unique_requests": len(requests),
               "tasks": dict(Counter(request["task"] for request in requests)), "requests": requests}
    write_json(audit / "summary.json", summary)
    print(json.dumps({key: value for key, value in summary.items() if key != "requests"}, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="runs/pilot-sol-v4")
    parser.add_argument("--config", default="config.sol-v4.toml")
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--paired", action="store_true")
    args = parser.parse_args()
    output = ROOT / args.out
    freeze = output / "frozen-inputs.json"
    hashes = input_hashes(args.config)
    if args.freeze:
        if freeze.exists():
            raise ValueError("Freeze already exists; do not replace a running experiment's implementation.")
        write_json(freeze, hashes)
        print(f"Frozen {len(hashes)} files.")
        return
    if read_json(freeze) != hashes:
        raise ValueError("Experiment implementation changed after freezing.")
    if args.paired:
        audit_paired(output)
        return
    metrics = read_json(output / "metrics.json")
    conditions = read_json(output / "conditions.json")
    config = read_json(output / "config.snapshot.json")
    bridge = Path(config["llm"]["session_dir"])
    pending = read_json(bridge / "pending.json")
    if pending:
        raise ValueError("Inference requests remain pending.")
    rows, requests = [], []
    layouts = defaultdict(Counter)
    for condition in conditions:
        folder = output / condition["directory"]
        for path in sorted((folder / "evaluated").glob("*.json")):
            entry = read_json(path)
            gates = entry.get("gates", {}).get("results", {})
            blind = gates.get("G3", {})
            candidate = entry["candidate"]
            layout = candidate["scene"]["layout"]
            layouts[layout].update(generated=1, render_pass=int(entry.get("render", {}).get("passed", False)),
                                   accepted=int(entry["eligible"]))
            rows.append({"condition": condition["directory"], "candidate_id": entry["candidate_id"],
                         "imagery": candidate["imagery"], "layout": layout, "eligible": entry["eligible"],
                         "validation_errors": entry["validation_errors"],
                         "numeric_states": candidate["numeric_states"],
                         "count_hits": blind.get("count_exact_hits", 0), "object_hits": blind.get("object_hits", 0),
                         "value_recovery": blind.get("recovery"),
                         "failed_gates": [name for name, result in gates.items() if result.get("passed") is False],
                         "render_failures": [check for check in entry.get("render", {}).get("checks", []) if check.get("passed") is False],
                         "render_dir": str((folder / "s5-render" / entry["candidate_id"]).relative_to(output))})
    for request_path in sorted((bridge / "requests").glob("*.json")):
        request = read_json(request_path)
        jsonschema.validate(read_json(Path(request["output_path"])), request["output_schema"])
        requests.append({"job_id": request["job_id"], "task": request["task"], "request": str(request_path),
                         "response": request["output_path"], "images": request.get("images", [])})
    assert len(conditions) == metrics["conditions_completed"] == len(read_json(output / "experiment-plan.json"))
    assert len(rows) == sum(item["generated"] for item in metrics["metrics"].values())
    sheet = Image.new("RGB", (360, len(rows) * 88), "#F4F1EA")
    draw = ImageDraw.Draw(sheet)
    for index, row in enumerate(rows):
        folder = output / row["render_dir"]
        draw.text((8, index * 88 + 2), row["condition"], fill="#2E282A")
        draw.text((8, index * 88 + 16), row["candidate_id"], fill="#2E282A")
        for frame_index, image_path in enumerate(sorted(folder.glob("level-*-48.png"))):
            frame = Image.open(image_path).convert("RGB")
            assert frame.size == (48, 48)
            sheet.paste(frame, (8 + frame_index * 56, index * 88 + 34))
        assert (folder / "temporal-preview.png").exists()
    audit = output / "audit"
    audit.mkdir(exist_ok=True)
    sheet.save(audit / "contact-48.png")
    summary = {"frozen_inputs_unchanged": True, "conditions": len(conditions), "candidates": len(rows),
               "accepted": sum(row["eligible"] for row in rows), "pending": 0,
               "layouts": {name: dict(counts) for name, counts in sorted(layouts.items())},
               "unique_requests": len(requests), "tasks": dict(Counter(request["task"] for request in requests)),
               "candidates_detail": rows, "requests": requests}
    write_json(audit / "summary.json", summary)
    print(json.dumps({key: value for key, value in summary.items() if key not in ("candidates_detail", "requests")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
