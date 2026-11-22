from pathlib import Path
import sys

from analogy.core import Config, ModelClient, read_json, write_json
from analogy.models import Candidate
from analogy.pipeline import generate_report, write_cards
from analogy.render import render_candidate


def rebuild(root: Path) -> None:
    conditions = read_json(root / "conditions.json")
    for condition in conditions:
        directory = root / condition["directory"]
        config = Config()
        config.data = read_json(directory / "config.snapshot.json")
        client = ModelClient(config, directory)
        brief = read_json(directory / "s1-brief/brief.json")
        entries = []
        for file in sorted((directory / "evaluated").glob("*.json")):
            entry = read_json(file)
            output = directory / "s5-render" / entry["candidate_id"]
            if (output / "glyph.svg").exists():
                rendering = render_candidate(client, Candidate.model_validate(entry["candidate"]), brief, output)
                entry["render"] = rendering
                entry["eligible"] = not entry["validation_errors"] and entry["gates"].get("local_passed", False) and rendering["passed"] and not rendering["glyph_fallback"]
                write_json(file, entry)
            entries.append(entry)
        condition["eligible"] = sum(entry.get("eligible", False) for entry in entries)
        condition["cards"] = write_cards(directory, entries, brief, config.section("generation")["target_cards"])
        if condition["status"] in ("done", "no_result"):
            condition["status"] = "done" if condition["cards"] else "no_result"
        write_json(directory / "summary.json", {key: value for key, value in condition.items() if key != "directory"})
        write_json(directory / "state.json", {key: value for key, value in condition.items() if key != "directory"})
    write_json(root / "conditions.json", conditions)
    generate_report(root)


if __name__ == "__main__":
    rebuild(Path(sys.argv[1]))
