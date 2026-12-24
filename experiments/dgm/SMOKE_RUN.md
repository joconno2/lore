# Smoke run, 2026-12-24

Three DGM generations on trx with the port in this directory, 2 children per generation (the
upstream default), at most 6 games at once. Run directory:
`trx:~/runs/lore-dgm/dgm/output_dgm/20261224174633_654200/`. The archive metadata, each child's
metadata, patch and results table are copied to `results/smoke-2026-12-24/`; the coding agent
logs (`self_evo.md`) and the per-game records with last screens stay on trx.

Frozen AutoAscend baseline: the clock-pinned records in
`trx:~/runs/lore-baseline-2026-12-24/out_clock/` (image `aall/autoascend:frozen-clock`). Median
score 9,911.5 over seeds 1001..1100 and 16,013.5 over the small set 1001..1010. One harness game
on seed 1001 reproduced the clock-pinned record exactly (score 212, 3,745 turns).

## What the run showed

Every step of the loop ran on real data:

- Diagnosis from real game logs: all six children got a proposal from the local model, built from
  one of frozen AutoAscend's games (seeds 1067, 1092, 1044, 1091, 1018, 1009) and the 100-game
  results table. Each took 12 to 25 seconds.
- The coding agent made real edits to AutoAscend in four of six attempts (150 to 450 changed lines,
  all in `autoascend/combat/`).
- Each of those four was played on the 10 small-set seeds and scored.
- The archive was updated with those four after generations 0 and 2; generation 1 added nothing.

| Generation | Parent, task seed | Child | Coding agent | DGM score (10 seeds) | Median score | How every game ended |
|---|---|---|---|---|---|---|
| 0 | initial, 1067 | 20261224_174633_660225 | finished in 6.4 min | 0.000 | 5 | AttributeError: permonst has no attribute `mmaxhp` |
| 0 | initial, 1092 | 20261224_174633_660451 | finished in 8.9 min | 0.000 | 0 | AttributeError: `fight_heur` has no attribute `get_priorities` |
| 1 | initial, 1044 | 20261224_175611_376202 | 30-minute timeout, no patch | not evaluated | | |
| 1 | initial, 1091 | 20261224_175611_376476 | 30-minute timeout, no patch | not evaluated | | |
| 2 | initial, 1018 | 20261224_182646_534957 | finished in 0.9 min | 0.033 | 536 | AttributeError: Item has no attribute `is_healing_potion` |
| 2 | initial, 1009 | 20261224_182646_535191 | finished in 5.7 min | 0.000 | 0 | TypeError: `get_priorities()` missing an argument |

The DGM score is the median game score over frozen AutoAscend's median on the same 10 seeds. Every
game of every evaluated child ended on an exception from the new code, on dungeon level 1, so none
reached the 0.75 threshold for the 100-game stage. No child is better than frozen AutoAscend; the
2x bar is nowhere near. All archive entries other than `initial` score at or near 0, so parent
selection drew `initial` all six times, as `score_child_prop` should with these scores.

Wall time per generation, from `dgm_metadata.jsonl`: 578 s, 1,835 s and 384 s. Generation 1 is the
30-minute coding agent cap plus diagnosis; a generation with a child that reaches the 100-game
stage would add that stage, which this run never measured. The diagnosis and 10-game evaluation
take under 2 minutes together; the coding agent takes the rest.

## Launching the long run

Not launched. From cachy:

```
lab ssh trx 'tmux new-session -d -s dgm1 ~/runs/lore-dgm/dgm/run_long.sh'
```

This runs `DGM_outer.py` with upstream defaults (80 generations, 2 children each) and 6 games at
once, logging to `trx:~/runs/lore-dgm/long.log`, output in `trx:~/runs/lore-dgm/dgm/output_dgm/`.
To resume, prefix the remote command with `DGM_CONTINUE=output_dgm/<run id>`.

## Problems found

1. The coding agent breaks AutoAscend at run time. All four patches compiled and all four crashed
   every game within a few hundred turns: calls to attributes that do not exist on NLE monster or
   AutoAscend item objects, and a changed function signature whose callers were not updated. The
   model checks compilation (`compileall`) after editing but played a test game in only one of six
   attempts, although the test description tells it how.
2. The upstream editor tool destroys large files. `editor view` clips a file at 10,000 characters
   and `editor edit` overwrites the whole file with what the model sends. `combat/fight_heur.py`
   is 13,764 characters. In child 20261224_174633_660451 the rewrite dropped 16 functions,
   including `get_priorities`, which is the error every game then hit; child
   20261224_182646_535191 dropped several as well, and the logs show `<response clipped>`
   repeatedly. In upstream DGM the coding agent learns a better editor by editing itself; here it
   cannot, because the coding agent is fixed. Giving the coding agent a line-range or
   string-replace editor would be a change to DGM's initial agent and is Jim's call.
3. The 30-minute coding agent cap binds. Both generation-1 attempts were still working at the cap
   (37 and 34 tool calls, about 50 seconds per call with long contexts on an LLM shared with the
   OpenEvolve run), and the patch is only written when the agent finishes, so their edits were
   lost. Raising the cap or saving the diff on timeout would be a change from upstream.
4. Every diagnosis proposed a combat threat assessment. The goal text says most of frozen
   AutoAscend's deaths are in combat, and the combat code is one of the parts shown in full, so the
   six proposals converged. Whether that narrows the search is something the long run would show.
5. Diagnoses of `initial` see game records without screens, because the baseline runner does not
   save them. Every child's games include the last five screens.
6. The first smoke attempt was stopped after generation 0 because upstream's image check never
   matched the tag, so each attempt rebuilt the coder image and two concurrent rebuilds made one
   attempt fail to start its container. The check is fixed (README) and the run was restarted from
   scratch; the aborted run is in `trx:~/runs/lore-dgm/aborted_smoke1/`.
7. Games write root-owned numba caches into the work copy of AutoAscend; work directories are now
   removed from inside a container.
8. A game that ends on an exception keeps the in-game score at that moment, and the harness
   counts it, as the baseline harness does. A crash late in a strong game can therefore score
   well; one child in the plumbing test scored 33,511 on a game that ended on an AttributeError.
