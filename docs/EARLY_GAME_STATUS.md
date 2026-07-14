# Early-game status (empirical) — 2026-07-14

Measured against the KB / veteran's-check, NOT depth (see `LORE_PRINCIPLES.md`).
Character: legit dwarven Valkyrie (`Val-Dwa-Fem-Law`), full fair-play stack.

## Committed wins

| Fix | Lever | Result |
|-----|-------|--------|
| Starvation (the eating BUG) | `apply_eat_fresh` (LORE_EATFRESH), lore_patches.py | 38% → ~0–12% starvation |
| Excalibur (kit foundation) | `excalibur_fix.py` (standalone), needs a stack flag | 8% → 58% |
| Combat wall (passive death) | `combat_emergency.py` (standalone), needs a stack flag | combat 9–10 → 7, first survivor-to-cap |
| **Sokoban sequencing** | `sokoban_first.py` (standalone) — do Sokoban before the Mines | **reached-Sokoban 0% → 12%** |
| **DL1-exit pacing** | `descent_pace.py` (standalone) — exit DL1 at XL≥5 (replaces `unstick`) | **reached-Sokoban 12% → 19%** (XL5 optimal, swept) |
| Cyclic-panic crash | `apply_antistuck` frozen-time key | crashes 3→2, no depth/Minetown regression |
| Poison res | `apply_poison_wisdom` | 40% → 60% |

## Framing metric — "into Sokoban strong" (reached-Sokoban)

**0% → 19% this session.** 0% (AA's Mines-first order → dies in the Mines before Sokoban) →
12% (`sokoban_first`: do Sokoban before the Mines) → **19%** (`descent_pace`: enter the DoD at
XL≥5, leveled enough to survive without over-farming DL1 into starvation). Descent-pacing swept
and optimized (exit-immediate 0%, XL5 19%, XL6 12% — XL5 is the sweet spot). **Past 19% requires
the hard combat-survival frontier (still ~8/16 die in the DoD) + the petrification-adjacency gap
(3–4/16).** These compose with the concurrent combat-survival levers (`safe_eat`, `hp_discipline`,
`no_melee_petrifiers`, `no_kick_shop`).

**Combat wall = a PREEMPT-ORDERING bug (validated over ~13 diagnostics).** At low HP with a
hostile monster adjacent, AA's `fight2`/Elbereth logic was NEVER REACHED — a higher preempt
starved it, so AA did eat/explore/menu actions while the monster bit it to death (passive
death to trivial monsters even holding Excalibur). Proof: `get_visible_monsters` not called at
low HP; `hp_discipline` (boosts elbereth PRIORITY) fired only 4/12 because `elbereth_action`
is barely called. Fix (`combat_emergency`): a NARROW top preempt runs AA's own `fight2` exactly
when HP<crit AND a hostile monster is adjacent. Composes with `hp_discipline` (reach fight2 →
boost elbereth). PARTIAL: starvation +1→3 (forcing fight2 delays eating / char lives to the
food-scarcity residual — tune crit_frac), and the char now dies to tougher/ranged threats
(wargs, bolts, rothes) = the next layer, which needs disengage/heal, not just fight2.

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

- **Combat wall — SOLVED (partial), see the Committed-wins table.** CORRECTION to the earlier
  read: it is NOT HP-management/Elbereth-priority — it is a PREEMPT-ORDERING bug (`fight2`
  never reached at low HP). `combat_emergency` cracks it (9-10→7). Remaining combat deaths are
  to tougher/ranged threats (the next layer, needs disengage/heal).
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
