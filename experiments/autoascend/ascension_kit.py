"""ASCENSION KIT -- build the perfect kit at expert pace, a driving goal (audit = kit_audit.py).

Non-negotiable (Jim 2026-07-15): all intrinsics AND items, eating whatever is needed. KB-referenced
(data/wiki/pages): TELEPATHY = eating a floating-eye corpse is 100% (never melee it -- paralysis
gaze; throw daggers, then eat). RESISTANCES = per-eat chance from corpses that resist that element
(mresists & MR_x); prefer SAFE non-poisonous conveyers (cave spider 7%, centipede 13%); poisonous
ones only at high HP (unicorn horn negates the Str-drain, a later kit item). Base AA refuses all
poisonous corpses so it never builds these.
"""
import nle.nethack as nh
from autoascend import global_logic as _gl
from autoascend.strategy import Strategy
from autoascend.glyph import MON
from autoascend.glyph import monflag as _mf
from autoascend.item import flatten_items

import os
_TRACE = os.environ.get("LORE_KIT_TRACE") == "1"
_MR = {"poison": _mf.MR_POISON, "fire": _mf.MR_FIRE, "cold": _mf.MR_COLD,
       "shock": _mf.MR_ELEC, "sleep": _mf.MR_SLEEP}
# Exact gain messages from the KB (data/wiki/pages/*resistance*). Detected off agent.message to
# track what we've actually acquired.
_GAIN = [("feel healthy", "poison"), ("especially healthy", "poison"),
         ("momentary chill", "fire"), ("full of hot air", "cold"),
         ("wide awake", "sleep"),
         ("currently feels amplified", "shock"), ("grounded in reality", "shock"),
         ("strange mental acuity", "telepathy"), ("mind is clear", "telepathy")]


def _have(agent):
    return getattr(agent, "_lore_intr", None) or set()


def _note(agent, msg):
    s = str(msg).lower()
    got = getattr(agent, "_lore_intr", None)
    if got is None:
        got = agent._lore_intr = set()
    for phrase, key in _GAIN:
        if phrase in s:
            got.add(key)


def _conveys(monster_id):
    """What eating this monster's corpse actually grants. Uses permonst.mconveys -- the game's own
    conveyance mask (KB-verified: gelatinous cube mconveys=0x17 = fire|cold|sleep|shock, correctly
    EXCLUDING the poison/acid/stone it merely resists). Telepathy is the special eye/flayer case."""
    out = set()
    try:
        pm = MON.permonst(monster_id)
        conv = getattr(pm, "mconveys", 0)
        for key, flag in _MR.items():
            if conv & flag:
                out.add(key)
        nm = (pm.mname or "").lower()
        if "floating eye" in nm or "mind flayer" in nm:
            out.add("telepathy")
    except Exception:
        pass
    return out


# Classes with a passive counterattack (elemental/acid) or that split when hit -- eat their corpse
# if it's lying there, but NEVER melee-hunt them. Name-matched off the KB conveyer tables.
# "eye" covers floating eye (melee = gaze paralysis death -- telepathy comes from the THROW-hunt).
_NO_MELEE = ("mold", "jelly", "pudding", "ooze", "cube", "blob", "fungus", "lichen", "eye")


def _unsafe(agent, monster_id):
    try:
        pm = MON.permonst(monster_id)
        name = (pm.mname or "").lower()
        if "cockatrice" in name or "chickatrice" in name or "medusa" in name:
            return True
        if pm.mflags1 & MON.M1_ACID:
            return True
        if pm.mflags2 & MON.M2_WERE:
            return True
        if (pm.mflags1 & MON.M1_POIS) and "poison" not in _have(agent) and agent.blstats.hitpoints < 18:
            return True
    except Exception:
        return True
    return False


