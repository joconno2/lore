"""LORE standalone lever: combat HP-discipline -- disengage instead of trading to death.

The combat wall (both agents converge): AA melees to ~1 HP then dies to a trivial monster
even holding Excalibur. Its fight heuristic ALREADY can Elbereth (combat/fight_heur.py
elbereth_action, HP<30), but that option's priority (~+5) usually loses to melee
(fight_heur.py:225 vs melee at :244), so at low HP AA keeps attacking a 'killable' monster
and dies if it doesn't kill first. A veteran disengages when low.

Fix (in-flow, NOT a preempt -- preempts hurt progression, measured): when HP is CRITICALLY
low, boost the Elbereth/disengage option's priority so it BEATS melee. The char then engraves
Elbereth and waits (fight_heur.wait_action) to regen, instead of trading to death. Uses AA's
own Elbereth mechanism; only changes WHEN it wins over melee.

Kept as a separate module (not lore_patches.py) to avoid colliding with concurrent work in
the shared files -- same pattern as excalibur_fix.py. Import and call apply().
"""
from autoascend.combat import fight_heur as _fh


def apply(crit_frac=0.30, crit_abs=8, boost=60):
    if getattr(_fh, "_lore_hpdisc", False):
        return ["hp_discipline (already applied)"]
    _orig_elb = _fh.elbereth_action

    def elbereth_action(agent, monsters):
        res = _orig_elb(agent, monsters)
        try:
            bl = agent.blstats
            if res and bl.hitpoints < max(crit_abs, crit_frac * bl.max_hitpoints):
                pri, act = res[0]
                try:
                    import lore_patches as _lp
                    _lp._bump("hp_discipline_boost")
                except Exception:
                    pass
                return [(pri + boost, act)]
        except Exception:
            pass
        return res

    _fh.elbereth_action = elbereth_action
    _fh._lore_hpdisc = True
    return ["hp_discipline (crit_frac=%.2f, boost=%d)" % (crit_frac, boost)]
