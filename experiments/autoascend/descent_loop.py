"""REJECTED 2026-07-22 -- isolates the waste locus but can't fix it by wrapping. Two variants measured:
 (a) level-SELECTION change only (this file): INERT -- byte-identical to baseline (dl_active counter proved
     the patch runs, 6 calls/game, but output is unchanged). The wall-search waste is NOT in which level gets
     picked; it is in explore1's UNBOUNDED search (the director passes exploration_strategy(None) at
     global_logic:641), which runs to completion regardless of the selection.
 (b) + bound explore1 to search_prio_limit=0 when a downstair is bfs-reachable, relying on this file's swept
     transition to move on instead of loop: STALLS (all 6 smoke games ran past a 350s timeout, no output) --
     the swept transition does NOT save it; bounded explore1 still loops with nothing to do. Confirms the
     memory: bounding the exploration stalls, the exploration is load-bearing, and the fix needs explore1
     itself rewritten from scratch (the frozen code marks it "TODO: refactor entire function"), not a wrapper.
Kept as the record of exactly where the waste is. [[lore-slowness-exploration-coupling]]

GREENFIELD descent-loop (2026-07-22). Replaces AA's go_to_least_explored_level search_count PARITY game
-- the load-bearing busy-loop that makes the char wall-search a fully-walked level just to raise its own
counter (median 1279 turns on DL1, the root of the DL5 over-exploration -> walk-into-every-group attrition).

The parity decision is nested inside go_to_level_strategy, so this monkeypatches the whole method, faithful
to the original EXCEPT the stay/move decision. New decision: stay on the current transit level only while it
has REAL reachable frontier (bfs-reachable walkable adjacent to UNSEEN stone / an unopened door). Once the
frontier is swept, MOVE ON -- do NOT wall-search for search-count parity. Wall-search (the old parity gate)
only as a genuine-stuck fallback: no reachable frontier here AND no unexplored stairs anywhere on the path
(the forward stair is behind a hidden passage).

Why this beats the two failure modes we measured:
 - vs FASTEXPLORE (stalls DL1 -> 18642 turns): FASTEXPLORE counted an unexplored (untaken) DOWNstair as
   "stay work", pinning the char on its own exit stair. Here the stay decision is FRONTIER-ONLY -- an untaken
   downstair is NOT stay-work, so the sibling explore_stairs preempt TAKES it instead of the char stalling.
 - vs pace_descent (ping-pongs, 25011 fires): this IS the director's own decision, not a preempt on top, so
   there's nothing to ping-pong against.

Branch safety is inherited from AA: levels_to_explore_to_get_to still returns the Mines(2-4)/Sokoban(6-10)
transit sets, and explore_stairs still takes branch stairs; we only change WHEN a transit level is "done".
Uses a corrected unseen-stone frontier (the built-in _lore_has_frontier counted seen dead rock).
[[lore-slowness-exploration-coupling]]
"""
import numpy as np
from autoascend.exploration_logic import ExplorationLogic
from autoascend.strategy import Strategy
from autoascend.glyph import G
from autoascend import utils


def _reachable_frontier(self):
    """Corrected frontier: bfs-reachable walkable tile adjacent to UNSEEN stone or an unopened door."""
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
    if getattr(ExplorationLogic, "_lore_descent_loop", False):
        return ["descent_loop (already applied)"]

    @Strategy.wrap
    def go_to_level_strategy(self, dungeon_number, level_number, go_to_strategy, explore_strategy):
        yield True
        try:
            import lore_patches as _lp
            _lp._bump("dl_active")
        except Exception:
            pass
        while 1:
            levels_to_search = self.levels_to_explore_to_get_to(dungeon_number, level_number)
            if len(levels_to_search) == 0:
                break

            @Strategy.wrap
            def go_to_least_explored_level():
                levels_to_search = self.levels_to_explore_to_get_to(dungeon_number, level_number)
                if not levels_to_search:
                    yield False

                exploration_levels = {level: self.agent.levels[level].search_count.sum()
                                      for level in levels_to_search}
                for level in sorted(levels_to_search):
                    if len(self.get_unexplored_stairs(*level, all=True)) > 0:
                        exploration_levels[level] -= 10000

                min_exploration_level = min(exploration_levels.values())
                cur = self.agent.current_level().key()

                # LORE greenfield decision: stay ONLY while real reachable frontier remains (open ground to
                # walk). Do NOT stay to wall-search for search_count parity, and -- unlike FASTEXPLORE -- do
                # NOT treat an untaken downstair as stay-work (explore_stairs takes it). Wall-search only when
                # genuinely stuck: no frontier here AND no unexplored stairs anywhere (forward path hidden).
                if cur in levels_to_search:
                    if _reachable_frontier(self):
                        yield False
                    else:
                        any_unexplored_stairs = any(len(self.get_unexplored_stairs(*lv, all=True)) > 0
                                                    for lv in levels_to_search)
                        if not any_unexplored_stairs and exploration_levels[cur] < min_exploration_level + 150:
                            yield False  # genuinely stuck -> wall-search this level for the hidden path
                yield True

                for level in levels_to_search:
                    if exploration_levels[level] == min_exploration_level:
                        target_level = level
                        break
                else:
                    assert 0
                path = self.get_path_to_level(*target_level)
                assert path is not None
                self.follow_level_path_strategy(path, go_to_strategy).run()
                assert self.agent.current_level().key() == target_level

            if self.agent.current_level().key() not in levels_to_search:
                go_to_least_explored_level().run()
                assert self.agent.current_level().key() in levels_to_search
                continue

            explore_strategy.preempt(self.agent, [
                self.explore_stairs(go_to_strategy, all=True)
                        .condition(lambda: self.agent.current_level().key() in levels_to_search),
                go_to_least_explored_level(),
            ], continue_after_preemption=False).run()

        path = self.get_path_to_level(dungeon_number, level_number)
        assert path is not None, \
                (self.agent.current_level().key(), (dungeon_number, level_number), self.get_achievable_levels())
        self.follow_level_path_strategy(path, go_to_strategy).run()
        assert self.agent.current_level().key() == (dungeon_number, level_number)

    ExplorationLogic.go_to_level_strategy = go_to_level_strategy
    ExplorationLogic._lore_descent_loop = True
    return ["descent_loop (frontier-swept transit decision)"]
