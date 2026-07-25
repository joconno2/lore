"""FOOD PLANNING (2026-07-24, Jim: track food/rotting, eat before rot, balanced). Death forensics found the
actual starvation bug: chars die of starvation WITH PERMAFOOD IN THE PACK (a candy bar, food rations) --
base 2/7 starvers, and my corpse-seeker made it 8/12. AA's eat_from_inventory DOES eat permafood, but only
`.every(5)` and LOW in the strategy chain (global_logic:679), so a HUNGRY char explores/fights (higher
priority) instead, marches HUNGRY->WEAK->FAINTING, and faints with food uneaten. Corpse-seeking was the wrong
fix (it made starvation worse -- trekking to corpses burns more than it gains, and it still didn't eat the
permafood).

The fix is priority, not supply: when the char is WEAK (the KB "weak with hunger" emergency threshold), eat
permafood IMMEDIATELY via a high-priority preempt -- before it can explore/fight into a faint. Only fires when
WEAK+ AND edible permafood is actually in the pack (else the emergency stack prays). Corpse freshness/rot is
already handled by AA's under-foot eat_corpses_from_ground (50-turn window) which runs at NOT_HUNGRY+, so fresh
kills still get eaten on the spot; this planner is purely the "don't faint with food in your pack" backstop.
Balanced: doesn't touch permafood until WEAK (conserves it / prayer per KB). [[lore-starvation-is-a-bug]]
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.glyph import Hunger
from autoascend.item import flatten_items
import nle.nethack as nh


def _has_permafood(agent):
    try:
        for it in flatten_items(agent.inventory.items):
            if getattr(it, 'category', None) == nh.FOOD_CLASS and not it.is_corpse():
                nm = (it.objs[0].name or '') if it.objs else ''
                if nm != 'sprig of wolfsbane':
                    return True
    except Exception:
        pass
    return False


def apply():
    if getattr(_gl.GlobalLogic, "_lore_foodplan", False):
        return ["food_planner (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def food_planner(agent):
        try:
            if int(agent.blstats.hunger_state) < Hunger.WEAK:
                yield False; return
            if not _has_permafood(agent):
                yield False; return   # no permafood -> let the emergency stack pray for food
        except Exception:
            yield False; return
        yield True
        try:
            import lore_patches as _lp
            _lp._bump("food_plan_fire")
        except Exception:
            pass
        try:
            agent.eat_from_inventory().run()   # eat the permafood we are carrying, NOW, before fainting
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [food_planner(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_foodplan = True
    return ["food_planner (eat permafood immediately when WEAK -- don't faint with food in pack)"]
