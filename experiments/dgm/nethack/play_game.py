"""Play one NetHack game with the AutoAscend code mounted at /workspace and write its record.

This is the frozen AutoAscend runner (baseline_val.py in trx:~/runs/lore-baseline-2026-12-24/aa)
with one addition: the record also holds the last five screens of the game, which the diagnosis
step reads. The game itself, the seeding and the wall-time cap are unchanged, so scores match the
frozen AutoAscend records in trx:~/runs/lore-baseline-2026-12-24/out on the same seed.
Usage: python play_game.py SEED OUT_JSON
"""
import sys, json, gym, nle, time, re, os, signal
seed = int(sys.argv[1]); OUT = sys.argv[2]
# LEGIT: real game, lawful dwarven Valkyrie, full 113-action space, NO wizard mode,
# NO placement teleport, NO wished kit. Vanilla AutoAscend playing an honest game.
env = gym.make("NetHackChallenge-v0", character="Val-Dwa-Fem-Law")
try: env.seed(seed, seed)
except Exception: pass
MAXDLVL = [0]; MARKS = set(); LAST = []
_step = env.step
def hook(a):
    r = _step(a)
    try:
        tc = r[0]["tty_chars"]
        txt = "\n".join(bytes(row).decode("latin1").rstrip() for row in tc)
        LAST.append(txt)
        if len(LAST) > 15: LAST.pop(0)
        m = re.search(r"Dlvl:(\d+)", txt)
        if m: MAXDLVL[0] = max(MAXDLVL[0], int(m.group(1)))
        low = txt.lower()
        for k in ("sokoban", "mine town", "minetown", "oracle", "big room",
                  "quest", "medusa", "valley of the dead", "castle", "fort ludios"):
            if k in low: MARKS.add(k)
    except Exception: pass
    return r
env.step = hook
from autoascend.env_wrapper import EnvWrapper
w = EnvWrapper(env, agent_args=dict(panic_on_errors=False, verbose=False))
t0 = time.time()
# Hard cap on wall time: NLE runs as PID 1 in the container and ignores SIGTERM, so an outer
# `timeout` cannot stop a looping game. The alarm raises inside the agent and the summary is still written.
def _alarm(signum, frame): raise TimeoutError("game wall-time cap")
signal.signal(signal.SIGALRM, _alarm); signal.alarm(int(os.environ.get("GAME_TMO", "1800")))
try:
    w.main(); end = "finished"
except BaseException as e:
    end = repr(e)[:80]
KW = ("killed by", "you die", "turn to stone", "petrif", "drown", "starv",
      "you die...", "choke", "food poison")
death = ""
for fr in reversed(LAST):
    for l in fr.split("\n"):
        ls = l.strip()
        if ls and any(k.lower() in ls.lower() for k in KW):
            death = ls; break
    if death: break
s = w.get_summary()
json.dump({"seed": seed, "score": s.get("score"), "turns": s.get("turns"),
           "xl": s.get("experience_level"), "max_dlvl": MAXDLVL[0],
           "branches": sorted(MARKS),
           "death": (death or (LAST[-1].split("\n")[0] if LAST else ""))[:200],
           "end": end, "t": round(time.time() - t0),
           "last_screens": LAST[-5:]},
          open(OUT, "w"), default=str)
print("DONE", flush=True)
