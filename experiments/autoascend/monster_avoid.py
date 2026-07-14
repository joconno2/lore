"""LORE standalone: AVOID dangerous monsters at the PATHING level (path around, don't engage).

New angle (the fight/flee DECISION space is exhausted -- threat_combat is the ceiling; force-fight,
flee-crit, flee-early, rest all failed). The residual deaths are being OUT-MATCHED by tough monsters
(werewolf/ogre/water-demon) the char can't beat or outrun once ADJACENT. But a veteran never gets
adjacent -- it PATHS AROUND them. AA already does this for petrifiers (apply_petrifier_avoidance
rewrites the movement heatmap to repel from cockatrices/floating-eyes; the comment notes fleeing
works because the player, speed 12, outruns them). Ogre is speed 10 (<12, avoidable); werewolf/
wererat/water-demon are speed 12 (avoidable if not cornered). Avoiding a werewolf prevents BOTH its
damage AND the lycanthropy transform.

Fix: extend the same heatmap-repulsion to is_dangerous_monster (AA's own tough-monster class), so
the char prefers paths away from them and engages only when there's no room. Composes on top of
petrifier_avoidance (wraps the already-patched draw_* functions). If it over-avoids (strands the
char in the monster-dense Mines), the A/B on Minetown/Sokoban reach will show it.
"""
from autoascend.combat import fight_heur as _fh
from autoascend.combat import movement_priority as _mp

_applied = {"v": False}

# NARROW set: only the specific unbeatable/costly killers, NOT all dangerous monsters.
# is_dangerous_monster (v1) cut were-deaths 5->1 but over-avoided -> stranded the char
# (combat 15->18, minetown 10->7). Avoid ONLY: weres (lycanthropy transform) + genuinely
# tough damage-dealers the char loses to. The char BEATS ordinary tough monsters with
# Excalibur, so avoiding them just tanks progression.
_AVOID = ("werewolf", "wererat", "werejackal", "ogre", "water demon", "ettin",
          "cockatrice", "chickatrice")  # cockatrice/chickatrice belt-and-suspenders


def _dangerous(monster):
    try:
        name = (monster[3].mname or "").lower()
        return any(k in name for k in _AVOID)
    except Exception:
        return False


def apply():
    if _applied["v"]:
        return ["monster_avoid (already applied)"]
    orig_pos = _fh.draw_monster_priority_positive
    orig_neg = _fh.draw_monster_priority_negative

    def pos(agent, monster, priority, walkable):
        try:
            if _dangerous(monster):
                _, y, x, mon, _ = monster
                priority[y, x] = float("nan")  # never step onto a dangerous monster's tile
                try:
                    if len(agent.inventory.get_ranged_combinations()):
                        _mp._draw_ranged(priority, y, x, 2, walkable, radius=7, operation="max")
                except Exception:
                    pass
                return
        except Exception:
            pass
        return orig_pos(agent, monster, priority, walkable)

    def neg(agent, monster, priority, walkable):
        try:
            if _dangerous(monster):
                _, y, x, mon, _ = monster
                _mp._draw_around(priority, y, x, -10, radius=1)
                _mp._draw_around(priority, y, x, -6, radius=2)
                _mp._draw_around(priority, y, x, -3, radius=3)
                return
        except Exception:
            pass
        return orig_neg(agent, monster, priority, walkable)

    _fh.draw_monster_priority_positive = pos
    _fh.draw_monster_priority_negative = neg
    _applied["v"] = True
    return ["monster_avoid (heatmap-repel dangerous monsters -> path around)"]
