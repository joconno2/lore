# Handoff: NetHack evolution runs (2026-12-24)

For the agent that takes over watching these runs. Read `~/Documents/Vault/Projects/lore.md` first; its framing governs and its killed list is never resurfaced. The spec is `~/Documents/Vault/Research/Active/cog2027-arms-spec-2026-12-24.md`.

## What counts as a result

Jim, 2026-12-24: "the goal is beating the game. incremental updates are not intersting unless they lead to massive measurable score and floor improvements" and "floor is dungeon level. set the bar at 2x median score".

A result is a version of AutoAscend whose median in-game score is at least twice frozen AutoAscend's on the held-out seeds 1 to 100, reported together with the median deepest dungeon level. Frozen AutoAscend on seeds 1 to 100: median 8,292.5, so the bar is 16,585. A gain of a few percent is not a result, only a stepping stone.

## Invariants (break one and the comparisons are void)

- Every game runs in the image `aall/autoascend:frozen-clock` on trx. It is `aall/autoascend:frozen` (built from `data/bots/autoascend/Dockerfile`, NLE 0.7.3 with the seeding patch) plus libfaketime with `FAKETIME=@2026-06-22 12:00:00` and `TZ=UTC` (`experiments/autoascend/clockimg/Dockerfile`). NetHack reads the wall clock (night, moon phase); without the pin, seed 12 scored 32,205 at 19:00 UTC and 2,136 at 22:30 UTC.
- Role `Val-Dwa-Fem-Law` (full spec), `PYTHONHASHSEED=0`, runner `experiments/autoascend/baseline_val.py` (caps a game at `GAME_TMO` seconds with `signal.alarm`, because the game process is PID 1 in the container and ignores SIGTERM, so an outer `timeout` cannot stop it).
- Seeds 1001 to 1100 are used inside both loops. Seeds 1 to 100 are held out and are only played for a final comparison. Never put seeds 1 to 100 into a loop.
- Baseline game records: trx `~/runs/lore-baseline-2026-12-24/out_clock/` (`base_<seed>.json` for 1 to 100, `evo_<seed>.json` for 1001 to 1100), summary in `summary_clock.json`. The older `out/` directory was run without the clock pin and is invalid.
- Both loops score a candidate as its median score divided by frozen AutoAscend's median on the same seeds.

## Attempt 1: OpenEvolve on AutoAscend's strategy and combat code

- Running in trx tmux `oe1` since 2026-12-24 17:41, directory `~/runs/lore-openevolve/`, log `oe1.log`, checkpoints every 10 iterations in `oe_out/checkpoints/`.
- Code in this repo: `experiments/openevolve/` (`config.yaml` with every change from OpenEvolve's defaults explained at the top, `evaluator.py`, `initial_program.py`). OpenEvolve 0.4.1 in `~/runs/lore-openevolve/.venv`.
- The evolved program is `autoascend/global_logic.py` and `autoascend/combat/fight_heur.py` in one file, split on `# ==== FILE:` lines.
- Cascade: one game (seed 1001, must reach 500 turns), then seeds 1001 to 1010 (ratio at least 0.75 to continue), then seeds 1001 to 1100. Two evaluations at a time, up to 28 games each.
- State at 20:30: 84 programs scored, 34 reached the 100-seed stage, best 1.02 (no real gain).
- Check: `lab ssh trx 'cd ~/runs/lore-openevolve && grep "n_games=100" oe1.log | grep -o "combined_score=[0-9.]*" | sort -t= -k2 -n | tail'`.
- Resume after a stop: `openevolve-run initial_program.py evaluator.py --config config.yaml --output oe_out --checkpoint oe_out/checkpoints/checkpoint_<N>` from that directory with the venv.

## Attempt 2: Darwin Gödel Machine on the whole agent

- Running in trx tmux `dgm1` since 2026-12-24 19:07, run directory `~/runs/lore-dgm/dgm/output_dgm/20261224190732_464509/`, outer log `dgm_outer.log` there, launcher log `~/runs/lore-dgm/long.log`. 80 generations, 2 children each, 6 games at a time.
- Code in this repo: `experiments/dgm/` (upstream commit vendored unchanged in `17d6f6b`, so `git diff 17d6f6b -- experiments/dgm` shows every change). `README.md` lists every change from upstream and states that this is the DGM loop without self-reference: a fixed coding agent edits AutoAscend, because AutoAscend plays NetHack and does not write code. `SMOKE_RUN.md` has the smoke run.
- Changes made after the smoke run, on Jim's "keep pushing": the coding agent starts with line-range viewing and exact string replacement (`tools/edit.py`), and the coding cap is 60 minutes. Both are in the README. After any change to `experiments/dgm/`, rsync it to `~/runs/lore-dgm/dgm/` and rebuild the coder image (`docker build -t dgm-nethack .` there), because the run only builds the image when it is missing.
- Stages: seeds 1001 to 1010, then 1001 to 1100 if the 10-seed ratio is at least 0.75.
- State at 20:30: generation 8, 16 children, best 0.97 on the 10-seed stage; several children score 0 because their own code crashes.
- Check: per-child scores are in each child's `metadata.json` (`overall_performance`), the archive in `dgm_metadata.jsonl`.
- Resume after a stop: `lab ssh trx 'DGM_CONTINUE=output_dgm/20261224190732_464509 tmux new-session -d -s dgm1 ~/runs/lore-dgm/dgm/run_long.sh'`.

## Shared resources

- Local coding model on vertex: llama.cpp container `llm`, Qwen3-Coder-30B-A3B Q4_K_M, `http://vertex.local:8080/v1` (plain `vertex` resolves to a wrong public address from trx), 2 slots of 114k context, q8 KV cache, `--restart unless-stopped`. Both loops share it. Never stop it while a loop runs.
- trx: 64 cores; the two loops use up to about 62 game processes together. trx `/home` is 90% full (378 GB free on 2026-12-24); per-candidate work directories are deleted after each evaluation.
- Remote access only through `lab` (`lab ssh trx '...'`, `rsync -e 'lab rsh'`).

## Not built yet (the next agent's work)

1. A final-evaluation script: play a chosen program (from either loop) on held-out seeds 1 to 100 in `aall/autoascend:frozen-clock` and report median score, quartiles, median deepest dungeon level, the fraction stuck on dungeon level 1, and the paired comparison with `out_clock/base_*.json`. Run it on any candidate whose 100-seed ratio on 1001 to 1100 passes 1.5.
2. A short status line per loop in `Projects/lore.md` "Live runs" when something changes (best ratio, generation, stops), and the durable record in `Agent/daily/`.
3. Dragonchess arm 2 (OpenEvolve on the evaluation function) is specified but not built; it is outside this handoff.

## Rules for whoever continues

- Never report a number as a result unless it comes from the held-out seeds; loop scores on 1001 to 1100 are selection scores.
- A crashed or timed-out game scores 0 in both loops. Do not change that without saying so, since it changes what the loops select.
- Do not tune either method toward our own ideas (PAL, our archives, CMA-ES hybrids) until one of them shows it can move the score at all on NetHack.
