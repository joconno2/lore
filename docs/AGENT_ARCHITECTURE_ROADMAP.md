# AutoAscend (LORE) — Agent Architecture Roadmap & QA Plan

Written 2026-07-21. Synthesized from six code-grounded subsystem audits (exploration/descent, combat/survival,
item/identification, economy, macro-planner, robustness) against the frozen AA source
(`data/bots/autoascend/autoascend/`) and the nethackwiki KB (`data/wiki/pages/`), plus the measured findings of
the current work (death-forensics, paired A/Bs). Governing objective: the strongest char that can take Medusa /
ascend (Val-Dwa-Fem-Law), measured by the **capability ceiling** (AC / resistances / reflection / MR / kit /
depth), not survival rate. Builds on the prior docs (PLANNING_LAYER, ASCENSION_GAMEPLAN, AA_MACRO_GAPS,
GREENFIELD_DESIGN_BRIEF); this is the current, exhaustive, dependency-ordered version.

---

## 0. Core diagnosis (what the audits converge on)

AA is a competent **low-level executor** — pathing, BFS, basic melee, basic armor-wear, Sokoban — bolted under a
**shallow reactive director**. It is missing three whole architectural layers, and the missing layers explain
every measured failure:

1. **No robustness for the consequences of aggressive play.** AA's control model asserts that the char moves
   exactly where told, one tile per `move()`. Reading a scroll, teleporting, being punished/held/knocked-back all
   violate this and **crash** (`agent.py:850 move()` self-asserts; `agent.py:1506 handle_exception` re-raises any
   non-panic). So the bot can't afford to read scrolls, use teleport, or fight in a crowd — the exact behaviors a
   veteran relies on. (`read_scrolls` crashes ~30% for this reason.)
2. **No identification / veteran item economy.** AA never reads a scroll (grep: zero `Command.READ`), never sells,
   never donates, never blesses, never removes a curse. It tops out at BUC + a noisy buy-price. So it dies holding a
   pack of unidentified consumables (2/43 potions IDed even at Minetown), never enchants armor, never fixes
   curse-stuck gear, never buys AC/heal/escape.
3. **No strategic layer.** The macro director (`global_logic.py:141 Milestone` + `:548 current_strategy`) is a
   6-entry "walk to level N" FSM. It advances on *arrival* (seeing a shopkeeper glyph IS the Minetown milestone),
   executes no per-region veteran routine, has one (inverted) dive-pacing rule, no capability state to gate on, and
   `GO_DOWN` is a `# TODO` stub → **the entire mid/late game (Medusa, Quest, Castle, Gehennom, ascension) is absent
   from the codebase.**

Plus the two measured walls underneath: the **exploration/descent loop** burns 68% of turns full-map-searching
(1671 turns/level; 7964-turn parked tiles) because bounded search stalls and unbounded is load-bearing for hidden
stairs; and the **DL5 combat wall** (partly cracked this cycle by the emergency stack) still kills before the
mid-game phases can run. Survival gates the ceiling: a perfect planner delivers a char to Medusa's depth that dies
at DL5 anyway.

**The through-line Jim named:** the char should *arrive at Sokoban strong* because it played the Mines and Minetown
like a veteran (ID, BUC-test, gear, protection, luckstone). Today it crosses them as terrain. Building that requires
the three missing layers, in dependency order below.

---

## 1. The dependency spine (build order at a glance)

```
ROBUSTNESS (R1 state-detector → R2 move-tolerance → R3 punishment/teleport recovery)
     │  unlocks aggressive play without crashing
     ▼
IDENTIFICATION ENGINE (read-ID → sell-price-ID → use-ID → scroll-of-identify → curse removal)
     │  unlocks: known healing potions, enchant-armor (AC ceiling), un-stick cursed gear
     ▼
COMBAT/SURVIVAL fixes (B1 make emergency interruptible → B2 trouble-prayer → ranged/LOS → engagement/escape)
     │  cracks the DL5 wall so the mid-game phases actually run
     ▼
EXPLORATION/DESCENT rewrite (phased explorer + search-ledger + branch routing)  [parallelizable]
     │  stops the turn/food burn; enables reaching depth
     ▼
ECONOMY (sell-for-gold → buy AC/heal/escape → donate-for-protection → luckstone)  [survival-gated]
     ▼
MACRO PLANNER (capability model + phase routines + dive-pacing) — orchestrates all of the above
     ▼
ENDGAME (GO_DOWN → Medusa → Quest → Castle/wish → Gehennom → invocation → Astral) — the ceiling, from scratch
```

