"""FUNDAMENTAL MOVE/PACE rewrite v2 (2026-07-23) -- explore1 replacement that also DESCENDS when swept, so it
is a complete "sweep the level, then leave" unit and can't tight-loop the director.

veteran_move (v1, the concurrent build) replaced explore1's exploration with a clean frontier sweep + per-spot-
capped search, killing the revisit/wall-search dawdle. But it STALLS: when the sweep is done it yields False,
the milestone director re-calls it, it yields False again -> a TIGHT loop with no game turn, so nothing (not
even descent_timer, which is turn-based) can break it. The exploration half alone isn't enough; the veteran
unit is "explored enough -> TAKE THE STAIRS."

This version: same sweep + capped search, but in the SWEPT+bounded case it takes the nearest reachable
downstair itself (go_to + pet-wait + move '>') instead of yielding into the director's loop. That advances a
turn and changes level, so no tight loop. Branch routing still lives in the milestone director (it re-targets
Mines/Sokoban); this only stops the char grinding a level it has already swept. If no downstair is reachable
(hidden), it falls to the capped dead-end search to reveal it (load-bearing search preserved -> no strand).
Measured on turns/level, starvation, did_mines/did_sokoban, and stall rate. [[lore-slowness-exploration-coupling]]
"""
import numpy as np
from autoascend.exploration_logic import ExplorationLogic
from autoascend.strategy import Strategy
from autoascend.glyph import G
from autoascend.character import Character
from autoascend import utils


