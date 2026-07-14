# Early-game status (empirical) — 2026-07-14

Measured against the KB / veteran's-check, NOT depth (see `LORE_PRINCIPLES.md`).
Character: legit dwarven Valkyrie (`Val-Dwa-Fem-Law`), full fair-play stack.

## Committed wins

| Fix | Lever | Result |
|-----|-------|--------|
| Starvation (the eating BUG) | `apply_eat_fresh` (LORE_EATFRESH), lore_patches.py | 38% → ~0–12% starvation |
| Excalibur (kit foundation) | `excalibur_fix.py` (standalone), needs a stack flag | 8% → 58% |
| Cyclic-panic crash | `apply_antistuck` frozen-time key | crashes 3→2, no depth/Minetown regression |
| Poison res | `apply_poison_wisdom` | 40% → 60% |

Stack MUST include `LORE_SOKOPATCH` + `LORE_SOKOFIX` (the AssertionError crashes are
Sokoban solver desyncs; those levers fix them). Reframes codified in memory + `LORE_PRINCIPLES.md`.

## The starvation bug, for the record

An expert never starves — they eat the corpse of what they kill. AA converted only ~18%
of kills to food (130 kills / 24 eats / 12 faints) because its navigate-to-corpse eat is
throttled (`.every(5)`, global_logic.py:629) and ranks below exploration, so it wanders
off and corpses rot past the 50-turn window (agent.py:1313). `eat_fresh` adds a
top-priority preempt: eat any reachable eatable corpse whenever not Satiated. NOT
cannibalism / not a class issue (the human starved identically).

## Diagnosed frontier (all bugs, not difficulty)

- **Combat is now the wall (≈8/12), and it's HP-management, not kit.** Dies to garter
  snakes / little dogs at ~1 HP *even holding Excalibur*. Fix is disengage/Elbereth when
  low — the work already in the tree. Excalibur helps (ends fights fast) but doesn't save
  the low-HP deaths alone.
- **The `anti_starvation` prayer band-aid is harmful** — prays unsafe and gets smited
  ("wrath of Tyr"). With `eat_fresh` feeding the char, that prayer path should be cut.
- **Residual starvation (≈12%)** is genuine food scarcity (fighting uneatable
  bats/homunculi with no reserves, not reaching Minetown) — a nav/supply problem, not the
  eat logic. `desperate_eat` (eat stun/aggravate corpses when Fainting) was tested and is
  a DEAD END (fired 0× — no fresh corpse of any kind is present at Fainting).
- **Petrification** — `petrifier_avoidance` (movement repel) fails under cornering: a live
  cockatrice gets adjacent and its touch attack petrifies regardless of whether AA melees.
  Needs stronger avoidance + ranged-kill + Elbereth-when-trapped (multi-lane).

## Next (needs the shared files settled)

1. Wire `excalibur_fix` into `aa_profile.py` (a `LORE_EXCAL` flag).
2. Run the fully-combined stack (eat_fresh + excalibur_fix + the Elbereth/emergency work)
   for the real combined veteran's-check.
3. Cut the `anti_starvation` prayer path; strengthen petrifier-avoidance (hard no-adjacency).
