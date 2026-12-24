"""NetHack benchmark harness for the Darwin Gödel Machine port.

This replaces DGM's SWE-bench harness (swe_bench/harness.py, swe_bench/report.py) and the
per-instance performance files. An agent version is frozen AutoAscend plus a chain of patches.
The harness applies the chain to a fresh copy of frozen AutoAscend, checks that every file
compiles, plays full games in the frozen image on paired seeds and scores the median game score
against frozen AutoAscend on the same seeds.

The game code (_play, _score) is taken from experiments/openevolve/evaluator.py: paired seeds,
PYTHONHASHSEED=0, a GAME_TMO wall cap inside the game, docker rm -f cleanup. Seeds 1..100 are
held out for the final comparison and are never played here.
"""
import json
import os
import py_compile
import shutil
import statistics as st
import subprocess
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

AA_SRC = os.path.expanduser(os.environ.get("DGM_AA_SRC", "~/runs/lore-baseline-2026-12-24/aa"))
# Clock-pinned baseline: NetHack reads the wall clock (night, moon phase), so games on the same seed
# differ with the time of day unless the clock is fixed. Both the baseline and every game here use
# the image with libfaketime, a fixed FAKETIME and TZ=UTC.
BASE_OUT = os.path.expanduser(os.environ.get("DGM_BASE_OUT", "~/runs/lore-baseline-2026-12-24/out_clock"))
WORK = os.path.expanduser(os.environ.get("DGM_WORK", "~/runs/lore-dgm/work"))
IMG = os.environ.get("DGM_GAME_IMAGE", "aall/autoascend:frozen-clock")
GAME_TMO = int(os.environ.get("EVAL_GAME_TMO", "600"))
RUNNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "play_game.py")

# Small and medium seed sets, the counterpart of swe_bench/subsets/small.json and medium.json.
SEEDS_SMALL = list(range(1001, 1011))
SEEDS_MEDIUM = list(range(1011, 1101))
HELD_OUT = set(range(1, 101))
# A game counts as resolved when it scores at least twice frozen AutoAscend on the same seed.
RESOLVE_FACTOR = 2.0

# One semaphore for every game this process plays, so parallel self-improve attempts share
# the cap instead of each taking it.
_GAME_SLOTS = threading.BoundedSemaphore(int(os.environ.get("EVAL_GAMES_PARALLEL", "6")))


def set_games_parallel(n):
    global _GAME_SLOTS
    _GAME_SLOTS = threading.BoundedSemaphore(int(n))


def baseline(seed):
    with open(os.path.join(BASE_OUT, f"evo_{seed}.json")) as f:
        return json.load(f)


def remove_workdir(d):
    """Games run as root in the container and numba writes root-owned caches into the copy, so
    remove the work dir from inside a container."""
    shutil.rmtree(d, ignore_errors=True)
    if os.path.exists(d):
        parent, name = os.path.split(d.rstrip("/"))
        subprocess.run(["docker", "run", "--rm", "-v", f"{parent}:/w", "--entrypoint", "rm", IMG,
                        "-rf", f"/w/{name}"], capture_output=True)


