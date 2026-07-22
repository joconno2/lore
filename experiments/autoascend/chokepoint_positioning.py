"""REJECTED 2026-07-21 -- proactive-retreat OVER-retreats, measured worse. Paired A/B (60 seeds, swap
swarm_chokepoint -> this): combat 24->30, Sokoban 7->2, DL>=8 14->7, paired +6 net combat deaths; surrounded
only 17->14. Same failure mode swarm_chokepoint flagged for swarm_n=2. Root (from death forensics): in 17/17
surrounded deaths ADJACENCY NEVER FALLS -- local 1-step retreat can't escape a group in the open (monsters
keep pace, re-surround), and this retreated to USELESS tiles (open-room corners, open_nb 3) which cost
progression without capping attackers. The fix is NOT retreat-tuning; it is reaching a TRUE chokepoint
(open_nb<=2 corridor, caps attackers at 1-2 by geometry) BEFORE being surrounded, and a NO-OP when none is
near -- see chokepoint_hold.py. Not committed.

PROACTIVE chokepoint positioning -- the fix for the #1 DL5 death (2026-07-21 forensics: 17/24 combat
deaths = SURROUNDED, the char fights groups IN THE OPEN and lets 2-3 monsters get adjacent, then a swarm/
pack burst kills it before the emergency stack can react. Gear is NOT the cause -- 22/24 wield long sword/
Excalibur; a veteran Valkyrie survives DL1-5 on starting gear purely by POSITIONING).

Supersedes swarm_chokepoint (committed 0ee9275), which only retreats at >=3 ALREADY-ADJACENT hostiles --
too late, the burst is landing. This adds the veteran's PROACTIVE move: when a GROUP is NEARBY (>=near_n
hostiles within near_dist tiles) AND the current tile is EXPOSED (>=3 open neighbors = can be surrounded),
back toward a chokepoint (corridor/doorway/corner) BEFORE they reach adjacency, so the char only ever
fights one-at-a-time. Keeps the reactive >=adj_n-adjacent trigger too (folds both in).

Same race-safe mechanism as swarm_chokepoint (proven not to cyclic-panic): fight2 already emits MOVE
actions whose priority = move_priority_heatmap at each adjacent tile and picks max(attack|move); we boost
the chosen retreat tile's heatmap just above the best attack, so fight2 executes ITS OWN move() there. No
preempt, no custom go_to.

Retreat-tile choice prioritizes (open_neighbors, adjacent-hostiles): step toward the tile that is MORE of
a chokepoint (fewer open neighbors), tie-broken by fewer monsters able to hit it. Self-limiting: only
retreat if that strictly improves (open_nb, adj) over the current tile, so it walks DOWN to a chokepoint
and STOPS (once open_nb<=2 the tile is no longer "exposed" -> trigger clears -> it fights). No infinite
flee. Guards (kept from swarm_chokepoint): never swap onto a peaceful monster or step deeper into a shop.
crit_frac gate hands off to the emergency stack below 25% HP (positioning is a HEALTHY-HP behavior -- the
whole point is to not GET low). Monkeypatches fight_heur.get_priorities. [[lore-combat-attrition-wall]]
"""
import numpy as np
from autoascend.combat import fight_heur as _fh
from autoascend import utils

_DIRS = [(-1, 0), (1, 0), (0, 1), (0, -1), (-1, -1), (-1, 1), (1, -1), (1, 1)]


def apply(near_n=2, adj_n=3, near_dist=2, crit_frac=0.25):
    if getattr(_fh, "_lore_chokepos", False):
        return ["chokepoint_positioning (already applied)"]
    _orig = _fh.get_priorities

    def patched(agent):
        heatmap, actions = _orig(agent)
        try:
            bl = agent.blstats
            py, px = int(bl.y), int(bl.x)
            if bl.hitpoints < crit_frac * bl.max_hitpoints:
                return heatmap, actions   # emergency stack owns crit HP
            hostiles = agent.get_visible_monsters()
            if not hostiles:
                return heatmap, actions
            lvl = agent.current_level()
            H, W = lvl.walkable.shape

            def open_nb(y, x):
                return sum(1 for dy, dx in _DIRS
                           if 0 <= y + dy < H and 0 <= x + dx < W and lvl.walkable[y + dy, x + dx])

            cur_adj = sum(1 for m in hostiles if utils.adjacent((py, px), (m[1], m[2])))
            near = sum(1 for m in hostiles if max(abs(m[1] - py), abs(m[2] - px)) <= near_dist)
            cur_open = open_nb(py, px)
            exposed = cur_open >= 3
            # PROACTIVE (group nearby + exposed) OR reactive (already swarmed)
            if not (cur_adj >= adj_n or (near >= near_n and exposed)):
                return heatmap, actions

            dis = agent.bfs()
            peaceful = agent.monster_tracker.peaceful_monster_mask
            best = None
            best_key = (cur_open, cur_adj)   # must strictly improve on the current tile
            for dy, dx in _DIRS:
                ny, nx = py + dy, px + dx
                if not (0 <= ny < H and 0 <= nx < W) or dis[ny, nx] != 1:
                    continue
                if any((m[1], m[2]) == (ny, nx) for m in hostiles):
                    continue
                if peaceful[ny, nx] or lvl.shop_interior[ny, nx]:
                    continue
                nadj = sum(1 for m in hostiles if utils.adjacent((ny, nx), (m[1], m[2])))
                key = (open_nb(ny, nx), nadj)   # step toward a chokepoint first, then fewer attackers
                if key < best_key:
                    best_key = key
                    best = (ny, nx)
            if best is not None and not np.isnan(heatmap[best[0], best[1]]):
                atk = [p for p, a in actions if a and a[0] in ("melee", "ranged", "zap")]
                heatmap[best[0], best[1]] = (max(atk) if atk else 0.0) + 10.0
        except Exception:
            pass
        return heatmap, actions

    _fh.get_priorities = patched
    _fh._lore_chokepos = True
    return ["chokepoint_positioning (proactive retreat to chokepoint before surrounded)"]
