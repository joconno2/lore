"""STRENGTH REWRITE #1: ENCHANT-ONLY scroll reading (2026-07-24, Jim's mandate; fight2 rewrite proved NOT the
lever -- see [[lore-combat-attrition-wall]]). AA reads ZERO scrolls (no Command.READ anywhere), so 94% of deaths
carry UNUSED scrolls and the char never enchants its gear (median AC 2 vs veteran -3..-5). That under-gear is the
combat root.

This is the SAFE, correct half of the ID engine, learned from the earlier SHELVED blind-read-ID version (below):
blind-reading unknown scrolls was NET-NEGATIVE (reached-Sokoban 7->2) -- unknowns teleport/aggravate/create-
monster and disrupt more than the ID helps, and the identify payoff was never captured. So this does NOT
blind-read. It reads ONLY a scroll that is UNAMBIGUOUSLY identified as enchant armor / enchant weapon and BUC-
tested uncursed-or-blessed, while the target is worn/wielded -> +1 AC / +1 damage. Pure upside, zero disruption
risk. Skips at +5 (over-enchant vaporises). Only fires when fully safe (no hostile, HP high, not blind, not in a
shop). If AA never accumulates an IDENTIFIED enchant scroll (it price-IDs some), this is inert -- and the next
step is the identify-engine (price-ID the cheap scroll of identify, then USE it to ID the pack), not blind read.
Revertable: a global_strategy preempt + one Agent.read helper.

--- SHELVED 2026-07-21 (kept: the lesson) -- blind read-ID is NET-NEGATIVE on the ceiling. 60-seed A/B: IDs
scrolls hugely (5->21) BUT reached-Sokoban 7->2, depth 5->4 -- reading unknowns teleports/aggravates and
disrupts more than the ID helps, and the identify item-select prompt was dismissed with '\r' default so the
potion-ID payoff (6->5 flat) never landed. The correct engine price-IDs the scroll of identify then USES it;
do NOT blind-read. [[lore-mandate-rewrite]] [[lore-combat-attrition-wall]]
"""
from autoascend import global_logic as _gl
from autoascend import objects as O
from autoascend.strategy import Strategy
from autoascend.glyph import Hunger
from autoascend.item import Item, flatten_items
from autoascend.agent import Agent
import nle.nethack as nh
from nle.nethack import actions as A

_ARM = _WEP = None


def _ench_objs():
    global _ARM, _WEP
    if _ARM is None:
        try:
            _ARM = O.from_name('scroll of enchant armor')
            _WEP = O.from_name('scroll of enchant weapon')
        except Exception:
            _ARM = _WEP = False
    return _ARM, _WEP


def _install_read():
    if getattr(Agent, "_lore_read", False):
        return

    def read(self, item):
        letter = self.inventory.items.get_letter(item)
        with self.atom_operation():
            self.step(A.Command.READ)
            if 'What do you want to read?' in self.message:
                self.type_text(letter)
        return True

    Agent.read = read
    Agent._lore_read = True


def apply(hp_frac=0.6):
    if getattr(_gl.GlobalLogic, "_lore_read_scrolls", False):
        return ["read_scrolls (already applied)"]
    _install_read()
    _orig_gs = _gl.GlobalLogic.global_strategy
    ARM, WEP = _ench_objs()

    def _enchant_target(agent):
        it = agent.inventory.items
        try:
            for s in flatten_items(agent.inventory.items):
                if getattr(s, 'category', None) != nh.SCROLL_CLASS:
                    continue
                if not s.is_unambiguous():
                    continue
                if s.status == Item.CURSED:                 # BUC-safe only
                    continue
                if s.object == ARM and it.suit is not None:
                    if (it.suit.modifier or 0) < 5:
                        return s
                if s.object == WEP and it.main_hand is not None:
                    if (it.main_hand.modifier or 0) < 5:
                        return s
        except Exception:
            pass
        return None

    def _safe(agent):
        try:
            bl = agent.blstats
            if agent.get_visible_monsters():
                return False
            if bl.hitpoints < hp_frac * max(1, bl.max_hitpoints):
                return False
            if int(bl.hunger_state) >= Hunger.HUNGRY:
                return False
            if agent.character.prop.blind:
                return False
            if agent.current_level().shop_interior[bl.y, bl.x]:
                return False
        except Exception:
            return False
        return True

    @Strategy.wrap
    def read_scrolls(agent):
        target = None
        try:
            if not _safe(agent):
                yield False; return
            target = _enchant_target(agent)
            if target is None:
                yield False; return
        except Exception:
            yield False; return
        yield True
        try:
            import lore_patches as _lp
            _lp._bump("read_enchant")
        except Exception:
            pass
        try:
            agent.read(target)
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [read_scrolls(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_read_scrolls = True
    return ["read_scrolls (read IDENTIFIED enchant-armor/weapon when safe; no blind read)"]
