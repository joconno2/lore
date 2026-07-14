# LORE prior-work audit — what to keep (2026-07-13)

Triage of all prior LORE code and docs under the current framing: **retarget AutoAscend
from score to ascension (long-term winnability), legit play only** (no teleport, no wizard
mode, no wished kit, no placement), build the kit naturally, LLM only in greenfield past AA.

Criterion for each item: does it help a **real, legitimate game** get to ascension, or is it
part of the abandoned **score / wizard-placement / endgame-shortcut** approach?

Nothing is deleted yet. This is the decision list; deletions happen on your ok.

---

## KEEP — legit fair-play code (carries forward)

These fix real AutoAscend flaws or add robustness in a legitimate game. All are in the
fair-play profile harness (`aa_profile.py`) or `lore_patches.py`, env-flag gated.

- **`apply_unstick_dl1` (LORE_UNSTICK)** — the star fix. AA's `BE_ON_FIRST_LEVEL` milestone
  gates leaving DL1 on XL>=8, but many DL1s can't grant XL8, so AA farms DL1 to starvation
  (42% of games). This re-enables AA's own commented-out escape: descend when hungry on DL1.
  Prior result: starvation 49->20, depth 3->5. This is the #1 early-game fix and exactly what
  winnability wants.
- **`apply_petrifier_avoidance` (LORE_NOMELEE)** — never melee floating eye / cockatrice /
  gas spore (paralysis / petrify / explode). Legit instadeath avoidance.
- **`apply_sokoban_fix` (LORE_SOKOFIX)** — structural fix to AA's own Sokoban solver (a
  4-space source-indent bug shifted the parsed map). Sokoban is deterministic; this makes AA
  solve it. This is the Sokoban work we already invested.
- **`apply_crash_recovery` (LORE_CRASHREC)** — recover from AA panics/crashes instead of
  ending the game. Robustness, helps any run.
- **`apply_decode_hardening` / `apply_obs_sanitize`** — clip non-utf8 bytes in obs text so
  `bytes.decode()` never crashes the agent (killed deep runs). Pure infra robustness.
- **`apply_descent_gate` (LORE_DGATE, mock/rule version)** — dive-readiness pacing: hold `>`
  until strong enough for the depth, to cut deaths from rushing under-leveled. Legit pacing;
  the rule version is not LLM.
- **`apply_anti_starvation` (LORE_ANTISTARV)** — emergency food at WEAK (fruit juice /
  pray-for-food). A band-aid: keep as a secondary net, but it does NOT fix the root (confirmed
  this session: a Valkyrie still starved on DL1 with it on). The root fix is UNSTICK.
- **`apply_food_oracle` — rule/mock version only** — proactive corpse-banking when Hungry.
  The non-LLM logic is legit; the LLM path defers (below).
