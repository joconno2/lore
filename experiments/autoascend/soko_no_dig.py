"""Sokoban fix: never DIG boulders in Sokoban -- digging destroys the puzzle AND traps the solver.

Grounded (2026-07-20 instrumented batches): with the coordinate fix (SOKOFIX) AA's Sokoban SIM solves
the model hundreds of times, but the char never completes the REAL board -- it loops 100k-1.16M solver
moves per game and starves / hits the turn cap inside Sokoban, 0 prizes. Root: solve_sokoban_strategy's
push_bolder, when it can't reach a boulder's push cell, APPLIES a pick-axe/mattock to DIG the boulder
into rocks (the char loots mattocks from Mines dwarves). That (a) destroys the puzzle (a dug boulder
can't fill its pit) and (b) returns "success", so AA never reaches its own 'sokomap unsolvable' ->
graceful-abandon path and instead retries forever -> starvation. In real Sokoban you must NEVER dig
boulders.

Fix: block the APPLY command while in Sokoban. The dig's atom_operation aborts, push_bolder fails that
push, and the answer pass completes without solving -> AA raises 'sokomap unsolvable' -> SOKOPATCH
abandons cleanly (the char leaves Sokoban and continues the run) instead of starving in a dig-loop.
If the divergence was itself caused by an earlier dig, preventing digs keeps the board solvable.
Narrow: only intercepts APPLY, only in Sokoban.
"""
from autoascend.agent import Agent
from autoascend.exceptions import AgentPanic
from autoascend.level import Level
import nle.nethack as nh


def apply():
    if getattr(Agent, "_lore_no_dig", False):
        return ["soko_no_dig (already applied)"]
    _orig_step = Agent.step

    def step(self, action, *a, **k):
        try:
            in_soko = self.current_level().dungeon_number == Level.SOKOBAN
        except Exception:
            in_soko = False
        if in_soko and action == nh.actions.Command.APPLY:
            # refuse to dig in Sokoban -> the solver's dig aborts and it abandons cleanly
            raise AgentPanic("soko_no_dig: refusing APPLY (dig) in Sokoban")
        return _orig_step(self, action, *a, **k)

    Agent.step = step
    Agent._lore_no_dig = True
    return ["soko_no_dig (block APPLY/dig in Sokoban)"]
