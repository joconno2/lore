#!/bin/bash
# Frozen AutoAscend baseline, 100 paired seeds, full-spec role (Val-Dwa-Fem-Law), PYTHONHASHSEED=0.
# Builds aall/autoascend:frozen from the vendored AutoAscend (lore repo data/bots/autoascend),
# checks determinism on seed 1 (two runs), then plays seeds 1..100 in parallel.
set -u
RUN="$HOME/runs/lore-baseline-2026-12-24"
AA="$RUN/aa"; OUT="$RUN/${OUTDIR:-out}"; IMG=${IMG:-aall/autoascend:frozen-clock}
P=${P:-40}; TMO=${TMO:-3600}; S0=${S0:-1}; S1=${S1:-100}; TAG=${TAG:-base}; SKIPDET=${SKIPDET:-0}
mkdir -p "$OUT"
cd "$AA"
if ! docker image inspect $IMG >/dev/null 2>&1; then
  echo "[$(date -Is)] building $IMG"
  echo "image $IMG missing; build aall/autoascend:frozen from aa/Dockerfile, then frozen-clock from clockimg/Dockerfile"; exit 1 || { echo "BUILD FAILED, see build.log"; exit 1; }
fi
echo "[$(date -Is)] image ready"
run_one(){ s=$1; tag=$2; nm=aabase_${tag}_${s}; docker rm -f $nm >/dev/null 2>&1
  t0=$(date +%s)
  timeout -k 30 $TMO docker run --name $nm --rm --ipc=host -v "$AA":/workspace -v "$OUT":/out -w /workspace \
    -e PYTHONPATH=/workspace -e PYTHONHASHSEED=0 -e PYTHONDONTWRITEBYTECODE=1 -e OMP_NUM_THREADS=1 -e GAME_TMO=${GAME_TMO:-1800} \
    $IMG python baseline_val.py $s /out/${tag}_${s}.json > "$OUT/${tag}_${s}.log" 2>&1
  rc=$?; t1=$(date +%s)
  echo "{\"seed\": $s, \"tag\": \"$tag\", \"rc\": $rc, \"elapsed_seconds\": $((t1-t0))}" > "$OUT/${tag}_${s}.wall.json"
  docker rm -f $nm >/dev/null 2>&1; }
export -f run_one; export AA OUT IMG TMO
# determinism check: seed 1 twice
echo "[$(date -Is)] determinism check"
[ "$SKIPDET" = 1 ] || printf "1 detA\n1 detB\n" | xargs -P 2 -L 1 bash -c 'run_one $0 $1'
echo "[$(date -Is)] main run, seeds $S0..$S1 tag $TAG, P=$P"
seq $S0 $S1 | sed "s/$/ $TAG/" | xargs -P $P -L 1 bash -c 'run_one $0 $1'
echo "[$(date -Is)] DONE"
