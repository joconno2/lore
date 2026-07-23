"""VETERAN PACE (2026-07-22, Jim: "move faster so you don't starve"). Turn-budget measurement (12 games,
64.5k turns) settles the sink: 35.6% REVISIT (re-walking seen tiles) + 22.7% SEARCH (wall-search) = 59% of
food-burning turns are non-productive; only 28% is new exploration. The char dawdles ~1200 turns/level (veteran
~300) and starves. Bounding explore1 stalls (no done->descend transition, ~9 attempts). So cap the DAWDLE
directly: a hard per-level turn budget.

When the char has spent more than `cap` turns on the current level AND a downstair is bfs-reachable AND we are
not mid-Sokoban, force the descent -- go to the nearest reachable downstair and take it. This chops the long
revisit/search tail where the waste lives, without touching the nested exploration core. It fires RARELY (only
on a level that has overstayed), so it does not ping-pong like the frontier-triggered pace_descent (which fired
25011x). Branch safety: gated off during SOLVE_SOKOBAN, and measured on did_mines/did_sokoban -- the milestone
director still routes to the Mines/Sokoban as targets; this only stops the char rotting on a single level.
Descends via go_to + move('>') with the explore_stairs pet-wait. [[lore-slowness-exploration-coupling]]
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.glyph import G
from autoascend import utils


def apply(cap=450, max_pace_depth=4):
    if getattr(_gl.GlobalLogic, "_lore_descent_timer", False):
        return ["descent_timer (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy
    M = _gl.Milestone

    def _turns_here(agent):
        try:
            key = agent.current_level().key()
            st = getattr(agent, "_lore_lvl_timer", None)
            t = int(agent.blstats.time)
            if st is None or st[0] != key:
                agent._lore_lvl_timer = (key, t)
                return 0
            return t - st[1]
        except Exception:
            return 0

    @Strategy.wrap
    def descent_timer(agent):
        try:
            # branch safety: never force-descend while seeking/solving Sokoban (its entrance is an UPstair,
            # so a forced downstair skips it), and never descend past an untaken UPstair on this level
            # (an untaken upstair = a branch entrance the director still wants).
            if agent.global_logic.milestone in (M.FIND_SOKOBAN, M.SOLVE_SOKOBAN):
                yield False; return
            # confine the pace lever to SHALLOW levels. The DL1 dawdle (~1279 turns) is the starvation
            # sink; but forcing the DL5-9 descent arrives under-leveled and kills the Sokoban-reachers (a
            # CEILING loss -- all 7 lost it). Leave the deep Sokoban approach at careful veteran pace.
            if int(agent.blstats.depth) > max_pace_depth:
                yield False; return
            if _turns_here(agent) < cap:
                yield False; return
            # veteran rule: never out-descend your XP. Under-leveled for this depth -> don't force the
            # descent (staying + fighting what's here levels the char so the deeper level is survivable).
            if int(agent.blstats.experience_level) < int(agent.blstats.depth):
                yield False; return
            # fire at most once per level visit (avoid re-spamming the descend)
            if getattr(agent, "_lore_dt_fired_on", None) == agent.current_level().key():
                yield False; return
            lvl = agent.current_level()
            if lvl.shop_interior[agent.blstats.y, agent.blstats.x]:
                yield False; return
            if len(agent.exploration.get_unexplored_stairs(up=True)) > 0:
                yield False; return
            downs = list(lvl.get_stairs(down=True).keys())
            if not downs:
                yield False; return
            dis = agent.bfs()
            reach = [(dis[y, x], y, x) for (y, x) in downs if dis[y, x] != -1]
            if not reach:
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            import lore_patches as _lp
            _lp._bump("descent_timer_fire")
            agent._lore_dt_fired_on = agent.current_level().key()
        except Exception:
            pass
        try:
            dis = agent.bfs()
            downs = list(agent.current_level().get_stairs(down=True).keys())
            reach = sorted((dis[y, x], y, x) for (y, x) in downs if dis[y, x] != -1)
            _, ty, tx = reach[0]
            agent.go_to(ty, tx)
            if (agent.blstats.y, agent.blstats.x) == (ty, tx):
                tries = 0
                while agent.has_pet and tries < 8:
                    y0, x0 = agent.blstats.y, agent.blstats.x
                    if utils.any_in(agent.glyphs[max(y0 - 1, 0):y0 + 2, max(x0 - 1, 0):x0 + 2], G.PETS):
                        break
                    agent.move('.')
                    tries += 1
                agent.move('>')
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [descent_timer(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_descent_timer = True
    return ["descent_timer (force descent after %d turns on a level)" % cap]
