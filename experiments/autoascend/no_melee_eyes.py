"""LORE standalone lever: never melee OR step onto a floating eye (gaze paralysis -> death while frozen).

Grounded (kit10 audit + 2026-07-29 pinned deep sweep): floating-eye paralysis is ~15% of deaths (seeds 3,4,13,17).
AA melees floating eyes on its own, and -- crucially -- the fatal contact is a MOVE, not a fight2 melee: fight2's
get_move_actions (fight_heur.py:344) offers a 'move' onto the eye's adjacent tile, and NetHack auto-bump-attacks
it ("You hit the floating eye! You are frozen by the ..."), then wandering monsters chew the frozen char to death
(up to 127 paralyzed turns). Vetoing only the melee PRIORITY (the first version of this lever) did NOT help --
the char still stepped onto the eye. Unlike a cockatrice, GLOVES do not make eye-melee safe; it is never safe.
Floating eyes are stationary, so refusing to touch one costs nothing (walk around it or kill it at range).

Fix (two prongs, both unconditional -- no oracle, no ranged-gating, unlike no_melee_petrifiers which skips the
veto when the char has no ranged weapon and is why the eye deaths slipped through):
  1. melee_monster_priority -> hugely negative for a floating eye (don't choose to attack it).
  2. get_move_actions -> DROP any move that steps onto a floating-eye tile (kills the bump-attack path).
Standalone, collision-safe (composes with no_melee_petrifiers, which also patches these).
"""
import nle.nethack as nh
from autoascend.combat import fight_heur as _fh
from autoascend.glyph import MON

_EYE = ('floating eye',)  # passive gaze paralyzes on melee/bump contact -> death while frozen


def _is_eye(glyph):
    try:
        if not nh.glyph_is_monster(int(glyph)):
            return False
        name = (MON.permonst(int(glyph)).mname or "").lower()
        return any(e in name for e in _EYE)
    except Exception:
        return False


def _bump(name):
    try:
        import lore_patches as _lp
        _lp._bump(name)
    except Exception:
        pass


def apply():
    if getattr(_fh, "_lore_nomeleeeye", False):
        return ["no_melee_eyes (already applied)"]

    _orig_pri = _fh.melee_monster_priority

    def melee_monster_priority(agent, monsters, monster):
        try:
            _, y, x, mon, _ = monster
            name = (mon.mname or "").lower()
            if any(e in name for e in _EYE):
                return -1000.0
        except Exception:
            pass
        return _orig_pri(agent, monsters, monster)

    _orig_moves = _fh.get_move_actions

    def get_move_actions(agent, dis, move_priority_heatmap):
        ret = _orig_moves(agent, dis, move_priority_heatmap)
        out = []
        for pri, act in ret:
            try:
                _, dy, dx = act
                y, x = int(agent.blstats.y) + dy, int(agent.blstats.x) + dx
                if _is_eye(agent.glyphs[y, x]):
                    _bump("no_melee_eyes_move_blocked")
                    continue
            except Exception:
                pass
            out.append((pri, act))
        return out

    _fh.melee_monster_priority = melee_monster_priority
    _fh.get_move_actions = get_move_actions
    _fh._lore_nomeleeeye = True
    return ["no_melee_eyes (veto melee AND move-onto a floating eye -- gaze paralysis)"]
