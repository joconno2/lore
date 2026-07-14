"""LORE standalone: Sokoban-FIRST milestone reorder (the framing-goal lever).

Framing goal = "early-game success into Sokoban strong". Measured (full stack, n=16,
dungeon_number detection): reaches Mines 69% but SOKOBAN 0% -- because AA's milestone
order is MINES-FIRST (BE_ON_FIRST -> FIND_GNOMISH_MINES -> FIND_MINETOWN -> FIND_SOKOBAN,
global_logic.py current_strategy), so it plunges into the dangerous Gnomish Mines and
dies there (combat/starvation) before ever heading to Sokoban. A veteran does Sokoban
EARLY -- it is safe, deterministic, and its prize (bag of holding / amulet of
reflection) makes everything after easier.

Fix: reorder the milestone ADVANCEMENT to 1->4->5->2->3->6 =
  BE_ON_FIRST_LEVEL -> FIND_SOKOBAN -> SOLVE_SOKOBAN -> FIND_GNOMISH_MINES ->
  FIND_MINETOWN -> FIND_MINES_END.
Reuses AA's EXISTING per-milestone (condition, target-level) dispatch -- NO
reimplementation -- via a property on GlobalLogic.milestone whose setter remaps the
+1 advancements. Enum: BE_ON_FIRST=1, FIND_GNOMISH_MINES=2, FIND_MINETOWN=3,
FIND_SOKOBAN=4, SOLVE_SOKOBAN=5, FIND_MINES_END=6.

Gated lever for the reached-Sokoban A/B (evidence for the Sokoban-first vs Mines-first
strategy call -- Jim's, same evidence-first pattern as the class A/B). Standalone module.
"""
from autoascend import global_logic as _gl


def apply():
    M = _gl.Milestone
    if getattr(_gl.GlobalLogic, "_lore_sokofirst", False):
        return ["sokoban_first (already applied)"]
    NEXT = {1: 4, 4: 5, 5: 2, 2: 3, 3: 6}  # Sokoban-first advancement order

    def _get(self):
        return self.__dict__.get("_lore_ms", M(1))

    def _set(self, v):
        cur = self.__dict__.get("_lore_ms", None)
        try:
            if cur is not None and int(v) == int(cur) + 1 and int(cur) in NEXT:
                v = M(NEXT[int(cur)])
        except Exception:
            pass
        self.__dict__["_lore_ms"] = v

    _gl.GlobalLogic.milestone = property(_get, _set)
    _gl.GlobalLogic._lore_sokofirst = True
    return ["sokoban_first (reorder 1->4->5->2->3->6)"]
