"""Slowness fix: DIVE the Dungeons of Doom -- descend a known downstair once the level's essentials are
handled, instead of full-map exploring every tile.

Grounded (2026-07-20 turn-budget + nethackwiki movement-pattern comparison): AA's slowness is MOVEMENT
(68% of turns = full-map exploration), NOT search (0.2%). Humans DIVE -- beeline to the downstairs, grab
what's on the way, descend; they do not map every corridor. AA explores each level exhaustively (median
1671 turns/level), which burns turns and food (deep starvation) and never reaches endgame depth. search_cap
was the wrong target (search wasn't the sink) AND it stalled -- capping search breaks AA's hidden-stair
guarantee. Diving does NOT: it only fires when a downstair is ALREADY KNOWN + reachable, so it can never
stall; when no downstair is known, normal exploration/search runs untouched and finds it.

Fire (all must hold): in Dungeons of Doom; HP healthy; not hungry and no adjacent hostile (survival first);
NO reachable item still to pick up (grab gear first -- stay strong, per lore-combat-attrition-wall); and a
reachable downstair exists. Then walk to it and descend. Grabbing items but skipping empty-map exploration
is the veteran dive. Race-safe: uses the agent's own go_to + move, no custom pathing.
"""
from autoascend import global_logic as _gl
from autoascend.global_logic import Milestone
from autoascend.strategy import Strategy
from autoascend.level import Level
from autoascend.glyph import G, Hunger
from autoascend import utils as _u


def apply(hp_frac=0.6):
    if getattr(_gl.GlobalLogic, "_lore_dive", False):
        return ["dive_when_ready (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def dive(agent):
        def _no():
            yield False
        try:
            # ONLY in the GO_DOWN milestone -- the unimplemented endgame stub (global_logic.py:150).
            # By GO_DOWN the kit is built (Sokoban solved, Mines/Minetown done, XL8+), so descending is
            # correct. Firing earlier dived PAST the kit (A/B: Excalibur 18->7, Sokoban 4->0). This lever
            # IS the missing GO_DOWN: descend efficiently toward the endgame instead of wandering to DL100.
            if agent.global_logic.milestone < Milestone.GO_DOWN:
                yield False; return
            lvl = agent.current_level()
            if lvl.dungeon_number != Level.DUNGEONS_OF_DOOM:
                yield False; return
            bl = agent.blstats
            if bl.hitpoints < hp_frac * max(1, bl.max_hitpoints):
                yield False; return
            # don't OUT-DIVE your level: dive only when XL keeps pace with depth (veteran rule
            # of thumb: XL >= dlvl). Smoke without this hit depth 11 at XL4 -> underpowered -> died.
            dlvl = lvl.key()[1]
            if bl.experience_level < dlvl - 1:
                yield False; return
            if bl.hunger_state >= Hunger.HUNGRY:          # eat first
                yield False; return
            for _, my, mx, *_ in agent.get_visible_monsters():   # no diving mid-fight
                if max(abs(my - bl.y), abs(mx - bl.x)) <= 1:
                    yield False; return
            dis = agent.bfs()
            downs = _u.isin(lvl.objects, G.STAIR_DOWN) & (dis > 0)
            if not downs.any():
                yield False; return
            # grab reachable gear before leaving the level (stay strong)
            if agent.inventory.go_to_item_to_pickup().check_condition():
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            cells = list(zip(*downs.nonzero()))
            cells.sort(key=lambda c: dis[c[0], c[1]])
            ty, tx = cells[0]
            agent.go_to(ty, tx)
            if (agent.blstats.y, agent.blstats.x) == (ty, tx):
                # let the pet catch up briefly so it follows down
                for _ in range(3):
                    if agent.has_pet and not _u.any_in(
                            agent.glyphs[max(bl.y - 1, 0):bl.y + 2, max(bl.x - 1, 0):bl.x + 2], G.PETS):
                        agent.move('.')
                    else:
                        break
                agent.move('>')
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [dive(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_dive = True
    return ["dive_when_ready (descend a known downstair once the level is item-clear)"]
