from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from PIL import Image, ImageDraw

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.image_api import ImageAPIError, credential, generate_one, numeric_usage, save_record


def visual_fixture() -> bytes:
    image = Image.new("RGB", (384, 320), "white")
    drawing = ImageDraw.Draw(image)
    drawing.ellipse((35, 25, 135, 125), fill=(235, 30, 30))
    drawing.polygon([(290, 25), (235, 125), (345, 125)], fill=(25, 65, 235))
    drawing.rectangle((140, 210, 245, 290), fill=(20, 170, 55))
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def chat_probe(api: dict, model: str, task: str, key: str, output: Path, fixture: bytes) -> dict:
    destination = output / f"{model.replace('/', '--')}-{task}.json"
    if destination.exists():
        return json.loads(destination.read_text())
    if task == "vision":
        content = [{"type": "text", "text": "Describe each colored shape in the image, including its color, shape and position. Return only JSON with an objects array; each item has color, shape and position. Do not invent text."},
                   {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(fixture).decode()}}]
    else:
        content = "Reply with exactly API_OK."
    payload = {"model": model, "messages": [{"role": "user", "content": content}], "max_tokens": 1024}
    record = {"model": model, "task": task, "state": "attempt_started", "endpoint": "/chat/completions",
              "started_at": datetime.now(timezone.utc).isoformat(), "max_tokens": 1024}
    with destination.open("x", encoding="utf-8") as handle:
        json.dump(record, handle)
    started = time.monotonic()
    try:
        with httpx.Client(timeout=180, follow_redirects=False) as client:
            response = client.post(api["base_url"].rstrip("/") + "/chat/completions", json=payload,
                                   headers={"Authorization": "Bearer " + key})
        record["http_status"] = response.status_code
        data = response.json()
        if not response.is_success:
            error = data.get("error", {}) if isinstance(data, dict) else {}
            if isinstance(error, str):
                error = {"message": error}
            record["error"] = {field: str(error[field]).replace(key, "[REDACTED]")[:800]
                               for field in ("code", "type", "message") if isinstance(error, dict) and field in error}
            record["state"] = "rejected"
        else:
            record["returned_model"] = str(data.get("model", "")).replace(key, "[REDACTED]")[:256]
            record["usage"] = numeric_usage(data.get("usage"))
            choices = data.get("choices", [])
            answer = choices[0].get("message", {}).get("content") if choices else None
            record["answer"] = str(answer).replace(key, "[REDACTED]")[:8000] if answer is not None else None
            record["finish_reason"] = choices[0].get("finish_reason") if choices else None
            record["state"] = "response_received" if answer else "empty_response"
            if task == "text":
                record["text_matches"] = isinstance(answer, str) and answer.strip() == "API_OK"
    except (httpx.HTTPError, ValueError, AttributeError, IndexError):
        record.update(state="outcome_uncertain", error="transport_or_response_failure")
    finally:
        record["latency_s"] = round(time.monotonic() - started, 3)
        save_record(destination, record)
    print(json.dumps({field: record.get(field) for field in ("model", "task", "state", "http_status", "latency_s")}), flush=True)
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description="Small real text, vision and image endpoint checks; no automatic retries.")
    parser.add_argument("--out", type=Path, default=ROOT / "runs/inferera-model-check")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        parser.error("--execute is required to send real requests")
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    config = tomllib.loads((ROOT / "config.image-inferera.toml").read_text())
    api, vlm = config["image"], config["vlm"]
    key = credential(api, ROOT)
    fixture = visual_fixture()
    (output / "vision-input.png").write_bytes(fixture)
    save_record(output / "vision-ground-truth.json", {"image_sha256": hashlib.sha256(fixture).hexdigest(),
                "objects": [{"color": "red", "shape": "circle", "position": "upper left"},
                            {"color": "blue", "shape": "triangle", "position": "upper right"},
                            {"color": "green", "shape": "rectangle", "position": "lower center"}],
                "sent_in_prompt": False})
    results = []
    results.append(chat_probe(vlm, "codex/" + vlm["model"], "text", key, output, fixture))
    text = chat_probe(vlm, vlm["model"], "text", key, output, fixture)
    results.append(text)
    vision = chat_probe(vlm, vlm["model"], "vision", key, output, fixture)
    results.append(vision)
    if vision["state"] != "response_received":
        results.append(chat_probe(api, "gpt-4.1-mini", "vision", key, output, fixture))
    job = json.loads((ROOT / config["experiment"]["source_run"] / "image-jobs/b-plastic-overlay-s1.json").read_text())
    for model in ("codex/gpt-image-2", "gpt-image-2"):
        image_config = {**api, "model": model}
        folder = output / model.replace("/", "--")
        try:
            with httpx.Client(timeout=240, follow_redirects=False) as client, httpx.Client(timeout=60) as downloader:
                record = generate_one(image_config, job, folder, key, client, downloader)
        except ImageAPIError:
            path = folder / "request.json"
            record = json.loads(path.read_text()) if path.exists() else {"requested_model": model, "state": "local_failure"}
        results.append({"task": "image_generation", **record})
        print(json.dumps({"model": model, "task": "image_generation", "state": record.get("state"),
                          "http_status": record.get("http_status")}), flush=True)
    save_record(output / "summary.json", {"base_url": api["base_url"], "results": results,
                                         "vision_evaluation": "requires_reading_answers_against_fixture",
                                         "automatic_retries": 0})
    print("Saved diagnostics: " + str(output), flush=True)


if __name__ == "__main__":
    main()
