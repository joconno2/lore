"""FUNDAMENTAL MOVE/PACE -- the DIRECTOR rewrite (2026-07-23). Rewriting explore1 itself kept looping
(veteran_move/2/3) -- AA's explore1 is load-bearing. The real root is go_to_level_strategy (the director):
AA's descent is EMERGENT from full exploration (explore_stairs fires only when exploration naturally reaches
a stair), so cutting exploration short anywhere makes the director tight-loop. So keep AA's explore1 for the
hard work and rewrite the DIRECTOR to (a) interrupt exploration once the way down is found, and (b) descend
EXPLICITLY -- no reliance on the emergent explore_stairs, hence no loop.

Per transit level: run AA's explore1(0) .until a downstair is bfs-reachable (after a floor of turns for
items/branches), then take that downstair directly. If exploration finishes with no reachable downstair (the
exit is hidden), fall to AA's explore1(None) which searches robustly. Leaving mid-exploration is what cuts the
36% revisit / 23% wall-search dawdle (the starvation cause); the explicit descend is what avoids the stall.
Navigation to the path set keeps AA's own go_to_least_explored_level. Branch routing (Mines/Sokoban) is the
milestone director's job, unchanged. [[lore-slowness-exploration-coupling]] [[lore-veteran-pace-stack]]
"""
from autoascend.exploration_logic import ExplorationLogic
from autoascend.strategy import Strategy
from autoascend.glyph import G
from autoascend import utils


def apply(min_turns=140):
    if getattr(ExplorationLogic, "_lore_vetnav", False):
        return ["veteran_nav (already applied)"]

    def _been(agent, lvl):
        key = lvl.key(); t = int(agent.blstats.time)
        st = getattr(agent, "_lore_vn_enter", None)
        if st is None or st[0] != key:
            agent._lore_vn_enter = [key, t]; return 0
        return t - st[1]

    def _reachable_downs(agent):
        lvl = agent.current_level(); dis = agent.bfs()
        return sorted((dis[y, x], y, x) for (y, x) in lvl.get_stairs(down=True) if dis[y, x] != -1)

    def _descend(agent, reach):
        _, ty, tx = reach[0]
        agent.go_to(ty, tx)
        if (int(agent.blstats.y), int(agent.blstats.x)) == (ty, tx):
            tries = 0
            while agent.has_pet and tries < 8:
                y0, x0 = agent.blstats.y, agent.blstats.x
                if utils.any_in(agent.glyphs[max(y0 - 1, 0):y0 + 2, max(x0 - 1, 0):x0 + 2], G.PETS):
                    break
                agent.move('.'); tries += 1
            agent.move('>')

    @Strategy.wrap
    def go_to_level_strategy(self, dungeon_number, level_number, go_to_strategy, explore_strategy):
        agent = self.agent
        yield True

        @Strategy.wrap
        def go_to_least_explored_level():
            lts = self.levels_to_explore_to_get_to(dungeon_number, level_number)
            if not lts:
                yield False
            expl = {lv: agent.levels[lv].search_count.sum() for lv in lts}
            for lv in sorted(lts):
                if len(self.get_unexplored_stairs(*lv, all=True)) > 0:
                    expl[lv] -= 10000
            mn = min(expl.values())
            cur = agent.current_level().key()
            if cur in lts and expl[cur] < mn + 150:
                yield False
            yield True
            target = next(lv for lv in lts if expl[lv] == mn)
            path = self.get_path_to_level(*target)
            assert path is not None
            self.follow_level_path_strategy(path, go_to_strategy).run()

        while 1:
            lts = self.levels_to_explore_to_get_to(dungeon_number, level_number)
            if len(lts) == 0:
                break
            if agent.current_level().key() not in lts:
                go_to_least_explored_level().run()
                continue

            # explore (AA's own explore1, bounded) UNTIL the way down is reachable + a floor of turns
            def found_way_down():
                try:
                    lvl = agent.current_level()
                    return _been(agent, lvl) >= min_turns and len(_reachable_downs(agent)) > 0
                except Exception:
                    return False

            self.explore1(0).until(agent, found_way_down).run()

            reach = _reachable_downs(agent)
            if reach:
                before = agent.current_level().key()
                _descend(agent, reach)            # explicit descend -> no emergent-explore_stairs loop
                if agent.current_level().key() == before:
                    # descend didn't land (stair blocked by a monster/door) -> a bounded explore pass
                    # passes turns and lets AA handle the blocker; never tight-loops on a failed descend.
                    self.explore1(0).run()
                continue
            # swept with no reachable downstair -> exit is hidden -> AA's robust unbounded search
            self.explore1(None).until(agent, found_way_down).run()
            reach = _reachable_downs(agent)
            if reach:
                before = agent.current_level().key()
                _descend(agent, reach)
                if agent.current_level().key() == before:
                    self.explore1(0).run()
                continue
            # nothing reachable at all (should be rare) -> let the director pick another level
            go_to_least_explored_level().run()

        path = self.get_path_to_level(dungeon_number, level_number)
        assert path is not None
        self.follow_level_path_strategy(path, go_to_strategy).run()

    ExplorationLogic.go_to_level_strategy = go_to_level_strategy
    ExplorationLogic._lore_vetnav = True
    return ["veteran_nav (director: explore .until exit found, then descend explicitly)"]