def copy_frozen_aa(dest):
    """Copy frozen AutoAscend (working tree as used for the baseline) without bytecode caches."""
    shutil.copytree(AA_SRC, dest, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", ".git"))


def materialize(patch_files):
    """Fresh frozen AutoAscend with the patch chain applied. Returns (dir, error)."""
    d = os.path.join(WORK, uuid.uuid4().hex[:12])
    os.makedirs(d)
    aa = os.path.join(d, "aa")
    copy_frozen_aa(aa)
    for pf in patch_files:
        with open(pf) as f:
            p = subprocess.run(["patch", "-p1", "--batch", "--forward"], stdin=f, cwd=aa,
                               capture_output=True, text=True)
        if p.returncode != 0:
            return d, f"patch {pf} failed: {(p.stdout + p.stderr)[-1500:]}"
    for root, _, files in os.walk(os.path.join(aa, "autoascend")):
        for fn in files:
            path = os.path.join(root, fn)
            if fn.endswith(".py") and os.path.exists(path):
                try:
                    py_compile.compile(path, cfile=os.path.join(d, "pyc_check.pyc"), doraise=True)
                except py_compile.PyCompileError as e:
                    return d, f"compile error: {str(e)[-1500:]}"
    os.makedirs(os.path.join(d, "out"))
    return d, None


def _play(d, seed):
    assert seed not in HELD_OUT, f"seed {seed} is held out"
    name = f"dgm_{os.path.basename(d)}_{seed}"
    cmd = ["docker", "run", "--name", name, "--rm", "--ipc=host",
           "-v", f"{d}/aa:/workspace", "-v", f"{d}/out:/out", "-v", f"{RUNNER}:/runner/play_game.py:ro",
           "-w", "/workspace",
           "-e", "PYTHONPATH=/workspace", "-e", "PYTHONHASHSEED=0", "-e", "PYTHONDONTWRITEBYTECODE=1",
           "-e", "OMP_NUM_THREADS=1", "-e", f"GAME_TMO={GAME_TMO}",
           IMG, "python", "/runner/play_game.py", str(seed), f"/out/{seed}.json"]
    with _GAME_SLOTS:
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


def play_games(d, seeds, games_dir):
    os.makedirs(games_dir, exist_ok=True)
    with ThreadPoolExecutor(len(seeds)) as ex:
        rows = list(ex.map(lambda s: _play(d, s), seeds))
    for r in rows:
        with open(os.path.join(games_dir, f"{r['seed']}.json"), "w") as f:
            json.dump(r, f)
    return rows


def game_line(r, b):
    line = (f"seed {r['seed']}: score {r.get('score')} (frozen AA {b.get('score')}), "
            f"deepest level {r.get('max_dlvl')} (frozen AA {b.get('max_dlvl')}), "
            f"turns {r.get('turns')}, end {str(r.get('end'))[:60]}, death: {str(r.get('death'))[:100]}")
    if r.get("log_tail"):
        line += "\n  error tail: " + r["log_tail"][-800:].replace("\n", " | ")
    return line


def score(rows):
    seeds = [r["seed"] for r in rows]
    base = [baseline(s) for s in seeds]
    sc = [float(r.get("score") or 0) for r in rows]
    bsc = [float(b.get("score") or 0) for b in base]
    dl = [int(r.get("max_dlvl") or 0) for r in rows]
    bdl = [int(b.get("max_dlvl") or 0) for b in base]
    med, bmed = st.median(sc), st.median(bsc)
    played = [r for r in rows if r.get("end") != "no result"]
    resolved = [r["seed"] for r, b in zip(rows, base)
                if float(r.get("score") or 0) >= RESOLVE_FACTOR * float(b.get("score") or 0)]
    unresolved = [r["seed"] for r in played if r["seed"] not in resolved]
    perf = {
        # DGM score of the agent: median game score over frozen AutoAscend's median on the same seeds.
        "accuracy_score": med / bmed if bmed else 0.0,
        "median_score": med,
        "baseline_median_score": bmed,
        "mean_score": st.mean(sc),
        "median_max_dlvl": st.median(dl),
        "baseline_median_max_dlvl": st.median(bdl),
        "frac_stuck_dl1": sum(x <= 1 for x in dl) / len(dl),
        "frac_not_finished": sum(1 for r in rows if r.get("end") != "finished") / len(rows),
        "n_finished": sum(1 for r in rows if r.get("end") == "finished"),
        "total_submitted_instances": len(played),
        "total_resolved_instances": len(resolved),
        "total_resolved_ids": resolved,
        "total_unresolved_ids": unresolved,
        "total_emptypatch_ids": [],
        "seeds": seeds,
    }
    lines = "\n".join(game_line(r, b) for r, b in zip(rows, base))
    return perf, lines


def load_games(games_dir):
    rows = []
    for fn in sorted(os.listdir(games_dir), key=lambda x: int(x.split(".")[0])):
        with open(os.path.join(games_dir, fn)) as f:
            rows.append(json.load(f))
    return rows


def evaluate(patch_files, out_dir, test_more_threshold=0.75, seeds_small=SEEDS_SMALL, seeds_more=SEEDS_MEDIUM,
             log=print):
    """Staged evaluation, the counterpart of run_harness_swe.

    Stage 1 plays seeds_small. If the median ratio on them is at least test_more_threshold,
    stage 2 plays seeds_more as well and the agent is scored on all of them together, as DGM
    scores an agent on the small and medium SWE-bench subsets together.
    Returns (overall_performance or None, error or None).
    """
    games_dir = os.path.join(out_dir, "games")
    d, err = materialize(patch_files)
    try:
        if err:
            log(f"materialize failed: {err}")
            return None, err
        log(f"stage 1: {len(seeds_small)} games")
        rows = play_games(d, seeds_small, games_dir)
        perf, lines = score(rows)
        perf["stage"] = 1
        log(f"stage 1 ratio {perf['accuracy_score']:.3f} (median {perf['median_score']} vs {perf['baseline_median_score']})")
        if test_more_threshold is not None and seeds_more and perf["accuracy_score"] >= test_more_threshold:
            log(f"stage 2: {len(seeds_more)} more games")
            rows = rows + play_games(d, seeds_more, games_dir)
            perf, lines = score(rows)
            perf["stage"] = 2
            log(f"stage 2 ratio {perf['accuracy_score']:.3f} (median {perf['median_score']} vs {perf['baseline_median_score']})")
        with open(os.path.join(out_dir, "eval_games.txt"), "w") as f:
            f.write(lines + "\n")
        return perf, None
    finally:
        remove_workdir(d)
