"""Combat-execution rewrite, piece 1: FOCUS-FIRE. The #1 DL5 death is being SURROUNDED (17/24 combat
deaths), and the physics is settled -- the char can't out-MOVE a group (adjacency never falls) and can't
out-PARK one (Elbereth-rest parks it). The one untried execution lever is KILL FASTER: cut the attacker
count each turn by finishing ONE monster instead of spreading damage.

AA never focus-fires: melee_monster_priority (fight_heur.py) scores each adjacent monster by TYPE only
(were/exploding/ranged), so among N identical swarmers all melee actions tie and the target can drift
turn-to-turn, so no single monster dies quickly -- the swarm keeps its full attacker count until each
individually happens to drop. Focus-fire commits to the monster we were already hitting: track the last
melee target TILE, and next turn boost the melee action against a hostile adjacent in that same direction
(monsters move, so we follow the direction, not a fixed tile). Result: the char grinds one swarmer down and
off the board, dropping incoming damage by 1/Nth sooner -- the difference between winning and losing a 50%-HP
surround. A light, integrated bump to fight2's own action scoring (no preempt); ties/near-ties resolve toward
finishing the kill. [[lore-combat-attrition-wall]]

MEASURED (paired A/B, 60 seeds) as the combat half of the VETERAN-PACE stack (descent_timer + focus_fire):
descent_timer ALONE trades starvation for combat (net +8: combat +14, starvation -6) -- forcing veteran-pace
descent hits the DL5 combat wall faster while under-leveled. Adding focus_fire CANCELS most of that combat
cost: the combination is net -3 deaths (starvation 15->8 paired -7, combat +4), with veteran pace kept
(dl1_exit 1279->496, -61%) and Mines preserved (38->39), depth neutral. Killing the surround down faster is
what lets the faster-arriving char survive the combat it now reaches.

CEILING CORRECTION 2026-07-22 (Jim: "balance toward ascension"): the net -3 was a FLOOR win that is a
CEILING LOSS. Paired Sokoban check: the stack LOSES ALL 7 baseline Sokoban-reachers (SOKO 7->1, and 7->3
with a depth<=4 gate) -- they die to combat at DL5-9, BEFORE Sokoban/the reflection amulet. Root: the DL1
dawdle both wastes food AND levels the char (grinds monsters over 1279 turns); cutting it (any depth gate)
arrives UNDER-LEVELED at DL5 and kills the deep chars. Starvation and leveling are coupled through the same
dawdle -- descent_timer can't separate them. So do NOT ship descent_timer (ceiling-negative). focus_fire
itself (kill-faster) is ceiling-neutral/useful and can be re-evaluated standalone. The food fix must be
ceiling-SAFE: supply-side (eat more; the Mines dwarf-cannibalism starvation) or efficient-traversal (cut the
35% revisit WITHOUT cutting fights), NOT forced-descent. [[lore-ceiling-not-floor]] [[lore-slowness-exploration-coupling]]
"""
from autoascend.combat import fight_heur as _fh
from autoascend.agent import Agent


def apply(bump=6.0):
    if getattr(_fh, "_lore_focusfire", False):
        return ["focus_fire (already applied)"]
    _orig = _fh.get_priorities

    def patched(agent):
        priority, actions = _orig(agent)
        try:
            last = getattr(agent, "_lore_focus_dir", None)
            if last is not None and actions:
                ldy, ldx = last
                hostiles = agent.get_visible_monsters()
                py, px = int(agent.blstats.y), int(agent.blstats.x)
                # is there still a hostile in the direction we were hitting?
                still_there = any((m[1], m[2]) == (py + ldy, px + ldx) for m in hostiles)
                if still_there:
                    for i, (pr, act) in enumerate(actions):
                        if act and act[0] == 'melee' and act[1] == ldy and act[2] == ldx:
                            actions[i] = (pr + bump, act)
                            break
        except Exception:
            pass
        return priority, actions

    _fh.get_priorities = patched
    _fh._lore_focusfire = True

    # record the melee direction each time fight2 performs a melee, so next turn we commit to it
    _orig_perform = Agent._fight2_perform_action

    def perform(self, best_action, wait_counter):
        try:
            if best_action and best_action[0] == 'melee':
                self._lore_focus_dir = (best_action[1], best_action[2])
            else:
                self._lore_focus_dir = None
        except Exception:
            pass
        return _orig_perform(self, best_action, wait_counter)

    Agent._fight2_perform_action = perform
    return ["focus_fire (commit melee to the current target until it drops)"]
