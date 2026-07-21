"""SHELVED 2026-07-21 -- right fix, blocked on robustness. Smoke: reads+IDs scrolls (FOUND the scroll of
identify, the ID engine) but CRASHES ~30% -- reading a scroll of PUNISHMENT chains an iron ball AA can't
move with (assert crash), and a scroll of TELEPORT relocates the char into a cyclic-panic. AA was never
built to survive the CONSEQUENCES of reading. Fix requires the robustness layer first (state-detector +
move-tolerance + punishment/teleport recovery, R1-R3 in docs/AGENT_ARCHITECTURE_ROADMAP.md §2.1). This is
Exhibit A of that roadmap: the reading logic is correct; the agent's lack of a robust foundation is the
blocker. Do NOT commit into the stack until R1-R3 land (fails the QA crash-rate gate, §4.3).

Veteran prep: READ-ID uncursed unknown scrolls when safe -- AA never reads a scroll at all.

Grounded (2026-07-20, inventory logging): the char reaches Minetown (21/60) but dies holding a pack of
UNIDENTIFIED consumables -- 2 of 43 potions identified, and AA has ZERO scroll-reading anywhere in the
codebase. So it never runs the veteran identification engine: read your (BUC-tested) scrolls, which tells
you what each is, FINDS the scroll of identify (-> ID the whole pack: which potion heals, which ring is
useful), enchant armor (+AC), and remove curse (un-stick cursed armor). This is the "proper full kit with
good AC and identified items" the early game is supposed to build, and it's entirely missing.

Safety: only read scrolls that are BUC-tested UNCURSED/BLESSED (AA already BUC-tests at altars,
global_logic.identify_items_on_altar) -- this avoids the only truly dangerous reads (cursed scroll of
amnesia / punishment). The residual uncursed risks (create/aggravate monster, teleport) are absorbed by
only reading when SAFE: no hostile visible, HP high, and not standing on unpaid shop goods. Even if the
scroll's own effect-prompt isn't perfectly handled, the READ still identifies the scroll TYPE (the goal).

Fix: a preempt -- when safe and carrying a BUC-safe unknown scroll, read it, defensively dismissing any
follow-up prompt. Bounded, try/except-guarded, ESC fallback so a strange prompt can never hang the atom.
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.item import Item, flatten_items
import nle.nethack as nh
from nle.nethack import actions as A


def apply(hp_frac=0.85):
    if getattr(_gl.GlobalLogic, "_lore_read_scrolls", False):
        return ["read_scrolls (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def read_scrolls(agent):
        try:
            bl = agent.blstats
            if bl.hitpoints < hp_frac * max(1, bl.max_hitpoints):
                yield False; return
            if any(True for _ in agent.get_visible_monsters()):   # only when nothing can interrupt
                yield False; return
            lvl = agent.current_level()
            if lvl.shop[bl.y, bl.x] or lvl.shop_interior[bl.y, bl.x]:   # never read unpaid shop goods
                yield False; return
            if getattr(agent.character.prop, 'blind', False) or getattr(agent.character.prop, 'hallu', False):
                yield False; return
            scr = None
            for it in flatten_items(agent.inventory.items):
                if getattr(it, 'category', None) == nh.SCROLL_CLASS and not it.is_unambiguous() \
                        and it.status in (Item.UNCURSED, Item.BLESSED) \
                        and getattr(it, 'shop_status', Item.NOT_SHOP) == Item.NOT_SHOP:
                    scr = it; break
            if scr is None:
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            letter = agent.inventory.items.get_letter(scr)
            with agent.atom_operation():
                agent.step(A.Command.READ)
                m = str(agent.message).lower()
                if 'read' in m and ('what' in m or '?' in m):
                    agent.type_text(letter)
                # defensively resolve any follow-up prompt so the atom always completes
                got = ''
                for _ in range(4):
                    m = str(agent.message)
                    got += ' ' + m
                    ml = m.lower()
                    if 'what would you like to identify' in ml or '- ' in m and 'identify' in ml:
                        agent.type_text('\r')      # accept default identify selection
                    elif m.endswith('?') or '[yn' in ml or 'direction' in ml or '- ' in m:
                        agent.type_text('\x1b')     # ESC / dismiss anything unexpected
                    else:
                        break
            # scroll of PUNISHMENT chains an iron ball that AA can't move with -> crash. Prayer
            # removes punishment (a minor trouble). Pray it off immediately if we got punished.
            if 'punish' in got.lower() or 'iron ball' in got.lower() or 'chain' in got.lower():
                if agent.is_safe_to_pray(400):
                    agent.pray()
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [read_scrolls(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_read_scrolls = True
    return ["read_scrolls (read-ID BUC-safe unknown scrolls when safe)"]
