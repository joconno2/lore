"""Cache frozen AutoAscend as the `initial` version of the archive.

Upstream ships `initial/` with the cached SWE-bench evaluation of the starting coding agent. Here
the initial version is frozen AutoAscend, and its evaluation is the clock-pinned baseline already
played on seeds 1001..1100 (trx:~/runs/lore-baseline-2026-12-24/out_clock/evo_{seed}.json, image
aall/autoascend:frozen-clock). This script copies those records into initial/games/, writes the
results table the diagnosis step reads and the metadata the archive needs. By definition its DGM
score is 1.0. The baseline runner does not save screens, so diagnoses of the initial version see
the game records without the last screens; every child's games carry them.

Usage: python make_initial.py [--out initial]
"""
import argparse
import json
import os
import sys

from nethack import harness


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="initial")
    args = ap.parse_args()
    seeds = harness.SEEDS_SMALL + harness.SEEDS_MEDIUM
    missing = [s for s in seeds if not os.path.exists(os.path.join(harness.BASE_OUT, f"evo_{s}.json"))]
    if missing:
        sys.exit(f"baseline records missing in {harness.BASE_OUT} for {len(missing)} seeds, first {missing[:5]}")
    games_dir = os.path.join(args.out, "games")
    os.makedirs(games_dir, exist_ok=True)
    rows = []
    for s in seeds:
        r = dict(harness.baseline(s))
        r.setdefault("log_tail", "")
        rows.append(r)
        with open(os.path.join(games_dir, f"{s}.json"), "w") as f:
            json.dump(r, f)
    perf, lines = harness.score(rows)
    perf["stage"] = 2
    perf["source"] = harness.BASE_OUT
    with open(os.path.join(args.out, "eval_games.txt"), "w") as f:
        f.write(lines + "\n")
    with open(os.path.join(args.out, "metadata.json"), "w") as f:
        json.dump({"run_id": "initial", "overall_performance": perf}, f, indent=4)
    print(f"initial: ratio {perf['accuracy_score']:.3f}, median {perf['median_score']}, "
          f"median deepest level {perf['median_max_dlvl']}, {len(rows)} games")


if __name__ == "__main__":
    main()
