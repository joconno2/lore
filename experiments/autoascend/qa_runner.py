"""QA GAME RUNNER (2026-07-24 QA pass). Runs ONE game through the canonical stack (+ optional lever under test)
with three things every prior instrument lacked and that let me ship hanging levers:

  1. HANG WATCHDOG -- counts consecutive env-steps with the game-turn FROZEN; past a threshold it ABORTS the
     game (records hang=True with the recent trajectory) instead of letting it run to the 900s docker timeout.
     A looping lever now FAILS FAST and visibly, in seconds.
  2. STREAMING per-step log (JSONL) -- appended live, so even an aborted/hung game leaves a full trajectory to
     read (I could not debug the hangs before because no json was written).
  3. Structured VERDICT -- outcome / death_cat / depth / xl / turns / hang / crash-traceback / step count /
     apply-error, so the smoke and regression can assert on it.

Stack built ONLY via qa_full_stack.apply_full_stack (no drift). Usage:
  python qa_runner.py <seed> <out_prefix> [extra_lever] [--hang N] [--maxturn N] [--stepcap N]
Writes <out_prefix>.verdict.json and <out_prefix>.steps.jsonl .
"""
import os, sys, json, traceback

# REPRODUCIBILITY (2026-07-28): the game is deterministic per seed ONLY with PYTHONHASHSEED pinned. Python
# randomizes set/dict iteration order per process by default, and AutoAscend's logic (e.g. explore_stairs picking
# from a set of unexplored stairs) depends on that order -- so the SAME seed walks a different game each process,
# and instrumentation perturbs the outcome. That silently invalidated single-seed A/B (prior "verified" results
# ran on random-hashseed games). PYTHONHASHSEED must be set BEFORE the interpreter starts, so re-exec ourselves
# with it pinned if it isn't already. Verified: two runs with PYTHONHASHSEED=0 are byte-identical trajectories.
# Also disable .pyc writing: parallel games share the code mount, and concurrent __pycache__ writes race and
# corrupt a temp .pyc -> a spurious FileNotFoundError mid-import (seen as e.g. "safe_eat: FileNotFoundError").
if os.environ.get("PYTHONHASHSEED") != "0" or not os.environ.get("PYTHONDONTWRITEBYTECODE"):
    os.environ["PYTHONHASHSEED"] = "0"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    os.execv(sys.executable, [sys.executable] + sys.argv)

seed = int(sys.argv[1]); OUTP = sys.argv[2]
extra = [a for a in sys.argv[3:] if not a.startswith("--")]
opt = {a.split("=")[0]: a.split("=")[1] for a in sys.argv[3:] if a.startswith("--") and "=" in a}
HANG = int(opt.get("--hang", "250"))          # frozen-turn env-steps before we call it a hang
STEPCAP = int(opt.get("--stepcap", "80000"))  # absolute env-step backstop
NODESC = int(opt.get("--nodesc", "9000"))     # game-turns without a NEW max-depth -> stuck/loop (chase loops)
os.environ.setdefault("LORE_MAXTURN", opt.get("--maxturn", "50000"))

import qa_full_stack
apply_error = None
applied = []
try:
    applied = qa_full_stack.apply_full_stack(extra_levers=extra)
except Exception as e:
    apply_error = f"{e!r}\n{traceback.format_exc()}"

import gym, nle
import nle.nethack as nh
from autoascend.exceptions import AgentFinished

IX = dict(x=0, y=1, hp=10, mhp=11, depth=12, ac=16, xl=18, time=20, hunger=21)
LOGF = open(OUTP + ".steps.jsonl", "w")
STATE = dict(steps=0, hang=False, hang_reason=None, hang_turn=None, last_turn=None, frozen=0,
             max_depth=0, t_at_maxdepth=0, last_msgs=[])
ACTIONS = None


def _adj(g, x, y):
    c = 0
    H, W = g.shape
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            yy, xx = y + dy, x + dx
            if 0 <= yy < H and 0 <= xx < W and nh.glyph_is_monster(g[yy, xx]):
                c += 1
    return c