def apply():
    if getattr(_gl.GlobalLogic, "_lore_ascension_kit", False):
        return ["ascension_kit (already applied)"]

    @Strategy.wrap
    def hunt_floating_eye(agent):
        # Gate behind the XL5 fountain-dip: the early preempt stole the Excalibur window (32->17%).
        if agent.blstats.experience_level < 6 or "telepathy" in _have(agent):
            yield False
            return
        eye = None
        try:
            cy, cx = int(agent.blstats.y), int(agent.blstats.x)
            walk = agent.current_level().walkable
            for m in agent.get_visible_monsters():
                if "floating eye" not in (m[3].mname or "").lower():
                    continue
                ey, ex = int(m[1]), int(m[2])
                dy, dx = ey - cy, ex - cx
                if dy == 0 and dx == 0:
                    continue
                if not (dy == 0 or dx == 0 or abs(dy) == abs(dx)):
                    continue
                sy, sx = (dy > 0) - (dy < 0), (dx > 0) - (dx < 0)
                yy, xx, ok = cy + sy, cx + sx, True
                while (yy, xx) != (ey, ex):
                    if not walk[yy, xx]:
                        ok = False
                        break
                    yy, xx = yy + sy, xx + sx
                if ok:
                    eye = (sy, sx)
                    break
        except Exception:
            eye = None
        if eye is None:
            yield False
            return
        dagger = None
        try:
            for it in flatten_items(agent.inventory.items):
                if it.is_thrown_projectile() and not it.equipped:
                    dagger = it
                    break
        except Exception:
            pass
        if dagger is None:
            yield False
            return
        yield True
        try:
            agent.fire(dagger, eye)
        except Exception:
            pass

    @Strategy.wrap
    def pursue_intrinsics(agent):
        # Actively GO GET the intrinsics (Jim: work harder than eating what's under the foot).
        # (1) walk to ANY reachable safe conveyer corpse on the level, no distance cap; (2) if none,
        # hunt a safe LIVE conveyer -- close on it so AA's combat kills it and drops a corpse.
        _note(agent, agent.message)
        want = (set(_MR.keys()) | {"telepathy"}) - _have(agent)
        if not want:
            yield False
            return
        cy, cx = int(agent.blstats.y), int(agent.blstats.x)
        try:
            hp = agent.blstats.hitpoints
            mhp = max(1, agent.blstats.max_hitpoints)
        except Exception:
            hp, mhp = 1, 1

        # ---- (1) reachable conveyer corpse, nearest-first ----
        # Cap the walk: crossing the whole level to a corpse exposed the char (paired A/B: the
        # unbounded hunt added +12 combat deaths). A conveyer worth eating is usually one we just
        # made; don't traverse into danger for a distant one.
        CORPSE_REACH = 14
        corpse = None
        try:
            level = agent.current_level()
            dis = agent.bfs()
            best = None
            for (y, x), mapping in list(level.corpses_to_eat.items()):
                if dis[y, x] == -1 or dis[y, x] > CORPSE_REACH or level.shop[y, x]:
                    continue
                for monster_id, age in mapping.items():
                    if (agent.blstats.time - age) > 40:
                        continue
                    conv = _conveys(monster_id) & want
                    if not conv or _unsafe(agent, monster_id):
                        continue
                    try:
                        pm = MON.permonst(monster_id)
                        poisonous = bool(pm.mflags1 & MON.M1_POIS)
                        mlvl = int(pm.mlevel)
                    except Exception:
                        poisonous, mlvl = True, 0
                    # per-eat conveyance is a CHANCE that scales with monster level (KB): eat the
                    # highest-level SAFE conveyer first (best odds, and cubes convey 4 at once),
                    # poisonous corpses last (they cost HP/Str until we hold poison res).
                    if "telepathy" in conv:
                        tier = 0
                    elif not poisonous:
                        tier = 1
                    else:
                        tier = 2
                    score = (tier, -mlvl, int(dis[y, x]))
                    if best is None or score < best[0]:
                        best = (score, y, x, monster_id)
            if best is not None:
                corpse = best
        except Exception:
            corpse = None

        if corpse is not None:
            yield True
            try:
                _, ty, tx, monster_id = corpse
                if _TRACE:
                    import sys
                    print("KIT eat-target %s want=%s" % (MON.permonst(monster_id).mname, sorted(want)), file=sys.stderr)
                if (ty, tx) != (cy, cx):
                    agent.go_to(ty, tx)
                for item in agent.inventory.items_below_me:
                    if item.is_corpse() and item.monster_id == monster_id:
                        agent.inventory.eat(item)
                        if _TRACE:
                            import sys
                            print("KIT ate %s msg=%r" % (MON.permonst(monster_id).mname, str(agent.message)[:60]), file=sys.stderr)
                        break
                _note(agent, agent.message)
            except Exception:
                pass
            return

        # ---- (2) hunt a safe live conveyer (short leash, big HP buffer, no nearby threats) ----
        if hp < 0.7 * mhp:
            yield False
            return
        prey = None
        try:
            mons = agent.get_visible_monsters()
            # don't hunt if ANYTHING hostile is close -- the char is already in a fight or about to be.
            if any(m[0] <= 3 for m in mons):
                yield False
                return
            for dist, my, mx, pm, glyph in mons:
                if dist <= 0 or dist > 8:
                    continue
                nm = (getattr(pm, "mname", "") or "").lower()
                if any(w in nm for w in _NO_MELEE):
                    continue
                if getattr(pm, "mlevel", 99) > 6:
                    continue
                try:
                    mid = MON.id_from_name(pm.mname)
                except Exception:
                    continue
                if not (_conveys(mid) & want) or _unsafe(agent, mid):
                    continue
                mlvl = int(getattr(pm, "mlevel", 0))
                key = (-mlvl, dist)  # prefer the higher-level conveyer (better odds), then nearer
                if prey is None or key < prey[0]:
                    prey = (key, my, mx, dist)
        except Exception:
            prey = None
        if prey is None:
            yield False
            return
        yield True
        try:
            _, my, mx, pdist = prey
            if _TRACE:
                import sys
                print("KIT hunt-live want=%s dist=%d" % (sorted(want), pdist), file=sys.stderr)
            if abs(my - cy) <= 1 and abs(mx - cx) <= 1:
                agent.melee_attack(my, mx)
            else:
                agent.go_to(my, mx, stop_one_before=True)
        except Exception:
            pass

    _orig_gs = _gl.GlobalLogic.global_strategy

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [
            hunt_floating_eye(self.agent).every(3),
            pursue_intrinsics(self.agent).every(6),
        ])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_ascension_kit = True
    return ["ascension_kit (hunt floating-eye telepathy + eat safe conveyers)"]
