"""LORE standalone lever: never melee a cockatrice bare-handed (petrification instadeath).

Grounded (probe_combat): a large share of the fed char's 'combat' deaths are PETRIFICATION
at FULL HP -- "You hit the cockatrice! ... You kill the cockatrice! Your limbs have turned to
stone." AA actively MELEES cockatrices. apply_petrifier_avoidance only repels MOVEMENT
(heatmap), it does NOT stop the melee attack when a cockatrice is adjacent, and
fight_heur.melee_monster_priority gives cockatrice a POSITIVE priority (it is NOT in
ONLY_RANGED_SLOW_MONSTERS). So a cockatrice that approaches / corners the char gets meleed
bare-handed -> the char touches the corpse it just made -> petrifies.

Fix (in-flow, in the combat decision): make melee_monster_priority hugely negative for
cockatrice/chickatrice when the char is BARE-HANDED (with gloves, meleeing is safe). AA then
uses ranged / Elbereth / flees (cockatrices are slow) instead of trading its life. Standalone
module (collision-safe, like excalibur_fix.py / hp_discipline.py). Import and call apply().
"""
from autoascend.combat import fight_heur as _fh

_PET = ('cockatrice', 'chickatrice')


def apply():
    if getattr(_fh, "_lore_nomeleepet", False):
        return ["no_melee_petrifiers (already applied)"]
    _orig = _fh.melee_monster_priority

    def melee_monster_priority(agent, monsters, monster):
        try:
            _, y, x, mon, _ = monster
            name = (mon.mname or "").lower()
            if any(p in name for p in _PET):
                # You petrify from the KILL only when striking with BARE HANDS. A wielded weapon
                # (Excalibur!) OR worn gloves makes melee safe. The old check looked at gloves only,
                # so a weapon-wielding char was wrongly forbidden from killing a slow cockatrice --
                # it got cornered and stoned instead (the #1 petrif-death cause on equipped runs).
                main = getattr(agent.inventory.items, "main_hand", None)
                gloves = getattr(agent.inventory.items, "gloves", None)
                if main is None and gloves is None:   # truly bare-handed -> would petrify; never melee
                    try:
                        import lore_patches as _lp
                        _lp._bump("no_melee_petrifier")
                    except Exception:
                        pass
                    return -1000.0
        except Exception:
            pass
        return _orig(agent, monsters, monster)

    _fh.melee_monster_priority = melee_monster_priority
    _fh._lore_nomeleepet = True
    return ["no_melee_petrifiers (bare-handed cockatrice)"]
