#!/bin/bash
# Long DGM run on trx (80 generations, upstream default). Launch from cachy with:
#   lab ssh trx 'tmux new-session -d -s dgm1 ~/runs/lore-dgm/dgm/run_long.sh'
# Resume after a stop with: DGM_CONTINUE=output_dgm/<run id> in the environment of the same command.
cd ~/runs/lore-dgm/dgm
args=(--games_parallel "${DGM_GAMES_PARALLEL:-6}")
if [ -n "$DGM_CONTINUE" ]; then args+=(--continue_from "$DGM_CONTINUE"); fi
../venv/bin/python DGM_outer.py "${args[@]}" >> ../long.log 2>&1
echo "EXIT $? $(date)" >> ../long.log
