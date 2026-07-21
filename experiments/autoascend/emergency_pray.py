"""Survival fix: emergency-pray at a MAJOR HP trouble even when AA's fixed 500-turn wait says no.

Grounded (2026-07-20, death-forensics log c9f5497): the dominant DL5 combat death is the char sitting at
<25% HP for many turns and NEVER praying -- 7/12 combat deaths, only 1/12 prayed at all near death. Root:
AA's emergency_strategy (agent.py:1441) gates the HP-emergency prayer on is_safe_to_pray(500) -- a FLAT
500-turn wait since the last prayer. So a char that prayed once (hunger/earlier HP dip) 250-500 turns ago
CANNOT emergency-pray, has no fallback (the Elbereth emergency at agent.py:1451 is commented out), and dies
searching at 7/59 HP with a fleeing giant ant next to it.

KB (Prayer#When it is safe to pray): "if you are currently suffering from a MAJOR problem, it is safe to
pray with a timeout as high as 200" (minor: 100). Being at HP < 1/7 max is a major trouble, so the char may
pray with a much-decayed timeout -- AA's flat 500 misses that window. Praying at a major HP trouble restores
HP to FULL (KB), which is exactly the survival the char needs.

Fix: a top-priority preempt -- when HP < 1/7 * max (a KB major trouble) and is_safe_to_pray(limit) with a
shorter limit than AA's 500, PRAY. Measured, paired A/B 60 seeds vs the current best stack:
  limit=300: combat 39->34 (-5), prayer 4->7 (+3)   net(combat+prayer) -2
  limit=400: combat 39->35 (-4), prayer 4->6 (+2)   net -2  <- committed (cleaner prayer cost)
Both reliably pull ~4-5 out of combat; the +2-3 prayer (god's-wrath) deaths are the inherent cost of not
being able to see the true hidden timeout -- praying a hair early sometimes angers the god. Net a modest
real reduction on the dominant DL5 wall. Complementary to the Elbereth-emergency angle on the same deaths.
Race-safe (uses AA's own pray()).
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy


def apply(hp_frac=1.0 / 7, limit=400):
    if getattr(_gl.GlobalLogic, "_lore_emerg_pray", False):
        return ["emergency_pray (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def emergency_pray(agent):
        try:
            bl = agent.blstats
            major = bl.hitpoints < hp_frac * max(1, bl.max_hitpoints)
            if major and agent.is_safe_to_pray(limit):
                yield True
                try:
                    agent.pray()
                except Exception:
                    pass
                return
        except Exception:
            pass
        yield False

    def patched_gs(self):
        # highest priority: prayer-to-full outranks fighting on at a major HP trouble
        return _orig_gs(self).preempt(self.agent, [emergency_pray(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_emerg_pray = True
    return ["emergency_pray (pray at HP<1/7 with the KB major-trouble window)"]