def apply(per_spot=16):
    if getattr(ExplorationLogic, "_lore_vetmove", False):
        return ["veteran_move2 (already applied)"]

    def _take_downstair(agent, dis, downs):
        reach = sorted((dis[y, x], y, x) for (y, x) in downs if dis[y, x] != -1)
        if not reach:
            return False
        _, ty, tx = reach[0]
        agent.go_to(ty, tx)
        if (int(agent.blstats.y), int(agent.blstats.x)) == (ty, tx):
            tries = 0
            while agent.has_pet and tries < 8:
                y0, x0 = agent.blstats.y, agent.blstats.x
                if utils.any_in(agent.glyphs[max(y0 - 1, 0):y0 + 2, max(x0 - 1, 0):x0 + 2], G.PETS):
                    break
                agent.move('.'); tries += 1
            agent.move('>')
        return True

    def explore1(self, search_prio_limit=0, door_open_count=4, kick_doors=True,
                 trap_search_offset=0, check_altar_alignment=True, fast_go_to=False, min_turns=140):
        agent = self.agent

        @Strategy.wrap
        def strat():
            yielded = False
            # ANTI-STALL: if the director re-entered explore1 with NO game turn elapsed since last time, we
            # are in a tight loop (explore done but not descended) -> force one search so a turn passes; then
            # descent_timer / AA ANTISTUCK can act. Guarantees no hang regardless of the descend logic below.
            try:
                cur = (agent.current_level().key(), int(agent.blstats.time))
                if getattr(agent, "_lore_vm_tl", None) == cur:
                    agent._lore_vm_tl = None
                    yield True
                    # tight loop -> resolve it by DESCENDING (step toward the downstair, take it), not
                    # searching. Keeps revisit AND search low; single robustness-protected step per call.
                    lvl = agent.current_level(); dis = agent.bfs()
                    reach = sorted((dis[y, x], y, x) for (y, x) in lvl.get_stairs(down=True) if dis[y, x] != -1)
                    if reach:
                        _, ty, tx = reach[0]
                        if (int(agent.blstats.y), int(agent.blstats.x)) == (ty, tx):
                            agent.move('>')
                        else:
                            agent.move(ty, tx)
                    else:
                        agent.search(1)
                    return
                agent._lore_vm_tl = cur
            except Exception:
                pass
            while 1:
                lvl = agent.current_level()

                # 1. open an adjacent closed door
                opened = False
                try:
                    for py, px in agent.neighbors(agent.blstats.y, agent.blstats.x, diagonal=False):
                        if agent.glyphs[py, px] in G.DOOR_CLOSED and \
                                (lvl.door_open_count[py, px] < door_open_count or kick_doors):
                            if not yielded:
                                yielded = True; yield True
                            with agent.panic_if_position_changes():
                                if not agent.open_door(py, px) and kick_doors:
                                    tries = 0
                                    while agent.glyphs[py, px] in G.DOOR_CLOSED and tries < 8:
                                        agent.kick(py, px); tries += 1
                            opened = True
                            break
                except Exception:
                    pass
                if opened:
                    continue

                dis = agent.bfs()
                downs = lvl.get_stairs(down=True)
                down_reach = downs and any(dis[y, x] != -1 for (y, x) in downs)

                # turns spent on this level (a floor before we leave -> grab items / reveal a branch)
                key = lvl.key()
                st = getattr(agent, "_lore_vm_enter", None)
                if st is None or st[0] != key:
                    agent._lore_vm_enter = [key, int(agent.blstats.time)]; st = agent._lore_vm_enter
                been = int(agent.blstats.time) - st[1]

                # 2. LEAVE EARLY: once the way down is reachable and we've spent a floor of turns here,
                #    descend -- do NOT re-walk / wall-search the rest of the level (kills revisit + the
                #    director tight-loop). This is the veteran "found the exit -> go".
                if down_reach and been >= min_turns:
                    if not yielded:
                        yielded = True; yield True
                    _take_downstair(agent, dis, downs)
                    return

                # 3. VISIT the nearest reachable frontier tile
                stone = (~lvl.seen) & utils.isin(agent.glyphs, G.STONE)
                doors = utils.isin(agent.glyphs, G.DOOR_CLOSED) & (lvl.door_open_count < door_open_count)
                to_visit = np.zeros_like(stone); tmp = np.zeros_like(stone)
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dy or dx:
                            to_visit |= utils.translate(stone, dy, dx, out=tmp)
                            if dx == 0 or dy == 0:
                                to_visit |= utils.translate(doors, dy, dx, out=tmp)
                to_visit &= (dis != -1)
                if check_altar_alignment:
                    for (y, x), al in lvl.altars.items():
                        if al == Character.UNKNOWN and dis[y, x] != -1:
                            to_visit[y, x] = True
                if to_visit.any():
                    if not yielded:
                        yielded = True; yield True
                    ys, xs = ((dis == dis[to_visit].min()) & to_visit).nonzero()
                    i = agent.rng.randint(len(ys))
                    agent.go_to(ys[i], xs[i], fast=fast_go_to)
                    continue

                # 4. frontier swept. If the way down is reachable -> descend (regardless of min_turns:
                #    nothing left to explore). This is what breaks the stall in the unbounded director call.
                if down_reach:
                    if not yielded:
                        yielded = True; yield True
                    _take_downstair(agent, dis, downs)
                    return

                # 5. swept AND no reachable downstair -> the exit is hidden.
                if search_prio_limit is not None and search_prio_limit >= 0:
                    if not yielded:
                        yield False
                    return

                # unbounded caller: search dead-ends for a hidden passage, per-spot capped
                wall = utils.isin(lvl.objects, G.WALL) | utils.isin(lvl.objects, G.STONE)
                adjw = np.zeros_like(wall); tmp2 = np.zeros_like(wall)
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dy or dx:
                            adjw |= utils.translate(wall, dy, dx, out=tmp2)
                # UNBOUNDED (no per-spot cap) when the exit is genuinely hidden -- a level is always
                # connected, so searching finds it and next loop's leave-early descends. The cap caused the
                # stall (capped-out -> exit never found -> tight loop); leave-early already prevents
                # over-searching solved levels, so search only runs here, rarely.
                cand = lvl.walkable & adjw & (dis != -1)
                if not cand.any():
                    if not yielded:
                        yield False
                    return
                if not yielded:
                    yielded = True; yield True
                # go to the LEAST-searched reachable dead-end (spread search like AA), nearest as tiebreak
                sc = lvl.search_count.copy().astype(float)
                sc[~cand] = np.inf
                m = sc.min()
                pick = cand & (lvl.search_count == int(m) if np.isfinite(m) else cand)
                ys, xs = ((dis == dis[pick].min()) & pick).nonzero()
                if len(ys) == 0:
                    if not yielded:
                        yield False
                    return
                i = agent.rng.randint(len(ys))
                ty, tx = int(ys[i]), int(xs[i])
                if (int(agent.blstats.y), int(agent.blstats.x)) == (ty, tx):
                    agent.search(8)
                else:
                    agent.go_to(ty, tx, fast=fast_go_to)
                continue

        return strat()

    ExplorationLogic.explore1 = explore1
    ExplorationLogic._lore_vetmove = True
    return ["veteran_move2 (sweep + descend-when-swept; capped search; no parity dawdle)"]