- **`aa_profile.py`** — the fair-play profiler harness (real game, rich behavioral record:
  depth/XL trajectory, death cause+category, branch coverage, food/prayer economy). This is
  our measurement backbone. Now also supports `LORE_ROLE="Val-Dwa-Fem-Law"` for a legit
  dwarven Valkyrie (verified: honors character-select, keeps AA's 113-action space).
- **`aggregate_profile.py`, `progress_ladder.py`, `game_state.py`** — analysis/aggregation
  infra for the profiler. Keep.
- **`baseline_val.py`** (new) — clean vanilla-AA-as-Valkyrie baseline runner. Keep.

## KEEP as reference — diagnostic findings and the KB (docs, not code)

- **`AA_MACRO_GAPS.md`** — the definitive AA-gap diagnosis (starvation 49%, DL1 over-farming
  is the dominant flaw). The map of what to retarget.
- **`AUTOASCEND_GAP_ANALYSIS.md`, `AUTOASCEND_BASE.md`, `GAP_ANALYSIS_AUTOASCEND_2026-06-20.md`**
  — AA base-behavior analysis (food code is decent, weapon/armor/BUC gaps, etc.).
- **`NETHACK_KB_DEEP_DIVE.md`, `FIRST_ASCENSION_PLAYBOOK.md`** — KB wisdom syntheses.
- **`ASCENSION_GAMEPLAN.md`** (new) — the canonical lawful-dwarven-Valkyrie walkthrough +
  operational item/mechanic playbook. This is the target policy.
- **`data/wiki`, `data/source/NetHack`, `data/bots/*`** — the knowledge base and the frozen
  bot repos (BotHack is the only KB bot that ascended; a reference architecture). Keep all.
- **`GEHENNOM_DESCENT_PLAYBOOK.md`** — keep the KB-mined route, kit gates, instadeath counters,
  and invocation ritual (all legit gameplay knowledge). Drop only its wizard-placed-rung framing.

## DEFER — LLM / oracle layers (revisit only in greenfield past AA)

Per the framing, no LLM until we are past what the symbolic agent can carry, with the kit in
hand. Keep the code as the reference design for that later phase; do not use it now.

- **`apply_macro_director` (LORE_MACRO)** — an LLM sets AA's long-horizon objective (mapped to
  AA's Milestone machinery): leave DL1 early, do Sokoban, etc. This IS the strategic-retarget
  architecture we want; the RULE version of this idea is how we retarget without the LLM.
- **`apply_survival_oracle` (LORE_SURV)**, **`apply_oracle_veto` (LORE_CRVETO)**,
  **`apply_oracle_override`**, **`apply_food_oracle` (LLM)**, **`apply_unstick_llm`**,
  **`oracle.py`** — all LLM-decision layers. Defer.

## DISCARD — the abandoned cheat / placement / score approach

This is the wizard-placement + wished-kit + endgame-shortcut line. It violates "no cheating"
and is off-thesis. Keep in git history for the record; remove from the active build.

- **`lore_scenario.py`** — wizard `^W` wishing, `^V`/`^F`, teleport placement into Gehennom,
  kit equip/force-wear, per-step survival and blindfold-nav on the placed char, kit scoring.
- **`descent_run.py`** — the wished-kit Gehennom scenario runner.
- **`asc_reveal.py`, `asc_reveal2.py`, `asc_takestair.py`, `asc_invdump.py`, `asc_diag.py`,
  `asc_diag2.py`** — Gehennom `^F`-reveal / placement probes.
- **`invoke_real.py`, `invoke_run.py`, `invoke_navcheck.py`** — invocation-at-placed-square
  probes.
- **Flags/levers tied to placement or shortcuts:** LORE_VALLEY, LORE_REVEALWALK, LORE_REVEAL,
  LORE_PERSTEP, LORE_BLINDFOLD, LORE_ENDGAME_AVOID, LORE_STAIRS_FIRST, LORE_GENOCIDE,
  LORE_NO_EQUIP / LORE_NO_EAT / LORE_NO_RINGS, plus the wizard helpers `_do_wish` / `_do_teleport`
  and the kit-equip/score code in `lore_scenario.py`.
- **Docs of the dead framing:** `PERFECT_KIT.md` (wished-kit spec), `ASCENSION_CAPABILITY_LADDER.md`
  (the wizard-scenario rung ladder). Reference only; not the plan.

## DISCARD — throwaway one-off diagnostics (git history is enough)

Most of the ~95 experiment scripts were single-use probes. Not part of the build:
`aa_deaths.py`, `dl1_diag.py`, `bug_benchmark.py`, `hard_benchmark.py`, `autonomous_debug*.py`,
`cbug*` / `cbugfix*` tests, `genocide_test.py`, `wish_grounded.py`, `threat_run.py`,
`surv_run.py`, `retrieval_eval.py`, `closed_repair.py`, `agentic_debug.py`, `sokoban_debug.py`
(its finding lives in `apply_sokoban_fix`), and similar. Keep `aa_profile.py`,
`aggregate_profile.py`, `progress_ladder.py`, `game_state.py`, `lore_patches.py`,
`baseline_val.py`.

---

## The carry-forward stack (what the legit build actually uses)

1. **Harness:** `aa_profile.py` with `LORE_ROLE="Val-Dwa-Fem-Law"` (legit dwarven Valkyrie,
   real game, no cheats).
2. **The retarget layer (rules first, LLM later):** the idea in `apply_macro_director`, but
   as deterministic rules that swap AA's objective from score to the ascension progression in
   `ASCENSION_GAMEPLAN.md`.
3. **Early-game fixes (turn on now):** `apply_unstick_dl1` (root starvation fix),
   `apply_petrifier_avoidance`, `apply_crash_recovery`, `apply_obs_sanitize`; keep
   `apply_anti_starvation` as a secondary net and `apply_descent_gate` for pacing.
4. **Sokoban:** `apply_sokoban_fix` (structural solver fix).
5. **Measurement:** the profiler's death-category + branch-coverage output, read against the
   veteran's-check milestones in the gameplan (not score, not raw depth).
6. **LLM:** deferred until greenfield past AA with the kit assembled.

Open cleanup (needs your ok before I touch files): move the DISCARD code out of the active
tree (a `graveyard/` folder or delete, git keeps history), and split `lore_patches.py` so the
KEEP levers are separate from the placement/cheat helpers.
