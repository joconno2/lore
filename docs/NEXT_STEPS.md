# LORE next steps — from 100-game death forensics (2026-07-24)

Source: `experiments/autoascend/death_log.py` over 100 real Val-Dwa games on the full committed stack
(food_planner + corridor_fight + wear_safe). Breakdown: STUCK-alive 44%, combat 35%, starvation 19%,
petrification 2%. Work in priority order. Each item: build → paired A/B on trx → commit if it holds the
ceiling, else document as a dead-end.

## Priority order

1. **Freeze-loop / STUCK-alive (44%, BUG, highest impact).** The agent locks into a menu/extended-command
   cycle (`EXTCMD(#) → THROW → EAT → #terrain → LOOK → WHATIS → MOVEFAR → SPACE …`) at full HP with the
   **game-turn clock frozen** (e.g. stuck at turn 6319) and burns the step budget without dying. Fix: detect a
   frozen game-turn with repeated non-advancing actions and force a real turn-advancing action.

2. **ANTISTUCK misses the freeze-loop (BUG, root of #1).** `LORE_ANTISTUCK` keys on position not changing, but
   in the freeze-loop **no game-turn passes**, so it never fires. Extend the stuck detector to trigger on a
   frozen game-turn (blstats.time not advancing across N agent actions), not just frozen position. #1 and #2
   are the same fix.

3. **Angered shopkeepers (BUG).** Named killers Wonotobo / Tirebolu / Sarangan / Aksaray are shopkeepers
   zapping wands. The char angers the shopkeeper (theft/displacement/attack) and dies to it. Fix: don't take
   the shop-angering action; treat the shopkeeper as peaceful/avoid.

4. **Slow-engrave-while-attacked (BUG).** The char commits to a multi-turn Elbereth engrave (one letter/turn)
   while under active attack — dies mid-engrave (seed 42: HP 6→0 while Wonotobo zaps striking). Fix: don't
   start/continue a multi-turn engrave when a monster is actively attacking (esp. one Elbereth won't deter).

5. **Gross over-exploration / dawdle (play-quality, high impact).** Median 9,170 turns to reach only DL3/XL5.
   The engine behind starvation and non-progression. (Note: prior pacing rewrites all stalled/regressed —
   [[lore-slowness-exploration-coupling]] — so approach carefully; fixing #1 may recover much of this.)

6. **Never uses consumables (play-quality / bug).** Runs end 94% unused scrolls, 85% unused potions, 62%
   unused wands — no ID, no enchant, no escape items. Fix: read-ID / use safe consumables in safe windows.

7. **Starvation (19%, downstream of #5).** Fainting on DL1-2 after dawdling. food_planner fixed the
   starve-with-food subset; residual is the dawdle-driven supply problem (tied to #1/#5).

8. **No body armor at end (52%, acquisition gap).** Half end with an empty suit slot; those that get armor are
   AC-fine. Acquisition/exploration-gated, not a wearing bug.

9. **Excalibur timing (minor).** Arrives ~2-3 DLs late; resists the seek-harder lever (excalibur_seek
   rejected). Low priority.

10. **Petrification (2%, rare deep tail).** Cockatrice at DL11 past the no-melee-petrifier guard.

## Status log
- [~] 1/2 freeze-loop — PARTIAL. stuck_breaker (Agent.step frozen-turn detector, force turn-advance at
  threshold 80) committed: STUCK 44%->39%, median XL 5->6, ceiling held (DL8+ 11=11). Only catches LONG
  freezes; a step-count threshold below 80 misfires on legit sequences (35 catastrophic, DL8+ ->1). The
  residual ~39% needs a STRATEGY-LEVEL fix (identify the looping exploration/info-command strategy). Next: on
  #1, find the culprit strategy; or move to #3.
- committed foundations today: food_planner (f19e36b), corridor_fight (9a024cb), wear_safe (8952e45)
