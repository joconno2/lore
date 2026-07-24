"""REJECTED 2026-07-23 -- the DEFINITIVE leveling result. v2 fixed v1's bugs (yield-when-adjacent + per-level
cap killed the 4M-fire oscillation; single-step robustness-protected move killed the go_to panic-crash: crash
6->1). It is bounded, safe, descends normally. AND IT STILL FAILS on 60 seeds: XL median 6->6 (UNCHANGED),
combat 28->35, starvation 8->17, total deaths 36->52 (+16). The smoke's XL7-8 was a lucky subset. With every
bug removed, seeking more fights does NOT net-level a fragile char -- it dies/starves as fast as it levels.
This is the 4th leveling approach to fail (gate, un-avoid, seek-v1, seek-v2) and the cleanest proof: leveling
is NOT lever-fixable, it is the weak-equilibrium the greenfield brief names -- fast+strong needs a from-scratch
combat/exploration core, not a monkeypatch. [[lore-veteran-pace-stack]] [[lore-combat-attrition-wall]]

LEVELING at veteran pace, v2 (2026-07-23). seek_xp v1 was CATASTROPHIC (XL 6->4, 4M fires) for a specific
bug, not a dead concept: it preempted ABOVE fight2 and kept firing even when ADJACENT to the target, so it
re-pathed forever and never let fight2 land the kill -> the char oscillated, never killed, never descended.

v2 fixes it: seek ONLY during the APPROACH (target at bfs-distance 2..seek_dist). The instant ANY hostile is
adjacent, yield False so fight2 (+ focus_fire) takes the melee. Plus a hard PER-LEVEL cap (stop seeking after
`cap` fires on a level) so it can never derail the whole game into a seek loop -- once the cap is hit, normal
flow (explore/descent_timer) resumes. Targets stay strictly SAFE: an ISOLATED (no other hostile within 3
tiles), non-tough (not monster_avoid's were/ogre/petrifier/exploder set) monster, only when UNDER-LEVELED
(XL < depth + margin) and HEALTHY (HP high). This is the integrated leveling attempt -- approach winnable XP,
let fight2 kill it, bounded so no derail. If XL rises + DL8/Sokoban recover without combat exploding, it's the
leveling half of veteran pace; if XL stays 6, leveling is genuinely the from-scratch core rewrite.
[[lore-veteran-pace-stack]] [[lore-combat-attrition-wall]]
"""
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy


def adjacent(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1])) == 1

_TOUGH = ("werewolf", "wererat", "werejackal", "ogre", "water demon", "ettin", "cockatrice",
          "chickatrice", "gas spore", "yellow light", "floating eye", "nymph", "elf", "soldier",
          "captain", "lieutenant", "watch")


def _bad(nm):
    nm = (nm or "").lower()
    return any(k in nm for k in _TOUGH)


def apply(margin=3, hp_frac=0.75, seek_dist=7, cap=15):
    if getattr(_gl.GlobalLogic, "_lore_seek_xp2", False):
        return ["seek_xp2 (already applied)"]
    _orig_gs = _gl.GlobalLogic.global_strategy

    def _budget(agent):
        key = agent.current_level().key()
        st = getattr(agent, "_lore_seek2", None)
        if st is None or st[0] != key:
            agent._lore_seek2 = [key, 0]
            st = agent._lore_seek2
        return st

    @Strategy.wrap
    def seek_xp2(agent):
        try:
            bl = agent.blstats
            if int(bl.experience_level) >= int(bl.depth) + margin:
                yield False; return
            if bl.hitpoints < hp_frac * max(1, bl.max_hitpoints):
                yield False; return
            st = _budget(agent)
            if st[1] >= cap:                       # per-level seek budget spent -> resume normal flow
                yield False; return
            py, px = int(bl.y), int(bl.x)
            mons = agent.get_visible_monsters()
            if not mons:
                yield False; return
            # if ANY hostile is already adjacent -> let fight2 fight; never seek over a live melee
            if any(adjacent((m[1], m[2]), (py, px)) for m in mons):
                yield False; return
            dis = agent.bfs()
            cand = None; cbest = seek_dist + 1
            for m in mons:
                my, mx = m[1], m[2]
                if _bad(getattr(m[3], 'mname', '')):
                    continue
                d = dis[my, mx]
                if d < 2 or d > seek_dist:          # only the APPROACH band (not adjacent, not far)
                    continue
                if any(o is not m and max(abs(o[1] - my), abs(o[2] - mx)) <= 3 for o in mons):
                    continue                        # isolated only
                if d < cbest:
                    cbest = d; cand = (my, mx)
            if cand is None:
                yield False; return
        except Exception:
            yield False; return

        yield True
        try:
            import lore_patches as _lp
            _lp._bump("seek_xp2_fire")
            _budget(agent)[1] += 1
        except Exception:
            pass
        try:
            # ONE robustness-protected step toward the target (agent.move routes through the committed
            # monster-on-tile attack fix). go_to's multi-step pathing cyclic-panicked when the monster
            # intercepted (910 panics/game -> crash); a single step per fire can't pile up.
            agent.move(cand[0], cand[1])
        except Exception:
            pass

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [seek_xp2(self.agent)])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_seek_xp2 = True
    return ["seek_xp2 (bounded approach to isolated XP; yields to fight2 when adjacent)"]
