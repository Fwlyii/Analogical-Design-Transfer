from pathlib import Path
import sys

from analogy.core import Config, ModelClient, normalize, parallel_map, read_json, similarity, write_json
from analogy.models import Decode


def diagnose(root: Path) -> None:
    config = Config()
    config.data = read_json(root / "config.snapshot.json")
    client = ModelClient(config, root / "decoder-diagnostic")
    files = sorted(root.glob("*/evaluated/*.json"))

    def inspect(path: Path) -> dict:
        entry = read_json(path)
        brief = read_json(path.parent.parent / "s1-brief/brief.json")
        candidate = entry["candidate"]
        reading = client.complete("decode_grounded", {"metric": brief["metric"], "visual_description": candidate["visual_description"]}, Decode)
        expected = candidate["primary_encoding"]
        match = normalize(reading.element) in normalize(expected["element"]) or normalize(expected["element"]) in normalize(reading.element) or similarity(reading.element, expected["element"]) >= 0.35
        return {"run": path.parent.parent.name, "candidate_id": entry["candidate_id"], "imagery": candidate["imagery"],
                "expected": expected, "original_reading": entry["gates"]["results"]["G3"]["samples"][0]["reading"],
                "diagnostic_reading": reading.model_dump(),
                "element_lexical_match": bool(match), "direction_match": reading.direction == expected["direction"],
                "grounded_literal": normalize(reading.element) in normalize(candidate["visual_description"])}

    results = parallel_map(inspect, files, config.section("llm")["concurrency"])
    write_json(root / "decoder-diagnostic/results.json", {"posthoc": True, "new_model_calls": client.calls, "results": results,
                                                         "limitation": "A prompt-contract diagnostic on frozen candidates, not an additional effectiveness study."})
    print(f"Completed {len(results)} decoder diagnostics")


if __name__ == "__main__":
    diagnose(Path(sys.argv[1]))
