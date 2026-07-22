"""REJECTED 2026-07-22 -- the frontier bug was NOT the stall cause. Measured identical to raw FASTEXPLORE
(dl1_exit 1279->18642, depth 5->1, Mines/Sokoban ->0). The real stall: FASTEXPLORE pins the char on any level
with an UNEXPLORED (untaken) downstair (dest=None until descended) via the -10000 priority bonus -- i.e. on
DL1's own exit stair, forever. Fixing _lore_has_frontier is irrelevant to that. Confirms the parity/stair core
needs a rewrite, not a patch. Kept as the record. [[lore-slowness-exploration-coupling]]

DESCENT-PACING via a corrected FASTEXPLORE. The built-in LORE_FASTEXPLORE path (exploration_logic:189)
is the right idea -- judge a level "done" by real open work, not by wall-searching to raise search_count to
parity (the parity game is the 68%-of-turns waste and the 1279-turn DL1 dawdle). But its `_lore_has_frontier`
is BUGGED: it counts any reachable tile adjacent to `isin(lvl.objects, G.STONE)` -- i.e. ALL stone, including
already-SEEN permanent rock edges that never open up -- so it reports "frontier remains" forever and stalls
the char on DL1 (measured raw FASTEXPLORE: dl1_exit 1279->18642, depth 5->1). And on any error it returned
True (keep exploring) -> also a stall.

AA's OWN frontier target (to_visit_func, exploration_logic:341) uses `~level.seen & isin(glyphs, G.STONE)` --
UNSEEN stone only -- which is the correct exploration frontier. This lever monkeypatches _lore_has_frontier
to match that: reachable walkable tiles adjacent to UNSEEN stone or an unopened door, and fail-CLOSED (return
False -> "no frontier, leave") on error. With this, FASTEXPLORE (enabled via LORE_FASTEXPLORE=1 in the runner)
leaves a level when its real open work is done and only wall-searches when genuinely stuck (no reachable
frontier anywhere on the path), instead of grinding every level to search-count parity. That is descent-pacing
done at the root (the parity game itself), which a preempt-on-top can't achieve -- it just ping-pongs against
the director (pace_descent: 25011 fires, no dl1 change). [[lore-slowness-exploration-coupling]]
"""
import numpy as np
from autoascend.exploration_logic import ExplorationLogic
from autoascend.glyph import G
from autoascend import utils


def _fixed_has_frontier(self):
    try:
        agent = self.agent
        lvl = agent.current_level()
        stone = (~lvl.seen) & utils.isin(agent.glyphs, G.STONE)   # UNSEEN stone = real frontier
        doors = utils.isin(agent.glyphs, G.DOOR_CLOSED)
        if not stone.any() and not doors.any():
            return False
        target = np.zeros_like(stone)
        tmp = np.zeros_like(stone)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy or dx:
                    target |= utils.translate(stone, dy, dx, out=tmp)
                    if dx == 0 or dy == 0:
                        target |= utils.translate(doors, dy, dx, out=tmp)
        dis = agent.bfs()
        target &= lvl.walkable & (dis != -1)
        return bool(target.any())
    except Exception:
        return False   # fail CLOSED: assume nothing left -> leave (the original stalled by returning True)


def apply():
    if getattr(ExplorationLogic, "_lore_fixfe", False):
        return ["fix_fastexplore (already applied)"]
    ExplorationLogic._lore_has_frontier = _fixed_has_frontier
    ExplorationLogic._lore_fixfe = True
    return ["fix_fastexplore (corrected _lore_has_frontier: unseen-stone frontier, fail-closed)"]