Robustness is the highest-impact unlock (it converts reading from a liability into the ID engine). The planner is
necessary for the ceiling but **not sufficient without the survival fixes underneath it**. Endgame is the only
piece that touches the ceiling directly, and it's a from-scratch build gated on everything above.

---

## 2. Subsystem architecture (the exhaustive list)

Each item: **Gap** (file:line) → **Build** → priority (P0 foundation … P3 late) / deps / risk.

### 2.1 Robustness / crash-handling — **P0, the foundation**
Two choke points own every crash: `move()` (`agent.py:850`) and `handle_exception` (`agent.py:1506`), plus a missing
sensor. AA never modeled the consequences of aggressive play.

- **R1 — State detector (dependency for all of R).** No handler exists for punishment/held/levitation/strangulation/
  teleport/amnesia. Build one `Agent.update` post-hook scanning `self.message`/status → flags (`punished`, `held`,
  `levitating`, `strangled`, `teleported` = position jump >1, `amnesia`). Pattern already used by `apply_poison_wisdom`.
- **R2 — Immobility / relocation tolerance (wrap `move()`).** `move()` hard-asserts position match (`agent.py:856-881`)
  and the stair assert (`:869`); iron-ball drag / held / levitation / teleport all trip it → the punishment
  `AssertionError` and the `Monster on a next tile` Cyclic Panic. Relax to "progress-or-turn-advanced" success under
  R1 flags; special-case `move('>')` under punishment.
- **R3 — Punishment & teleport recovery.** Punishment is a minor trouble removed by prayer, but AA's `pray()`
  (`agent.py:745`) is fire-and-forget and `is_safe_to_pray` (`:739`) only checks the timeout. Build `pray_for_trouble()`
  that verifies safety, prays, confirms removal, prefers non-prayer removals (remove-curse scroll, wand of opening).
  Teleport: AA ESC-dismisses teleport-control (`agent.py:423 # TODO`) and lands random mid-strategy → invalidate
  in-flight plans, resync, re-run fight/flee (this is the ANTISTUCK leak).
- **R5 — Generalized assert→recover with diagnosis.** Upgrade `apply_crash_recovery` (blind recover-move) to a
  dispatch table on `(exc, message signature)`: decode → sanitize; popup ValueError/`_find_marker` (`agent.py:283,337`)
  → ESC+reread; unreachable `go_to`/`path` assert (`agent.py:998,1034`) → drop target, re-plan. Keep blind fallback +
  the terminal env-finished check. Fix `StatsLogger.log_event` raising on unknown names (`lore_patches.py:17`).
- Already covered (keep in the canonical stack): Sokoban desync (SOKOPATCH+SOKOFIX+soko_move_guard+soko_no_dig),
  decode hardening, ANTISTUCK cyclic-panic breakout (must apply *after* crash_recovery). Risk: `move()` tolerance
  diverges RNG → paired-A/B measurement; false R1 flags stall the char.

### 2.2 Identification engine — **P1, gated by R1-R3**
AA has no READ verb at all; ID tops out at BUC (altar) + passive buy-price. This is why the pack is dead weight and
why `emergency_strategy` can only quaff 3 type-known healing potions (`agent.py:1425`).

- **No READ verb.** Build `Inventory.read_scroll(item)` (mirror `quaff`, `A.Command.READ`, atom + message parse for
  identify/enchant/remove-curse/teleport/punishment). This is the root unlock — reading finds the **scroll of
  identify** (→ ID the whole pack), **enchant armor** (the only path from frozen base AC to Medusa-capable AC), and
  **remove curse** (fixes curse-stuck). `read_scrolls.py` proved it works; it needs R1-R3 to not crash 30%.
