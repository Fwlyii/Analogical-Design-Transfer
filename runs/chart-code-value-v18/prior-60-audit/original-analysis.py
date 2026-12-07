"""v17-cmp 汇总：按 docs/58 事先写定的标准，只读取 runs/chart-correct-v17/cmp/results.json，不改判定。"""
from __future__ import annotations

import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs/chart-correct-v17/cmp"


def sign_test(wins, losses):
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(0, min(wins, losses) + 1)) / 2 ** n
    return round(min(1.0, 2 * tail), 4)


def wilcoxon(diffs):
    values = [d for d in diffs if d != 0]
    n = len(values)
    if n == 0:
        return 1.0, 0
    ranked = sorted(range(n), key=lambda i: abs(values[i]))
    ranks, i = [0.0] * n, 0
    while i < n:
        j = i
        while j + 1 < n and abs(values[ranked[j + 1]]) == abs(values[ranked[i]]):
            j += 1
        for k in range(i, j + 1):
            ranks[ranked[k]] = (i + j) / 2 + 1
        i = j + 1
    plus = sum(r for r, v in zip(ranks, values) if v > 0)
    mean, sd = n * (n + 1) / 4, math.sqrt(n * (n + 1) * (2 * n + 1) / 24)
    z = (plus - mean) / sd if sd else 0
    return round(math.erfc(abs(z) / math.sqrt(2)), 4), n


def main():
    data = json.loads((OUT / "results.json").read_text())
    records, code, jobs = data["records"], data["code"], data["jobs"]

    def rec(job, arm):
        if arm == "C":
            return records[f"{job}--code"] if code[job]["edited_final"] else records[f"{job}--orig"]
        return records.get(f"{job}--{ {'G1': 'orig', 'G2': 'gen'}[arm] }")

    arms = ["G1", "G2", "C"]
    summary = {}
    for arm in arms:
        rows = [rec(job, arm) for job in jobs]
        present = [r for r in rows if r is not None]
        maes = [r["mean_mae"] for r in present if r["mean_mae"] is not None]
        summary[arm] = {"n": len(present), "strict": sum(r["strict"]["pass"] for r in present),
                        "standard": sum(r["standard"]["pass"] for r in present),
                        "mae_mean": round(statistics.mean(maes), 2) if maes else None,
                        "mae_median": round(statistics.median(maes), 2) if maes else None,
                        "quality": round(statistics.mean(r["quality"] for r in present if r["quality"] is not None), 2)}
    tests = {}
    for other in ("G1", "G2"):
        for level in ("strict", "standard"):
            b = c = 0
            for job in jobs:
                x, y = rec(job, "C"), rec(job, other)
                if x is None or y is None:
                    continue
                b += x[level]["pass"] and not y[level]["pass"]
                c += y[level]["pass"] and not x[level]["pass"]
            tests[f"C_vs_{other}_{level}"] = {"C_only": b, f"{other}_only": c, "mcnemar_p": sign_test(b, c)}
        diffs = [rec(job, other)["mean_mae"] - rec(job, "C")["mean_mae"] for job in jobs
                 if rec(job, other) and rec(job, "C") and rec(job, other)["mean_mae"] is not None and rec(job, "C")["mean_mae"] is not None]
        p, n = wilcoxon(diffs)
        tests[f"C_vs_{other}_mae"] = {"n": n, "C_better": sum(d > 0 for d in diffs), "C_worse": sum(d < 0 for d in diffs),
                                      "mean_diff": round(statistics.mean(diffs), 2) if diffs else None, "wilcoxon_p": p}
    edited = [job for job in jobs if code[job]["edited_final"]]
    rescue = {level: {"rescued": sum(records[f"{j}--code"][level]["pass"] and not records[f"{j}--orig"][level]["pass"] for j in edited),
                      "broken": sum(records[f"{j}--orig"][level]["pass"] and not records[f"{j}--code"][level]["pass"] for j in edited),
                      "orig_fail_total": sum(not records[f"{j}--orig"][level]["pass"] for j in jobs)} for level in ("strict", "standard")}
    briefs = defaultdict(list)
    for job in jobs:
        briefs[records[f"{job}--orig"]["brief_id"]].append(job)
    at_least_one = {arm: sum(any(rec(j, arm) and rec(j, arm)["strict"]["pass"] for j in members) for members in briefs.values()) for arm in arms}
    duel = {}
    for name, items in data.get("duels", {}).items():
        for kind in ("code", "gen"):
            tally = {d: Counter() for d in ("overall", "aesthetic", "meaning")}
            for item in items:
                pair = {item["first"], item["second"]}
                target = next((x for x in pair if x.endswith(f"--{kind}")), None)
                if not target:
                    continue
                position = "1" if item["first"] == target else "2"
                for d in tally:
                    answer = item[d]
                    tally[d]["tie" if answer == "tie" else ("win" if answer == position else "loss")] += 1
            duel[f"{name}/{kind}_vs_orig"] = {d: {**dict(c), "sign_p": sign_test(c["win"], c["loss"])} for d, c in tally.items()}
    coverage = Counter((r.get("tier"), r["status"]) for r in code.values())
    reasons = {arm: Counter() for arm in arms}
    for arm in arms:
        for job in jobs:
            r = rec(job, arm)
            if r is None:
                continue
            for reason in r["strict"]["reasons"]:
                reasons[arm][reason.split("：")[0].split(" ")[0] if "：" in reason else reason.split(" ")[0] + (" " + reason.split(" ")[1] if reason.startswith(("sol", "dspro")) else "")] += 1
    b0 = {k: v for k, v in records.items() if k.endswith("--b0")}
    result = {"summary": summary, "tests": tests, "rescue": rescue, "at_least_one_strict_per_brief": at_least_one,
              "n_briefs": len(briefs), "duels": duel, "coverage": {f"{t}/{s}": n for (t, s), n in coverage.items()},
              "strict_fail_reasons": {a: dict(c.most_common()) for a, c in reasons.items()},
              "b0": {"mean_mae": round(statistics.mean(r["mean_mae"] for r in b0.values() if r["mean_mae"] is not None), 2) if b0 else None,
                     "per_brief": {k: r["mean_mae"] for k, r in b0.items()},
                     "max_errors": {k: [s.get("max_error") for s in r["shapes"].values()] for k, r in b0.items()}},
              "edited": len(edited), "gen_failures": data.get("gen_failures"), "minutes": data.get("minutes")}
    (OUT / "analysis.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
