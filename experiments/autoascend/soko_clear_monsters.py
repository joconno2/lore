"""Sokoban clear fix: kill the reachable monsters BEFORE/while solving, so the puzzle can complete.

Grounded (2026-07-20 full step-log of a Sokoban run + nethackwiki KB): the char solves the early
Sokoban levels but fails the FINAL level (SOKOBAN:1), the treasure-zoo/prize floor. Step log: it fills
10 of 16 holes then the last 6 answer-pushes are silently SKIPPED (no "in vain"/"monster behind") --
a wandering zoo monster momentarily blocks a push cell, solve_sokoban_strategy skips that push but
advances its internal model, the real board desyncs, and every remaining push's guard fails -> 6 holes
never filled -> TRAPS never 0 -> reward never fires -> the prize (bag/amulet-of-reflection, behind the
holes in 1 of 3 zoo doors) is never reached. KB (Sokoban#Strategy): monsters "block the movement path
of boulders or even risk breaking them"; clear them. Avoid coaligned unicorns (killing = luck penalty).

Fix: a high-priority preempt -- while in Sokoban, if a reachable hostile monster is visible, go kill it
(AA's own combat once adjacent). Clearing the wandered zoo monsters keeps the real board matching the
template so the deterministic answer executes fully and the level actually completes.
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.level import Level


def _in_sokoban(agent):
    try:
        return agent.current_level().dungeon_number == Level.SOKOBAN
    except Exception:
        return False


def apply():
    if getattr(_gl.GlobalLogic, "_lore_soko_clear", False):
        return ["soko_clear_monsters (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def clear_monsters(agent):
        if not _in_sokoban(agent):
            yield False
            return
        try:
            hp, mhp = agent.blstats.hitpoints, max(1, agent.blstats.max_hitpoints)
        except Exception:
            hp, mhp = 1, 1
        if hp < 0.4 * mhp:            # don't wade into the zoo at crit HP
            yield False
            return
        prey = None
        try:
            for dist, my, mx, pm, glyph in agent.get_visible_monsters():
                if dist <= 0 or dist > 25:
                    continue
                nm = (getattr(pm, "mname", "") or "").lower()
                # never provoke a (possibly coaligned) unicorn -- luck penalty; leave floating eyes
                if "unicorn" in nm or "floating eye" in nm:
                    continue
                if prey is None or dist < prey[0]:
                    prey = (dist, my, mx)
        except Exception:
            prey = None
        if prey is None:
            yield False
            return
        yield True
        try:
            _, my, mx = prey
            if abs(my - agent.blstats.y) <= 1 and abs(mx - agent.blstats.x) <= 1:
                agent.melee_attack(my, mx)
            else:
                agent.go_to(my, mx, stop_one_before=True)
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [clear_monsters(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_soko_clear = True
    return ["soko_clear_monsters (clear reachable hostiles in Sokoban)"]
