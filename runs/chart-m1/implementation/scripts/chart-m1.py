from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chartmeta.pipeline import Pilot  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Advance the M-1 chart metaphor pilot as far as available responses allow.")
    parser.add_argument("--config", default="config.chart-m1.toml")
    parser.add_argument("--out", default="runs/chart-m1")
    args = parser.parse_args()
    summary = Pilot(Path(args.config), Path(args.out)).run()
    print(json.dumps({"completed_images": len(summary["results"]), "pending_models": summary["pending_models"],
                      "pending_images": summary["pending_images"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
