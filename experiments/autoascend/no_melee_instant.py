"""LORE standalone: NEVER melee a floating eye / cockatrice -- HP-independent instadeath.

Grounded in death data (seg stack = base+shop_engrave_guard, 900-929): 2/27 deaths are "...while
frozen by a monster". seg_911 msgs_tail is decisive: "You are beginning to feel hungry. You kill
the coyote! You hit the floating eye! You are frozen by the floating eye's gaze! The housecat
bites!..." -- a FULL-HP char meleed a floating eye, got paralyzed ~10-70 turns, and a housecat
killed it while frozen. Fragility-independent (healthy char), so removing it is net survival.

Root: AA's melee_monster_priority (combat/fight_heur.py:15) DOES penalize floating eye (-110), but
ONLY `if not consider_melee_only_ranged_if_hp_full(agent, monster)` -- i.e. at FULL HP that gate
flips and the penalty is SKIPPED, so AA melees the eye. That heuristic is backwards for a floating
eye: its danger is PARALYSIS, not HP damage, so "full HP => safe to melee the slow monster" is
exactly wrong. Same class: cockatrice/chickatrice (melee-touch petrifies, also HP-independent).
The LORE_NOMELEE oracle-veto is supposed to catch these but it's mock-gated and doesn't reliably
veto -- a deterministic rule needs no LLM: a veteran NEVER melees a floating eye or cockatrice,
period, at any HP.

Fix (CORRECTED): v1 wrapped melee_monster_priority (the fight-target selector) and had ZERO effect
-- nmi_911 was byte-identical to seg_911, still "You hit the floating eye!". The melee comes from
MOVEMENT: AA paths ONTO the eye's tile and stepping onto a monster = attacking it. So the effective
chokepoint is the MOVEMENT heatmap draw_monster_priority_positive (what monster_avoid NaN's for
weres), not melee_monster_priority. Fix: wrap draw_monster_priority_positive to set the eye's tile
priority = NaN (never step onto it) for floating eye / cockatrice / chickatrice -- NO negative
repulsion (they're stationary/harmless-unhit, so just don't step on them; repelling would cause
needless detours). Keep the melee_monster_priority veto too as belt-and-suspenders. Collision-safe
standalone; composes over monster_avoid (both chain to the saved orig).
"""
from autoascend.combat import fight_heur as _fh

_NEVER_MELEE = ("floating eye", "cockatrice", "chickatrice")


def apply():
    if getattr(_fh, "_lore_no_melee_instant", False):
        return ["no_melee_instant (already applied)"]
    _orig_mp = _fh.melee_monster_priority
    _orig_pos = _fh.draw_monster_priority_positive

    def melee_monster_priority(agent, monsters, monster):
        try:
            if monster[3].mname in _NEVER_MELEE:
                return -1000  # belt-and-suspenders: never select these as a melee target
        except Exception:
            pass
        return _orig_mp(agent, monsters, monster)

    def draw_monster_priority_positive(agent, monster, priority, walkable):
        # the effective fix: never step ONTO the tile (stepping on a monster = attacking it).
        try:
            if monster[3].mname in _NEVER_MELEE:
                _, y, x, _, _ = monster
                priority[y, x] = float("nan")  # hard-block movement onto the instadeath monster
                return
        except Exception:
            pass
        return _orig_pos(agent, monster, priority, walkable)

    _fh.melee_monster_priority = melee_monster_priority
    _fh.draw_monster_priority_positive = draw_monster_priority_positive
    _fh._lore_no_melee_instant = True
    return ["no_melee_instant (never step onto/melee floating eye / cockatrice)"]
