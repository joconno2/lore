"""KIT/AC lever: never wear a BUC-unknown cloak -- it can be cursed and TRAP the suit slot.

Grounded (2026-07-19 wear-chain trace): the char loots a mithril-coat, and wear_best_stuff correctly
picks it as the best suit -- but never wears it. Cause: the char wears a `cursed +0 dwarvish cloak`,
and NetHack forbids changing body armor while a cursed cloak covers it. So a worthless AC-1 cursed
cloak permanently blocks the AC-6 mithril-coat. AA wore that cloak while its BUC was unknown; it only
learned it was cursed when it tried to take it off for the swap -- too late.

Fix (expert principle): don't wear a cloak whose BUC is UNKNOWN. Cloaks give little early AC/MC and
the downside (a cursed one locking your suit) is severe. Patch get_best_armorset to drop the cloak
slot pick when that cloak's status is UNKNOWN, so the suit slot stays free for the mithril-coat.
Blessed/uncursed cloaks are still worn normally. Standalone, collision-safe.
"""
from autoascend.item import inventory as _inv
from autoascend import objects as O
from autoascend.item.item import Item

Inv = _inv.Inventory


def apply():
    if getattr(Inv, "_lore_nounkcloak", False):
        return ["no_unknown_cloak (already applied)"]
    _orig = Inv.get_best_armorset

    def _pending_suit_upgrade(self):
        """True if we carry an unworn body-armor upgrade better than the worn suit -- i.e. a suit
        swap is pending, so a cloak going on now would trap it. Once the coat is worn, cloaks are
        fine (they go on top), so we only guard during the pending window."""
        try:
            from autoascend.item import flatten_items as _fi
            worn = getattr(self.items, "suit", None)
            worn_ac = int(worn.objs[0].ac) if worn is not None else 0
            ups = ("mithril-coat", "crystal plate", "dragon scale mail")
            for it in _fi(self.items):
                if it.equipped or not it.is_armor():
                    continue
                nm = (it.objs[0].name or "").lower()
                if any(u in nm for u in ups) and int(it.objs[0].ac) > worn_ac:
                    return True
        except Exception:
            pass
        return False

    def patched(self, items=None, *, return_ac=False, allow_unknown_status=False):
        best_items, best_ac = _orig(self, items, return_ac=True, allow_unknown_status=allow_unknown_status)
        try:
            c = best_items[O.ARM_CLOAK]
            # Only refuse an unidentified cloak while a suit upgrade is pending (else a cursed one
            # would lock the mithril out). Otherwise wear cloaks normally -- no AC/MC loss.
            if (c is not None and getattr(c, "status", None) == Item.UNKNOWN and not c.equipped
                    and _pending_suit_upgrade(self)):
                best_items[O.ARM_CLOAK] = None
                best_ac[O.ARM_CLOAK] = None
        except Exception:
            pass
        if return_ac:
            return best_items, best_ac
        return best_items

    Inv.get_best_armorset = patched
    Inv._lore_nounkcloak = True
    return ["no_unknown_cloak (skip BUC-unknown cloaks so a cursed one can't trap the suit)"]
