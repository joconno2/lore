"""LORE far-ahead lever: DIVE the main dungeon instead of puttering at DL6-12.

Reframe (Jim, 2026-07-14): the goal is the STRONGEST char that can go the distance -- take Medusa,
ascend. "Dies half the time but can take Medusa beats one that survives but can't." Measure the
DEPTH/CAPABILITY CEILING, not early survival. Microlevers (shave early deaths) are worthless.

Diagnosis (capability aggregation over 100 runs of the best stack): the char CRAWLS -- reaches DL10
at a median turn ~24000 (6-10x too slow), ceiling DL12 / XL13, 0% reflection, 0% magic resistance.
It can never touch Medusa (DL21+, needs reflection). ROOT: AA's macro plan ENDS at Mines-end;
Milestone.GO_DOWN is a `# TODO` stub (global_logic.py:554-557, condition=lambda:False). AA is a
Sokoban/early bot with no descent/endgame. The char burns its whole 40k-turn budget exhaustively
searching shallow levels because it has no deep objective after the (usually-failed) early milestones.
See [[lore-nethackchallenge-unseedable]] (why the old survival-rate A/Bs were noise).

Fix: force self.milestone -> GO_DOWN once the char has an early foothold (XL >= dive_xl), so it stops
puttering and runs AA's existing (stubbed-but-functional) descent toward (DoD, 100).

Two verified effects (capagg, n=100-147/arm, ceiling axis):
 1) CEILING: max depth DL12 -> 21 (Medusa's depth). v1 win, committed 067086c at dive_xl=6.
 2) EXCALIBUR: diving EARLIER raises Excalibur 32% (XL6) -> ~41% (XL1/XL3), consistent across both
    early arms, same ceiling (p90=12), no downside (Sokoban same, starvation lower). Pooled early-dive
    vs XL6 p~=0.055. MECHANISM: an early dive keeps the char in the fountain-rich DoD instead of
    branching into the fountain-poor Mines -- the exact Excalibur bottleneck (fountain access) that
    the other agent's DIRECT fountain-routing (excalibur_priority) could not crack without getting the
    fragile char killed. Descent timing (safe) gets the fountains that routing (dangerous) could not.
    Excalibur is the MASTER lever (WITH it 40% reach DL12+, WITHOUT 1%), so +9pp Excalibur = more
    deep-capable chars. Default lowered 6 -> 3 (nearly max Excalibur, slightly better ceiling than XL1).
Measured by max_depth + Excalibur%, NOT survival rate. See [[lore-ceiling-not-floor]].
"""
from autoascend import global_logic as _gl
from autoascend.global_logic import Milestone as _MS


def apply(dive_xl=3):
    if getattr(_gl.GlobalLogic, "_lore_divedeep", False):
        return ["dive_deep (already applied)"]
    _orig_cs = _gl.GlobalLogic.current_strategy

    def patched_cs(self):
        try:
            if self.agent.blstats.experience_level >= dive_xl and int(self.milestone) < int(_MS.GO_DOWN):
                self.milestone = _MS.GO_DOWN
        except Exception:
            pass
        return _orig_cs(self)

    _gl.GlobalLogic.current_strategy = patched_cs
    _gl.GlobalLogic._lore_divedeep = True
    return ["dive_deep (force GO_DOWN dive at XL%d)" % dive_xl]
