# QA baseline of the committed LORE stack (2026-07-24)

Built a real QA harness (qa_full_stack canonical stack + qa_runner with hang watchdog + streaming log +
qa_check anomaly detector + qa_smoke gate). It immediately found what death_log missed: the committed stack
HANGS/LOOPS ~40% of games, and every prior batch silently dropped those (they ran to the docker timeout and
produced no json), so all my "combat 77% / stuck ~0 / median DL5-6" numbers were computed over the SURVIVORS
= survivorship bias.

## 30-seed baseline (committed stack)
HANG/LOOP total: 12/30 (40%). completed: 18/30 (median DL6, DL8+ 10/18).
- frozen-loop / combat-freeze: 4/30 (seeds 1,2,3,15) -- game-turn FREEZES and 2 actions cycle forever
  (signature: top_actions [99 x27, 38 x13], n_distinct 2-3, adj 0-1). A true infinite loop. THE #1 bug.
- slow-no-descent: 5/30 (seeds 4,10,23,25,29) -- turns 11k-24k, many unique tiles (56-110): genuine
  over-exploration, not an infinite loop but pathological slowness.
- oscillation: 2/30 (seeds 7,27) -- unique_tiles 2-9: true small-area loop.
- hang-stepcap: 1/30.

VERIFIED not a QA artifact: death_log.py seed 1 (the trusted stack) also hangs (no json in 230s). Same bug.

## Consequence
The real #1 issue is the FROZEN-TURN INFINITE LOOP (2-action cycle, turn stuck) -- ~13% pure frozen-loop plus
the oscillation/no-descent loops. It was invisible because death_log had no hang detection and I aggregated
only completers. Every metric this session needs re-reading through this lens.

## Harness (reusable, committed)
- qa_full_stack.py: THE canonical stack (character=Val-Dwa + all levers, antistuck last). Kills instrument drift.
- qa_runner.py: one game, streaming steps.jsonl + hang watchdogs (frozen-turn 250 steps; no-descent 9000 turns;
  stepcap) that ABORT loops with a verdict instead of hanging to the docker timeout.
- qa_check.py: classifies a game's log into frozen-loop/combat-freeze/oscillation/overload/engrave-death/etc.
- qa_smoke.sh: fast pre-flight -- FAILS on any hang/timeout/crash. RUN THIS before any wide lever test.
