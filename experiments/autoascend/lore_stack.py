"""LORE recommended stack -- one canonical apply() so eval runs can't silently omit a lever.

The committed LORE early-game levers are standalone modules that each eval script composes BY HAND
(`import x; x.apply()`), which has already caused the omit-a-lever error class (batches that dropped
SOKOPATCH/SOKOFIX and desynced). This module codifies the ONE recommended composition so a run is
reproducible and complete. Purely additive: it only imports + applies the committed standalone
levers; it does NOT modify aa_profile / lore_patches / any shared code.

TWO PARTS to a full LORE run (this helper covers only part 2):
  1. ENV-FLAG levers, applied by aa_profile.py from environment variables -- set these at process
     launch (they are NOT importable module applies):
        LORE_UNSTICK LORE_NOMELEE LORE_CRASHREC LORE_POISONWIS LORE_ANTISTUCK
        LORE_SOKOPATCH LORE_SOKOFIX LORE_EATFRESH LORE_EXCAL   (+ LORE_ROLE, LORE_MAXTURN)
  2. STANDALONE levers (this module) -- call apply_standalone() AFTER the env-flag levers are up.

Order matters only in that monster_avoid / shop_engrave_guard wrap fight_heur draw/priority funcs
and threat_combat injects a global_strategy preempt; all chain to their saved originals, so the
apply order below is the validated one. Mines-first (do NOT set LORE_SOKOFIRST) per the veteran
default. See memory lore-into-sokoban-strong for the A/B provenance of each.

Committed levers included (commit):
  safe_eat            (f9be9f8) -- don't eat a corpse while a hostile is adjacent
  no_kick_shop        (aac3eef) -- only kick a LOCKED door (never a shop door)
  threat_combat       (4bc66b5) -- crit-HP flail fix: fight2 if adjacent-weak, else Elbereth
  monster_avoid       (5eae967) -- heatmap-repel the narrow unbeatable-killer set (weres/ogre/...)
  shop_engrave_guard  (f257577) -- don't engrave-ID wands while a shopkeeper is visible

NOT included (documented reverts/dead-ends -- do NOT re-add): no_melee_instant (reverted f7ce35f,
sub-noise + cockatrice regression), elbereth_rest, food_reserve, stoning_cure, prayer_gate,
corridor_positioning, safe_eat_smart.
"""

_APPLIED = {"v": False}


def apply_standalone():
    """Apply the committed standalone levers in the validated order. Idempotent."""
    if _APPLIED["v"]:
        return ["lore_stack (already applied)"]
    out = []
    import monster_avoid
    import safe_eat
    import no_kick_shop
    import threat_combat
    import shop_engrave_guard
    # apply order: avoidance heatmap first, then eat/shop gates, then combat preempt, then the
    # shop engrave guard (wraps the same fight_heur funcs monster_avoid does, chaining to orig).
    out += monster_avoid.apply()
    out += safe_eat.apply()
    out += no_kick_shop.apply()
    out += threat_combat.apply()
    out += shop_engrave_guard.apply()
    _APPLIED["v"] = True
    return out


# Back-compat alias.
def apply():
    return apply_standalone()
