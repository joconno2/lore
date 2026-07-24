"""EARLY-GAME REBUILD (2026-07-24, Jim: "rebuild the early game"). AA plays the early game passively -> it
stays XL5-6 at DL5 (veteran XL8-10), arrives under-leveled, dies. Piecemeal XP levers all failed because they
were preempts fighting AA's flow. This is the early game's PRIMARY behavior: on each shallow level, CLEAR it
for XP before descending -- what a veteran does to be strong enough for depth.

Behavior (a high-priority preempt, active only in the early game -- depth <= max_depth): while UNDER-LEVELED
for the current depth (XL < xl_target(depth)) and HEALTHY (HP high) and not in a shop, hunt the level's
monsters for XP:
  - pick the nearest bfs-reachable hostile that is WINNABLE (not monster_avoid's tough set, not a petrifier/
    exploder, and either isolated OR we out-level it) -- never walk into a group we can't take;
  - step toward it ONE robustness-protected step at a time (agent.move routes through the committed
    monster-on-tile attack fix -> no go_to cyclic-panic, no live-lock/zombie); when adjacent, yield so fight2
    (+ focus_fire) makes the kill;
  - stop when leveled enough, no winnable target remains, HP drops (emergency stack takes over), or a per-level
    fight budget is spent (never farm forever). Then AA's normal descent runs and takes the now-STRONGER char
    down. xl_target ramps with depth (DL1->XL3, DL3->XL6, DL5->XL8) toward veteran pace.
This composes on the committed stack (focus_fire kills faster, emergency_pray/low_hp_emergency survive). It is
the LEVELING half of the early game; descent_timer/AA handle the pacing half. [[lore-veteran-pace-stack]]
[[lore-kit-gated-by-survival]]
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.glyph import Hunger
from autoascend.level import Level

_TOUGH = ("werewolf", "wererat", "werejackal", "ogre", "water demon", "ettin", "cockatrice",
          "chickatrice", "gas spore", "yellow light", "floating eye", "nymph")


def _xl_target(depth):
    # ramp toward veteran pace: ~1.5x depth, capped
    return min(3 + int(1.4 * max(0, depth - 1)), 12)


def apply(max_depth=7, hp_frac=0.7, cap=60):
    if getattr(_gl.GlobalLogic, "_lore_earlygame", False):
        return ["early_game (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    def _budget(agent):
        key = agent.current_level().key()
        st = getattr(agent, "_lore_eg", None)
        if st is None or st[0] != key:
            agent._lore_eg = [key, 0]; st = agent._lore_eg
        return st

    def _winnable(agent, m, py, px, my_xl):
        try:
            nm = (getattr(m[3], 'mname', '') or '').lower()
            if any(k in nm for k in _TOUGH):
                return False
            mons = agent.get_visible_monsters()
            # isolated (no other hostile within 2 of it) OR we clearly out-level it
            near = sum(1 for o in mons if o is not m and max(abs(o[1] - m[1]), abs(o[2] - m[2])) <= 2)
            return near == 0 or my_xl >= 6
        except Exception:
            return False

    @Strategy.wrap
    def early_game(agent):
        try:
            bl = agent.blstats
            if int(bl.depth) > max_depth:
                yield False; return
            if int(bl.experience_level) >= _xl_target(int(bl.depth)):
                yield False; return           # leveled enough for this depth -> descend
            if bl.hitpoints < hp_frac * max(1, bl.max_hitpoints):
                yield False; return           # hurt -> emergency stack / descend
            if int(bl.hunger_state) >= int(Hunger.HUNGRY):
                yield False; return           # hungry -> STOP farming, descend/eat (farming must not starve)
            lvl = agent.current_level()
            # farm ONLY in the Dungeons of Doom -- Mines monsters are gnomes/dwarves (kin -> cannibalism ->
            # XP with no food -> starvation for a dwarf-Val). DoD corpses (newt/jackal/etc.) are edible.
            if lvl.dungeon_number != Level.DUNGEONS_OF_DOOM:
                yield False; return
            if lvl.shop_interior[int(bl.y), int(bl.x)]:
                yield False; return
            st = _budget(agent)
            if st[1] >= cap:
                yield False; return           # per-level fight budget spent
            py, px = int(bl.y), int(bl.x)
            mons = agent.get_visible_monsters()
            if not mons:
                yield False; return
            # if a hostile is already adjacent -> let fight2 fight it (never seek over a live melee)
            if any(max(abs(m[1] - py), abs(m[2] - px)) == 1 for m in mons):
                yield False; return
            dis = agent.bfs()
            best = None; bd = 1e9
            for m in mons:
                d = dis[m[1], m[2]]
                if d == -1 or d < 1 or d > 6:      # only CLOSE monsters -> less walking = less food burn
                    continue
                if not _winnable(agent, m, py, px, int(bl.experience_level)):
                    continue
                if d < bd:
                    bd = d; best = (m[1], m[2])
            if best is None:
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            import lore_patches as _lp
            _lp._bump("early_game_fire")
            _budget(agent)[1] += 1
        except Exception:
            pass
        try:
            # EAT our kills before they rot (the farming-starvation cause: "starves amid its own kills").
            # eat_corpses_from_ground moves to + eats a nearby fresh edible corpse; only when not full.
            ate = False
            if getattr(agent.current_level(), "corpses_to_eat", None):
                try:
                    ate = bool(agent.eat_corpses_from_ground(only_below_me=False))
                except Exception:
                    ate = False
            if not ate:
                agent.move(best[0], best[1])       # ONE robustness-protected step toward the XP
        except Exception:
            try:
                agent.move(best[0], best[1])
            except Exception:
                pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [early_game(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_earlygame = True
    return ["early_game (clear early levels for XP before descending -- level up)"]
