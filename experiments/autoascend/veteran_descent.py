"""INTENTIONAL VETERAN DESCENT + DIG-DOWN ESCAPE (2026-07-28, Jim: "fix by implementing the veteran choices
intentionally"). Fixes the no-descent hang the QA harness surfaced (seed 7: reached dl5 at turn 2616, then stuck
to turn 11616). Root cause: on deep levels (dl5+) descent_timer is intentionally off, and stock AA descent is
EMERGENT -- it explores everything and only descends when exploration randomly reaches an unexplored stair. When
a level's way down is behind a HIDDEN passage, get_unexplored_stairs returns nothing reachable, so AA wall-searches
for 9000+ turns and never descends.

A veteran does not wall-search a level to death. They descend the stairs on purpose; and when the way down is
genuinely hidden and they carry a digging tool, they DIG DOWN through the floor to the next level. AA has no
dig-down escape at all. This lever implements those two intentional choices.

Shape: a PREEMPT of the global strategy (the same mechanism descent_timer uses safely) -- NOT a director rewrite.
An earlier attempt (veteran_nav) REPLACED go_to_level_strategy and tight-looped, because AA's descent is emergent
and cutting the director's exploration short mid-loop makes it spin. A preempt that fires only on gross overstay,
once per level, sidesteps that.

Ladder (only when overstayed > stuck_cap turns, healthy, not in immediate danger):
  1. a downstair is bfs-reachable            -> go to it and descend (intentional descent).
  2. no reachable downstair, frontier remains -> yield False (real exploring left; let AA continue).
  3. genuinely stuck (no reachable downstair, no reachable frontier) + carry pick-axe / dwarvish mattock /
     wand of digging                          -> DIG DOWN through the floor to the next level.
  4. stuck + no digging tool                   -> yield False (fall back to stock search).

Branch-safe: never while seeking/solving Sokoban (its entrance is an UPstair -- a forced down/dig skips it),
never standing in a shop (digging angers the shopkeeper), never while polymorphed (no hands to apply/dig -- see
[[lore-qa-harness-and-hangs]] poly_wait_priority), and not while low-HP or with an adjacent hostile (leave those
to emergency_strategy / fight2). Fires once per level visit. [[lore-slowness-exploration-coupling]]
[[lore-veteran-pace-stack]]
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.item import flatten_items
from autoascend import objects as O
import nle.nethack as nh
from nle.nethack import actions as A


def apply(stuck_cap=800):
    if getattr(_gl.GlobalLogic, "_lore_veteran_descent", False):
        return ["veteran_descent (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy
    M = _gl.Milestone

    def _turns_here(agent):
        try:
            key = agent.current_level().key()
            st = getattr(agent, "_lore_vd_timer", None)
            t = int(agent.blstats.time)
            if st is None or st[0] != key:
                agent._lore_vd_timer = (key, t)
                return 0
            return t - st[1]
        except Exception:
            return 0

    def _adj_hostile(agent):
        try:
            g = agent.glyphs
            y, x = int(agent.blstats.y), int(agent.blstats.x)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy or dx:
                        if nh.glyph_is_monster(int(g[y + dy, x + dx])):
                            return True
        except Exception:
            return True
        return False

    def _digging_tool(agent):
        pick = O.from_name('pick-axe')
        matt = O.from_name('dwarvish mattock')
        dig_wand = O.from_name('digging', nh.WAND_CLASS)
        for it in flatten_items(agent.inventory.items):
            try:
                if len(it.objs) == 1 and it.objs[0] in (pick, matt):
                    return ('apply', it)
            except Exception:
                pass
        for it in flatten_items(agent.inventory.items):
            try:
                if len(it.objs) == 1 and it.objs[0] == dig_wand and it.uses != 'no charges':
                    return ('zap', it)
            except Exception:
                pass
        return None

    def _reachable_downs(agent):
        lvl = agent.current_level()
        dis = agent.bfs()
        downs = list(lvl.get_stairs(down=True).keys())
        return sorted((dis[y, x], y, x) for (y, x) in downs if dis[y, x] != -1)

    def _descend(agent, reach):
        from autoascend.glyph import G
        from autoascend import utils
        _, ty, tx = reach[0]
        agent.go_to(ty, tx)
        if (int(agent.blstats.y), int(agent.blstats.x)) == (ty, tx):
            tries = 0
            while agent.has_pet and tries < 8:
                y0, x0 = agent.blstats.y, agent.blstats.x
                if utils.any_in(agent.glyphs[max(y0 - 1, 0):y0 + 2, max(x0 - 1, 0):x0 + 2], G.PETS):
                    break
                agent.move('.')
                tries += 1
            agent.move('>')

    def _dig_down(agent, tool):
        kind, it = tool
        start = agent.current_level().key()
        try:
            if kind == 'zap':
                agent.zap(it, '>')
            else:
                with agent.atom_operation():
                    agent.step(A.Command.APPLY)
                    agent.step(agent.inventory.items.get_letter(it))
                    # pick-axe/mattock -> "In what direction do you want to dig?"; answer down.
                    if 'direction' in agent.message.lower():
                        agent.direction('>')
                    # NLE auto-runs the dig occupation; control returns after it completes or fails.
        except Exception:
            pass
        return agent.current_level().key() != start

    @Strategy.wrap
    def veteran_descent(agent):
        try:
            bl = agent.blstats
            if agent.global_logic.milestone in (M.FIND_SOKOBAN, M.SOLVE_SOKOBAN):
                yield False; return
            # only in the main dungeon / mines (dungeon numbers 0=main, 2=mines in AA); never Sokoban/quest/etc.
            if int(agent.current_level().dungeon_number) not in (0, 2):
                yield False; return
            if agent.character.prop.polymorph:
                yield False; return
            lvl = agent.current_level()
            if lvl.shop_interior[int(bl.y), int(bl.x)]:
                yield False; return
            if int(bl.hitpoints) * 2 < int(bl.max_hitpoints):   # hurt -> leave it to emergency/heal
                yield False; return
            if _adj_hostile(agent):                              # in a fight -> leave it to fight2
                yield False; return
            if _turns_here(agent) < stuck_cap:
                yield False; return
            if getattr(agent, "_lore_vd_fired_on", None) == lvl.key():
                yield False; return
            # don't skip an untaken UPstair branch entrance the director still wants
            if len(agent.exploration.get_unexplored_stairs(up=True)) > 0:
                yield False; return

            reach = _reachable_downs(agent)
            plan = None
            if reach:
                plan = ('descend', reach)
            else:
                # no reachable downstair: only act if there is genuinely nothing left to explore here
                if agent.exploration._lore_has_frontier():
                    yield False; return
                tool = _digging_tool(agent)
                if tool is None:
                    yield False; return
                plan = ('dig', tool)
        except Exception:
            yield False; return

        yield True
        try:
            import lore_patches as _lp
            agent._lore_vd_fired_on = agent.current_level().key()
            if plan[0] == 'descend':
                _lp._bump("veteran_descent_stair")
                _descend(agent, plan[1])
            else:
                if _dig_down(agent, plan[1]):
                    _lp._bump("veteran_descent_dig")
                else:
                    _lp._bump("veteran_descent_dig_failed")
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [veteran_descent(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_veteran_descent = True
    return ["veteran_descent (intentional descend-reachable-stair / dig-down-when-stuck, > %d turns/level)" % stuck_cap]
