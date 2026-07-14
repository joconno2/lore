"""LORE standalone: force fight2 to run when critically-low-HP + adjacent hostile.

VALIDATED diagnosis (11 diagnostics + hp_discipline test): AA's combat wall is a
PREEMPT-ORDERING bug. At low HP with a hostile monster adjacent, AA's fight/Elbereth
logic is NEVER REACHED -- a higher-priority preempt in global_strategy (eat/explore/etc.)
consumes the cycle, so AA does eat/look/travel/menu actions while the monster bites it to
death. Proof: get_visible_monsters (fight2's first call) not invoked at low HP; hp_discipline
(boosts elbereth_action's priority) fired in only 4/12 games because elbereth_action is
barely called at low HP. So boosting the Elbereth PRIORITY (hp_discipline's layer) can't
help -- fight2 must first be REACHED.

Fix: add a NARROW top-priority preempt that runs fight2 exactly when HP is critically low
AND a hostile monster is adjacent -- the one situation where fight2 is currently starved.
Narrow by construction (fires only in the critical-threat case), so it does not broadly
preempt progression the way a general fight preempt would (hp_discipline docstring: blanket
preempts hurt progression, measured). Uses AA's own fight2; only changes WHEN it is reached.

Standalone module (not lore_patches.py). Apply LAST so it is the outermost preempt.
"""
from autoascend import global_logic as _gl
from autoascend import utils


def apply(crit_frac=0.35, crit_abs=10):
    if getattr(_gl.GlobalLogic, "_lore_combatemerg", False):
        return ["combat_emergency (already applied)"]
    try:
        import lore_patches as _lp
        _bump = _lp._bump
    except Exception:
        def _bump(_n):
            pass
    _orig_gs = _gl.GlobalLogic.global_strategy

    def _adjacent_hostile(agent):
        try:
            ms = agent.get_visible_monsters()  # already excludes peaceful
            py, px = int(agent.blstats.y), int(agent.blstats.x)
            return any(utils.adjacent((py, px), (y, x)) for (_, y, x, _, _) in ms)
        except Exception:
            return False

    def patched_gs(self):
        agent = self.agent

        def crit_and_threat():
            try:
                bl = agent.blstats
                if bl.hitpoints >= max(crit_abs, crit_frac * bl.max_hitpoints):
                    return False
                if _adjacent_hostile(agent):
                    _bump("combat_emergency")
                    return True
            except Exception:
                pass
            return False

        emerg = agent.fight2().condition(crit_and_threat)
        return _orig_gs(self).preempt(agent, [emerg])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_combatemerg = True
    return ["combat_emergency (force fight2 at crit_hp + adjacent hostile)"]