- **Sell-price-ID of own items.** `_buy_price_identification` (`item_manager.py:83`) reads only shop FOR-SALE stock.
  Build active sell-price-ID (drop own item on shop square → read sell offer = base/2, far more discriminating; cheapest
  scroll = identify). Feed the same `_glyph_to_price_range`.
- **Use-ID armor by wearing.** `get_best_armorset` skips `not is_unambiguous()` armor (`inventory.py:798`) → an
  unidentified cloak of protection / speed boots stays on the floor forever. Relax to "unambiguous OR BUC-safe
  wear-to-ID". Remove the `UNKNOWN→UNCURSED` coercion (`item_manager.py:170,212`) that hides curse risk from the equip
  decision.
- **Curse-stuck prevention + removal.** `wear_best_stuff` (`inventory.py:1163`) silently skips a slot forever when the
  worn item is cursed (`:1172-1183`); `takeoff` asserts non-cursed (`:173`). Build: (a) prevention — don't wear untested
  suit/cloak; wait for altar BUC; (b) removal — remove-curse scroll → pray (deity treats stuck weapon+shield/levitation/
  strangulation as major trouble) → holy-water dip, wired into `wear_best_stuff` so a cursed slot triggers removal
  instead of a permanent skip.
- **Enchant loop.** After read-ID gives enchant-armor scrolls, enchant the worn suit up to a safe cap (+3..+5). This is
  the AC-ceiling engine.

### 2.3 Combat / survival — **P1**
The emergency stack (pray + Elbereth-rest) and swarm_chokepoint are landed (combat 39→24). Remaining structural gaps:

- **B1 — Emergency is preempted BY fight2 (structural, highest-impact).** `global_logic.py:685` puts `fight2()`
  *before* `emergency_strategy()` (`:691`); `fight2` holds control whenever any hostile is within BFS≤7 (`agent.py:1121`).
  So heal/pray/Elbereth-rest **only fire between fights, never during one** — the exact low-HP-in-combat death. Move
  emergency ahead of fight2 with a strict crit-HP gate, or fold an emergency check into the top of the `fight2` loop.
  This is bigger than the prayer-threshold tweaks already landed.
- **B2 — Trouble-aware prayer.** `is_safe_to_pray` (`agent.py:739`) has no trouble concept; emergency uses flat
  `(500)`/`(400)` (`:1442`). KB: major trouble (HP<1/7 or ≤5) is safe at timeout ≤200. (emergency_pray landed a partial
  version; fold it into a `has_major_trouble()` gate.)
