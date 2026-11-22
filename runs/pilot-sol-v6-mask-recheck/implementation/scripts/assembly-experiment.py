import argparse
import hashlib
import json
from pathlib import Path
import random
import xml.etree.ElementTree as ET

from defusedxml.common import DefusedXmlException

from analogy.assembly import render_assembly
from analogy.core import Config, InvalidOutput, ModelClient, PendingInference, ROOT, Taxonomy, read_json, write_json
from analogy.gates import evaluate_candidate, validate_candidate
from analogy.models import Candidate
from analogy.protocol import PROTOCOL_VERSION
from paired_experiment import summarize
from session_experiment_helpers import pending_jobs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="runs/pilot-sol-v5")
    parser.add_argument("--out", default="runs/pilot-sol-v6")
    parser.add_argument("--config", default="config.sol-v6.toml")
    args = parser.parse_args()
    source, output = ROOT / args.source, ROOT / args.out
    config = Config(ROOT / args.config)
    source_files = sorted([source / "results.json", *source.glob("cases/*/composition/composition.cleaned.json"),
                           *source.glob("cases/*/composition/level-*.svg"), *source.glob("cases/*/composition/level-*-48.png"),
                           *source.glob("cases/*/composition/preview-48.png")])
    hashes = {str(path.relative_to(source)): hashlib.sha256(path.read_bytes()).hexdigest() for path in source_files}
    signature = {"protocol_version": PROTOCOL_VERSION, "config": config.data, "source": str(source),
                 "source_kind": "v5_composition", "source_files": hashes}
    signature_path = output / "experiment-signature.json"
    if signature_path.exists() and read_json(signature_path) != signature:
        raise ValueError("Assembly experiment inputs changed; use a new directory")
    cases = sorted([row for row in read_json(source / "results.json") if row["arm"] == "composition"], key=lambda row: row["case_id"])
    if len(cases) != 12:
        raise ValueError("Expected all twelve source concepts")
    plan = [{"case_id": row["case_id"], "source_method": row["source_method"], "arm": arm, "sample": index * 10 + arm_index,
             "directory": f'cases/{row["case_id"]}/{arm}'}
            for index, row in enumerate(cases) for arm_index, arm in enumerate(("free_v5", "assembly"))]
    random.Random(config.section("llm")["seed"]).shuffle(plan)
    write_json(signature_path, signature)
    write_json(output / "experiment-plan.json", plan)
    write_json(output / "config.snapshot.json", config.data)
    by_case = {row["case_id"]: row for row in cases}
    client = ModelClient(config, output / "inference")
    mms = [read_json(path) for path in sorted((ROOT / "runs/sol-library/mms").glob("*.json"))]
    for item in plan:
        folder = output / item["directory"]
        if (folder / "result.json").exists():
            continue
        source_row = by_case[item["case_id"]]
        old_record = read_json(Path(source_row["source_record"]))
        candidate = Candidate.model_validate(source_row["candidate"])
        brief = source_row["brief"]
        errors = validate_candidate(candidate, brief, old_record["structure"] if source_row["source_method"] == "transfer" else None, Taxonomy())
        result = {"imagery": candidate.imagery, "candidate": candidate.model_dump(), "brief": brief,
                  "source_method": source_row["source_method"], "validation_errors": errors, "eligible": False}
        try:
            baseline = read_json(source / source_row["directory"] / "composition.cleaned.json") if item["arm"] == "free_v5" else None
            rendering = render_assembly(client, candidate, brief, folder, item["sample"], baseline)
            gates = evaluate_candidate(client, candidate, brief, old_record["structure"], mms, item["sample"], folder / "preview-48.png", rendering)
            result.update(render=rendering, gates=gates, eligible=not errors and rendering["passed"] and gates["local_passed"])
            write_json(folder / "result.json", result)
        except PendingInference:
            continue
        except (InvalidOutput, ValueError, ET.ParseError, DefusedXmlException) as error:
            result["error"] = str(error)
            write_json(folder / "result.json", result)
    print(json.dumps(summarize(output, plan, ("free_v5", "assembly")), ensure_ascii=False, indent=2))
    print(json.dumps(pending_jobs(config), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
