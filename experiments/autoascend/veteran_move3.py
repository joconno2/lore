"""FUNDAMENTAL MOVE/PACE, v3 (2026-07-23). Reimplementing explore1 from scratch (veteran_move/2) kept stalling
or revisit-looping -- AA's explore1 is carefully tuned and its exact stop/search behavior is load-bearing.
Don't rewrite it; keep AA's WORKING explore1 and just change its STOP CONDITION so the char leaves a level
once it has found the way down, instead of exhausting it (36% revisit + 23% wall-search dawdle -> starvation).

Uses AA's own Strategy.until combinator: run the original explore1 UNTIL a downstair is bfs-reachable (after a
floor of turns on the level, so items/branches still get found). When it trips, the strategy yields and the
milestone director's normal explore_stairs descends -- AA's own descent path, just triggered earlier, so no
stall and no reimplementation bugs. On a hidden-exit level the condition never trips, so AA's full exploration/
search still runs and finds it (load-bearing search untouched -> no strand). This is the whole fundamental
pacing change in one hook: explore less per level, descend when the exit is found. [[lore-slowness-exploration-coupling]]
"""
from autoascend.exploration_logic import ExplorationLogic


def apply(min_turns=140):
    if getattr(ExplorationLogic, "_lore_vetmove3", False):
        return ["veteran_move3 (already applied)"]
    _orig = ExplorationLogic.explore1

    def explore1(self, search_prio_limit=0, *a, **k):
        strat = _orig(self, search_prio_limit, *a, **k)
        agent = self.agent

        def found_the_way_down():
            try:
                lvl = agent.current_level()
                downs = lvl.get_stairs(down=True)
                if not downs:
                    return False
                key = lvl.key()
                t = int(agent.blstats.time)
                st = getattr(agent, "_lore_vm3_enter", None)
                if st is None or st[0] != key:
                    agent._lore_vm3_enter = [key, t]
                    return False
                if t - st[1] < min_turns:
                    return False
                dis = agent.bfs()
                return any(dis[y, x] != -1 for (y, x) in downs)
            except Exception:
                return False

        try:
            return strat.until(agent, found_the_way_down)
        except Exception:
            return strat

    ExplorationLogic.explore1 = explore1
    ExplorationLogic._lore_vetmove3 = True
    return ["veteran_move3 (AA explore1 .until the way down is found -- leave early)"]
