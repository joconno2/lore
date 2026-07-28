"""POLYMORPH MOVE-PANIC FREEZE FIX (2026-07-24 QA pass). The frozen-turn hang the QA harness peeled off on seeds
2/3 after wear_loop_fix. A screen dump at the frozen turn (fd8) caught the character mid-transform: status line
"Agent the Werejackal", prop.polymorph=True. A prop/panic dump (fd9) nailed the mechanism: the recent panics are
all `AgentPanic('agent position do not match after "move": expected (Y,X), got (Y',X')')` -- in were/polymorph
form the character lands one tile off the commanded target every move. Agent.move() (agent.py:879) raises
AgentPanic on that mismatch; the stock recovery (handle_exception -> ESC ESC -> on_panic -> re-run global
strategy) re-issues the SAME move toward the same monster, which lands off again -> panic -> forever. The game
turn FREEZES until the docker timeout. The bot never advances a turn, so the temporary polymorph never even gets
a chance to wear off. death_log had no hang detection -> silently dropped (survivorship bias). STOCK AutoAscend
freeze; AA has no polymorph-movement handling. The code itself flags this at agent.py:861 ("this situation is
sometimes expected").

THE FIX: when polymorphed, TOLERATE a post-move position mismatch instead of panicking. The move already
happened -- update() has already re-synced self.blstats to the ACTUAL tile -- so swallowing the panic lets fight2
re-evaluate from the real position and pick a fresh action next iteration. Turns advance again; the polymorph
reverts on its own and normal play resumes. Scoped to prop.polymorph so it never masks a genuine navigation
desync in human form. Verify with qa_smoke. [[lore-qa-harness-and-hangs]] [[lore-mandate-rewrite]]
"""
from autoascend.agent import Agent
from autoascend.exceptions import AgentPanic


def apply():
    if getattr(Agent, "_lore_move_poly_tolerant", False):
        return ["move_poly_tolerant (already applied)"]

    _orig_move = Agent.move

    def move(self, y, x=None):
        try:
            return _orig_move(self, y, x)
        except AgentPanic as e:
            msg = str(e)
            if 'do not match after "move"' in msg and getattr(self.character.prop, "polymorph", False):
                # polymorphed movement is unreliable (were-form etc.): the char lands on an adjacent tile.
                # self.blstats is already re-synced to the real position -> accept it, re-plan next iteration,
                # instead of panic-retrying the identical move forever (the frozen-turn hang).
                try:
                    import lore_patches as _lp
                    _lp._bump("move_poly_tolerant")
                except Exception:
                    pass
                return
            raise

    Agent.move = move
    Agent._lore_move_poly_tolerant = True
    return ["move_poly_tolerant (swallow post-move position-mismatch panic while polymorphed -- kills the "
            "were-form move-panic frozen-turn hang)"]
