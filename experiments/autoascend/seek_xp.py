"""REJECTED 2026-07-23 -- CATASTROPHIC. A/B on the pace stack: XL median 6->4 (WORSE), DL8 8->1, Mines 39->26,
and 4,075,190 fires (~68k/game) -- the char gets STUCK oscillating toward monsters (the seek preempt re-fires
above fight2 before fight2 can engage), never killing or descending. Safe XP-seeking derails the char worse
than nothing. This is the 3rd leveling lever to fail (after XP-gate and un-avoid); XL is stuck <=6 no matter
what. Leveling is NOT lever-fixable -- it is the greenfield execution rewrite ([[lore-veteran-pace-stack]]).

LEVELING at veteran pace (2026-07-23). The veteran-pace stack (descent_timer+focus_fire) cured starvation
but under-levels the char (XL median 6 at depth 5 vs veteran ~10) -> it dies to combat shallow, DL8/Sokoban
reach regressed ([[lore-veteran-pace-stack]]). Leveling can't be gated (no monsters to wait for) or un-avoided
(not the brake); XL is stuck because AA is combat-LIGHT (~3% of turns fighting) -- it fights only what wanders
into range, never SEEKS XP. Even baseline dawdle tops out at XL7.

"Hunt for XP" backfired historically (force-fight lethal) -- but that was BEFORE the safety stack (focus_fire
kills faster, emergency_pray + low_hp_emergency survive crises). This re-tests bounded, SAFE XP-seeking with
that stack in place: when UNDER-LEVELED (XL < depth + margin) and HEALTHY (HP high), path toward the nearest
ISOLATED, non-tough hostile so fight2 engages and kills it for XP. Strictly bounded:
  - only an ISOLATED target (no other hostile within 3 tiles of it) -> never walks into a group (the surround
    death we can't fix by movement, [[lore-combat-attrition-wall]]);
  - never a tough monster (monster_avoid's were/ogre/etc. set) or a petrifier/exploder;
  - only within seek_dist tiles (no cross-level trek), only on the current level;
  - HP > hp_frac and XL < depth + margin -- stops seeking once leveled or hurt.
fight2 + focus_fire do the actual kill; this only supplies the APPROACH. A preempt below the emergency levers.
[[lore-kit-gated-by-survival]]
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy

_TOUGH = ("werewolf", "wererat", "werejackal", "ogre", "water demon", "ettin", "cockatrice",
          "chickatrice", "gas spore", "yellow light", "floating eye", "nymph", "elf", "soldier",
          "captain", "lieutenant")


def _bad(nm):
    nm = (nm or "").lower()
    return any(k in nm for k in _TOUGH)


def apply(margin=3, hp_frac=0.75, seek_dist=12):
    if getattr(_gl.GlobalLogic, "_lore_seek_xp", False):
        return ["seek_xp (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    @Strategy.wrap
    def seek_xp(agent):
        try:
            bl = agent.blstats
            if int(bl.experience_level) >= int(bl.depth) + margin:
                yield False; return   # leveled enough for this depth
            if bl.hitpoints < hp_frac * max(1, bl.max_hitpoints):
                yield False; return   # hurt -> don't go looking for a fight
            mons = agent.get_visible_monsters()
            if not mons:
                yield False; return
            dis = agent.bfs()
            cand = None; cbest = seek_dist + 1
            for m in mons:
                d, my, mx = m[0], m[1], m[2]
                nm = getattr(m[3], 'mname', '')
                if _bad(nm):
                    continue
                if dis[my, mx] == -1 or dis[my, mx] > seek_dist:
                    continue
                # isolated? no OTHER hostile within 3 tiles of this one
                if any(o is not m and max(abs(o[1] - my), abs(o[2] - mx)) <= 3 for o in mons):
                    continue
                if dis[my, mx] < cbest:
                    cbest = dis[my, mx]; cand = (my, mx)
            if cand is None:
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            import lore_patches as _lp
            _lp._bump("seek_xp_fire")
        except Exception:
            pass
        try:
            # approach to within fight2's engage range; fight2 (+ focus_fire) takes the kill
            agent.go_to(cand[0], cand[1], stop_one_before=True)
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [seek_xp(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_seek_xp = True
    return ["seek_xp (approach isolated weak monsters for XP when under-leveled + healthy)"]
