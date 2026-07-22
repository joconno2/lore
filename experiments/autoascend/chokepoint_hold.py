"""Fix the #1 DL5 death (2026-07-21 forensics: 17/24 combat deaths = SURROUNDED, and in ALL 17 the
adjacency NEVER falls -- local retreat can't escape a group in the open). The veteran's actual skill is
PRE-engagement: reach a TRUE chokepoint (a corridor tile, <=2 open neighbors -> only 1-2 monsters can ever
be adjacent, by geometry, regardless of group size) BEFORE the group surrounds you, then fight them
one-at-a-time as they funnel in.

Distinct from the rejected chokepoint_positioning (which over-retreated to useless open-room corners): this
moves toward a REAL chokepoint (open_nb<=2) ONLY, and is a strict NO-OP when none is reachable nearby (in an
open room with no corridor within maxd, it does nothing and fights in place -- no progression cost). It fires
only while still APPROACHING (cur_adj < group_n), when movement is still free, so the char gets to the
chokepoint before being pinned. Once AT a chokepoint (open_nb<=2) it holds and fights (trigger clears).
Complements swarm_chokepoint (which handles the already->=3-adjacent reactive case).

Mechanism = the proven race-safe one: fight2 emits MOVE actions priced by move_priority_heatmap and picks
max(attack|move); we BFS from the char (blocked by hostiles/peacefuls/shop) to the nearest chokepoint tile,
backtrack to the first step, and boost that adjacent tile's heatmap just above the best attack so fight2
takes its OWN move() there. No preempt, no custom go_to. Guards: never path through/onto a hostile,
peaceful, or shop tile. crit_frac hands off to the emergency stack below 25% HP. Only vs a real GROUP
(>=group_n visible) so it never disrupts single-monster fights. Monkeypatches fight_heur.get_priorities.
[[lore-combat-attrition-wall]]
"""
import numpy as np
from collections import deque
from autoascend.combat import fight_heur as _fh
from autoascend import utils

_DIRS = [(-1, 0), (1, 0), (0, 1), (0, -1), (-1, -1), (-1, 1), (1, -1), (1, 1)]


def apply(group_n=3, maxd=4, crit_frac=0.25):
    if getattr(_fh, "_lore_chokehold", False):
        return ["chokepoint_hold (already applied)"]
    _orig = _fh.get_priorities

    def patched(agent):
        heatmap, actions = _orig(agent)
        try:
            bl = agent.blstats
            py, px = int(bl.y), int(bl.x)
            if bl.hitpoints < crit_frac * bl.max_hitpoints:
                return heatmap, actions
            hostiles = agent.get_visible_monsters()
            if len(hostiles) < group_n:
                return heatmap, actions
            cur_adj = sum(1 for m in hostiles if utils.adjacent((py, px), (m[1], m[2])))
            if cur_adj >= group_n:
                return heatmap, actions   # already surrounded -> swarm_chokepoint / emergency owns this
            lvl = agent.current_level()
            wk = lvl.walkable
            H, W = wk.shape

            def open_nb(y, x):
                return sum(1 for dy, dx in _DIRS
                           if 0 <= y + dy < H and 0 <= x + dx < W and wk[y + dy, x + dx])

            if open_nb(py, px) <= 2:
                return heatmap, actions   # already at a chokepoint -> hold and fight here

            hostile_set = {(m[1], m[2]) for m in hostiles}
            peaceful = agent.monster_tracker.peaceful_monster_mask
            # BFS from the char to the nearest TRUE chokepoint (open_nb<=2), avoiding monster/shop tiles
            dist = {(py, px): 0}
            parent = {(py, px): None}
            q = deque([(py, px)])
            target = None
            while q and target is None:
                cy, cx = q.popleft()
                if dist[(cy, cx)] >= maxd:
                    continue
                for dy, dx in _DIRS:
                    ny, nx = cy + dy, cx + dx
                    if not (0 <= ny < H and 0 <= nx < W) or not wk[ny, nx]:
                        continue
                    if (ny, nx) in dist:
                        continue
                    if (ny, nx) in hostile_set or peaceful[ny, nx] or lvl.shop_interior[ny, nx]:
                        continue
                    dist[(ny, nx)] = dist[(cy, cx)] + 1
                    parent[(ny, nx)] = (cy, cx)
                    q.append((ny, nx))
                    if open_nb(ny, nx) <= 2:
                        target = (ny, nx)
                        break
            if target is None:
                return heatmap, actions   # no real chokepoint nearby -> fight in place (NO over-retreat)
            step = target
            while parent[step] is not None and parent[step] != (py, px):
                step = parent[step]
            if utils.adjacent((py, px), step) and step not in hostile_set \
                    and not np.isnan(heatmap[step[0], step[1]]):
                atk = [p for p, a in actions if a and a[0] in ("melee", "ranged", "zap")]
                heatmap[step[0], step[1]] = (max(atk) if atk else 0.0) + 10.0
        except Exception:
            pass
        return heatmap, actions

    _fh.get_priorities = patched
    _fh._lore_chokehold = True
    return ["chokepoint_hold (approach a true chokepoint before a group surrounds)"]
