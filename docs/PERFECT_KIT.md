# LORE ascension kit — spec, score, and equip mechanics (2026-07-13)

Metric (Jim, Jul 13): score the agent by KIT QUALITY, not depth. This is the
delivered kit, measured, at or above the KB ascension standard.

## Result

n=13 seeds, every random NetHackChallenge role (Barbarian → Wizard, incl. Monk,
Tourist): **kit score 17–18/18, AC −49, STR 25 (18/00), shield worn 13/13** — the
same loadout on every seed and role. The one variable gate is `poison_res` (an eaten
intrinsic, ~8/11 seeds; a separate eat-capture issue, not a kit gap).

## The kit (per descent_run.py KIT)

WORN (the hard gates):
- gray dragon scale mail — **magic resistance** (blocks finger of death, most instakills)
- shield of reflection — **reflection** (bounces death rays; only 4 sources exist)
- greased cloak of protection — **MC3** (special-attack success ~100% → ~2%) + AC; greased = no eel grab
- helm of telepathy — sense monsters (needs blindness; see LORE_BLINDFOLD)
- speed boots — **speed**
- gauntlets of power — **STR 25** (+damage, +carry so heavy items stop dropping)
- amulet of life saving — last-resort revive
- ring of free action — no paralysis/sleep lock
- ring of sustain ability — anti mind-flayer INT drain
- **the Grayswandir** (wielded) — best silver artifact: double damage, HALVES physical
  damage taken, always hits, cures blindness

CARRIED:
- bag of holding; unicorn horn (the Gehennom prayer substitute)
- blessed luckstone (luck feeds every to-hit / damage / instadeath roll)
- 4 holy water (uncurse/bless — no prayer in Gehennom)
- ring of conflict (scatter hordes), ring of fire resistance (swap for fire zones)
- can of grease; towel (blindfold)
- escape stack: 5 scare-monster + 3 teleport scrolls; wands of teleportation, 3× digging,
  2× death, fire, cold, cancellation; 2 cursed gain-level (sink down a level)
- 6 magic-mapping scrolls; 8 full-healing potions; lizard corpses + rations
- 8 killer-bee corpses (poison-res source, eaten in setup)

## vs the KB (playbook s1 + BotHack wishlist s7)

Meets or exceeds: MR, reflection, free action, MC3, unicorn horn, bag of holding,
escape stack, silver weapon (Grayswandir > any wishable non-artifact), speed, luck,
AC (−49 beats the −20/−40 target), holy-water uncurse (in place of remove-curse).

Remaining gaps, mostly slot- or mechanic-constrained:
- Full WORN elemental-resistance set. Poison is eaten; fire-res is a carried ring (2
  worn slots are free action + sustain); cold/drain absent. Fire/cold via setup
  dragon-eating is blocked (heavy corpses drop at wish time before STR 25 is worn, and
  the eat-capture issue). Cold res comes free with LORE_ROLE=Valkyrie (innate).
- Ring of levitation for lava/water crossing below Medusa (carry it, swap in).

## Equip mechanics learned (why this took real work)

AA's `wear_best_stuff` / `get_best_armorset` **skips any armor where `is_unambiguous()`
is False** — and cloak of protection, gauntlets of power, speed boots, and helm of
telepathy all have RANDOM appearances (ambiguous), so they were silently unworn (AC
−6). AA also wears the char's random STARTING armor (leather gloves, robe, plain helm —
all unambiguous) into the slots first, blocking the wished pieces (one seed wore a robe
over the DSM).

Fix (`_equip_endgame`): STRIP all worn armor, then wear the wished blessed piece per
slot in layer order (suit → cloak → helm → gloves → boots), and wear the shield AFTER
Grayswandir frees the off-hand (a starting two-handed weapon blocks it otherwise).
Result: AC −6 → −49, identical across every role.

Gotcha: root-owned `__pycache__` on trx serves STALE bytecode across container runs —
an apparent AC-15 "variance" was stale code, not a real equip failure. Verify odd
results with a fresh run.

## Code

`descent_run.py` (KIT + kit-score dump), `lore_scenario.py` (`_equip_endgame` strip +
force-wear, `_score_kit` gate checklist). Commits dbd7ca6, e5f9d8f, 9669078.
