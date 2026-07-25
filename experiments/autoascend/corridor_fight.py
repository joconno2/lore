"""CORRIDOR FIGHTING -- the combat-EXECUTION core change (2026-07-24, Jim: "rewrite what's necessary, only
symbolic", "fundamental moving/pacing"). The greenfield brief's requirement #2 (win fights AA currently loses
by CORRIDOR FIGHTING) and its verdict that a movement BIAS can't do it (corridor_positioning dead-end) -- the
retreat must be INTEGRATED into the fight loop, not bolted on. This does that by finishing a feature AA's own
authors STARTED and disabled: fight_heur.get_priorities has commented-out code (lines 327-333) that, when >=4
non-weak monsters OR any ant is present, would add get_corridors_priority_map to the move-priority heatmap.
They disabled it because `priority += corridor_map` adds only +1, and melee is a flat +15/16 (melee_monster_
priority), so the +1 corridor pull is swamped -- "figure out how to use corridors priority so that it improves
the score" was never solved. The bug was SCALE, not concept.

The move-priority heatmap is relative to the current tile (get_priorities subtracts priority[cur]). So a corridor
bonus scaled just ABOVE melee (SCALE ~18) produces the correct veteran behavior FOR FREE:
  - Exposed in the OPEN with a pack: an adjacent corridor tile scores ~+SCALE relative (18) > melee (16) ->
    the char RETREATS toward the corridor instead of trading blows in the open where the whole pack hits it.
  - Once IN the corridor: every corridor tile (incl. current) shares the bonus, so relative priority collapses
    to ~0 and melee (16) wins again -> the char STANDS and fights the pack one-at-a-time through the chokepoint.
No fleeing loop (it fights once positioned), no bolt-on preempt (fight2 picks it via the same max-priority).

Gated to where corridor fighting is the veteran answer and reachable: a real pack (>=pack_n non-weak hostiles)
or any S_ANT (ants/bees, the killer swarms), AND the char is NOT already heavily surrounded (>=surround_cap
adjacent) -- once surrounded you can't out-move the group (memory lore-combat-attrition-wall), so retreat must
happen BEFORE that; then it's retreat-before-engage, not a doomed flight. Crit-HP is left to the emergency
stack. [[lore-combat-attrition-wall]] [[lore-ceiling-not-floor]]
"""
import numpy as np
from autoascend.combat import fight_heur as _FH
from autoascend.combat.monster_utils import WEAK_MONSTERS, ONLY_RANGED_SLOW_MONSTERS
from autoascend.glyph import MON
from autoascend.utils import adjacent


def _gate(agent, monsters):
    """Return True if corridor-fighting positioning should be active this tick."""
    try:
        py, px = int(agent.blstats.y), int(agent.blstats.x)
        nonweak = 0
        has_ant = False
        adj_hostile = 0
        for m in monsters:
            _, my, mx, mon, _ = m
            nm = mon.mname
            weak = nm in WEAK_MONSTERS or nm in ONLY_RANGED_SLOW_MONSTERS
            if not weak:
                nonweak += 1
            try:
                if ord(mon.mlet) == MON.S_ANT:
                    has_ant = True
            except Exception:
                pass
            if adjacent((py, px), (my, mx)):
                adj_hostile += 1
        return (has_ant or nonweak >= 3) and adj_hostile < 3, adj_hostile
    except Exception:
        return False, 0


def apply(scale=18.0, pack_n=3, surround_cap=3):
    if getattr(_FH, "_lore_corridor_fight", False):
        return ["corridor_fight (already applied)"]
    _orig = _FH.get_priorities

    def get_priorities(agent):
        priority, actions = _orig(agent)
        try:
            monsters = agent.get_visible_monsters()
            active, _adj = _gate(agent, monsters)
            if active:
                walkable = agent.current_level().walkable
                corridor = _FH.get_corridors_priority_map(walkable).astype(float) * scale
                # add the corridor pull, then RE-RELATIVIZE to the current tile so that a char already
                # standing in a corridor sees ~0 gradient (fights) and an exposed char sees a pull (retreats)
                priority = priority + corridor
                py, px = int(agent.blstats.y), int(agent.blstats.x)
                cur = priority[py, px]
                if not np.isnan(cur):
                    priority = priority - cur
                try:
                    import lore_patches as _lp
                    _lp._bump("corridor_fight_fire")
                except Exception:
                    pass
        except Exception:
            pass
        return priority, actions

    _FH.get_priorities = get_priorities
    _FH._lore_corridor_fight = True
    return ["corridor_fight (retreat-to-chokepoint vs packs/ants, fight once positioned; scale=%g)" % scale]
