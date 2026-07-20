"""RETREAT-BEFORE-ENGAGE: the first combat lever to actually move the attrition wall (2026-07-20).

The "CRASHES/DEAD-END (2026-07-15: 'generator' object has no attribute 'strategy')" verdict was WRONG --
that crash was a STALE test-harness artifact and does NOT reproduce (8/8 smoke seeds clean). This lever
was never actually measured. Deterministic paired A/B, 60 seeds, committed-stack baseline vs +this:
  swarm_n=3 + peaceful/shop guard: combat 44->38 (-6), paired 12 wins / 6 regs -- the committed version.
  swarm_n=3 (no guard):  combat 44->40 (-4), paired 7/4 (one reg was a shopkeeper aggravation -> the guard).
  swarm_n=2: combat 44->39 (-5) BUT Sokoban 6->4 (-2, over-retreats, hurts progression) + more paralysis.
NOTE: lowering combat exposes the food-economy wall behind it (starvation 9->16: the char now survives the
fights and starves deeper). Combat+starv total flat; the COMBAT wall itself genuinely dropped. Most paired
"regs" are benign death-shifts (baseline starved/poisoned -> swarm survived that, died later in combat).
n=3 is the pick: reduces combat AND improves progression. First positive signal after 6 ruled-out combat
approaches (heal_when_safe, corridor_positioning, early_disengage, wand_zap_guard, retreat_swarm, and the
naive version of this). Residual: ~1/59 games hit the pre-existing cyclic-panic ([[aa-crash-fixes]],
ANTISTUCK-handled, just occasionally slips) because retreating moves into contested tiles slightly more.

WHY IT WORKS where the preempts crashed: fight2 already generates race-safe MOVE actions
(get_move_actions) whose priority = the move_priority_heatmap at each adjacent tile, and fight2 picks
max(attack|move). So RETREAT is expressed by setting the chosen chokepoint tile's heatmap just above the
best attack priority -> fight2 executes ITS OWN safe move() there. No preempt, no custom go_to, no
racy cyclic panic (retreat_swarm crashed exactly because it did custom movement as a preempt).

When the char has >= swarm_n adjacent hostiles (a swarm) and is not critically low, find the adjacent
reachable tile minimizing (adjacent-hostiles, open-neighbors) -- a chokepoint/corridor tile that STRICTLY
reduces how many monsters can hit it -- and set heatmap[that tile] = max_attack_priority+10. fight2 steps
there, the swarm funnels, and next turn the char fights 1-at-a-time. Strict adjacency-reduction gating
means no infinite flee. Monkeypatches fight_heur.get_priorities. [[lore-combat-attrition-wall]]
"""
import numpy as np
from autoascend.combat import fight_heur as _fh
from autoascend import utils

_DIRS = [(-1, 0), (1, 0), (0, 1), (0, -1), (-1, -1), (-1, 1), (1, -1), (1, 1)]


def apply(swarm_n=3, crit_frac=0.25):
    if getattr(_fh, "_lore_swarmchoke", False):
        return ["swarm_chokepoint (already applied)"]
    _orig = _fh.get_priorities

    def patched(agent):
        heatmap, actions = _orig(agent)
        try:
            bl = agent.blstats
            py, px = int(bl.y), int(bl.x)
            if bl.hitpoints < crit_frac * bl.max_hitpoints:
                return heatmap, actions
            hostiles = agent.get_visible_monsters()
            cur_adj = sum(1 for m in hostiles if utils.adjacent((py, px), (m[1], m[2])))
            if cur_adj < swarm_n:
                return heatmap, actions
            lvl = agent.current_level()
            dis = agent.bfs()
            H, W = lvl.walkable.shape

            def open_nb(y, x):
                return sum(1 for dy, dx in _DIRS
                           if 0 <= y + dy < H and 0 <= x + dx < W and lvl.walkable[y + dy, x + dx])

            best = None
            best_key = (cur_adj, 9)
            peaceful = agent.monster_tracker.peaceful_monster_mask
            for dy, dx in _DIRS:
                ny, nx = py + dy, px + dx
                if not (0 <= ny < H and 0 <= nx < W) or dis[ny, nx] != 1:
                    continue
                if any((m[1], m[2]) == (ny, nx) for m in hostiles):
                    continue
                # never retreat by SWAPPING onto a peaceful monster (angers shopkeepers/priests) or
                # deeper INTO a shop -- the one true regression seen was a shopkeeper aggravation.
                if peaceful[ny, nx] or lvl.shop_interior[ny, nx]:
                    continue
                nadj = sum(1 for m in hostiles if utils.adjacent((ny, nx), (m[1], m[2])))
                key = (nadj, open_nb(ny, nx))
                if key < best_key:
                    best_key = key
                    best = (ny, nx)
            # only force the retreat if it STRICTLY reduces adjacent hostiles (no infinite flee)
            if best is not None and best_key[0] < cur_adj and not np.isnan(heatmap[best[0], best[1]]):
                atk = [p for p, a in actions if a and a[0] in ("melee", "ranged", "zap")]
                heatmap[best[0], best[1]] = (max(atk) if atk else 0.0) + 10.0
        except Exception:
            pass
        return heatmap, actions

    _fh.get_priorities = patched
    _fh._lore_swarmchoke = True
    return ["swarm_chokepoint (retreat to chokepoint via fight2 safe move)"]
