"""CANONICAL LORE STACK (2026-07-24 QA pass). THE single source of truth for "the committed stack". Every
instrument (death forensics, gear probe, QA runner, A/B eval) MUST build the stack through here, so an ad-hoc
probe can never silently drift from the real stack again -- the two instrument bugs that wrecked a day of
analysis were exactly this (death_log ran RANDOM roles because it skipped character=, and ran a CRIPPLED stack
because it never applied the LORE_* env-flag levers). apply_full_stack() forces the role env, applies the exact
committed stack in the exact order aa_profile+ab_all use, applies any extra levers under test, and RETURNS the
list of applied lever names so callers can ASSERT completeness.

Use: set env BEFORE gym.make, and pass character='Val-Dwa-Fem-Law' to gym.make separately (this module only
handles the LEVER stack, not env creation -- the runner does that).
"""
import os

# the committed stack, in order. (module_name, apply_callable_name_or_None-for-plain-.apply())
_STANDALONES_LOOP = [
    "monster_avoid", "safe_eat", "no_kick_shop", "threat_combat", "shop_engrave_guard",
    "excalibur_fix", "no_melee_petrifiers", "no_melee_eyes", "hp_discipline",
]
_STANDALONES_APPLY = [
    "no_unknown_cloak", "wear_now", "grab_mithril", "soko_no_dig", "soko_clear_monsters",
    "swarm_chokepoint", "excalibur_route", "emergency_pray", "low_hp_emergency", "food_planner",
    "descent_timer", "focus_fire", "corridor_fight", "wear_safe",
    "wear_loop_fix", "enhance_unstick", "move_poly_tolerant",   # QA-pass frozen-turn hang fixes (2026-07-24)
    "poly_wait_priority",   # werejackal fight/eat thrash -> wait out polymorph
    "veteran_descent",      # intentional descend-reachable-stair / dig-down when stuck (fixes no-descent)
    "container_loop_fix",   # empty-container check frozen-loop (deep QA pass, seed 14)
    "move_attack_blocker",  # attack a hostile blocking the path -> kills the cyclic-panic crash (seed 21)
]
# lore_patches env-flag levers, in order; apply_antistuck LAST so it is the OUTERMOST handle_exception.
_LORE_PATCHES = [
    "apply_wear_body_upgrade",      # LORE_WEARBODY
    "apply_unstick_dl1",            # LORE_UNSTICK
    "apply_crash_recovery",         # LORE_CRASHREC
    "apply",                        # LORE_SOKOPATCH (sokoban solver desync -> graceful abandon)
    "apply_sokoban_fix",            # LORE_SOKOFIX
    "apply_petrifier_avoidance",    # LORE_NOMELEE
    "apply_poison_wisdom",          # LORE_POISONWIS
    "apply_eat_fresh",              # LORE_EATFRESH
    "apply_antistuck",              # LORE_ANTISTUCK (LAST)
]
ROLE = "Val-Dwa-Fem-Law"


def set_env():
    os.environ["LORE_ROLE"] = ROLE
    os.environ.setdefault("LORE_MAXTURN", "50000")
    for k in ("LORE_UNSTICK", "LORE_NOMELEE", "LORE_CRASHREC", "LORE_POISONWIS", "LORE_ANTISTUCK",
              "LORE_SOKOPATCH", "LORE_SOKOFIX", "LORE_EATFRESH", "LORE_EXCAL"):
        os.environ[k] = "1"


def apply_full_stack(extra_levers=(), verbose=False):
    """Apply the canonical committed stack + any extra levers under test. Returns the flat list of applied
    lever descriptions. Raises RuntimeError if any expected component is missing (completeness assertion)."""
    set_env()
    applied = []
    missing = []

    # excalibur_fix / no_melee_petrifiers etc. are applied both via the standalone module AND via lore_patches
    # env-flags in the real stack; we mirror that (idempotency guards in the modules make double-applies safe).
    import importlib
    for name in _STANDALONES_LOOP + _STANDALONES_APPLY:
        try:
            mod = importlib.import_module(name)
            out = mod.apply()
            applied += (out if isinstance(out, list) else [str(out)])
        except Exception as e:
            missing.append(f"{name}: {e!r}")

    try:
        import lore_patches as _lp
        for fn in _LORE_PATCHES:
            try:
                out = getattr(_lp, fn)()
                applied += (out if isinstance(out, list) else [str(out)])
            except Exception as e:
                missing.append(f"lore_patches.{fn}: {e!r}")
    except Exception as e:
        missing.append(f"lore_patches import: {e!r}")

    for lv in extra_levers:
        try:
            mod = importlib.import_module(lv)
            out = mod.apply()
            applied += (out if isinstance(out, list) else [str(out)])
        except Exception as e:
            missing.append(f"EXTRA {lv}: {e!r}")

    if missing:
        raise RuntimeError("apply_full_stack INCOMPLETE -- these failed to apply: " + " | ".join(missing))
    if verbose:
        for a in applied:
            print("  applied:", a)
    return applied


# the expected minimum number of applied components -- a cheap completeness sanity check for callers.
EXPECTED_MIN = len(_STANDALONES_LOOP) + len(_STANDALONES_APPLY) + len(_LORE_PATCHES) - 1
