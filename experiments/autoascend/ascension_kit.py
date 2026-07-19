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

_MR = {"poison": _mf.MR_POISON, "fire": _mf.MR_FIRE, "cold": _mf.MR_COLD,
       "shock": _mf.MR_ELEC, "sleep": _mf.MR_SLEEP}
_GAIN = [("feel healthy", "poison"), ("especially healthy", "poison"),
         ("momentary chill", "fire"), ("full of hot air", "cold"),
         ("wide awake", "sleep"), ("shock", "shock"),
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
    out = set()
    try:
        pm = MON.permonst(monster_id)
        mr = getattr(pm, "mresists", 0)
        for key, flag in _MR.items():
            if mr & flag:
                out.add(key)
        if "floating eye" in (pm.mname or "").lower() or "mind flayer" in (pm.mname or "").lower():
            out.add("telepathy")
    except Exception:
        pass
    return out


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
    def eat_for_intrinsics(agent):
        _note(agent, agent.message)
        # Gate behind the XL5 fountain-dip; wandering to corpses cost Excalibur (32->17%).
        if agent.blstats.experience_level < 6:
            yield False
            return
        want = (set(_MR.keys()) | {"telepathy"}) - _have(agent)
        if not want:
            yield False
            return
        target = None
        try:
            level = agent.current_level()
            dis = agent.bfs()
            best = None
            for (y, x), mapping in list(level.corpses_to_eat.items()):
                if dis[y, x] == -1 or level.shop[y, x]:
                    continue
                for monster_id, age in mapping.items():
                    if (agent.blstats.time - age) > 30:
                        continue
                    conv = _conveys(monster_id) & want
                    if not conv or _unsafe(agent, monster_id):
                        continue
                    try:
                        pm = MON.permonst(monster_id)
                        lvl, poisonous = pm.mlevel, bool(pm.mflags1 & MON.M1_POIS)
                    except Exception:
                        lvl, poisonous = 0, True
                    is_telep = "telepathy" in conv
                    if not is_telep and lvl < 3:
                        continue
                    d = dis[y, x]
                    if is_telep:
                        tier = 0
                    elif not poisonous:
                        if d > 8:
                            continue
                        tier = 1
                    else:
                        if d > 3:
                            continue
                        tier = 2
                    score = (tier, d)
                    if best is None or score < best[0]:
                        best = (score, y, x, monster_id)
            if best is not None:
                target = best
        except Exception:
            target = None
        if target is None:
            yield False
            return
        yield True
        try:
            _, ty, tx, monster_id = target
            if (ty, tx) != (agent.blstats.y, agent.blstats.x):
                agent.go_to(ty, tx)
            for item in agent.inventory.items_below_me:
                if item.is_corpse() and item.monster_id == monster_id:
                    agent.inventory.eat(item)
                    break
            _note(agent, agent.message)
        except Exception:
            pass

    _orig_gs = _gl.GlobalLogic.global_strategy

    def patched_gs(self):
        return _orig_gs(self).preempt(self.agent, [
            hunt_floating_eye(self.agent).every(3),
            eat_for_intrinsics(self.agent).every(8),
        ])

    _gl.GlobalLogic.global_strategy = patched_gs
    _gl.GlobalLogic._lore_ascension_kit = True
    return ["ascension_kit (hunt floating-eye telepathy + eat safe conveyers)"]
