"""KIT/AC lever: LOOT the mithril-coat off the floor (the wearing is done by AA + wear_body_upgrade).

Grounded (2026-07-19 trace + paired audit): chars reach Sokoban with Excalibur 85% but body armor
~9% -- they arrive in STARTING armor. Trace: the char stands ON a coat ("You see here an elven
mithril-coat") and walks off; monsters then loot it ("The hill orc puts on a dwarvish mithril-coat").
AA's weight-gated pickup (ItemPriority) skips the 150-wt coat, so it never enters inventory.

This lever ONLY force-picks-up a body-armor upgrade under the foot (bypassing the weight gate, beating
the monster to it). WEARING is intentionally left to AA's wear_best_stuff, paired with:
  - wear_body_upgrade  (so wear_best_stuff will wear the BUC-unknown coat), and
  - no_unknown_cloak    (so a cursed unidentified cloak can't lock the suit slot).
Reimplementing the multi-step undress/redress here just thrashed against AA re-wearing the cloak.
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.item import flatten_items

_SUIT_UPGRADES = ("mithril-coat", "crystal plate", "dragon scale mail")


def _is_upgrade_suit(item):
    try:
        if not item.is_armor():
            return False
        nm = (item.objs[0].name or "").lower()
        return any(u in nm for u in _SUIT_UPGRADES)
    except Exception:
        return False


def apply():
    if getattr(_gl.GlobalLogic, "_lore_grabmithril", False):
        return ["grab_mithril (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def grab_mithril(agent):
        inv = agent.inventory
        # already carrying an upgrade coat? nothing to grab (AA wears it).
        try:
            if any(_is_upgrade_suit(it) for it in flatten_items(inv.items)):
                yield False
                return
        except Exception:
            pass
        # Grab it whenever it's under the foot -- beat the looting monster to it. The burden of
        # carrying it unworn is kept SHORT by wear_now (a high-priority prompt+safe wear), so we no
        # longer skip the pickup to avoid burden.
        pickup_target = None
        try:
            for it in (inv.items_below_me or []):
                if _is_upgrade_suit(it):
                    pickup_target = it
                    break
        except Exception:
            pass
        if pickup_target is None:
            yield False
            return
        yield True
        try:
            inv.pickup([pickup_target])          # pickup expects a LIST
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [grab_mithril(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_grabmithril = True
    return ["grab_mithril (force-loot the mithril-coat; wearing via AA+wear_body_upgrade)"]
