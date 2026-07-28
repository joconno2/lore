"""FROZEN WEAR-LOOP FIX (2026-07-24 QA pass). THE #1 hang in the committed stack. QA + call-stack captures on the
frozen games (freeze_diag) pinned it: gather_items() ends in `.repeat()` (inventory.py:836) which re-runs its
chain -- including wear_best_stuff -- as long as any sub-strategy yields True ("I have work to do"). wear() at
inventory.py:162-164 ACCEPTS 'Your foot is trapped!' as a successful wear and returns True, but a bear-trapped
foot means the boots never actually equip. So get_best_armorset keeps recommending the same boots, wear_best_stuff
keeps yielding True, the .repeat() spins forever, the WEAR command never advances the game-turn (the dressing
maneuver is interrupted by the trap), and the turn FREEZES until the docker timeout. Same non-convergence for
welded rings blocking gloves, levitation blocking boots, etc. death_log had no hang detection so these games were
silently dropped (survivorship bias). This is the frozen-turn/combat-freeze class (~13% direct, part of the ~40%
hang/loop total).

FIRST ATTEMPT bounded wear_best_stuff's INNER while-loop -- that did NOT work, because the loop is the OUTER
.repeat() combinator re-invoking a FRESH wear_best_stuff generator each pass; an inner cap can't stop that.

THE FIX (convergence guard at the source): count how many times wear_best_stuff is invoked at the SAME game-turn.
If the turn isn't advancing (>=3 invocations, no time change), we are spinning on a wear that can't stick -- stop
recommending and yield False so the .repeat() sees no work and the agent moves on. General: catches every
non-convergent wear pathology, not just bear traps. Verify with qa_smoke. [[lore-qa-harness-and-hangs]]
"""
from autoascend.item.inventory import Inventory
from autoascend.item.item import Item
from autoascend import objects as O
from autoascend import utils
from autoascend.strategy import Strategy


def apply(same_turn_cap=3, max_iters=14):
    if getattr(Inventory, "_lore_wearloopfix", False):
        return ["wear_loop_fix (already applied)"]

    @utils.debug_log('inventory.wear_best_stuff')
    @Strategy.wrap
    def wear_best_stuff(self):
        # CONVERGENCE GUARD: if this strategy keeps getting invoked at the SAME game-turn, the outer
        # gather_items().repeat() is spinning on a wear that never sticks (foot trapped / ring welded /
        # levitating). Bail out (yield False) so the turn can advance instead of freezing forever.
        try:
            t = int(self.agent.blstats.time)
        except Exception:
            t = None
        if t is not None:
            if t == getattr(self, "_wbs_turn", None):
                self._wbs_count = getattr(self, "_wbs_count", 0) + 1
            else:
                self._wbs_turn = t
                self._wbs_count = 0
            if self._wbs_count >= same_turn_cap:
                try:
                    import lore_patches as _lp
                    _lp._bump("wear_loop_capped")
                except Exception:
                    pass
                yield False
                return

        yielded = False
        iters = 0
        while iters < max_iters:                 # inner cap too (belt + suspenders; the guard above is the real fix)
            iters += 1
            best_armorset = self.get_best_armorset()
            for slot, name in [(O.ARM_SHIELD, 'off_hand'), (O.ARM_HELM, 'helm'), (O.ARM_GLOVES, 'gloves'),
                               (O.ARM_BOOTS, 'boots'), (O.ARM_SHIRT, 'shirt'), (O.ARM_SUIT, 'suit'),
                               (O.ARM_CLOAK, 'cloak')]:
                if best_armorset[slot] == getattr(self.items, name) or \
                        (getattr(self.items, name) is not None and getattr(self.items, name).status == Item.CURSED):
                    continue
                additional_cond = True
                if slot == O.ARM_SHIELD:
                    additional_cond &= self.items.main_hand is None or not self.items.main_hand.objs[0].bi
                if slot == O.ARM_GLOVES:
                    additional_cond &= self.items.main_hand is None or self.items.main_hand.status != Item.CURSED
                if slot == O.ARM_SHIRT or slot == O.ARM_SUIT:
                    additional_cond &= self.items.cloak is None or self.items.cloak.status != Item.CURSED
                if slot == O.ARM_SHIRT:
                    additional_cond &= self.items.suit is None or self.items.suit.status != Item.CURSED

                if additional_cond:
                    if not yielded:
                        yielded = True
                        yield True
                    if (slot == O.ARM_SHIRT or slot == O.ARM_SUIT) and self.items.cloak is not None:
                        self.takeoff(self.items.cloak)
                        break
                    if slot == O.ARM_SHIRT and self.items.suit is not None:
                        self.takeoff(self.items.suit)
                        break
                    if getattr(self.items, name) is not None:
                        self.takeoff(getattr(self.items, name))
                        break
                    assert best_armorset[slot] is not None
                    self.wear(best_armorset[slot])
                    break
            else:
                break
        else:
            try:
                import lore_patches as _lp
                _lp._bump("wear_loop_capped")
            except Exception:
                pass

        if not yielded:
            yield False

    Inventory.wear_best_stuff = wear_best_stuff
    Inventory._lore_wearloopfix = True
    return ["wear_loop_fix (same-turn convergence guard on wear_best_stuff, cap=%d -- kills the #1 frozen-wear hang)"
            % same_turn_cap]
