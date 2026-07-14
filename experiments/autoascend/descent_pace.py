"""LORE standalone: pace the DL1 exit -- leave when leveled enough, or on a food emergency.

Grounded tension (no-unstick A/B): apply_unstick_dl1 exits DL1 the moment the char is
Hungry (any XL) -> it enters the DoD UNDER-LEVELED -> combat deaths (12/16). But NOT
exiting (staying to farm DL1 toward XL8) -> STARVATION (9/16), because DL1 is food-limited
and can't grant XL8. Neither extreme works.

Fix (the sweet spot): exit DL1 when EITHER (a) leveled enough (XL >= min_xl) AND hungry
-- descend with enough HP/level to survive the DoD -- OR (b) a real food emergency (WEAK+),
so it never starves on DL1. So the char levels a bit on DL1 (safer descent) but bails
before starving. Replaces apply_unstick_dl1 (do NOT apply both -- both patch
GlobalLogic.update). Composes with sokoban_first (the milestone advance is remapped).

Standalone module; apply(min_xl=5).
"""
from autoascend import global_logic as _gl


def apply(min_xl=5):
    from autoascend.glyph import Hunger
    M = _gl.Milestone
    if getattr(_gl.GlobalLogic, "_lore_descpace", False):
        return ["descent_pace (already applied)"]
    try:
        import lore_patches as _lp
        _bump = _lp._bump
    except Exception:
        def _bump(_n):
            pass
    _orig_update = _gl.GlobalLogic.update

    def patched(self):
        _orig_update(self)
        try:
            if self.milestone == M.BE_ON_FIRST_LEVEL:
                bl = self.agent.blstats
                hungry = int(bl.hunger_state) >= int(Hunger.HUNGRY)
                weak = int(bl.hunger_state) >= int(Hunger.WEAK)
                leveled = int(bl.experience_level) >= min_xl
                if (hungry and leveled) or weak:
                    self.milestone = M(int(self.milestone) + 1)
                    _bump("descent_pace")
        except Exception:
            pass

    _gl.GlobalLogic.update = patched
    _gl.GlobalLogic._lore_descpace = True
    return ["descent_pace (exit DL1 at XL>=%d or WEAK)" % min_xl]
