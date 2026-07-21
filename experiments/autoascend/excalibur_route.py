"""Strength fix: ROUTE to a known fountain to dip for Excalibur, instead of only dipping on the
current level.

Grounded ([[lore-combat-attrition-wall]]): the #1 strength gap behind the combat wall is EXCALIBUR --
only ~25-30% of games get it (a veteran Val-Law is ~100%). AA's dip_for_excalibur (global_logic.py:400)
ONLY dips when a fountain is on the CURRENT level and never routes back to one; funnel (excal_probe, n=60):
25/48 ever have fountain+longsword simultaneously at XL5+. Cause: the char reaches XL5+ with its starting
long sword but has already left the fountain-bearing DoD levels (Mines-first), so it never dips. Lowering
the XL gate did nothing -- fountain ACCESS is the constraint, not the gate. Excalibur (d8+d10, +dmg, always
hits, searches, half physical vs some) is a huge mid-game power spike; getting it reliably is the biggest
single survivability lever ungated by the walls (a stronger char survives the combat wall that kills the
median char at DL5).

Fix: a preempt that, when eligible (Lawful, XL>=5, carrying an un-enchanted long sword, HP ok, no adjacent
hostile) and NO fountain is reachable on the current level, finds a bfs-achievable level that has a known
fountain and routes there via AA's own go_to_level_strategy, then dips (the existing dip logic fires once
on the fountain level). Cross-level routing is the exact thing dip_for_excalibur lacked. Uses AA's own
navigation (race-safe). Bounded: only fires while still holding the un-enchanted sword (stops once Excalibur
is made or the sword is gone).
"""
from autoascend import global_logic as _gl
from autoascend import objects as O
from autoascend import utils as _u
from autoascend.character import Character
from autoascend.glyph import G, Hunger
from autoascend.item import flatten_items
from autoascend.strategy import Strategy


def apply(hp_frac=0.6):
    if getattr(_gl.GlobalLogic, "_lore_excal_route", False):
        return ["excalibur_route (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy
    _LONG_SWORD = O.from_name('long sword')

    def _uncharmed_long_sword(agent):
        cand = None
        for item in flatten_items(agent.inventory.items):
            if item.is_unambiguous() and item.object == _LONG_SWORD:
                if item.dmg_bonus is not None:   # already Excalibur (enchanted long sword)
                    return None
                cand = item
        return cand

    @Strategy.wrap
    def excalibur_route(agent):
        try:
            bl = agent.blstats
            if agent.character.alignment != Character.LAWFUL or bl.experience_level < 5:
                yield False; return
            if bl.hitpoints < hp_frac * max(1, bl.max_hitpoints) or bl.hunger_state >= Hunger.HUNGRY:
                yield False; return
            for _, my, mx, *_ in agent.get_visible_monsters():
                if max(abs(my - bl.y), abs(mx - bl.x)) <= 1:
                    yield False; return
            if _uncharmed_long_sword(agent) is None:
                yield False; return
            dis = agent.bfs()
            if (_u.isin(agent.current_level().objects, G.FOUNTAIN) & (dis != -1)).any():
                yield False; return   # fountain here -> the normal dip_for_excalibur handles it
            # find a reachable known-fountain level
            target = None
            for key in agent.exploration.get_achievable_levels():
                lvl = agent.levels.get(key)
                if lvl is not None and _u.isin(lvl.objects, G.FOUNTAIN).any():
                    target = key; break
            if target is None:
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            agent.exploration.go_to_level_strategy(
                target[0], target[1],
                agent.exploration.go_to_strategy,
                agent.exploration.explore1(None),
            ).run()
            agent.global_logic.dip_for_excalibur().run()
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [excalibur_route(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_excal_route = True
    return ["excalibur_route (route to a fountain to dip Excalibur)"]
