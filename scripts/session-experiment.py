import argparse
import json

from analogy.core import Config, ROOT
from analogy.library import build_library
from analogy.pipeline import experiment
from session_experiment_helpers import pending_jobs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["library", "online", "pending"])
    parser.add_argument("--out", default="runs/pilot-sol-v3")
    parser.add_argument("--count", type=int, default=2)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--config", default="config.sol.toml")
    args = parser.parse_args()
    config = Config(ROOT / args.config)
    library = ROOT / "runs/sol-library"
    if args.stage == "library":
        print(json.dumps(build_library(config, library), ensure_ascii=False, indent=2))
    elif args.stage == "online":
        print(json.dumps(experiment(config, sorted((ROOT / "data/briefs").glob("*.json")), library,
                                    ROOT / args.out, args.repeats, args.count), ensure_ascii=False, indent=2))
    jobs = pending_jobs(config)
    print(json.dumps(jobs, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
