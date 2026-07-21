"""Survival fix: at critical HP with prayer unavailable, ELBERETH + REST to heal instead of dying in place.

Grounded (death-forensics c9f5497): the dominant DL5 death is the char stuck at <25% HP for many turns
NOT praying (prayer timeout exhausted) and NOT healing -- it literally SEARCHES at 7/59 HP while a fleeing
giant ant bites it to death (pE_12). AA's emergency_strategy prays/quaffs but has NO fallback when prayer is
on cooldown and there is no healing potion (its Elbereth branch is commented out, agent.py:1451), so the
char just fights/searches until dead. emergency_pray helped only 2/19 -- the timeout is genuinely gone.

KB (Standard strategy): "Engraving Elbereth on the ground will stop most monsters from attacking you and
cause them to flee." That is the veteran's non-prayer emergency: Elbereth to freeze the fight, then rest
to regen HP. Works on the common early killers (ants, rats, jackals, kobolds -- all respect Elbereth);
fails on @ (humans/elves), minotaurs and the mindless, which is why we ABORT the rest the instant HP keeps
dropping (Elbereth not respected -> fall through to AA's fight/flee).

MEASURED (paired A/B 60 seeds): alone, combat 39->33 (-6), starvation +4. STACKED with emergency_pray
(both emergency options available): combat 39->24 (-15, -38%), and it moves the CEILING -- depth p90
10->11, reached-DL8 11->14 (+3), Sokoban 5->7 (+2). The levers COMPOUND: a char that can pray AND
Elbereth-rest stops being funneled death-to-death. Cost: starvation +6 (surviving combat exposes the food
wall behind it -- the known slowness/food problem). Net ceiling gain by [[lore-ceiling-not-floor]].

Fix: a high-priority preempt -- when HP < hurt_frac*max and prayer is NOT available (else emergency_strategy
handles it), engrave Elbereth (dust) and rest (search in place), re-engraving if it erases, until HP >=
safe_frac*max. Break immediately if HP drops (unrespected monster) so we never stand and die. Race-safe
(AA's own engrave/search).
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy


def apply(hurt_frac=0.40, safe_frac=0.75, pray_limit=300, max_rest=40):
    if getattr(_gl.GlobalLogic, "_lore_lowhp_emerg", False):
        return ["low_hp_emergency (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def low_hp_emergency(agent):
        try:
            bl = agent.blstats
            mhp = max(1, bl.max_hitpoints)
            if bl.hitpoints >= hurt_frac * mhp:
                yield False; return
            if agent.is_safe_to_pray(pray_limit):   # prayer available -> let emergency_strategy pray
                yield False; return
            # only bother if a hostile is actually visible (else normal heal/explore is fine)
            if not any(True for _ in agent.get_visible_monsters()):
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            def _has_elbereth():
                try:
                    return agent.inventory.engraving_below_me.lower() == 'elbereth'
                except Exception:
                    return False
            if not _has_elbereth() and agent.can_engrave():
                agent.engrave('Elbereth')
            last = agent.blstats.hitpoints
            for _ in range(max_rest):
                hp = agent.blstats.hitpoints
                if hp >= safe_frac * agent.blstats.max_hitpoints:
                    break
                if hp < last - 1:          # taking damage -> Elbereth not respected -> abort to fight/flee
                    break
                last = hp
                if not _has_elbereth() and agent.can_engrave():
                    agent.engrave('Elbereth')
                else:
                    agent.search()          # rest 1 turn (passive HP regen)
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [low_hp_emergency(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_lowhp_emerg = True
    return ["low_hp_emergency (Elbereth+rest at critical HP when prayer is unavailable)"]
