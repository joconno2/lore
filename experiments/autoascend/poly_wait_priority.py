"""POLYMORPH THRASH FREEZE FIX (2026-07-24 QA pass). THE frozen-turn hang the QA harness peeled off on seeds 2/3.
Full diagnosis chain: screen dump -> "Agent the Werejackal", prop.polymorph=True (lycanthropy/polymorph put the
char in were-form). Action trace -> a clean, panic-FREE `ENHANCE, SPACE, SPACE` cycle at a frozen game-turn (npanic
constant). Strategy-entry counting -> eat_corpses_from_ground entered 53x while frozen. The mechanism: in the
global preempt chain (global_logic.py:657) fight2 (line 685) and eat_corpses (676/677) both outrank
wait_out_unexpected_state_strategy (671). While polymorphed with a monster visible + corpses on the floor, fight2
preempts (runs parse_enhance_view -> ENHANCE/SPACE, can't complete the fight in were-form), yields, eat_corpses
resumes, the monster is still visible so fight2 re-preempts -- fight2 <-> eat ping-pong forever, NEITHER advancing
the game-turn. The turn FREEZES until the docker timeout. death_log had no hang detection -> silently dropped
(survivorship bias). STOCK AutoAscend freeze; AA has no polymorph arbitration.

wait_out_unexpected_state_strategy ALREADY does the correct thing -- `while prop.polymorph: yield True;
direction('.')` waits in place until the were-form reverts -- but it can never run because fight2/eat outrank it
and starve it out.

THE FIX: make fight2 and eat_corpses_from_ground DECLINE (.condition -> yield False) while polymorphed. With the
two high-priority thrashers standing down, the already-present wait_out (lower priority) finally runs and rides
out the polymorph, advancing turns until it reverts and normal play resumes. emergency_strategy and engulfed_fight
stay ABOVE wait_out, so a real HP emergency still preempts the wait. Targeted to prop.polymorph so nothing changes
in normal (human-form) play. Verify with qa_smoke. [[lore-qa-harness-and-hangs]] [[lore-mandate-rewrite]]
"""
from autoascend.agent import Agent


def apply():
    if getattr(Agent, "_lore_poly_wait_priority", False):
        return ["poly_wait_priority (already applied)"]

    _orig_fight2 = Agent.fight2
    _orig_eat = Agent.eat_corpses_from_ground

    def fight2(self):
        return _orig_fight2(self).condition(lambda: not self.character.prop.polymorph)

    def eat_corpses_from_ground(self, only_below_me=True):
        return _orig_eat(self, only_below_me).condition(lambda: not self.character.prop.polymorph)

    Agent.fight2 = fight2
    Agent.eat_corpses_from_ground = eat_corpses_from_ground
    Agent._lore_poly_wait_priority = True
    return ["poly_wait_priority (fight2 + eat_corpses decline while polymorphed -> wait_out_unexpected_state rides "
            "out the were-form; kills the fight/eat frozen-turn thrash)"]
