"""SAFE ARMOR SWAP (2026-07-24). The confirmed under-gear root: chars die with a BETTER body coat UNWORN,
wearing worse -- AC median 0 at death (memory lore-combat-attrition-wall). Mechanism: a full suit swap is 3
SEPARATE atomic ops (take off cloak -> take off suit -> wear new suit), each a multi-turn dressing maneuver,
and AA re-evaluates its whole strategy between them. In the Mines a monster is almost always within fight2's
range (dist 7), so combat preempts BETWEEN the pieces -- the char ends up cloakless/half-swapped (WORSE AC)
and gets pulled into a fight it now takes at lower AC, and the swap never completes. wear_best_stuff sits low
in the chain so it rarely gets an uninterrupted window.

Fix (same shape as food_planner/corridor_fight -- grab the safe window with priority): a preempt that, when NO
hostile is visible AND a strictly-better armorset is available for some slot, runs wear_best_stuff to completion
right then. "No hostile visible" is the real safety bar -- the multi-turn dressing can't be interrupted by a
combat preempt if there's nothing to fight, so the 3-piece sequence lands. Firing it with PRIORITY in that
window (above exploration) means the swap happens the instant the coast is clear, before the char wanders into
the next monster. corridor_fight (committed 9a024cb) now produces more such cleared moments, so this should
convert them into AC. Self-limiting: yields False the moment a monster is visible or nothing better is
available. [[lore-kit-gated-by-survival]] [[lore-combat-attrition-wall]]
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend import objects as O
from autoascend.item import Item

_SLOTS = [(O.ARM_SHIELD, 'off_hand'), (O.ARM_HELM, 'helm'), (O.ARM_GLOVES, 'gloves'),
          (O.ARM_BOOTS, 'boots'), (O.ARM_SHIRT, 'shirt'), (O.ARM_SUIT, 'suit'), (O.ARM_CLOAK, 'cloak')]


def _hostile_visible(agent):
    try:
        return len(agent.get_visible_monsters()) > 0
    except Exception:
        return True   # unknown -> assume not safe


def _swap_pending(agent):
    # Return True only if wear_best_stuff would ACTUALLY act -- i.e. mirror its per-slot guards. If we fire the
    # preempt but wear_best_stuff no-ops (a guard blocks the swap), no game turn passes and AA's "turn
    # inactivity" watchdog crashes the run. So replicate the exact additional_cond checks (inventory.py:1172-1183).
    try:
        inv = agent.inventory
        it = inv.items
        best = inv.get_best_armorset()
        for slot, name in _SLOTS:
            worn = getattr(it, name, None)
            want = best[slot]
            if want == worn:
                continue
            if worn is not None and worn.status == Item.CURSED:   # can't remove a cursed piece
                continue
            if want is None:                                      # nothing better to put on this slot
                continue
            cond = True
            if slot == O.ARM_SHIELD:
                cond = it.main_hand is None or not it.main_hand.objs[0].bi
            elif slot == O.ARM_GLOVES:
                cond = it.main_hand is None or it.main_hand.status != Item.CURSED
            elif slot == O.ARM_SHIRT:
                cond = (it.cloak is None or it.cloak.status != Item.CURSED) and \
                       (it.suit is None or it.suit.status != Item.CURSED)
            elif slot == O.ARM_SUIT:
                cond = it.cloak is None or it.cloak.status != Item.CURSED
            if cond:
                return True
        return False
    except Exception:
        return False


def apply():
    if getattr(_gl.GlobalLogic, "_lore_wear_safe", False):
        return ["wear_safe (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def wear_safe(agent):
        try:
            if agent.character.prop.polymorph:
                yield False; return
            if _hostile_visible(agent):
                yield False; return
            # backstop against AA's "turn inactivity" watchdog: if _swap_pending is imperfect and wear_best_stuff
            # no-ops, firing every tick would loop with no turn advancing -> crash. Fire at most once per game
            # turn; if the turn hasn't advanced since our last fire, yield to let a turn-passing strategy run.
            t = int(agent.blstats.time)
            if getattr(agent, "_lore_ws_last_turn", None) == t:
                yield False; return
            if not _swap_pending(agent):
                yield False; return
        except Exception:
            yield False; return
        try:
            agent._lore_ws_last_turn = int(agent.blstats.time)
        except Exception:
            pass
        yield True
        try:
            import lore_patches as _lp
            _lp._bump("wear_safe_fire")
        except Exception:
            pass
        try:
            agent.inventory.wear_best_stuff().run()   # complete the swap in the cleared window
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [wear_safe(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_wear_safe = True
    return ["wear_safe (complete a better-armor swap when no hostile is visible)"]
