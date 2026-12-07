from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "runs/chart-image-code-v25/protocol/experiment-manifest.json"
FAMILIES = {"length_height": {"length", "height"}, "area_fill": {"area", "fill"}, "unit_count": {"count"}}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate(manifest: dict, development: dict) -> dict:
    require(manifest["status"] == "design_only_not_run", "the plan is no longer marked as unexecuted")
    require(manifest["implementation_frozen"] is False, "implementation must be frozen only after development")
    require(manifest["test_values_materialized"] is False, "test values must remain reserved during development")
    require(manifest["remote_requests_made"] == 0, "the design must not claim remote requests")
    test = manifest["test"]
    slots = test["slots"]
    cases = development["cases"]
    require(len(cases) == 6 == manifest["development"]["task_count"], "expected six development cases")
    require(len(slots) == 12 == test["independent_tasks"], "expected twelve reserved test slots")
    ids = [item["task_id"] for item in cases + slots]
    require(len(ids) == len(set(ids)), "development and test task IDs overlap")
    require(Counter(item["family"] for item in cases) == Counter(manifest["development"]["families"]), "development family balance changed")
    require(Counter(item["family"] for item in slots) == Counter({family: 4 for family in FAMILIES}), "test family balance changed")
    for family in FAMILIES:
        require({item["profile"] for item in slots if item["family"] == family} == {"moderate", "zero_tie", "near_values", "wide_range"}, f"{family}: profile coverage incomplete")
    for item in cases + slots:
        require(item["encoding"] in FAMILIES[item["family"]], f"{item['task_id']}: encoding does not match family")
    require(all("values" not in item and "brief_id" not in item for item in slots), "test values or historical briefs leaked into slots")
    for case in cases:
        require(len(case["labels"]) == len(case["values"]) >= 3, f"{case['task_id']}: label/value mismatch")
        require(len(set(case["labels"])) == len(case["labels"]), f"{case['task_id']}: duplicate labels")
        require(all(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0 for value in case["values"]), f"{case['task_id']}: invalid value")
        require(max(case["values"]) > 0, f"{case['task_id']}: all-zero fixture")
        if case["family"] == "unit_count":
            require(case["unit_value"] == 1 and all(value * 2 == int(value * 2) for value in case["values"]), f"{case['task_id']}: unsupported fraction")
        else:
            require(case["scale_max"] >= max(case["values"]), f"{case['task_id']}: scale clips value")

    policy = manifest["image_policy"]
    require(policy["generation_size"] == [1024, 1536], "raw image size changed")
    require(0 < policy["preview_long_edge_px"] <= 960, "preview long edge is too large")
    require(0 < policy["preview_max_bytes"] <= 200 * 1024, "preview file is too large")
    require(policy["attachments_per_call"] == 1, "image batching is enabled")

    accounting = manifest["accounting"]
    require(accounting["automatic_retries"] == 0, "automatic retries change the budget")
    conditions = accounting["conditions"]
    require(set(conditions) == {"G1", "G3", "M", "C0"}, "main conditions changed")
    for name, condition in conditions.items():
        shared = conditions[condition["shares"]] if "shares" in condition else None
        expected_image = condition["additional_image"] + (shared["additional_image"] if shared else 0)
        require(condition["standalone_image"] == expected_image, f"{name}: image sharing is not accounted")
        require(condition["standalone_vlm"] == condition["additional_vlm"] + accounting["shared_vlm_per_design"], f"{name}: shared planner is not accounted")
    require(conditions["G3"]["standalone_image"] == conditions["M"]["standalone_image"], "G3/M image caps differ")
    require(conditions["G3"]["standalone_vlm"] == conditions["M"]["standalone_vlm"], "G3/M VLM caps differ")

    for stage, key, count, designs, arms in [
        ("development", "development_per_round", len(cases), manifest["development"]["designs_per_task"], manifest["development"]["conditions"]),
        ("test", "main_test", len(slots), test["designs_per_task"], test["conditions"]),
    ]:
        instances = count * designs
        expected = {
            "image": instances * sum(conditions[name]["additional_image"] for name in arms),
            "vlm": instances * (accounting["shared_vlm_per_design"] + sum(conditions[name]["additional_vlm"] for name in arms)),
            "output_slots": instances * len(arms),
            "optional_external_review_vlm": instances * len(arms) * 2,
        }
        require(accounting[key] == expected, f"{stage}: budget mismatch")

    design_count = len(slots) * test["designs_per_task"]
    require(design_count == test["design_instances_per_condition"] == 24, "primary denominator changed")
    expected_extensions = {
        "repair_extension": {"image": 0, "vlm": 4, "output_slots": 2, "optional_external_review_vlm": 4},
        "optional_model_edit": {"image_edit": 1, "vlm": 0, "output_slots": 1, "optional_external_review_vlm": 2},
        "ablation_flat": {"image": 2, "vlm": 5, "output_slots": 1, "optional_external_review_vlm": 2},
        "ablation_unprotected": {"image": 0, "vlm": 2, "output_slots": 1, "optional_external_review_vlm": 2},
    }
    for name, rates in expected_extensions.items():
        require(accounting[name] == {key: value * design_count for key, value in rates.items()}, f"{name}: budget mismatch")

    evaluation = manifest["evaluation"]
    require(evaluation["primary_contrast"] == ["M", "G3"], "primary contrast changed")
    require(evaluation["cluster_unit"] == "independent_data_task", "derived images cannot count as independent tasks")
    require(evaluation["unknown_is_pass"] is False, "unknown cannot pass")
    require(evaluation["self_report_masks_are_ground_truth"] is False, "self-report cannot be ground truth")
    return {
        "status": "offline_design_consistency_passed_not_method_validation",
        "development_tasks": len(cases),
        "reserved_test_tasks": len(slots),
        "design_instances_per_condition": design_count,
        "budgets": {"development": accounting["development_per_round"], "main_test": accounting["main_test"]},
        "test_values_materialized": False,
        "remote_requests_made": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline v25 protocol check; no network or image calls.")
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    development = json.loads((args.manifest.parent / manifest["development_file"]).read_text(encoding="utf-8"))
    print(json.dumps(validate(manifest, development), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
