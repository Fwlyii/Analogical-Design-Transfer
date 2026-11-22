from pathlib import Path

import jsonschema

from analogy.core import Config, read_json, write_json


def pending_jobs(config: Config) -> list[dict]:
    folder = Path(config.section("llm")["session_dir"])
    pending = []
    for path in sorted((folder / "requests").glob("*.json")):
        request = read_json(path)
        response = Path(request["output_path"])
        if response.exists():
            jsonschema.validate(read_json(response), request["output_schema"])
        else:
            pending.append({"job_id": request["job_id"], "task": request["task"], "sample": request["sample"],
                            "request": str(path.resolve()), "images": request.get("images", [])})
    write_json(folder / "pending.json", pending)
    return pending
