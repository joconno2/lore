"""REJECTED 2026-07-21 -- Elbereth works LOCALLY but PARKS the char in the swarm. Local instrumentation
(counters, 59 seeds): 343 engraves across 42 games, 81% SCATTER rate (surround breaks after Elbereth), only
22% abort on immune packs -- the mechanism demonstrably works. BUT surrounded deaths went 17->19 and 15 games
fired yet STILL died surrounded. Reason: the scatter is TEMPORARY -- Elbereth wears/scuffs, the swarm returns,
and the char (resting in place) gets re-surrounded and eventually burst. It keeps the char PARKED in the
swarm's midst instead of getting it out. End-state A/B was divergence-noisy (combat 24->28, but 33/59 seeds
unchanged depth, rest churning both ways -- can't resolve a moderate effect; see [[lore-kit-gated-by-survival]]).
CONCLUSION across all 3 surround levers: at DL5 the char can't out-MOVE a group (retreat/corridor: adjacency
never falls) and can't out-PARK one (Elbereth-rest: scatter is temporary). Every "stay and cope" mechanism
fails; the only things that END a persistent-group encounter are LEAVING the level (stairs) or KILLING fast
(offense/AoE). Not committed.

Fix the #1 DL5 death (2026-07-21 forensics: 17/24 combat deaths = SURROUNDED). TWO positioning A/Bs
(chokepoint_positioning, chokepoint_hold) both FAILED and both left surrounded-deaths unchanged: at DL5 a
group keeps pace, so the char CANNOT escape a surround by moving -- "adjacency never falls" in all 17 deaths.
The veteran's real tool denies adjacency by FEAR, not movement: ELBERETH scares most DL5 threats into
fleeing. Classified the 17 killers: 12-13 RESPECT Elbereth (killer bee, fire/soldier ant, water moccasin,
jaguar, mimic, pyrolisk) -- only ~4 are immune (@ elves/were).

Why the committed low_hp_emergency misses these: it only engraves below 40% HP, but the surround bursts the
char from ~50% (the bee death: 50% -> dead in 1-2 turns of a 3-bee sting, never entering the <40% band). This
fires PROACTIVELY at the surround moment: >=2 adjacent hostiles AND HP < 70% (taking damage but not yet crit),
engrave Elbereth to scatter them BEFORE the burst, then hand back to fight2 to pick off the scared/fleeing
monsters one at a time.

Anti-stall (the trap that killed both positioning levers -- they cost Sokoban/DL>=8 by burning turns): this
rests only until the surround BREAKS (adjacency <=1) -- usually 1-2 turns as the swarm flees -- with a hard
max_rest cap, and aborts the instant HP keeps dropping (Elbereth not respected -> immune group -> back to
fight/flee). It also skips engraving when ALL adjacent are Elbereth-immune (@ elf/human/minotaur/watch) so it
never wastes a turn on a pure-elf pack. Reuses low_hp_emergency's proven engrave/rest/abort machinery; a
preempt on global_strategy, race-safe (AA's own engrave/search). Complements the emergency stack (which owns
crit HP) and swarm_chokepoint. [[lore-combat-attrition-wall]]
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy


def _immune(m):
    try:
        nm = (getattr(m[3], 'mname', '') or '').lower()
    except Exception:
        return False
    return any(w in nm for w in ('elf', 'human', 'minotaur', 'watch'))


def apply(surround_frac=0.70, floor_frac=0.15, min_adj=2, max_rest=6):
    if getattr(_gl.GlobalLogic, "_lore_proactive_elb", False):
        return ["proactive_elbereth (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    def _adj(agent):
        bl = agent.blstats
        py, px = int(bl.y), int(bl.x)
        return [m for m in agent.get_visible_monsters()
                if max(abs(m[1] - py), abs(m[2] - px)) == 1]

    @Strategy.wrap
    def proactive_elbereth(agent):
        try:
            bl = agent.blstats
            mhp = max(1, bl.max_hitpoints)
            hp = bl.hitpoints
            if hp >= surround_frac * mhp or hp < floor_frac * mhp:
                yield False; return   # only the "surrounded + hurt but not crit" band
            adj = _adj(agent)
            if len(adj) < min_adj:
                yield False; return
            if all(_immune(m) for m in adj):
                yield False; return   # pure @/immune pack -> engraving is a wasted turn, let fight/flee run
            if not agent.can_engrave():
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            import lore_patches as _lp
        except Exception:
            _lp = None

        def _bump(k):
            if _lp is not None:
                try:
                    _lp._bump(k)
                except Exception:
                    pass
        try:
            def _has_elb():
                try:
                    return agent.inventory.engraving_below_me.lower() == 'elbereth'
                except Exception:
                    return False
            start_adj = len(_adj(agent))
            if not _has_elb() and agent.can_engrave():
                agent.engrave('Elbereth')
                _bump("proelb_fire")
            last = agent.blstats.hitpoints
            outcome = "timeout"
            for _ in range(max_rest):
                bl = agent.blstats
                hp = bl.hitpoints
                if len(_adj(agent)) <= 1:                 # surround broken -> back to fight2 to pick them off
                    outcome = "scatter"; break
                if hp >= surround_frac * bl.max_hitpoints:
                    outcome = "healed"; break
                if hp < last - 1:                          # still taking damage -> immune -> abort
                    outcome = "abort_hpdrop"; break
                last = hp
                if not _has_elb() and agent.can_engrave():
                    agent.engrave('Elbereth')
                else:
                    agent.search()
            _bump("proelb_" + outcome)
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [proactive_elbereth(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_proactive_elb = True
    return ["proactive_elbereth (Elbereth-scatter a respecting group at the surround moment)"]
