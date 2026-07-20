"""KIT/AC: wear a pending body-armor upgrade PROMPTLY, so the coat is never carried unworn as burden.

Grounded (2026-07-19 paired A/B): grab_mithril acquires the coat (mithril 4->16) and the wear chain
works (reachers hit AC -8/-10), but aggregate survival DROPS -- the char carries the 150-wt coat UNWORN
because AA's wear_best_stuff runs only during calm item-management, which the Mines rarely allows. So
the coat is dead weight (Burdened -> slower -> dies) for a long window. That is the acquisition
TRANSIENT, not a verdict on the coat: worn mithril helps (AC -8/-10). Jim's reframe: don't abandon a
wanted kit piece for a local dip -- close the window.

Fix: a HIGH-priority preempt that fires AA's own wear_best_stuff the moment a better suit is carried
unworn AND we're not in melee (no hostile within 2). Wearing is ~3 turns (cloak off, suit off, coat
on); gating on safety keeps the char from undressing under attack, and firing promptly shrinks the
unworn window from the-whole-Mines to a few safe turns. Pairs with wear_body_upgrade (wear the
BUC-unknown coat) + no_unknown_cloak (a cursed unidentified cloak can't lock the suit slot).
"""
from autoascend import global_logic as _gl
from autoascend.item import flatten_items

_SUIT_UPGRADES = ("mithril-coat", "crystal plate", "dragon scale mail")


def _pending_upgrade(agent):
    """Carrying an unworn body-armor upgrade better than the worn suit?"""
    try:
        inv = agent.inventory
        worn = getattr(inv.items, "suit", None)
        worn_ac = int(worn.objs[0].ac) if worn is not None else 0
        for it in flatten_items(inv.items):
            if it.equipped or not it.is_armor():
                continue
            nm = (it.objs[0].name or "").lower()
            if any(u in nm for u in _SUIT_UPGRADES) and int(it.objs[0].ac) > worn_ac:
                return True
    except Exception:
        pass
    return False


def _safe_to_dress(agent):
    try:
        return not any(m[0] <= 2 for m in agent.get_visible_monsters())
    except Exception:
        return False


def apply():
    if getattr(_gl.GlobalLogic, "_lore_wearnow", False):
        return ["wear_now (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    def patched_gs(self):
        agent = self.agent
        # AA's own wear routine, gated to fire only when a suit upgrade is pending AND it's safe to
        # undress. Runs as a high-priority preempt so the coat gets worn immediately, not carried.
        wear = agent.inventory.wear_best_stuff().condition(
            lambda: _pending_upgrade(agent) and _safe_to_dress(agent))
        return _orig_gs(self).preempt(agent, [wear])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_wearnow = True
    return ["wear_now (wear a pending upgrade coat promptly + safely)"]
