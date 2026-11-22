from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("formal_pilot", ROOT / "scripts/formal-pilot.py")
formal = importlib.util.module_from_spec(spec)
sys.modules["formal_pilot"] = formal
spec.loader.exec_module(formal)

from chartmeta.data import load_brief  # noqa: E402
from chartmeta.image_api import credential, save_record  # noqa: E402
from chartmeta.safety import SAFE_DESIGN  # noqa: E402
from chartmeta.vision_api import VisionJSONClient  # noqa: E402

BRIEFS = ("b-maternal", "b-food", "b-plastic", "b-solar", "b-child", "b-co2pc", "b-lifeexp", "b-internet", "b-renew", "b-landuse",
          "b-co2world", "b-lifeworld", "b-poverty", "b-literacy", "b-meat")
REPEATS = 4


def raw_prompt(brief):
    head = formal.screen_pilot.direct_prompt(brief).split("\n")[:3]
    return "\n".join(head + [SAFE_DESIGN])


def main():
    parser = argparse.ArgumentParser(description="Raw direct generation: no design rules, only data and the safety rule.")
    parser.add_argument("--out", type=Path, default=ROOT / "runs/chart-raw-v12")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--stop-after", choices=["plan", "safety", "generate"], default=None)
    args = parser.parse_args()
    if not args.execute:
        parser.error("--execute is required for real API calls")
    args.out.mkdir(parents=True, exist_ok=True)
    config = tomllib.loads((ROOT / "config.thuvis.toml").read_text())
    config["vlm"]["timeout_s"] = 600
    image_config = {**config["image"], "size": "1024x1536", "timeout_s": 400}
    key = credential(config["image"], ROOT)
    formal.pilot.REVIEWERS.clear()
    formal.pilot.REVIEWERS.update({"sol": "codex/gpt-6.1-sol", "dspro": "deepseek/deepseek-v4-pro"})
    formal.REVIEW_TOKENS = 32000
    briefs = [load_brief(brief_id) for brief_id in BRIEFS]
    jobs = [{"job_id": f"{brief['brief_id']}-raw-r{repeat}", "brief_id": brief["brief_id"], "arm": "raw", "concept": None,
             "prompt": raw_prompt(brief) + f"\n（独立第 {repeat} 稿。）"} for brief in briefs for repeat in range(1, REPEATS + 1)]
    save_record(args.out / "jobs.json", {"jobs": jobs})
    print(f"Planned {len(jobs)} images", flush=True)
    if args.stop_after == "plan":
        return
    jobs = formal.safety_screen(VisionJSONClient({**config["vlm"], "model": config["safety"]["model"]}, key, args.out / "calls-safety"),
                                briefs, jobs, args.out)
    print(f"After safety screen: {len(jobs)} images", flush=True)
    if args.stop_after == "safety":
        return
    print("generation failures:", formal.generate(image_config, key, jobs, args.out), flush=True)
    if (args.out / "breaker.json").exists():
        print("BREAKER TRIPPED: generation halted, evaluation skipped. See breaker.json", flush=True)
        return
    if args.stop_after == "generate":
        return
    print(json.dumps(formal.evaluate(config, key, briefs, jobs, args.out), ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
