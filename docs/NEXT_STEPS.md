# MANDATE (Jim, 2026-07-24): COMMIT TO THE REWRITE

Do NOT avoid a rewrite for any reason. Do NOT probe/ask Jim. Revert freely if it breaks (no big deal). No scope
is too large. Keep pushing. Rewrite AA's fight2 / nav decision CORE (symbolic) -- not another preempt on top.
See memory lore-mandate-rewrite. This governs every item below.

# LORE next steps — CORRECTED from full-stack death forensics (2026-07-24)

Source: `experiments/autoascend/death_log.py` (now fixed to apply the full env-flag stack, forcing Val-Dwa),
100 real games on the committed stack. **This supersedes the earlier "44% freeze-loop" list, which was an
instrument artifact** — death_log had been building the env directly and never running `aa_profile`, so it
silently dropped crash_recovery / antistuck / unstick_dl1 / eat_fresh. On the real stack stuck-alive is ~0.

CORRECT breakdown (100 games): **combat 77% | starvation 15% | cyclic-crash 7% | petrification 1%**;
median DL 5, DL8+ 33/100, median XL 7, median 8,712 turns.


## STRENGTH-LEVER MAP (2026-07-24, after fight2 rewrite proved not-the-lever)

Combat (77% of deaths) is a STRENGTH problem, not tactics. Status of each strength lever:
- WANDS: already handled -- AA runs wand_engrave_identify (inventory:829) and fight2 zaps ID'd ray attack
  wands (is_offensive_usable_wand). 62% unused = non-attack / not-yet-ID'd wands. NOT a lever.
- EXCALIBUR: excalibur_route committed (~42%); excalibur_seek (earlier dip) REJECTED (ceiling-neg). Timing gap
  resists levers.
- AC / ENCHANT: the real gap (median AC 2 vs veteran -3..-5). Needs the IDENTIFY ENGINE -- read_scrolls.py has
  the safe enchant-read half built but it is INERT (0 fires) because AA never IDENTIFIES an enchant scroll.
- IDENTIFY ENGINE (the next build): price-ID the scroll of identify (in-shop only, ~25% reach Minetown) ->
  read it -> at "what to identify?" SELECT the unidentified valuables (the shelved blind-read botched this
  prompt) -> then read_scrolls enchants the gear. LARGE + shop-gated + fiddly prompt-handling; modest reach.
- LEVELING: XL7 at DL6 (veteran XL10-14). All XP levers previously failed (seek_xp catastrophic).

CONCLUSION: fight2/tactics = closed dead-end. Strength levers are mostly tried/gated; the identify engine is
the one substantive untried build, but shop-gated (~25%) with fiddly prompt-handling. This is the greenfield
ID/economy layer (docs/GREENFIELD_DESIGN_BRIEF, roadmap 2.2).

## Priority order

1. **Combat (77%, THE wall).** The dominant death by far. Gear is fine (AC ≥ veteran, Excalibur by DL8, shield
   100% — [[lore-combat-attrition-wall]]), so this is execution / being out-matched / out-numbered at the depth
   the char now reaches (median DL5-6). corridor_fight (committed) addresses part; needs per-death forensics on
   the real stack to find the sub-causes (what monsters, HP trajectory, surrounded vs burst).

2. **Starvation (15%).** Tied to the dawdle / food economy (the char reaches median DL5 in ~8-9k turns).
   food_planner + eat_fresh fixed the eating; residual is supply/pace. Lower priority than combat now.

3. **Cyclic-crash residual (7%).** `Cyclic Panic: Monster on a next tile when moving` — `move()` (agent.py:862)
   raises AgentPanic when a monster steps onto a planned tile instead of attacking it; crash_recovery+antistuck
   recover MOST but ~7% still slip through. Fix: when the blocker is an adjacent hostile, melee it (bumping a
   monster IS an attack in NetHack) rather than panic-looping.

4. **Petrification (1%, rare).** Cockatrice past the guard; small.

## Superseded / corrected
- `stuck_breaker.py` (was committed 83f77a6) — built to fix the PHANTOM 44% freeze-loop; stuck-alive is ~0 on
  the real stack and it was never wired into the eval stack. Do NOT add it. Kept as a documented artifact.
- crash_recovery idempotency guard (lore_patches) — correct hygiene (keeps antistuck outermost) but a WASH in
  practice (order_test: median depth 5=5, cyclic crashes 0 both ways).

## Committed foundations (real, measured on the aa_profile stack)
- food_planner (f19e36b), corridor_fight (9a024cb), wear_safe (8952e45) — compound: DL8+ 3→7, median depth +1,
  score +39%, starvation 9→2 vs pre-today baseline.
