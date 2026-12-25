# Darwin Gödel Machine on AutoAscend (NetHack attempt 2)

This directory runs the Darwin Gödel Machine (DGM; Zhang, Hu, Lu, Lange and Clune, 2025,
https://github.com/jennyzzt/dgm, Apache 2.0) on AutoAscend, the rule-based NetHack agent that won
the NeurIPS 2021 NetHack Challenge. The spec is `Research/Active/cog2027-arms-spec-2026-12-24.md`
in the vault, NetHack section, attempt 2. The upstream files come from commit `a565fd2` (see
`UPSTREAM.md`); the first commit that adds this directory holds them unchanged, so `git diff` from
that commit shows every change made for NetHack.

## What runs

The loop is DGM's, kept as shipped wherever the domain allows:

1. The archive starts with one version, `initial`, which is frozen AutoAscend.
2. Each generation picks `selfimprove_size` = 2 parents from the archive with DGM's
   `score_child_prop` rule: a sigmoid of the score times 1 / (1 + number of children).
3. For each parent, a task is drawn: one game of the parent's evaluation that fell short of the
   target. A local LLM reads that game's log and the parent's whole results table, together with
   AutoAscend's code and the parent's patch chain, and writes an improvement proposal as a
   GitHub-style issue (DGM's diagnosis step, `self_improve_step.diagnose_problem` with the prompt
   in `prompts/self_improvement_prompt.py`).
4. DGM's coding agent (`coding_agent.py`, `llm_withtools.py`, `tools/bash.py`, `tools/edit.py`)
   runs in a container for at most 30 minutes on a copy of AutoAscend with the parent's patches
   applied, and implements the proposal. Its diff becomes the child's patch.
5. The child is evaluated in stages: 10 games (seeds 1001..1010); if its median score on them is at
   least 0.75 of frozen AutoAscend's, 90 more (seeds 1011..1100), and it is scored on all 100.
6. Every child whose patch applies, compiles and plays all 10 small-set games to a record joins
   the archive (`keep_all`), and the generation is appended to `dgm_metadata.jsonl`.

The DGM score of a version is its median game score divided by frozen AutoAscend's median on the
same seeds. Seeds 1..100 are held out for the final comparison and are never played in the loop
(the harness asserts it).

## This is the DGM loop without self-reference

In the DGM the coding agent improves its own code: the agent that edits is the agent that is
scored. AutoAscend plays NetHack and does not write code, so here a fixed coding agent edits
AutoAscend and AutoAscend is scored. The archive, parent selection, diagnosis from evaluation logs,
the coding agent and the evaluate-then-archive step are DGM's; the self-referential part is not
present. The version in which the coding agent also edits itself, scored by how much it improves
AutoAscend, is a later step.

## Changes from upstream DGM

Each change below is forced by one of three things: the code being edited is AutoAscend and not
the coding agent (A), the benchmark is NetHack games and not SWE-bench or Polyglot (B), or the LLM
is a local model (C). Anything not listed is upstream code.

Code being edited (A)

- The repository the coding agent works on is a copy of AutoAscend at `/aa` in the container,
  not the DGM repository at `/dgm`. The container starts from the frozen AutoAscend image so the
  agent can play test games with the same NetHack build; AutoAscend is copied in at start, the
  parent's patches are applied with `patch -p1` as upstream, and the result is committed as the
  base commit.
- The summary given to the diagnosis model and prepended to the problem statement
  (`coding_agent_summary`) describes AutoAscend instead of the coding agent.
- AutoAscend is about 12,400 lines (570,000 characters), more than the local model's context of
  about 114,000 tokens. The diagnosis prompt shows `global_logic.py`, `strategy.py` and `combat/`
  in full and every other file as an outline of classes and functions with line numbers, then the
  parent's patch chain as upstream. Upstream shows the coding agent's whole code.
- Upstream sometimes replaces the task with `solve_empty_patches`, `solve_stochasticity` or
  `solve_contextlength`. Those ask for changes to the coding agent itself, so they are dropped and
  every task is a game.
- The `no_selfimprove` baseline is dropped: here the coding agent never changes, so every run is in
  that sense already without self-improvement of the editor.
- The child's patch keeps only changes under `autoascend/`. The runner and anything else outside
  the agent package are not the agent's to change. Bytecode and binary diffs are dropped too. The
  unfiltered diff is kept as `model_patch_raw.diff`.

Benchmark (B)

- The SWE-bench harness is replaced by `nethack/harness.py`, which reuses `_play` and `_score` from
  `experiments/openevolve/evaluator.py`: paired seeds, `PYTHONHASHSEED=0`, a wall-time cap inside the
  game (`GAME_TMO`, 600 s) and `docker rm -f` cleanup. Games run in `aall/autoascend:frozen-clock`,
  the frozen image with libfaketime, a fixed `FAKETIME` and `TZ=UTC`, because NetHack reads the
  wall clock (night, moon phase) and the same seed otherwise plays differently at different
  times of day. The baseline is `trx:~/runs/lore-baseline-2026-12-24/out_clock/evo_{seed}.json`,
  played in the same image.
- The runner `nethack/play_game.py` is frozen AutoAscend's `baseline_val.py` plus the last five
  screens of each game in the record. It is mounted read-only from outside the agent's code.
- A task is a game seed instead of a SWE-bench issue. A game counts as resolved when it scores at
  least twice frozen AutoAscend on that seed; the task for a child is a random unresolved game of
  its parent (upstream: a random unresolved issue).
- The diagnosis prompt keeps upstream's structure and JSON fields. The agent running log becomes
  the game record and its last three screens; the GitHub issue becomes the goal (ascension, with a
  median at least twice frozen AutoAscend's as the measurable target); the test results become the
  results table of every game the parent played, next to frozen AutoAscend on the same seed. The
  predicted patch, the private test patch and the answer patch have no counterpart and are
  dropped. A NetHack agent's score is a median over games, so the diagnosis sees the whole table
  and not only the one game.
- Staged evaluation: the small set is seeds 1001..1010 and the medium set 1011..1100; the
  threshold to play the medium set is a ratio of 0.75 on the small set (upstream: a resolve rate of
  0.4 on 10 SWE-bench issues). The 10 small-set games are reused in the 100-game score, as upstream
  scores the small and medium subsets together.
- Parent selection: upstream's score is a resolve rate in [0, 1] and its sigmoid is centred on
  0.5. The NetHack score is a ratio with 1.0 for frozen AutoAscend and 2.0 for the target, so the
  ratio is halved before the sigmoid. Frozen AutoAscend then sits at the midpoint and the target
  where a perfect resolve rate would. Without the halving every version at or above 0.8 of frozen
  AutoAscend would get almost the same weight (0.95 to 1.0), and selection would depend on the
  number of children alone.
- The archive check (`is_compiled_self_improve`) keeps upstream's three conditions with the
  NetHack meaning: the performance keys exist, at least one game produced a record, and all 10
  small-set games produced a record. A child whose patch does not apply or does not compile has no
  performance and is not archived.
- `make_initial.py` builds the cached `initial/` version from the clock-pinned baseline records
  instead of shipping a SWE-bench evaluation. Those records have no screens, so a diagnosis of the
  initial version sees the game records without the last screens.
- The test description given to the coding agent explains how to compile AutoAscend and play a
  short test game (seeds 2001 and above, `GAME_TMO` of 90 s to stay under the bash tool's 120 s).
- `get_full_eval_threshold` is dropped: upstream computes it but `self_improve` never uses it.
- `--num_swe_evals` stays at 1. Games are deterministic per seed with the pinned clock, so
  repeated evaluations would give the same numbers.

Local model (C)

- Both LLM roles (diagnosis, upstream `o1`, and coding, upstream Claude 3.5 Sonnet) use
  `qwen3-coder-30b-a3b` served by llama.cpp at `http://vertex.local:8080/v1` (OpenAI-compatible,
  started with `--jinja`). `llm.py` gets a client and a response branch for it.
- `llm_withtools.py` gets `chat_with_agent_local`, the tool loop of upstream's OpenAI branch
  rewritten for chat completions with OpenAI-format tools, because upstream's OpenAI branch uses
  the Responses API, which llama.cpp does not serve. It takes the first tool call of each reply, as
  upstream's Claude branch does, and logs the exception that ends the loop instead of swallowing
  it silently.
- The coder container reaches the server through `--add-host vertex.local:<IPv4>`, because
  `vertex.local` resolves to an IPv6 link-local address on trx that a bridge container cannot use.

Small fixes needed to run at all

- `self_improve` reads the base commit with `git rev-parse HEAD`; upstream parses the commit
  output, which fails on a root commit.
- A coding agent that exits non-zero (for example on the 30-minute timeout) is recorded in the
  child's metadata instead of raising out of `self_improve`; the child is still not archived,
  since it has no patch or evaluation.
- `build_dgm_container` compared the image name with tags such as `dgm-nethack:latest`, which
  never matches, so upstream rebuilt the image on every attempt. In the first smoke run two
  attempts rebuilt it at once and one failed to start its container. The check now matches the
  tag with or without `:latest`.
- The `--choose_selfimproves_method` choices list was missing a comma upstream.
- `is_compiled_self_improve` tolerates being called without a logger and without seed counts, as
  upstream's post-improvement diagnosis calls it.
- The image runs `pip` without libfaketime, since a fixed clock makes TLS certificates look
  invalid, and marks `/aa` as a safe git directory, since it is copied in with the host user's
  ownership.
- Games write root-owned numba caches into the work copy, so work directories are removed from
  inside a container.

Defaults kept as upstream: 80 generations, 2 children per generation with 2 workers,
`score_child_prop`, `keep_all`, a 30-minute coding agent timeout, a 1.5-hour limit per attempt,
the prompts' wording and JSON fields, and the post-improvement diagnosis off by default
(`--post_improve_diagnose` turns it on; `prompts/diagnose_improvement_prompt.py` is ported for it).

### Changes made after the smoke run (2026-12-24, Jim: "keep pushing")

- **Starting editor (`tools/edit.py`).** Upstream's starting editor shows whole files clipped at 10,000 characters and only overwrites whole files. In the smoke run one child lost 16 functions of `fight_heur.py` (13,764 characters), including `get_priorities`, and every game then crashed. In DGM the coding agent improves its own editor, and the paper's abstract lists better code editing tools among what it found; here the coding agent is fixed and cannot, so it starts with line-range viewing (`view_range`), exact string replacement (`str_replace`) and `insert`. Whole-file `edit` stays.
- **Coding time cap.** 60 minutes instead of 30: the local model is shared with the OpenEvolve run, calls took about 50 s, and two of six smoke attempts hit the cap with no patch.

## Running on trx

```
# once: venv and coder image
cd ~/runs/lore-dgm && ~/.local/bin/uv venv venv --python 3.11
~/.local/bin/uv pip install --python venv/bin/python -r dgm/requirements.txt
cd dgm && docker build -t dgm-nethack . && ../venv/bin/python make_initial.py

# a run (from ~/runs/lore-dgm/dgm); output in output_dgm/<run id>/
../venv/bin/python DGM_outer.py --games_parallel 6
# resume
../venv/bin/python DGM_outer.py --continue_from output_dgm/<run id> --games_parallel 6
```

Each child's directory holds `metadata.json` (parent, task seed, diagnosis, problem statement,
performance, timing), `model_patch.diff`, `self_evo.md` (the coding agent's log),
`self_improve.log`, `games/<seed>.json` (record and last screens) and `eval_games.txt`.

Smoke-run results and problems are in `SMOKE_RUN.md`.
