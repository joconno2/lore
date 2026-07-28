#!/bin/bash
# QA SMOKE GATE (2026-07-24). Fast pre-flight every lever must pass BEFORE any wide run. Runs qa_runner on a
# small seed set, each under a PER-GAME WALL TIMEOUT -- a missing verdict means docker killed a hung game, which
# is the signal my earlier hanging levers (combat_unstick, lore_fight v2, greenfield) needed and lacked. FAILs
# on any hang (watchdog fired OR timed out), crash, or apply-error.
#
# Usage: qa_smoke.sh [extra_lever]  [n_seeds=8]  [per_game_timeout=150]
#   extra_lever: a module name to add on top of the canonical stack, or "base" for the committed stack alone.
AA="$HOME/nethack-aall/lore/data/bots/autoascend"; cd "$AA"; IMG=aall/autoascend:frozen
EXTRA="${1:-base}"; N="${2:-8}"; TMO="${3:-150}"
ARG=""; TAG="base"; [ "$EXTRA" != "base" ] && ARG="$EXTRA" && TAG="$EXTRA"
rm -f sm_${TAG}_*.verdict.json sm_${TAG}_*.steps.jsonl
run_one(){ s=$1; nm=qasm_${TAG}_${s}; docker rm -f $nm >/dev/null 2>&1
  timeout $TMO docker run --name $nm --rm --ipc=host -v "$AA":/workspace -w /workspace -e PYTHONPATH=/workspace \
    $IMG python qa_runner.py $s /workspace/sm_${TAG}_${s} $ARG >/dev/null 2>&1
  docker rm -f $nm >/dev/null 2>&1; }
export -f run_one; export AA IMG TAG ARG TMO
seq 1 $N | xargs -P $N -I{} bash -c 'run_one {}'
python3 - "$TAG" "$N" <<'PYEOF'
import json, sys, os
tag, n = sys.argv[1], int(sys.argv[2])
hangs=[]; crashes=[]; timeouts=[]; ok=[]
for s in range(1, n+1):
    f=f"sm_{tag}_{s}.verdict.json"
    if not os.path.exists(f):
        timeouts.append(s); continue          # docker killed a hung game -> no verdict
    d=json.load(open(f))
    if d.get("apply_error"): crashes.append((s,"apply")); continue
    if d.get("hang"): hangs.append((s, d.get("hang_reason"))); continue
    if d.get("crash"): crashes.append((s,"crash")); continue
    ok.append((s, d.get("max_depth"), d.get("hang")))
bad = hangs or crashes or timeouts
print(f"SMOKE[{tag}] n={n}: {'FAIL' if bad else 'PASS'}")
print(f"  ok {len(ok)}  hang {len(hangs)}  timeout(no-verdict) {len(timeouts)}  crash {len(crashes)}")
if hangs:    print(f"  HANG seeds: {hangs}")
if timeouts: print(f"  TIMEOUT seeds (killed at {os.environ.get('TMO','?')}s): {timeouts}")
if crashes:  print(f"  CRASH seeds: {crashes}")
sys.exit(1 if bad else 0)
PYEOF
