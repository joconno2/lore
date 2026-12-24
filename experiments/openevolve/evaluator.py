"""OpenEvolve evaluator for AutoAscend (NetHack attempt 1, spec Research/Active/cog2027-arms-spec-2026-12-24.md).

The evolved program is one text file holding two AutoAscend source files, each after a
`# ==== FILE: autoascend/<path> ====` line. The evaluator writes them over a copy of frozen
AutoAscend, plays full games in the frozen image on paired seeds, and scores the median game
score against frozen AutoAscend on the same seeds.

Cascade (OpenEvolve defaults, thresholds 0.5 / 0.75):
  stage 1: both files compile and one game (seed 1001) plays at least 500 turns -> 1.0, else 0.0
  stage 2: seeds 1001..1010, combined_score = median score / frozen AA median on those seeds
  stage 3: seeds 1001..1100, same ratio
Seeds 1..100 are held out for the final comparison with frozen AutoAscend.
"""
import json
import os
import py_compile
import re
import shutil
import statistics as st
import subprocess
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor

from openevolve.evaluation_result import EvaluationResult

AA_SRC = os.path.expanduser("~/runs/lore-baseline-2026-12-24/aa")
BASE_OUT = os.path.expanduser("~/runs/lore-baseline-2026-12-24/out_clock")
WORK = os.path.expanduser("~/runs/lore-openevolve/work")
IMG = "aall/autoascend:frozen-clock"  # libfaketime pins the clock: NetHack reads night and moon phase
GAME_TMO = int(os.environ.get("EVAL_GAME_TMO", "600"))
PAR = int(os.environ.get("EVAL_GAMES_PARALLEL", "28"))
FILE_RE = re.compile(r"^# ==== FILE: (autoascend/[\w/]+\.py) ====$", re.M)


def _baseline(seed):
    with open(os.path.join(BASE_OUT, f"evo_{seed}.json")) as f:
        return json.load(f)


def _materialize(program_path):
    text = open(program_path).read()
    marks = list(FILE_RE.finditer(text))
    if len(marks) != 2:
        raise ValueError(f"expected 2 FILE sections, found {len(marks)}")
    d = os.path.join(WORK, uuid.uuid4().hex[:12])
    shutil.copytree(AA_SRC, os.path.join(d, "aa"), symlinks=True)
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end():end]
        body = "\n".join(l for l in body.splitlines() if l.strip() not in ("# EVOLVE-BLOCK-START", "# EVOLVE-BLOCK-END"))
        path = os.path.join(d, "aa", m.group(1))
        with open(path, "w") as f:
            f.write(body.lstrip("\n") + "\n")
        py_compile.compile(path, doraise=True)
    os.makedirs(os.path.join(d, "out"))
    return d


def _play(d, seed):
    name = f"oe_{os.path.basename(d)}_{seed}"
    cmd = ["docker", "run", "--name", name, "--rm", "--ipc=host",
           "-v", f"{d}/aa:/workspace", "-v", f"{d}/out:/out", "-w", "/workspace",
           "-e", "PYTHONPATH=/workspace", "-e", "PYTHONHASHSEED=0", "-e", "PYTHONDONTWRITEBYTECODE=1",
           "-e", "OMP_NUM_THREADS=1", "-e", f"GAME_TMO={GAME_TMO}",
           IMG, "python", "baseline_val.py", str(seed), f"/out/{seed}.json"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=GAME_TMO + 120)
        log = (p.stdout + p.stderr)[-3000:]
    except subprocess.TimeoutExpired:
        log = "outer timeout"
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)
    try:
        with open(f"{d}/out/{seed}.json") as f:
            r = json.load(f)
    except Exception:
        r = {"seed": seed, "score": 0, "max_dlvl": 0, "turns": 0, "end": "no result", "death": ""}
    r["log_tail"] = log if r.get("end") == "no result" else ""
    return r


def _games(program_path, seeds):
    try:
        d = _materialize(program_path)
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"
    try:
        with ThreadPoolExecutor(min(PAR, len(seeds))) as ex:
            rows = list(ex.map(lambda s: _play(d, s), seeds))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return rows, None


def _score(rows, seeds):
    base = [_baseline(s) for s in seeds]
    sc = [float(r.get("score") or 0) for r in rows]
    bsc = [float(b.get("score") or 0) for b in base]
    dl = [int(r.get("max_dlvl") or 0) for r in rows]
    bdl = [int(b.get("max_dlvl") or 0) for b in base]
    med, bmed = st.median(sc), st.median(bsc)
    metrics = {
        "combined_score": med / bmed if bmed else 0.0,
        "median_score": med,
        "baseline_median_score": bmed,
        "mean_score": st.mean(sc),
        "median_max_dlvl": st.median(dl),
        "baseline_median_max_dlvl": st.median(bdl),
        "frac_stuck_dl1": sum(x <= 1 for x in dl) / len(dl),
        "frac_crashed": sum(1 for r in rows if r.get("end") not in ("finished",)) / len(rows),
        "n_games": len(rows),
    }
    lines = []
    for r, b in zip(rows, base):
        lines.append(f"seed {r['seed']}: score {r.get('score')} (frozen AA {b.get('score')}), "
                     f"deepest level {r.get('max_dlvl')} (frozen AA {b.get('max_dlvl')}), "
                     f"turns {r.get('turns')}, end {str(r.get('end'))[:60]}, death: {str(r.get('death'))[:100]}")
        if r.get("log_tail"):
            lines.append("  error tail: " + r["log_tail"][-800:].replace("\n", " | "))
    return metrics, "\n".join(lines)


def evaluate_stage1(program_path):
    rows, err = _games(program_path, [1001])
    if err:
        return EvaluationResult(metrics={"combined_score": 0.0, "compiles": 0.0}, artifacts={"error": err})
    r = rows[0]
    ok = int(r.get("turns") or 0) >= 500
    return EvaluationResult(
        metrics={"combined_score": 1.0 if ok else 0.0, "compiles": 1.0,
                 "stage1_score": float(r.get("score") or 0), "stage1_turns": float(r.get("turns") or 0)},
        artifacts={"stage1_game": json.dumps({k: r.get(k) for k in ("score", "turns", "max_dlvl", "end", "death", "log_tail")})})


def _stage(program_path, seeds):
    rows, err = _games(program_path, seeds)
    if err:
        return EvaluationResult(metrics={"combined_score": 0.0}, artifacts={"error": err})
    m, games = _score(rows, seeds)
    return EvaluationResult(metrics=m, artifacts={"games": games})


def evaluate_stage2(program_path):
    return _stage(program_path, list(range(1001, 1011)))


def evaluate_stage3(program_path):
    return _stage(program_path, list(range(1001, 1101)))


def evaluate(program_path):
    return evaluate_stage3(program_path)
