"""Prep fix: at imminent death, QUAFF-ID an unknown potion as a Hail-Mary instead of dying with a full pack.

Grounded (death-forensics + inventory log, 2026-07-20): 64% of combat deaths (25/39) die with "nothing
usable" -- but that is because their potions/scrolls are UNIDENTIFIED. pE_7 died holding 7 potions; only
1/39 combat deaths had an IDENTIFIED healing potion. AA's emergency_strategy (agent.py:1424) quaffs ONLY
an unambiguous healing/extra/full-healing potion, so the whole unknown pack is dead weight and the char
dies sitting on maybe-healing.

KB / veteran play: at critical HP with no prayer and no known heal, quaffing an unidentified potion is a
standard last resort -- most potions are neutral-or-beneficial (healing, extra/full healing, gain energy,
gain level, object/monster detection, see invisible, ...), and the downside (sleeping/paralysis) just
means the same death you were already facing. It is weakly +EV precisely because you are about to die.

Fix: a top-priority preempt -- when HP < hp_frac*max (imminent), a hostile is adjacent, prayer is NOT
available, and there is no IDENTIFIED healing potion (else emergency_strategy uses it), quaff the first
unidentified, non-known-cursed potion. Gated to genuine imminent death so the gamble is only taken when
the alternative is dying anyway. Race-safe (AA's own inventory.quaff).
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.item import Item, flatten_items
import nle.nethack as nh

_HEAL = ('healing', 'extra healing', 'full healing')


def apply(hp_frac=1.0 / 7, pray_limit=300):
    if getattr(_gl.GlobalLogic, "_lore_emerg_quaff", False):
        return ["emergency_quaff (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def emergency_quaff(agent):
        try:
            bl = agent.blstats
            mhp = max(1, bl.max_hitpoints)
            if bl.hitpoints >= hp_frac * mhp:
                yield False; return
            if agent.is_safe_to_pray(pray_limit):
                yield False; return
            adj = any(max(abs(m[1] - bl.y), abs(m[2] - bl.x)) <= 1 for m in agent.get_visible_monsters())
            if not adj:
                yield False; return
            gamble = None
            for it in flatten_items(agent.inventory.items):
                if getattr(it, 'category', None) != nh.POTION_CLASS:
                    continue
                # a KNOWN healing potion -> let emergency_strategy handle it (don't waste an unknown)
                if it.is_unambiguous() and any(h == it.object.name for h in _HEAL):
                    yield False; return
                if not it.is_unambiguous() and it.status != Item.CURSED and gamble is None:
                    gamble = it
            if gamble is None:
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            agent.inventory.quaff(gamble)
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [emergency_quaff(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_emerg_quaff = True
    return ["emergency_quaff (Hail-Mary quaff-ID an unknown potion at imminent death)"]
