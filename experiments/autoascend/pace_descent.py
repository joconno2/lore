"""REJECTED 2026-07-22 -- PING-PONGS with AA's parity director. Measured (60 seeds): 25011 fires, dl1_exit
UNCHANGED (1279), combat 24->32, Sokoban 7->1. It descends, then go_to_least_explored_level routes the char
back UP to the low-search_count level and the preempt re-fires. A preempt-on-top can't beat the director; the
parity game is nested/load-bearing. Confirms descent-pacing needs the greenfield descent-loop rewrite, not a
lever. Kept as the record. [[lore-slowness-exploration-coupling]]

DESCENT-PACING -- the real fix for the DL5 wall (2026-07-21). The wall is NOT combat micro (3 surround
levers failed) and NOT gear; it is that the char OVER-EXPLORES: it burns a median 1279 turns on DL1 alone
(veterans ~200) and 50k turns of the batch on DL1, wall-SEARCHING a fully-walked level purely to raise its
own search_count to parity with the other transit levels (AA's go_to_least_explored_level, exploration_logic
:201). Grinding every level to completion is WHY it walks into every monster group -> attrition. A veteran
descends with purpose. (The built-in LORE_FASTEXPLORE knob that tried to fix this is BROKEN -- measured
dl1_exit 1279->18642, depth 5->1, Mines 38->0: it stalls the char on DL1 forever. Do not use it.)

This descends the moment the level's real work is done, skipping the parity wall-search: fire when the
reachable OPEN-ground frontier is exhausted (_lore_has_frontier False -> nothing left to WALK, only walls to
search) AND a single reachable downstair exists. Then walk to it and take it (the explore_stairs descend
pattern, pet-wait included). Actively takes the descend action as an outermost preempt -- where FASTEXPLORE
only stayed in the parity game. (Distinct from descent_pace.py, which only advances the DL1 milestone early.)

BRANCH SAFETY (must not skip Mines/Sokoban): fire only when there is exactly ONE downstair on the level (a
Mines-branch level has TWO -> let the director choose) and NO untaken upstair (an untaken upstair is a branch
entrance like Sokoban -> don't descend past it), and never during SOLVE_SOKOBAN. On such single-exit levels
descending is unambiguously toward the goal; the director still owns branch entry. Measured on did_mines /
did_sokoban to confirm branches survive. Local counter: descent_pace_fire. [[lore-slowness-exploration-coupling]]
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.glyph import G
from autoascend import utils


def apply():
    if getattr(_gl.GlobalLogic, "_lore_pace_descent", False):
        return ["pace_descent (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy
    M = _gl.Milestone

    @Strategy.wrap
    def pace_descent(agent):
        try:
            gl = agent.global_logic
            if gl.milestone == M.SOLVE_SOKOBAN:
                yield False; return
            expl = agent.exploration
            if expl._lore_has_frontier():          # real open ground left to walk -> keep exploring
                yield False; return
            if len(expl.get_unexplored_stairs(up=True)) > 0:   # an untaken upstair = a branch entrance (Sokoban)
                yield False; return
            lvl = agent.current_level()
            downs = list(lvl.get_stairs(down=True).keys())
            if len(downs) != 1:                    # branch level (2 downstairs) -> let the director choose
                yield False; return
            dis = agent.bfs()
            ty, tx = downs[0]
            if dis[ty, tx] == -1:                  # downstair not reachable -> genuine wall-search case, skip
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            import lore_patches as _lp
            _lp._bump("descent_pace_fire")
        except Exception:
            pass
        try:
            lvl = agent.current_level()
            ty, tx = list(lvl.get_stairs(down=True).keys())[0]
            agent.exploration.go_to_strategy(ty, tx).run()
            if (agent.blstats.y, agent.blstats.x) == (ty, tx):
                # bring the pet along if one is adjacent (mirror explore_stairs)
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
        return _orig_gs(self).preempt(self.agent, [pace_descent(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_pace_descent = True
    return ["pace_descent (descend once open-ground explored; skip the parity wall-search)"]
