"""QA ANOMALY DETECTOR (2026-07-24). Reads a game's steps.jsonl + verdict.json and classifies WHAT went wrong,
with a signature -- so a hang isn't just "hang" but "frozen-loop cycling actions [99,38] with 0 adjacent
monsters at turn 3715 on DL3". Categories:
  frozen-loop      : the game-turn stops advancing and a small set of actions repeats (the #1 baseline bug).
  combat-freeze    : same, but a hostile is adjacent (fatal freeze while surrounded).
  oscillation      : the turn advances but the character revisits a tiny set of tiles without descending.
  overload         : 'collapse under your load' -- carrying past capacity, can't move.
  engrave-death    : died engraving Elbereth in the dust while attacked.
  starvation/combat/petrification/crash/normal : the rest.
Usage: python qa_check.py <steps.jsonl> <verdict.json>   (prints one line)
       or import and call classify(steps, verdict).
"""
import json, sys
from collections import Counter


def _load_jsonl(path):
    out = []
    try:
        for line in open(path):
            line = line.strip()
            if line:
                out.append(json.loads(line))
    except Exception:
        pass
    return out


def classify(steps, verdict):
    sig = {}
    last = steps[-40:] if steps else []
    msgs = " ".join(str(s.get("msg", "")) for s in last).lower()
    hangreason = (verdict or {}).get("hang_reason")

    # frozen-loop / combat-freeze: find the longest run of a single game-turn in the tail
    runlen = 1; best = 1; best_t = None; run_t = last[0].get("t") if last else None
    for s in last[1:]:
        if s.get("t") == run_t:
            runlen += 1
            if runlen > best:
                best = runlen; best_t = run_t
        else:
            run_t = s.get("t"); runlen = 1
    if verdict and verdict.get("hang") and hangreason == "frozen-turn":
        frozen = [s for s in last if s.get("t") == best_t]
        acts = Counter(str(s.get("act")) for s in frozen)
        adj = max([s.get("adj", 0) for s in frozen] or [0])
        sig = dict(turn=best_t, top_actions=acts.most_common(4), n_distinct=len(acts), adj=adj,
                   dl=(frozen[-1].get("dl") if frozen else None))
        return ("combat-freeze" if adj >= 1 else "frozen-loop"), sig
    if verdict and verdict.get("hang") and hangreason == "no-descent":
        # oscillation vs slow-explore: unique tiles in the tail
        tiles = set((s.get("x"), s.get("y")) for s in steps[-400:])
        sig = dict(unique_tiles=len(tiles), dl=verdict.get("max_depth"), turns=verdict.get("turns"))
        return ("oscillation" if len(tiles) <= 12 else "slow-no-descent"), sig
    if "collapse under your load" in msgs:
        return "overload", {}
    if "dust" in msgs and (steps and steps[-1].get("hp", 9) <= 3):
        return "engrave-death", {}
    if "faint" in msgs or "lack of food" in msgs:
        return "starvation", {}
    if "petrif" in msgs or "stiffen" in msgs:
        return "petrification", {}
    if verdict and (verdict.get("crash") or verdict.get("apply_error")):
        return "crash", {"reason": str(verdict.get("crash") or verdict.get("apply_error"))[:60]}
    if steps and steps[-1].get("hp", 9) <= 3:
        return "combat", {}
    if verdict and verdict.get("hang"):
        return "hang-" + str(hangreason), {}
    return "normal", {"dl": verdict.get("max_depth") if verdict else None}


if __name__ == "__main__":
    steps = _load_jsonl(sys.argv[1])
    verdict = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else {}
    cat, sig = classify(steps, verdict)
    print(json.dumps({"seed": verdict.get("seed"), "cat": cat, "sig": sig,
                      "dl": verdict.get("max_depth"), "hang": verdict.get("hang")}, default=str))
