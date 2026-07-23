"""REJECTED 2026-07-22 -- INERT where it matters + STALLS elsewhere. Smoke (6 seeds): 3 byte-identical to
baseline (seed1 dl1=1187 t=10226 == baseline), 3 never completed (stall). The inert half is the decisive
finding: bounded explore1 gives the IDENTICAL DL1 time as unbounded -> DL1's 1187 turns are MOVEMENT (walking
+ re-walking + parking), NOT wall-search. So the "cut the parity wall-search" premise is wrong for the
dominant sink; reducing search is inert by construction. Cutting DL1 time would need to skip walking the open
ground (beeline to stairs) = the dive that skips kit/branches (dead). The real slowness is walking/parking
(fainting=food, standoffs), not search. Descent-pacing at the exploration/navigation layer is now DEFINITIVELY
exhausted (~9 attempts). The fix is the greenfield core rewrite (docs/GREENFIELD_DESIGN_BRIEF.md), Jim's scope.
[[lore-slowness-exploration-coupling]]

GREENFIELD descent-loop v2 (2026-07-22) -- EXPLICIT bounded-explore -> take-stair -> search-when-stuck.

Root cause (pinned across ~8 prior attempts, [[lore-slowness-exploration-coupling]]): AA's per-level
exploration is a busy-loop -- explore1 wall-searches to search_count parity (median 1279 turns on DL1). Every
wrapper failed: bounding explore1 STALLS because when bounded-explore is done, the sibling explore_stairs
preempt does not reliably fire, so the director re-enters bounded-explore (immediately done) forever. The
load-bearing logic is nested (open_visit_search, go_to_least_explored_level) so it can't be monkeypatched --
only the whole go_to_level_strategy can be replaced.

This replaces go_to_level_strategy with an EXPLICIT loop that can't stall (every branch makes progress):
  on a transit level in the path set:
    1. bounded-explore the open ground (explore1(0)) -- finds stairs sitting on open ground, no parity search.
    2. if an unexplored stair is now known here -> TAKE it (explore_stairs.run(), explicit, not a preempt) ->
       descend/branch. This is the step the wrappers couldn't guarantee.
    3. else if the reachable frontier is swept and no stair was found -> the forward stair is hidden ->
       ONE unbounded search pass (explore1(None)) to reveal it. Only here do we wall-search.
Navigation to the path set (cur not in it) keeps AA's original go_to_least_explored_level (faithful copy).

Branch safety: levels_to_explore_to_get_to still returns the Mines(2-4)/Sokoban(6-10) transit sets, so if
this descends past a branch, the director routes the char BACK to it (backtrack, not skip). explore_stairs
takes up/down stairs exactly as AA does. A per-level iteration cap breaks any residual spin instead of hanging.
Smoke-gated on trx before any batch. [[lore-slowness-exploration-coupling]]
"""
import numpy as np
from autoascend.exploration_logic import ExplorationLogic
from autoascend.strategy import Strategy
from autoascend.glyph import G
from autoascend.level import Level
from autoascend import utils


def _reachable_frontier(self):
    try:
        agent = self.agent
        lvl = agent.current_level()
        stone = (~lvl.seen) & utils.isin(agent.glyphs, G.STONE)
        doors = utils.isin(agent.glyphs, G.DOOR_CLOSED)
        if not stone.any() and not doors.any():
            return False
        tgt = np.zeros_like(stone)
        tmp = np.zeros_like(stone)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy or dx:
                    tgt |= utils.translate(stone, dy, dx, out=tmp)
                    if dx == 0 or dy == 0:
                        tgt |= utils.translate(doors, dy, dx, out=tmp)
        dis = agent.bfs()
        tgt &= lvl.walkable & (dis != -1)
        return bool(tgt.any())
    except Exception:
        return False


def apply():
    if getattr(ExplorationLogic, "_lore_descent_loop2", False):
        return ["descent_loop2 (already applied)"]

    @Strategy.wrap
    def go_to_level_strategy(self, dungeon_number, level_number, go_to_strategy, explore_strategy):
        yield True
        try:
            import lore_patches as _lp
            _lp._bump("dl2_active")
        except Exception:
            pass

        def _goto_least():
            # faithful copy of AA's go_to_least_explored_level, used only to navigate TO the path set
            levels_to_search = self.levels_to_explore_to_get_to(dungeon_number, level_number)
            if not levels_to_search:
                return
            exploration_levels = {lv: self.agent.levels[lv].search_count.sum() for lv in levels_to_search}
            for lv in sorted(levels_to_search):
                if len(self.get_unexplored_stairs(*lv, all=True)) > 0:
                    exploration_levels[lv] -= 10000
            min_exploration_level = min(exploration_levels.values())
            target_level = next(lv for lv in levels_to_search if exploration_levels[lv] == min_exploration_level)
            path = self.get_path_to_level(*target_level)
            assert path is not None
            self.follow_level_path_strategy(path, go_to_strategy).run()

        while 1:
            levels_to_search = self.levels_to_explore_to_get_to(dungeon_number, level_number)
            if len(levels_to_search) == 0:
                break

            if self.agent.current_level().key() not in levels_to_search:
                _goto_least()
                assert self.agent.current_level().key() in levels_to_search
                continue

            # --- on a transit level: explicit explore -> take-stair -> search ---
            in_mines = self.agent.current_level().dungeon_number == Level.GNOMISH_MINES
            stalled = 0
            while self.agent.current_level().key() in levels_to_search:
                start_key = self.agent.current_level().key()
                # 1. bounded-explore the open ground (no parity wall-search)
                try:
                    self.explore1(0, trap_search_offset=1, kick_doors=not in_mines).run()
                except Exception:
                    pass
                if self.agent.current_level().key() != start_key:
                    break  # explore ended up changing level (took a stair itself) -> re-evaluate
                # 2. take a discovered-but-untaken stair -> descend / enter branch
                if len(self.get_unexplored_stairs(all=True)) > 0:
                    self.explore_stairs(go_to_strategy, all=True).run()
                    if self.agent.current_level().key() != start_key:
                        break
                    stalled += 1
                # 3. frontier swept, no stair here -> unbounded search for the hidden forward stair
                elif not _reachable_frontier(self):
                    try:
                        self.explore1(None, trap_search_offset=1, kick_doors=not in_mines).run()
                    except Exception:
                        pass
                    stalled += 1
                else:
                    stalled += 1
                if stalled >= 6:
                    break  # residual spin guard -> fall back to the director's level selection
            # if we didn't leave via a stair, let go_to_least pick the next level next outer iteration

        path = self.get_path_to_level(dungeon_number, level_number)
        assert path is not None, \
                (self.agent.current_level().key(), (dungeon_number, level_number), self.get_achievable_levels())
        self.follow_level_path_strategy(path, go_to_strategy).run()
        assert self.agent.current_level().key() == (dungeon_number, level_number)

    ExplorationLogic.go_to_level_strategy = go_to_level_strategy
    ExplorationLogic._lore_descent_loop2 = True
    return ["descent_loop2 (explicit bounded-explore -> take-stair -> search-when-stuck)"]
