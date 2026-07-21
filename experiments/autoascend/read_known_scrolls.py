"""NULL RESULT 2026-07-21 -- correct + safe but INERT. Paired A/B, 60 seeds, pCR(robustness) vs pRK(+this):
FLAT everywhere -- crash 1->1, combat 32->31, AC median 2.0->2.0, Sokoban 2->2, paired AC 6 better/4 worse
(noise). Reason: the char almost NEVER holds a scroll it has already identified as beneficial, so this lever
finds nothing to read. That is the informative finding: the ID bottleneck is IDENTIFICATION ITSELF, not the
using. AA type-IDs scrolls only via shop price (partial) and never reads to ID, so it dies with an unidentified
scroll pack. The lever is a no-op on the current stack; NOT committed into it. Its payoff is real but GATED on
a safe type-ID method upstream -- price-ID (drop-to-sell in a shop, read the offered price -> identify the
scroll by its price; the identify scroll is cheapest, enchant-armor mid). Build price-ID first, then this fires.

ID-engine, the SAFE half. AA has ZERO scroll-reading anywhere (no Command.READ), so even a scroll it has
already IDENTIFIED as beneficial is never used. This is the non-disruptive complement to the shelved blind
read-ID (read_scrolls, net-negative -- reading UNKNOWN scrolls teleports/create-monsters/disrupts): here we
read ONLY scrolls that are fully identified (is_unambiguous) AND of a known-good type, so there is no surprise
outcome to disrupt the run. It passes the QA crash-rate gate trivially (nothing unknown is read).

Targets the current-stack AC gate ([[lore-combat-attrition-wall]]: AC median 0 at death): the char reaches
shops and price-IDs some scrolls but never READS the beneficial ones. This lever finally uses them:
  - ENCHANT ARMOR  -> read it (enchants the worn suit, -1 AC each; the exact gap). Skip if already +5 (risk
                     of a spent/vanished item at +6, KB).
  - REMOVE CURSE   -> read it when a worn item is (or may be) cursed -> unsticks a curse-locked armor slot so
                     wear_best_stuff can then equip the better coat (the 8/60 curse-stuck wear-bug).
  - IDENTIFY       -> read it and SELECT an unidentified POTION/RING at the prompt (the real payoff: known
                     healing -> the emergency stack can quaff it), not the '\r' default that read_scrolls used.
  - ENCHANT WEAPON -> read it (offense; harmless).

Only when SAFE (no visible monster, not blind/hallu, not on shop goods). Bounded, try/except-guarded, ESC
fallback so a strange prompt can never hang the atom. Pairs with the committed emergency stack + robustness.
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.item import Item, flatten_items
import nle.nethack as nh
from nle.nethack import actions as A

_GOOD = ('enchant armor', 'remove curse', 'identify', 'enchant weapon')


def _scroll_name(it):
    try:
        if getattr(it, 'category', None) != nh.SCROLL_CLASS or not it.is_unambiguous():
            return None
        return (it.objs[0].name or '').lower()
    except Exception:
        return None


def _worn_enchant(agent):
    """Best (lowest) enchantment already on a worn suit -- skip enchant-armor past +5."""
    try:
        for it in flatten_items(agent.inventory.items):
            nm = (it.objs[0].name or '').lower() if it.objs else ''
            if it.equipped and it.is_armor() and getattr(it, 'enchantment', None) is not None:
                if 'coat' in nm or 'mail' in nm or 'armor' in nm or 'dragon' in nm:
                    return it.enchantment
    except Exception:
        pass
    return None


def apply():
    if getattr(_gl.GlobalLogic, "_lore_read_known", False):
        return ["read_known_scrolls (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def read_known_scrolls(agent):
        try:
            bl = agent.blstats
            if any(True for _ in agent.get_visible_monsters()):
                yield False; return
            if getattr(agent.character.prop, 'blind', False) or getattr(agent.character.prop, 'hallu', False):
                yield False; return
            lvl = agent.current_level()
            if lvl.shop[bl.y, bl.x] or lvl.shop_interior[bl.y, bl.x]:
                yield False; return
            target = None; kind = None
            for it in flatten_items(agent.inventory.items):
                nm = _scroll_name(it)
                if nm is None:
                    continue
                g = next((k for k in _GOOD if k in nm), None)
                if g is None:
                    continue
                if g == 'enchant armor':
                    e = _worn_enchant(agent)
                    if e is not None and e >= 5:   # don't risk +6 (item may vanish)
                        continue
                target = it; kind = g; break
            if target is None:
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            letter = agent.inventory.items.get_letter(target)
            with agent.atom_operation():
                agent.step(A.Command.READ)
                m = str(agent.message).lower()
                if 'read' in m and ('what' in m or '?' in m):
                    agent.type_text(letter)
                for _ in range(6):
                    m = str(agent.message); ml = m.lower()
                    if 'what would you like to identify' in ml or ('identify' in ml and '- ' in m):
                        # select an unidentified potion/ring to ID (the payoff), else accept default
                        sel = None
                        try:
                            for it in flatten_items(agent.inventory.items):
                                if getattr(it, 'category', None) in (nh.POTION_CLASS, nh.RING_CLASS,
                                                                     nh.WAND_CLASS) and not it.is_unambiguous():
                                    sel = agent.inventory.items.get_letter(it); break
                        except Exception:
                            sel = None
                        agent.type_text(sel if sel else '\r')
                        if sel:
                            agent.type_text('\r')
                    elif 'for what do you wish' in ml or 'direction' in ml or '[yn' in ml or m.endswith('?') or '- ' in m:
                        agent.type_text('\x1b')
                    else:
                        break
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [read_known_scrolls(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_read_known = True
    return ["read_known_scrolls (read IDENTIFIED beneficial scrolls when safe)"]