if apply_error is None:
    env = gym.make("NetHackChallenge-v0", character=qa_full_stack.ROLE)
    try:
        env.seed(seed, seed)
    except Exception:
        pass
    for _src in (lambda: env.unwrapped.actions, lambda: env.actions):
        try:
            ACTIONS = [a.name if hasattr(a, "name") else str(a) for a in _src()]; break
        except Exception:
            pass

    _orig = env.step

    def hook(a):
        r = _orig(a)
        try:
            obs = r[0]; b = obs["blstats"]; g = obs["glyphs"]
            t = int(b[IX["time"]]); x, y = int(b[IX["x"]]), int(b[IX["y"]])
            msg = bytes(obs["message"]).decode("latin1").strip("\x00").strip()
            rec = dict(s=STATE["steps"], t=t, act=(ACTIONS[a] if ACTIONS and a < len(ACTIONS) else a),
                       hp=int(b[IX["hp"]]), mhp=int(b[IX["mhp"]]), ac=int(b[IX["ac"]]), dl=int(b[IX["depth"]]),
                       xl=int(b[IX["xl"]]), x=x, y=y, hs=int(b[IX["hunger"]]), adj=_adj(g, x, y), msg=msg[:70])
            LOGF.write(json.dumps(rec) + "\n")
            STATE["steps"] += 1
            if msg:
                STATE["last_msgs"] = (STATE["last_msgs"] + [msg])[-8:]
            # WATCHDOG 1: frozen game-turn (menu/travel-interrupt loops)
            if t == STATE["last_turn"]:
                STATE["frozen"] += 1
            else:
                STATE["last_turn"] = t; STATE["frozen"] = 0
            # WATCHDOG 2: no NEW max-depth for a long stretch (chase/oscillation loops advance the turn)
            dl = int(b[IX["depth"]])
            if dl > STATE["max_depth"]:
                STATE["max_depth"] = dl; STATE["t_at_maxdepth"] = t
            nodesc = (t - STATE["t_at_maxdepth"]) if STATE["t_at_maxdepth"] else 0
            if STATE["frozen"] >= HANG:
                STATE["hang"] = True; STATE["hang_reason"] = "frozen-turn"; STATE["hang_turn"] = t
                raise AgentFinished()
            if nodesc >= NODESC:
                STATE["hang"] = True; STATE["hang_reason"] = "no-descent"; STATE["hang_turn"] = t
                raise AgentFinished()
            if STATE["steps"] >= STEPCAP:
                STATE["hang"] = True; STATE["hang_reason"] = "stepcap"; STATE["hang_turn"] = t
                raise AgentFinished()
        except AgentFinished:
            raise
        except Exception:
            pass
        return r
    env.step = hook

    w = __import__("autoascend.env_wrapper", fromlist=["EnvWrapper"]).EnvWrapper(
        env, agent_args=dict(panic_on_errors=False, verbose=False))
    end_exc = None
    try:
        w.main()
    except AgentFinished:
        pass
    except BaseException as e:
        end_exc = f"{e!r}\n{traceback.format_exc()[-1500:]}"
    LOGF.close()
    s = w.get_summary()
    try:
        counters = dict(__import__("lore_patches").COUNTERS)
    except Exception:
        counters = {}
    verdict = dict(seed=seed, extra=extra, n_applied=len(applied), apply_error=None,
                   hang=STATE["hang"], hang_reason=STATE["hang_reason"], hang_turn=STATE["hang_turn"],
                   steps=STATE["steps"],
                   crash=end_exc, end_reason=str(s.get("end_reason"))[:80],
                   turns=s.get("turns"), max_depth=s.get("level_num"), xl=s.get("experience_level"),
                   score=s.get("score"), last_msgs=STATE["last_msgs"], counters=counters)
else:
    LOGF.close()
    verdict = dict(seed=seed, extra=extra, apply_error=apply_error, hang=False, crash=None, steps=0)

json.dump(verdict, open(OUTP + ".verdict.json", "w"), default=str)
print("QA_DONE hang=%s crash=%s dl=%s steps=%s" % (
    verdict.get("hang"), bool(verdict.get("crash") or verdict.get("apply_error")),
    verdict.get("max_depth"), verdict.get("steps")))
