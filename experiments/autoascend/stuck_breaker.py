"""SUPERSEDED / PHANTOM FIX (2026-07-24) -- do NOT add to the stack. The "44% STUCK-alive freeze-loop" this was
built for was an INSTRUMENT BUG: death_log.py built the env directly and never ran aa_profile, so it dropped the
env-flag levers (crash_recovery/antistuck/unstick/eat_fresh). On the REAL committed stack (all levers applied)
stuck-alive is ~0 -- corrected 100-game forensic: combat 77% / starvation 15% / cyclic-crash 7% / petrif 1%,
median DL5, DL8+ 33%, XL7. This file was never wired into the eval stack. Kept as a documented artifact; the
"STUCK 44->39" A/B in the notes below is meaningless (measured on the crippled instrument). See memory
[[lore-freeze-loop-top-issue]] (corrected) and docs/NEXT_STEPS.md.

FREEZE-LOOP BREAKER (2026-07-24, death-forensics issue #1/#2, the 44% STUCK-alive outcome). 100-game
step-logging showed the #1 outcome (44%) is the agent locking into a menu/info-command loop (EXTCMD/#terrain/
LOOK/WHATIS/MOVEFAR/SPACE...) at full HP with the GAME-TURN CLOCK FROZEN, burning the step budget without ever
dying. apply_antistuck can't catch it: it only reacts to AgentPanics, and this loop raises none -- AA just
keeps emitting non-turn-advancing actions. So detect the frozen clock at the ONE chokepoint every env-step goes
through (Agent.step) and force a real turn.

Mechanism: count consecutive Agent.step calls where blstats.time does NOT advance; past a threshold, break out
(ESC a few times to clear any prompt, then step one square in a rotating free direction, else search) -- all of
which advance the game turn and reset AA's state. A reentrancy guard keeps the breakout's own steps from
re-triggering. Purely additive: on a healthy game the counter rarely reaches the threshold.

TUNING (100-game death-log sweep, STUCK% / DL8+): threshold 200 = inert (never fires); 80 = the safe win
(STUCK 44->39%, DL8+ 11=11 held, median XL 5->6); 50 = STUCK 44->45, DL8+ 11->8 (misfires); 35 = catastrophic
(STUCK 76%, DL8+ 1). Also tried gating the counter on non-menu state to allow a lower threshold -- still
misfired at 40 (DL8+ ->0). So a raw step-count safely catches only the LONG freezes; the residual ~39% needs a
strategy-level fix (find the looping exploration/info-command strategy). 80 is the ceiling-safe setting.
[[lore-slowness-exploration-coupling]]
"""
from autoascend.agent import Agent
from autoascend.exceptions import AgentFinished
from nle.nethack import actions as A


def apply(threshold=80, esc_count=3):
    if getattr(Agent, "_lore_stuck_breaker", False):
        return ["stuck_breaker (already applied)"]
    _orig_step = Agent.step
    _dirs = ["n", "s", "e", "w", "ne", "nw", "se", "sw"]

    def _breakout(self):
        for _ in range(esc_count):
            try:
                _orig_step(self, A.Command.ESC)
            except AgentFinished:
                raise
            except Exception:
                break
        k = self.__dict__.get("_lore_sb_k", 0)
        self.__dict__["_lore_sb_k"] = k + 1
        for d in _dirs[k % 8:] + _dirs[:k % 8]:
            try:
                self.move(d)
                return
            except AgentFinished:
                raise
            except Exception:
                continue
        try:
            self.search(1)
        except AgentFinished:
            raise
        except Exception:
            pass

    def step(self, action, additional_action_iterator=None):
        r = _orig_step(self, action, additional_action_iterator)
        try:
            if self.__dict__.get("_lore_sb_breaking"):
                return r
            t = int(self.blstats.time)
        except Exception:
            return r
        if t == self.__dict__.get("_lore_sb_time"):
            n = self.__dict__.get("_lore_sb_n", 0) + 1
        else:
            self.__dict__["_lore_sb_time"] = t
            n = 0
        self.__dict__["_lore_sb_n"] = n
        if n >= threshold:
            self.__dict__["_lore_sb_n"] = 0
            self.__dict__["_lore_sb_breaking"] = True
            try:
                import lore_patches as _lp
                _lp._bump("stuck_breaker_fire")
            except Exception:
                pass
            try:
                _breakout(self)
            finally:
                self.__dict__["_lore_sb_breaking"] = False
        return r

    Agent.step = step
    Agent._lore_stuck_breaker = True
    return ["stuck_breaker (force turn-advance after %d frozen-turn steps)" % threshold]