- **B3 — Property layer for reflection/MR/resistances.** `character.Property` (`character.py:63`) tracks only transient
  status — no reflection/MR/poison-res/free-action. Combat can't tell if a ray is survivable; the Sokoban amulet gets
  worn (`global_logic.py:181`) but nothing consumes the state. Build a persistent capability property layer (shared with
  the planner's capability model, §2.7).
- **B4 — Ranged-threat handling + LOS-break.** Threat model (`monster_utils.py:17,23`) flags only adjacency + pets/insects;
  a bolt at range (adj=0) reads as no threat → the ranged-elemental deaths. Add ranged-caster tagging + a movement-priority
  term rewarding out-of-line tiles when `not reflection/MR`; suppress it once B3 says reflection is up.
- **B5 — Engagement selection + escape items.** `fight2` always resolves to melee/ranged/move; no "unwinnable → leave".
  Build `can_i_beat_this()` → disengage (flee to stairs / read teleport / zap digging down). AA excludes digging from
  usable wands (`item.py:223`) and died holding a wand of digging. Needs the escape-item query + R3 (teleport safety).
- **B6 — Offensive-wand escalation.** `get_potential_wand_usages` (`fight_heur.py:167`) under-weights wands (`priority-15`,
  HP-scaling commented `:193`); charge tracking is a stub (`item.py:210`). Make wand priority scale with (1−HP) and target
  danger; allow wand-of-sleep as control.

### 2.4 Exploration / descent loop — **P1 (parallelizable), core rewrite**
1671 turns/level; 337-median / 7964-worst parked tiles. Root: `explore1(None)` unbounded wall-search (`global_logic.py:641`)
that never abandons a tile (`to_search_func` priority `-search_count²·2` never hits −inf, `exploration_logic.py:362`).
Bounded stalls/strands (7 failed edits) because unbounded is load-bearing for hidden stairs.

- **The rewrite: phased explorer with an escalation ladder** (bounded-vs-unbounded is a *phase order*, not a parameter):
  **VISIT** (walk open frontier, grab gear; terminates) → **DESCEND-CHECK** (if a reachable downstair toward the target
  is already known, stop and descend — the missing exit; `dive_when_ready` lifted out of the GO_DOWN stub into the normal
  per-level exit) → **BOUNDED-SEARCH** (per-wall-segment budget, KB "22s then move 3"; mark tiles *exhausted*) →
  **UNBOUNDED-ESCALATE** (current behavior, now provably the rare tail, preserving the hidden-stair guarantee).
- **Per-tile search ledger** (`level.search_exhausted`) — kills the 7964-turn parked tail without touching discovery.
- **Transit-level selector rewrite** (`exploration_logic.py:171-204`) — replace `search_count.sum()` min-selection (which
  wall-searches a fully-walked level just to raise a counter = the 68% movement sink) with reachable-frontier / undiscovered-
  goal-stair selection (promote the env-gated FASTEXPLORE `_lore_has_frontier` to the real selector).
- **Branch-aware routing** — derive Minetown/mines-end/oracle/Sokoban depths from discovered features (`update():174`
  already records shopkeeper→minetown) instead of hardcoded `(MINES,4/9) #TODO` (`global_logic.py:578,587`).
- **Light-source use** — APPLY an unlit lamp on dark Mines levels (turns wall-searches into free vision; base has none).
- **Dive-pacing** — XL ≥ dlvl gate (promote `dive_when_ready`), grab-gear-before-descend. Risk: hidden-stair guarantee is
  genuinely load-bearing — verify on seeds with hidden DL1 exits or it re-strands; nested-closure patching is fragile
  (replace `explore1`/`go_to_level_strategy` wholesale, don't wrap).

### 2.5 Economy — **P2, survival-gated**
AA's economy is read-only: parses shop prices, sacrifices for one artifact, then stops. `TODO: take COIN_CLASS`
(`global_logic.py:108`) is literal — gold is dead weight to drop near vault guards (`:526`).

- **Early (cheap):** sell junk for seed gold (funds everything; `Command.PAY`/sell path absent); extend sacrifice past the
  `_got_artifact` one-shot (`:469`) for ongoing luck/safe-pray; stockpile holy water at a co-aligned altar and **dip gear
  to bless** (AA only quaffs blessed water as heal, `agent.py:1489`; DIP is wired only for Excalibur).
- **Mid (gold-gated):** buy AC/healing/escape in Minetown shops; **donate to the priest for protection** (`#chat` absent
  entirely; 400×XL permanent AC — the top mid-game ceiling lever; char is poor early, median 63g); complete the Mines for
  the **luckstone** (reaches Mines' End 1/60; add gray-stone kick-test for loadstone, pickup, BUC). Dep: survival wall +
  gold economy; keep gold droppable near vault guards; don't anger the priest.

### 2.6 Kit / gearing — **P1-P2**
Landed: Excalibur routing, mithril acquisition, poison/telepathy intrinsics, petrification fix. Build: wear best body armor
incl. dragon scale mail for MR (mostly handled; curse-stuck is the blocker — §2.2); slot-filling gloves/boots/cloak
(acquisition-gated → buy in shops, §2.5); reflection (Sokoban prize, gated on §2.4 depth + §2.7 planner); the enchant-armor
loop (§2.2) is the real AC engine. Note: kit is **survival-gated** — the char dies at DL5 before accumulating it, so this
subsystem is downstream of combat/exploration.

### 2.7 Macro / strategic planner — **P2, the orchestrator (Jim's vision)**
Replace the `Milestone` FSM with a **phase-based planner** (the PLANNING_LAYER spec, tied to code seams):
- **Capability model** (the missing state): a `Capabilities` view over inventory+intrinsics exposing `ac`, `has_reflection`,
  `has_MR`, `has_poison_res`, `has_free_action`, `has_luckstone`, `xl`, `depth`, kit-checklist booleans. Shared with B3.
  Every phase gate and dive-pacing rule reads this. It is the "veteran's check" made executable.
- **Phase state machine** mapping 1:1 to the veteran plan (DoD→XL5+kit; Mines→**Minetown-prep routine**; Sokoban prize;
  Mines'End luckstone; then Medusa/Quest/Castle/Gehennom). Each phase = `(region, ordered routine, capability_gate)`,
  reusing `go_to_level_strategy` as the "get to region" primitive but adding the **routine** (the veteran interaction) and
  a **capability gate** (not location). Today `FIND_MINETOWN` advances the instant a shopkeeper glyph is *seen*
  (`global_logic.py:577`) — arriving IS the milestone. Sokoban (`:580` solve+grab) is the one real phase-routine and the
  template for the rest.
- **Region routines** (the bulk of new behavior): Minetown-prep = BUC-test-all → price-ID → buy-protection/consumables →
  sacrifice, *sequenced and gated on completion*, not fired opportunistically underfoot. Executor stays a high-priority
  preempt on `global_strategy` so survival reflexes still preempt the plan. Risk: it's an orchestrator — depends on §2.1-2.6
  existing; measure by capability checklist not survival/score (a capability-first planner shows lower early depth than the
  greedy dive — that's expected, not a regression).

### 2.8 Instrumentation / capability model — **P0 (mostly landed this cycle)**
Profiler now logs death-forensics (last 50 turns), kit.worn/ac_death, full inventory, real gold — all previously
`None`/uncaptured. Remaining: the runtime `Capabilities` object (§2.7), a **milestone kit-checklist scorer** (at Minetown /
Sokoban-entry, score the kit vs the veteran's expected state), and the QA harness (§4).

---

## 3. The endgame (the ceiling — currently ZERO code)

`GO_DOWN` is a stub (`global_logic.py:150,590`); there is no Medusa, Quest, Castle, wand-of-wishing, Vlad's, Gehennom,
invocation, or Astral logic anywhere. Phases P5-P8 must be built from scratch: descend DoD to Medusa (reflection-or-blind
gate — this is *why* Sokoban's amulet matters), Castle (wand of wishing → fill MR/reflection/MC/free-action gaps), Quest at
XL14 (Bell + Orb), then the invocation → Vibrating square → Wizard → Astral ritual. This is the largest new build and the
**only** work that moves the capability ceiling rather than survival rate. It is untestable until the survival + exploration
+ planner layers deliver a live char to that depth (don't repeat the `GO_DOWN` mistake of writing the phase machine before
its action primitives exist).

---

## 4. Strong, exhaustive QA pass

A structured verification of the *current* committed stack and every future lever, so we ship on evidence, not vibes.

### 4.1 Regression baseline
- **Canonical stack manifest.** Enumerate the committed LORE levers (F-flags + apply() order) and assert the stack in every
  batch includes SOKOPATCH+SOKOFIX+CRASHREC+ANTISTUCK (memory: sessions have shipped without them, inflating crash rate).
- **Full paired A/B, N≥120 seeds**, committed stack vs frozen base, tracking the full metric set: death-category profile,
  depth ladder (DL5/8/11 reach, p90), Sokoban/Minetown reach, kit checklist (AC, poison-res, Excalibur, reflection, mithril,
  intrinsics), turns/level, **crash rate**, gold. This is the regression floor every future change is measured against.

### 4.2 Per-lever re-verification (drift + interaction)
- **Re-run each committed lever's paired A/B in the *current* full stack** (not the stack it was born in). Levers were
  A/B'd against different baselines as the stack grew; confirm each still nets positive in combination (e.g. does
  low_hp_emergency's starvation cost compound with safe_eat? does swarm_chokepoint still help after the emergency stack?).
- **Interaction matrix / preempt-order audit.** The B1 finding (emergency preempted BY fight2, `global_logic.py:685-691`)
  proves priority order is silently wrong. Audit the whole `global_strategy` preempt chain: for each pair (emergency, fight2,
  swarm_chokepoint, low_hp_emergency, eat, dive), verify the intended precedence actually holds under the DSL's semantics.

### 4.3 Crash-rate gate (hard)
- **No lever may raise the crash rate.** `read_scrolls` (30% crash) fails this gate and is correctly shelved. Add a CI-style
  assert: treatment crash-rate ≤ baseline + noise, or the lever is rejected pending robustness (§2.1).
- **Deep-run crash sweep.** Run the highest-depth-reaching seeds to exhaustion and catalog every crash signature
  (cyclic-panic, punishment, teleport, popup ValueError, unreachable assert) → feed the R5 dispatch table.

### 4.4 Stale-artifact audit
- **Re-verify every "DEAD-END / CRASHES" verdict before trusting it.** This cycle, three were stale artifacts (swarm_chokepoint
  "generator crash", the reward-collector TypeError, several combat dead-ends killed without per-death forensics). Sweep the
  experiments/ docstrings; re-test any dead-end that was concluded without a paired A/B on the current harness.

### 4.5 Determinism & measurement validity
- **Paired-determinism check.** Confirm same-seed reproducibility on the current stack (A/A run). Any lever that touches
  movement/RNG order diverges downstream — measure intended metrics (turns/level, reached-depth, kit), never raw death seed,
  and prefer minimal-divergence recovery so causal effects are isolable.
- **Capability-checklist scoring** at Minetown and Sokoban-entry: for the chars that reach each, score their kit vs the
  veteran's-check (AC target, poison-res, IDed consumables, escapes). This is the real "did we build the veteran" metric,
  and it's independent of the noisy survival binary.

### 4.6 Code review & robustness verification
- **Human/LLM code review** of the committed levers for shared-file collisions, exception swallowing, and priority ordering.
- **Forced-state tests** for the robustness layer (§2.1): wizard-mode or seed-forced punishment / teleport / held / levitation,
  assert each R1 flag fires and each R2/R3 recovery works, *before* wiring aggressive play on top.
- **Full-run smoke on trx before any fleet batch** (one game, verify output) — the standing discipline.

### 4.7 QA cadence
Every new lever: local smoke (no crash/hang) → paired A/B N≥60 → crash-rate gate → interaction check vs current stack →
capability-checklist delta → commit only on a measured, non-regressing ceiling gain. Every ~5 levers: re-run the §4.1 regression
baseline to catch cumulative drift.

---

## 5. Sequencing summary (what to build, in order)

1. **P0 — Robustness R1→R2→R3** (state detector, move-tolerance, punishment/teleport recovery). Highest impact: converts
   reading/teleport/crowd-combat from crash liabilities into usable tools. Unblocks everything.
2. **P0 — QA regression baseline (§4.1) + preempt-order audit (§4.2/B1).** Establish the floor and fix the silently-wrong
   emergency ordering (cheap, structural, hits the dominant death).
3. **P1 — Identification engine** (read-ID → scroll-of-identify → sell-price-ID → curse removal → enchant loop). Turns the dead
   consumable pack into known healing/escape and the AC ceiling.
4. **P1 — Combat B2-B6** (trouble-prayer fold-in, property layer, ranged/LOS, engagement/escape, wand escalation) +
   **Exploration rewrite** (phased explorer). These crack the DL5 wall and stop the turn/food burn — in parallel.
5. **P2 — Economy** (sell→gold→buy/donate/luckstone) + **Kit** completion + **Macro planner** (capability model + phase
   routines + dive-pacing) to orchestrate it as the veteran Mines→Minetown→Sokoban sequence.
6. **P3 — Endgame** (GO_DOWN → Medusa → Quest → Castle/wish → Gehennom → ascension). The ceiling, from scratch, once a live
   char reaches depth.

The one-line summary: **AA can execute but not decide, and it can't survive its own aggression.** Build the robustness floor,
then the identification and survival that make aggression pay, then the strategic planner that turns competent execution into a
veteran game — and only then does the endgame that reaches the ceiling become reachable and testable.
