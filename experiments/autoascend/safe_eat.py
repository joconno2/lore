"""LORE standalone lever: don't eat a corpse while a hostile monster is adjacent.

Grounded (probe_combat, seed 7): a real chunk of the fed char's combat deaths are HP-bleed
while EATING -- "You resume your meal. ... The hill orc hits! The hill orc hits!" -- HP
73->14 over ~8 turns while the char keeps eating a corpse as a second monster beats it down.
apply_eat_fresh (the starvation fix) adds a top-priority "eat whenever not Satiated + a
reachable corpse" preempt, but it does NOT check for adjacent hostiles -- so the char eats
through an attack instead of fighting/fleeing. A veteran never eats while being hit.

Fix: patch Agent.eat_corpses_from_ground to yield False when a non-peaceful monster is
adjacent -> the eat preempt becomes a no-op mid-fight, so AA's fight/flee logic runs
instead; it eats once the fight is over. Standalone (collision-safe). Import and call apply().
"""
from autoascend.agent import Agent
from autoascend.strategy import Strategy


def apply():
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

    def eat_corpses_from_ground(self, only_below_me=True):
        try:
            if _hostile_adjacent(self):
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
