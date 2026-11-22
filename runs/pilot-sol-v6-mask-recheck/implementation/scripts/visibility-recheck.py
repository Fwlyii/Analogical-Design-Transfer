import argparse
import copy
import hashlib
from pathlib import Path

from analogy.assembly import instance_visibility
from analogy.core import ROOT, read_json, write_json
from analogy.models import SceneAssembly
from analogy.protocol import PROTOCOL_VERSION


def main():
    parser = argparse.ArgumentParser(description="Recheck existing v6 masks without any new model inference or image changes")
    parser.add_argument("--source", default="runs/pilot-sol-v6")
    parser.add_argument("--out", default="runs/pilot-sol-v6-mask-recheck")
    args = parser.parse_args()
    source, output = ROOT / args.source, ROOT / args.out
    if source.resolve() == output.resolve():
        raise ValueError("Recheck must use a separate output directory")
    rows = read_json(source / "results.json")
    settings = read_json(source / "config.snapshot.json")["render"]
    source_paths = [source / "results.json", source / "config.snapshot.json"]
    results = []
    for row in rows:
        folder = source / row["directory"]
        program_path = folder / "assembly.resolved.json"
        source_paths.extend([program_path, *folder.glob("level-*.svg"), *folder.glob("level-*-48.png"), folder / "preview-48.png"])
        program = SceneAssembly.model_validate(read_json(program_path))
        visibility = instance_visibility(program, settings["sizes"], settings["palette"], settings["minimum_instance_visibility"],
                                         output / row["directory"] / "instance-masks")
        rendering = copy.deepcopy(row["render"])
        rendering["checks"] = [check for check in rendering["checks"] if check["name"] != "instance_visibility"] + visibility
        rendering["passed"] = all(check["passed"] for check in rendering["checks"] if check["passed"] is not None)
        eligible = not row["validation_errors"] and rendering["passed"] and row["gates"]["local_passed"]
        results.append({"case_id": row["case_id"], "arm": row["arm"], "imagery": row["imagery"],
                        "source_directory": str(folder), "original_render_passed": row["render"]["passed"],
                        "corrected_render_passed": rendering["passed"], "eligible": eligible, "render": rendering})
    hashes = {str(path.relative_to(source)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(set(source_paths))}
    summary = {"analysis_protocol_version": PROTOCOL_VERSION, "source_protocol_version": 6, "source": str(source),
               "kind": "mechanical_reanalysis_only", "new_model_requests": 0, "images_changed": False,
               "blind_readings_reused": True, "minimum_fraction_unchanged": settings["minimum_instance_visibility"],
               "records": len(results), "metrics": {arm: {"original_render_pass": sum(row["original_render_passed"] for row in results if row["arm"] == arm),
                     "corrected_render_pass": sum(row["corrected_render_passed"] for row in results if row["arm"] == arm),
                     "eligible": sum(row["eligible"] for row in results if row["arm"] == arm)} for arm in sorted({row["arm"] for row in results})},
               "limitations": ["Not a new experiment: all images and model judgments are from v6.",
                               "Visibility tracks declared units; semantic count and identity remain separate."]}
    write_json(output / "source-hashes.json", hashes)
    write_json(output / "results.json", results)
    write_json(output / "summary.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
