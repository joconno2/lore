"""LORE standalone lever: don't eat a corpse while a hostile monster is adjacent AND HP is low.

Grounded (probe_combat, seed 7): a real chunk of the fed char's combat deaths are HP-bleed
while EATING -- "You resume your meal. ... The hill orc hits! The hill orc hits!" -- HP
73->14 over ~8 turns while the char keeps eating a corpse as a second monster beats it down.
A veteran never eats while being hit AT LOW HP.

BUT (2026-07-20, counters from the guarded swarm batch): a BLANKET block over-fired -- safe_eat_block
25349x and 16/60 games STARVED. In the monster-dense Mines a hostile is almost always adjacent, so the
char kills a gnome (eatable -- gnomes are NOT cannibalism for a dwarf, KB Cannibalism), can never eat it
"safely", and the corpse ROTS past the 50-turn window (agent.py:1313) -> starves amid its own kills. The
starvers PRAYED 3-36x papering over it. This is the food-economy bug: fix the EATING, not prayer
([[lore-starvation-is-a-bug]]).

Fix: only block eating-with-hostile-adjacent when HP < hp_frac*max. At healthy HP a bite or two is
survivable and staying fed matters far more; swarm_chokepoint now handles the actual swarm danger. Patch
Agent.eat_corpses_from_ground to yield False only in the low-HP+adjacent case. Standalone, collision-safe.
"""
from autoascend.agent import Agent
from autoascend.strategy import Strategy


def apply(hp_frac=0.5):
    if getattr(Agent, "_lore_safeeat", False):
        return ["safe_eat (already applied)"]
    _orig = Agent.eat_corpses_from_ground

    def _hostile_adjacent(self):
        bl = self.blstats
        for m in self.get_visible_monsters():
            try:
                _, my, mx, mon, _ = m
                if max(abs(my - bl.y), abs(mx - bl.x)) <= 1:
                    return True
            except Exception:
                continue
        return False

    def _low_hp(self):
        try:
            return self.blstats.hitpoints < hp_frac * max(1, self.blstats.max_hitpoints)
        except Exception:
            return False

    def eat_corpses_from_ground(self, only_below_me=True):
        try:
            if _low_hp(self) and _hostile_adjacent(self):
                try:
                    import lore_patches as _lp
                    _lp._bump("safe_eat_block")
                except Exception:
                    pass
                def gen():
                    yield False
                return Strategy(gen)
        except Exception:
            pass
        return _orig(self, only_below_me=only_below_me)

    Agent.eat_corpses_from_ground = eat_corpses_from_ground
    Agent._lore_safeeat = True
    return ["safe_eat (no eating with a hostile adjacent)"]
